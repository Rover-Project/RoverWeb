"""Procura a bola vermelha, anda até ela e para. Cenários: Sala com obstáculos, Bola em movimento."""
from pathlib import Path

import cv2

from roverlib import ProcessingImage, Rover

CONFIG = Path(__file__).resolve().parents[1] / "config.yaml"
AREA_MINIMA = 150        # pixels: menos que isso é ruído
AREA_PERTO = 0.05        # fração da imagem: a bola está perto

with Rover.from_config(CONFIG) as rover:
    while True:
        frame = rover.camera.get_frame()
        mascara = ProcessingImage.color_segmentation(frame)
        m = cv2.moments(mascara, binaryImage=True)

        if m["m00"] < AREA_MINIMA:
            estado = "procurando"
            rover.move.turn_left(35)
        elif m["m00"] / mascara.size > AREA_PERTO:
            estado = "cheguei"
            rover.move.stop()
        else:
            estado = "indo"
            largura = mascara.shape[1]
            erro = (m["m10"] / m["m00"] - largura / 2) / (largura / 2)     # -1 (esquerda) a 1 (direita)
            rover.move.move(speed_right=35 - 50 * erro, speed_left=35 + 50 * erro)

        cv2.putText(frame, estado, (10, 35), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 200, 0), 2)
        cv2.imshow("Camera", frame)
        cv2.imshow("Mascara", mascara)
        if cv2.waitKey(1) & 0xFF == ord("q"):
            break
