"""Temas claro, oscuro y Negro (OLED). Todos los colores viven aquí."""

PALETAS = {
    "claro": {
        "fondo": "#f6f5f2", "superficie": "#ffffff", "superficie2": "#efede8",
        "borde": "#e2dfd8", "texto": "#1d1b18", "sec": "#6b665e",
        "acento": "#6d4aff", "acento_txt": "#ffffff", "sel": "#e7e1ff",
        "ok": "#1f9d55", "error": "#d64545",
    },
    "oscuro": {
        "fondo": "#16161a", "superficie": "#1f1f24", "superficie2": "#27272e",
        "borde": "#2f2f37", "texto": "#ececf1", "sec": "#9a9aa6",
        "acento": "#8b6dff", "acento_txt": "#ffffff", "sel": "#2e2850",
        "ok": "#3ccf7a", "error": "#ff6b6b",
    },
    "negro": {
        "fondo": "#000000", "superficie": "#000000", "superficie2": "#0d0d10",
        "borde": "#1d1d22", "texto": "#e6e6ea", "sec": "#8a8a94",
        "acento": "#8b6dff", "acento_txt": "#ffffff", "sel": "#1c1733",
        "ok": "#3ccf7a", "error": "#ff6b6b",
    },
}
NOMBRES = {"claro": "Claro", "oscuro": "Oscuro", "negro": "Negro (OLED)"}

QSS = """
* {{ font-family: "Segoe UI Variable", "Segoe UI", "Inter", sans-serif; font-size: 10pt; }}
QWidget {{ background: {fondo}; color: {texto}; }}
QToolTip {{ background: {superficie2}; color: {texto}; border: 1px solid {borde}; padding: 4px; }}

#barra {{ background: {superficie}; border-right: 1px solid {borde}; }}
#barra QPushButton {{ text-align: left; padding: 9px 14px; border: none; border-radius: 8px;
    background: transparent; color: {sec}; font-size: 10.5pt; }}
#barra QPushButton:hover {{ background: {superficie2}; color: {texto}; }}
#barra QPushButton:checked {{ background: {sel}; color: {texto}; font-weight: 600; }}
#marca {{ font-size: 13pt; font-weight: 700; padding: 6px 14px 14px 14px; background: transparent; }}
#dispositivo {{ color: {sec}; font-size: 8.5pt; padding: 0 14px; background: transparent; }}

#titulo {{ font-size: 16pt; font-weight: 700; }}
#sub, .sec {{ color: {sec}; }}
#sub {{ background: transparent; }}

#zona {{ border: 2px dashed {borde}; border-radius: 14px; background: {superficie};
    color: {sec}; font-size: 11pt; padding: 26px; }}
#zona[activa="true"] {{ border-color: {acento}; color: {texto}; background: {sel}; }}

#tarjeta {{ background: {superficie}; border: 1px solid {borde}; border-radius: 12px; }}
#tarjeta QLabel {{ background: transparent; }}
#nombreTarea {{ font-weight: 600; }}
#estadoTarea {{ color: {sec}; font-size: 9pt; }}
#estadoTarea[tipo="ok"] {{ color: {ok}; }}
#estadoTarea[tipo="error"] {{ color: {error}; }}

QPushButton {{ background: {superficie2}; border: 1px solid {borde}; border-radius: 8px;
    padding: 6px 14px; color: {texto}; }}
QPushButton:hover {{ border-color: {acento}; }}
QPushButton:disabled {{ color: {sec}; }}
QPushButton#primario {{ background: {acento}; color: {acento_txt}; border: none; font-weight: 600; }}
QPushButton#primario:hover {{ background: {acento}; }}
QPushButton#plano {{ background: transparent; border: none; color: {sec}; padding: 4px 8px; }}
QPushButton#plano:hover {{ color: {texto}; }}
QPushButton#play {{ background: {acento}; color: {acento_txt}; border: none; border-radius: 18px;
    min-width: 36px; max-width: 36px; min-height: 36px; max-height: 36px; font-size: 12pt; padding: 0; }}

QLineEdit, QComboBox, QPlainTextEdit {{ background: {superficie}; border: 1px solid {borde};
    border-radius: 8px; padding: 6px 10px; selection-background-color: {acento}; }}
QLineEdit:focus, QComboBox:focus, QPlainTextEdit:focus {{ border-color: {acento}; }}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox QAbstractItemView {{ background: {superficie}; border: 1px solid {borde};
    selection-background-color: {sel}; selection-color: {texto}; }}

QListWidget {{ background: {superficie}; border: 1px solid {borde}; border-radius: 10px;
    padding: 4px; outline: none; }}
QListWidget::item {{ padding: 7px 8px; border-radius: 6px; }}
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


def hoja(nombre: str) -> str:
    return QSS.format(**PALETAS.get(nombre, PALETAS["oscuro"]))


def color(nombre_tema: str, clave: str) -> str:
    return PALETAS.get(nombre_tema, PALETAS["oscuro"])[clave]
