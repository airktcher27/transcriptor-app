"""Interfaz del Transcriptor (PySide6)."""
import bisect
import html
import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import (QAbstractTextDocumentLayout, QColor, QDesktopServices, QIcon,
                           QPainter, QPalette, QPixmap, QTextDocument)
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QCheckBox, QComboBox, QDialog, QFileDialog, QFrame,
    QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem, QPlainTextEdit,
    QMainWindow, QMessageBox, QProgressBar, QPushButton, QScrollArea, QSlider,
    QSplitter, QStackedWidget, QVBoxLayout, QWidget, QMenu, QStyle, QStyledItemDelegate,
    QStyleOptionViewItem, QAbstractItemView,
)

from . import APP, __version__, movimiento, tema
from .config import Config, carpeta_datos
from .db import Historial
from . import anonimizar as anon
from . import hablantes as hab
from .exportar import FORMATOS, exportar, hms
from .motor import EXTENSIONES, IDIOMAS, MODELOS, Motor, Tarea

COLORES_HABLANTES = ["#8b6dff", "#20a594", "#e07b2e", "#d4498c", "#3d8ee0", "#8fae2c"]
NUM_HABLANTES = [("Automático", None), ("2", 2), ("3", 3), ("4", 4), ("5", 5)]

SCRIPT_HABLANTES = "instalar_hablantes.bat" if os.name == "nt" else "instalar_hablantes.sh"

FILTRO_ARCHIVOS = "Audio y video (" + " ".join(f"*{e}" for e in sorted(EXTENSIONES)) + ")"


def icono(acento: str = "#8b6dff", tam: int = 64) -> QIcon:
    px = QPixmap(tam, tam)
    px.fill(Qt.transparent)
    p = QPainter(px)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(tam / 64, tam / 64)
    p.setBrush(QColor(acento))
    p.setPen(Qt.NoPen)
    p.drawRoundedRect(0, 0, 64, 64, 16, 16)
    p.setBrush(QColor("#ffffff"))
    for i, h in enumerate((14, 26, 38, 22, 30, 12)):
        x = 9 + i * 8
        p.drawRoundedRect(x, 32 - h // 2, 5, h, 2.5, 2.5)
    p.end()
    return QIcon(px)


def _muestra(color: str, tam: int = 14) -> QIcon:
    """Círculo de color para la lista de tonos."""
    px = QPixmap(tam * 2, tam * 2)
    px.fill(Qt.transparent)
    p = QPainter(px)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(color))
    p.drawEllipse(2, 2, tam * 2 - 4, tam * 2 - 4)
    p.end()
    return QIcon(px)


def abrir_en_explorador(ruta: Path):
    ruta = Path(ruta)
    if os.name == "nt" and ruta.exists():
        subprocess.Popen(["explorer", "/select,", str(ruta)])
    else:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(ruta if ruta.is_dir() else ruta.parent)))


def _eta(seg: float) -> str:
    if seg < 0:
        return ""
    seg = int(seg)
    if seg < 60:
        return f"~{max(seg, 1)} s restantes"
    m, s = divmod(seg, 60)
    if m < 60:
        return f"~{m} min {s:02d} s restantes"
    h, m = divmod(m, 60)
    return f"~{h} h {m:02d} min restantes"


def _fecha(iso: str) -> str:
    try:
        return datetime.fromisoformat(iso).strftime("%d/%m/%Y %H:%M")
    except (TypeError, ValueError):
        return iso or ""


# ════════════════════════════════════════════════════════════════════════
#  Cola
# ════════════════════════════════════════════════════════════════════════
class TarjetaTarea(QFrame):
    cancelar = Signal(int)
    abrir = Signal(int)   # id de transcripción

    def __init__(self, tarea: Tarea):
        super().__init__()
        self.setObjectName("tarjeta")
        self.tarea = tarea
        self.trans_id = None
        self.terminada = False

        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(6)
        fila = QHBoxLayout()
        self.nombre = QLabel(Path(tarea.ruta).name)
        self.nombre.setObjectName("nombreTarea")
        self.nombre.setToolTip(tarea.ruta)
        fila.addWidget(self.nombre, 1)
        extra = " · hablantes" if tarea.hablantes else ""
        etiqueta = QLabel(f"{MODELOS[tarea.modelo][1]} · {IDIOMAS[tarea.idioma]}{extra}")
        etiqueta.setObjectName("estadoTarea")
        fila.addWidget(etiqueta)
        self.boton = QPushButton("Cancelar")
        self.boton.setObjectName("plano")
        self.boton.clicked.connect(self._clic)
        fila.addWidget(self.boton)
        lay.addLayout(fila)

        self.barra = QProgressBar()
        self.barra.setRange(0, 1000)
        self.barra.setValue(0)
        lay.addWidget(self.barra)
        self.estado = QLabel("En cola")
        self.estado.setObjectName("estadoTarea")
        lay.addWidget(self.estado)

    def _clic(self):
        if self.terminada and self.trans_id:
            self.abrir.emit(self.trans_id)
        elif not self.terminada:
            self.cancelar.emit(self.tarea.id)
            self.boton.setEnabled(False)
            self.estado.setText("Cancelando…")

    def progreso(self, frac: float, eta: float, texto: str):
        if frac < 0:
            movimiento.parar_valor(self.barra)
            self.barra.setRange(0, 0)   # animación indeterminada
        else:
            self.barra.setRange(0, 1000)
            movimiento.valor(self.barra, int(frac * 1000))
        partes = [texto]
        if frac >= 0:
            partes.append(f"{frac * 100:.0f} %")
        if eta >= 0:
            partes.append(_eta(eta))
        self.estado.setText("  ·  ".join(partes))

    def _tipo(self, tipo: str):
        self.estado.setProperty("tipo", tipo)
        self.estado.style().unpolish(self.estado)
        self.estado.style().polish(self.estado)

    def listo(self, trans_id: int, r: dict):
        self.terminada = True
        self.trans_id = trans_id
        movimiento.parar_valor(self.barra)
        self.barra.setRange(0, 1000)
        self.barra.setValue(1000)
        dur = hms(r.get("duracion") or 0)
        tardo = hms(r.get("segundos") or 0)
        n_h = len({s.get("hablante") for s in r["segmentos"] if s.get("hablante")})
        extra = f" · {n_h} hablantes" if n_h else ""
        self.estado.setText(f"Lista · {dur} de audio en {tardo}{extra} · {r.get('dispositivo', '')}")
        self._tipo("ok")
        if r.get("aviso"):
            self.estado.setText(r["aviso"])
            self.estado.setToolTip(r["aviso"])
            self._tipo("error")
        self.boton.setText("Abrir")
        self.boton.setEnabled(True)

    def fallida(self, msg: str):
        self.terminada = True
        movimiento.parar_valor(self.barra)
        self.barra.setRange(0, 1000)
        self.barra.setValue(0)
        self.estado.setText(msg)
        self.estado.setToolTip(msg)
        self._tipo("error" if msg != "Cancelada" else "")
        self.boton.setVisible(False)


class ZonaSoltar(QLabel):
    clic = Signal()

    def __init__(self):
        super().__init__("Arrastra aquí audios o videos\n(mp3, m4a, wav, mp4…)  o haz clic para elegirlos")
        self.setObjectName("zona")
        self.setAlignment(Qt.AlignCenter)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(130)

    def activa(self, si: bool):
        self.setProperty("activa", "true" if si else "false")
        self.style().unpolish(self)
        self.style().polish(self)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.clic.emit()


