#!/usr/bin/env bash
# Transcriptor: instalación en Linux (probado pensando en CachyOS / Arch).
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
DIR="$(pwd)"
echo "=== Transcriptor: instalación (Linux) ==="

# Python 3.11–3.13: Arch/CachyOS ya trae uno más nuevo para el que aún no hay
# PySide6 ni CTranslate2, así que con uv se usa un Python 3.12 propio del programa.
if [ ! -x .venv/bin/python ]; then
    if command -v uv >/dev/null 2>&1; then
        uv venv --seed --python 3.12 .venv
    else
        PY=""
        for p in python3.13 python3.12 python3.11; do
            if command -v "$p" >/dev/null 2>&1; then PY="$p"; break; fi
        done
        if [ -z "$PY" ]; then
            echo "Hace falta Python 3.11–3.13. Lo más fácil: instala uv y vuelve a ejecutar este script:"
            echo "    sudo pacman -S uv"
            exit 1
        fi
        "$PY" -m venv .venv
    fi
fi

.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt

if command -v nvidia-smi >/dev/null 2>&1 && nvidia-smi >/dev/null 2>&1; then
    echo "GPU NVIDIA encontrada: instalando las librerías de CUDA 12 / cuDNN 9…"
    .venv/bin/python -m pip install nvidia-cublas-cu12 "nvidia-cudnn-cu12==9.*"
else
    echo "Sin GPU NVIDIA: se usará la CPU con modelos livianos (no se instala CUDA)."
fi

chmod +x transcriptor.sh instalar_hablantes.sh 2>/dev/null || true

# Icono y lanzador en el menú de aplicaciones
ICONOS="${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor/256x256/apps"
APPS="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
mkdir -p "$ICONOS" "$APPS"
QT_QPA_PLATFORM=offscreen .venv/bin/python - "$ICONOS/transcriptor.png" <<'PY' || true
import sys
from PySide6.QtWidgets import QApplication
app = QApplication([])
from transcriptor.ventana import icono
icono(tam=256).pixmap(256, 256).save(sys.argv[1])
PY

cat > "$APPS/transcriptor.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Transcriptor
Comment=Transcribe clases y entrevistas con Whisper, en local
Exec="$DIR/transcriptor.sh"
Path=$DIR
Icon=transcriptor
Terminal=false
Categories=AudioVideo;Audio;Office;
StartupWMClass=transcriptor
EOF
update-desktop-database "$APPS" >/dev/null 2>&1 || true

echo
echo "Listo. Abre «Transcriptor» desde el menú de aplicaciones o con ./transcriptor.sh"
