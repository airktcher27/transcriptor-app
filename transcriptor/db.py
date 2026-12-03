"""Historial de transcripciones en SQLite con búsqueda de texto completo (FTS5).

La búsqueda ignora tildes y mayúsculas: "psicologia" encuentra "Psicología".
"""
import html
import re
import sqlite3
from datetime import datetime
from pathlib import Path

ESQUEMA = """
CREATE TABLE IF NOT EXISTS transcripciones(
    id INTEGER PRIMARY KEY,
    titulo TEXT NOT NULL,
    archivo TEXT NOT NULL,
    duracion REAL,
    modelo TEXT,
    idioma TEXT,
    creada TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS segmentos(
    id INTEGER PRIMARY KEY,
    trans_id INTEGER NOT NULL REFERENCES transcripciones(id) ON DELETE CASCADE,
    idx INTEGER NOT NULL,
    inicio REAL NOT NULL,
    fin REAL NOT NULL,
    texto TEXT NOT NULL,
    hablante TEXT
);
CREATE INDEX IF NOT EXISTS seg_trans ON segmentos(trans_id, idx);
CREATE VIRTUAL TABLE IF NOT EXISTS segmentos_fts USING fts5(
    texto, content='segmentos', content_rowid='id',
    tokenize='unicode61 remove_diacritics 2'
);
CREATE TRIGGER IF NOT EXISTS seg_ai AFTER INSERT ON segmentos BEGIN
    INSERT INTO segmentos_fts(rowid, texto) VALUES (new.id, new.texto);
END;
CREATE TRIGGER IF NOT EXISTS seg_ad AFTER DELETE ON segmentos BEGIN
    INSERT INTO segmentos_fts(segmentos_fts, rowid, texto) VALUES ('delete', old.id, old.texto);
END;
CREATE TRIGGER IF NOT EXISTS seg_au AFTER UPDATE OF texto ON segmentos BEGIN
    INSERT INTO segmentos_fts(segmentos_fts, rowid, texto) VALUES ('delete', old.id, old.texto);
    INSERT INTO segmentos_fts(rowid, texto) VALUES (new.id, new.texto);
END;
"""


def consulta_fts(texto: str) -> str | None:
    """Convierte lo que escribe el usuario en una consulta FTS5 segura.

    - "frase exacta" entre comillas busca la frase.
    - Si no, todas las palabras deben aparecer; la última admite prefijo
      (para que funcione mientras se escribe).
    """
    texto = texto.strip()
    if len(texto) >= 2 and texto[0] == texto[-1] == '"':
        palabras = re.findall(r"\w+", texto[1:-1])
        return '"' + " ".join(palabras) + '"' if palabras else None
    palabras = re.findall(r"\w+", texto)
    if not palabras:
        return None
    partes = [f'"{p}"' for p in palabras[:-1]] + [f'"{palabras[-1]}"*']
    return " ".join(partes)


