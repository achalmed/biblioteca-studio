#!/usr/bin/env python3
"""lib/relaciones.py — los libros relacionados a mano (decisiones §9.33): el ÚNICO escritor de
`<datos>/biblioteca/relaciones.json`.

Una relación une dos libros en los dos sentidos, con un porqué opcional («la edición de 1998», «le responde»). Es del
autor y no es un metadato: por eso no va a Calibre ni a Zotero (no pasa por la puerta) y vive junto a la base de lectura y
las mesas, fuera del repo, con la misma guarda (`mesas.comprobar_carpeta`). Las que ya se hicieron en Zotero («Relacionado»)
se leen de `zotero.sqlite`, en solo lectura, y se enseñan junto a estas: se quitan allá, que es donde nacieron.

    python3 lib/relaciones.py ver 11285
    python3 lib/relaciones.py unir 11285 11286 [--nota "la edición anterior"] [--aplicar]
    python3 lib/relaciones.py separar 11285 11286 [--aplicar]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import sys
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
for _p in (RAIZ, RAIZ / "lib"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from mesas import RutaProhibida, comprobar_carpeta  # noqa: E402  (la misma guarda: ni Calibre, ni Zotero, ni este repo)

__all__ = ["RutaProhibida", "ruta_relaciones", "leer", "de_libro", "unir", "separar", "de_zotero"]


def ruta_relaciones() -> Path:
    """`RELACIONES_JSON` si viene en el entorno; si no, `$XDG_DATA_HOME/biblioteca/relaciones.json`."""
    if os.environ.get("RELACIONES_JSON"):
        return Path(os.environ["RELACIONES_JSON"]).expanduser()
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / "biblioteca" / "relaciones.json"


def leer(ruta: Path | None = None) -> list[dict]:
    """[{a, b, nota, creada}], con a < b. Un archivo que no se entiende es un error, no una lista vacía: guardar encima lo
    perdería."""
    ruta = Path(ruta or ruta_relaciones())
    if not ruta.is_file():
        return []
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    return [{"a": int(r["a"]), "b": int(r["b"]), "nota": str(r.get("nota") or ""), "creada": str(r.get("creada") or "")} for r in datos["relaciones"]]


def _guardar(lista: list[dict], ruta: Path | None) -> None:
    ruta = Path(ruta or ruta_relaciones())
    comprobar_carpeta(ruta.parent)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    tmp = ruta.with_suffix(".json.tmp")
    tmp.write_text(json.dumps({"relaciones": sorted(lista, key=lambda r: (r["a"], r["b"]))}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    os.replace(tmp, ruta)


def _par(a, b) -> tuple[int, int]:
    a, b = int(a), int(b)
    if a == b:
        raise ValueError("un libro no se relaciona consigo mismo")
    return min(a, b), max(a, b)


def de_libro(b, lista: list[dict] | None = None) -> list[dict]:
    """[{id, nota}]: los libros unidos a mano con ese, en cualquiera de los dos sentidos."""
    b = int(b)
    return [{"id": r["b"] if r["a"] == b else r["a"], "nota": r["nota"]} for r in (leer() if lista is None else lista) if b in (r["a"], r["b"])]


def unir(a, otros, nota: str = "", ruta: Path | None = None, aplicar: bool = True) -> int:
    """Une `a` con cada uno de `otros`; devuelve cuántas relaciones son nuevas. Unir otra vez solo cambia el porqué, si se da."""
    lista = leer(ruta)
    por = {(r["a"], r["b"]): r for r in lista}
    nuevas = 0
    for o in otros:
        k = _par(a, o)
        if k in por:
            por[k]["nota"] = nota.strip() or por[k]["nota"]
            continue
        por[k] = {"a": k[0], "b": k[1], "nota": nota.strip(), "creada": date.today().isoformat()}
        nuevas += 1
    if aplicar:
        _guardar(list(por.values()), ruta)
    return nuevas


def separar(a, b, ruta: Path | None = None, aplicar: bool = True) -> bool:
    k = _par(a, b)
    lista = leer(ruta)
    quedan = [r for r in lista if (r["a"], r["b"]) != k]
    if aplicar and len(quedan) != len(lista):
        _guardar(quedan, ruta)
    return len(quedan) != len(lista)


def de_zotero(zotero_db: Path) -> dict[str, set[str]]:
    """{clave de Zotero: {claves}}: lo «Relacionado» en Zotero, en solo lectura y en los dos sentidos."""
    if not Path(zotero_db).is_file():
        return {}
    uri = Path(zotero_db).resolve().as_uri()
    consulta = ("select i.key, r.object from itemRelations r join items i on i.itemID=r.itemID "
                "join relationPredicates p on p.predicateID=r.predicateID where p.predicate='dc:relation'")
    try:
        c = sqlite3.connect(uri + "?mode=ro", uri=True)
        filas = c.execute(consulta).fetchall()
    except sqlite3.OperationalError as e:
        if "no such table" in str(e):
            return {}
        c = sqlite3.connect(uri + "?mode=ro&immutable=1", uri=True)      # Zotero abierto la tiene tomada
        filas = c.execute(consulta).fetchall()
    c.close()
    salida: dict[str, set[str]] = {}
    for clave, objeto in filas:
        m = re.search(r"/items/(\w+)$", objeto or "")
        if m and m.group(1) != clave:
            salida.setdefault(clave, set()).add(m.group(1))
            salida.setdefault(m.group(1), set()).add(clave)
    return salida


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="relaciones.py", description="Los libros relacionados a mano")
    s = p.add_subparsers(dest="orden", required=True)
    s.add_parser("ver").add_argument("a", type=int)
    for orden in ("unir", "separar"):
        x = s.add_parser(orden)
        x.add_argument("a", type=int)
        x.add_argument("b", type=int, nargs="+" if orden == "unir" else None)
        if orden == "unir":
            x.add_argument("--nota", default="")
        x.add_argument("--aplicar", action="store_true")
    a = p.parse_args(argv)
    cola = "" if getattr(a, "aplicar", True) else " Nada se escribió: añade --aplicar."
    try:
        if a.orden == "ver":
            for r in de_libro(a.a):
                print(f"Calibre {r['id']}" + (f": {r['nota']}" if r["nota"] else ""))
        elif a.orden == "unir":
            print(f"{unir(a.a, a.b, a.nota, aplicar=a.aplicar)} relaciones nuevas." + cola)
        else:
            print(("Separados." if separar(a.a, a.b, aplicar=a.aplicar) else "No estaban relacionados.") + cola)
    except (RutaProhibida, ValueError, KeyError) as e:
        print(str(e), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