class PaginaCola(QWidget):
    archivos = Signal(list)

    def __init__(self, cfg: Config):
        super().__init__()
        self.cfg = cfg
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 24, 28, 24)
        lay.setSpacing(14)

        t = QLabel("Transcribir")
        t.setObjectName("titulo")
        lay.addWidget(t)

        opciones = QHBoxLayout()
        opciones.addWidget(QLabel("Modelo"))
        self.modelo = QComboBox()
        for i, (k, (_, nombre, desc)) in enumerate(MODELOS.items()):
            self.modelo.addItem(nombre, k)
            self.modelo.setItemData(i, desc, Qt.ToolTipRole)
        self.modelo.setCurrentIndex(max(0, self.modelo.findData(cfg["modelo"])))
        opciones.addWidget(self.modelo)
        opciones.addSpacing(16)
        opciones.addWidget(QLabel("Idioma"))
        self.idioma = QComboBox()
        for k, nombre in IDIOMAS.items():
            self.idioma.addItem(nombre, k)
        self.idioma.setCurrentIndex(max(0, self.idioma.findData(cfg["idioma"])))
        opciones.addWidget(self.idioma)
        opciones.addSpacing(16)
        self.hablantes = QCheckBox("Separar hablantes")
        self.num = QComboBox()
        for nombre, n in NUM_HABLANTES:
            self.num.addItem(nombre, n)
        self.num.setToolTip("Cuántas personas hablan. Si lo sabes, el resultado es más preciso.")
        self.num.setCurrentIndex(max(0, self.num.findData(cfg["num_hablantes"])))
        if hab.disponible():
            self.hablantes.setChecked(bool(cfg["separar_hablantes"]))
            self.hablantes.setToolTip("Para entrevistas: marca quién dice cada cosa")
        else:
            self.hablantes.setEnabled(False)
            self.hablantes.setToolTip(f"Falta el componente: ejecuta {SCRIPT_HABLANTES}")
        self.num.setEnabled(self.hablantes.isChecked())
        self.hablantes.toggled.connect(self.num.setEnabled)
        self.hablantes.toggled.connect(lambda v: cfg.__setitem__("separar_hablantes", v))
        self.num.currentIndexChanged.connect(lambda: cfg.__setitem__("num_hablantes", self.num.currentData()))
        opciones.addWidget(self.hablantes)
        opciones.addWidget(self.num)
        opciones.addStretch(1)
        lay.addLayout(opciones)

        self.zona = ZonaSoltar()
        self.zona.clic.connect(self._elegir)
        lay.addWidget(self.zona)

        cab = QHBoxLayout()
        self.resumen = QLabel("La cola está vacía")
        self.resumen.setObjectName("sub")
        cab.addWidget(self.resumen, 1)
        limpiar = QPushButton("Quitar terminadas")
        limpiar.setObjectName("plano")
        limpiar.clicked.connect(self.limpiar)
        cab.addWidget(limpiar)
        lay.addLayout(cab)

        self.contenedor = QWidget()
        self.lista = QVBoxLayout(self.contenedor)
        self.lista.setContentsMargins(0, 0, 4, 0)
        self.lista.setSpacing(10)
        self.lista.addStretch(1)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.contenedor)
        lay.addWidget(scroll, 1)
        self.tarjetas: dict[int, TarjetaTarea] = {}

    def opciones(self) -> dict:
        h = self.hablantes.isChecked()
        return {"modelo": self.modelo.currentData(), "idioma": self.idioma.currentData(),
                "hablantes": h, "num_hablantes": self.num.currentData() if h else None}

    def _elegir(self):
        rutas, _ = QFileDialog.getOpenFileNames(self, "Elegir audios o videos", "", FILTRO_ARCHIVOS)
        if rutas:
            self.archivos.emit(rutas)

    def agregar(self, tarjeta: TarjetaTarea):
        self.tarjetas[tarjeta.tarea.id] = tarjeta
        self.lista.insertWidget(self.lista.count() - 1, tarjeta)
        movimiento.entrar(tarjeta)
        self.actualizar_resumen()

    def limpiar(self):
        for tid in [k for k, t in self.tarjetas.items() if t.terminada]:
            self.tarjetas.pop(tid).deleteLater()
        self.actualizar_resumen()

    def actualizar_resumen(self):
        activas = sum(1 for t in self.tarjetas.values() if not t.terminada)
        if not self.tarjetas:
            self.resumen.setText("La cola está vacía")
        elif activas:
            self.resumen.setText(f"{activas} en proceso o en cola")
        else:
            self.resumen.setText("Todo listo")


# ════════════════════════════════════════════════════════════════════════
#  Visor de una transcripción (con reproductor)
# ════════════════════════════════════════════════════════════════════════
class ListaSegmentos(QListWidget):
    """Lista que recalcula la altura de cada fragmento al cambiar de ancho."""

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.doItemsLayout()


class DelegadoFragmento(QStyledItemDelegate):
    """Dibuja cada fragmento como HTML: tiempo en gris, hablante en color, texto."""
    ROL = Qt.UserRole + 1
    MARGEN = 8

    def _doc(self, option, index, ancho) -> QTextDocument:
        doc = QTextDocument()
        doc.setDefaultFont(option.font)
        doc.setDocumentMargin(0)
        doc.setHtml(index.data(self.ROL) or "")
        doc.setTextWidth(max(ancho, 50))
        return doc

    def paint(self, painter, option, index):
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        opt.text = ""
        estilo = opt.widget.style() if opt.widget else QApplication.style()
        estilo.drawControl(QStyle.CE_ItemViewItem, opt, painter, opt.widget)
        doc = self._doc(opt, index, opt.rect.width() - 2 * self.MARGEN)
        painter.save()
        painter.translate(opt.rect.left() + self.MARGEN, opt.rect.top() + 5)
        ctx = QAbstractTextDocumentLayout.PaintContext()
        ctx.palette.setColor(QPalette.Text, opt.palette.color(QPalette.Text))
        doc.documentLayout().draw(painter, ctx)
        painter.restore()

    def sizeHint(self, option, index):
        vista = self.parent()
        ancho = vista.viewport().width() - 12 if vista else 400
        doc = self._doc(option, index, ancho - 2 * self.MARGEN)
        return QSize(ancho, int(doc.size().height()) + 10)


class DialogoHablantes(QDialog):
    """Renombrar hablantes (p. ej. Hablante 1 → Entrevistador)."""

    def __init__(self, lista: list[tuple[str, int]], muestras: dict[str, str], padre=None):
        super().__init__(padre)
        self.setWindowTitle("Hablantes")
        self.setMinimumWidth(520)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(10)
        tl = QLabel("Ponle nombre a cada voz")
        tl.setStyleSheet("font-weight: 600; font-size: 11pt;")
        lay.addWidget(tl)
        nota = QLabel("Si dos voces son la misma persona, dales el mismo nombre y se unen.")
        nota.setObjectName("sub")
        nota.setWordWrap(True)
        lay.addWidget(nota)

        self.campos: dict[str, QLineEdit] = {}
        for i, (nombre, n) in enumerate(lista):
            caja = QFrame()
            caja.setObjectName("tarjeta")
            cl = QVBoxLayout(caja)
            cl.setContentsMargins(12, 10, 12, 10)
            fila = QHBoxLayout()
            punto = QLabel("●")
            punto.setStyleSheet(f"color: {COLORES_HABLANTES[i % len(COLORES_HABLANTES)]}; font-size: 13pt;")
            fila.addWidget(punto)
            campo = QLineEdit(nombre)
            self.campos[nombre] = campo
            fila.addWidget(campo, 1)
            cnt = QLabel(f"{n} fragmentos")
            cnt.setObjectName("sub")
            fila.addWidget(cnt)
            cl.addLayout(fila)
            m = QLabel("«" + muestras.get(nombre, "")[:140] + "»")
            m.setObjectName("sub")
            m.setWordWrap(True)
            cl.addWidget(m)
            lay.addWidget(caja)

        rap = QHBoxLayout()
        rap.addWidget(QLabel("Rápido:"))
        for a, b in (("Entrevistador", "Paciente"), ("Paciente", "Entrevistador"),
                     ("Terapeuta", "Consultante")):
            btn = QPushButton(f"{a} / {b}")
            btn.setObjectName("plano")
            btn.clicked.connect(lambda _=False, a=a, b=b: self._rapido(a, b))
            rap.addWidget(btn)
        rap.addStretch(1)
        if len(lista) >= 2:
            lay.addLayout(rap)

        botones = QHBoxLayout()
        self.repetir = QPushButton("Volver a separar…")
        self.repetir.setObjectName("plano")
        self.repetir.clicked.connect(lambda: self.done(2))
        botones.addWidget(self.repetir)
        botones.addStretch(1)
        c = QPushButton("Cancelar")
        c.clicked.connect(self.reject)
        ok = QPushButton("Guardar")
        ok.setObjectName("primario")
        ok.setDefault(True)
        ok.clicked.connect(self.accept)
        botones.addWidget(c)
        botones.addWidget(ok)
        lay.addSpacing(6)
        lay.addLayout(botones)

    def _rapido(self, a, b):
        campos = list(self.campos.values())
        campos[0].setText(a)
        campos[1].setText(b)

    def cambios(self) -> list[tuple[str, str]]:
        return [(viejo, c.text().strip()) for viejo, c in self.campos.items()
                if c.text().strip() and c.text().strip() != viejo]


