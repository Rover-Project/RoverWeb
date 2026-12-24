"""Programas de verdade, em outro processo, ligados ao mundo simulado."""
import textwrap
import time

import pytest

from rover_sim.servidor import Simulador

CONFIG = """
motors: {right: [17, 26], left: [25, 16]}
camera: {width: 320, height: 240, vertical_flip: true}
lidar:
imu:
pan_tilt: {pan: {invert: true}}
"""


@pytest.fixture
def rodar(tmp_path):
    sims = []

    def _rodar(codigo, esperar=True, preparar=None):
        (tmp_path / "config.yaml").write_text(CONFIG)
        (tmp_path / "main.py").write_text(textwrap.dedent(codigo), encoding="utf-8")
        sim = Simulador(tmp_path)
        sims.append(sim)
        if preparar:
            preparar(sim)
        sim.executar("main.py")
        if esperar:
            aguardar(lambda: not sim.programa.rodando)
        return sim
    yield _rodar
    for sim in sims:
        sim.encerrar()


def aguardar(condicao, limite=20):
    fim = time.monotonic() + limite
    while not condicao():
        assert time.monotonic() < fim, "demorou demais"
        time.sleep(0.02)


def saida(sim):
    return "".join(texto for _, tipo, texto in sim.programa.terminal.desde(0) if tipo == "saida")


def test_todos_os_componentes(rodar):
    sim = rodar("""
        from roverlib import Rover
        with Rover.from_config("config.yaml") as rover:
            assert not rover.simulated                    # para o programa, é o Rover real
            antes = rover.lidar.get_distance()
            rover.move.forward(100, duration=1)
            print("andou", antes - rover.lidar.get_distance() > 15)
            rover.move.turn_degrees(30)
            print("girou", 20 < rover.imu.get_yaw() < 40)
            rover.pan_tilt.pan_to(20)
            rover.pan_tilt.tilt_to(60)
            print("frame", rover.camera.get_frame().shape)
        print("fim")
    """)
    assert saida(sim).split("\n") == ["andou True", "girou True", "frame (240, 320, 3)", "fim", ""]
    assert sim.programa.codigo == 0
    assert abs(sim.mundo.pan) < 6                            # cleanup() centraliza a câmera
    aguardar(lambda: abs(sim.mundo.tilt - 90) < 1, 2)        # o servo leva um instante


def test_drivers_usados_diretamente(rodar):
    sim = rodar("""
        from roverlib import Camera, Lidar, Robot
        from roverlib.plugins.camera.auto_focus import AfCamera
        from roverlib.plugins.motor import MotorDriver
        with Robot(right=(26, 17), left=(25, 16)) as robo:   # fio direito invertido
            robo.forward(60, duration=0.5)
        cam = AfCamera(120, 160)
        try:
            cam.get_frame()
        except Exception as e:
            print(type(e).__name__)
        MotorDriver((1, 2))
    """)
    assert "CameraNotStart" in saida(sim) and "não há motor nos pinos (1, 2)" in saida(sim)
    assert sim.mundo.angulo_total < -0.05                    # só a roda direita foi para trás: gira para a direita


def test_parar_interrompe_e_faz_cleanup(rodar):
    sim = rodar("""
        from roverlib import Rover
        try:
            with Rover.from_config("config.yaml") as rover:
                rover.move.forward(50)
                print("andando", flush=True)
                while True:
                    rover.lidar.get_distance()
        finally:
            print("limpou")
    """, esperar=False)
    aguardar(lambda: "andando" in saida(sim))
    sim.programa.parar()
    aguardar(lambda: not sim.programa.rodando, 6)
    assert "limpou" in saida(sim)
    assert sim.mundo.comando == {"direito": 0, "esquerdo": 0}


def test_programa_teimoso_e_encerrado(rodar):
    sim = rodar("""
        import time
        print("aqui", flush=True)
        while True:
            try:
                time.sleep(1)
            except KeyboardInterrupt:
                pass
    """, esperar=False)
    aguardar(lambda: "aqui" in saida(sim))
    sim.programa.parar()
    sim.programa.parar()                                     # segundo clique força
    aguardar(lambda: not sim.programa.rodando, 3)


def test_camera_lenta_nao_muda_o_percurso(rodar):
    sim = rodar("""
        import threading, time
        from roverlib import Rover
        t = time.monotonic()
        threading.Timer(1, lambda: print("timer %.1f" % (time.monotonic() - t))).start()
        with Rover.from_config("config.yaml") as rover:
            t = time.monotonic()
            rover.move.forward(100, duration=1.5)
    """, preparar=lambda s: s.mundo.relogio.mudar(velocidade=0.5))
    assert sim.mundo.x == pytest.approx(0.30 * 1.5, abs=0.05)
    assert "timer 1." in saida(sim)


def test_janelas_teclas_e_controles(rodar):
    sim = rodar("""
        import cv2, numpy as np
        cv2.namedWindow("J")
        cv2.createTrackbar("brilho", "J", 10, 50, lambda v: print("mudou", v, flush=True))
        while True:
            cv2.imshow("J", np.zeros((50, 60), np.uint8))
            tecla = cv2.waitKey(5) & 0xFF
            if tecla == ord("q"):
                break
        print("valor", cv2.getTrackbarPos("brilho", "J"))
        cv2.destroyAllWindows()
    """, esperar=False)
    aguardar(lambda: sim.programa.janelas.get("J", {}).get("jpg"))
    sim.programa.mudar_controle("J", "brilho", 99)           # limitado ao máximo
    aguardar(lambda: "mudou 50" in saida(sim))
    sim.programa.teclas.append(ord("q"))
    aguardar(lambda: not sim.programa.rodando)
    assert "valor 50" in saida(sim)


def test_erro_mostra_so_o_programa(rodar):
    sim = rodar("def f():\n    return 1 / 0\nf()\n")
    assert sim.programa.codigo == 1
    assert "ZeroDivisionError" in saida(sim) and "executar.py" not in saida(sim)
