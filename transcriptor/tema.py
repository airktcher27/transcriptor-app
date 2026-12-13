"""Apariencia: los estilos del sistema de diseño de tus apps (Sereno, Daylight, Panel, Gatitos, Tinta y Sobrio), cada
uno en modo Claro, Oscuro o Negro (OLED). Los colores son los mismos de temas.css en las apps web.

Un "nombre" de apariencia es "estilo:modo" (p. ej. "sereno:oscuro"), y en Sobrio "sobrio:modo:tono"
(p. ej. "sobrio:oscuro:lila"); `nombre(cfg)` lo arma desde los ajustes.
Sobrio sale de diseno-apps (`sobrio_qt.py`, copia sin cambios: 12 tonos × Claro, Oscuro y Negro).
Las fuentes van en transcriptor/fuentes/ (licencia OFL) y se cargan con `cargar_fuentes()`.
"""
from pathlib import Path

from . import sobrio_qt as _so

ESTILOS = {"sereno": "Sereno", "daylight": "Daylight", "panel": "Panel", "gatitos": "Gatitos", "tinta": "Tinta",
           "sobrio": "Sobrio"}
# Tonos de Sobrio (en el orden de diseno-apps) y el de por defecto
TONOS = {k: v["nombre"] for k, v in _so.TONOS.items()}
TONO_POR_DEFECTO = _so.TONO_POR_DEFECTO
# Estilos con contorno grueso, barra de gotas de tinta y un gato en la barra lateral
CON_GATOS = ("gatitos", "tinta")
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
    "gatitos": {
        "claro": ("#fbf7f0", "#ffffff", "#fde6d0", "#1e1b33", "#1e1b33", "#55516b", "#f9c393", "#1e1b33", "#fde6d0", "#2f7349", "#b8402a"),
        "oscuro": ("#1e1b33", "#2a2744", "#383452", "#f7f2ea", "#f7f2ea", "#bdb8d2", "#f9c393", "#1e1b33", "#383452", "#7fc79a", "#f0907a"),
        "negro": ("#000000", "#12111c", "#1f1d30", "#f7f2ea"),
    },
    "tinta": {
        "claro": ("#f3f2ee", "#ffffff", "#e9e8e3", "#111111", "#111111", "#555555", "#111111", "#ffffff", "#e4e3de", "#2f7349", "#b8402a"),
        "oscuro": ("#121212", "#1c1c1c", "#2a2a2a", "#f2f2f2", "#f2f2f2", "#b0b0b0", "#f2f2f2", "#111111", "#2e2e2e", "#7fc79a", "#f0907a"),
        "negro": ("#000000", "#0e0e0e", "#1a1a1a", "#f2f2f2"),
    },
}
# Color de la barra lateral y de la franja de gotas en Gatitos y Tinta (con su texto)
BARRA = {
    "gatitos": {"claro": ("#1e1b33", "#f7f2ea"), "oscuro": ("#14122a", "#f7f2ea"), "negro": ("#000000", "#f7f2ea")},
    "tinta": {"claro": ("#111111", "#f2f2f2"), "oscuro": ("#000000", "#f2f2f2"), "negro": ("#000000", "#f2f2f2")},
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
    "gatitos": {"cuerpo": '"Nunito", "Segoe UI Variable", "Segoe UI", sans-serif',
                "titulos": '"Fredoka", "Nunito", "Segoe UI", sans-serif', "peso_titulos": 600,
                "radio": 24, "radio_control": 18},
    "tinta": {"cuerpo": '"Nunito", "Segoe UI Variable", "Segoe UI", sans-serif',
              "titulos": '"Montserrat", "Segoe UI Variable", "Segoe UI", sans-serif', "peso_titulos": 800,
              "radio": 22, "radio_control": 18},
    "sobrio": {"cuerpo": f'"{_so.FUENTE}", "Segoe UI Variable", "Segoe UI", sans-serif',
               "titulos": f'"{_so.FUENTE}", "Segoe UI Variable", "Segoe UI", sans-serif', "peso_titulos": 700,
               "radio": _so.RADIO_TARJETA, "radio_control": _so.RADIO_CONTROL},
}


