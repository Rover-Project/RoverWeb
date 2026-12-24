"""
Servidor da página do simulador (só biblioteca padrão), acessível apenas deste computador.

A página executa código Python, então ninguém mais pode usá-la: o servidor só escuta em 127.0.0.1, exige
um cookie obtido pelo endereço com `?chave=` que aparece no terminal e recusa pedidos de outros sites.
"""
import hashlib
import hmac
import json
import os
import secrets
import tempfile
import threading
import time
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlsplit

import cv2

from . import PASTA
from .camera import Desenhista
from .mundo import ErroDeCenario, Mundo
from .programa import Programa

WEB = PASTA / "web"
CENARIOS = PASTA / "cenarios"
TIPOS = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".css": "text/css; charset=utf-8", ".txt": "text/plain; charset=utf-8", ".svg": "image/svg+xml"}
EDITAVEIS = (".py", ".yaml", ".yml", ".md", ".txt", ".json")
IGNORAR = {"__pycache__", "venv", "node_modules", "build", "dist", "saida"}
LIMITE_PEDIDO = 2_000_000


class Conflito(Exception):
    """O arquivo mudou no disco depois de aberto na página."""


class Simulador:
    """Junta o mundo, o programa do aluno, a câmera da página e os arquivos do projeto."""

    def __init__(self, projeto, cenario="1_vazio", janelas_do_sistema=False):
        self.projeto = Path(projeto).resolve()
        self.principal = None
        if self.projeto.is_file():
            self.projeto, self.principal = self.projeto.parent, self.projeto.name
        self.mundo = Mundo(self.ler_cenario(cenario))
        self.nome_cenario = cenario
        self.programa = Programa(self.mundo, janelas_do_sistema)
        self.ativo = True
        self._manual_ate = 0.0
        self._trava_camera = threading.Lock()
        self._desenhista = self._cenario_desenhado = None
        self._foto, self._foto_em = None, -1.0
        threading.Thread(target=self._fisica, daemon=True).start()

    def _fisica(self):
        while self.ativo:
            self.mundo.atualizar()
            if self._manual_ate and time.monotonic() > self._manual_ate:
                # A página parou de mandar comandos (tecla solta, aba fechada)
                self._manual_ate = 0.0
                if not self.programa.rodando:
                    self.mundo.parar()
            time.sleep(0.01)

    def encerrar(self):
        self.programa.encerrar()
        self.ativo = False

    # ---------- câmera e controle manual ----------

    def camera(self):
        with self._trava_camera:
            agora = time.monotonic()
            if self._foto is None or agora - self._foto_em > 0.05:
                cena = self.mundo.cena()
                if cena["cenario"] != self._cenario_desenhado:
                    self._desenhista = Desenhista(self.mundo.rover, self.mundo.cenario)
                    self._cenario_desenhado = cena["cenario"]
                img = self._desenhista.desenhar(cena, 480, 360)
                self._foto = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 82])[1].tobytes()
                self._foto_em = agora
            return self._foto

    def controlar(self, dados):
        if self.programa.rodando:
            raise RuntimeError("O programa está no controle. Pare-o para dirigir manualmente.")
        for lado in ("direito", "esquerdo"):
            if lado in dados:
                self.mundo.motor(lado, dados[lado])
        if "pan" in dados:
            self.mundo.servo_pan(-float(dados["pan"]))      # positivo = direita
        if "tilt" in dados:
            self.mundo.servo_tilt(dados["tilt"])
        self._manual_ate = time.monotonic() + 0.5

    # ---------- cenários ----------

    @staticmethod
    def ler_cenario(nome):
        nomes = {p.stem: p for p in CENARIOS.glob("*.json")}
        if nome not in nomes:
            raise ErroDeCenario(f"Cenário desconhecido: {nome}. Opções: {', '.join(sorted(nomes))}.")
        return json.loads(nomes[nome].read_text(encoding="utf-8"))

    def cenarios(self):
        lista = []
        for p in sorted(CENARIOS.glob("*.json")):
            d = json.loads(p.read_text(encoding="utf-8"))
            lista.append({"id": p.stem, "nome": d["nome"], "descricao": d["descricao"]})
        return lista

    def abrir_cenario(self, dados):
        if self.programa.rodando:
            raise RuntimeError("Pare o programa antes de trocar de cenário.")
        if "nome" in dados:
            self.mundo.carregar(self.ler_cenario(dados["nome"]))
            self.nome_cenario = dados["nome"]
        else:
            self.mundo.carregar(dados.get("dados"))
            self.nome_cenario = None

    # ---------- arquivos do projeto ----------

    def arquivos(self):
        achados = []
        for pasta, subpastas, nomes in os.walk(self.projeto):
            subpastas[:] = sorted(d for d in subpastas if d not in IGNORAR and not d.startswith("."))
            relativa = Path(pasta).relative_to(self.projeto)
            if len(relativa.parts) >= 5:
                subpastas[:] = []
            for nome in sorted(nomes):
                if nome.endswith(EDITAVEIS) and not nome.startswith("."):
                    achados.append((relativa / nome).as_posix())
                    if len(achados) >= 300:
                        return achados
        return achados

    def caminho(self, nome):
        """Caminho de um arquivo do projeto, recusando qualquer coisa fora da pasta."""
        caminho = (self.projeto / str(nome)).resolve()
        if not caminho.is_relative_to(self.projeto) or caminho.suffix not in EDITAVEIS:
            raise PermissionError("Só é possível abrir arquivos de texto da pasta do projeto.")
        return caminho

    def ler_arquivo(self, nome):
        conteudo = self.caminho(nome).read_bytes()
        if len(conteudo) > 1_000_000:
            raise ValueError("Arquivo grande demais para o editor.")
        return {"nome": nome, "texto": conteudo.decode("utf-8"), "versao": _versao(conteudo)}

    def salvar_arquivo(self, nome, texto, versao):
        caminho = self.caminho(nome)
        atual = _versao(caminho.read_bytes()) if caminho.exists() else None
        if atual != versao:
            raise Conflito("O arquivo mudou no disco depois de aberto aqui." if versao else "Esse arquivo já existe.")
        conteudo = texto.replace("\r\n", "\n").encode("utf-8")
        caminho.parent.mkdir(parents=True, exist_ok=True)
        # Grava ao lado e troca de uma vez: uma falha no meio não perde o arquivo anterior
        fd, temporario = tempfile.mkstemp(dir=caminho.parent, prefix=".", suffix=".tmp")
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(conteudo)
            os.chmod(temporario, caminho.stat().st_mode & 0o777 if atual else 0o644)
            os.replace(temporario, caminho)
        except BaseException:
            Path(temporario).unlink(missing_ok=True)
            raise
        return {"versao": _versao(conteudo)}

    def executar(self, nome):
        caminho = self.caminho(nome)
        if caminho.suffix != ".py" or not caminho.is_file():
            raise ValueError("Escolha um arquivo .py para executar.")
        if self.programa.rodando:
            raise RuntimeError("Já há um programa em execução. Pare-o primeiro.")
        self.mundo.relogio.mudar(pausado=False)
        self.mundo.reiniciar()
        self.programa.iniciar(caminho, self.projeto)

    def inicio(self):
        arquivos = self.arquivos()
        principal = self.principal or ("main.py" if "main.py" in arquivos else
                                       next((a for a in arquivos if a.endswith(".py")), None))
        return {"projeto": str(self.projeto), "arquivos": arquivos, "principal": principal,
                "cenarios": self.cenarios(), "rover": self.mundo.rover,
                "janelas_do_sistema": self.programa.janelas_do_sistema}


