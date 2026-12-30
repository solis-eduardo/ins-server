#!/bin/bash
# Instala o ins-modo para o usuário atual (sem sudo).
set -euo pipefail

ORIGEM="$(cd "$(dirname "$0")" && pwd)"
APP="${XDG_DATA_HOME:-$HOME/.local/share}/ins-modo"
BIN="$HOME/.local/bin"
MENU="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
MESA="$(command -v xdg-user-dir >/dev/null && xdg-user-dir DESKTOP || echo "$HOME/Desktop")"

command -v python3 >/dev/null || { echo "Instale o Python 3.10 ou mais novo."; exit 1; }
python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))' \
  || { echo "É preciso Python 3.10 ou mais novo."; exit 1; }

# guarda o que já existia com o mesmo nome, uma única vez
guardar() {
  if [ -f "$1" ] && ! grep -q 'ins-modo-instalado' "$1" && [ ! -e "$1.antigo" ]; then
    mv "$1" "$1.antigo"
    echo "Versão anterior guardada em $1.antigo"
  fi
}

mkdir -p "$APP" "$BIN" "$MENU"
rm -rf "$APP/insmodo"
cp -r "$ORIGEM/insmodo" "$APP/"
find "$APP" -name __pycache__ -type d -exec rm -rf {} +

guardar "$BIN/ins-modo"
cat > "$BIN/ins-modo" <<EOF
#!/bin/sh
# ins-modo-instalado
PYTHONPATH="$APP" exec python3 -m insmodo "\$@"
EOF
chmod +x "$BIN/ins-modo"

atalho() {
  guardar "$1"
  cat > "$1" <<EOF
# ins-modo-instalado
[Desktop Entry]
Type=Application
Name=ins-modo
Comment=Servidor dedicado do Insurgency: escolha de modo e mapas
Exec="$BIN/ins-modo" web
Icon=applications-games
Terminal=true
Categories=Game;
EOF
  chmod +x "$1"
}
atalho "$MENU/ins-modo.desktop"
if [ -d "$MESA" ]; then
  atalho "$MESA/ins-modo.desktop"
  gio set "$MESA/ins-modo.desktop" metadata::trusted true 2>/dev/null || true
fi

echo "Instalado. Abra o atalho ins-modo ou rode: $BIN/ins-modo"
if ! "$BIN/ins-modo" listar >/dev/null; then
  echo "(Instale o servidor dedicado antes de usar.)"
fi
