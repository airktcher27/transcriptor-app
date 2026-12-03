"""Ajustes del usuario y carpetas de datos.

Las transcripciones se guardan SOLO en este PC (%LOCALAPPDATA%\\Transcriptor),
fuera de Lecturas y de Syncthing: pueden contener entrevistas con datos sensibles.
"""
import json
import os
from pathlib import Path

from . import APP


def carpeta_datos() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / ".local" / "share")
    p = Path(base) / APP
    p.mkdir(parents=True, exist_ok=True)
    return p


def _documentos() -> Path:
    home = Path.home()
    for nombre in ("Documents", "Documentos"):
        if (home / nombre).is_dir():
            return home / nombre
    return home


DEFAULTS = {
    "estilo": "sereno",        # sereno | daylight | panel (sistema de diseño de tus apps)
    "tema": "oscuro",          # modo: claro | oscuro | negro
    "modelo": "rapido",        # rapido | preciso
    "idioma": "es",            # es | en | pt | auto
    "carpeta_export": str(_documentos() / "Transcripciones"),
    "formatos": ["txt", "docx"],
    "con_tiempos": True,
    "geometria": None,
    "separar_hablantes": False,
    "num_hablantes": 2,
    "token_hf": "",
    "anon_modo": "iniciales",
}


class Config:
    def __init__(self, ruta: Path | None = None):
        self.ruta = ruta or (carpeta_datos() / "ajustes.json")
        self.datos = dict(DEFAULTS)
        try:
            self.datos.update(json.loads(self.ruta.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            pass

    def __getitem__(self, k):
        return self.datos.get(k, DEFAULTS.get(k))

    def __setitem__(self, k, v):
        self.datos[k] = v
        self.guardar()

    def guardar(self):
        tmp = self.ruta.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.datos, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, self.ruta)
