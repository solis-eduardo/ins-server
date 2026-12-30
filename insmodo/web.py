"""Site local de controle. Com --lan, qualquer máquina da rede pode usá-lo."""

import ipaddress
import json
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import partida
from .catalogo import COOP, DESCRICOES, DETALHES, MODOS, nome_mapa, tipo_modo

ESTATICOS = {
    "/": ("index.html", "text/html"),
    "/app.js": ("app.js", "text/javascript"),
    "/icones.js": ("icones.js", "text/javascript"),
    "/style.css": ("style.css", "text/css"),
}


def ip_da_lan():
    """IP da interface com rota padrão (não envia nenhum pacote)."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("10.255.255.255", 1))
            return s.getsockname()[0]
        except OSError:
            return "127.0.0.1"


def host_aceito(cabecalho):
    """Só localhost ou IP literal: bloqueia ataque de DNS rebinding."""
    nome = cabecalho.rsplit(":", 1)[0].strip("[]")
    if nome == "localhost":
        return True
    try:
        ipaddress.ip_address(nome)
        return True
    except ValueError:
        return False


def resumo_catalogo(catalogo):
    return [{
        "id": p["id"],
        "nome": p["nome"],
        "descricao": p["descricao"],
        "detalhe": DETALHES.get(p["id"], ""),
        "tipo": p["tipo"],
        "modos": [{
            "id": modo,
            "nome": MODOS.get(modo, modo),
            "coop": modo in COOP,
            "tipo": tipo_modo(modo),
            "resumo": DESCRICOES.get(modo, ("", ""))[0],
            "descricao": DESCRICOES.get(modo, ("", ""))[1],
            "mapas": [{"id": m, "nome": nome_mapa(m), "noite": m.endswith("_night")} for m in mapas],
        } for modo, mapas in p["modos"].items()],
    } for p in catalogo]


def criar(servidor, catalogo, host, porta, imagens=None, favoritos=None):
    dados_catalogo = {"playlists": resumo_catalogo(catalogo),
                      "dificuldades": partida.DIFICULDADES}
    # só estes caminhos viram imagem: nada do pedido é usado para abrir arquivos
    rotas_imagem = {f"/imagens/{m}.png": m
                    for p in catalogo for mapas in p["modos"].values() for m in mapas}

    class Pedido(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def responder(self, status, corpo, tipo="application/json", cache="no-store"):
            if not isinstance(corpo, bytes):
                corpo = json.dumps(corpo).encode()
            self.send_response(status)
            texto = tipo != "image/png"
            self.send_header("Content-Type", f"{tipo}; charset=utf-8" if texto else tipo)
            self.send_header("Content-Length", str(len(corpo)))
            self.send_header("Cache-Control", cache)
            self.send_header("Content-Security-Policy", "default-src 'self'")
            self.send_header("X-Frame-Options", "DENY")
            self.end_headers()
            self.wfile.write(corpo)

        def autorizado(self):
            if not host_aceito(self.headers.get("Host", "")):
                self.responder(403, {"erro": "Host não permitido"})
                return False
            return True

        def do_GET(self):
            if not self.autorizado():
                return
            if self.path == "/api/catalogo":
                self.responder(200, dados_catalogo)
            elif self.path == "/api/estado":
                self.responder(200, {**servidor.estado(), "ip": ip_da_lan()})
            elif self.path == "/api/jogadores":
                self.responder(200, servidor.jogadores())
            elif favoritos and self.path == "/api/favoritos":
                self.responder(200, favoritos.listar())
            elif self.path.split("?")[0] in ESTATICOS:
                nome, tipo = ESTATICOS[self.path.split("?")[0]]
                self.responder(200, (Path(__file__).parent / "static" / nome).read_bytes(), tipo)
            elif imagens and self.path in rotas_imagem and (
                    dados := imagens.obter(rotas_imagem[self.path])):
                self.responder(200, dados, "image/png", "max-age=3600")
            else:
                self.responder(404, {"erro": "Não encontrado"})

        def do_POST(self):
            if not self.autorizado():
                return
            # formulários de outros sites não conseguem enviar application/json sem CORS
            if self.headers.get_content_type() != "application/json":
                self.responder(415, {"erro": "Envie JSON"})
                return
            try:
                tamanho = int(self.headers.get("Content-Length", 0))
                if not 0 <= tamanho <= 20000:
                    raise ValueError("Pedido grande demais")
                corpo = json.loads(self.rfile.read(tamanho) or b"{}")
                if self.path == "/api/iniciar":
                    servidor.iniciar(partida.validar(corpo, catalogo))
                elif self.path == "/api/parar":
                    servidor.parar()
                elif self.path == "/api/mapa":
                    servidor.trocar_mapa(corpo.get("mapa"))
                elif self.path == "/api/ajustar":
                    servidor.ajustar(corpo.get("dificuldade"), corpo.get("fogo_amigo"),
                                     corpo.get("bots"))
                elif self.path == "/api/expulsar":
                    servidor.expulsar(corpo.get("id"))
                elif favoritos and self.path == "/api/favoritos":
                    favoritos.salvar(corpo.get("nome"), corpo.get("pedido"))
                elif favoritos and self.path == "/api/favoritos/apagar":
                    favoritos.apagar(str(corpo.get("nome")))
                else:
                    self.responder(404, {"erro": "Não encontrado"})
                    return
                self.responder(200, {"ok": True})
            except (ValueError, AttributeError) as e:
                self.responder(400, {"erro": str(e)})
            except (RuntimeError, OSError) as e:
                self.responder(409, {"erro": str(e)})

    return ThreadingHTTPServer((host, porta), Pedido)
