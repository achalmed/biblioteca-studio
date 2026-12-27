"""migraciones/pasos/m1.py — M1: higiene de Calibre con el vocabulario (`docs/decisiones.md` §2.18 y §2.19).

Lo que cambia, sin mover ninguna carpeta ni tocar título o autor:
  1. las etiquetas obsoletas que tienen otra etiqueta por destino pasan a ella (Calibre funde las que coinciden);
  2. cada grafía variante de editorial pasa a su forma única (`vocabulario/editoriales.yml`);
  3. identificadores: el ISBN válido queda en 13 dígitos sin guiones, el DOI pierde el prefijo de URL, y el libro cuyo
     `url` es un DOI gana el identificador `doi` (el `url` se conserva);
  4. el idioma que falta se rellena con el que Zotero ya tiene para ese libro, si está en `vocabulario/idiomas.yml`;
  5. `#edition` = 0 se vacía (0 no es una edición).
Lo que NO cambia y sale en la propuesta para revisarlo a mano: los ISBN inválidos y los pares (serie, índice) repetidos:
decidir qué número es el correcto exige mirar cada obra. Las etiquetas de proyecto y las que pasan a `#sub_tipo` son de
otra campaña. El lado de Zotero lo hace `migraciones/zotero_higiene.py` con las mismas reglas (`higiene.py`)."""
import re
import sqlite3
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AQUI))
import higiene as H  # noqa: E402

sys.path.insert(0, str(AQUI.parents[1] / "core"))
import env  # noqa: E402  (core/env.py: ZOTERO_DB)

MUEVE_CARPETAS = False
CLAVE = re.compile(r"\b[A-Z0-9]{8}\b")


def _columna(c, etiqueta):
    fila = c.execute("select id from custom_columns where label = ?", (etiqueta,)).fetchone()
    return dict(c.execute(f"select book, value from custom_column_{fila[0]}")) if fila else {}


def _idiomas_de_zotero() -> dict[str, str]:
    """{clave del ítem: idioma tal como está en Zotero}; la base real, en solo lectura e inmutable."""
    ruta = Path(env.ZOTERO_DB)
    if not ruta.exists():
        return {}
    z = sqlite3.connect(f"file:{ruta}?mode=ro&immutable=1", uri=True)
    try:
        return dict(z.execute("select i.key, v.value from items i join itemData d on d.itemID = i.itemID "
                              "join fields f on f.fieldID = d.fieldID join itemDataValues v on v.valueID = d.valueID "
                              "where f.fieldName = 'language' and i.itemID not in (select itemID from deletedItems)"))
    finally:
        z.close()


