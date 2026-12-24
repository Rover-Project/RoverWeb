"""
Executa um programa do aluno dentro do simulador. É chamado pelo servidor, e não diretamente.

    python executar.py programa.py
"""
import os
import runpy
import signal
import sys
import traceback
from pathlib import Path


def main():
    signal.signal(signal.SIGINT, signal.default_int_handler)
    arquivo = str(Path(sys.argv[1]).resolve())
    porta, chave = int(os.environ.pop("ROVER_SIM_PORTA")), os.environ.pop("ROVER_SIM_CHAVE")

    simulador = Path(__file__).resolve().parents[1]
    sys.path[0] = str(simulador)
    from rover_sim import achar_roverlib
    achar_roverlib()
    from rover_sim.ligacao import Ligacao
    ligacao = Ligacao(porta, chave)
    ligacao.instalar_relogio()                # antes de a RoverLib importar o módulo time
    from rover_sim import dispositivos
    dispositivos.instalar(ligacao, os.environ.get("ROVER_SIM_JANELAS") != "sistema")

    # A partir daqui, tudo se parece com `python programa.py`
    sys.path[0] = str(Path(arquivo).parent)
    sys.argv = [arquivo]
    try:
        runpy.run_path(arquivo, run_name="__main__")
    except KeyboardInterrupt:
        print("Programa interrompido.")
        return 130
    except Exception as erro:
        # Mostra só a parte do erro que está no programa e na RoverLib
        tb = erro.__traceback__
        while tb is not None and (tb.tb_frame.f_code.co_filename == __file__
                                  or "runpy" in tb.tb_frame.f_code.co_filename):
            tb = tb.tb_next
        traceback.print_exception(type(erro), erro, tb)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
