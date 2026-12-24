"""
Componentes do Rover ligados ao mundo simulado, com as interfaces da RoverLib.

`instalar()` põe estas classes no lugar dos drivers reais, sem alterar a biblioteca. Para o programa,
é como estar na Raspberry Pi: `rover.simulated` é False e nenhum caminho "de PC" é usado.
"""
import importlib
import math

import cv2
import numpy as np

from roverlib.modules.processing.processing_image import ProcessingImage
from roverlib.plugins.camera.auto_focus import AfModeEnum, AfSpeedEnum
from roverlib.plugins.camera.exceptions import AutofocusModeInvalid, CameraNotStart
from roverlib.plugins.camera.formats import convert_frame, parse_format
from roverlib.plugins.camera.interface import CameraInterface
from roverlib.plugins.imu.exceptions import ImuMoving, ImuNotStart
from roverlib.plugins.imu.interface import ImuInterface
from roverlib.plugins.lidar.interface import LidarInterface
from roverlib.plugins.motor.virtual import VirtualMotor
from roverlib.plugins.PCAServos.virtual import VirtualContinuousServo, VirtualServo

from .camera import Desenhista
from .mundo import carregar_rover

ROVER = carregar_rover()
_ligacao = None


def _avisar(texto):
    print(f"[simulador] {texto}")


# ---------- motores ----------

class MotorDriver(VirtualMotor):
    """Motor ligado à L298N. Os pinos dizem qual roda ele move, como na fiação do Rover."""

    def __init__(self, pins, pwm_frequency=1000):
        super().__init__(tuple(pins), "motor", pwm_frequency, verbose=False)
        self._lado, self._sentido = None, 1
        for lado, pinos in ROVER["pinos"].items():
            if list(pins) == pinos:
                self._lado = lado
            elif list(pins) == pinos[::-1]:
                self._lado, self._sentido = lado, -1      # fios trocados: gira ao contrário
        if self._lado is None:
            _avisar(f"não há motor nos pinos {tuple(pins)}. No Rover: direito "
                    f"{tuple(ROVER['pinos']['direito'])}, esquerdo {tuple(ROVER['pinos']['esquerdo'])}.")

    def set_movement(self, speed, direction="FORWARD"):
        super().set_movement(speed, direction)
        if self._lado:
            sentido = {"FORWARD": 1, "BACKWARD": -1, "STOP": 0}[self.direction] * self._sentido
            _ligacao.chamar("motor", lado=self._lado, potencia=self.speed * sentido)


# ---------- servos ----------

class PCAServos:
    """Placa PCA9685 simulada."""

    def __init__(self, address=0x40, bus=1, frequency=50):
        self.address = address

    def close(self, keep_channels=()):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


class Servo(VirtualServo):
    def __init__(self, pca, channel, *_pulsos, **_opcoes):
        super().__init__(channel, verbose=False)

    @property
    def angle(self):
        return self._angle

    @angle.setter
    def angle(self, degrees):
        VirtualServo.angle.fset(self, degrees)
        if self._channel == ROVER["servos"]["tilt"]:
            _ligacao.chamar("servo_tilt", angulo=self._angle)


class ContinuousServo(VirtualContinuousServo):
    def __init__(self, pca, channel, *_pulsos, **_opcoes):
        super().__init__(channel, verbose=False)

    @property
    def throttle(self):
        return self._throttle

    @throttle.setter
    def throttle(self, value):
        VirtualContinuousServo.throttle.fset(self, value)
        self._enviar()

    def detach(self):
        super().detach()
        self._enviar()

    def _enviar(self):
        if self._channel == ROVER["servos"]["pan"]:
            _ligacao.chamar("servo_pan", sinal=self._throttle)


# ---------- sensores ----------

class Lidar(LidarInterface):
    """TF-Luna que mede o mundo simulado."""

    def __init__(self, port="/dev/ttyAMA0", baudrate=115200, *_outros, **_opcoes):
        self.port, self.baudrate = port, baudrate
        self._aberto = False

    def start(self):
        self._aberto = True

    def stop(self):
        self._aberto = False

    def is_open(self):
        return self._aberto

    def is_responding(self):
        return self._aberto

    def get_read(self):
        return tuple(_ligacao.chamar("lidar")) if self._aberto else (-1, -1, -1)

    def get_distance(self, unit="cm"):
        fatores = {"cm": 1, "m": 0.01, "mm": 10}
        if unit not in fatores:
            raise ValueError(f"Unidade inválida '{unit}'. Use 'cm', 'm' ou 'mm'.")
        distancia, forca, _ = self.get_read()
        if distancia < 0 or forca < 100 or forca == 65535:
            return None
        return distancia * fatores[unit]