class Visor(QWidget):
    cambio = Signal()                   # renombrada / eliminada / editada → refrescar historial
    pedir_hablantes = Signal(int, object)   # trans_id, número de hablantes (o None)

    def __init__(self, hist: Historial, cfg: Config):
        super().__init__()
        self.hist, self.cfg = hist, cfg
        self.t: dict | None = None
        self.inicios: list[float] = []
        self.colores: dict[str, str] = {}
        self._arrastrando = False
        self.ocupado = False            # separando hablantes en segundo plano

        self.player = QMediaPlayer(self)
        self.salida = QAudioOutput(self)
        self.player.setAudioOutput(self.salida)
        self.player.positionChanged.connect(self._posicion)
        self.player.durationChanged.connect(lambda d: self.slider.setRange(0, d))
        self.player.playbackStateChanged.connect(self._estado_play)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(10)

        self.vacio = QLabel("Elige una transcripción del historial\no busca una palabra para saltar al minuto exacto.")
        self.vacio.setObjectName("sub")
        self.vacio.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.vacio, 1)

        self.cuerpo = QWidget()
        c = QVBoxLayout(self.cuerpo)
        c.setContentsMargins(0, 0, 0, 0)
        c.setSpacing(10)

        cab = QHBoxLayout()
        self.titulo = QLabel()
        self.titulo.setObjectName("titulo")
        self.titulo.setWordWrap(True)
        cab.addWidget(self.titulo, 1)
        self.btn_hablantes = QPushButton("Hablantes")
        for texto, fn, tip, nombre, boton in (
            ("Hablantes", self._hablantes, "Separar o renombrar las voces", "plano", self.btn_hablantes),
            ("Renombrar", self._renombrar, "", "plano", None),
            ("Exportar…", self._exportar, "", "primario", None),
            ("Audio", self._mostrar_audio, "Mostrar el archivo de audio en el explorador", "plano", None),
            ("Eliminar", self._eliminar, "", "plano", None),
        ):
            b = boton or QPushButton(texto)
            b.setObjectName(nombre)
            b.setToolTip(tip)
            b.clicked.connect(fn)
            cab.addWidget(b)
        c.addLayout(cab)
        self.meta = QLabel()
        self.meta.setObjectName("sub")
        self.meta.setTextFormat(Qt.RichText)
        c.addWidget(self.meta)
        self.estado = QLabel()
        self.estado.setObjectName("sub")
        self.estado.setVisible(False)
        self.estado.setWordWrap(True)
        c.addWidget(self.estado)

        rep = QHBoxLayout()
        self.play = QPushButton("▶")
        self.play.setObjectName("play")
        self.play.clicked.connect(self._alternar)
        rep.addWidget(self.play)
        self.slider = QSlider(Qt.Horizontal)
        self.slider.sliderPressed.connect(lambda: setattr(self, "_arrastrando", True))
        self.slider.sliderReleased.connect(self._soltar_slider)
        rep.addWidget(self.slider, 1)
        self.tiempo = QLabel("0:00 / 0:00")
        self.tiempo.setObjectName("sub")
        rep.addWidget(self.tiempo)
        self.velocidad = QComboBox()
        for v in (0.75, 1.0, 1.25, 1.5, 1.75, 2.0):
            self.velocidad.addItem(f"{v:g}×", v)
        self.velocidad.setCurrentIndex(1)
        self.velocidad.currentIndexChanged.connect(
            lambda: self.player.setPlaybackRate(self.velocidad.currentData()))
        rep.addWidget(self.velocidad)
        c.addLayout(rep)
        self.aviso_audio = QLabel()
        self.aviso_audio.setObjectName("sub")
        self.aviso_audio.setVisible(False)
        self.aviso_audio.setTextFormat(Qt.RichText)
        self.aviso_audio.linkActivated.connect(lambda _: self._relocalizar())
        c.addWidget(self.aviso_audio)

        self.segs = ListaSegmentos()
        self.segs.setObjectName("segmentos")
        self.segs.setItemDelegate(DelegadoFragmento(self.segs))
        self.segs.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.segs.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.segs.itemClicked.connect(self._saltar)
        self.segs.itemDoubleClicked.connect(self._editar)
        self.segs.setContextMenuPolicy(Qt.CustomContextMenu)
        self.segs.customContextMenuRequested.connect(self._menu)
        self.segs.setToolTip("Clic: reproducir desde ahí · Doble clic: corregir · Clic derecho: cambiar hablante")
        c.addWidget(self.segs, 1)

        lay.addWidget(self.cuerpo, 1)
        self.cuerpo.setVisible(False)

    # --- carga ------------------------------------------------------------
    def abrir(self, tid: int, idx: int | None = None, reproducir: bool = True):
        t = self.hist.obtener(tid)
        if not t:
            return
        mismo = self.t and self.t["id"] == tid
        self.t = t
        self.vacio.setVisible(False)
        self.cuerpo.setVisible(True)
        self.titulo.setText(t["titulo"])
        self._pintar_lista()
        if not mismo:
            movimiento.entrar(self.cuerpo)

        if not mismo:
            self.estado.setVisible(False)
            self.player.stop()
            existe = Path(t["archivo"]).exists()
            self.aviso_audio.setVisible(not existe)
            self.play.setEnabled(existe)
            self.slider.setEnabled(existe)
            if existe:
                self.player.setSource(QUrl.fromLocalFile(t["archivo"]))
            else:
                self.player.setSource(QUrl())
                self.aviso_audio.setText(
                    "No encuentro el audio original (¿lo moviste?). "
                    "<a href='#'>Buscarlo</a> para poder reproducir.")
        if idx is not None:
            self.ir_a(idx, reproducir=reproducir)

    def _pintar_lista(self, conservar_fila: bool = False):
        t = self.t
        fila = self.segs.currentRow()
        lista = self.hist.hablantes(t["id"])
        self.colores = {h: COLORES_HABLANTES[i % len(COLORES_HABLANTES)]
                        for i, (h, _) in enumerate(lista)}
        partes = [_fecha(t["creada"]), f"duración {hms(t['duracion'] or 0)}",
                  MODELOS.get(t["modelo"], ("", t["modelo"], ""))[1], t.get("idioma") or "",
                  f"{len(t['segmentos'])} fragmentos"]
        meta = html.escape("  ·  ".join(p for p in partes if p))
        if lista:
            meta += "  ·  " + " ".join(
                f"<span style='color:{self.colores[h]}'>●</span> {html.escape(h)}" for h, _ in lista)
        self.meta.setText(meta)
        self.btn_hablantes.setText("Hablantes…" if lista else "Separar hablantes")
        self.btn_hablantes.setMinimumWidth(self.btn_hablantes.sizeHint().width() + 12)
        self.segs.clear()
        self.inicios = [s["inicio"] for s in t["segmentos"]]
        for s in t["segmentos"]:
            it = QListWidgetItem()
            it.setData(Qt.UserRole, s["idx"])
            it.setData(DelegadoFragmento.ROL, self._html(s))
            self.segs.addItem(it)
        if conservar_fila and 0 <= fila < self.segs.count():
            self.segs.setCurrentRow(fila)

    def _html(self, s: dict) -> str:
        sec = tema.color(tema.nombre(self.cfg), "sec")
        h = s.get("hablante")
        quien = (f"<b style='color:{self.colores.get(h, sec)}'>{html.escape(h)}:</b> " if h else "")
        return (f"<table width='100%' cellspacing='0' cellpadding='0'><tr>"
                f"<td width='62' valign='top' style='color:{sec}'>{hms(s['inicio'])}</td>"
                f"<td valign='top'>{quien}{html.escape(s['texto'])}</td></tr></table>")

    def refrescar_colores(self):
        if self.t:
            self._pintar_lista(conservar_fila=True)

    def ir_a(self, idx: int, reproducir: bool = False):
        if not self.t or idx >= len(self.t["segmentos"]):
            return
        self.segs.setCurrentRow(idx)
        self.segs.scrollToItem(self.segs.item(idx), QListWidget.PositionAtCenter)
        if self.play.isEnabled():
            self.player.setPosition(int(self.t["segmentos"][idx]["inicio"] * 1000))
            if reproducir:
                self.player.play()

    def detener(self):
        self.player.stop()

    def mostrar_estado(self, texto: str, error: bool = False):
        self.estado.setVisible(bool(texto))
        self.estado.setText(texto)
        col = tema.color(tema.nombre(self.cfg), "error") if error else ""
        self.estado.setStyleSheet(f"color: {col};" if col else "")

    def fin_hablantes(self, trans_id: int, msg: str = "", error: bool = False):
        self.ocupado = False
        self.btn_hablantes.setEnabled(True)
        if self.t and self.t["id"] == trans_id:
            self.mostrar_estado(msg, error)
            if not error:
                self.t = self.hist.obtener(trans_id)
                self._pintar_lista(conservar_fila=True)
                self.cambio.emit()

    # --- reproductor ------------------------------------------------------
    def _alternar(self):
        if self.player.playbackState() == QMediaPlayer.PlayingState:
            self.player.pause()
        else:
            self.player.play()

    def _estado_play(self, st):
        self.play.setText("❚❚" if st == QMediaPlayer.PlayingState else "▶")

    def _soltar_slider(self):
        self._arrastrando = False
        self.player.setPosition(self.slider.value())

    def _posicion(self, ms: int):
        if not self._arrastrando:
            self.slider.setValue(ms)
        self.tiempo.setText(f"{hms(ms / 1000)} / {hms(self.player.duration() / 1000)}")
        if self.inicios and self.player.playbackState() == QMediaPlayer.PlayingState:
            i = bisect.bisect_right(self.inicios, ms / 1000) - 1
            if i >= 0 and i != self.segs.currentRow():
                self.segs.setCurrentRow(i)
                self.segs.scrollToItem(self.segs.item(i), QListWidget.EnsureVisible)

    def _saltar(self, it: QListWidgetItem):
        if len(self.segs.selectedItems()) <= 1:
            self.ir_a(it.data(Qt.UserRole), reproducir=True)

    # --- acciones ---------------------------------------------------------
    def _editar(self, it: QListWidgetItem):
        idx = it.data(Qt.UserRole)
        s = self.t["segmentos"][idx]
        self.player.pause()
        texto, ok = QInputDialog.getMultiLineText(
            self, "Corregir fragmento", f"[{hms(s['inicio'])}]", s["texto"])
        texto = texto.strip()
        if ok and texto and texto != s["texto"]:
            self.hist.editar_segmento(self.t["id"], idx, texto)
            s["texto"] = texto
            it.setData(DelegadoFragmento.ROL, self._html(s))

    def _menu(self, pos):
        it = self.segs.itemAt(pos)
        if not it:
            return
        if not it.isSelected():
            self.segs.setCurrentItem(it)
        items = self.segs.selectedItems()
        idxs = [i.data(Qt.UserRole) for i in items]
        m = QMenu(self)
        sub = m.addMenu(f"Asignar a ({len(idxs)})" if len(idxs) > 1 else "Asignar a")
        for h in self.colores:
            sub.addAction(h, lambda h=h: self._asignar(idxs, h))
        if self.colores:
            sub.addSeparator()
        sub.addAction("Nuevo hablante…", lambda: self._asignar_nuevo(idxs))
        if any(self.t["segmentos"][i].get("hablante") for i in idxs):
            m.addAction("Quitar hablante", lambda: self._asignar(idxs, None))
        if len(idxs) == 1:
            m.addSeparator()
            m.addAction("Corregir texto…", lambda: self._editar(it))
        m.exec(self.segs.viewport().mapToGlobal(pos))

    def _asignar(self, idxs: list[int], h: str | None):
        for i in idxs:
            self.hist.asignar_hablante(self.t["id"], i, h)
            self.t["segmentos"][i]["hablante"] = h
        self._pintar_lista(conservar_fila=True)

    def _asignar_nuevo(self, idxs: list[int]):
        nombre, ok = QInputDialog.getText(self, "Nuevo hablante", "Nombre:",
                                          text=f"Hablante {len(self.colores) + 1}")
        if ok and nombre.strip():
            self._asignar(idxs, nombre.strip())

    def _hablantes(self):
        if self.ocupado:
            return
        lista = self.hist.hablantes(self.t["id"])
        if not lista:
            self._separar()
            return
        muestras = {}
        for s in self.t["segmentos"]:
            h = s.get("hablante")
            if h and len(muestras.get(h, "")) < 100:
                muestras[h] = (muestras.get(h, "") + " " + s["texto"]).strip()
        d = DialogoHablantes(lista, muestras, self)
        r = d.exec()
        if r == 2:
            self._separar()
        elif r == QDialog.Accepted:
            for viejo, nuevo in d.cambios():
                self.hist.renombrar_hablante(self.t["id"], viejo, nuevo)
            self.t = self.hist.obtener(self.t["id"])
            self._pintar_lista(conservar_fila=True)

    def _separar(self):
        if not hab.disponible():
            QMessageBox.information(self, "Separar hablantes",
                                    "Falta el componente de hablantes.\n\n"
                                    f"Cierra la app y ejecuta {SCRIPT_HABLANTES} en la carpeta del programa.")
            return
        if not Path(self.t["archivo"]).exists():
            QMessageBox.information(self, "Separar hablantes",
                                    "Para separar hablantes hace falta el audio original. Búscalo primero.")
            return
        opciones = [n for n, _ in NUM_HABLANTES]
        valores = [v for _, v in NUM_HABLANTES]
        actual = valores.index(self.cfg["num_hablantes"]) if self.cfg["num_hablantes"] in valores else 0
        elegido, ok = QInputDialog.getItem(
            self, "Separar hablantes",
            "¿Cuántas personas hablan?\n(Se reemplazan los hablantes que haya; el texto no cambia.)",
            opciones, actual, False)
        if not ok:
            return
        n = dict(NUM_HABLANTES)[elegido]
        self.ocupado = True
        self.btn_hablantes.setEnabled(False)
        self.mostrar_estado("Separando hablantes: en cola…")
        self.pedir_hablantes.emit(self.t["id"], n)

    def _renombrar(self):
        nuevo, ok = QInputDialog.getText(self, "Renombrar", "Título:", text=self.t["titulo"])
        nuevo = nuevo.strip()
        if ok and nuevo:
            self.hist.renombrar(self.t["id"], nuevo)
            self.t["titulo"] = nuevo
            self.titulo.setText(nuevo)
            self.cambio.emit()

    def _exportar(self):
        DialogoExportar(self.t, self.cfg, self.hist, self).exec()
        self.t = self.hist.obtener(self.t["id"])   # por si guardó ajustes de anonimización

    def _mostrar_audio(self):
        if Path(self.t["archivo"]).exists():
            abrir_en_explorador(Path(self.t["archivo"]))
        else:
            self._relocalizar()

    def _relocalizar(self):
        ruta, _ = QFileDialog.getOpenFileName(self, "¿Dónde está el audio?", "", FILTRO_ARCHIVOS)
        if ruta:
            self.hist.cambiar_archivo(self.t["id"], ruta)
            tid = self.t["id"]
            self.t = None
            self.abrir(tid)

    def _eliminar(self):
        r = QMessageBox.question(
            self, "Eliminar transcripción",
            f"¿Eliminar «{self.t['titulo']}» del historial?\n\nEl archivo de audio no se borra.")
        if r == QMessageBox.Yes:
            self.player.stop()
            self.player.setSource(QUrl())
            self.hist.eliminar(self.t["id"])
            self.t = None
            self.cuerpo.setVisible(False)
            self.vacio.setVisible(True)
            self.cambio.emit()


