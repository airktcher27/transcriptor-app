"""Movimiento de las apps de Mateo (diseno-apps 1.0.0), versión de escritorio.

Fundidos cortos y opcionales: nada pasa de 200 ms y nada espera a que termine un efecto para responder.
  completo  la página que llega sube un poco mientras aparece; diálogos, tarjetas y cambio de estilo se funden
  suave     solo fundidos (nada se desplaza)
  apagado   nada se anima
"Según el sistema" sigue la opción de animaciones de Windows, KDE o GNOME: si están apagadas, queda en Suave
(igual que «reducir movimiento» en las apps web).

La transcripción no pasa por aquí: todo corre en la interfaz y solo mientras dura cada efecto.
"""
import os
import shutil
import subprocess
from pathlib import Path

from PySide6.QtCore import (QAbstractAnimation, QEasingCurve, QEvent, QObject, QParallelAnimationGroup,
                            QPoint, QPropertyAnimation, Qt)
from PySide6.QtWidgets import QDialog, QFileDialog, QGraphicsOpacityEffect, QLabel, QWidget

NIVELES = {"sistema": "Según el sistema", "completo": "Completo", "suave": "Suave", "apagado": "Apagado"}
DURACION = {"completo": 200, "suave": 140}   # ms; la base pide 200 como máximo
DESPLAZA = 12                                # px que sube lo que entra (solo en Completo)

_nivel = "completo"
_reduce_sistema: bool | None = None
_activos: list[QWidget] = []                 # widgets con un fundido en curso (para no anidar efectos)


# ── nivel ──────────────────────────────────────────────────────────────────
def _detectar_reduce() -> bool:
    """True si el sistema tiene las animaciones apagadas."""
    try:
        if os.name == "nt":
            import ctypes
            v = ctypes.c_int(1)
            # SPI_GETCLIENTAREAANIMATION: «Mostrar animaciones en Windows»
            if ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(v), 0):
                return not v.value
            return False
        kde = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "kdeglobals"
        if kde.is_file():
            import configparser
            cp = configparser.ConfigParser(strict=False, interpolation=None)
            cp.read(kde, encoding="utf-8")
            f = cp.get("KDE", "AnimationDurationFactor", fallback=None)
            if f is not None:
                return float(f) == 0
        if shutil.which("gsettings"):
            r = subprocess.run(["gsettings", "get", "org.gnome.desktop.interface", "enable-animations"],
                               capture_output=True, text=True, timeout=2)
            if r.returncode == 0:
                return r.stdout.strip() == "false"
    except Exception:
        pass
    return False


def sistema_reduce() -> bool:
    global _reduce_sistema
    if _reduce_sistema is None:
        _reduce_sistema = _detectar_reduce()
    return _reduce_sistema


def poner(nivel_pedido: str) -> str:
    """Fija el nivel desde los ajustes ("sistema" se resuelve aquí) y devuelve el nivel efectivo."""
    global _nivel
    n = nivel_pedido if nivel_pedido in NIVELES else "sistema"
    if n == "sistema":
        n = "suave" if sistema_reduce() else "completo"
    _nivel = n
    if n == "apagado":
        for w in list(_activos):
            _parar(w)
    return _nivel


def nivel() -> str:
    return _nivel


def activo() -> bool:
    return _nivel != "apagado"


def duracion() -> int:
    return DURACION.get(_nivel, 0)


# ── fundido de un widget ───────────────────────────────────────────────────
def _vivo(w) -> bool:
    try:
        w.objectName()
        return True
    except RuntimeError:   # el objeto de Qt ya se borró
        return False


def _parar(w: QWidget) -> None:
    """Termina en seco el fundido de w (queda visible y en su sitio)."""
    if w in _activos:
        _activos.remove(w)
    if not _vivo(w):
        return
    g = getattr(w, "_mv_grupo", None)
    w._mv_grupo = None
    if g is not None:
        try:
            g.stop()
        except RuntimeError:
            pass
    ef = getattr(w, "_mv_efecto", None)
    w._mv_efecto = None
    if ef is not None and w.graphicsEffect() is ef:
        w.setGraphicsEffect(None)
    fin = getattr(w, "_mv_fin", None)
    w._mv_fin = None
    if fin is not None:
        w.move(fin)


