"""
Lado do programa do aluno: fala com o simulador e faz o programa seguir o relógio dele.

Com a simulação pausada ou em câmera lenta, `time.sleep()`, `time.monotonic()` e `time.time()`
também pausam ou desaceleram. Assim, "andar por 2 segundos" percorre sempre a mesma distância.
"""
import _thread
import os
import socket
import sys
import threading
import time

from .protocolo import enviar, receber

_dormir, _monotonico, _hora = time.sleep, time.monotonic, time.time


class Ligacao:
    def __init__(self, porta, chave):
        self._sock = socket.create_connection(("127.0.0.1", porta), timeout=5)
        self._sock.settimeout(None)
        self._sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self._trava = threading.Lock()
        self._sim, self._real, self._ritmo, self._ultimo = 0.0, _monotonico(), 1.0, 0.0
        self._interrompido = False
        enviar(self._sock, {"chave": chave})
        self.chamar("relogio")
        threading.Thread(target=self._acompanhar, daemon=True).start()

    def chamar(self, op, _anexo=b"", **dados):
        try:
            with self._trava:
                enviar(self._sock, {"op": op, **dados}, _anexo)
                resposta, _ = receber(self._sock)
                self._sim, self._ritmo = resposta["relogio"]
                self._real = _monotonico()
        except OSError:
            sys.stderr.write("\nO simulador foi fechado. Encerrando o programa.\n")
            sys.stderr.flush()
            os._exit(1)
        if resposta.get("parar") and not self._interrompido:
            self._interrompido = True
            _thread.interrupt_main()         # o mesmo que Ctrl+C
        if "erro" in resposta:
            raise RuntimeError(resposta["erro"])
        return resposta.get("r")

    def _acompanhar(self):
        while True:
            _dormir(0.04)
            self.chamar("relogio")

    # ---------- relógio ----------

    def agora(self):
        t = self._sim + (_monotonico() - self._real) * self._ritmo
        self._ultimo = max(self._ultimo, t)      # nunca anda para trás
        return self._ultimo

    def dormir(self, segundos):
        if segundos < 0:
            raise ValueError("sleep length must be non-negative")
        fim = self.agora() + segundos
        if segundos == 0:
            _dormir(0)
        while (falta := fim - self.agora()) > 0:
            _dormir(min(falta / self._ritmo, 0.03) if self._ritmo else 0.03)

    def instalar_relogio(self):
        base_hora = _hora() - self.agora()
        time.sleep = self.dormir
        time.monotonic = time.perf_counter = self.agora
        time.time = lambda: base_hora + self.agora()
        ligacao = self

        class Timer(threading.Timer):
            """threading.Timer que respeita o relógio da simulação."""

            def run(self):
                fim = ligacao.agora() + self.interval
                while (falta := fim - ligacao.agora()) > 0:
                    espera = min(falta / ligacao._ritmo, 0.03) if ligacao._ritmo else 0.03
                    if self.finished.wait(espera):
                        return
                if not self.finished.is_set():
                    self.function(*self.args, **self.kwargs)
                self.finished.set()

        threading.Timer = Timer
