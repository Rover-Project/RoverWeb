"""Simulador do Rover: mundo virtual, câmera, servidor e dispositivos simulados."""
from pathlib import Path

PASTA = Path(__file__).resolve().parents[1]      # simulador/


def achar_roverlib():
    """Usa a RoverLib instalada ou, sem ela, o clone em uma pasta vizinha (../RoverLib)."""
    import importlib.util
    import sys
    if importlib.util.find_spec("roverlib") is None:
        sys.path.append(str(PASTA.parents[1] / "RoverLib" / "src"))
