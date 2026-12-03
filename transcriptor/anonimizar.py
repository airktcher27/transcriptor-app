"""Anonimizar nombres al exportar. El original del historial no se toca.

Formato de la lista (una entrada por línea):
    Juan Pérez            → según el modo: «J. P.» o «Persona A»
    Diana = la paciente   → reemplazo propio
Los nombres compuestos también se reemplazan cuando aparecen por partes
(«Juan» solo, «Pérez» solo). No distingue mayúsculas ni tildes.
"""
import copy
import re
import string
from collections import Counter

PARTICULAS = {"de", "del", "la", "las", "los", "y", "da", "do", "dos", "van", "von"}
MODOS = {"iniciales": "Iniciales (Juan Pérez → J. P.)",
         "seudonimos": "Seudónimos (Persona A, Persona B…)"}

_VARIANTES = {"a": "aáàäâ", "e": "eéèëê", "i": "iíìïî", "o": "oóòöô", "u": "uúùüû", "n": "nñ"}


def _patron_flexible(texto: str) -> str:
    out = []
    for ch in texto:
        base = _quitar_tilde(ch.lower())
        if base in _VARIANTES:
            v = _VARIANTES[base]
            out.append("[" + v + v.upper() + "]")
        elif ch.isspace():
            out.append(r"\s+")
        else:
            out.append(re.escape(ch))
    return "".join(out)


def _quitar_tilde(c: str) -> str:
    for base, vs in _VARIANTES.items():
        if c in vs:
            return base
    return c


def _iniciales(nombre: str) -> str:
    partes = [p for p in nombre.split() if p.lower() not in PARTICULAS]
    return " ".join(p[0].upper() + "." for p in partes) or nombre[:1].upper() + "."


def leer_lista(texto: str) -> list[tuple[str, str | None]]:
    entradas = []
    for linea in texto.splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#"):
            continue
        if "=" in linea:
            nombre, reemplazo = (x.strip() for x in linea.split("=", 1))
            entradas.append((nombre, reemplazo or None))
        else:
            entradas.append((linea, None))
    return [(n, r) for n, r in entradas if n]


def reglas(texto_lista: str, modo: str) -> list[tuple[re.Pattern, str]]:
    """Construye las sustituciones: nombres completos primero, luego sus partes."""
    entradas = leer_lista(texto_lista)
    letras = iter(string.ascii_uppercase)
    completos: list[tuple[str, str]] = []
    for nombre, propio in entradas:
        if propio:
            r = propio
        elif modo == "seudonimos":
            r = f"Persona {next(letras, 'X')}"
        else:
            r = _iniciales(nombre)
        completos.append((nombre, r))

    partes: dict[str, str] = {}
    nombres_completos = {n.lower() for n, _ in completos}
    for nombre, r in completos:
        trozos = nombre.split()
        if len(trozos) < 2:
            continue
        for p in trozos:
            if len(p) < 3 or p.lower() in PARTICULAS or p.lower() in nombres_completos:
                continue
            if modo == "iniciales" and r == _iniciales(nombre):
                partes.setdefault(p, p[0].upper() + ".")
            else:
                partes.setdefault(p, r)

    todas = completos + list(partes.items())
    todas.sort(key=lambda x: len(x[0]), reverse=True)   # los más largos primero
    return [(re.compile(r"(?<!\w)" + _patron_flexible(n) + r"(?!\w)", re.IGNORECASE), r)
            for n, r in todas]


def aplicar(texto: str | None, rs) -> str | None:
    if not texto:
        return texto
    # Marcadores para que un reemplazo no vuelva a ser reemplazado por otra regla.
    guardados: list[str] = []

    def marca(m, r):
        # «… Lucía.» → «… L.» (no «L..»)
        if r.endswith(".") and m.string[m.end():m.end() + 1] == ".":
            r = r[:-1]
        guardados.append(r)
        return f"\x00{len(guardados) - 1}\x00"

    for patron, r in rs:
        texto = patron.sub(lambda m, r=r: marca(m, r), texto)
    return re.sub(r"\x00(\d+)\x00", lambda m: guardados[int(m.group(1))], texto)


def anonimizar(t: dict, texto_lista: str, modo: str) -> dict:
    rs = reglas(texto_lista, modo)
    if not rs:
        return t
    c = copy.deepcopy(t)
    c["titulo"] = aplicar(c["titulo"], rs)
    for s in c["segmentos"]:
        s["texto"] = aplicar(s["texto"], rs)
        s["hablante"] = aplicar(s.get("hablante"), rs)
    return c


# ─── sugerencias ──────────────────────────────────────────────────────────
ROLES = {"hablante", "entrevistador", "entrevistadora", "paciente", "terapeuta", "psicólogo",
         "psicóloga", "consultante", "profesor", "profesora", "estudiante", "docente"}
COMUNES = set("""
yo tú usted él ella nosotros ellos ellas eso esto esa ese este esta bueno entonces pues sí no
qué cómo cuándo dónde por porque pero y o la el los las un una de del al en con sin para lo le
les se me te nos mi su sus hola gracias vale okay ok listo claro ah eh mmm ajá también ya muy
dios señor señora doctor doctora profe lunes martes miércoles jueves viernes sábado domingo
enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre
""".split())


def sugerir(t: dict, maximo: int = 25) -> list[str]:
    """Palabras con mayúscula que no van al inicio de frase (posibles nombres),
    juntando las seguidas («Juan Pérez»). Orden: las más frecuentes primero."""
    cuenta: Counter = Counter()
    for s in t["segmentos"]:
        palabras = re.findall(r"[\wÁÉÍÓÚÑáéíóúñü]+|[.!?¿¡]", s["texto"])
        inicio_frase = True
        actual: list[str] = []
        for w in palabras + ["."]:
            es_nombre = (w[:1].isupper() and len(w) >= 3 and w.lower() not in COMUNES
                         and w.lower() not in ROLES and not inicio_frase and not w.isupper())
            if es_nombre:
                actual.append(w)
            else:
                if actual:
                    cuenta[" ".join(actual)] += 1
                    actual = []
            inicio_frase = w in ".!?¿¡"
    for s in t["segmentos"]:
        h = s.get("hablante")
        if h and not re.fullmatch(r"Hablante \d+", h) and h.lower() not in ROLES:
            cuenta[h] += 1
    return [n for n, _ in cuenta.most_common(maximo)]
