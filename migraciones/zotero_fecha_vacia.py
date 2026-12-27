#!/usr/bin/env python3
"""migraciones/zotero_fecha_vacia.py — ZOTERO-FECHA-VACIA: quita de Zotero la fecha vacía de Calibre (`docs/decisiones.md` §2.26).

Objetivo: que ningún ítem lleve la fecha «0101-01-01», que es como Calibre guarda «sin fecha». Una versión anterior del
  sincronizador la publicó (hoy `year_of` solo admite años de 1500 en adelante y ya no cruza): sale en las citas como
  año 101 y la auditoría la cuenta como «año solo en Zotero».
Método: al ítem vivo cuya fecha empieza por «0101-» se le quita el campo. El resto es el ciclo de `zotero_higiene.py`:
  ensayo sobre una copia, lectura de vuelta, deshacer probado y, con `--aplicar`, la puerta.
Límite: no pone ninguna fecha; la verdadera llega de Calibre con el sincronizador cuando el libro la tenga.

    python3 migraciones/zotero_fecha_vacia.py                 # simula
    python3 migraciones/zotero_fecha_vacia.py --aplicar       # lo escribe por la puerta
"""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import zotero_higiene as ZH  # noqa: E402

CAMPANA = "zotero-fecha-vacia"


def plan(items: dict[int, dict]) -> dict:
    """A cada ítem con la fecha vacía de Calibre, el campo fuera. Pura."""
    cambios = [{"itemID": i, "key": d["key"], "campos": {"date": [d["campos"]["date"], None]}, "etiquetas": None}
               for i, d in sorted(items.items()) if (d["campos"].get("date") or "").startswith("0101-")]
    return {"_": "plan de la campaña ZOTERO-FECHA-VACIA (generado por migraciones/zotero_fecha_vacia.py)", "campana": CAMPANA,
            "fecha": date.today().isoformat(), "cambios": cambios, "revisar": []}


if __name__ == "__main__":
    raise SystemExit(ZH.campana(CAMPANA, "la fecha vacía de Calibre fuera de Zotero", plan, __doc__.split("\n\n")[0], None))
