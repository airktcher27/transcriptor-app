"""Interfaz del Transcriptor (PySide6)."""
import bisect
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QIcon, QPainter, QPixmap
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QCheckBox, QComboBox, QDialog, QFileDialog, QFrame,
    QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem,
    QMainWindow, QMessageBox, QProgressBar, QPushButton, QScrollArea, QSlider,
    QSplitter, QStackedWidget, QVBoxLayout, QWidget,
)

from . import APP, __version__, tema
from .config import Config, carpeta_datos
from .db import Historial
from .exportar import FORMATOS, exportar, hms
from .motor import EXTENSIONES, IDIOMAS, MODELOS, Motor, Tarea

FILTRO_ARCHIVOS = "Audio y video (" + " ".join(f"*{e}" for e in sorted(EXTENSIONES)) + ")"


def icono(acento: str = "#8b6dff") -> QIcon:
    px = QPixmap(64, 64)
    px.fill(Qt.transparent)
    p = QPainter(px)
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(QColor(acento))
    p.setPen(Qt.NoPen)
    p.drawRoundedRect(0, 0, 64, 64, 16, 16)
    p.setBrush(QColor("#ffffff"))
    for i, h in enumerate((14, 26, 38, 22, 30, 12)):
        x = 9 + i * 8
        p.drawRoundedRect(x, 32 - h // 2, 5, h, 2.5, 2.5)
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
        etiqueta = QLabel(f"{MODELOS[tarea.modelo][1]} · {IDIOMAS[tarea.idioma]}")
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
            self.barra.setRange(0, 0)   # animación indeterminada
        else:
            self.barra.setRange(0, 1000)
            self.barra.setValue(int(frac * 1000))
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
        self.barra.setRange(0, 1000)
        self.barra.setValue(1000)
        dur = hms(r.get("duracion") or 0)
        tardo = hms(r.get("segundos") or 0)
        self.estado.setText(f"Lista · {dur} de audio en {tardo} · {r.get('dispositivo', '')}")
        self._tipo("ok")
        self.boton.setText("Abrir")
        self.boton.setEnabled(True)

    def fallida(self, msg: str):
        self.terminada = True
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
        for k, (_, nombre) in MODELOS.items():
            self.modelo.addItem(nombre, k)
        self.modelo.setItemData(0, "large-v3-turbo · rápido y muy bueno con audio limpio", Qt.ToolTipRole)
        self.modelo.setItemData(1, "large-v3 · más lento; mejor con ruido, acentos o jerga", Qt.ToolTipRole)
        self.modelo.setCurrentIndex(max(0, self.modelo.findData(cfg["modelo"])))
        opciones.addWidget(self.modelo)
        opciones.addSpacing(16)
        opciones.addWidget(QLabel("Idioma"))
        self.idioma = QComboBox()
        for k, nombre in IDIOMAS.items():
            self.idioma.addItem(nombre, k)
        self.idioma.setCurrentIndex(max(0, self.idioma.findData(cfg["idioma"])))
        opciones.addWidget(self.idioma)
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

    def opciones(self) -> tuple[str, str]:
        return self.modelo.currentData(), self.idioma.currentData()

    def _elegir(self):
        rutas, _ = QFileDialog.getOpenFileNames(self, "Elegir audios o videos", "", FILTRO_ARCHIVOS)
        if rutas:
            self.archivos.emit(rutas)

    def agregar(self, tarjeta: TarjetaTarea):
        self.tarjetas[tarjeta.tarea.id] = tarjeta
        self.lista.insertWidget(self.lista.count() - 1, tarjeta)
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
class Visor(QWidget):
    cambio = Signal()       # renombrada / eliminada / editada → refrescar historial

    def __init__(self, hist: Historial, cfg: Config):
        super().__init__()
        self.hist, self.cfg = hist, cfg
        self.t: dict | None = None
        self.inicios: list[float] = []
        self._arrastrando = False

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
        for texto, fn, tip in (
            ("Renombrar", self._renombrar, ""),
            ("Exportar…", self._exportar, ""),
            ("Audio", self._mostrar_audio, "Mostrar el archivo de audio en el explorador"),
            ("Eliminar", self._eliminar, ""),
        ):
            b = QPushButton(texto)
            if texto == "Exportar…":
                b.setObjectName("primario")
            elif texto != "Eliminar":
                b.setObjectName("plano")
            else:
                b.setObjectName("plano")
            b.setToolTip(tip)
            b.clicked.connect(fn)
            cab.addWidget(b)
        c.addLayout(cab)
        self.meta = QLabel()
        self.meta.setObjectName("sub")
        c.addWidget(self.meta)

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

        self.segs = QListWidget()
        self.segs.setObjectName("segmentos")
        self.segs.setWordWrap(True)
        self.segs.setUniformItemSizes(False)
        self.segs.itemClicked.connect(self._saltar)
        self.segs.itemDoubleClicked.connect(self._editar)
        self.segs.setToolTip("Clic: reproducir desde ahí · Doble clic: corregir el texto")
        c.addWidget(self.segs, 1)

        lay.addWidget(self.cuerpo, 1)
        self.cuerpo.setVisible(False)

    # --- carga ------------------------------------------------------------
    def abrir(self, tid: int, idx: int | None = None):
        t = self.hist.obtener(tid)
        if not t:
            return
        mismo = self.t and self.t["id"] == tid
        self.t = t
        self.vacio.setVisible(False)
        self.cuerpo.setVisible(True)
        self.titulo.setText(t["titulo"])
        partes = [_fecha(t["creada"]), f"duración {hms(t['duracion'] or 0)}",
                  MODELOS.get(t["modelo"], ("", t["modelo"]))[1], t.get("idioma") or "",
                  f"{len(t['segmentos'])} fragmentos"]
        self.meta.setText("  ·  ".join(p for p in partes if p))

        self.segs.clear()
        self.inicios = [s["inicio"] for s in t["segmentos"]]
        for s in t["segmentos"]:
            it = QListWidgetItem(self._texto_item(s))
            it.setData(Qt.UserRole, s["idx"])
            self.segs.addItem(it)

        if not mismo:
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
            self.ir_a(idx, reproducir=True)

    @staticmethod
    def _texto_item(s: dict) -> str:
        txt = f"{s['hablante']}: {s['texto']}" if s.get("hablante") else s["texto"]
        return f"{hms(s['inicio']):>8}    {txt}"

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
            it.setText(self._texto_item(s))

    def _renombrar(self):
        nuevo, ok = QInputDialog.getText(self, "Renombrar", "Título:", text=self.t["titulo"])
        nuevo = nuevo.strip()
        if ok and nuevo:
            self.hist.renombrar(self.t["id"], nuevo)
            self.t["titulo"] = nuevo
            self.titulo.setText(nuevo)
            self.cambio.emit()

    def _exportar(self):
        DialogoExportar(self.t, self.cfg, self).exec()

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

    def abrir(self, tid: int):
        self.buscar.clear()
        self.refrescar()
        self.visor.abrir(tid)


# ════════════════════════════════════════════════════════════════════════
#  Exportar
# ════════════════════════════════════════════════════════════════════════
class DialogoExportar(QDialog):
    def __init__(self, t: dict, cfg: Config, padre=None):
        super().__init__(padre)
        self.t, self.cfg = t, cfg
        self.setWindowTitle("Exportar")
        self.setMinimumWidth(460)
        lay = QVBoxLayout(self)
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

    def _exportar(self):
        formatos = [k for k, cb in self.checks.items() if cb.isChecked()]
        if not formatos:
            QMessageBox.information(self, "Exportar", "Elige al menos un formato.")
            return
        carpeta = Path(self.carpeta.text().strip() or self.cfg["carpeta_export"])
        try:
            hechos = exportar(self.t, formatos, carpeta, self.tiempos.isChecked())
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

        self.tema = QComboBox()
        for k, n in tema.NOMBRES.items():
            self.tema.addItem(n, k)
        self.tema.setCurrentIndex(max(0, self.tema.findData(cfg["tema"])))
        self.tema.currentIndexChanged.connect(self._tema)
        fila("Tema", self.tema)

        self.modelo = QComboBox()
        for k, (_, n) in MODELOS.items():
            self.modelo.addItem(n, k)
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

    def _tema(self):
        k = self.tema.currentData()
        self.cfg["tema"] = k
        self.tema_cambiado.emit(k)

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
        self.lbl_disp = QLabel("")
        self.lbl_disp.setObjectName("dispositivo")
        self.lbl_disp.setWordWrap(True)
        b.addWidget(self.lbl_disp)

        h.addWidget(barra)
        h.addWidget(self.stack, 1)
        self.setCentralWidget(central)
        self.ir(0)

        self.motor = Motor()
        self.motor.progreso.connect(self._progreso)
        self.motor.terminado.connect(self._terminado)
        self.motor.fallo.connect(self._fallo)
        self.motor.dispositivo.connect(self._dispositivo)
        self.motor.start()
        self.aplicar_tema(self.cfg["tema"])

    def ir(self, i: int):
        self.grupo.button(i).setChecked(True)
        self.stack.setCurrentIndex(i)

    def aplicar_tema(self, nombre: str):
        QApplication.instance().setStyleSheet(tema.hoja(nombre))
        self.setWindowIcon(icono(tema.color(nombre, "acento")))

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
    def encolar(self, rutas: list[str]):
        modelo, idioma = self.cola.opciones()
        for r in rutas:
            t = Tarea(ruta=r, modelo=modelo, idioma=idioma)
            tarjeta = TarjetaTarea(t)
            tarjeta.cancelar.connect(self.motor.cancelar)
            tarjeta.abrir.connect(self.abrir_transcripcion)
            self.cola.agregar(tarjeta)
            self.motor.encolar(t)
        self.ir(0)

    def _progreso(self, tid, frac, eta, texto):
        if tid in self.cola.tarjetas:
            self.cola.tarjetas[tid].progreso(frac, eta, texto)

    def _terminado(self, tid, r):
        trans_id = self.hist.guardar(r)
        if tid in self.cola.tarjetas:
            self.cola.tarjetas[tid].listo(trans_id, r)
        self.cola.actualizar_resumen()
        self.historial.refrescar()
        QApplication.alert(self)

    def _fallo(self, tid, msg):
        if tid in self.cola.tarjetas:
            self.cola.tarjetas[tid].fallida(msg)
        self.cola.actualizar_resumen()

    def _dispositivo(self, d):
        self.lbl_disp.setText(f"Usando {d}")
        self.ajustes.dispositivo.setText(f"Dispositivo: {d}")

    def abrir_transcripcion(self, trans_id: int):
        self.ir(1)
        self.historial.abrir(trans_id)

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


def main():
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("mateo.transcriptor")
        except Exception:
            pass
    app = QApplication(sys.argv)
    app.setApplicationName(APP)
    w = Ventana()
    w.show()
    codigo = app.exec()
    # Todo ya está guardado (SQLite confirma cada cambio). Salida directa para no
    # esperar a un modelo que siga cargando o decodificando un audio largo.
    os._exit(codigo)
