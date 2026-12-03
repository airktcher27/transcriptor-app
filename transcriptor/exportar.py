"""Exportación a TXT, Markdown, SRT, VTT y DOCX."""
import re
from datetime import datetime
from pathlib import Path

FORMATOS = {
    "txt": "Texto (.txt)",
    "md": "Markdown (.md)",
    "srt": "Subtítulos SRT (.srt)",
    "vtt": "Subtítulos WebVTT (.vtt)",
    "docx": "Word (.docx)",
}


def hms(seg: float) -> str:
    """Marca legible: 4:05 o 1:02:03."""
    seg = int(seg or 0)
    h, r = divmod(seg, 3600)
    m, s = divmod(r, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def _sub(seg: float, sep: str) -> str:
    ms = int(round((seg or 0) * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}{sep}{ms:03d}"


def nombre_seguro(titulo: str) -> str:
    n = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", titulo).strip(" .")
    return n[:150] or "transcripcion"


def _linea(s: dict) -> str:
    return f"{s['hablante']}: {s['texto']}" if s.get("hablante") else s["texto"]


def _meta(t: dict) -> str:
    partes = []
    try:
        partes.append(datetime.fromisoformat(t["creada"]).strftime("%d/%m/%Y"))
    except (KeyError, TypeError, ValueError):
        pass
    if t.get("duracion"):
        partes.append(f"duración {hms(t['duracion'])}")
    if t.get("idioma"):
        partes.append(f"idioma {t['idioma']}")
    return " · ".join(partes)


def a_txt(t: dict, tiempos: bool) -> str:
    if tiempos:
        return "\n".join(f"[{hms(s['inicio'])}] {_linea(s)}" for s in t["segmentos"]) + "\n"
    return "\n\n".join(_parrafos(t["segmentos"])) + "\n"


def a_md(t: dict, tiempos: bool) -> str:
    out = [f"# {t['titulo']}", ""]
    meta = _meta(t)
    if meta:
        out += [f"*{meta}*", ""]
    if tiempos:
        out += [f"**[{hms(s['inicio'])}]** {_linea(s)}  " for s in t["segmentos"]]
    else:
        for p in _parrafos(t["segmentos"]):
            out += [p, ""]
    return "\n".join(out).rstrip() + "\n"


def a_srt(t: dict, _tiempos=True) -> str:
    bloques = [f"{i}\n{_sub(s['inicio'], ',')} --> {_sub(s['fin'], ',')}\n{_linea(s)}"
               for i, s in enumerate(t["segmentos"], 1)]
    return "\n\n".join(bloques) + "\n"


def a_vtt(t: dict, _tiempos=True) -> str:
    bloques = [f"{_sub(s['inicio'], '.')} --> {_sub(s['fin'], '.')}\n{_linea(s)}"
               for s in t["segmentos"]]
    return "WEBVTT\n\n" + "\n\n".join(bloques) + "\n"


def _parrafos(segs: list[dict], max_seg: int = 6) -> list[str]:
    """Sin marcas de tiempo: agrupa segmentos en párrafos (y separa al cambiar de hablante)."""
    parrafos, actual, hablante, fin_previo = [], [], None, 0.0
    for s in segs:
        h = s.get("hablante")
        # con hablantes, un párrafo por turno de habla; sin hablantes, se corta en las pausas
        pausa = h is None and s["inicio"] - fin_previo >= 2.5
        fin_previo = s["fin"]
        limite = max_seg * 3 if h else max_seg
        if actual and (h != hablante or pausa or len(actual) >= limite):
            parrafos.append(((hablante + ": ") if hablante else "") + " ".join(actual))
            actual = []
        hablante = h
        actual.append(s["texto"].strip())
    if actual:
        parrafos.append(((hablante + ": ") if hablante else "") + " ".join(actual))
    return parrafos


def a_docx(t: dict, tiempos: bool, ruta: Path):
    from docx import Document
    from docx.shared import Pt, RGBColor

    doc = Document()
    estilo = doc.styles["Normal"]
    estilo.font.name = "Calibri"
    estilo.font.size = Pt(11)
    doc.add_heading(t["titulo"], level=1)
    meta = _meta(t)
    if meta:
        p = doc.add_paragraph()
        r = p.add_run(meta)
        r.italic = True
        r.font.color.rgb = RGBColor(0x6B, 0x66, 0x5E)
    if tiempos:
        for s in t["segmentos"]:
            p = doc.add_paragraph()
            p.paragraph_format.space_after = Pt(4)
            r = p.add_run(f"[{hms(s['inicio'])}]  ")
            r.font.color.rgb = RGBColor(0x8A, 0x85, 0x7D)
            r.font.size = Pt(9)
            if s.get("hablante"):
                p.add_run(f"{s['hablante']}: ").bold = True
            p.add_run(s["texto"].strip())
    else:
        for par in _parrafos(t["segmentos"]):
            doc.add_paragraph(par)
    doc.save(str(ruta))


def exportar(t: dict, formatos: list[str], carpeta: Path, tiempos: bool = True) -> list[Path]:
    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    base = nombre_seguro(t["titulo"])
    hechos = []
    for f in formatos:
        ruta = carpeta / f"{base}.{f}"
        if f == "docx":
            a_docx(t, tiempos, ruta)
        else:
            texto = {"txt": a_txt, "md": a_md, "srt": a_srt, "vtt": a_vtt}[f](t, tiempos)
            ruta.write_text(texto, encoding="utf-8")
        hechos.append(ruta)
    return hechos