def _versao(conteudo):
    return hashlib.sha256(conteudo).hexdigest()


class Pagina(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    sim: Simulador = None
    chave = ""
    timeout = 60
    disable_nagle_algorithm = True

    def log_message(self, *_):
        pass

    # ---------- segurança ----------

    @property
    def _cookie(self):
        return f"rover_sim_{self.server.server_port}"

    def _host_valido(self):
        porta = self.server.server_port
        # Recusa outros nomes: evita que um site aponte o próprio domínio para 127.0.0.1
        return self.headers.get("Host") in (f"127.0.0.1:{porta}", f"localhost:{porta}")

    def _autorizado(self):
        origem = self.headers.get("Origin")
        if origem is not None and origem != f"http://{self.headers.get('Host')}":
            return False
        cookie = SimpleCookie(self.headers.get("Cookie", "")).get(self._cookie)
        return cookie is not None and hmac.compare_digest(cookie.value.encode(), self.chave.encode())

    # ---------- respostas ----------

    def _enviar(self, corpo, tipo="application/json", status=200, extras=()):
        self.send_response(status)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(corpo)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        for nome, valor in extras:
            self.send_header(nome, valor)
        self.end_headers()
        self.wfile.write(corpo)

    def _json(self, dados, status=200):
        self._enviar(json.dumps(dados).encode(), status=status)

    def _erro(self, erro):
        status = 409 if isinstance(erro, (Conflito, RuntimeError)) else 403 if isinstance(erro, PermissionError) \
            else 404 if isinstance(erro, FileNotFoundError) else 400
        texto = "Arquivo não encontrado." if isinstance(erro, FileNotFoundError) else str(erro) or type(erro).__name__
        self._json({"erro": texto, "conflito": isinstance(erro, Conflito)}, status)

    def do_GET(self):
        url = urlsplit(self.path)
        consulta = {k: v[0] for k, v in parse_qs(url.query).items()}
        if not self._host_valido():
            return self._enviar(b"Host recusado", "text/plain", 403)
        if url.path == "/" and "chave" in consulta:
            if not hmac.compare_digest(consulta["chave"].encode(), self.chave.encode()):
                return self._negar()
            return self._enviar(b"", "text/plain", 303, [
                ("Location", "/"), ("Set-Cookie", f"{self._cookie}={self.chave}; HttpOnly; SameSite=Strict; Path=/")])
        if not self._autorizado():
            return self._negar()
        try:
            if url.path == "/api/eventos":
                return self._eventos()
            if url.path == "/api/inicio":
                return self._json(self.sim.inicio())
            if url.path == "/api/cenario":
                with self.sim.mundo.trava:
                    return self._json({"id": self.sim.nome_cenario, "cenario": self.sim.mundo.cenario,
                                       "versao": self.sim.mundo.versao, "carga": self.sim.mundo.cenarios_carregados,
                                       "objetos": list(self.sim.mundo.objetos.values())})
            if url.path == "/api/exportar":
                dados = json.dumps(self.sim.mundo.exportar(), ensure_ascii=False, indent=1).encode()
                return self._enviar(dados, extras=[("Content-Disposition", 'attachment; filename="cenario.json"')])
            if url.path == "/api/camera.jpg":
                return self._enviar(self.sim.camera(), "image/jpeg")
            if url.path == "/api/janela.jpg":
                janela = self.sim.programa.janelas.get(consulta.get("nome"))
                if janela is None or janela["jpg"] is None:
                    return self._enviar(b"", "text/plain", 404)
                return self._enviar(janela["jpg"], "image/jpeg")
            if url.path == "/api/arquivo":
                return self._json(self.sim.ler_arquivo(consulta.get("nome", "")))
            self._estatico(url.path)
        except (ValueError, RuntimeError, OSError, Conflito) as erro:
            if isinstance(erro, (BrokenPipeError, ConnectionResetError)):
                self.close_connection = True
                return
            self._erro(erro)

    def _negar(self):
        self._enviar("Abra o simulador pelo endereço completo que aparece no terminal (com ?chave=...)."
                     .encode(), "text/plain; charset=utf-8", 403)

    def _estatico(self, caminho):
        arquivo = (WEB / ("index.html" if caminho == "/" else caminho.lstrip("/"))).resolve()
        if not arquivo.is_relative_to(WEB) or not arquivo.is_file() or arquivo.suffix not in TIPOS:
            return self._enviar("Página não encontrada".encode(), "text/plain; charset=utf-8", 404)
        self._enviar(arquivo.read_bytes(), TIPOS[arquivo.suffix])

    def _eventos(self):
        """Envia o estado da simulação cerca de 25 vezes por segundo (Server-Sent Events)."""
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True
        ultimo = 0
        while self.sim.ativo:
            partes = self.sim.programa.terminal.desde(ultimo)
            if partes:
                ultimo = partes[-1][0]
            estado = {"mundo": self.sim.mundo.estado(), "programa": self.sim.programa.estado(), "terminal": partes}
            self.wfile.write(f"data: {json.dumps(estado)}\n\n".encode())
            self.wfile.flush()
            time.sleep(0.04)

    def do_POST(self):
        try:
            tamanho = int(self.headers.get("Content-Length", ""))
        except ValueError:
            tamanho = -1
        if not self._host_valido() or not self._autorizado() or not 0 <= tamanho <= LIMITE_PEDIDO:
            self.close_connection = True         # o corpo não foi lido
            return self._negar()
        corpo = self.rfile.read(tamanho)
        try:
            dados = json.loads(corpo or b"{}")
            if not isinstance(dados, dict):
                raise ValueError("Pedido inválido.")
            self._json(self._acao(urlsplit(self.path).path, dados) or {})
        except KeyError as erro:
            self._erro(ValueError(f"Falta o campo {erro}."))
        except (ValueError, TypeError, RuntimeError, OSError, Conflito) as erro:
            self._erro(erro)

    def _acao(self, caminho, d):
        sim, mundo, programa = self.sim, self.sim.mundo, self.sim.programa
        if caminho == "/api/executar":
            return sim.executar(d["arquivo"])
        if caminho == "/api/parar":
            return programa.parar()
        if caminho == "/api/entrada":
            return programa.digitar(str(d["texto"]))
        if caminho == "/api/tecla":
            return programa.teclas.append(int(d["codigo"]))
        if caminho == "/api/deslizante":
            return programa.mudar_controle(d["janela"], d["nome"], d["valor"])
        if caminho == "/api/controle":
            return sim.controlar(d)
        if caminho == "/api/salvar":
            return sim.salvar_arquivo(d["nome"], str(d["texto"]), d.get("versao"))
        if caminho == "/api/arquivos":
            return {"arquivos": sim.arquivos()}
        if caminho == "/api/cenario":
            return sim.abrir_cenario(d)
        if caminho == "/api/reiniciar":
            return mundo.reiniciar()
        if caminho == "/api/relogio":
            return mundo.relogio.mudar(d.get("pausado"), d.get("velocidade"))
        if caminho == "/api/ajustes":
            return mundo.ajustar(d)
        if caminho == "/api/rover":
            return mundo.posicionar(d["x"], d["y"], d["angulo"])
        if caminho == "/api/objeto":
            if d.get("remover"):
                return mundo.remover(d["id"])
            if "id" in d:
                return mundo.alterar(d["id"], {k: v for k, v in d.items() if k != "id"})
            return {"id": mundo.adicionar(d)}
        raise ValueError("Ação desconhecida.")


class _Servidor(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        import sys
        if not isinstance(sys.exc_info()[1], (ConnectionError, TimeoutError)):
            super().handle_error(request, client_address)


def criar_servidor(sim, porta=8000):
    """Cria o servidor e devolve (servidor, endereço para abrir no navegador)."""
    chave = secrets.token_urlsafe(24)
    pagina = type("PaginaDoSimulador", (Pagina,), {"sim": sim, "chave": chave})
    try:
        servidor = _Servidor(("127.0.0.1", porta), pagina)
    except OSError:
        servidor = _Servidor(("127.0.0.1", 0), pagina)       # porta ocupada: usa outra livre
    return servidor, f"http://127.0.0.1:{servidor.server_port}/?chave={quote(chave)}"
