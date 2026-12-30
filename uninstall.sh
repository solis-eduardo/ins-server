#!/bin/bash
# Remove o ins-modo e restaura o que o instalador guardou.
set -euo pipefail

APP="${XDG_DATA_HOME:-$HOME/.local/share}/ins-modo"
MENU="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
MESA="$(command -v xdg-user-dir >/dev/null && xdg-user-dir DESKTOP || echo "$HOME/Desktop")"

for arquivo in "$HOME/.local/bin/ins-modo" "$MENU/ins-modo.desktop" "$MESA/ins-modo.desktop"; do
  if [ -f "$arquivo" ] && grep -q 'ins-modo-instalado' "$arquivo"; then
    rm "$arquivo"
    if [ -e "$arquivo.antigo" ]; then mv "$arquivo.antigo" "$arquivo"; fi
  fi
done

rm -rf "$APP" "${XDG_STATE_HOME:-$HOME/.local/state}/ins-modo"
echo "ins-modo removido."
echo "Ficam na pasta do servidor dedicado: cfg/insmodo.cfg, mapcycle_insmodo.txt e os .nav noturnos."