class Historial:
    def __init__(self, ruta: Path | str):
        self.con = sqlite3.connect(str(ruta))
        self.con.row_factory = sqlite3.Row
        self.con.execute("PRAGMA foreign_keys = ON")
        self.con.executescript(ESQUEMA)
        cols = {r["name"] for r in self.con.execute("PRAGMA table_info(transcripciones)")}
        if "anon" not in cols:   # v0.2: ajustes de anonimización por transcripción
            self.con.execute("ALTER TABLE transcripciones ADD COLUMN anon TEXT")
            self.con.commit()

    # --- escritura -------------------------------------------------------
    def guardar(self, r: dict) -> int:
        with self.con:
            cur = self.con.execute(
                "INSERT INTO transcripciones(titulo, archivo, duracion, modelo, idioma, creada) "
                "VALUES (?,?,?,?,?,?)",
                (r["titulo"], r["archivo"], r.get("duracion"), r.get("modelo"),
                 r.get("idioma"), datetime.now().isoformat(timespec="seconds")),
            )
            tid = cur.lastrowid
            self.con.executemany(
                "INSERT INTO segmentos(trans_id, idx, inicio, fin, texto, hablante) VALUES (?,?,?,?,?,?)",
                [(tid, i, s["inicio"], s["fin"], s["texto"], s.get("hablante"))
                 for i, s in enumerate(r["segmentos"])],
            )
        return tid

    def renombrar(self, tid: int, titulo: str):
        with self.con:
            self.con.execute("UPDATE transcripciones SET titulo=? WHERE id=?", (titulo, tid))

    def cambiar_archivo(self, tid: int, archivo: str):
        with self.con:
            self.con.execute("UPDATE transcripciones SET archivo=? WHERE id=?", (archivo, tid))

    def editar_segmento(self, tid: int, idx: int, texto: str):
        with self.con:
            self.con.execute("UPDATE segmentos SET texto=? WHERE trans_id=? AND idx=?", (texto, tid, idx))

    # --- hablantes -------------------------------------------------------
    def renombrar_hablante(self, tid: int, viejo: str, nuevo: str):
        with self.con:
            self.con.execute("UPDATE segmentos SET hablante=? WHERE trans_id=? AND hablante=?",
                             (nuevo, tid, viejo))

    def asignar_hablante(self, tid: int, idx: int, hablante: str | None):
        with self.con:
            self.con.execute("UPDATE segmentos SET hablante=? WHERE trans_id=? AND idx=?",
                             (hablante, tid, idx))

    def reemplazar_segmentos(self, tid: int, segmentos: list[dict]):
        """Sustituye todos los fragmentos (p. ej. tras separar hablantes)."""
        with self.con:
            self.con.execute("DELETE FROM segmentos WHERE trans_id=?", (tid,))
            self.con.executemany(
                "INSERT INTO segmentos(trans_id, idx, inicio, fin, texto, hablante) VALUES (?,?,?,?,?,?)",
                [(tid, i, s["inicio"], s["fin"], s["texto"], s.get("hablante"))
                 for i, s in enumerate(segmentos)])

    def hablantes(self, tid: int) -> list[tuple[str, int]]:
        """Hablantes en orden de aparición, con cuántos fragmentos tiene cada uno."""
        filas = self.con.execute(
            "SELECT hablante, COUNT(*) n, MIN(idx) primero FROM segmentos "
            "WHERE trans_id=? AND hablante IS NOT NULL GROUP BY hablante ORDER BY primero",
            (tid,)).fetchall()
        return [(f["hablante"], f["n"]) for f in filas]

    def guardar_anon(self, tid: int, datos: str):
        with self.con:
            self.con.execute("UPDATE transcripciones SET anon=? WHERE id=?", (datos, tid))

    def eliminar(self, tid: int):
        with self.con:
            self.con.execute("DELETE FROM segmentos WHERE trans_id=?", (tid,))
            self.con.execute("DELETE FROM transcripciones WHERE id=?", (tid,))

    # --- lectura ---------------------------------------------------------
    def lista(self, filtro: str = "") -> list[sqlite3.Row]:
        if filtro:
            return self.con.execute(
                "SELECT * FROM transcripciones WHERE titulo LIKE ? ORDER BY creada DESC",
                (f"%{filtro}%",)).fetchall()
        return self.con.execute("SELECT * FROM transcripciones ORDER BY creada DESC").fetchall()

    def obtener(self, tid: int) -> dict | None:
        t = self.con.execute("SELECT * FROM transcripciones WHERE id=?", (tid,)).fetchone()
        if not t:
            return None
        segs = self.con.execute(
            "SELECT idx, inicio, fin, texto, hablante FROM segmentos WHERE trans_id=? ORDER BY idx",
            (tid,)).fetchall()
        d = dict(t)
        d["segmentos"] = [dict(s) for s in segs]
        return d

    def buscar(self, texto: str, limite: int = 200) -> list[dict]:
        """Devuelve coincidencias con un fragmento en HTML (<b> en lo encontrado)."""
        q = consulta_fts(texto)
        if not q:
            return []
        try:
            filas = self.con.execute(
                "SELECT s.trans_id, t.titulo, s.idx, s.inicio, "
                "snippet(segmentos_fts, 0, char(1), char(2), '…', 14) AS frag "
                "FROM segmentos_fts JOIN segmentos s ON s.id = segmentos_fts.rowid "
                "JOIN transcripciones t ON t.id = s.trans_id "
                "WHERE segmentos_fts MATCH ? ORDER BY t.creada DESC, s.idx LIMIT ?",
                (q, limite)).fetchall()
        except sqlite3.OperationalError:
            return []
        out = []
        for f in filas:
            frag = html.escape(f["frag"]).replace("\x01", "<b>").replace("\x02", "</b>")
            out.append({"trans_id": f["trans_id"], "titulo": f["titulo"], "idx": f["idx"],
                        "inicio": f["inicio"], "html": frag})
        return out
