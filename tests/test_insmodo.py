import json
import os
import socket
import struct
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
import zlib
from pathlib import Path

from insmodo import catalogo, favoritos, imagens, partida, servidor, web

PLAYLIST = '''
// comentário
"playlist"
{
    "allowed_maps" { "market" "hunt"  "market_night" "hunt"  "market" "push"  "ausente" "hunt" }
    "cvars" { "mp_theater_override" "x"  "mapcyclefile" "outro.txt"  "vazia" ""
              "hunt" { "mp_supply_token_base" "3" } }
    "forced_cvars" { "mp_theater_override" "hardcore" }
}
'''


def exemplo():
    return [catalogo.montar_playlist("coop_hardcore", PLAYLIST, {"market", "market_night"})]


class Catalogo(unittest.TestCase):
    def test_modos_e_mapas(self):
        self.assertEqual(exemplo()[0]["modos"],
                         {"hunt": ["market", "market_night"], "push": ["market"]})

    def test_nomes(self):
        self.assertEqual(catalogo.nome_mapa("drycanal_night"), "Canal Seco à Noite")
        self.assertEqual(catalogo.nome_mapa("market_coop"), "Market")


class Tipos(unittest.TestCase):
    def test_categoria_da_playlist(self):
        for categoria, tipo in (("coop", "pve"), ("pvp", "pvp"), ("solo", "treino")):
            texto = PLAYLIST.replace('"allowed_maps"', f'"category" "{categoria}" "allowed_maps"')
            p = catalogo.montar_playlist("coop", texto, {"market"})
            self.assertEqual(p["tipo"], tipo)

    def test_sem_categoria_decide_pelos_modos(self):
        self.assertEqual(catalogo.tipo_playlist(None, ["hunt", "checkpoint"]), "pve")
        self.assertIsNone(catalogo.tipo_playlist(None, ["hunt", "push"]))

    def test_modos_no_resumo(self):
        resumo = web.resumo_catalogo(exemplo())[0]
        self.assertEqual({m["id"]: m["tipo"] for m in resumo["modos"]},
                         {"hunt": "pve", "push": "pvp"})
        self.assertEqual(catalogo.tipo_modo("training"), "treino")

    def test_todo_modo_tem_descricao(self):
        self.assertLessEqual(set(catalogo.MODOS) - {"flashpoint", "infiltrate", "vendetta", "vip"},
                             set(catalogo.DESCRICOES))
        for modo in web.resumo_catalogo(exemplo())[0]["modos"]:
            self.assertEqual((modo["resumo"], modo["descricao"]),
                             catalogo.DESCRICOES[modo["id"]])


