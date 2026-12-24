"""Contas de geometria no plano (metros, ângulos em radianos, sentido anti-horário)."""
import math


def cantos(x, y, comprimento, largura, angulo):
    """Os 4 cantos de um retângulo girado, em sentido anti-horário."""
    c, s = math.cos(angulo), math.sin(angulo)
    a, b = comprimento / 2, largura / 2
    return [(x + px * c - py * s, y + px * s + py * c)
            for px, py in ((a, b), (-a, b), (-a, -b), (a, -b))]


def _normais(poligono):
    for (x1, y1), (x2, y2) in zip(poligono, poligono[1:] + poligono[:1]):
        dx, dy = x2 - x1, y2 - y1
        n = math.hypot(dx, dy) or 1.0
        yield dy / n, -dx / n


def _centro(poligono):
    n = len(poligono)
    return sum(p[0] for p in poligono) / n, sum(p[1] for p in poligono) / n


def _menor_saida(eixos, projetar_a, projetar_b, de_b_para_a):
    """Teorema dos eixos separadores: menor deslocamento que tira A de dentro de B, ou None."""
    melhor = None
    for nx, ny in eixos:
        a1, a2 = projetar_a(nx, ny)
        b1, b2 = projetar_b(nx, ny)
        profundidade = min(a2, b2) - max(a1, b1)
        if profundidade <= 0:
            return None
        # Um dentro do outro: a saída é até a borda mais próxima
        if (a1 >= b1 and a2 <= b2) or (b1 >= a1 and b2 <= a2):
            profundidade = min(a2 - b1, b2 - a1)
        if melhor is None or profundidade < melhor[0]:
            melhor = (profundidade, nx, ny)
    if melhor is None:
        return None
    p, nx, ny = melhor
    if nx * de_b_para_a[0] + ny * de_b_para_a[1] < 0:
        nx, ny = -nx, -ny
    return nx * p, ny * p


def _proj_poligono(poligono):
    def projetar(nx, ny):
        v = [x * nx + y * ny for x, y in poligono]
        return min(v), max(v)
    return projetar


def _proj_circulo(x, y, r):
    def projetar(nx, ny):
        c = x * nx + y * ny
        return c - r, c + r
    return projetar


def separar_poligonos(a, b):
    """Deslocamento (dx, dy) que tira o polígono convexo A de dentro de B, ou None."""
    ca, cb = _centro(a), _centro(b)
    return _menor_saida(list(_normais(a)) + list(_normais(b)), _proj_poligono(a), _proj_poligono(b),
                        (ca[0] - cb[0], ca[1] - cb[1]))


def separar_circulo(x, y, r, poligono):
    """Deslocamento que tira o círculo de dentro do polígono convexo, ou None."""
    cx, cy = _centro(poligono)
    perto = min(poligono, key=lambda p: math.hypot(p[0] - x, p[1] - y))
    d = math.hypot(perto[0] - x, perto[1] - y)
    eixos = list(_normais(poligono))
    if d > 0:
        eixos.append(((perto[0] - x) / d, (perto[1] - y) / d))
    return _menor_saida(eixos, _proj_circulo(x, y, r), _proj_poligono(poligono), (x - cx, y - cy))


def separar_circulos(x1, y1, r1, x2, y2, r2):
    """Deslocamento que tira o primeiro círculo de dentro do segundo, ou None."""
    dx, dy = x1 - x2, y1 - y2
    d = math.hypot(dx, dy)
    if d >= r1 + r2:
        return None
    if d == 0:
        return r1 + r2, 0.0
    return dx / d * (r1 + r2 - d), dy / d * (r1 + r2 - d)


def raio_poligono(ox, oy, dx, dy, poligono):
    """Distância do ponto até o polígono convexo na direção (dx, dy), ou None."""
    entra, sai = 0.0, math.inf
    for (nx, ny), (px, py) in zip(_normais(poligono), poligono):
        direcao = nx * dx + ny * dy
        distancia = nx * (px - ox) + ny * (py - oy)
        if abs(direcao) < 1e-12:
            if distancia < 0:
                return None
        elif direcao < 0:
            entra = max(entra, distancia / direcao)
        else:
            sai = min(sai, distancia / direcao)
    return entra if entra <= sai else None


def raio_circulo(ox, oy, dx, dy, x, y, r):
    """Distância do ponto até o círculo na direção (dx, dy), ou None."""
    fx, fy = x - ox, y - oy
    projecao = fx * dx + fy * dy
    fora = fx * fx + fy * fy - projecao * projecao
    if fora > r * r:
        return None
    meia = math.sqrt(r * r - fora)
    if projecao + meia < 0:
        return None
    return max(projecao - meia, 0.0)