def _paleta_sobrio(modo: str, tono: str) -> dict:
    """Colores de Sobrio con los nombres de este programa (más barra, tarjetas y resaltado)."""
    c = _so.paleta(tono, modo)
    p = {"fondo": c["bg"], "superficie": c["surface"], "superficie2": c["surface_2"], "borde": c["line"],
         "texto": c["ink"], "sec": c["muted"], "acento": c["accent"], "acento_txt": c["on_accent"],
         "sel": c["accent_soft"], "ok": c["ok"], "error": c["alert"]}
    p.update(barra=c["rail"], barra_txt=c["on_rail"], resalte=c["highlight"], tarjeta=c["tarjeta_1"],
             tinta_tarjeta=c["tinta_tarjeta"], tinta_tarjeta_suave=c["tinta_tarjeta_suave"])
    return p


def _paleta(estilo: str, modo: str) -> dict:
    b = _BASE.get(estilo, _BASE["sereno"])
    if modo == "negro":
        oscuro = dict(zip(_CLAVES, b["oscuro"]))
        oscuro.update(dict(zip(_CLAVES[:4], b["negro"])))
        return oscuro
    return dict(zip(_CLAVES, b.get(modo, b["oscuro"])))


PALETAS = {f"{e}:{m}": _paleta(e, m) for e in ESTILOS if e != "sobrio" for m in NOMBRES}
PALETAS.update({f"sobrio:{m}:{t}": _paleta_sobrio(m, t) for m in NOMBRES for t in TONOS})


def nombre(cfg) -> str:
    """Clave de apariencia a partir de los ajustes (estilo, modo y, en Sobrio, tono)."""
    e = cfg["estilo"] if cfg["estilo"] in ESTILOS else "sereno"
    m = cfg["tema"] if cfg["tema"] in NOMBRES else "oscuro"
    if e == "sobrio":
        t = cfg["tono"] if cfg["tono"] in TONOS else TONO_POR_DEFECTO
        return f"sobrio:{m}:{t}"
    return f"{e}:{m}"


def _partes(n: str):
    """(estilo, modo, tono); el tono solo cuenta en Sobrio."""
    e, m, t = ((n or "").split(":") + ["", ""])[:3]
    if e not in ESTILOS:  # nombres viejos ("claro", "oscuro", "negro")
        e, m = "sereno", e
    return e, (m if m in NOMBRES else "oscuro"), (t if t in TONOS else TONO_POR_DEFECTO)


def _clave(n: str) -> str:
    e, m, t = _partes(n)
    return f"sobrio:{m}:{t}" if e == "sobrio" else f"{e}:{m}"


def muestra_tono(tono: str, modo: str = "claro") -> str:
    """Color de acento de un tono de Sobrio (para pintar la muestra en Ajustes)."""
    return _so.paleta(tono, modo)["accent"]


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


# Capa extra de Gatitos y Tinta: contornos gruesos, botones en píldora y barra lateral oscura
QSS_GATOS = """
#barra {{ background: {barra}; border-right: 2px solid {borde}; }}
#barra QPushButton {{ color: {barra_txt}; border-radius: 16px; padding: 9px 16px; }}
#barra QPushButton:hover {{ background: rgba(255,255,255,0.12); color: {barra_txt}; }}
#barra QPushButton:checked {{ background: {acento_barra}; color: {acento_barra_txt}; font-weight: 700; }}
#marca {{ color: {barra_txt}; }}
#dispositivo {{ color: {barra_txt}; }}
#gato {{ background: transparent; }}
#tarjeta, QListWidget {{ border: 2px solid {borde}; }}
#zona {{ border: 2.5px dashed {borde}; }}
QPushButton {{ border: 2px solid {borde}; border-radius: 17px; padding: 7px 18px; font-weight: 600; }}
QPushButton#primario {{ border: 2px solid {borde}; }}
QPushButton#plano {{ border: none; }}
QPushButton#play {{ border: 2px solid {borde}; }}
QLineEdit, QComboBox, QPlainTextEdit {{ border: 2px solid {borde}; }}
QCheckBox::indicator {{ border: 2px solid {borde}; }}
"""


