"""Execução do programa do aluno em um processo separado, ligado ao mundo simulado."""
import codecs
import hmac
import os
import secrets
import signal
import socket
import subprocess
import sys
import threading
import time
from collections import deque
from pathlib import Path

from .protocolo import enviar, receber

LIMITE_TEXTO = 200_000       # caracteres guardados do terminal


class Terminal:
    """Texto impresso pelo programa, numerado para cada página buscar só o que falta."""

    def __init__(self):
        self._trava = threading.Lock()
        self._partes = deque()
        self._tamanho = 0
        self.total = 0

    def escrever(self, texto, tipo="saida"):
        with self._trava:
            self.total += 1
            self._partes.append((self.total, tipo, texto))
            self._tamanho += len(texto)
            while self._tamanho > LIMITE_TEXTO and len(self._partes) > 1:
                self._tamanho -= len(self._partes.popleft()[2])

    def desde(self, numero):
        with self._trava:
            return [p for p in self._partes if p[0] > numero]


class Programa:
    def __init__(self, mundo, janelas_do_sistema=False):
        self.mundo = mundo
        self.terminal = Terminal()
        self.janelas_do_sistema = janelas_do_sistema
        self._trava = threading.RLock()
        self._processo = None
        self._parando = False
        self.arquivo = None
        self.codigo = None                   # código de saída da última execução
        self._limpar()

        self._chave = secrets.token_hex(16)
        self._servidor = socket.create_server(("127.0.0.1", 0))
        self.porta = self._servidor.getsockname()[1]
        threading.Thread(target=self._aceitar, daemon=True).start()

    def _limpar(self):
        self.janelas = {}                    # nome -> {"jpg", "versao", "controles"}
        self.teclas = deque(maxlen=20)

    @property
    def rodando(self):
        return self._processo is not None

    def estado(self):
        with self._trava:
            return {
                "rodando": self.rodando, "parando": self._parando, "arquivo": self.arquivo, "codigo": self.codigo,
                "janelas": [{"nome": n, "versao": j["versao"],
                             "controles": [{"nome": c, **v} for c, v in j["controles"].items()]}
                            for n, j in self.janelas.items()],
            }

    # ---------- iniciar e parar ----------

    def iniciar(self, arquivo, pasta):
        with self._trava:
            if self.rodando:
                raise RuntimeError("Já há um programa em execução. Pare-o primeiro.")
            self._limpar()
            self._chave = secrets.token_hex(16)     # uma chave por execução
            self._parando, self.codigo = False, None
            self.arquivo = str(Path(arquivo).relative_to(pasta).as_posix())
            ambiente = {**os.environ, "ROVER_SIM_PORTA": str(self.porta), "ROVER_SIM_CHAVE": self._chave,
                        "PYTHONIOENCODING": "utf-8", "PYTHONUNBUFFERED": "1"}
            ambiente.pop("ROVER_SIMULATE", None)
            if self.janelas_do_sistema:
                ambiente["ROVER_SIM_JANELAS"] = "sistema"
            self.terminal.escrever(f"▶ {self.arquivo}\n", "aviso")
            self._processo = subprocess.Popen(
                [sys.executable, str(Path(__file__).with_name("executar.py")), str(arquivo)],
                cwd=pasta, env=ambiente, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, start_new_session=True)
            threading.Thread(target=self._acompanhar, args=(self._processo,), daemon=True).start()

    def _acompanhar(self, processo):
        decodificar = codecs.getincrementaldecoder("utf-8")("replace").decode
        while parte := os.read(processo.stdout.fileno(), 65536):
            self.terminal.escrever(decodificar(parte))
            time.sleep(0.01)                 # junta a saída de laços que imprimem sem parar
        codigo = processo.wait()
        with self._trava:
            self._processo = None
            self.codigo = codigo
            parado, self._parando = self._parando, False
            self.janelas = {}
        # Um programa que não chamou cleanup() deixaria o Rover andando sozinho
        self.mundo.parar()
        if parado:
            self.terminal.escrever("■ programa parado\n", "aviso")
        elif codigo:
            self.terminal.escrever(f"■ terminou com erro (código {codigo})\n", "erro")
        else:
            self.terminal.escrever("■ terminou\n", "aviso")

    def parar(self):
        """Pede ao programa para terminar (Ctrl+C) e, se ele não obedecer, encerra o processo."""
        with self._trava:
            processo = self._processo
            if processo is None:
                return
            if self._parando:
                processo.kill()              # segundo clique: não espera
                return
            self._parando = True
            if os.name == "posix":           # no Windows, o pedido vai pela ligação
                processo.send_signal(signal.SIGINT)
        self.mundo.relogio.mudar(pausado=False)      # o cleanup() pode precisar esperar

        def insistir():
            try:
                processo.wait(4)
            except subprocess.TimeoutExpired:
                processo.kill()
        threading.Thread(target=insistir, daemon=True).start()

    def encerrar(self):
        self.parar()
        processo = self._processo
        if processo is not None:
            try:
                processo.wait(5)
            except subprocess.TimeoutExpired:
                processo.kill()

    def digitar(self, texto):
        with self._trava:
            if self._processo is None:
                raise RuntimeError("Nenhum programa em execução.")
            self._processo.stdin.write((texto + "\n").encode())
            self._processo.stdin.flush()
        self.terminal.escrever(texto + "\n", "entrada")

    # ---------- pedidos do programa ----------

    def _aceitar(self):
        while True:
            conexao, _ = self._servidor.accept()
            conexao.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            threading.Thread(target=self._atender, args=(conexao,), daemon=True).start()

    def _atender(self, conexao):
        with conexao:
            try:
                conexao.settimeout(5)
                ola, _ = receber(conexao)
                if not hmac.compare_digest(str(ola.get("chave", "")), self._chave):
                    return
                conexao.settimeout(None)
                while True:
                    pedido, anexo = receber(conexao)
                    relogio = self.mundo.relogio
                    resposta = {}
                    try:
                        resposta["r"] = self._responder(pedido, anexo)
                    except Exception as erro:
                        resposta["erro"] = str(erro)
                    resposta["relogio"] = [relogio.agora(), relogio.ritmo]
                    if self._parando and os.name != "posix":
                        resposta["parar"] = True
                    enviar(conexao, resposta)
            except (OSError, ValueError):
                pass                         # o programa terminou

    def _responder(self, pedido, anexo):
        op, mundo = pedido["op"], self.mundo
        if op == "relogio":
            return None
        if op == "motor":
            return mundo.motor(pedido["lado"], pedido["potencia"])
        if op == "servo_pan":
            return mundo.servo_pan(pedido["sinal"])
        if op == "servo_tilt":
            return mundo.servo_tilt(pedido["angulo"])
        if op == "lidar":
            return mundo.lidar()
        if op == "imu":
            return mundo.imu()
        if op == "cena":
            return mundo.cena()
        if op == "cenario":
            return mundo.cenario
        with self._trava:
            if op == "tecla":
                tecla = None if pedido.get("espiar") or not self.teclas else self.teclas.popleft()
                return {"tecla": tecla, "controles": {
                    n: {c: v["valor"] for c, v in j["controles"].items()} for n, j in self.janelas.items()}}
            if op == "fechar_janela":
                if pedido["nome"] is None:
                    self.janelas = {}
                else:
                    self.janelas.pop(pedido["nome"], None)
                return None
            if op == "janela":
                janela = self._janela(pedido["nome"])
                if anexo:
                    janela["jpg"] = anexo
                    janela["versao"] += 1
                return None
            if op == "controle":
                controles = self._janela(pedido["janela"])["controles"]
                maximo = pedido.get("maximo") or controles.get(pedido["nome"], {}).get("maximo", 100)
                controles[pedido["nome"]] = {"valor": max(0, min(pedido["valor"], maximo)), "maximo": maximo}
                return None
        raise ValueError(f"operação desconhecida: {op}")

    def _janela(self, nome):
        return self.janelas.setdefault(nome, {"jpg": None, "versao": 0, "controles": {}})

    def mudar_controle(self, janela, nome, valor):
        with self._trava:
            controle = self.janelas.get(janela, {}).get("controles", {}).get(nome)
            if controle is not None:
                controle["valor"] = max(0, min(int(valor), controle["maximo"]))
