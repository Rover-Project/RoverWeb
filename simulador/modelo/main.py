"""
Seu programa. Clique em "Executar" para rodar no Rover simulado.
Para o Rover real, copie esta pasta para a Raspberry Pi: o código é o mesmo.
"""
from pathlib import Path

from roverlib import Rover

CONFIG = Path(__file__).parent / "config.yaml"

with Rover.from_config(CONFIG) as rover:
    print("Distância à frente:", rover.lidar.get_distance(), "cm")

    rover.move.forward(speed=50, duration=2)
    rover.move.turn_degrees(90)              # positivo: direita
    rover.move.forward(speed=50, duration=2)

    print(f"O Rover girou {rover.imu.get_yaw():.0f} graus")
