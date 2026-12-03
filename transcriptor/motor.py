"""Motor de transcripción: faster-whisper en un hilo aparte, con cola.

Usa la GPU (CUDA, float16). Si CUDA no está disponible o faltan sus librerías,
sigue en CPU (int8) y avisa: mucho más lento, pero no se queda colgado.
"""
import gc
import itertools
import os
import queue
import sys
import threading
import time
import traceback
from dataclasses import dataclass, field
from pathlib import Path

from PySide6.QtCore import QThread, Signal

MODELOS = {
    "rapido": ("large-v3-turbo", "Rápido"),
    "preciso": ("large-v3", "Preciso"),
}
IDIOMAS = {"es": "Español", "en": "Inglés", "pt": "Portugués", "auto": "Detectar"}
EXTENSIONES = {".mp3", ".m4a", ".wav", ".mp4", ".ogg", ".opus", ".flac",
               ".aac", ".wma", ".webm", ".mkv", ".mov"}

_ids = itertools.count(1)


def registrar_dlls_cuda():
    """En Windows, las DLL de cuBLAS/cuDNN instaladas por pip (paquetes nvidia-*)
    no están en el PATH: hay que registrarlas antes de cargar el modelo."""
    if os.name != "nt":
        return
    bases = {Path(sys.prefix) / "Lib" / "site-packages"}
    try:
        import site
        bases.update(Path(p) for p in site.getsitepackages())
    except Exception:
        pass
    for base in bases:
        for b in (base / "nvidia").glob("*/bin"):
            try:
                os.add_dll_directory(str(b))
            except OSError:
                pass
            os.environ["PATH"] = str(b) + os.pathsep + os.environ.get("PATH", "")


@dataclass
class Tarea:
    ruta: str
    modelo: str = "rapido"
    idioma: str = "es"
    hablantes: bool = False
    num_hablantes: int | None = None       # None = que pyannote lo decida
    tipo: str = "transcribir"              # transcribir | hablantes (sobre una ya hecha)
    trans_id: int | None = None
    segmentos: list | None = None
    id: int = field(default_factory=lambda: next(_ids))
    cancelada: bool = False


class Cancelada(Exception):
    pass


def _es_error_cuda(e: Exception) -> bool:
    m = str(e).lower()
    return any(k in m for k in ("cuda", "cudnn", "cublas", "gpu", "dll"))