class MPU6050(ImuInterface):
    """Giroscópio que acompanha o giro do Rover simulado."""

    def __init__(self, *_posicionais, **_opcoes):
        self._ativo = False
        self._zero = 0.0

    def start(self):
        if not self._ativo:
            self._ativo = True
            try:
                self.calibrate()
            except ImuMoving:
                self._ativo = False
                raise

    def stop(self):
        self._ativo = False

    def is_responding(self):
        return self._ativo

    def _ler(self, campo):
        return _ligacao.chamar("imu")[campo] if self._ativo else None

    def calibrate(self, seconds=1.0):
        if not self._ativo:
            raise ImuNotStart("O giroscópio não foi iniciado. Chame start() primeiro.")
        if not self._ler("parado"):
            raise ImuMoving("O Rover se mexeu durante a calibração do giroscópio. Deixe-o parado.")
        self.reset_yaw()

    def get_gyro(self):
        giro = self._ler("giro")
        return None if giro is None else (0.0, 0.0, -giro)

    def get_acceleration(self):
        acel = self._ler("acel")
        return None if acel is None else tuple(acel)

    def get_temperature(self):
        return 30.0 if self._ativo else None

    def get_turn_rate(self):
        return self._ler("giro")

    def get_yaw(self):
        yaw = self._ler("yaw")
        return None if yaw is None else yaw - self._zero

    def reset_yaw(self):
        self._zero = self._ler("yaw") or 0.0


# ---------- câmera ----------

class AfCamera(CameraInterface):
    """Câmera do Rover (Arducam IMX519), com os métodos de `Camera` e de `AfCamera`."""

    def __init__(self, height, width, fps=30, index=0, format=None, horizontalFlip=False,
                 verticalFlip=False, afMode=AfModeEnum.Continuous, afSpeed=AfSpeedEnum.Normal):
        # As opções de espelhar compensam a montagem da câmera real. A simulada já está de pé.
        self.size, self.fps, self.index = (int(width), int(height)), fps, index
        self.format = parse_format(format)
        self.region_interest = None
        self.runing = False
        self.afMode, self.afSpeed = afMode, afSpeed
        self._lente = 1.0                    # dioptrias
        self._brilho, self._contraste, self._saturacao = 0.0, 1.0, 1.0
        self._proximo = 0.0
        self._desenhista = self._cenario = None

    def start(self):
        self.runing = True

    def stop(self):
        self.runing = False

    def cleanup(self):
        self.stop()

    def isRunning(self):
        return self.runing

    def _exigir(self):
        if not self.runing:
            raise CameraNotStart("Você não iniciou a câmera")

    def get_frame(self):
        self._exigir()
        # Como na câmera real, espera o próximo quadro
        agora = _ligacao.agora()
        if agora < self._proximo:
            _ligacao.dormir(self._proximo - agora)
        self._proximo = max(self._proximo, agora) + 1 / max(self.fps, 1)

        cena = _ligacao.chamar("cena")
        if cena["cenario"] != self._cenario:
            self._cenario = cena["cenario"]
            self._desenhista = Desenhista(ROVER, _ligacao.chamar("cenario"))
        frame = self._ajustar(self._focar(self._desenhista.desenhar(cena, *self.size), cena["frente"]))
        if self.region_interest is not None:
            frame = ProcessingImage.cutImage(frame, self.region_interest)
        return convert_frame(frame, self.format)

    def _focar(self, frame, distancia):
        """Desfoca a imagem quando a lente está longe da distância do que há à frente."""
        ideal = 1 / max(distancia, 0.08)
        if self.afMode == AfModeEnum.Continuous:
            self._lente = ideal
            return frame
        desvio = abs(self._lente - ideal) * self.size[0] / 640
        return cv2.GaussianBlur(frame, (0, 0), desvio) if desvio > 0.6 else frame

    def _ajustar(self, frame):
        if (self._brilho, self._contraste, self._saturacao) == (0, 1, 1):
            return frame
        img = frame.astype(np.float32)
        if self._saturacao != 1:
            cinza = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)[..., None]
            img = cinza + (img - cinza) * self._saturacao
        img = (img - 128) * self._contraste + 128 + 255 * self._brilho
        return np.clip(img, 0, 255).astype(np.uint8)

    def get_frame_time(self):
        import time
        return self.get_frame(), time.time()

    def set_format(self, format):
        self.format = parse_format(format)

    def set_FPS(self, fps):
        self.fps = fps

    def set_exposure(self, expousure_us, gain):
        pass

    def enable_exposure(self):
        pass

    def set_brightness(self, brightness=0.0):
        if not -1 <= brightness <= 1:
            raise ValueError("O valor para o brilho deve ser um float no intervalo [-1.0, 1.0]")
        self._brilho = brightness

    def set_contrast(self, contrast=1):
        if not 0 <= contrast <= 32:
            raise ValueError("O valor do contrast deve ser um float no intervalo [0, 32]")
        self._contraste = contrast

    def set_saturation(self, saturation):
        if not 0 <= saturation <= 32:
            raise ValueError("O valor da saturação deve ser um float no intervalo [0, 32]")
        self._saturacao = saturation

    def set_region_interest(self, region_interest):
        self.region_interest = region_interest

    def clear_region_interest(self):
        self.region_interest = None

    def metadata(self):
        return {"ExposureTime": 10000, "AnalogueGain": 1.0, "LensPosition": self._lente, "Lux": 400.0}

    def get_picture(self, file):
        self._exigir()
        while True:
            frame = self.get_frame()
            cv2.imshow("Frame", frame)
            if cv2.waitKey(10) & 0xFF == ord("s"):
                cv2.imwrite(file, frame)
                break
        cv2.destroyAllWindows()

    def get_video(self, file, t, preview=True):
        raise NotImplementedError("O simulador não grava vídeo H.264. Use get_frame() e cv2.VideoWriter.")

    # Foco

    def has_autofocus(self):
        return True

    def autofocus_cycle(self):
        self._exigir()
        self.afMode = AfModeEnum.Auto
        self._lente = 1 / max(_ligacao.chamar("cena")["frente"], 0.08)

    def stop_autofocus_cycle(self):
        self._exigir()
        if self.afMode != AfModeEnum.Auto:
            raise AutofocusModeInvalid("O método stop_autofocus exige que a câmera esteja no modo de autofocus: Auto")

    def set_focus_position(self, position):
        self._exigir()
        if position < 0:
            raise ValueError("A posição para o foco deve ser positiva")
        self.afMode, self._lente = AfModeEnum.Manual, float(position)

    def set_afMode(self, mode):
        self._exigir()
        self.afMode = mode

    def set_afSpeed(self, speed):
        self._exigir()
        self.afSpeed = speed

    def lock_focus(self):
        self.set_afMode(AfModeEnum.Manual)

    def unlock_focus(self):
        self.set_afMode(AfModeEnum.Continuous)

    def focus_time(self, duration=5):
        self.unlock_focus()
        _ligacao.dormir(duration)
        self.lock_focus()


