"""Transforma a escolha do usuário em cfg e mapcycle do servidor."""

import random
import re
import shutil

from .catalogo import COOP

DIFICULDADES = ["Fácil", "Normal", "Difícil", "Impossível"]
CFG = "insmodo.cfg"
CICLO = "mapcycle_insmodo.txt"
MARCA = "// ins-modo-gerado"


def _inteiro(pedido, chave, padrao, minimo, maximo):
    valor = pedido.get(chave, padrao)
    if valor is None:
        return None
    if isinstance(valor, bool) or not isinstance(valor, int) or not minimo <= valor <= maximo:
        raise ValueError(f"{chave}: use um número de {minimo} a {maximo}")
    return valor


def validar(pedido, catalogo):
    """Confere o pedido contra o catálogo; só valores validados chegam ao cfg."""
    if not isinstance(pedido, dict):
        raise ValueError("Pedido inválido")
    playlist = next((p for p in catalogo if p["id"] == pedido.get("playlist")), None)
    if not playlist:
        raise ValueError("Playlist desconhecida")
    modo = pedido.get("modo")
    if not isinstance(modo, str) or modo not in playlist["modos"]:
        raise ValueError("Modo indisponível nesta playlist")
    disponiveis = playlist["modos"][modo]

    mapas = pedido.get("mapas") or []
    if not isinstance(mapas, list) or any(m not in disponiveis for m in mapas):
        raise ValueError("Mapa indisponível neste modo")
    if not mapas:
        mapas = random.sample(disponiveis, len(disponiveis))

    senha = pedido.get("senha") or ""
    if not isinstance(senha, str) or not re.fullmatch(r"[A-Za-z0-9_-]{0,32}", senha):
        raise ValueError("Senha: até 32 letras, números, - ou _")

    return {
        "playlist": playlist,
        "modo": modo,
        "mapas": list(dict.fromkeys(mapas)),
        "senha": senha,
        "dificuldade": _inteiro(pedido, "dificuldade", None, 0, 3),
        "fogo_amigo": bool(pedido.get("fogo_amigo", True)),
        "internet": bool(pedido.get("internet", False)),
        # coop: completa o esquadrão com aliados controlados pela IA até este tamanho
        "esquadrao": _inteiro(pedido, "esquadrao", None, 2, 8) if modo in COOP else None,
        # pvp: quantidade de bots por equipe
        "bots": _inteiro(pedido, "bots", 0, 0, 16) if modo not in COOP else 0,
    }


def cvars(partida):
    modo, playlist = partida["modo"], partida["playlist"]
    final = {}
    for grupo in (playlist["cvars"], playlist["forcadas"]):
        final.update(grupo.get(None, {}))
        final.update(grupo.get(modo, {}))
    final.pop("mapcyclefile", None)
    final.update({
        "hostname": "ins-modo",
        "sv_lan": "0" if partida["internet"] else "1",
        "sv_password": partida["senha"],
        "mp_minteamplayers": "1",
        "sv_battleye": "0",
        "stats_enabled": "0",
        "sv_hibernate_when_empty": "1",
        "mp_friendlyfire": "1" if partida["fogo_amigo"] else "0",
        "mapcyclefile": CICLO,
    })
    if partida["dificuldade"] is not None:
        final["ins_bot_difficulty"] = str(partida["dificuldade"])
    if modo in COOP:
        final["mp_coop_ai_teammates"] = "1" if partida["esquadrao"] else "0"
        if partida["esquadrao"]:
            final["mp_coop_lobbysize"] = str(partida["esquadrao"])
            final["mp_teams_auto_join"] = "1"
    elif modo != "training":
        final["ins_bot_quota"] = str(partida["bots"])
    return final


def gerar_cfg(partida, senha_rcon):
    linhas = ["// Gerado pelo ins-modo; é reescrito a cada partida",
              f'rcon_password "{senha_rcon}"']
    for nome, valor in cvars(partida).items():
        if not re.fullmatch(r"\w+", nome) or '"' in valor or "\n" in valor:
            continue
        linhas.append(f'{nome} "{valor}"')
    return "\n".join(linhas) + "\n"


def copiar_navs(pasta_mapas):
    """Mapas noturnos usam a mesma malha de navegação (.nav) do mapa normal."""
    copiados = []
    for bsp in pasta_mapas.glob("*_night.bsp"):
        nav = bsp.with_suffix(".nav")
        base = bsp.with_name(bsp.stem.removesuffix("_night") + ".nav")
        if not nav.exists() and base.is_file():
            shutil.copyfile(base, nav)
            copiados.append(nav.name)
    return sorted(copiados)


def limpar(pasta_servidor):
    """Remove os server_<modo>.cfg criados por nós."""
    for arq in (pasta_servidor / "insurgency/cfg").glob("server_*.cfg"):
        if arq.read_text(errors="replace").startswith(MARCA):
            arq.unlink()


def preparar(pasta_servidor, partida, senha_rcon):
    jogo = pasta_servidor / "insurgency"
    copiar_navs(jogo / "maps")
    (jogo / CICLO).write_text("".join(f"{m} {partida['modo']}\n" for m in partida["mapas"]))
    cfg = jogo / "cfg" / CFG
    cfg.touch(mode=0o600)
    cfg.chmod(0o600)
    cfg.write_text(gerar_cfg(partida, senha_rcon))
    # O motor roda default_server_<modo>.cfg depois do cfg acima e desfaz regras da playlist;
    # server_<modo>.cfg vem em seguida e as reaplica. Um arquivo do usuário é respeitado.
    limpar(pasta_servidor)
    extra = jogo / "cfg" / f"server_{partida['modo']}.cfg"
    if not extra.exists():
        extra.write_text(f"{MARCA}\nexec {CFG}\n")