def vtf(formato, bloco, largura=8, altura=4):
    """VTF mínimo: cabeçalho de 80 bytes, um mipmap menor e a imagem cheia no fim."""
    cabecalho = bytearray(80)
    cabecalho[:4] = b"VTF\0"
    struct.pack_into("<I", cabecalho, 12, len(cabecalho))
    struct.pack_into("<HH", cabecalho, 16, largura, altura)
    struct.pack_into("<i", cabecalho, 52, formato)
    return bytes(cabecalho) + b"\xaa" * len(bloco) + bloco * (largura // 4 * (altura // 4))


# vermelho e azul: metade de cima usa a cor 0, a de baixo a cor 1
DXT1 = struct.pack("<HHI", 0xF800, 0x001F, 0x55550000)


def vpk(caminho, arquivos):
    """VPK versão 1 com os dados dentro do próprio _dir."""
    arvore, dados = b"", b""
    for nome, conteudo in arquivos.items():
        pasta, resto = nome.rsplit("/", 1)
        base, ext = resto.split(".")
        arvore += b"".join(t.encode() + b"\0" for t in (ext, pasta, base))
        arvore += struct.pack("<IHHIIH", 0, 0, 0x7FFF, len(dados), len(conteudo), 0xFFFF)
        arvore += b"\0\0"
        dados += conteudo
    arvore += b"\0"
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_bytes(struct.pack("<III", 0x55AA1234, 1, len(arvore)) + arvore + dados)


class Imagem(unittest.TestCase):
    def test_dxt1(self):
        largura, altura, rgb = imagens.decodificar_vtf(vtf(13, DXT1))
        self.assertEqual((largura, altura), (4, 2))
        vermelho, azul = bytes((255, 0, 0)), bytes((0, 0, 255))
        self.assertEqual(rgb, vermelho * 4 + azul * 4)

    def test_dxt5_ignora_alfa(self):
        rgb = imagens.decodificar_vtf(vtf(15, b"\x12" * 8 + DXT1))[2]
        self.assertEqual(rgb[:3], bytes((255, 0, 0)))
        self.assertEqual(rgb[-3:], bytes((0, 0, 255)))

    def test_recusa_o_que_nao_conhece(self):
        for dados in (b"xx", vtf(12, DXT1), vtf(13, DXT1)[:80], vtf(13, DXT1, 6, 4)):
            with self.subTest(dados[:20]), self.assertRaises(ValueError):
                imagens.decodificar_vtf(dados)

    def test_png(self):
        dados = imagens.png(2, 1, bytes(range(6)))
        self.assertTrue(dados.startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertEqual(struct.unpack(">II", dados[16:24]), (2, 1))
        inicio = dados.index(b"IDAT")
        tamanho = struct.unpack(">I", dados[inicio - 4:inicio])[0]
        self.assertEqual(zlib.decompress(dados[inicio + 4:inicio + 4 + tamanho]),
                         b"\0" + bytes(range(6)))

    def test_noturno_usa_o_normal_na_falta_e_guarda_cache(self):
        with tempfile.TemporaryDirectory() as d:
            jogo, cache = Path(d) / "jogo", Path(d) / "cache"
            vpk(jogo / "insurgency/x_dir.vpk",
                {"materials/vgui/maps/market_large.vtf": vtf(13, DXT1)})
            fonte = imagens.Imagens([jogo], cache)
            normal = fonte.obter("market")
            self.assertTrue(normal.startswith(b"\x89PNG"))
            self.assertEqual(fonte.obter("market_night"), normal)
            self.assertEqual(fonte.obter("market_coop"), normal)
            self.assertIsNone(fonte.obter("district"))
            self.assertEqual(os.listdir(cache), ["market_large.png"])

    def test_prefere_a_noturna(self):
        self.assertEqual(imagens.candidatas("market_night")[0],
                         "materials/vgui/maps/market_night_large.vtf")


class Partida(unittest.TestCase):
    def pedido(self, **extra):
        return partida.validar({"playlist": "coop_hardcore", "modo": "hunt", **extra}, exemplo())

    def test_cvars(self):
        c = partida.cvars(self.pedido(dificuldade=3, esquadrao=4))
        self.assertEqual(c["mp_theater_override"], "hardcore")
        self.assertEqual(c["mp_supply_token_base"], "3")
        self.assertEqual(c["mapcyclefile"], partida.CICLO)
        self.assertEqual(c["ins_bot_difficulty"], "3")
        self.assertEqual((c["mp_coop_ai_teammates"], c["mp_coop_lobbysize"]), ("1", "4"))
        self.assertEqual(c["sv_lan"], "1")

    def test_sem_mapas_usa_todos(self):
        self.assertCountEqual(self.pedido()["mapas"], ["market", "market_night"])

    def test_recusa_valores_fora_do_catalogo(self):
        for extra in ({"modo": "x"}, {"mapas": ["x; quit"]}, {"senha": 'a"; quit'},
                      {"dificuldade": 9}, {"esquadrao": "4"}):
            with self.subTest(extra), self.assertRaises(ValueError):
                self.pedido(**extra)

    def test_regras_reaplicadas_depois_do_padrao_do_modo(self):
        with tempfile.TemporaryDirectory() as d:
            pasta = Path(d)
            cfg = pasta / "insurgency/cfg"
            cfg.mkdir(parents=True)
            (cfg / "server_push.cfg").write_text("do usuario")
            partida.preparar(pasta, self.pedido(), "x")
            self.assertIn("exec insmodo.cfg", (cfg / "server_hunt.cfg").read_text())
            partida.limpar(pasta)
            self.assertFalse((cfg / "server_hunt.cfg").exists())
            self.assertTrue((cfg / "server_push.cfg").exists())

    def test_nav_dos_mapas_noturnos(self):
        with tempfile.TemporaryDirectory() as d:
            mapas = Path(d)
            for nome in ("market.bsp", "market_night.bsp", "sem_base_night.bsp"):
                (mapas / nome).write_bytes(b"")
            (mapas / "market.nav").write_bytes(b"malha")
            self.assertEqual(partida.copiar_navs(mapas), ["market_night.nav"])
            self.assertEqual((mapas / "market_night.nav").read_bytes(), b"malha")
            self.assertEqual(partida.copiar_navs(mapas), [])


class Porta(unittest.TestCase):
    def test_pula_porta_ocupada(self):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.bind(("0.0.0.0", 0))
            ocupada = s.getsockname()[1]
            self.assertGreater(servidor.escolher_porta(ocupada), ocupada)


class ImagensFalsas:
    def obter(self, mapa):
        return b"png" if mapa == "market" else None


class Bots(unittest.TestCase):
    def test_entrada_tira_um_bot_de_cada_equipe(self):
        self.assertEqual(servidor.comandos_bots(8, 0, 1),
                         ["ins_bot_quota 7", "ins_bot_kick 1 2", "ins_bot_kick 1 3"])

    def test_saida_so_devolve_a_vaga(self):
        self.assertEqual(servidor.comandos_bots(8, 2, 1), ["ins_bot_quota 7"])


class Detalhes(unittest.TestCase):
    def test_toda_lista_tem_explicacao(self):
        self.assertEqual(set(catalogo.DETALHES), set(catalogo.PLAYLISTS))


class Jogadores(unittest.TestCase):
    def test_le_status_sem_bots_nem_ip(self):
        status = ('# userid name uniqueid connected ping loss state rate adr\n'
                  '# 2 "BOT Rock" BOT active\n'
                  '#      3 1 "Ana \"x\"" STEAM_1:0:123 01:02 35 0 active 80000 10.0.0.2:27005\n'
                  '#end\n')
        self.assertEqual(servidor.ler_jogadores(status),
                         [{"id": 3, "nome": 'Ana "x"', "ping": 35}])


class Salvos(unittest.TestCase):
    def test_salvar_listar_apagar(self):
        with tempfile.TemporaryDirectory() as d:
            f = favoritos.Favoritos(Path(d) / "f.json", exemplo())
            pedido = {"playlist": "coop_hardcore", "modo": "hunt", "estranho": 1}
            f.salvar(" sexta ", pedido)
            self.assertEqual(f.listar(), {"sexta": {"playlist": "coop_hardcore", "modo": "hunt"}})
            for nome, ruim in (("", pedido), ("x", {"playlist": "nao"})):
                with self.assertRaises(ValueError):
                    f.salvar(nome, ruim)
            f.apagar("sexta")
            self.assertEqual(f.listar(), {})


class ServidorFalso:
    iniciado = None

    def estado(self):
        return {"situacao": "parado"}

    def iniciar(self, p):
        self.iniciado = p


class Site(unittest.TestCase):
    def setUp(self):
        self.servidor = ServidorFalso()
        self.http = web.criar(self.servidor, exemplo(), "127.0.0.1", 0, ImagensFalsas())
        threading.Thread(target=self.http.serve_forever, daemon=True).start()
        self.addCleanup(self.http.server_close)
        self.addCleanup(self.http.shutdown)

    def chamar(self, caminho, corpo=None, **cabecalhos):
        url = f"http://127.0.0.1:{self.http.server_port}{caminho}"
        dados = None if corpo is None else json.dumps(corpo).encode()
        try:
            with urllib.request.urlopen(urllib.request.Request(url, dados, cabecalhos)) as r:
                return r.status
        except urllib.error.HTTPError as e:
            e.close()
            return e.code

    def test_iniciar(self):
        pedido = {"playlist": "coop_hardcore", "modo": "hunt"}
        self.assertEqual(self.chamar("/api/iniciar", pedido,
                                     **{"Content-Type": "application/json"}), 200)
        self.assertEqual(self.servidor.iniciado["modo"], "hunt")

    def test_imagens_so_de_mapas_do_catalogo(self):
        self.assertEqual(self.chamar("/imagens/market.png"), 200)
        for caminho in ("/imagens/market_night.png", "/imagens/district.png",
                        "/imagens/../cli.py", "/imagens/market.png/x"):
            with self.subTest(caminho):
                self.assertEqual(self.chamar(caminho), 404)
        self.assertEqual(self.chamar("/imagens/market.png", Host="malicioso.example"), 403)

    def test_protecoes(self):
        self.assertEqual(self.chamar("/api/parar", {}, **{"Content-Type": "text/plain"}), 415)
        self.assertEqual(self.chamar("/api/estado", Host="malicioso.example"), 403)
        self.assertEqual(self.chamar("/../cli.py"), 404)


if __name__ == "__main__":
    unittest.main()
