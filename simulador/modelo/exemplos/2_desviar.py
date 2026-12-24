"""Anda sem bater: gira quando o Lidar vê algo perto. Cenários: Sala com obstáculos, Labirinto."""
import time
from pathlib import Path

from roverlib import Rover

CONFIG = Path(__file__).resolve().parents[1] / "config.yaml"
PERTO = 40      # cm: começa a girar
LIVRE = 70      # cm: volta a andar

with Rover.from_config(CONFIG) as rover:
    girando = False
    while True:
        distancia = rover.lidar.get_distance()
        if distancia is None:                 # sem leitura confiável: não arrisca
            rover.move.stop()
        elif girando and distancia > LIVRE:
            girando = False
        elif not girando and distancia < PERTO:
            girando = True
            print(f"Obstáculo a {distancia} cm")

        if distancia is not None:
            if girando:
                rover.move.turn_right(45)
            else:
                rover.move.forward(60)
        time.sleep(0.05)