# Capa extra de Sobrio: barra lateral oscura (rail), zona de soltar en el color de tarjeta y títulos firmes
QSS_SOBRIO = """
#barra {{ background: {barra}; border-right: none; }}
#barra QPushButton {{ color: {barra_sec}; }}
#barra QPushButton:hover {{ background: {barra_hover}; color: {barra_txt}; }}
#barra QPushButton:checked {{ background: {acento}; color: {acento_txt}; font-weight: 700; }}
#marca {{ color: {barra_txt}; }}
#dispositivo {{ color: {barra_sec}; }}
#zona {{ background: {tarjeta}; color: {tinta_tarjeta_suave}; border-color: {resalte}; }}
#zona[activa="true"] {{ background: {sel}; border-color: {acento}; color: {texto}; }}
#tarjeta {{ border: 1px solid {borde}; }}
QPushButton#primario {{ font-weight: 700; }}
"""


def _rgba(hex_color: str, alfa: float) -> str:
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r}, {g}, {b}, {alfa:g})"


def con_gatos(n: str) -> bool:
    return _partes(n)[0] in CON_GATOS


def color_barra(n: str) -> str:
    e, m, _ = _partes(n)
    if e in BARRA:
        return BARRA[e][m][0]
    p = PALETAS[_clave(n)]
    return p.get("barra", p["superficie"])


def hoja(n: str) -> str:
    e, m, _ = _partes(n)
    p = PALETAS[_clave(n)]
    q = QSS.format(**p, **FORMA[e])
    if e == "sobrio":
        q += QSS_SOBRIO.format(**p, barra_sec=_rgba(p["barra_txt"], 0.72),
                               barra_hover=_rgba(p["barra_txt"], 0.08))
    if e in CON_GATOS:
        barra, barra_txt = BARRA[e][m]
        # En la barra oscura el botón activo va en durazno (Gatitos) o en blanco (Tinta)
        acento_barra = "#f9c393" if e == "gatitos" else "#f2f2f2"
        q += QSS_GATOS.format(**p, barra=barra, barra_txt=barra_txt, acento_barra=acento_barra,
                              acento_barra_txt="#111111" if e == "tinta" else "#1e1b33")
    return q


def gato(nombre_archivo: str = "gato.png") -> str:
    """Ruta del gato de la barra lateral (de una colección de ilustraciones de uso libre)."""
    return str(Path(__file__).parent / "img" / nombre_archivo)


class Gotas:
    """Dibuja la franja de gotas de tinta (la misma forma que en las apps web) sobre un QWidget."""
    @staticmethod
    def widget(n_func):
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QColor, QPainter, QPainterPath
        from PySide6.QtWidgets import QWidget

        class _Franja(QWidget):
            def __init__(self):
                super().__init__()
                self.setFixedHeight(30)
                self.setAttribute(Qt.WA_TransparentForMouseEvents)

            def paintEvent(self, _):
                w = self.width()
                sx, sy = w / 390, self.height() / 34
                c = QPainterPath()
                c.setFillRule(Qt.WindingFill)  # las gotas se unen a la franja en vez de recortarse
                # Gotas (x centro, ancho, largo) repartidas como en gatitos.css
                c.addRect(0, 0, w, 8 * sy)
                for x, a, l in ((22, 14, 16), (60, 16, 27), (110, 12, 17), (160, 18, 33), (214, 13, 18),
                                (266, 16, 29), (318, 12, 19), (366, 15, 24)):
                    cx, r = x * sx, a * sx / 2
                    c.addRoundedRect(cx - r, 0, 2 * r, l * sy, r, r)
                p = QPainter(self)
                p.setRenderHint(QPainter.Antialiasing)
                p.fillPath(c, QColor(n_func()))
                p.end()
        return _Franja()


def color(n: str, clave: str) -> str:
    return PALETAS[_clave(n)][clave]
