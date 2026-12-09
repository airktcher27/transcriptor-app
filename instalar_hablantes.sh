#!/usr/bin/env bash
# Transcriptor: componente para separar hablantes (pyannote) en Linux.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
echo "=== Transcriptor: componente para separar hablantes ==="
if [ ! -x .venv/bin/python ]; then
    echo "Primero ejecuta ./instalar.sh"
    exit 1
fi

# torch y torchaudio deben ser de la misma versión (torchaudio llega hasta 2.11).
if command -v nvidia-smi >/dev/null 2>&1 && nvidia-smi >/dev/null 2>&1; then
    echo "GPU NVIDIA encontrada: PyTorch con CUDA (descarga grande, ~3 GB)…"
    INDICE="https://download.pytorch.org/whl/cu128"
else
    echo "Sin GPU NVIDIA: PyTorch solo para CPU (~200 MB)…"
    INDICE="https://download.pytorch.org/whl/cpu"
fi
.venv/bin/python -m pip install "pyannote.audio>=3.3" "torch==2.11.*" "torchaudio==2.11.*" \
    --index-url "$INDICE" --extra-index-url https://pypi.org/simple
.venv/bin/python -c "import torch, torchaudio; print('torch', torch.__version__, '| torchaudio', torchaudio.__version__, '| GPU:', torch.cuda.is_available())"
echo
echo "Listo. Abre el Transcriptor y pega tu token de Hugging Face en Ajustes."