# ════════════════════════════════════════════════════════════════════════
#  Historial + búsqueda
# ════════════════════════════════════════════════════════════════════════
class ResultadoBusqueda(QWidget):
    def __init__(self, r: dict):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 2, 4, 2)
        lay.setSpacing(1)
        cab = QLabel(f"<b>{r['titulo']}</b> &nbsp;·&nbsp; {hms(r['inicio'])}")
        cab.setTextFormat(Qt.RichText)
        frag = QLabel(r["html"])
        frag.setTextFormat(Qt.RichText)
        frag.setWordWrap(True)
        frag.setObjectName("sub")
        for w in (cab, frag):
            w.setAttribute(Qt.WA_TransparentForMouseEvents)
            w.setStyleSheet("background: transparent;")
            lay.addWidget(w)


class PaginaHistorial(QWidget):
    def __init__(self, hist: Historial, cfg: Config):
        super().__init__()
        self.hist = hist
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        split = QSplitter(Qt.Horizontal)
        lay.addWidget(split)

        izq = QWidget()
        il = QVBoxLayout(izq)
        il.setContentsMargins(20, 20, 12, 20)
        il.setSpacing(10)
        t = QLabel("Historial")
        t.setObjectName("titulo")
        il.addWidget(t)
        self.buscar = QLineEdit()
        self.buscar.setPlaceholderText("Buscar en todas las transcripciones…  (\"frase exacta\")")
        self.buscar.setClearButtonEnabled(True)
        il.addWidget(self.buscar)
        self.info = QLabel()
        self.info.setObjectName("sub")
        il.addWidget(self.info)
        self.lista = QListWidget()
        self.lista.setWordWrap(True)
        self.lista.itemClicked.connect(self._clic)
        il.addWidget(self.lista, 1)
        split.addWidget(izq)

        self.visor = Visor(hist, cfg)
        self.visor.cambio.connect(self.refrescar)
        split.addWidget(self.visor)
        split.setStretchFactor(0, 2)
        split.setStretchFactor(1, 3)
        split.setSizes([380, 620])

        self._t = QTimer(self, singleShot=True, interval=200)
        self._t.timeout.connect(self.refrescar)
        self.buscar.textChanged.connect(lambda _: self._t.start())
        self.refrescar()

    def refrescar(self):
        texto = self.buscar.text().strip()
        self.lista.clear()
        if not texto:
            filas = self.hist.lista()
            self.info.setText(f"{len(filas)} transcripciones" if filas else
                              "Aún no hay transcripciones. Arrastra un audio en «Transcribir».")
            for f in filas:
                it = QListWidgetItem(f"{f['titulo']}\n{_fecha(f['creada'])}  ·  {hms(f['duracion'] or 0)}")
                it.setData(Qt.UserRole, (f["id"], None))
                self.lista.addItem(it)
            return
        res = self.hist.buscar(texto)
        titulos = self.hist.lista(texto)
        n = len(res)
        self.info.setText(f"{n}{'+' if n >= 200 else ''} coincidencias en el texto"
                          + (f" · {len(titulos)} en títulos" if titulos else ""))
        for f in titulos:
            it = QListWidgetItem(f"▸ {f['titulo']}  (título)")
            it.setData(Qt.UserRole, (f["id"], None))
            self.lista.addItem(it)
        for r in res:
            it = QListWidgetItem()
            it.setData(Qt.UserRole, (r["trans_id"], r["idx"]))
            w = ResultadoBusqueda(r)
            it.setSizeHint(QSize(100, w.sizeHint().height() + 6))
            self.lista.addItem(it)
            self.lista.setItemWidget(it, w)

    def _clic(self, it: QListWidgetItem):
        tid, idx = it.data(Qt.UserRole)
        self.visor.abrir(tid, idx)

    def abrir(self, tid: int, idx: int | None = None, reproducir: bool = True):
        self.buscar.clear()
        self.refrescar()
        self.visor.abrir(tid, idx, reproducir)


