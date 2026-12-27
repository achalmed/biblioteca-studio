#!/usr/bin/env python3
"""migraciones/zotero_m5.py — ZOTERO-M5: el lado de Zotero de M5 (`docs/decisiones.md` §2.28).

Objetivo: que el ítem de cada libro cuyo título corrige `pasos/m5.py` quede con el mismo título. El título lo manda
  Zotero: corregido solo en Calibre, la cita seguiría saliendo con el romano en minúscula o sin la tilde.
Método: al título del ítem enlazado (`#zotero_key`) se le aplica la misma función, `titulos.normalizar`. Vale antes o
  después de M5 en Calibre: los libros se eligen por el título de Zotero, no por el plan de Calibre. El resto es el
  ciclo de `zotero_higiene.py`: ensayo sobre una copia, lectura de vuelta, deshacer probado y la puerta.
Límite: solo ítems enlazados a un libro; no toca creadores, etiquetas ni otros campos.

    python3 migraciones/zotero_m5.py                 # simula
    python3 migraciones/zotero_m5.py --aplicar       # lo escribe por la puerta
"""
from __future__ import annotations

import re
import sqlite3
import sys
from datetime import date
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import titulos  # noqa: E402
import zotero_higiene as ZH  # noqa: E402

CAMPANA = "zotero-m5"
CLAVE = re.compile(r"\b[A-Z0-9]{8}\b")


def enlazados(db_calibre) -> dict[str, bool]:
    """{zotero_key: ¿el libro está en español?} de los libros de Calibre (solo lectura)."""
    c = sqlite3.connect(f"file:{db_calibre}?mode=ro", uri=True)
    try:
        col = c.execute("select id from custom_columns where label = 'zotero_key'").fetchone()[0]
        idioma = dict(c.execute("select l.book, g.lang_code from books_languages_link l join languages g on g.id = l.lang_code"))
        return {m.group(0): idioma.get(b, "spa") == "spa" for b, v in c.execute(f"select book, value from custom_column_{col}")
                if (m := CLAVE.search(v or ""))}
    finally:
        c.close()


def plan(items: dict[int, dict], claves: dict[str, bool]) -> dict:
    """Pura: a cada ítem enlazado, su título con las reglas de M5."""
    cambios = []
    for i, d in sorted(items.items()):
        if d["key"] not in claves:
            continue
        campos = {f: [d["campos"][f], n] for f in ZH.TITULO
                  if d["campos"].get(f) and (n := titulos.normalizar(d["campos"][f], claves[d["key"]])) != d["campos"][f]}
        if campos:
            cambios.append({"itemID": i, "key": d["key"], "campos": campos, "etiquetas": None})
    return {"_": "plan de la campaña ZOTERO-M5 (generado por migraciones/zotero_m5.py)", "campana": CAMPANA,
            "fecha": date.today().isoformat(), "cambios": cambios, "revisar": []}


if __name__ == "__main__":
    claves = enlazados(Path(ZH.env.BIBLIOTECA_DIR) / "metadata.db")
    raise SystemExit(ZH.campana(CAMPANA, "el lado de Zotero de M5 (los títulos)", lambda items: plan(items, claves), __doc__.split("\n\n")[0], None))