class Motor(QThread):
    # id, fracción (0–1, o -1 = indeterminado), segundos restantes (-1 = ?), estado
    progreso = Signal(int, float, float, str)
    terminado = Signal(int, dict)
    fallo = Signal(int, str)
    dispositivo = Signal(str)

    def __init__(self):
        super().__init__()
        self._cola: queue.Queue = queue.Queue()
        self._tareas: dict[int, Tarea] = {}
        self._lock = threading.Lock()
        self._modelo = None
        self._nombre = None
        self._dispositivo = None
        self._forzar_cpu = False
        self.token_hf = ""
        self._diarizador = None

    # --- API desde la interfaz ------------------------------------------
    def encolar(self, t: Tarea):
        with self._lock:
            self._tareas[t.id] = t
        self._cola.put(t.id)

    def cancelar(self, tid: int):
        with self._lock:
            if tid in self._tareas:
                self._tareas[tid].cancelada = True

    def pendientes(self) -> int:
        with self._lock:
            return sum(1 for t in self._tareas.values() if not t.cancelada)

    def detener(self):
        with self._lock:
            for t in self._tareas.values():
                t.cancelada = True
        self._cola.put(None)

    # --- hilo -------------------------------------------------------------
    def run(self):
        registrar_dlls_cuda()
        while True:
            tid = self._cola.get()
            if tid is None:
                break
            with self._lock:
                t = self._tareas.get(tid)
            if t is None:
                continue
            try:
                if t.cancelada:
                    raise Cancelada
                if t.tipo == "hablantes":
                    self.terminado.emit(t.id, self._solo_hablantes(t))
                else:
                    self.terminado.emit(t.id, self._procesar(t))
            except Cancelada:
                self.fallo.emit(t.id, "Cancelada")
            except Exception as e:  # noqa: BLE001
                traceback.print_exc()
                self.fallo.emit(t.id, f"{type(e).__name__}: {e}")
            finally:
                with self._lock:
                    self._tareas.pop(tid, None)

    def _cargar(self, clave: str):
        nombre = MODELOS[clave][0]
        if self._nombre == nombre and self._modelo is not None:
            return
        self._modelo = None
        gc.collect()
        from faster_whisper import WhisperModel

        if not self._forzar_cpu:
            try:
                self._modelo = WhisperModel(nombre, device="cuda", compute_type="float16")
                self._dispositivo = "GPU (CUDA)"
            except Exception as e:  # noqa: BLE001
                if not _es_error_cuda(e) and "out of memory" not in str(e).lower():
                    raise
                self._forzar_cpu = True
        if self._modelo is None:
            self._modelo = WhisperModel(nombre, device="cpu", compute_type="int8")
            self._dispositivo = "CPU (sin GPU: más lento)"
        self._nombre = nombre
        self.dispositivo.emit(self._dispositivo)

    def _procesar(self, t: Tarea) -> dict:
        nombre_modelo = MODELOS[t.modelo][1]
        self.progreso.emit(t.id, -1, -1,
                           f"Cargando modelo {nombre_modelo}… (la primera vez se descarga, ~1,5–3 GB)")
        self._cargar(t.modelo)
        try:
            return self._transcribir(t)
        except Cancelada:
            raise
        except Exception as e:  # noqa: BLE001
            # cuDNN suele fallar recién al transcribir, no al cargar: reintento en CPU.
            if self._forzar_cpu or not _es_error_cuda(e):
                raise
            self._forzar_cpu = True
            self._nombre = None
            self.progreso.emit(t.id, -1, -1, "La GPU falló; reintentando en CPU…")
            self._cargar(t.modelo)
            return self._transcribir(t)

    def _transcribir(self, t: Tarea) -> dict:
        self.progreso.emit(t.id, -1, -1, "Leyendo audio…")
        idioma = None if t.idioma == "auto" else t.idioma
        segs_iter, info = self._modelo.transcribe(
            t.ruta, language=idioma, beam_size=5, vad_filter=True,
            word_timestamps=t.hablantes,   # hace falta para partir donde cambia el hablante
        )
        escala = 0.85 if t.hablantes else 1.0
        dur = float(info.duration or 0)
        segs = []
        t0 = time.monotonic()
        self.progreso.emit(t.id, 0, -1, "Transcribiendo…")
        for s in segs_iter:
            if t.cancelada:
                raise Cancelada
            texto = s.text.strip()
            if texto:
                seg = {"inicio": float(s.start), "fin": float(s.end), "texto": texto}
                if t.hablantes and s.words:
                    seg["palabras"] = [(float(w.start), float(w.end), w.word) for w in s.words]
                segs.append(seg)
            if dur > 0:
                frac = min(max(s.end / dur, 0.0), 1.0)
                trans = time.monotonic() - t0
                eta = trans * (1 - frac) / frac if frac > 0.02 else -1
                self.progreso.emit(t.id, frac * escala, eta, "Transcribiendo…")
        aviso = None
        if t.hablantes:
            # Si la separación falla, no se pierde la transcripción: se guarda sin
            # hablantes y se puede reintentar luego desde el historial.
            from .hablantes import asignar_con_palabras
            try:
                turnos = self._turnos(t, t.ruta, base=0.85)
                segs = asignar_con_palabras(segs, turnos)
            except Cancelada:
                raise
            except Exception as e:  # noqa: BLE001
                traceback.print_exc()
                aviso = f"Transcrita, pero no se separaron los hablantes: {e}"
                for sg in segs:
                    sg.pop("palabras", None)
        return {
            "aviso": aviso,
            "titulo": Path(t.ruta).stem,
            "archivo": str(Path(t.ruta).resolve()),
            "duracion": dur,
            "modelo": t.modelo,
            "idioma": info.language,
            "segmentos": segs,
            "dispositivo": self._dispositivo,
            "segundos": time.monotonic() - t0,
        }

    # --- hablantes ----------------------------------------------------------
    def _turnos(self, t: Tarea, ruta: str, base: float):
        from .hablantes import Diarizador

        if t.cancelada:
            raise Cancelada
        if not self.token_hf:
            raise RuntimeError("Falta el token de Hugging Face (Ajustes) para separar hablantes")
        if self._diarizador is None:
            self._diarizador = Diarizador()
        self.progreso.emit(t.id, base, -1,
                           "Separando hablantes: cargando modelo… (la primera vez se descarga)")
        self._diarizador.cargar(self.token_hf)
        return self._diarizador.turnos(
            ruta, t.num_hablantes,
            progreso=lambda txt: self.progreso.emit(t.id, base, -1, f"Separando hablantes: {txt}…"))

    def _solo_hablantes(self, t: Tarea) -> dict:
        """Separa hablantes en una transcripción que ya existe (sin volver a transcribir)."""
        from .hablantes import asignar_por_fragmento

        t0 = time.monotonic()
        turnos = self._turnos(t, t.ruta, base=-1)
        return {"trans_id": t.trans_id,
                "segmentos": asignar_por_fragmento(t.segmentos, turnos),
                "segundos": time.monotonic() - t0,
                "dispositivo": self._diarizador.dispositivo}