# ════════════════════════════════════════════════════════════════════════
#  Exportar
# ════════════════════════════════════════════════════════════════════════
class DialogoExportar(QDialog):
    def __init__(self, t: dict, cfg: Config, hist: Historial, padre=None):
        super().__init__(padre)
        self.t, self.cfg, self.hist = t, cfg, hist
        self.setWindowTitle("Exportar")
        self.setMinimumWidth(460)
        lay = QVBoxLayout(self)
        lay.setSizeConstraint(QVBoxLayout.SetMinimumSize)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(10)
        tl = QLabel(f"Exportar «{t['titulo']}»")
        tl.setStyleSheet("font-weight: 600; font-size: 11pt;")
        lay.addWidget(tl)

        self.checks = {}
        for k, nombre in FORMATOS.items():
            cb = QCheckBox(nombre)
            cb.setChecked(k in cfg["formatos"])
            self.checks[k] = cb
            lay.addWidget(cb)
        self.tiempos = QCheckBox("Incluir marcas de tiempo en TXT, Markdown y Word")
        self.tiempos.setChecked(cfg["con_tiempos"])
        lay.addSpacing(4)
        lay.addWidget(self.tiempos)
        nota = QLabel("Sin marcas, el texto se agrupa en párrafos. Los subtítulos siempre las llevan.")
        nota.setObjectName("sub")
        nota.setWordWrap(True)
        lay.addWidget(nota)

        # anonimizar (opcional)
        lay.addSpacing(6)
        try:
            guardado = json.loads(t.get("anon") or "{}")
        except ValueError:
            guardado = {}
        self.anon = QCheckBox("Anonimizar nombres")
        self.anon.setChecked(bool(guardado.get("activo")))
        lay.addWidget(self.anon)
        al = lay   # los controles van directo en el diálogo (se muestran u ocultan juntos)
        ayuda = QLabel("Un nombre por línea. Reemplazo propio: <i>Diana = la paciente</i>.<br>"
                       "Los nombres compuestos se cambian también por partes.<br>"
                       "El original del historial no se toca.")
        ayuda.setObjectName("sub")
        al.addWidget(ayuda)
        self.nombres = QPlainTextEdit(guardado.get("nombres", ""))
        self.nombres.setPlaceholderText("Juan Pérez\nDiana = la paciente")
        self.nombres.setMinimumHeight(100)
        self.nombres.setMaximumHeight(100)
        al.addWidget(self.nombres)
        fila_a = QHBoxLayout()
        fila_a.setContentsMargins(0, 0, 0, 0)
        sug = QPushButton("Sugerir nombres")
        sug.setToolTip("Busca palabras con mayúscula que parecen nombres. Revisa la lista.")
        sug.clicked.connect(self._sugerir)
        fila_a.addWidget(sug)
        self.modo = QComboBox()
        for k, n in anon.MODOS.items():
            self.modo.addItem(n, k)
        self.modo.setCurrentIndex(max(0, self.modo.findData(guardado.get("modo", cfg["anon_modo"]))))
        fila_a.addWidget(self.modo, 1)
        caja_fila = QWidget()
        caja_fila.setLayout(fila_a)
        al.addWidget(caja_fila)
        self._anon_w = [ayuda, self.nombres, caja_fila]
        for wdg in self._anon_w:
            wdg.setVisible(self.anon.isChecked())
        self.anon.toggled.connect(lambda v: [wdg.setVisible(v) for wdg in self._anon_w])
        self.anon.toggled.connect(lambda: QTimer.singleShot(0, self.adjustSize))

        lay.addSpacing(4)
        lay.addWidget(QLabel("Carpeta"))
        fila = QHBoxLayout()
        self.carpeta = QLineEdit(cfg["carpeta_export"])
        fila.addWidget(self.carpeta, 1)
        b = QPushButton("Elegir…")
        b.clicked.connect(self._elegir)
        fila.addWidget(b)
        lay.addLayout(fila)

        botones = QHBoxLayout()
        botones.addStretch(1)
        cancelar = QPushButton("Cancelar")
        cancelar.clicked.connect(self.reject)
        ok = QPushButton("Exportar")
        ok.setObjectName("primario")
        ok.setDefault(True)
        ok.clicked.connect(self._exportar)
        botones.addWidget(cancelar)
        botones.addWidget(ok)
        lay.addSpacing(6)
        lay.addLayout(botones)

    def _elegir(self):
        d = QFileDialog.getExistingDirectory(self, "Carpeta de exportación", self.carpeta.text())
        if d:
            self.carpeta.setText(d)

    def _sugerir(self):
        ya = {n.lower() for n, _ in anon.leer_lista(self.nombres.toPlainText())}
        nuevos = [n for n in anon.sugerir(self.t) if n.lower() not in ya]
        if not nuevos:
            QMessageBox.information(self, "Sugerir nombres", "No encontré más posibles nombres.")
            return
        texto = self.nombres.toPlainText().rstrip()
        self.nombres.setPlainText((texto + "\n" if texto else "") + "\n".join(nuevos))

    def _exportar(self):
        formatos = [k for k, cb in self.checks.items() if cb.isChecked()]
        if not formatos:
            QMessageBox.information(self, "Exportar", "Elige al menos un formato.")
            return
        carpeta = Path(self.carpeta.text().strip() or self.cfg["carpeta_export"])
        datos = self.t
        if self.anon.isChecked():
            if not anon.leer_lista(self.nombres.toPlainText()):
                QMessageBox.information(self, "Anonimizar",
                                        "Escribe al menos un nombre, o usa «Sugerir nombres».")
                return
            datos = anon.anonimizar(self.t, self.nombres.toPlainText(), self.modo.currentData())
        self.hist.guardar_anon(self.t["id"], json.dumps(
            {"activo": self.anon.isChecked(), "nombres": self.nombres.toPlainText(),
             "modo": self.modo.currentData()}, ensure_ascii=False))
        self.cfg.datos["anon_modo"] = self.modo.currentData()
        try:
            hechos = exportar(datos, formatos, carpeta, self.tiempos.isChecked())
        except Exception as e:  # noqa: BLE001
            QMessageBox.warning(self, "No se pudo exportar", str(e))
            return
        self.cfg.datos.update(formatos=formatos, con_tiempos=self.tiempos.isChecked(),
                              carpeta_export=str(carpeta))
        self.cfg.guardar()
        self.accept()
        abrir_en_explorador(hechos[0])


