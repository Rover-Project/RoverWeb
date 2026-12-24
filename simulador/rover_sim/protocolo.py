"""
Conversa entre o servidor do simulador e o programa do aluno, por um socket local.

Cada mensagem é um JSON, seguido (se houver) de uma imagem. A primeira mensagem do programa traz a
chave da execução, para que nenhum outro programa do computador comande a simulação.
"""
import json
import struct

_CABECALHO = struct.Struct("!II")
_LIMITE = 64 * 1024 * 1024


def enviar(sock, dados, anexo=b""):
    corpo = json.dumps(dados).encode()
    sock.sendall(_CABECALHO.pack(len(corpo), len(anexo)) + corpo + anexo)


def _ler(sock, quantidade):
    partes = bytearray()
    while len(partes) < quantidade:
        parte = sock.recv(min(quantidade - len(partes), 1 << 20))
        if not parte:
            raise ConnectionError("conexão encerrada")
        partes += parte
    return bytes(partes)


def receber(sock):
    n, m = _CABECALHO.unpack(_ler(sock, _CABECALHO.size))
    if n > _LIMITE or m > _LIMITE:
        raise ConnectionError("mensagem grande demais")
    return json.loads(_ler(sock, n)), _ler(sock, m)