# ---------- janelas do OpenCV ----------

class Janelas:
    """cv2.imshow() e companhia, mostradas na página do simulador em vez de em janelas do sistema."""

    def __init__(self):
        self._enviada = {}
        self._controles = {}        # (controle, janela) -> [valor, função]

    def imshow(self, nome, imagem):
        if imagem is None or not getattr(imagem, "size", 0):
            raise cv2.error(f"imshow('{nome}'): a imagem está vazia. A câmera devolveu um frame?")
        # A página mostra até 20 quadros por segundo; enviar mais só atrasaria o programa
        agora = _real()
        if agora - self._enviada.get(nome, -math.inf) < 0.05:
            return
        self._enviada[nome] = agora
        img = np.asarray(imagem)
        if img.dtype != np.uint8:
            img = np.clip(img * 255 if img.dtype.kind == "f" else img, 0, 255).astype(np.uint8)
        maior = max(img.shape[:2])
        if maior > 800:
            img = cv2.resize(img, None, fx=800 / maior, fy=800 / maior, interpolation=cv2.INTER_AREA)
        ok, jpg = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 80])
        if ok:
            _ligacao.chamar("janela", jpg.tobytes(), nome=str(nome))

    def waitKey(self, delay=0):
        fim = _ligacao.agora() + delay / 1000 if delay > 0 else math.inf
        while True:
            r = _ligacao.chamar("tecla")
            for (controle, janela), item in self._controles.items():
                valor = r["controles"].get(janela, {}).get(controle)
                if valor is not None and valor != item[0]:
                    item[0] = valor
                    item[1](valor)
            if r["tecla"] is not None:
                return r["tecla"]
            falta = fim - _ligacao.agora()
            if falta <= 0:
                return -1
            _ligacao.dormir(min(falta, 0.02))

    def namedWindow(self, nome, *_opcoes):
        _ligacao.chamar("janela", nome=str(nome))

    def createTrackbar(self, controle, janela, valor, maximo, funcao=None):
        valor = 0 if valor is None else int(valor)
        self._controles[controle, janela] = [valor, funcao or (lambda _: None)]
        _ligacao.chamar("controle", janela=janela, nome=controle, valor=valor, maximo=int(maximo))

    def getTrackbarPos(self, controle, janela):
        item = self._controles.get((controle, janela))
        if item is None:
            return -1
        return _ligacao.chamar("tecla", espiar=True)["controles"].get(janela, {}).get(controle, item[0])

    def setTrackbarPos(self, controle, janela, valor):
        if (controle, janela) in self._controles:
            self._controles[controle, janela][0] = int(valor)
            _ligacao.chamar("controle", janela=janela, nome=controle, valor=int(valor))

    def destroyWindow(self, nome):
        self._enviada.pop(nome, None)
        for chave in [c for c in self._controles if c[1] == nome]:
            del self._controles[chave]
        _ligacao.chamar("fechar_janela", nome=str(nome))

    def destroyAllWindows(self):
        self._enviada.clear()
        self._controles.clear()
        _ligacao.chamar("fechar_janela", nome=None)

    def getWindowProperty(self, nome, _propriedade):
        return 1.0 if nome in self._enviada else -1.0

    def instalar(self):
        for nome in ("imshow", "waitKey", "namedWindow", "createTrackbar", "getTrackbarPos", "setTrackbarPos",
                     "destroyWindow", "destroyAllWindows", "getWindowProperty"):
            setattr(cv2, nome, getattr(self, nome))
        cv2.waitKeyEx = self.waitKey
        for nome in ("setMouseCallback", "resizeWindow", "moveWindow", "setWindowProperty", "setWindowTitle"):
            setattr(cv2, nome, lambda *a, **k: None)


