"""Percorre um quadrado, usando o giroscópio para acertar os cantos. Cenário: Espaço livre."""
import time
from pathlib import Path

from roverlib import Rover

CONFIG = Path(__file__).resolve().parents[1] / "config.yaml"


def girar(rover, graus, velocidade=40):
    """Gira para a direita até o giroscópio medir o ângulo pedido."""
    rover.imu.reset_yaw()
    rover.move.turn_right(velocidade)
    while rover.imu.get_yaw() < graus - 3:    # o Rover ainda gira um pouco depois de parar
        time.sleep(0.01)
    rover.move.stop()
    time.sleep(0.4)
    print(f"  girou {rover.imu.get_yaw():.1f} graus")


with Rover.from_config(CONFIG) as rover:
    for lado in range(4):
        print("Lado", lado + 1)
        rover.move.forward(60, duration=4)
        girar(rover, 90)
