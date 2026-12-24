"""Segue a linha branca com a câmera inclinada para o chão. Cenário: Pista: seguir linha."""
from pathlib import Path

import cv2

from roverlib import PID, Rover, VisionModule

CONFIG = Path(__file__).resolve().parents[1] / "config.yaml"
VELOCIDADE = 35

with Rover.from_config(CONFIG) as rover:
    rover.pan_tilt.tilt_to(65)                # olha para baixo
    visao = VisionModule((640, 480))
    pid = PID(kp=70, ki=0, kd=0)

    while True:
        frame = rover.camera.get_frame()
        desvio, marcado = visao.process_frame_for_line_following(frame)
        correcao = pid.controller_P(desvio)   # desvio > 0: linha à direita
        rover.move.move(speed_right=VELOCIDADE - correcao, speed_left=VELOCIDADE + correcao)

        cv2.imshow("Linha", marcado)
        if cv2.waitKey(1) & 0xFF == ord("q"):
            break
