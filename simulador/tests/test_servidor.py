"""O servidor executa código, então só a página aberta com a chave pode usá-lo."""
import http.client
import json
import threading
from urllib.parse import parse_qs, urlsplit

import pytest

from rover_sim.servidor import Simulador, criar_servidor


@pytest.fixture
def servidor(tmp_path):
    projeto = tmp_path / "projeto"
    projeto.mkdir()
    (projeto / "main.py").write_text("print('oi')\n")
    (tmp_path / "segredo.txt").write_text("segredo")
    sim = Simulador(projeto)
    servidor, endereco = criar_servidor(sim, 0)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    chave = parse_qs(urlsplit(endereco).query)["chave"][0]
    porta = servidor.server_port

    def pedir(metodo, caminho, dados=None, com_chave=True, **cabecalhos):
        c = http.client.HTTPConnection("127.0.0.1", porta, timeout=5)
        if com_chave:
            cabecalhos["Cookie"] = f"rover_sim_{porta}={chave}"
        c.request(metodo, caminho, None if dados is None else json.dumps(dados),
                  {k.replace("_", "-"): v for k, v in cabecalhos.items()})
        r = c.getresponse()
        corpo = r.read()
        c.close()
        return r, corpo
    pedir.sim, pedir.chave = sim, chave
    yield pedir
    sim.encerrar()
    servidor.shutdown()
    servidor.server_close()


def test_chave_vira_cookie(servidor):
    r, _ = servidor("GET", f"/?chave={servidor.chave}", com_chave=False)
    assert r.status == 303 and "HttpOnly; SameSite=Strict" in r.getheader("Set-Cookie")
    assert servidor("GET", "/?chave=errada", com_chave=False)[0].status == 403
    assert b"EventSource" in servidor("GET", "/app.js")[1]


@pytest.mark.parametrize("pedido", [
    {"com_chave": False}, {"Origin": "http://site.exemplo"}, {"Host": "site.exemplo"},
    {"Origin": "http://127.0.0.1:1"},
])
def test_recusa_estranhos(servidor, pedido):
    assert servidor("POST", "/api/executar", {"arquivo": "main.py"}, **pedido)[0].status == 403
    assert servidor("GET", "/api/arquivo?nome=main.py", **pedido)[0].status == 403
    assert not servidor.sim.programa.rodando


@pytest.mark.parametrize("nome", ["../segredo.txt", "/etc/passwd", "main.sh", "..%2Fsegredo.txt"])
def test_nao_sai_da_pasta_do_projeto(servidor, nome):
    r, corpo = servidor("GET", f"/api/arquivo?nome={nome}")
    assert r.status == 403 and b"segredo" not in corpo
    assert servidor("POST", "/api/salvar", {"nome": "../novo.py", "texto": "", "versao": None})[0].status == 403


def test_nao_serve_arquivos_fora_da_pagina(servidor):
    assert servidor("GET", "/../rover.json")[0].status == 404
    assert servidor("GET", "/vendor/three.module.js")[0].status == 200


def test_salvar_e_conflito(servidor):
    versao = json.loads(servidor("GET", "/api/arquivo?nome=main.py")[1])["versao"]
    r, corpo = servidor("POST", "/api/salvar", {"nome": "main.py", "texto": "x = 1\n", "versao": versao})
    assert r.status == 200
    r, corpo = servidor("POST", "/api/salvar", {"nome": "main.py", "texto": "x = 2\n", "versao": versao})
    assert r.status == 409 and json.loads(corpo)["conflito"]
    assert servidor("POST", "/api/salvar", {"nome": "main.py", "texto": "", "versao": None})[0].status == 409
    assert (servidor.sim.projeto / "main.py").read_text() == "x = 1\n"


def test_pedidos_invalidos_nao_derrubam(servidor):
    for caminho, dados in (("objeto", {"tipo": "bola"}), ("objeto", {"id": 99, "x": 1}), ("rover", {}),
                           ("ajustes", {"nada": 1}), ("relogio", {"velocidade": 9}), ("cenario", {"nome": "../x"}),
                           ("cenario", {"dados": {"tamanho": [1]}}), ("controle", {"direito": "x"}), ("nada", {})):
        r, corpo = servidor("POST", "/api/" + caminho, dados)
        assert r.status == 400 and json.loads(corpo)["erro"], caminho
    assert servidor("GET", "/api/camera.jpg")[1][:2] == b"\xff\xd8"
