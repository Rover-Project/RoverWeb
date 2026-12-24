"""
Câmera simulada: desenha, em BGR, o que a câmera do Rover veria naquela posição.

O piso é uma foto vista de cima deformada pela perspectiva; paredes, caixas e cilindros são
polígonos com teste de profundidade; e as bolas são calculadas pixel a pixel.
"""
import math

import cv2
import numpy as np

from .geometria import cantos

LUZ = np.array([0.35, 0.25, 0.90])
LUZ /= np.linalg.norm(LUZ)
PERTO = 0.02                     # m: nada mais perto que isso é desenhado
CEU = (232, 226, 218)            # BGR
ALTURA_PAREDE = 0.5              # m


def bgr(cor):
    return np.array([int(cor[5:7], 16), int(cor[3:5], 16), int(cor[1:3], 16)], np.float32)


def focal(largura, altura, fov_diagonal):
    """Distância focal em pixels. O sensor é 4:3; outras proporções são um recorte dele."""
    meia_diagonal = math.tan(math.radians(fov_diagonal / 2))
    return max(largura / (2 * 0.8 * meia_diagonal), altura / (2 * 0.6 * meia_diagonal))


class Desenhista:
    def __init__(self, rover, cenario):
        self.rover = rover
        self.cenario = cenario
        self.ruido = np.random.default_rng()
        self._piso, self._escala = self._desenhar_piso()

    def _desenhar_piso(self):
        """Foto do piso vista de cima, com as linhas pintadas."""
        a, b = self.cenario["tamanho"]
        escala = min(300, 3000 / max(a, b))              # pixels por metro
        img = np.empty((round(b * escala), round(a * escala), 3), np.uint8)
        img[:] = bgr(self.cenario["piso"])
        # Manchas suaves: um piso liso demais não existe
        manchas = np.random.default_rng(1).normal(0, 5, (round(b * 12), round(a * 12), 1)).astype(np.float32)
        manchas = cv2.resize(manchas, (img.shape[1], img.shape[0]), interpolation=cv2.INTER_CUBIC)
        img = np.clip(img + manchas[..., None], 0, 255).astype(np.uint8)
        for linha in self.cenario["linhas"]:
            pontos = np.array([[(x + a / 2) * escala, (b / 2 - y) * escala] for x, y in linha["pontos"]])
            cv2.polylines(img, [np.round(pontos * 16).astype(np.int32)], linha["fechada"],
                          bgr(linha["cor"]).tolist(), max(1, round(linha["largura"] * escala)), cv2.LINE_AA, 4)
        return img, escala

    def desenhar(self, cena, largura=640, altura=480):
        """
        Args:
            cena (dict): resultado de `Mundo.cena()`.
            largura, altura (int): tamanho da imagem, em pixels.

        Returns:
            numpy.ndarray: imagem em BGR.
        """
        x, y, theta = cena["pose"]
        f = focal(largura, altura, self.rover["camera_fov_diagonal"])
        frente = self.rover["camera_frente"]
        olho = np.array([x + frente * math.cos(theta), y + frente * math.sin(theta), self.rover["camera_altura"]])
        rumo = theta - math.radians(cena["pan"])
        sobe = math.radians(cena["tilt"] - 90)
        c, s, cs, ss = math.cos(rumo), math.sin(rumo), math.cos(sobe), math.sin(sobe)
        # Linhas: eixos da câmera (direita, baixo, frente) nas coordenadas do mundo
        eixos = np.array([[s, -c, 0], [c * ss, s * ss, -cs], [c * cs, s * cs, ss]])
        self._quadro = (olho, eixos, f, largura, altura)

        img = np.empty((altura, largura, 3), np.float32)
        img[:] = CEU
        self._fundo(img)
        prof = np.zeros((altura, largura), np.float32)          # inverso da profundidade

        a, b = (t / 2 for t in self.cenario["tamanho"])
        parede = bgr(self.cenario["parede"])
        quinas = [(a, b), (-a, b), (-a, -b), (a, -b)]
        for (x1, y1), (x2, y2) in zip(quinas, quinas[1:] + quinas[:1]):
            # Vista por dentro da sala: a ordem dos cantos é invertida
            self._face(img, prof, [(x2, y2, 0), (x1, y1, 0), (x1, y1, ALTURA_PAREDE), (x2, y2, ALTURA_PAREDE)], parede)
        for o in cena["objetos"]:
            if o["tipo"] == "bola":
                self._bola(img, prof, o)
                continue
            if o["tipo"] == "caixa":
                base = cantos(o["x"], o["y"], o["comprimento"], o["largura"], math.radians(o["angulo"]))
            else:
                base = [(o["x"] + o["raio"] * math.cos(t), o["y"] + o["raio"] * math.sin(t))
                        for t in np.linspace(0, 2 * math.pi, 24, endpoint=False)]
            self._prisma(img, prof, base, o["altura"], bgr(o["cor"]))

        if cena.get("ruido", True):
            # Um campo de ruído maior, deslocado a cada frame, custa bem menos que sortear tudo
            if getattr(self, "_grao", None) is None or self._grao.shape[0] < altura + 64 or self._grao.shape[1] < largura + 64:
                self._grao = self.ruido.normal(0, 3, (altura + 64, largura + 64, 1)).astype(np.float32)
            i, j = self.ruido.integers(0, 64, 2)
            img += self._grao[i:i + altura, j:j + largura]
        return np.clip(img, 0, 255).astype(np.uint8)

    # ---------- partes da imagem ----------

    def _fundo(self, img):
        """Piso em perspectiva."""
        olho, eixos, f, largura, altura = self._quadro
        a, b = self.cenario["tamanho"]
        e = self._escala
        # Pixel da foto do piso -> ponto do mundo -> pixel da câmera
        foto_mundo = np.array([[1 / e, 0, -a / 2], [0, -1 / e, b / 2], [0, 0, 1]])
        mundo_camera = np.column_stack([eixos[:, 0], eixos[:, 1], -eixos @ olho])
        k = np.array([[f, 0, largura / 2], [0, f, altura / 2], [0, 0, 1]])
        h = k @ mundo_camera @ foto_mundo
        # A direção de cada pixel diz se ele aponta para o piso (o warp também "vê" atrás da câmera)
        v, u = np.mgrid[0:altura, 0:largura]
        desce = eixos[0, 2] * (u - largura / 2) + eixos[1, 2] * (v - altura / 2) + eixos[2, 2] * f
        piso = desce < -1e-6
        if not piso.any():
            return
        inversa = np.linalg.inv(h)
        w = inversa[2, 0] * u + inversa[2, 1] * v + inversa[2, 2]
        w[~piso] = 1
        mx = ((inversa[0, 0] * u + inversa[0, 1] * v + inversa[0, 2]) / w).astype(np.float32)
        my = ((inversa[1, 0] * u + inversa[1, 1] * v + inversa[1, 2]) / w).astype(np.float32)
        limite = max(self._piso.shape) * 2
        cor = cv2.remap(self._piso, np.clip(mx, -limite, limite), np.clip(my, -limite, limite),
                        cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        img[piso] = cor[piso]

    def _prisma(self, img, prof, base, altura, cor):
        for (x1, y1), (x2, y2) in zip(base, base[1:] + base[:1]):
            self._face(img, prof, [(x1, y1, 0), (x2, y2, 0), (x2, y2, altura), (x1, y1, altura)], cor)
        self._face(img, prof, [(x, y, altura) for x, y in base], cor)

    def _face(self, img, prof, pontos, cor):
        """Desenha um polígono convexo, com os vértices em sentido anti-horário visto de fora."""
        olho, eixos, f, largura, altura = self._quadro
        p = np.asarray(pontos, float)
        normal = np.cross(p[1] - p[0], p[2] - p[0])
        normal /= np.linalg.norm(normal) or 1
        if normal @ (olho - p[0]) <= 0:
            return                                       # de costas para a câmera
        q = (p - olho) @ eixos.T
        if (q[:, 2] < PERTO).any():
            q = _cortar(q)
            if len(q) < 3:
                return
        tela = q[:, :2] / q[:, 2:] * f + (largura / 2, altura / 2)
        # Corta na borda da imagem, para não passar coordenadas enormes ao OpenCV
        tela = _recortar(tela, largura, altura)
        if len(tela) < 3:
            return
        x1, y1 = np.maximum(np.floor(tela.min(0)).astype(int), 0)
        x2, y2 = np.minimum(np.ceil(tela.max(0)).astype(int) + 1, (largura, altura))
        if x1 >= x2 or y1 >= y2:
            return
        mascara = np.zeros((y2 - y1, x2 - x1), np.uint8)
        cv2.fillConvexPoly(mascara, np.round((tela - (x1, y1)) * 16).astype(np.int32), 1, cv2.LINE_8, 4)
        # O inverso da profundidade de um plano é linear na imagem
        n = eixos @ normal
        d = normal @ (p[0] - olho)
        u = np.arange(x1, x2, dtype=np.float32) - largura / 2
        v = np.arange(y1, y2, dtype=np.float32)[:, None] - altura / 2
        inverso = ((n[0] * u + n[1] * v) / f + n[2]) / d
        recorte = prof[y1:y2, x1:x2]
        visivel = (mascara > 0) & (inverso > recorte)
        recorte[visivel] = inverso[visivel]
        img[y1:y2, x1:x2][visivel] = cor * (0.62 + 0.38 * max(normal @ LUZ, 0))

    def _bola(self, img, prof, o):
        olho, eixos, f, largura, altura = self._quadro
        r = o["raio"]
        centro = eixos @ (np.array([o["x"], o["y"], r]) - olho)
        if centro[2] < r + PERTO:
            return
        # Caixa que contém a bola na tela, com folga para a deformação nas bordas
        raio = f * r / (centro[2] - r) * 1.6 + 2
        cx, cy = centro[0] / centro[2] * f + largura / 2, centro[1] / centro[2] * f + altura / 2
        x1, x2 = max(int(cx - raio), 0), min(int(cx + raio) + 1, largura)
        y1, y2 = max(int(cy - raio), 0), min(int(cy + raio) + 1, altura)
        if x1 >= x2 or y1 >= y2:
            return
        v, u = np.mgrid[y1:y2, x1:x2].astype(np.float32)
        raios = np.stack([(u - largura / 2) / f, (v - altura / 2) / f, np.ones_like(u)], -1)
        a = (raios ** 2).sum(-1)
        b = raios @ centro
        delta = b * b - a * (centro @ centro - r * r)
        z = (b - np.sqrt(np.maximum(delta, 0))) / a
        inverso = 1 / np.maximum(z, 1e-6)
        recorte = prof[y1:y2, x1:x2]
        visivel = (delta > 0) & (z > 0) & (inverso > recorte)
        if not visivel.any():
            return
        recorte[visivel] = inverso[visivel]
        normal = (raios[visivel] * z[visivel][:, None] - centro) / r
        claro = np.maximum(normal @ (eixos @ LUZ), 0)
        img[y1:y2, x1:x2][visivel] = bgr(o["cor"]) * (0.60 + 0.45 * claro)[:, None]


def _cortar(q):
    """Remove a parte do polígono que está atrás da câmera."""
    saida = []
    for p1, p2 in zip(q, np.roll(q, -1, axis=0)):
        dentro1, dentro2 = p1[2] >= PERTO, p2[2] >= PERTO
        if dentro1:
            saida.append(p1)
        if dentro1 != dentro2:
            saida.append(p1 + (p2 - p1) * (PERTO - p1[2]) / (p2[2] - p1[2]))
    return np.array(saida)


def _recortar(pontos, largura, altura):
    """Corta o polígono no retângulo da imagem, com 2 pixels de folga."""
    for eixo, limite, sinal in ((0, -2, 1), (0, largura + 2, -1), (1, -2, 1), (1, altura + 2, -1)):
        if len(pontos) == 0:
            break
        dentro = (pontos[:, eixo] - limite) * sinal
        if (dentro >= 0).all():
            continue
        saida = []
        for i in range(len(pontos)):
            j = (i + 1) % len(pontos)
            if dentro[i] >= 0:
                saida.append(pontos[i])
            if (dentro[i] >= 0) != (dentro[j] >= 0):
                saida.append(pontos[i] + (pontos[j] - pontos[i]) * dentro[i] / (dentro[i] - dentro[j]))
        pontos = np.array(saida)
    return pontos