def entrar(w: QWidget, desplazar: bool = False) -> None:
    """Hace aparecer w con un fundido (y, en Completo y si se pide, subiendo unos píxeles)."""
    if not activo() or w is None or not w.window().isVisible():
        return
    # Qt no admite bien efectos anidados: si un contenedor ya se está fundiendo, w aparece con él;
    # si w contiene piezas que se están fundiendo, esas terminan ya.
    for otro in list(_activos):
        if not _vivo(otro):
            _activos.remove(otro)
        elif otro is not w and otro.isAncestorOf(w):
            return
        elif otro is w or w.isAncestorOf(otro):
            _parar(otro)

    dur = duracion()
    ef = QGraphicsOpacityEffect(w)
    ef.setOpacity(0.0)
    w.setGraphicsEffect(ef)
    grupo = QParallelAnimationGroup(w)
    a = QPropertyAnimation(ef, b"opacity", grupo)
    a.setDuration(dur)
    a.setStartValue(0.0)
    a.setEndValue(1.0)
    a.setEasingCurve(QEasingCurve.Type.OutCubic)
    grupo.addAnimation(a)
    fin = None
    if desplazar and _nivel == "completo":
        fin = QPoint(w.pos())
        m = QPropertyAnimation(w, b"pos", grupo)
        m.setDuration(dur)
        m.setStartValue(fin + QPoint(0, DESPLAZA))
        m.setEndValue(fin)
        m.setEasingCurve(QEasingCurve.Type.OutCubic)
        grupo.addAnimation(m)
    w._mv_grupo, w._mv_efecto, w._mv_fin = grupo, ef, fin
    _activos.append(w)

    def listo():
        if getattr(w, "_mv_grupo", None) is grupo:
            w._mv_grupo = None
            w._mv_fin = None
            if w.graphicsEffect() is ef:
                w.setGraphicsEffect(None)   # sin efecto, el widget se pinta directo (nada más lento)
            w._mv_efecto = None
            if w in _activos:
                _activos.remove(w)

    grupo.finished.connect(listo)
    grupo.start()


# ── cambio de estilo: la vista vieja se desvanece sobre la nueva ───────────
def fundir_cambio(contenedor: QWidget, aplicar) -> None:
    """Llama aplicar() (p. ej. poner la hoja de estilo nueva) y funde la imagen anterior encima."""
    if not activo() or not contenedor.isVisible():
        aplicar()
        return
    foto = contenedor.grab()
    capa = QLabel(contenedor)
    capa.setObjectName("mvCapa")
    capa.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
    capa.setStyleSheet("background: transparent; border: none; padding: 0;")
    capa.setPixmap(foto)
    capa.setGeometry(contenedor.rect())
    capa.show()
    capa.raise_()
    aplicar()
    ef = QGraphicsOpacityEffect(capa)
    ef.setOpacity(1.0)
    capa.setGraphicsEffect(ef)
    a = QPropertyAnimation(ef, b"opacity", capa)
    a.setDuration(duracion())
    a.setStartValue(1.0)
    a.setEndValue(0.0)
    a.setEasingCurve(QEasingCurve.Type.InOutQuad)
    a.finished.connect(capa.deleteLater)
    a.start()


# ── barras de progreso que avanzan suave (solo Completo) ───────────────────
def valor(barra, v: int) -> None:
    a = getattr(barra, "_mv_valor", None)
    if a is not None:
        a.stop()
    if _nivel != "completo" or barra.maximum() <= barra.minimum() or not barra.isVisible() or v < barra.value():
        barra.setValue(v)
        return
    if a is None:
        a = QPropertyAnimation(barra, b"value", barra)
        a.setDuration(180)
        a.setEasingCurve(QEasingCurve.Type.OutCubic)
        barra._mv_valor = a
    a.setStartValue(barra.value())
    a.setEndValue(v)
    a.start()


def parar_valor(barra) -> None:
    a = getattr(barra, "_mv_valor", None)
    if a is not None:
        a.stop()


# ── diálogos que aparecen con un fundido ───────────────────────────────────
class _Dialogos(QObject):
    """Filtro de la aplicación: funde cada diálogo (y aviso de QMessageBox) al mostrarse."""

    def eventFilter(self, obj, ev):
        if (ev.type() == QEvent.Type.Show and activo() and isinstance(obj, QDialog)
                and not isinstance(obj, QFileDialog) and obj.isWindow()):
            obj.setWindowOpacity(0.0)
            a = QPropertyAnimation(obj, b"windowOpacity", obj)
            a.setDuration(duracion())
            a.setStartValue(0.0)
            a.setEndValue(1.0)
            a.setEasingCurve(QEasingCurve.Type.OutCubic)
            a.start(QAbstractAnimation.DeletionPolicy.DeleteWhenStopped)
        return False


_filtro: _Dialogos | None = None


def instalar(app) -> None:
    """Activa el fundido de diálogos en toda la aplicación (una vez). Solo donde la ventana puede cambiar
    de opacidad (Windows, X11, macOS): en Wayland Qt no lo permite y los diálogos aparecen como siempre."""
    global _filtro
    if app.platformName() not in ("windows", "xcb", "cocoa"):
        return
    if _filtro is None:
        _filtro = _Dialogos(app)
        app.installEventFilter(_filtro)
