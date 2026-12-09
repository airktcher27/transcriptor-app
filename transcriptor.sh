#!/usr/bin/env bash
# Abre el Transcriptor. Si no se abrió desde una terminal, la salida va al registro.
cd "$(dirname "$(readlink -f "$0")")"
if [ ! -x .venv/bin/python ]; then
    echo "Primero ejecuta ./instalar.sh"
    exit 1
fi
if [ -t 1 ]; then
    exec .venv/bin/python app.py "$@"
fi
LOG="${XDG_DATA_HOME:-$HOME/.local/share}/Transcriptor"
mkdir -p "$LOG"
exec .venv/bin/python app.py "$@" >>"$LOG/registro.log" 2>&1
