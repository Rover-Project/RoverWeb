"""
Simulador do Rover: programe e teste no navegador, sem o robô.

    python simulador                      abre o projeto de exemplo
    python simulador meu_projeto          abre um projeto (por exemplo, criado com `rover new`)
    python simulador ../RoverLib/examples/lineDetect --cenario 5_estrada
"""
import argparse
import shutil
import sys
import webbrowser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from rover_sim import PASTA, achar_roverlib  # noqa: E402


def main():
    analisador = argparse.ArgumentParser(prog="python simulador", description="Simulador do Rover no navegador.")
    analisador.add_argument("projeto", nargs="?", help="pasta do projeto ou arquivo .py (padrão: simulador/projeto)")
    analisador.add_argument("--cenario", default=None, help="cenário inicial, por exemplo 2_sala")
    analisador.add_argument("--porta", type=int, default=8000)
    analisador.add_argument("--sem-navegador", action="store_true", help="só mostra o endereço, sem abrir a página")
    analisador.add_argument("--janelas-do-sistema", action="store_true",
                            help="mostra cv2.imshow() em janelas comuns, e não na página")
    opcoes = analisador.parse_args()

    achar_roverlib()
    try:
        import cv2  # noqa: F401
        import roverlib.rover  # noqa: F401
    except ImportError as erro:
        sys.exit(f"Falta uma dependência ({erro}).\nInstale a RoverLib neste Python:  "
                 f"{sys.executable} -m pip install ../RoverLib")

    if opcoes.projeto is None:
        projeto = PASTA / "projeto"
        if not projeto.exists():
            shutil.copytree(PASTA / "modelo", projeto)
    else:
        projeto = Path(opcoes.projeto)
        if not projeto.exists():
            analisador.error(f"não encontrei '{projeto}'")

    from rover_sim.servidor import Simulador, criar_servidor
    try:
        sim = Simulador(projeto, opcoes.cenario or ("2_sala" if opcoes.projeto is None else "1_vazio"),
                        opcoes.janelas_do_sistema)
    except ValueError as erro:
        analisador.error(str(erro))
    servidor, endereco = criar_servidor(sim, opcoes.porta)
    print(f"Simulador do Rover\n  projeto:  {sim.projeto}\n  endereço: {endereco}\n\nCtrl+C para fechar.", flush=True)
    if not opcoes.sem_navegador:
        webbrowser.open(endereco)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nFechando o simulador...")
    finally:
        sim.encerrar()


if __name__ == "__main__":
    main()
