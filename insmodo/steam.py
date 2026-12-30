"""Localiza o Insurgency Dedicated Server (app 237410) nas bibliotecas da Steam."""

import os
import re
from pathlib import Path

PASTA = "Insurgency Dedicated Server"

AJUDA = (
    "Insurgency Dedicated Server não encontrado.\n"
    "Instale pela Steam (Biblioteca > Ferramentas) ou rode: steam steam://install/237410\n"
    "Se estiver em outro lugar, defina INSMODO_SERVER_DIR=/caminho/da/pasta"
)


def raizes_steam(home):
    return [
        home / ".local/share/Steam",
        home / ".steam/steam",
        home / ".var/app/com.valvesoftware.Steam/.local/share/Steam",
        home / "snap/steam/common/.local/share/Steam",
    ]


def bibliotecas(home):
    vistas = []
    for raiz in raizes_steam(home):
        vdf = raiz / "steamapps/libraryfolders.vdf"
        if not vdf.is_file():
            continue
        extras = re.findall(r'"path"\s+"([^"]+)"', vdf.read_text(errors="replace"))
        for caminho in [raiz, *map(Path, extras)]:
            if caminho.resolve() not in vistas:
                vistas.append(caminho.resolve())
    return vistas


def pastas_com_imagens(servidor, home=None):
    """O servidor dedicado e, se instalado, o jogo: de onde saem as imagens dos mapas."""
    jogos = [b / "steamapps/common/insurgency2" for b in bibliotecas(home or Path.home())]
    return [servidor, *(j for j in jogos if j.is_dir())]


def achar_servidor(home=None):
    """Devolve a pasta do servidor dedicado ou levanta FileNotFoundError."""
    definido = os.environ.get("INSMODO_SERVER_DIR")
    if definido:
        candidatos = [Path(definido)]
    else:
        candidatos = [b / "steamapps/common" / PASTA for b in bibliotecas(home or Path.home())]
    for pasta in candidatos:
        if (pasta / "srcds_linux").is_file():
            return pasta
    raise FileNotFoundError(AJUDA)