# ════════════════════════════════════════════════════════════════════════
#  Ajustes
# ════════════════════════════════════════════════════════════════════════
class PaginaAjustes(QWidget):
    tema_cambiado = Signal(str)
    token_cambiado = Signal(str)
    movimiento_cambiado = Signal(str)

    def __init__(self, cfg: Config):
        super().__init__()
        self.cfg = cfg
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 24, 28, 24)
        lay.setSpacing(12)
        t = QLabel("Ajustes")
        t.setObjectName("titulo")
        lay.addWidget(t)

        def fila(nombre, widget):
            h = QHBoxLayout()
            l = QLabel(nombre)
            l.setMinimumWidth(190)
            h.addWidget(l)
            h.addWidget(widget)
            h.addStretch(1)
            lay.addLayout(h)
            return l

        self.estilo = QComboBox()
        for k, n in tema.ESTILOS.items():
            self.estilo.addItem(n, k)
        self.estilo.setCurrentIndex(max(0, self.estilo.findData(cfg["estilo"])))
        self.estilo.currentIndexChanged.connect(self._tema)
        fila("Estilo", self.estilo)

        self.tema = QComboBox()
        for k, n in tema.NOMBRES.items():
            self.tema.addItem(n, k)
        self.tema.setCurrentIndex(max(0, self.tema.findData(cfg["tema"])))
        self.tema.currentIndexChanged.connect(self._tema)
        fila("Modo", self.tema)

        # Tono de Sobrio (solo se ve con ese estilo); la muestra es el color de acento del tono
        self.tono = QComboBox()
        for k, n in tema.TONOS.items():
            self.tono.addItem(_muestra(tema.muestra_tono(k)), n, k)
        self.tono.setCurrentIndex(max(0, self.tono.findData(cfg["tono"])))
        self.tono.currentIndexChanged.connect(self._tema)
        self.lbl_tono = fila("Tono", self.tono)
        self._ver_tono()

        self.movimiento = QComboBox()
        for k, n in movimiento.NIVELES.items():
            self.movimiento.addItem(n, k)
        self.movimiento.setCurrentIndex(max(0, self.movimiento.findData(cfg["movimiento"])))
        self.movimiento.currentIndexChanged.connect(self._movimiento)
        fila("Movimiento", self.movimiento)
        ayuda = QLabel("Fundidos cortos al cambiar de página, abrir diálogos y cambiar de estilo. "
                       "Suave deja solo fundidos; Apagado quita todo el movimiento.")
        ayuda.setObjectName("sub")
        ayuda.setWordWrap(True)
        lay.addWidget(ayuda)

        self.modelo = QComboBox()
        for i, (k, (_, n, desc)) in enumerate(MODELOS.items()):
            self.modelo.addItem(n, k)
            self.modelo.setItemData(i, desc, Qt.ToolTipRole)
        self.modelo.setCurrentIndex(max(0, self.modelo.findData(cfg["modelo"])))
        self.modelo.currentIndexChanged.connect(lambda: cfg.__setitem__("modelo", self.modelo.currentData()))
        fila("Modelo por defecto", self.modelo)

        self.idioma = QComboBox()
        for k, n in IDIOMAS.items():
            self.idioma.addItem(n, k)
        self.idioma.setCurrentIndex(max(0, self.idioma.findData(cfg["idioma"])))
        self.idioma.currentIndexChanged.connect(lambda: cfg.__setitem__("idioma", self.idioma.currentData()))
        fila("Idioma por defecto", self.idioma)

        carpeta = QWidget()
        ch = QHBoxLayout(carpeta)
        ch.setContentsMargins(0, 0, 0, 0)
        self.carpeta = QLineEdit(cfg["carpeta_export"])
        self.carpeta.setMinimumWidth(320)
        self.carpeta.editingFinished.connect(lambda: cfg.__setitem__("carpeta_export", self.carpeta.text()))
        ch.addWidget(self.carpeta)
        b = QPushButton("Elegir…")
        b.clicked.connect(self._elegir)
        ch.addWidget(b)
        fila("Carpeta de exportación", carpeta)

        # --- hablantes ----------------------------------------------------
        lay.addSpacing(14)
        sub = QLabel("Separar hablantes")
        sub.setStyleSheet("font-weight: 600; font-size: 11pt;")
        lay.addWidget(sub)
        if hab.disponible():
            estado = "Componente instalado."
        else:
            estado = (f"Componente no instalado: cierra la app y ejecuta <b>{SCRIPT_HABLANTES}</b> "
                      "en la carpeta del programa.")
        pasos = QLabel(
            f"{estado}<br>Para usarlo hace falta un token gratuito de Hugging Face (solo una vez):"
            f"<ol style='margin-left:-20px'>"
            f"<li>Crea una cuenta en <a href='https://huggingface.co/join'>huggingface.co</a>.</li>"
            f"<li>Abre <a href='{hab.URL_MODELO}'>el modelo de hablantes</a> y acepta sus condiciones.</li>"
            f"<li>Crea un token de tipo <i>Read</i> en <a href='{hab.URL_TOKEN}'>Settings → Access Tokens</a> "
            f"y pégalo aquí.</li></ol>")
        pasos.setTextFormat(Qt.RichText)
        pasos.setOpenExternalLinks(True)
        pasos.setWordWrap(True)
        pasos.setObjectName("sub")
        lay.addWidget(pasos)
        tok = QWidget()
        th = QHBoxLayout(tok)
        th.setContentsMargins(0, 0, 0, 0)
        self.token = QLineEdit(cfg["token_hf"])
        self.token.setEchoMode(QLineEdit.Password)
        self.token.setPlaceholderText("hf_…")
        self.token.setMinimumWidth(320)
        self.token.editingFinished.connect(self._token)
        th.addWidget(self.token)
        ver = QPushButton("Mostrar")
        ver.setObjectName("plano")
        ver.setCheckable(True)
        ver.toggled.connect(lambda v: self.token.setEchoMode(QLineEdit.Normal if v else QLineEdit.Password))
        th.addWidget(ver)
        fila("Token de Hugging Face", tok)

        lay.addSpacing(10)
        self.dispositivo = QLabel("Dispositivo: se detecta al transcribir por primera vez")
        self.dispositivo.setObjectName("sub")
        lay.addWidget(self.dispositivo)
        datos = QLabel(f"Historial guardado solo en este PC: {carpeta_datos()}")
        datos.setObjectName("sub")
        datos.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lay.addWidget(datos)
        v = QLabel(f"{APP} v{__version__}")
        v.setObjectName("sub")
        lay.addWidget(v)
        lay.addStretch(1)

    def _token(self):
        v = self.token.text().strip()
        if v != self.cfg["token_hf"]:
            self.cfg["token_hf"] = v
            self.token_cambiado.emit(v)

    def _tema(self):
        self.cfg["estilo"] = self.estilo.currentData()
        self.cfg["tema"] = self.tema.currentData()
        self.cfg["tono"] = self.tono.currentData()
        self._ver_tono()
        self.tema_cambiado.emit(tema.nombre(self.cfg))

    def _ver_tono(self):
        sobrio = self.estilo.currentData() == "sobrio"
        self.tono.setVisible(sobrio)
        self.lbl_tono.setVisible(sobrio)

    def _movimiento(self):
        self.cfg["movimiento"] = self.movimiento.currentData()
        self.movimiento_cambiado.emit(self.cfg["movimiento"])

    def _elegir(self):
        d = QFileDialog.getExistingDirectory(self, "Carpeta de exportación", self.carpeta.text())
        if d:
            self.carpeta.setText(d)
            self.cfg["carpeta_export"] = d


