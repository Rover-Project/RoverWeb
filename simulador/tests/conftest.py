import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rover_sim import achar_roverlib  # noqa: E402

achar_roverlib()
