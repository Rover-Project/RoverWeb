"""Dirige pelo teclado: w, a, s, d. Espaço para, q sai. Clique na imagem antes de usar as teclas."""
from pathlib import Path

import cv2

from roverlib import Rover

CONFIG = Path(__file__).resolve().parents[1] / "config.yaml"

with Rover.from_config(CONFIG) as rover:
    while True:
        cv2.imshow("Camera", rover.camera.get_frame())
        tecla = cv2.waitKey(1) & 0xFF
        if tecla == ord("w"):
            rover.move.forward(60)
        elif tecla == ord("s"):
            rover.move.backward(60)
        elif tecla == ord("a"):
            rover.move.turn_left(50)
        elif tecla == ord("d"):
            rover.move.turn_right(50)
        elif tecla == ord(" "):
            rover.move.stop()
        elif tecla == ord("q"):
            break
