#!/bin/bash
# Gera dist/ins-modo-<versão>.zip para compartilhar.
set -euo pipefail
cd "$(dirname "$0")"

python3 - <<'EOF'
import zipfile
from pathlib import Path
from insmodo import __version__

nome = f"ins-modo-{__version__}"
destino = Path("dist") / f"{nome}.zip"
destino.parent.mkdir(exist_ok=True)
itens = ["README.md", "install.sh", "uninstall.sh", "empacotar.sh", "insmodo", "tests"]
with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as z:
    for item in map(Path, itens):
        for arq in sorted(item.rglob("*")) if item.is_dir() else [item]:
            if arq.is_file() and "__pycache__" not in arq.parts:
                z.write(arq, Path(nome) / arq)
print(destino)
EOF