# ════════════════════════════════════════════════════════════════════════
#  Ventana principal
# ════════════════════════════════════════════════════════════════════════
class Ventana(QMainWindow):
    def __init__(self, cfg: Config | None = None, hist: Historial | None = None):
        super().__init__()
        self.cfg = cfg or Config()
        self.hist = hist or Historial(carpeta_datos() / "historial.db")
        movimiento.poner(self.cfg["movimiento"])
        self.setWindowTitle(APP)
        self.setAcceptDrops(True)
        self.resize(1120, 740)
        if self.cfg["geometria"]:
            try:
                self.restoreGeometry(bytes.fromhex(self.cfg["geometria"]))
            except ValueError:
                pass

        central = QWidget()
        h = QHBoxLayout(central)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)

        barra = QWidget()
        barra.setObjectName("barra")
        barra.setFixedWidth(200)
        b = QVBoxLayout(barra)
        b.setContentsMargins(10, 18, 10, 14)
        b.setSpacing(4)
        marca = QLabel(APP)
        marca.setObjectName("marca")
        b.addWidget(marca)
        self.grupo = QButtonGroup(self)
        self.stack = QStackedWidget()

        self.cola = PaginaCola(self.cfg)
        self.cola.archivos.connect(self.encolar)
        self.historial = PaginaHistorial(self.hist, self.cfg)
        self.ajustes = PaginaAjustes(self.cfg)
        self.ajustes.tema_cambiado.connect(self.aplicar_tema)
        self.ajustes.movimiento_cambiado.connect(movimiento.poner)
        self.historial.visor.pedir_hablantes.connect(self.separar_hablantes)
        self._de_visor: dict[int, int] = {}   # id de tarea → id de transcripción

        for i, (nombre, pagina) in enumerate((("Transcribir", self.cola),
                                               ("Historial", self.historial),
                                               ("Ajustes", self.ajustes))):
            btn = QPushButton(nombre)
            btn.setCheckable(True)
            self.grupo.addButton(btn, i)
            b.addWidget(btn)
            self.stack.addWidget(pagina)
        self.grupo.idClicked.connect(self.ir)
        b.addStretch(1)
        # Gato de la barra lateral (solo en los estilos Gatitos y Tinta)
        self.gato = QLabel()
        self.gato.setObjectName("gato")
        self.gato.setAlignment(Qt.AlignHCenter | Qt.AlignBottom)
        pm = QPixmap(tema.gato())
        if not pm.isNull():
            self.gato.setPixmap(pm.scaledToWidth(150, Qt.SmoothTransformation))
        b.addWidget(self.gato)
        self.lbl_disp = QLabel("")
        self.lbl_disp.setObjectName("dispositivo")
        self.lbl_disp.setWordWrap(True)
        b.addWidget(self.lbl_disp)

        h.addWidget(barra)
        # Contenido con la franja de gotas de tinta arriba (Gatitos y Tinta)
        derecha = QWidget()
        dv = QVBoxLayout(derecha)
        dv.setContentsMargins(0, 0, 0, 0)
        dv.setSpacing(0)
        self.gotas = tema.Gotas.widget(lambda: tema.color_barra(tema.nombre(self.cfg)))
        dv.addWidget(self.gotas)
        dv.addWidget(self.stack, 1)
        h.addWidget(derecha, 1)
        self.setCentralWidget(central)
        self.ir(0)

        self.motor = Motor()
        self.motor.progreso.connect(self._progreso)
        self.motor.terminado.connect(self._terminado)
        self.motor.fallo.connect(self._fallo)
        self.motor.dispositivo.connect(self._dispositivo)
        self.motor.token_hf = self.cfg["token_hf"]
        self.ajustes.token_cambiado.connect(lambda v: setattr(self.motor, "token_hf", v))
        self.motor.start()
        self.aplicar_tema(tema.nombre(self.cfg))

    def ir(self, i: int):
        self.grupo.button(i).setChecked(True)
        antes = self.stack.currentIndex()
        self.stack.setCurrentIndex(i)
        if antes != i:
            movimiento.entrar(self.stack.currentWidget(), desplazar=True)

    def aplicar_tema(self, nombre: str):
        def aplicar():
            QApplication.instance().setStyleSheet(tema.hoja(nombre))
            gatos = tema.con_gatos(nombre)
            self.gato.setVisible(gatos)
            self.gotas.setVisible(gatos)
            self.gotas.update()
            self.setWindowIcon(icono(tema.color(nombre, "acento")))
            if hasattr(self, "historial"):
                self.historial.visor.refrescar_colores()
        movimiento.fundir_cambio(self.centralWidget(), aplicar)

    # --- arrastrar y soltar (en cualquier parte de la ventana) ------------
    @staticmethod
    def _validas(mime) -> list[str]:
        if not mime.hasUrls():
            return []
        return [u.toLocalFile() for u in mime.urls()
                if u.isLocalFile() and Path(u.toLocalFile()).suffix.lower() in EXTENSIONES]

    def dragEnterEvent(self, e):
        if self._validas(e.mimeData()):
            e.acceptProposedAction()
            self.ir(0)
            self.cola.zona.activa(True)

    def dragLeaveEvent(self, e):
        self.cola.zona.activa(False)

    def dropEvent(self, e):
        self.cola.zona.activa(False)
        rutas = self._validas(e.mimeData())
        if rutas:
            e.acceptProposedAction()
            self.encolar(rutas)

    # --- cola ---------------------------------------------------------------
    def _falta_token(self) -> bool:
        if self.cfg["token_hf"]:
            return False
        QMessageBox.information(
            self, "Separar hablantes",
            "Para separar hablantes falta el token de Hugging Face.\n\n"
            "En Ajustes están los pasos (son gratis y solo se hacen una vez).")
        self.ir(2)
        self.ajustes.token.setFocus()
        return True

    def encolar(self, rutas: list[str]):
        op = self.cola.opciones()
        if op["hablantes"] and self._falta_token():
            return
        for r in rutas:
            t = Tarea(ruta=r, **op)
            tarjeta = TarjetaTarea(t)
            tarjeta.cancelar.connect(self.motor.cancelar)
            tarjeta.abrir.connect(self.abrir_transcripcion)
            self.cola.agregar(tarjeta)
            self.motor.encolar(t)
        self.ir(0)

    def separar_hablantes(self, trans_id: int, num):
        visor = self.historial.visor
        if self._falta_token():
            visor.fin_hablantes(trans_id)
            return
        t = self.hist.obtener(trans_id)
        tarea = Tarea(ruta=t["archivo"], tipo="hablantes", trans_id=trans_id,
                      segmentos=t["segmentos"], num_hablantes=num, hablantes=True)
        self._de_visor[tarea.id] = trans_id
        self.motor.encolar(tarea)

    def _progreso(self, tid, frac, eta, texto):
        if tid in self._de_visor:
            v = self.historial.visor
            if v.t and v.t["id"] == self._de_visor[tid]:
                v.mostrar_estado(texto)
            return
        if tid in self.cola.tarjetas:
            self.cola.tarjetas[tid].progreso(frac, eta, texto)

    def _terminado(self, tid, r):
        if tid in self._de_visor:
            trans_id = self._de_visor.pop(tid)
            self.hist.reemplazar_segmentos(trans_id, r["segmentos"])
            n = len({s["hablante"] for s in r["segmentos"] if s.get("hablante")})
            self.historial.visor.fin_hablantes(
                trans_id, f"Listo: {n} hablantes en {hms(r.get('segundos') or 0)} ({r.get('dispositivo')}). "
                          "Usa «Hablantes…» para ponerles nombre.")
            QApplication.alert(self)
            return
        trans_id = self.hist.guardar(r)
        if tid in self.cola.tarjetas:
            self.cola.tarjetas[tid].listo(trans_id, r)
        self.cola.actualizar_resumen()
        self.historial.refrescar()
        QApplication.alert(self)

    def _fallo(self, tid, msg):
        if tid in self._de_visor:
            self.historial.visor.fin_hablantes(self._de_visor.pop(tid),
                                               f"No se pudieron separar los hablantes: {msg}", error=True)
            return
        if tid in self.cola.tarjetas:
            self.cola.tarjetas[tid].fallida(msg)
        self.cola.actualizar_resumen()

    def _dispositivo(self, d):
        self.lbl_disp.setText(f"Usando {d}")
        self.ajustes.dispositivo.setText(f"Dispositivo: {d}")

    def abrir_transcripcion(self, trans_id: int, idx: int | None = None, reproducir: bool = True):
        self.ir(1)
        self.historial.abrir(trans_id, idx, reproducir)

    def traer_al_frente(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def pedido(self, args: list[str]):
        """Lo que pide otra instancia o la línea de órdenes: --abrir ID [--fragmento N] (lo usa Eco)."""
        self.traer_al_frente()
        tid, idx = _leer_abrir(args)
        if tid is not None:
            # sin reproducir: queda en el minuto y le das play cuando quieras
            self.abrir_transcripcion(tid, idx, reproducir=False)

    def closeEvent(self, e):
        if self.motor.pendientes():
            r = QMessageBox.question(self, "Salir",
                                     "Hay transcripciones en curso o en cola. ¿Salir de todos modos?")
            if r != QMessageBox.Yes:
                e.ignore()
                return
        self.cfg["geometria"] = bytes(self.saveGeometry()).hex()
        self.historial.visor.detener()
        self.motor.detener()
        self.motor.wait(3000)
        e.accept()


def _registro():
    """Con pythonw (acceso directo) no hay consola: sys.stdout/stderr son None y
    cualquier librería que imprima algo (barras de descarga de Hugging Face,
    avisos de pyannote…) revienta con «'NoneType' object has no attribute 'write'».
    Se redirige todo a un archivo de registro, que además sirve para diagnosticar."""
    if sys.stdout is not None and sys.stderr is not None:
        return
    ruta = carpeta_datos() / "registro.log"
    try:
        if ruta.exists() and ruta.stat().st_size > 2_000_000:
            ruta.replace(ruta.with_suffix(".log.1"))
        f = open(ruta, "a", encoding="utf-8", buffering=1)
    except OSError:
        f = open(os.devnull, "w")
    f.write(f"\n===== {datetime.now():%Y-%m-%d %H:%M:%S} · {APP} v{__version__} =====\n")
    sys.stdout = sys.stdout or f
    sys.stderr = sys.stderr or f


def _leer_abrir(args: list[str]) -> tuple[int | None, int | None]:
    def valor(nombre):
        if nombre in args:
            i = args.index(nombre)
            if i + 1 < len(args):
                try:
                    return int(args[i + 1])
                except ValueError:
                    return None
        return None
    return valor("--abrir"), valor("--fragmento")


def _nombre_instancia() -> str:
    usuario = os.environ.get("USERNAME") or os.environ.get("USER") or "yo"
    return "mateo-transcriptor-" + "".join(c for c in usuario if c.isalnum())


def main():
    _registro()
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("mateo.transcriptor")
        except Exception:
            pass
    app = QApplication(sys.argv)
    app.setApplicationName(APP)
    if sys.platform.startswith("linux"):
        app.setDesktopFileName("transcriptor")   # enlaza la ventana con su lanzador (icono en Wayland)
    # Una sola ventana: si ya está abierta, se le pasa el pedido (p. ej. abrir una clase desde Eco)
    from PySide6.QtNetwork import QLocalServer, QLocalSocket
    args = sys.argv[1:]
    nombre = _nombre_instancia()
    sock = QLocalSocket()
    sock.connectToServer(nombre)
    if sock.waitForConnected(300):
        sock.write(json.dumps(args).encode("utf-8"))
        sock.flush()
        sock.waitForBytesWritten(500)
        sock.disconnectFromServer()
        return
    QLocalServer.removeServer(nombre)
    servidor = QLocalServer()
    servidor.listen(nombre)

    tema.cargar_fuentes()
    movimiento.instalar(app)
    w = Ventana()
    w.show()

    def llega():
        c = servidor.nextPendingConnection()
        if not c:
            return

        def leer():
            try:
                w.pedido(json.loads(bytes(c.readAll()).decode("utf-8") or "[]"))
            except ValueError:
                w.traer_al_frente()
            c.disconnectFromServer()
        c.readyRead.connect(leer)
    servidor.newConnection.connect(llega)
    if _leer_abrir(args)[0] is not None:
        QTimer.singleShot(200, lambda: w.pedido(args))
    codigo = app.exec()
    # Todo ya está guardado (SQLite confirma cada cambio). Salida directa para no
    # esperar a un modelo que siga cargando o decodificando un audio largo.
    os._exit(codigo)