def plan(c):
    propuesta = [("libro", "campo", "antes", "después")]
    campos, esperado, renombrar, cuenta = {}, {}, {}, {}

    # 1. etiquetas
    mapa = H.etiquetas()
    por_libro = {}
    for b, t in c.execute("select l.book, t.name from books_tags_link l join tags t on t.id = l.tag"):
        por_libro.setdefault(b, set()).add(t)
    vivas = {t for ts in por_libro.values() for t in ts}
    renombrar["tags"] = {v: mapa[v] for v in sorted(vivas) if v in mapa}
    esperado["tags"] = {}
    for b, ts in por_libro.items():
        if ts & set(mapa):
            nuevas = sorted({mapa.get(t, t) for t in ts})
            esperado["tags"][str(b)] = nuevas
            propuesta.append((b, "etiquetas", ", ".join(sorted(ts & set(mapa))), ", ".join(sorted(mapa[t] for t in ts & set(mapa)))))
    cuenta["etiquetas"] = (len(renombrar["tags"]), len(esperado["tags"]))

    # 2. editoriales
    formas = H.editoriales()
    esperado["publisher"] = {}
    presentes = set()
    for b, n in c.execute("select l.book, p.name from books_publishers_link l join publishers p on p.id = l.publisher"):
        if n in formas:
            presentes.add(n)
            esperado["publisher"][str(b)] = formas[n]
            propuesta.append((b, "editorial", n, formas[n]))
    renombrar["publisher"] = {v: formas[v] for v in sorted(presentes)}
    cuenta["editoriales"] = (len(presentes), len(esperado["publisher"]))

    # 3. identificadores
    ids = {}
    for b, tipo, val in c.execute("select book, type, val from identifiers"):
        ids.setdefault(b, {})[tipo] = val
    campos["identifiers"] = {}
    cuenta.update(isbn=0, doi=0, doi_de_url=0, isbn_invalido=0)
    for b, d in sorted(ids.items()):
        nuevo = dict(d)
        if "isbn" in d:
            n13 = H.isbn13(d["isbn"])
            if n13 is None:
                cuenta["isbn_invalido"] += 1
                propuesta.append((b, "isbn (revisar a mano)", d["isbn"], "no es un ISBN válido: no se toca"))
            elif n13 != d["isbn"]:
                nuevo["isbn"] = n13
                cuenta["isbn"] += 1
        if "doi" in d and H.doi_limpio(d["doi"]) != d["doi"]:
            nuevo["doi"] = H.doi_limpio(d["doi"])
            cuenta["doi"] += 1
        if "doi" not in d and H.DOI_URL.match(d.get("url", "")) and H.DOI.match(H.doi_limpio(d["url"])):
            nuevo["doi"] = H.doi_limpio(d["url"])
            cuenta["doi_de_url"] += 1
        if nuevo != d:
            campos["identifiers"][str(b)] = nuevo
            for k in nuevo:
                if nuevo[k] != d.get(k):
                    propuesta.append((b, k, d.get(k, ""), nuevo[k]))

    # 4. idioma que falta y Zotero tiene
    con_idioma = {b for (b,) in c.execute("select distinct book from books_languages_link")}
    claves = {b: m.group(0) for b, v in _columna(c, "zotero_key").items() if (m := CLAVE.search(v or ""))}
    en_zotero, (formas_idioma, _) = _idiomas_de_zotero(), H.idiomas()
    campos["languages"] = {}
    sin = [b for (b,) in c.execute("select id from books") if b not in con_idioma]
    for b in sin:
        z = (en_zotero.get(claves.get(b, "")) or "").strip()
        clave = formas_idioma.get(z.lower()) or formas_idioma.get(z.lower().split("-")[0])
        if clave:
            campos["languages"][str(b)] = [clave]
            propuesta.append((b, "idioma", "", f"{clave} (Zotero: {z})"))
    cuenta["idioma"] = (len(campos["languages"]), len(sin))

    # 5. #edition = 0
    campos["#edition"] = {str(b): None for b, v in _columna(c, "edition").items() if v == 0}
    propuesta += [(b, "#edition", 0, "(vacío)") for b in campos["#edition"]]

    # lo que se revisa a mano: pares (serie, índice) repetidos
    repetidos = c.execute("select s.name, b.series_index, group_concat(b.id, ' ') from books b join books_series_link l on l.book = b.id "
                          "join series s on s.id = l.series group by s.id, b.series_index having count(*) > 1 order by s.name").fetchall()
    propuesta += [(libros, "serie e índice (revisar a mano)", f"{serie} [{indice:g}]", "varios libros con el mismo índice")
                  for serie, indice, libros in repetidos]

    plan_ = {"campos": {k: v for k, v in campos.items() if v}, "items_renombrar": {k: v for k, v in renombrar.items() if v},
             "esperado": {k: v for k, v in esperado.items() if v}}
    resumen = (f"{cuenta['etiquetas'][0]} etiquetas obsoletas pasan a su forma vigente en {cuenta['etiquetas'][1]} libros; "
               f"{cuenta['editoriales'][0]} grafías de editorial en {cuenta['editoriales'][1]} libros; "
               f"{cuenta['isbn']} ISBN a 13 dígitos sin guiones, {cuenta['doi']} DOI sin URL, {cuenta['doi_de_url']} DOI sacados de su URL; "
               f"{cuenta['idioma'][0]} de {cuenta['idioma'][1]} libros sin idioma lo toman de Zotero; "
               f"{len(campos['#edition'])} ediciones 0 se vacían. A mano: {cuenta['isbn_invalido']} ISBN inválidos y "
               f"{len(repetidos)} pares (serie, índice) repetidos")
    return plan_, resumen, propuesta
