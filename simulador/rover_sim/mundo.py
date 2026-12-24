"""
O mundo simulado: a sala, os objetos e o Rover com seus motores, servos e sensores.

Unidades: metros, segundos e radianos, com ângulos positivos no sentido anti-horário (visto de
cima). As saídas para a RoverLib seguem as convenções dela: graus, positivo para a direita.

O tempo do mundo (`Relogio`) pode ser pausado ou desacelerado.
"""
import copy
import json
import math
import random
import threading
import time

from . import PASTA
from .geometria import (cantos, raio_circulo, raio_poligono, separar_circulo, separar_circulos,
                        separar_poligonos)

PASSO = 0.01                 # s simulados por passo da física
LIDAR_ALCANCE = 8.0          # m (TF-Luna)
TIPOS = ("caixa", "cilindro", "bola")
VELOCIDADES = (0.25, 0.5, 1.0)


class ErroDeCenario(ValueError):
    """O cenário tem um valor inválido."""


def carregar_rover():
    return json.loads((PASTA / "rover.json").read_text(encoding="utf-8"))


def _numero(valor, nome, minimo, maximo):
    if isinstance(valor, bool) or not isinstance(valor, (int, float)) or not math.isfinite(valor):
        raise ErroDeCenario(f"'{nome}' deve ser um número.")
    if not minimo <= valor <= maximo:
        raise ErroDeCenario(f"'{nome}' deve estar entre {minimo:g} e {maximo:g}.")
    return float(valor)


def _cor(valor, nome="cor"):
    if not (isinstance(valor, str) and len(valor) == 7 and valor[0] == "#"
            and all(c in "0123456789abcdefABCDEF" for c in valor[1:])):
        raise ErroDeCenario(f"'{nome}' deve ser uma cor como '#cc2222'.")
    return valor.lower()


def validar_objeto(dados, identificador):
    """Confere um objeto e devolve só os campos conhecidos."""
    if not isinstance(dados, dict) or dados.get("tipo") not in TIPOS:
        raise ErroDeCenario(f"O tipo do objeto deve ser um destes: {', '.join(TIPOS)}.")
    obj = {
        "id": identificador, "tipo": dados["tipo"],
        "x": _numero(dados.get("x"), "x", -50, 50), "y": _numero(dados.get("y"), "y", -50, 50),
        "cor": _cor(dados.get("cor", "#b08050")),
    }
    if obj["tipo"] == "caixa":
        for campo, padrao in (("comprimento", 0.3), ("largura", 0.3), ("altura", 0.3)):
            obj[campo] = _numero(dados.get(campo, padrao), campo, 0.01, 20)
        obj["angulo"] = _numero(dados.get("angulo", 0), "angulo", -3600, 3600)
    else:
        obj["raio"] = _numero(dados.get("raio", 0.035 if obj["tipo"] == "bola" else 0.1), "raio", 0.01, 2)
        if obj["tipo"] == "cilindro":
            obj["altura"] = _numero(dados.get("altura", 0.3), "altura", 0.01, 5)
        else:
            obj["movel"] = bool(dados.get("movel", False))
    return obj


def validar_cenario(dados):
    """Confere um cenário inteiro (dos arquivos de `cenarios/` ou importado pelo usuário)."""
    if not isinstance(dados, dict):
        raise ErroDeCenario("O cenário deve ser um objeto JSON.")
    tamanho = dados.get("tamanho", [4, 4])
    inicio = dados.get("inicio", [0, 0, 0])
    if not isinstance(tamanho, list) or len(tamanho) != 2 or not isinstance(inicio, list) or len(inicio) != 3:
        raise ErroDeCenario("'tamanho' deve ter 2 números e 'inicio', 3 (x, y, ângulo em graus).")
    objetos, linhas = dados.get("objetos", []), dados.get("linhas", [])
    if not isinstance(objetos, list) or not isinstance(linhas, list) or len(objetos) > 200 or len(linhas) > 50:
        raise ErroDeCenario("'objetos' (até 200) e 'linhas' (até 50) devem ser listas.")
    novas = []
    for linha in linhas:
        pontos = linha.get("pontos") if isinstance(linha, dict) else None
        if not isinstance(pontos, list) or not 2 <= len(pontos) <= 1000 \
                or any(not isinstance(p, list) or len(p) != 2 for p in pontos):
            raise ErroDeCenario("Cada linha precisa de 'pontos' [x, y] (de 2 a 1000).")
        novas.append({
            "pontos": [[_numero(p[0], "x", -50, 50), _numero(p[1], "y", -50, 50)] for p in pontos],
            "largura": _numero(linha.get("largura", 0.03), "largura", 0.005, 1),
            "cor": _cor(linha.get("cor", "#ffffff")), "fechada": bool(linha.get("fechada", False)),
        })
    return {
        "nome": str(dados.get("nome", "Meu cenário"))[:80],
        "descricao": str(dados.get("descricao", ""))[:300],
        "tamanho": [_numero(v, "tamanho", 1, 20) for v in tamanho],
        "piso": _cor(dados.get("piso", "#8c8c88"), "piso"),
        "parede": _cor(dados.get("parede", "#cfd6dc"), "parede"),
        "inicio": [_numero(v, "inicio", -3600, 3600) for v in inicio],
        "linhas": novas,
        "objetos": [validar_objeto(o, i + 1) for i, o in enumerate(objetos)],
    }


