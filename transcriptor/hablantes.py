"""Separación de hablantes (diarización) con pyannote.

pyannote dice QUIÉN habla CUÁNDO; Whisper dice QUÉ se dijo y cuándo cada palabra.
Aquí se cruzan: cada palabra se asigna al hablante que más se solapa con ella y
los fragmentos se parten donde cambia el hablante.
"""
import bisect
import importlib.util

MODELO_PYANNOTE = "pyannote/speaker-diarization-community-1"
URL_MODELO = "https://huggingface.co/" + MODELO_PYANNOTE
URL_TOKEN = "https://huggingface.co/settings/tokens"


def disponible() -> bool:
    return importlib.util.find_spec("pyannote") is not None and \
        importlib.util.find_spec("pyannote.audio") is not None


# ─── cruce de turnos y palabras (sin dependencias: se puede probar) ────────
class Turnos:
    """Turnos de habla [(inicio, fin, etiqueta)] con búsqueda rápida."""

    def __init__(self, turnos: list[tuple[float, float, str]]):
        self.t = sorted(turnos)
        self.inicios = [a for a, _, _ in self.t]

    def hablante(self, a: float, b: float) -> str | None:
        if not self.t:
            return None
        if b <= a:
            b = a + 0.01
        # turnos que pueden solaparse con [a, b]
        i = max(bisect.bisect_right(self.inicios, a) - 1, 0)
        solape: dict[str, float] = {}
        j = i
        while j < len(self.t) and self.t[j][0] < b:
            s, e, h = self.t[j]
            o = min(e, b) - max(s, a)
            if o > 0:
                solape[h] = solape.get(h, 0.0) + o
            j += 1
        if solape:
            return max(solape, key=solape.get)
        # sin solape (silencio según pyannote): el turno más cercano
        mid = (a + b) / 2
        return min(self.t, key=lambda x: 0 if x[0] <= mid <= x[1]
                   else min(abs(mid - x[0]), abs(mid - x[1])))[2]


def etiquetar(etiquetas_crudas: list[str | None]) -> dict[str, str]:
    """SPEAKER_01, SPEAKER_00… → Hablante 1, Hablante 2… por orden de aparición."""
    mapa: dict[str, str] = {}
    for e in etiquetas_crudas:
        if e is not None and e not in mapa:
            mapa[e] = f"Hablante {len(mapa) + 1}"
    return mapa


def asignar_con_palabras(segmentos: list[dict], turnos: Turnos) -> list[dict]:
    """segmentos: [{inicio, fin, texto, palabras: [(ini, fin, palabra), …]}]
    Devuelve fragmentos nuevos, partidos donde cambia el hablante."""
    salida = []
    for s in segmentos:
        palabras = s.get("palabras") or []
        if not palabras:
            salida.append({**_sin_palabras(s), "hablante": turnos.hablante(s["inicio"], s["fin"])})
            continue
        grupos: list[list] = []   # [hablante, [palabras]]
        for (a, b, w) in palabras:
            h = turnos.hablante(a, b)
            if grupos and grupos[-1][0] == h:
                grupos[-1][1].append((a, b, w))
            else:
                grupos.append([h, [(a, b, w)]])
        # suavizar: una palabra suelta entre dos grupos se queda con el anterior
        suaves: list[list] = []
        for g in grupos:
            if suaves and len(g[1]) == 1 and (g[1][0][1] - g[1][0][0]) < 0.6:
                suaves[-1][1].extend(g[1])
            elif suaves and suaves[-1][0] == g[0]:
                suaves[-1][1].extend(g[1])
            else:
                suaves.append(g)
        for h, ws in suaves:
            texto = "".join(w for _, _, w in ws).strip()
            if texto:
                salida.append({"inicio": ws[0][0], "fin": ws[-1][1], "texto": texto, "hablante": h})
    return _renombrar(salida)


def asignar_por_fragmento(segmentos: list[dict], turnos: Turnos) -> list[dict]:
    """Para transcripciones ya hechas (sin tiempos por palabra)."""
    out = [{**_sin_palabras(s), "hablante": turnos.hablante(s["inicio"], s["fin"])}
           for s in segmentos]
    return _renombrar(out)


def _sin_palabras(s: dict) -> dict:
    return {k: s[k] for k in ("inicio", "fin", "texto")}


def _renombrar(segs: list[dict]) -> list[dict]:
    mapa = etiquetar([s["hablante"] for s in segs])
    for s in segs:
        s["hablante"] = mapa.get(s["hablante"]) if s["hablante"] is not None else None
    return segs


# ─── pyannote ───────────────────────────────────────────────────────────────
class Diarizador:
    """Carga el pipeline de pyannote una sola vez y lo reutiliza."""

    def __init__(self):
        self.pipeline = None
        self.dispositivo = None

    def cargar(self, token: str):
        if self.pipeline is not None:
            return
        import torch
        from pyannote.audio import Pipeline

        try:
            p = Pipeline.from_pretrained(MODELO_PYANNOTE, token=token)
        except TypeError:   # pyannote 3.x usaba otro nombre de parámetro
            p = Pipeline.from_pretrained(MODELO_PYANNOTE, use_auth_token=token)
        if p is None:
            raise RuntimeError(
                "Hugging Face no dejó descargar el modelo de hablantes. Revisa el token en "
                f"Ajustes y que hayas aceptado las condiciones en {URL_MODELO}")
        self.dispositivo = "CPU"
        if torch.cuda.is_available():
            try:
                p.to(torch.device("cuda"))
                self.dispositivo = "GPU"
            except Exception:  # noqa: BLE001
                pass
        self.pipeline = p

    def turnos(self, ruta: str, num_hablantes: int | None, progreso=None) -> Turnos:
        """progreso(texto) se llama con el paso actual de pyannote."""
        import torch
        from faster_whisper.audio import decode_audio

        audio = decode_audio(ruta, sampling_rate=16000)  # mismo decodificador que Whisper
        entrada = {"waveform": torch.from_numpy(audio).unsqueeze(0), "sample_rate": 16000}
        kw = {}
        if num_hablantes:
            kw["num_speakers"] = num_hablantes

        nombres = {"segmentation": "detectando voces", "speaker_counting": "contando hablantes",
                   "embeddings": "reconociendo voces", "discrete_diarization": "uniendo turnos"}

        def hook(paso, *_a, total=None, completed=None, **_k):
            if progreso:
                txt = nombres.get(paso, paso)
                if total and completed is not None:
                    txt += f" {int(completed / total * 100)} %"
                progreso(txt)

        try:
            salida = self.pipeline(entrada, hook=hook, **kw)
        except TypeError:
            salida = self.pipeline(entrada, **kw)
        return Turnos(_extraer_turnos(salida))


def _extraer_turnos(salida) -> list[tuple[float, float, str]]:
    # pyannote 4: objeto con .exclusive_speaker_diarization (pensado para cruzar con
    # transcripciones: un solo hablante a la vez) y .speaker_diarization.
    # pyannote 3: devuelve directamente un Annotation.
    anot = (getattr(salida, "exclusive_speaker_diarization", None)
            or getattr(salida, "speaker_diarization", None) or salida)
    if hasattr(anot, "itertracks"):
        return [(seg.start, seg.end, lab) for seg, _, lab in anot.itertracks(yield_label=True)]
    return [(turno.start, turno.end, lab) for turno, lab in anot]
