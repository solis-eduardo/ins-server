"""Linha de comando: site (padrão), lista de modos e partida direto no terminal."""

import argparse
import signal
import sys
import webbrowser

from . import __version__, catalogo, partida, steam, web
from .favoritos import Favoritos
from .imagens import Imagens
from .servidor import Servidor, pasta_estado

DIFICULDADES = {"facil": 0, "normal": 1, "dificil": 2, "impossivel": 3}


def argumentos(argv):
    p = argparse.ArgumentParser(prog="ins-modo", description=__doc__)
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="acao")

    w = sub.add_parser("web", help="abre o site de controle (padrão)")
    w.add_argument("--lan", action="store_true", help="libera o site para a rede local")
    w.add_argument("--porta-web", type=int, default=8270)
    w.add_argument("--porta-jogo", type=int, default=27015)
    w.add_argument("--sem-navegador", action="store_true")

    sub.add_parser("listar", help="lista playlists, modos e mapas")

    i = sub.add_parser("iniciar", help="sobe o servidor no terminal (Ctrl+C encerra)")
    i.add_argument("playlist")
    i.add_argument("modo")
    i.add_argument("mapas", nargs="*", help="em ordem; vazio = todos embaralhados")
    i.add_argument("--dificuldade", choices=DIFICULDADES)
    i.add_argument("--esquadrao", type=int, help="coop: completa com aliados IA (2 a 8)")
    i.add_argument("--bots", type=int, default=0, help="pvp: bots por equipe")
    i.add_argument("--senha", default="")
    i.add_argument("--internet", action="store_true", help="sv_lan 0")
    i.add_argument("--porta-jogo", type=int, default=27015)
    return p.parse_args(argv or ["web"])


def listar(listas):
    for p in listas:
        print(f"\n{p['id']}  ({p['nome']})")
        for modo, mapas in p["modos"].items():
            print(f"  {modo:<12} {catalogo.MODOS.get(modo, modo)}")
            print(f"      {' '.join(mapas)}")


def main(argv=None):
    args = argumentos(sys.argv[1:] if argv is None else argv)
    try:
        pasta = steam.achar_servidor()
        listas = catalogo.carregar(pasta)
    except FileNotFoundError as e:
        sys.exit(str(e))

    if args.acao == "listar":
        listar(listas)
        return

    servidor = Servidor(pasta, args.porta_jogo)
    # fechar o terminal também precisa derrubar o servidor
    for sinal in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(sinal, lambda *_: sys.exit(0))
    try:
        if args.acao == "iniciar":
            escolha = vars(args) | {"dificuldade": DIFICULDADES.get(args.dificuldade)}
            servidor.iniciar(partida.validar(escolha, listas))
            print("Subindo o servidor...")
            if not servidor.esperar_pronto():
                sys.exit("O servidor não ficou pronto:\n" + servidor.fim_do_log())
            print(f"Pronto. No console do jogo: connect {web.ip_da_lan()}:{servidor.porta}")
            servidor.proc.wait()
        else:
            imagens = Imagens(steam.pastas_com_imagens(pasta), pasta_estado() / "imagens")
            http = web.criar(servidor, listas, "0.0.0.0" if args.lan else "127.0.0.1",
                             args.porta_web, imagens,
                             Favoritos(pasta_estado() / "favoritos.json", listas))
            local = f"http://localhost:{args.porta_web}"
            print(f"ins-modo {__version__}: {local}")
            if args.lan:
                print(f"Na rede local: http://{web.ip_da_lan()}:{args.porta_web}")
                print("Sem senha: qualquer pessoa na rede pode controlar o servidor.")
            print("Ctrl+C encerra o site e o servidor de jogo.")
            if not args.sem_navegador:
                webbrowser.open(local)
            http.serve_forever()
    except KeyboardInterrupt:
        pass
    except (ValueError, RuntimeError, OSError) as e:
        sys.exit(str(e))
    finally:
        servidor.parar()
