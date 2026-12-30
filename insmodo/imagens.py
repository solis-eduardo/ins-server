"""Imagens dos mapas, tiradas na hora dos VPKs instalados.

São arte do jogo: nada é distribuído com o ins-modo, só fica em cache na máquina de cada um.
"""

import os
import struct
import threading
import zlib

from .catalogo import indice_vpk, ler_vpk

PASTA_VTF = "materials/vgui/maps"
BYTES_POR_BLOCO = {13: 8, 15: 16}  # formatos VTF: DXT1 e DXT5


def candidatas(mapa):
    """Texturas que servem para o mapa, da melhor para a reserva."""
    base = mapa.removesuffix("_night")
    noturno = base != mapa
    base = base.removesuffix("_coop")
    nomes = [f"{base}_night", base] if noturno else [base]
    return [f"{PASTA_VTF}/{n}_large.vtf" for n in nomes]


def _rgb565(c):
    r, g, b = c >> 11, (c >> 5) & 63, c & 31
    return (r << 3 | r >> 2, g << 2 | g >> 4, b << 3 | b >> 2)


def _paleta(c0, c1, sempre_quatro):
    a, b = _rgb565(c0), _rgb565(c1)
    if c0 > c1 or sempre_quatro:
        return (a, b, tuple((2 * x + y) // 3 for x, y in zip(a, b)),
                tuple((x + 2 * y) // 3 for x, y in zip(a, b)))
    return (a, b, tuple((x + y) // 2 for x, y in zip(a, b)), (0, 0, 0))


def decodificar_vtf(dados):
    """Devolve (largura, altura, RGB) da maior imagem, já reduzida à metade.

    Aceita só textura 2D simples em DXT1 ou DXT5 (o canal alfa é ignorado),
    com lados múltiplos de 4.
    """
    if len(dados) < 64 or dados[:4] != b"VTF\0":
        raise ValueError("Não é um VTF")
    largura, altura = struct.unpack_from("<HH", dados, 16)
    formato = struct.unpack_from("<i", dados, 52)[0]
    if formato not in BYTES_POR_BLOCO or not largura or not altura or largura % 4 or altura % 4:
        raise ValueError(f"VTF não suportado (formato {formato}, {largura}x{altura})")
    passo = BYTES_POR_BLOCO[formato]
    tamanho = largura // 4 * (altura // 4) * passo
    if tamanho > len(dados) - struct.unpack_from("<I", dados, 12)[0]:
        raise ValueError("VTF incompleto")

    # os mipmaps vêm do menor para o maior: o maior está no fim do arquivo
    pos = len(dados) - tamanho + passo - 8  # no DXT5, a cor vem depois do alfa
    saida_l, saida_a = largura // 2, altura // 2
    linha = saida_l * 3
    rgb = bytearray(linha * saida_a)
    for by in range(altura // 4):
        for bx in range(largura // 4):
            c0, c1, bits = struct.unpack_from("<HHI", dados, pos)
            pos += passo
            cores = _paleta(c0, c1, formato == 15)
            # cada bloco 4x4 vira 2x2, pela média de cada quadrante
            for qy in (0, 1):
                destino = (by * 2 + qy) * linha + bx * 6
                for qx in (0, 1):
                    inicio = qy * 16 + qx * 4
                    a, b = bits >> inicio, bits >> (inicio + 8)
                    p, q, r, s = cores[a & 3], cores[a >> 2 & 3], cores[b & 3], cores[b >> 2 & 3]
                    rgb[destino:destino + 3] = (
                        (p[0] + q[0] + r[0] + s[0]) >> 2,
                        (p[1] + q[1] + r[1] + s[1]) >> 2,
                        (p[2] + q[2] + r[2] + s[2]) >> 2)
                    destino += 3
    return saida_l, saida_a, bytes(rgb)


def png(largura, altura, rgb):
    def parte(tipo, conteudo):
        return (struct.pack(">I", len(conteudo)) + tipo + conteudo
                + struct.pack(">I", zlib.crc32(tipo + conteudo)))

    linha = largura * 3
    cruas = b"".join(b"\0" + rgb[y * linha:(y + 1) * linha] for y in range(altura))
    return (b"\x89PNG\r\n\x1a\n"
            + parte(b"IHDR", struct.pack(">IIBBBBB", largura, altura, 8, 2, 0, 0, 0))
            + parte(b"IDAT", zlib.compress(cruas))
            + parte(b"IEND", b""))


class Imagens:
    def __init__(self, pastas, cache):
        """pastas: instalações do jogo ou do servidor, em ordem de preferência."""
        self.pastas = pastas
        self.cache = cache
        self.indice = None
        self.trava = threading.Lock()  # o site pede várias imagens ao mesmo tempo

    def _indexar(self):
        indice = {}
        for pasta in self.pastas:
            for vpk in sorted((pasta / "insurgency").glob("*_dir.vpk")):
                try:
                    for nome, entrada in indice_vpk(vpk).items():
                        if nome.startswith(PASTA_VTF + "/") and nome.endswith("_large.vtf"):
                            indice.setdefault(nome, (vpk, entrada))
                except (OSError, ValueError, struct.error):
                    continue
        return indice

    def obter(self, mapa):
        """PNG do mapa, ou None se o jogo instalado não tiver uma imagem utilizável."""
        with self.trava:
            if self.indice is None:
                self.indice = self._indexar()
            for nome in candidatas(mapa):
                if nome in self.indice:
                    try:
                        return self._converter(nome, *self.indice[nome])
                    except (OSError, ValueError, struct.error):
                        continue
        return None

    def _converter(self, nome, vpk, entrada):
        arquivo = self.cache / (nome.rsplit("/", 1)[1].removesuffix(".vtf") + ".png")
        # o cache vale enquanto for mais novo que o VPK (o jogo pode ser atualizado)
        if arquivo.is_file() and arquivo.stat().st_mtime >= vpk.stat().st_mtime:
            return arquivo.read_bytes()
        dados = png(*decodificar_vtf(ler_vpk(vpk, entrada)))
        try:
            self.cache.mkdir(parents=True, exist_ok=True)
            temporario = arquivo.with_suffix(f".{os.getpid()}.tmp")
            temporario.write_bytes(dados)
            temporario.replace(arquivo)
        except OSError:
            pass  # sem cache a imagem ainda pode ser servida
        return dados
