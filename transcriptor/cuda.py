"""Librerías de CUDA/cuDNN instaladas por pip (paquetes nvidia-*), en Windows y en Linux.

Sin dependencias de Qt: app.py lo importa antes que nada.
"""
import os
import sys
from pathlib import Path

_MARCA = "TRANSCRIPTOR_CUDA_LISTO"


def _site_packages() -> list[Path]:
    bases: list[Path] = []
    try:
        import site
        bases += [Path(p) for p in site.getsitepackages()]
    except Exception:  # noqa: BLE001
        pass
    if os.name == "nt":
        bases.append(Path(sys.prefix) / "Lib" / "site-packages")
    else:
        v = f"python{sys.version_info.major}.{sys.version_info.minor}"
        bases.append(Path(sys.prefix) / "lib" / v / "site-packages")
    vistos, salida = set(), []
    for b in bases:
        if b.is_dir() and b not in vistos:
            vistos.add(b)
            salida.append(b)
    return salida


def registrar_dlls_windows():
    """En Windows, las DLL de cuBLAS/cuDNN no están en el PATH: se registran antes de cargar el modelo."""
    if os.name != "nt":
        return
    for base in _site_packages():
        for b in (base / "nvidia").glob("*/bin"):
            try:
                os.add_dll_directory(str(b))
            except OSError:
                pass
            os.environ["PATH"] = str(b) + os.pathsep + os.environ.get("PATH", "")


def preparar_linux():
    """En Linux, el cargador de librerías solo lee LD_LIBRARY_PATH al arrancar el proceso,
    así que si faltan las carpetas nvidia/*/lib se añaden y el programa se reinicia una vez."""
    if not sys.platform.startswith("linux") or os.environ.get(_MARCA):
        return
    os.environ[_MARCA] = "1"
    carpetas = []
    for base in _site_packages():
        carpetas += [str(d) for d in sorted((base / "nvidia").glob("*/lib")) if d.is_dir()]
    if not carpetas:
        return
    actual = [p for p in os.environ.get("LD_LIBRARY_PATH", "").split(":") if p]
    if all(c in actual for c in carpetas):
        return
    os.environ["LD_LIBRARY_PATH"] = ":".join(carpetas + [p for p in actual if p not in carpetas])
    try:
        os.execv(sys.executable, [sys.executable] + sys.argv)
    except OSError:
        pass  # sin reinicio sigue igual: si la GPU no carga, el motor cae a CPU y lo avisa
