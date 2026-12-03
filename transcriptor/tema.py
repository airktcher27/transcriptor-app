"""Apariencia: los tres estilos del sistema de diseño de tus apps (Sereno, Daylight, Panel), cada uno en
modo Claro, Oscuro o Negro (OLED). Los colores son los mismos de temas.css en las apps web.

Un "nombre" de apariencia es "estilo:modo" (p. ej. "sereno:oscuro"); `nombre(cfg)` lo arma desde los ajustes.
Las fuentes van en transcriptor/fuentes/ (licencia OFL) y se cargan con `cargar_fuentes()`.
"""
from pathlib import Path

ESTILOS = {"sereno": "Sereno", "daylight": "Daylight", "panel": "Panel"}
NOMBRES = {"claro": "Claro", "oscuro": "Oscuro", "negro": "Negro (OLED)"}  # modos

# Colores de cada estilo en claro y oscuro (bg, surface, surface-2, line, ink, muted, accent, on-accent,
# accent-soft, ok, alert). Negro = oscuro con fondo, superficies y líneas casi negras.
_BASE = {
    "sereno": {
        "claro": ("#f2ede3", "#fbf8f2", "#e3e6d6", "#e2dacb", "#23291f", "#5e6357", "#33452f", "#f2ede3", "#dce3d0", "#3d7339", "#b5462e"),
        "oscuro": ("#1a1d18", "#23271f", "#2d3328", "#363c31", "#ece8dd", "#a6a898", "#a9c29a", "#172014", "#2f3a2a", "#7db874", "#e07a5f"),
        "negro": ("#000000", "#0e100d", "#181b16", "#22261f"),
    },
    "daylight": {
        "claro": ("#f7f5f0", "#ffffff", "#e6e8f8", "#e8e6ef", "#1d2252", "#565b80", "#1d2252", "#ffffff", "#dadff6", "#2f7349", "#c2492f"),
        "oscuro": ("#14162b", "#1d2040", "#2a2e58", "#2e3263", "#ecedfa", "#a3a7cc", "#f7de7e", "#14162b", "#2a2e58", "#6fc08f", "#ef8a6e"),
        "negro": ("#000000", "#0c0d1a", "#171932", "#1f2242"),
    },
    "panel": {
        "claro": ("#e4e6d3", "#f4f5ea", "#d6d9c2", "#c6c9b0", "#1e201b", "#4a4d40", "#ee6b2f", "#161714", "#f6d3bf", "#3e7b45", "#b23a1e"),
        "oscuro": ("#161714", "#23241f", "#2e2f29", "#34352f", "#ecebe4", "#a3a499", "#ee6b2f", "#161714", "#3a2a20", "#8cc084", "#f08a5d"),
        "negro": ("#000000", "#111210", "#1c1d19", "#262722"),
    },
}
_CLAVES = ("fondo", "superficie", "superficie2", "borde", "texto", "sec", "acento", "acento_txt", "sel", "ok", "error")

# Letra y forma de cada estilo. Si una fuente no carga, Qt usa la siguiente de la lista.
FORMA = {
    "sereno": {"cuerpo": '"Manrope", "Segoe UI Variable", "Segoe UI", sans-serif',
               "titulos": '"Fraunces", Georgia, serif', "peso_titulos": 400,
               "radio": 16, "radio_control": 12},
    "daylight": {"cuerpo": '"Outfit", "Segoe UI Variable", "Segoe UI", sans-serif',
                 "titulos": '"Outfit", "Segoe UI Variable", "Segoe UI", sans-serif', "peso_titulos": 500,
                 "radio": 18, "radio_control": 14},
    "panel": {"cuerpo": '"Space Grotesk", "Segoe UI Variable", "Segoe UI", sans-serif',
              "titulos": '"Space Grotesk", "Segoe UI Variable", "Segoe UI", sans-serif', "peso_titulos": 600,
              "radio": 12, "radio_control": 7},
}


def _paleta(estilo: str, modo: str) -> dict:
    b = _BASE.get(estilo, _BASE["sereno"])
    if modo == "negro":
        oscuro = dict(zip(_CLAVES, b["oscuro"]))
        oscuro.update(dict(zip(_CLAVES[:4], b["negro"])))
        return oscuro
    return dict(zip(_CLAVES, b.get(modo, b["oscuro"])))


PALETAS = {f"{e}:{m}": _paleta(e, m) for e in ESTILOS for m in NOMBRES}


def nombre(cfg) -> str:
    """Clave de apariencia a partir de los ajustes (estilo y modo)."""
    e = cfg["estilo"] if cfg["estilo"] in ESTILOS else "sereno"
    m = cfg["tema"] if cfg["tema"] in NOMBRES else "oscuro"
    return f"{e}:{m}"


def _partes(n: str):
    e, _, m = (n or "").partition(":")
    if e not in ESTILOS:  # nombres viejos ("claro", "oscuro", "negro")
        e, m = "sereno", e
    return e, (m if m in NOMBRES else "oscuro")


def cargar_fuentes() -> None:
    """Registra en Qt las fuentes que vienen con el programa (llamar después de crear QApplication)."""
    from PySide6.QtGui import QFontDatabase
    for f in sorted((Path(__file__).parent / "fuentes").glob("*.ttf")):
        QFontDatabase.addApplicationFont(str(f))