class Relogio:
    """Tempo simulado, que pode ser pausado ou desacelerado."""

    def __init__(self):
        self._base_sim = 0.0
        self._base_real = time.monotonic()
        self.velocidade = 1.0
        self.pausado = False

    @property
    def ritmo(self):
        return 0.0 if self.pausado else self.velocidade

    def agora(self):
        return self._base_sim + (time.monotonic() - self._base_real) * self.ritmo

    def mudar(self, pausado=None, velocidade=None):
        self._base_sim, self._base_real = self.agora(), time.monotonic()
        if pausado is not None:
            self.pausado = bool(pausado)
        if velocidade is not None:
            if velocidade not in VELOCIDADES:
                raise ValueError(f"Velocidade inválida. Use uma destas: {VELOCIDADES}.")
            self.velocidade = velocidade


class Mundo:
    """Estado da simulação. Todos os métodos públicos podem ser chamados de qualquer thread."""

    def __init__(self, cenario=None, seed=None):
        self.trava = threading.RLock()
        self.rover = carregar_rover()
        self.relogio = Relogio()
        self.aleatorio = random.Random(seed)
        # Imperfeições escolhidas na interface
        self.ajustes = {"ruido": True, "motor_direito": 100, "zona_morta": self.rover["zona_morta"],
                        "tempo_volta_55": self.rover["tempo_volta_55"]}
        self.versao = 0              # muda quando a lista de objetos ou o cenário muda
        self.cenario = None
        self.cenarios_carregados = 0
        self._proximo_id = 1
        self.carregar(cenario or {})

    # ---------- cenário e objetos ----------

    def carregar(self, dados):
        cenario = validar_cenario(dados)
        with self.trava:
            self.cenario = cenario
            self.objetos = {o["id"]: o for o in copy.deepcopy(cenario["objetos"])}
            self._proximo_id = len(self.objetos) + 1
            self.inicio = list(cenario["inicio"])
            self.versao += 1
            self.cenarios_carregados += 1
            self.reiniciar(objetos=False)

    def exportar(self):
        """O cenário como está agora, com os objetos e o ponto de partida atuais."""
        with self.trava:
            dados = copy.deepcopy(self.cenario)
            dados["inicio"] = list(self.inicio)
            dados["objetos"] = [{k: v for k, v in o.items() if k not in ("id", "vx", "vy")}
                                for o in self.objetos.values()]
            return dados

    def reiniciar(self, objetos=True):
        """Volta o Rover ao ponto de partida e as bolas à posição em que foram colocadas."""
        with self.trava:
            self.x, self.y = self.inicio[:2]
            self.theta = math.radians(self.inicio[2])
            self.comando = {"direito": 0.0, "esquerdo": 0.0}     # -100 a 100
            self.roda = {"direito": 0.0, "esquerdo": 0.0}        # m/s
            self.giro = 0.0                                      # rad/s
            self.angulo_total = 0.0                              # sem voltar a 0 a cada volta
            self.pan = 0.0                                       # graus, direita positiva
            self.pan_sinal = 0.0
            self.tilt = self.tilt_alvo = 90.0
            self.cabo_esticado = False
            self.colisao = False
            self.colisoes = 0
            self.distancia_andada = 0.0
            self.aceleracao = 0.0
            if objetos:
                for o in self.objetos.values():
                    if "x0" in o:
                        o["x"], o["y"] = o["x0"], o["y0"]
            for o in self.objetos.values():
                if o["tipo"] == "bola":
                    o["vx"] = o["vy"] = 0.0
                    o["x0"], o["y0"] = o["x"], o["y"]
            self._atualizado = self.relogio.agora()

    def adicionar(self, dados):
        with self.trava:
            if len(self.objetos) >= 200:
                raise ErroDeCenario("O cenário já tem 200 objetos.")
            obj = validar_objeto(dados, self._proximo_id)
            self._proximo_id += 1
            self._guardar(obj)
            return obj["id"]

    def alterar(self, identificador, mudancas):
        with self.trava:
            atual = self.objetos.get(identificador)
            if atual is None:
                raise ErroDeCenario("Esse objeto não existe mais.")
            self._guardar(validar_objeto({**atual, **mudancas, "tipo": atual["tipo"]}, identificador))

    def _guardar(self, obj):
        if obj["tipo"] == "bola":
            obj.update(vx=0.0, vy=0.0, x0=obj["x"], y0=obj["y"])
        self.objetos[obj["id"]] = obj
        self.versao += 1

    def remover(self, identificador):
        with self.trava:
            if self.objetos.pop(identificador, None) is not None:
                self.versao += 1

    def posicionar(self, x, y, angulo):
        """Coloca o Rover em outro lugar, que passa a ser o ponto de partida."""
        with self.trava:
            self.x, self.y = _numero(x, "x", -50, 50), _numero(y, "y", -50, 50)
            self.theta = math.radians(_numero(angulo, "angulo", -3600, 3600))
            self.inicio = [self.x, self.y, float(angulo)]
            self._conter_rover()

    # ---------- comandos do Rover ----------

    def motor(self, lado, potencia):
        potencia = float(potencia)
        if not math.isfinite(potencia):
            raise ValueError("A potência do motor deve ser um número finito.")
        with self.trava:
            self.atualizar()             # o comando anterior vale até este instante
            self.comando[lado] = max(-100.0, min(100.0, potencia))

    def parar(self):
        with self.trava:
            self.atualizar()
            self.comando = {"direito": 0.0, "esquerdo": 0.0}
            self.pan_sinal = 0.0

    def servo_pan(self, sinal):
        """Sinal do servo de 360° (-1 a 1). No Rover ele é montado invertido: positivo = esquerda."""
        with self.trava:
            self.atualizar()
            self.pan_sinal = max(-1.0, min(1.0, float(sinal)))

    def servo_tilt(self, angulo):
        with self.trava:
            self.tilt_alvo = max(0.0, min(180.0, float(angulo)))

    # ---------- física ----------

    def atualizar(self, ate=None):
        """Avança a simulação até o instante atual do relógio (ou até `ate`)."""
        with self.trava:
            alvo = self.relogio.agora() if ate is None else ate
            # Se o computador travou por muito tempo, não tenta recuperar tudo de uma vez
            self._atualizado = max(self._atualizado, alvo - 0.5)
            while self._atualizado + PASSO <= alvo:
                self._passo(PASSO)
                self._atualizado += PASSO

    def _velocidade_da_roda(self, lado):
        potencia = self.comando[lado]
        if abs(potencia) < self.ajustes["zona_morta"]:
            return 0.0
        if lado == "direito":
            potencia *= self.ajustes["motor_direito"] / 100
        return self.rover["velocidade_maxima"] * potencia / 100

    @property
    def bitola_efetiva(self):
        """
        Distância entre rodas que reproduz o tempo de uma volta medido no robô. É maior que a real
        porque as rodas arrastam de lado ao girar.
        """
        return 2 * self.rover["velocidade_maxima"] * 0.55 * self.ajustes["tempo_volta_55"] / (2 * math.pi)

    def _passo(self, dt):
        fracao = min(dt / self.rover["resposta_motor"], 1.0)
        antes = (self.roda["direito"] + self.roda["esquerdo"]) / 2
        for lado in self.roda:
            self.roda[lado] += (self._velocidade_da_roda(lado) - self.roda[lado]) * fracao
        v = (self.roda["direito"] + self.roda["esquerdo"]) / 2
        self.aceleracao = (v - antes) / dt
        self.giro = (self.roda["direito"] - self.roda["esquerdo"]) / self.bitola_efetiva

        x, y = self.x, self.y
        meio = self.theta + self.giro * dt / 2
        self.x += v * math.cos(meio) * dt
        self.y += v * math.sin(meio) * dt
        self.theta += self.giro * dt
        self.angulo_total += self.giro * dt

        bateu = self._conter_rover(dt)
        if bateu and not self.colisao:
            self.colisoes += 1
        self.colisao = bateu
        self.distancia_andada += math.hypot(self.x - x, self.y - y)

        self._mover_servos(dt)
        self._mover_bolas(dt)

    def _mover_servos(self, dt):
        direita, esquerda = self.rover["pan_graus_por_segundo"]
        sinal = -self.pan_sinal          # montado invertido
        ritmo = (direita if sinal > 0 else esquerda) / self.rover["pan_velocidade_medida"] * 100
        limite = self.rover["pan_limite_cabo"]
        pan = self.pan + sinal * ritmo * dt
        self.cabo_esticado = abs(pan) > limite
        self.pan = max(-limite, min(limite, pan))
        passo = 300 * dt                 # um servo comum gira cerca de 300°/s
        self.tilt += max(-passo, min(passo, self.tilt_alvo - self.tilt))

    def contorno_rover(self):
        return cantos(self.x, self.y, self.rover["comprimento"], self.rover["largura"], self.theta)

    def _conter_rover(self, dt=0.0):
        """Tira o Rover de dentro de paredes e obstáculos. Devolve True se bateu em algo."""
        bateu = False
        for _ in range(4):               # um canto pode encostar em dois objetos
            mexeu = False
            for o in self.objetos.values():
                corpo = self.contorno_rover()
                if o["tipo"] == "caixa":
                    saida = separar_poligonos(corpo, contorno(o))
                else:
                    saida = separar_circulo(o["x"], o["y"], o["raio"], corpo)
                    if saida and o["tipo"] == "bola" and dt:
                        # A bola é leve: é ela que sai do caminho
                        o["x"] += saida[0]
                        o["y"] += saida[1]
                        o["vx"], o["vy"] = _limitar(saida[0] / dt, saida[1] / dt, 0.6)
                        continue
                    saida = saida and (-saida[0], -saida[1])
                if saida:
                    self.x += saida[0]
                    self.y += saida[1]
                    mexeu = True
            a, b = (t / 2 for t in self.cenario["tamanho"])
            xs, ys = zip(*self.contorno_rover())
            dx = max(-a - min(xs), 0) + min(a - max(xs), 0)
            dy = max(-b - min(ys), 0) + min(b - max(ys), 0)
            if dx or dy:
                self.x += dx
                self.y += dy
                mexeu = True
            if not mexeu:
                break
            bateu = True
        return bateu

    def _mover_bolas(self, dt):
        a, b = (t / 2 for t in self.cenario["tamanho"])
        t = self._atualizado
        for o in self.objetos.values():
            if o["tipo"] != "bola":
                continue
            r = o["raio"]
            if o["movel"]:
                # Passeio suave em volta de onde foi colocada
                o["x"] = o["x0"] + 0.5 * math.sin(0.5 * t)
                o["y"] = o["y0"] + 0.5 * math.sin(0.35 * t)
            elif o["vx"] or o["vy"]:
                o["x"] += o["vx"] * dt
                o["y"] += o["vy"] * dt
                o["vx"], o["vy"] = o["vx"] * (1 - 0.8 * dt), o["vy"] * (1 - 0.8 * dt)
                if math.hypot(o["vx"], o["vy"]) < 0.01:
                    o["vx"] = o["vy"] = 0.0
            else:
                continue
            for outro in self.objetos.values():
                if outro is o:
                    continue
                if outro["tipo"] == "caixa":
                    saida = separar_circulo(o["x"], o["y"], r, contorno(outro))
                else:
                    saida = separar_circulos(o["x"], o["y"], r, outro["x"], outro["y"], outro["raio"])
                if saida:
                    o["x"] += saida[0]
                    o["y"] += saida[1]
                    _quicar(o, *saida)
            x, y = max(r - a, min(a - r, o["x"])), max(r - b, min(b - r, o["y"]))
            if (x, y) != (o["x"], o["y"]):
                _quicar(o, x - o["x"], y - o["y"])
                o["x"], o["y"] = x, y

    # ---------- sensores ----------

    def _altura_vista(self, o, z):
        """Raio (bola) com que o objeto aparece na altura do Lidar, ou None se fica abaixo dela."""
        if o["tipo"] == "bola":
            meia = o["raio"] ** 2 - (z - o["raio"]) ** 2
            return math.sqrt(meia) if meia > 0 else None
        return o.get("raio", 0.0) if o["altura"] >= z else None

    def distancia_real(self):
        """Distância, em metros, do Lidar até o que está à frente dele."""
        with self.trava:
            z, frente = self.rover["lidar_altura"], self.rover["lidar_frente"]
            ox = self.x + frente * math.cos(self.theta)
            oy = self.y + frente * math.sin(self.theta)
            menor = math.inf
            for abertura in (-1, 0, 1):              # o feixe do TF-Luna tem cerca de 2°
                a = self.theta + math.radians(abertura)
                dx, dy = math.cos(a), math.sin(a)
                for o in self.objetos.values():
                    raio = self._altura_vista(o, z)
                    if raio is None:
                        continue
                    d = (raio_poligono(ox, oy, dx, dy, contorno(o)) if o["tipo"] == "caixa"
                         else raio_circulo(ox, oy, dx, dy, o["x"], o["y"], raio))
                    if d is not None:
                        menor = min(menor, d)
                for posicao, direcao, tamanho in ((ox, dx, self.cenario["tamanho"][0] / 2),
                                                  (oy, dy, self.cenario["tamanho"][1] / 2)):
                    if abs(direcao) > 1e-9:
                        menor = min(menor, max((math.copysign(tamanho, direcao) - posicao) / direcao, 0))
            return menor

    def lidar(self):
        """Leitura do TF-Luna: (distância em cm, força do sinal, temperatura em °C)."""
        d = self.distancia_real()
        with self.trava:
            if d > LIDAR_ALCANCE:
                return 0, 40, 32.0                   # sem retorno: sinal fraco
            forca = 200 + 9000 / (1 + d) ** 2
            if self.ajustes["ruido"]:
                d += self.aleatorio.gauss(0, 0.006)
                forca *= self.aleatorio.uniform(0.95, 1.05)
            return max(round(d * 100), 1), int(forca), 32.0

    def imu(self):
        """Ângulo acumulado e giro (graus, direita positiva) e aceleração (g)."""
        with self.trava:
            giro = -math.degrees(self.giro)
            lateral = self.giro * (self.roda["direito"] + self.roda["esquerdo"]) / 2 / 9.81
            acel = [self.aceleracao / 9.81, lateral, 1.0]
            if self.ajustes["ruido"]:
                giro += self.aleatorio.gauss(0, 0.1)
                acel = [a + self.aleatorio.gauss(0, 0.004) for a in acel]
            return {"yaw": -math.degrees(self.angulo_total), "giro": giro, "acel": acel,
                    "parado": abs(self.giro) < 0.01 and max(map(abs, self.roda.values())) < 0.005}

    # ---------- retratos do estado ----------

    def cena(self):
        """O que a câmera precisa para desenhar a imagem."""
        with self.trava:
            return {
                "pose": [self.x, self.y, self.theta], "pan": self.pan, "tilt": self.tilt,
                "cenario": self.cenarios_carregados, "ruido": self.ajustes["ruido"],
                "frente": self.distancia_real(),
                "objetos": [dict(o) for o in self.objetos.values()],
            }

    def estado(self):
        """O que a interface mostra."""
        with self.trava:
            d = self.distancia_real()
            return {
                "t": round(self.relogio.agora(), 3), "pausado": self.relogio.pausado,
                "velocidade": self.relogio.velocidade, "versao": self.versao,
                "x": self.x, "y": self.y, "theta": self.theta,
                "comando": dict(self.comando), "roda": dict(self.roda),
                "pan": self.pan, "tilt": self.tilt, "cabo": self.cabo_esticado,
                "lidar": round(d * 100, 1) if d <= LIDAR_ALCANCE else None,
                "yaw": -math.degrees(self.angulo_total), "giro": -math.degrees(self.giro),
                "colisao": self.colisao, "colisoes": self.colisoes,
                "andou": self.distancia_andada, "ajustes": dict(self.ajustes),
                "bolas": {o["id"]: [o["x"], o["y"]] for o in self.objetos.values() if o["tipo"] == "bola"},
            }

    def ajustar(self, mudancas):
        limites = {"motor_direito": (50, 100), "zona_morta": (0, 40), "tempo_volta_55": (1, 30)}
        with self.trava:
            for nome, valor in mudancas.items():
                if nome == "ruido":
                    self.ajustes["ruido"] = bool(valor)
                elif nome in limites:
                    self.ajustes[nome] = _numero(valor, nome, *limites[nome])
                else:
                    raise ValueError(f"Ajuste desconhecido: {nome}")


def contorno(o):
    return cantos(o["x"], o["y"], o["comprimento"], o["largura"], math.radians(o["angulo"]))


def _limitar(vx, vy, maximo):
    v = math.hypot(vx, vy)
    return (vx * maximo / v, vy * maximo / v) if v > maximo else (vx, vy)


def _quicar(bola, dx, dy):
    """Reflete a velocidade da bola na direção em que ela foi empurrada para fora."""
    n = math.hypot(dx, dy)
    if n == 0:
        return
    nx, ny = dx / n, dy / n
    v = bola["vx"] * nx + bola["vy"] * ny
    if v < 0:
        bola["vx"] -= 1.5 * v * nx
        bola["vy"] -= 1.5 * v * ny
