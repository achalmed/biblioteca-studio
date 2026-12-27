#!/usr/bin/env python3
"""migraciones/m6_informe.py — M6: los candidatos a duplicado, con la evidencia para decidir (`docs/decisiones.md` §2.30).

Objetivo: que fundir dos libros sea una decisión informada y de una sola orden. SOLO LEE `metadata.db` (`mode=ro`) y los
  archivos; no funde ni borra nada: eso lo hace `lib/ingresar.py fundir <lista.json> --aplicar`, que deja uno con todo.
Método: agrupa por identificador (ISBN, DOI, clave de norma) y por título y primer autor normalizados; de cada libro
  da el tamaño, las páginas y la suma del PDF. «idéntico» es el mismo archivo byte a byte: ahí no se pierde contenido.
Salida: `migraciones/m6-<fecha>/duplicados.tsv` y, para los grupos de archivo idéntico, `fundir.json` listo para
  `fundir` (conserva el de menor número, que es el que citan los escritos más antiguos).
Límite: «mismo título y autor» no prueba que sea la misma obra (dos ediciones, dos sesiones de un curso): decide el autor.

    python3 migraciones/m6_informe.py
"""
from __future__ import annotations

import collections
import hashlib
import json
import re
import sqlite3
import sys
import unicodedata
from datetime import date
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parents[1] / "core"))
import env  # noqa: E402  (core/env.py: BIBLIOTECA_DIR)


def norm(t: str) -> str:
    t = unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().lower()
    return " ".join(re.findall(r"[a-z0-9]+", t))


def grupos(c) -> dict[str, list[list[int]]]:
    """{criterio: [[libros]]} con los candidatos; pura sobre la conexión."""
    por_id, por_titulo = collections.defaultdict(set), collections.defaultdict(set)
    for b, t, v in c.execute("select book, type, val from identifiers where type in ('isbn', 'doi', 'norma')"):
        por_id[f"{t}:{v.lower()}"].add(b)
    autor = {}
    for b, n in c.execute("select l.book, a.name from books_authors_link l join authors a on a.id = l.author order by l.id"):
        autor.setdefault(b, n)
    for b, t in c.execute("select id, title from books"):
        if len(norm(t)) > 12:
            por_titulo[(norm(t), norm(autor.get(b, "")))].add(b)
    return {"mismo identificador": [sorted(v) for v in por_id.values() if len(v) > 1],
            "mismo título y autor": [sorted(v) for v in por_titulo.values() if len(v) > 1]}


def main() -> int:
    raiz = Path(env.BIBLIOTECA_DIR)
    c = sqlite3.connect(f"file:{raiz / 'metadata.db'}?mode=ro", uri=True)
    col = dict(c.execute("select label, id from custom_columns"))
    paginas = dict(c.execute(f"select book, value from custom_column_{col['pages']}"))
    clave = dict(c.execute(f"select book, value from custom_column_{col['zotero_key']}"))

    def ficha(b):
        titulo, ruta = c.execute("select title, path from books where id = ?", (b,)).fetchone()
        f = c.execute("select name, uncompressed_size from data where book = ? and format = 'PDF'", (b,)).fetchone()
        suma = ""
        if f and (raiz / ruta / f"{f[0]}.pdf").is_file():
            suma = hashlib.sha256((raiz / ruta / f"{f[0]}.pdf").read_bytes()).hexdigest()
        return {"libro": b, "titulo": titulo, "bytes": f[1] if f else "", "paginas": paginas.get(b, ""), "sha256": suma, "zotero_key": clave.get(b, "")}

    filas, fundir, vistos = [("grupo", "criterio", "veredicto", "libro", "páginas", "bytes", "sha256", "zotero_key", "título")], [], set()
    n = collections.Counter()
    for criterio, lista in grupos(c).items():
        for g in sorted(lista):
            if tuple(g) in vistos:
                continue
            vistos.add(tuple(g))
            fichas = [ficha(b) for b in g]
            sumas = {f["sha256"] for f in fichas}
            veredicto = ("idéntico" if len(sumas) == 1 and "" not in sumas else
                         "sin archivo en alguno" if "" in sumas else
                         "mismas páginas, otro archivo" if len({f["paginas"] for f in fichas}) == 1 and fichas[0]["paginas"] else "archivos distintos")
            n[veredicto] += 1
            for f in fichas:
                filas.append((len(vistos), criterio, veredicto, f["libro"], f["paginas"], f["bytes"], f["sha256"][:12], f["zotero_key"], f["titulo"][:90]))
            if veredicto == "idéntico":
                fundir += [{"conservar": g[0], "retirar": b, "zotero_key": clave.get(b, ""), "archivo_distinto": False} for b in g[1:]]
    c.close()
    carpeta = AQUI / f"m6-{date.today().isoformat()}"
    carpeta.mkdir(exist_ok=True)
    (carpeta / "duplicados.tsv").write_text("\n".join("\t".join(map(str, f)) for f in filas) + "\n", encoding="utf-8")
    if fundir:      # sin grupos de archivo idéntico no hay lista que dejar
        (carpeta / "fundir.json").write_text(json.dumps(fundir, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(vistos)} grupos de candidatos: " + "; ".join(f"{k} {v}" for k, v in n.most_common()) + f". Listos para fundir: {len(fundir)}")
    print(f"  {carpeta / 'duplicados.tsv'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
