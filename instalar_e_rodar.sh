#!/usr/bin/env bash
set -e

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$APP_DIR"

echo "=== Instalador LinuxCine Brasil ==="

if ! command -v python3 >/dev/null 2>&1; then
    echo "Erro: python3 não encontrado. Instale o Python 3 antes de continuar."
    exit 1
fi

if [ ! -d "venv" ]; then
    echo "Criando ambiente virtual Python..."
    if ! python3 -m venv venv; then
        echo ""
        echo "Falha ao criar venv. Em sistemas Debian/Ubuntu/Mint, instale:"
        echo "  sudo apt update && sudo apt install -y python3-venv"
        rm -rf venv
        exit 1
    fi
fi

source venv/bin/activate
echo "Instalando/atualizando PySide6..."
pip install --upgrade pip >/dev/null 2>&1 || true
pip install PySide6

# Cria atalho no menu de aplicativos do Linux
mkdir -p "$HOME/.local/share/applications"
cat <<EOF > "$HOME/.local/share/applications/linuxcine.desktop"
[Desktop Entry]
Name=LinuxCine Brasil
Comment=TV ao vivo, filmes, séries e nuvens — nativo para Linux
Exec=$APP_DIR/venv/bin/python3 $APP_DIR/linuxcine.py
Path=$APP_DIR
Icon=$APP_DIR/linuxcine.svg
Terminal=false
Type=Application
Categories=AudioVideo;Video;TV;
EOF

chmod +x "$APP_DIR/LinuxCine" "$APP_DIR/LinuxCine.sh"
echo "Atalho 'LinuxCine Brasil' criado no menu de aplicativos!"
echo "Iniciando LinuxCine Brasil..."
exec "$APP_DIR/venv/bin/python3" "$APP_DIR/linuxcine.py"
