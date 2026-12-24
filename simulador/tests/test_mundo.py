"""Física, sensores e câmera, com o tempo avançado à mão (sem esperar)."""
import json
import math

import cv2
import pytest

from rover_sim import PASTA
from rover_sim.camera import Desenhista
from rover_sim.mundo import ErroDeCenario, Mundo


@pytest.fixture
def mundo():
    m = Mundo({"tamanho": [6, 6]}, seed=1)
    m.relogio.mudar(pausado=True)
    m.ajustar({"ruido": False})
    return m


def avancar(m, segundos):
    for _ in range(round(segundos / 0.01)):
        m._passo(0.01)


def andar(m, esquerdo, direito, segundos):
    m.motor("esquerdo", esquerdo)
    m.motor("direito", direito)
    avancar(m, segundos)


def test_anda_reto_na_velocidade_esperada(mundo):
    andar(mundo, 100, 100, 5)
    assert mundo.x == pytest.approx(0.30 * 5, abs=0.06)
    assert mundo.y == pytest.approx(0)


def test_uma_volta_no_tempo_medido(mundo):
    """turn_degrees() supõe uma volta em 12 s a 55%; positivo no giroscópio é a direita."""
    andar(mundo, 55, -55, 12)
    assert mundo.imu()["yaw"] == pytest.approx(360, abs=6)


def test_zona_morta_e_motor_fraco(mundo):
    andar(mundo, 10, 10, 1)
    assert mundo.x == 0
    mundo.ajustar({"motor_direito": 80})
    andar(mundo, 60, 60, 2)
    assert mundo.imu()["yaw"] > 1                # o lado direito mais fraco puxa para a direita


def test_lidar_mede_parede_caixa_e_bola(mundo):
    assert mundo.lidar()[0] == pytest.approx(300 - 12.5, abs=1)
    mundo.adicionar({"tipo": "caixa", "x": 2, "y": 0, "comprimento": 0.4, "largura": 0.4, "altura": 0.3})
    assert mundo.lidar()[0] == pytest.approx(180 - 12.5, abs=1)
    mundo.adicionar({"tipo": "bola", "x": 1, "y": 0, "raio": 0.05})
    assert mundo.lidar()[0] == pytest.approx(95 - 12.5, abs=1)
    baixa = mundo.adicionar({"tipo": "caixa", "x": 0.5, "y": 0, "altura": 0.03})
    assert mundo.lidar()[0] == pytest.approx(95 - 12.5, abs=1)      # passa por cima
    mundo.remover(baixa)


def test_nao_atravessa_obstaculos_nem_paredes(mundo):
    mundo.adicionar({"tipo": "caixa", "x": 0.6, "y": 0, "comprimento": 0.2, "largura": 1})
    andar(mundo, 100, 100, 6)
    assert mundo.x <= 0.5 - 0.125 + 0.01
    assert mundo.colisao and mundo.colisoes == 1
    mundo.posicionar(-2.5, 0, 180)
    andar(mundo, 100, 100, 6)
    assert min(x for x, _ in mundo.contorno_rover()) >= -3 - 1e-6


def test_empurra_a_bola_e_reiniciar_devolve(mundo):
    bola = mundo.adicionar({"tipo": "bola", "x": 0.4, "y": 0, "raio": 0.04})
    andar(mundo, 100, 100, 3)
    assert mundo.objetos[bola]["x"] > 0.6
    assert not mundo.colisao
    mundo.reiniciar()
    assert mundo.objetos[bola]["x"] == 0.4 and mundo.x == 0


def test_pan_invertido_e_limite_do_cabo(mundo):
    mundo.servo_pan(-0.2)                        # direita, como com `invert: true`
    avancar(mundo, 0.2)
    assert mundo.pan == pytest.approx(25, abs=1.5)
    avancar(mundo, 2)
    assert mundo.pan == 90 and mundo.cabo_esticado


def test_relogio_pausa_e_desacelera():
    m = Mundo()
    m.relogio.mudar(pausado=True)
    t = m.relogio.agora()
    assert m.relogio.agora() == t
    with pytest.raises(ValueError):
        m.relogio.mudar(velocidade=3)


@pytest.mark.parametrize("dados", [
    {"tamanho": [0, 4]}, {"tamanho": "x"}, {"piso": "red"}, {"objetos": [{"tipo": "carro", "x": 0, "y": 0}]},
    {"objetos": [{"tipo": "bola", "x": float("nan"), "y": 0}]}, {"linhas": [{"pontos": [[0, 0]]}]}, [],
])
def test_cenario_invalido(dados):
    with pytest.raises(ErroDeCenario):
        Mundo(dados or [1])


@pytest.mark.parametrize("arquivo", sorted((PASTA / "cenarios").glob("*.json")), ids=lambda p: p.stem)
def test_cenarios_prontos(arquivo):
    m = Mundo(json.loads(arquivo.read_text(encoding="utf-8")))
    x, y = m.x, m.y
    assert not m._conter_rover(), "o Rover começa dentro de um obstáculo"
    assert (m.x, m.y) == (x, y)
    assert Mundo(m.exportar()).exportar() == m.exportar()


def _centro_vermelho(m, largura=640, altura=480):
    from roverlib import ProcessingImage
    img = Desenhista(m.rover, m.cenario).desenhar(m.cena(), largura, altura)
    assert img.shape == (altura, largura, 3)
    momentos = cv2.moments(ProcessingImage.color_segmentation(img), binaryImage=True)
    return momentos["m10"] / momentos["m00"], momentos["m01"] / momentos["m00"]


def test_camera_ve_a_bola_no_lugar_certo(mundo):
    mundo.adicionar({"tipo": "bola", "x": 1.1, "y": 0, "raio": 0.05, "cor": "#c81e1e"})
    f = 400 / math.tan(math.radians(40))         # 80° na diagonal de 800 pixels
    x, y = _centro_vermelho(mundo)
    assert x == pytest.approx(320, abs=2)
    assert y == pytest.approx(240 + f * 0.10, abs=3)      # 10 cm abaixo da câmera, a 1 m
    mundo.pan = 10                               # câmera para a direita: a bola vai para a esquerda
    assert _centro_vermelho(mundo)[0] == pytest.approx(320 - f * math.tan(math.radians(10)), abs=3)
    mundo.pan, mundo.tilt = 0, 80                # para baixo: a bola sobe
    assert _centro_vermelho(mundo)[1] < y - 50


def test_caixa_esconde_a_bola(mundo):
    mundo.adicionar({"tipo": "bola", "x": 1.1, "y": 0, "raio": 0.05, "cor": "#c81e1e"})
    mundo.adicionar({"tipo": "caixa", "x": 0.7, "y": 0, "cor": "#3f6f8f"})
    with pytest.raises(ZeroDivisionError):
        _centro_vermelho(mundo)
