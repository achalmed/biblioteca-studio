#!/usr/bin/env python3
"""migraciones/zotero_m2.py — ZOTERO-M2: el lado de Zotero de M2 (`docs/decisiones.md` §2.20 y §2.22).

Objetivo: que las etiquetas de tipo que `pasos/m2.py` quita en Calibre (`documento_oficial`, `informe_tecnico`,
  `organigrama`, `tesis`) salgan también del ítem de Zotero de cada libro. Con «Zotero manda» el sincronizador no las
  quita, y quedarían en las citas y como diferencia permanente entre los dos lados.
Método: calcula el plan de M2 sobre una copia de `metadata.db` (solo lectura): de cada libro, qué etiquetas pierde. Al
  ítem que el libro tiene por `#zotero_key` le quita esas mismas etiquetas manuales, y ninguna más. El resto es el ciclo
  de `zotero_higiene.py`: ensayo sobre una copia, lectura de vuelta, deshacer probado y, con `--aplicar`, la puerta.
Orden: **este paso se aplica ANTES que `main.py M2 --aplicar`**. Después, el plan de Calibre ya no dice qué quitó y este
  no encuentra nada.
Límite: solo toca ítems enlazados a un libro; las etiquetas automáticas, el tipo del ítem y sus campos no cambian. El
  subtipo no se escribe en Zotero: hoy no cruza.

    python3 migraciones/zotero_m2.py                 # simula
    python3 migraciones/zotero_m2.py --aplicar       # lo escribe por la puerta (antes que M2 en Calibre)
    python3 migraciones/zotero_m2.py --deshacer <deshacer.json>
"""
from __future__ import annotations

import importlib.util
import os
import re
import sqlite3
import sys
from datetime import date
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import zotero_higiene as ZH  # noqa: E402  (el ciclo de una campaña de Zotero; trae la puerta y core/env.py)

CAMPANA = "zotero-m2"
CLAVE = re.compile(r"\b[A-Z0-9]{8}\b")


def etiquetas_que_salen(db_calibre) -> dict[str, list[str]]:
    """{zotero_key: [etiquetas que M2 quita a su libro]}, del plan de `pasos/m2.py` sobre esa base (solo lectura)."""
    spec = importlib.util.spec_from_file_location("m2", AQUI / "pasos" / "m2.py")
    m2 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m2)
    c = sqlite3.connect(f"file:{db_calibre}?mode=ro", uri=True)
    try:
        plan_calibre = m2.plan(c)[0]
        col = c.execute("select id from custom_columns where label = 'zotero_key'").fetchone()[0]
        claves = {b: m.group(0) for b, v in c.execute(f"select book, value from custom_column_{col}") if (m := CLAVE.search(v or ""))}
        actuales = {}
        for b, t in c.execute("select l.book, t.name from books_tags_link l join tags t on t.id = l.tag"):
            actuales.setdefault(b, set()).add(t)
    finally:
        c.close()
    salen = {}
    for libro, nuevas in (plan_calibre.get("campos", {}).get("tags") or {}).items():
        quitadas = actuales.get(int(libro), set()) - set(nuevas)
        if quitadas and int(libro) in claves:
            salen[claves[int(libro)]] = sorted(quitadas)
    return salen


def plan(items: dict[int, dict], salen: dict[str, list[str]]) -> dict:
    """El plan de Zotero, en la forma de `zotero_higiene`: a cada ítem enlazado, sus etiquetas manuales sin las que salen. Pura."""
    cambios, revisar = [], []
    por_clave = {d["key"]: (i, d) for i, d in items.items()}
    for clave, quitar in sorted(salen.items()):
        if clave not in por_clave:
            revisar.append({"key": clave, "campo": "etiquetas", "valor": ", ".join(quitar), "motivo": "el libro apunta a un ítem que no está vivo en Zotero"})
            continue
        item_id, d = por_clave[clave]
        nuevas = [t for t in d["etiquetas"] if t not in quitar]
        if nuevas != d["etiquetas"]:
            cambios.append({"itemID": item_id, "key": clave, "campos": {}, "etiquetas": [d["etiquetas"], nuevas]})
    return {"_": "plan de la campaña ZOTERO-M2 (generado por migraciones/zotero_m2.py)", "campana": CAMPANA,
            "fecha": date.today().isoformat(), "cambios": cambios, "revisar": revisar}


def main(argv=None) -> int:
    trabajo = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "migraciones" / CAMPANA
    copia = ZH.E.copia_de_trabajo(Path(ZH.env.BIBLIOTECA_DIR) / "metadata.db", trabajo / "calibre" / "metadata.db")
    salen = etiquetas_que_salen(copia)
    return ZH.campana(CAMPANA, "el lado de Zotero de M2 (las etiquetas de tipo)", lambda items: plan(items, salen),
                      __doc__.split("\n\n")[0], argv)


if __name__ == "__main__":
    raise SystemExit(main())