QSS = """
* {{ font-family: {cuerpo}; font-size: 10pt; }}
QWidget {{ background: {fondo}; color: {texto}; }}
QToolTip {{ background: {superficie2}; color: {texto}; border: 1px solid {borde}; padding: 4px; }}

#barra {{ background: {superficie}; border-right: 1px solid {borde}; }}
#barra QPushButton {{ text-align: left; padding: 9px 14px; border: none; border-radius: {radio_control}px;
    background: transparent; color: {sec}; font-size: 10.5pt; }}
#barra QPushButton:hover {{ background: {superficie2}; color: {texto}; }}
#barra QPushButton:checked {{ background: {acento}; color: {acento_txt}; font-weight: 600; }}
#marca {{ font-family: {titulos}; font-size: 15pt; font-weight: {peso_titulos}; padding: 6px 14px 14px 14px; background: transparent; }}
#dispositivo {{ color: {sec}; font-size: 8.5pt; padding: 0 14px; background: transparent; }}

#titulo {{ font-family: {titulos}; font-size: 20pt; font-weight: {peso_titulos}; }}
#sub, .sec {{ color: {sec}; }}
#sub {{ background: transparent; }}

#zona {{ border: 2px dashed {borde}; border-radius: {radio}px; background: {superficie};
    color: {sec}; font-size: 11pt; padding: 26px; }}
#zona[activa="true"] {{ border-color: {acento}; color: {texto}; background: {sel}; }}

#tarjeta {{ background: {superficie}; border: 1px solid {superficie}; border-radius: {radio}px; }}
#tarjeta QLabel {{ background: transparent; }}
#nombreTarea {{ font-weight: 600; }}
#estadoTarea {{ color: {sec}; font-size: 9pt; }}
#estadoTarea[tipo="ok"] {{ color: {ok}; }}
#estadoTarea[tipo="error"] {{ color: {error}; }}

QPushButton {{ background: {superficie2}; border: 1px solid {superficie2}; border-radius: {radio_control}px;
    padding: 7px 16px; color: {texto}; }}
QPushButton:hover {{ border-color: {acento}; }}
QPushButton:disabled {{ color: {sec}; }}
QPushButton#primario {{ background: {acento}; color: {acento_txt}; border: none; font-weight: 600; }}
QPushButton#primario:hover {{ background: {acento}; }}
QPushButton#plano {{ background: transparent; border: none; color: {sec}; padding: 4px 8px; }}
QPushButton#plano:hover {{ color: {texto}; }}
QPushButton#play {{ background: {acento}; color: {acento_txt}; border: none; border-radius: 18px;
    min-width: 36px; max-width: 36px; min-height: 36px; max-height: 36px; font-size: 12pt; padding: 0; }}

QLineEdit, QComboBox, QPlainTextEdit {{ background: {superficie}; border: 1px solid {borde};
    border-radius: {radio_control}px; padding: 6px 10px; selection-background-color: {acento};
    selection-color: {acento_txt}; }}
QLineEdit:focus, QComboBox:focus, QPlainTextEdit:focus {{ border-color: {acento}; }}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox QAbstractItemView {{ background: {superficie}; border: 1px solid {borde};
    selection-background-color: {sel}; selection-color: {texto}; }}

QListWidget {{ background: {superficie}; border: 1px solid {superficie}; border-radius: {radio}px;
    padding: 6px; outline: none; }}
QListWidget::item {{ padding: 7px 8px; border-radius: {radio_control}px; }}
QListWidget::item:hover {{ background: {superficie2}; }}
QListWidget::item:selected {{ background: {sel}; color: {texto}; }}
QListWidget#segmentos::item {{ padding: 6px 8px; }}

QProgressBar {{ background: {superficie2}; border: none; border-radius: 4px; height: 8px;
    max-height: 8px; text-align: center; color: transparent; }}
QProgressBar::chunk {{ background: {acento}; border-radius: 4px; }}

QSlider::groove:horizontal {{ height: 4px; background: {superficie2}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {acento}; border-radius: 2px; }}
QSlider::handle:horizontal {{ background: {acento}; width: 14px; height: 14px; margin: -5px 0;
    border-radius: 7px; }}

QCheckBox {{ background: transparent; spacing: 8px; }}
QCheckBox::indicator {{ width: 16px; height: 16px; border: 1px solid {borde}; border-radius: 4px;
    background: {superficie}; }}
QCheckBox::indicator:hover {{ border-color: {acento}; }}
QCheckBox::indicator:checked {{ background: {acento}; border-color: {acento}; }}
QCheckBox::indicator:disabled {{ background: {superficie2}; }}
QSplitter::handle {{ background: {borde}; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {borde}; border-radius: 4px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
QScrollArea {{ border: none; }}
QDialog {{ background: {fondo}; }}
"""


def hoja(n: str) -> str:
    e, m = _partes(n)
    return QSS.format(**PALETAS[f"{e}:{m}"], **FORMA[e])


def color(n: str, clave: str) -> str:
    e, m = _partes(n)
    return PALETAS[f"{e}:{m}"][clave]