# ---------- troca dos drivers ----------

P = "roverlib.plugins."
TROCAS = {
    MotorDriver: [(P + "motor.motor_driver", "MotorDriver"), (P + "motor", "MotorDriver"),
                  (P + "base.l298n", "MotorDriver")],
    PCAServos: [(P + "PCAServos.servos", "PCAServos"), (P + "PCAServos", "PCAServos")],
    Servo: [(P + "PCAServos.servos", "Servo"), (P + "PCAServos", "Servo")],
    ContinuousServo: [(P + "PCAServos.servos", "ContinuousServo"), (P + "PCAServos", "ContinuousServo")],
    Lidar: [(P + "lidar.lidar", "Lidar"), (P + "lidar", "Lidar")],
    MPU6050: [(P + "imu.mpu6050", "MPU6050"), (P + "imu", "MPU6050")],
    AfCamera: [(P + "camera.camera", "Camera"), (P + "camera", "Camera"),
               (P + "camera.auto_focus", "AfCamera"), (P + "camera", "AfCamera"),
               (P + "camera.factory", "AfCamera")],
}
# Funções e indicadores que decidem entre o componente real e o simulado da RoverLib
SEMPRE_REAL = [("roverlib.utils.simulation", "resolve_simulate"), (P + "base.l298n", "resolve_simulate"),
               ("roverlib.modules.pan_tilt.pan_tilt", "resolve_simulate")]
DISPONIVEL = [(P + "camera.factory", "picamera_available"), (P + "camera", "picamera_available")]
INDICADORES = [(P + "motor", "HARDWARE_AVAILABLE"), (P + "PCAServos", "HARDWARE_AVAILABLE"),
               (P + "PCAServos", "PCA_AVAILABLE"), (P + "lidar", "HARDWARE_AVAILABLE"),
               (P + "imu", "HARDWARE_AVAILABLE"), (P + "camera", "HARDWARE_AVAILABLE")]


def _trocar(modulo, nome, valor):
    alvo = importlib.import_module(modulo)
    if not hasattr(alvo, nome):
        raise RuntimeError(f"Esta versão da RoverLib não tem {modulo}.{nome}. "
                           "Atualize simulador/rover_sim/dispositivos.py.")
    setattr(alvo, nome, valor)


def instalar(ligacao, janelas_na_pagina=True):
    """Liga a RoverLib ao simulador. Chame antes de importar o programa do aluno."""
    global _ligacao
    _ligacao = ligacao
    for classe, lugares in TROCAS.items():
        for modulo, nome in lugares:
            _trocar(modulo, nome, classe)
    for modulo, nome in SEMPRE_REAL:
        _trocar(modulo, nome, lambda *a, **k: False)
    for modulo, nome in DISPONIVEL:
        _trocar(modulo, nome, lambda: True)
    for modulo, nome in INDICADORES:
        _trocar(modulo, nome, True)
    if janelas_na_pagina:
        Janelas().instalar()


def _real():
    from .ligacao import _monotonico
    return _monotonico()
