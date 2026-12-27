#!/usr/bin/env python3
"""auditoria/main.py — la auditoría de los metadatos de la biblioteca (M0 del programa de metadatos, 2026-12-27).

Objetivo: saber, con cifras, cómo están los metadatos de Calibre y de Zotero y si empeoran. La del 2026-12-27 se
  hizo con guiones sueltos; esta es la misma, repetible, para que cada campaña mida antes y después y el doctor avise.
Método: abre `metadata.db` y `zotero.sqlite` en solo lectura (`mode=ro`, sin tomar candados) y cuenta, por cifra:
  campos vacíos, formas fuera de norma (títulos, autores, editoriales, series, etiquetas, identificadores), valores
  fuera del vocabulario (`lib/vocabulario.py`), duplicados probables y diferencias entre Calibre y Zotero. Toda cifra
  es «cuanto menos, mejor». No corrige nada: lo que cuenta lo resuelven las campañas de `migraciones/`.
Uso: main.py                      → la tabla de cifras
     main.py --json               → lo mismo en JSON (cifras y hasta cinco `calibre_id` de ejemplo por cifra)
     main.py --guardar            → además deja el JSON en $XDG_STATE_HOME/biblioteca/auditoria.json (lo lee la ventana)
     main.py --linea-base ARCHIVO → compara con una corrida guardada: sale 1 si alguna cifra empeoró
     main.py --sin-zotero         → solo Calibre
Límite: no abre ningún archivo de libro ni consulta la red. Las palabras sin tilde se buscan con una lista corta
  (cota inferior); «variantes de autor» junta nombres con las mismas palabras, no homónimos.
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import re
import sqlite3
import sys
import unicodedata
from datetime import datetime
from pathlib import Path

AQUI = Path(__file__).resolve().parent
REPO = AQUI.parent
sys.path.insert(0, str(Path(os.environ.get("CORE_DIR") or REPO.parent / "core")))
import env  # noqa: E402  (core/env.py)

sys.path.insert(0, str(REPO / "lib"))
import vocabulario  # noqa: E402

C = collections.Counter
SIN_TILDE = re.compile(r"\b(economia|introduccion|analisis|teoria|politica|estadistica|matematicas?|metodologia|"
                       r"econometria|administracion|gestion|publica|investigacion|evaluacion|educacion|microeconomia|"
                       r"macroeconomia|ecuacion|funcion|optimizacion|dinamica|basica|practica|metodos|numericos|"
                       r"tecnicas?|filosofia|sociologia|constitucion|regimen|informacion|edicion|tributacion|inversion|"
                       r"produccion|poblacion|ejecucion|resolucion)\b")
ROMANO = re.compile(r"\b(ii|iii|iv|vi|vii|viii|ix|xi|xii)\b")
EDICION = re.compile(r"(?i)\b\d+\s*(ª|a|ra|da|ta|th|nd|rd|st)?\.?\s*(ed\.|edici[oó]n|edition)|"
                     r"\b(primera|segunda|tercera|cuarta|quinta|sexta|s[eé]ptima|octava|novena|d[eé]cima)\s+edici[oó]n")
TOMO = re.compile(r"(?i)\bvol(umen|\.)?\s*\d|\btomo\s+[\divx]+|\bparte\s+[\divx]+\b")
ISO1 = None   # se llena del vocabulario


def _ro(ruta, inmutable=False) -> sqlite3.Connection:
    extra = {True: "&immutable=1", False: ""}[bool(inmutable)]
    return sqlite3.connect(f"file:{ruta}?mode=ro{extra}", uri=True)


def sin_tildes(s: str) -> str:
    return "".join(ch for ch in unicodedata.normalize("NFD", s or "") if unicodedata.category(ch) != "Mn")


def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", sin_tildes(s).lower()).strip()


def isbn_valido(v: str) -> bool:
    v = re.sub(r"[^0-9Xx]", "", v)
    if len(v) == 13 and v.isdigit():
        return sum(int(x) * (1 if i % 2 == 0 else 3) for i, x in enumerate(v)) % 10 == 0
    if len(v) == 10 and v[:9].isdigit():
        return sum((10 - i) * (10 if x in "xX" else int(x)) for i, x in enumerate(v)) % 11 == 0
    return False


class Cifras:
    def __init__(self):
        self.n: dict[str, int] = {}
        self.ej: dict[str, list] = {}

    def pon(self, clave: str, cuantos: int, ejemplos=()):
        self.n[clave] = int(cuantos)
        if ejemplos:
            self.ej[clave] = list(ejemplos)[:5]

    def suma(self, clave: str, ejemplo=None):
        self.n[clave] = self.n.get(clave, 0) + 1
        if ejemplo is not None and len(self.ej.setdefault(clave, [])) < 5:
            self.ej[clave].append(ejemplo)


def columna(c, etiqueta) -> dict:
    fila = c.execute("select id,normalized from custom_columns where label=?", (etiqueta,)).fetchone()
    if not fila:
        return {}
    i, normalizada = fila
    if normalizada:
        return dict(c.execute(f"select l.book,v.value from books_custom_column_{i}_link l "
                              f"join custom_column_{i} v on v.id=l.value"))
    return dict(c.execute(f"select book,value from custom_column_{i}"))


def calibre(db, k: Cifras) -> dict:
    c = _ro(db)
    q = lambda s: c.execute(s).fetchall()   # noqa: E731
    libros = q("select id,title,author_sort,pubdate,has_cover from books")
    ids = {r[0] for r in libros}
    con = lambda tabla: {r[0] for r in q(f"select distinct book from {tabla}")}   # noqa: E731
    identificadores = q("select book,type,val from identifiers")
    por_libro = collections.defaultdict(dict)
    for b, t, v in identificadores:
        por_libro[b][t] = v
    tipo, paginas, edicion, zkey = (columna(c, x) for x in ("item_type", "pages", "edition", "zotero_key"))
    clasificador, sub_tipo = columna(c, "clasificador"), columna(c, "sub_tipo")
    k.pon("calibre.libros", len(libros))
    # ---- completitud
    for clave, tabla in (("sin_editorial", "books_publishers_link"), ("sin_idioma", "books_languages_link"),
                         ("sin_etiquetas", "books_tags_link"), ("sin_resumen", "comments"), ("sin_archivo", "data"),
                         ("sin_identificador", "identifiers")):
        faltan = sorted(ids - con(tabla))
        k.pon(f"calibre.vacio.{clave}", len(faltan), faltan)
    k.pon("calibre.vacio.sin_portada", sum(1 for r in libros if not r[4]))
    k.pon("calibre.vacio.sin_fecha", sum(1 for r in libros if (r[3] or "").startswith("0101")))
    k.pon("calibre.vacio.sin_paginas", len(ids - set(paginas)))
    k.pon("calibre.vacio.sin_tipo", len(ids - set(tipo)))
    k.pon("calibre.vacio.sin_zotero_key", len(ids - set(zkey)), sorted(ids - set(zkey)))
    desconocido = [r[0] for r in libros if norm(r[2] or "") in ("", "unknown", "desconocido")]
    k.pon("calibre.vacio.autor_desconocido", len(desconocido), desconocido)
    for b in ids:
        t = tipo.get(b)
        if t in ("Book", "Book Section") and "isbn" not in por_libro[b]:
            k.suma("calibre.vacio.libro_sin_isbn")
        elif t == "Journal Article" and "doi" not in por_libro[b]:
            k.suma("calibre.vacio.articulo_sin_doi")
        elif t in ("Statute", "Case", "Bill") and "norma" not in por_libro[b]:
            k.suma("calibre.vacio.norma_sin_identificador")
    # ---- títulos
    for b, ti, *_ in libros:
        palabras = re.findall(r"[^\W\d_]{4,}", ti)
        if ti != ti.strip() or "  " in ti:
            k.suma("calibre.titulo.espacios", b)
        if len([ch for ch in ti if ch.isalpha()]) > 8 and ti == ti.upper():
            k.suma("calibre.titulo.todo_mayusculas", b)
        elif len(palabras) >= 4 and sum(x[0].isupper() for x in palabras) / len(palabras) > 0.8:
            k.suma("calibre.titulo.mayuscula_en_cada_palabra", b)
        if ROMANO.search(ti):
            k.suma("calibre.titulo.romano_en_minuscula", b)
        if EDICION.search(ti):
            k.suma("calibre.titulo.con_edicion", b)
        if TOMO.search(ti):
            k.suma("calibre.titulo.con_tomo", b)
        if re.search(r"\(\d{4}\)|\[\d{4}\]", ti):
            k.suma("calibre.titulo.con_anio", b)
        if SIN_TILDE.search(ti.lower()):
            k.suma("calibre.titulo.palabra_sin_tilde", b)
        if ti.endswith(".") or re.search(r"_|\.(pdf|epub|docx?)$", ti, re.I):
            k.suma("calibre.titulo.punto_final_o_nombre_de_archivo", b)
    k.pon("calibre.edicion_cero", sum(1 for v in edicion.values() if v == 0))
    # ---- autores
    autores = q("select a.name,a.sort,count(l.book) from authors a left join books_authors_link l on l.author=a.id group by a.id")
    grupos = collections.defaultdict(set)
    for nombre, orden, n in autores:
        if n == 0:
            k.suma("calibre.autor.sin_libros")
        if "|" not in nombre and "," in nombre:
            k.suma("calibre.autor.coma_literal")
        elif "|" not in nombre and " " not in nombre.strip():
            k.suma("calibre.autor.un_solo_token")
        if nombre == orden and " " in nombre.strip():
            k.suma("calibre.autor.orden_igual_al_nombre")
        grupos[" ".join(sorted(norm(nombre).split()))].add(nombre)
    k.pon("calibre.autor.grupos_de_variantes", sum(1 for v in grupos.values() if len(v) > 1),
          [sorted(v) for v in grupos.values() if len(v) > 1])
    # ---- vocabulario
    v = vocabulario.cargar()
    etiquetas = q("select t.name,count(l.book) from tags t left join books_tags_link l on l.tag=t.id group by t.id")
    for campo, archivo, filas in (("etiqueta", "etiquetas", etiquetas),
                                  ("unidad_docente", "unidad_docente", C(clasificador.values()).items()),
                                  ("subtipo", "subtipos", C(sub_tipo.values()).items())):
        fichas = v[archivo]
        fuera = [(x, n) for x, n in filas if x not in fichas]
        obsoletas = [(x, n) for x, n in filas if (fichas.get(x) or {}).get("estado") == "obsoleta"]
        revisar = [(x, n) for x, n in filas if (fichas.get(x) or {}).get("estado") == "revisar"]
        k.pon(f"calibre.vocabulario.{campo}_fuera", len(fuera), [x for x, _ in fuera])
        k.pon(f"calibre.vocabulario.{campo}_obsoleta_libros", sum(n for _, n in obsoletas))
        if campo == "etiqueta":
            k.pon("calibre.vocabulario.etiqueta_por_revisar_libros", sum(n for _, n in revisar))
            k.pon("calibre.vocabulario.etiqueta_sin_libros", sum(1 for _, n in filas if n == 0))
    variantes = {x for f in v["editoriales"].values() for x in (f or {}).get("variantes") or []}
    editoriales = q("select p.name,count(*) from publishers p join books_publishers_link l on l.publisher=p.id group by p.id")
    k.pon("calibre.editorial.grafia_variante_libros", sum(n for x, n in editoriales if x in variantes))
    idiomas = q("select g.lang_code,count(*) from books_languages_link l join languages g on g.id=l.lang_code group by 1")
    k.pon("calibre.vocabulario.idioma_fuera", sum(n for x, n in idiomas if x not in v["idiomas"]))
    # ---- series
    pares = C((s, i) for s, i in q("select l.series,b.series_index from books_series_link l join books b on b.id=l.book"))
    k.pon("calibre.serie.indice_repetido", sum(1 for n in pares.values() if n > 1))
    # ---- identificadores
    mismos = collections.defaultdict(set)
    for b, t, val in identificadores:
        if t in ("isbn", "doi", "norma", "arxiv"):
            mismos[(t, val.lower())].add(b)
        if t == "isbn":
            if not isbn_valido(val):
                k.suma("calibre.identificador.isbn_invalido", b)
            elif len(re.sub(r"[^0-9Xx]", "", val)) == 10:
                k.suma("calibre.identificador.isbn_10", b)
        elif t == "doi" and (val != val.lower() or not re.match(r"^10\.\d{4,9}/\S+$", val)):
            k.suma("calibre.identificador.doi_fuera_de_forma", b)
        elif t == "url" and "doi.org/" in val:
            k.suma("calibre.identificador.url_que_es_doi", b)
    repetidos = [sorted(x) for x in mismos.values() if len(x) > 1]
    k.pon("calibre.duplicado.mismo_identificador", len(repetidos), repetidos)
    # ---- duplicados probables
    g = collections.defaultdict(list)
    for b, ti, orden, *_ in libros:
        g[(norm(ti), norm(orden or "")[:12])].append(b)
    d = [x for x in g.values() if len(x) > 1]
    k.pon("calibre.duplicado.titulo_y_autor", len(d), d)
    tam = collections.defaultdict(set)
    for b, s in q("select book,uncompressed_size from data where format='PDF' and uncompressed_size>20000"):
        tam[s].add(b)
    d = [sorted(x) for x in tam.values() if len(x) > 1]
    k.pon("calibre.duplicado.pdf_del_mismo_tamano", len(d), d)
    datos = dict(libros={r[0]: r for r in libros}, zkey=zkey, tipo=tipo, por_libro=por_libro,
                 editorial=dict(q("select l.book,p.name from books_publishers_link l join publishers p on p.id=l.publisher")),
                 idioma=dict(q("select l.book,g.lang_code from books_languages_link l join languages g on g.id=l.lang_code")))
    c.close()
    return datos


def zotero(db, cal: dict, k: Cifras, biblioteca: Path) -> None:
    z = _ro(db, inmutable=True)   # Zotero abierto mantiene su base bloqueada: se lee la foto del disco
    q = lambda s, *a: z.execute(s, a).fetchall()   # noqa: E731
    items = q("select i.itemID,i.key,t.typeName from items i join itemTypes t using(itemTypeID) "
              "where i.itemID not in (select itemID from deletedItems) and t.typeName not in ('attachment','note','annotation')")
    ids = {r[0] for r in items}
    tipo = {r[0]: r[2] for r in items}
    k.pon("zotero.items", len(items))

    def campo(*nombres):
        marcas = ",".join("?" * len(nombres))
        return dict(q(f"select d.itemID,v.value from itemData d join fields f using(fieldID) join itemDataValues v "
                      f"using(valueID) where f.fieldName in ({marcas})", *nombres))
    # el título y la fecha tienen otro nombre según el tipo del ítem (una ley: nameOfAct y dateEnacted)
    titulo = campo("title", "nameOfAct", "caseName", "subject")
    fecha, idioma = campo("date", "dateEnacted", "dateDecided", "issueDate"), campo("language")
    editorial = campo("publisher", "institution", "university", "company", "studio", "label", "network", "distributor")
    isbn, doi = campo("ISBN"), campo("DOI")
    v = vocabulario.cargar()
    iso1 = {f["iso639_1"]: cod for cod, f in v["idiomas"].items()}
    k.pon("zotero.vacio.sin_idioma", sum(1 for i in ids if i not in idioma))
    k.pon("zotero.idioma_fuera_de_norma", sum(1 for i in ids if i in idioma and idioma[i] not in iso1))
    creadores = collections.defaultdict(list)
    for i, nombre, apellido in q("select ic.itemID,c.firstName,c.lastName from itemCreators ic join creators c using(creatorID)"):
        creadores[i].append(f"{nombre or ''} {apellido or ''}")
    k.pon("zotero.vacio.sin_creador", len(ids - set(creadores)))
    k.pon("zotero.vacio.sin_coleccion", len(ids - {r[0] for r in q("select itemID from collectionItems")}))
    fichas = v["etiquetas"]
    etq = q("select t.name,it.type,count(*) from itemTags it join tags t using(tagID) group by 1,2")
    k.pon("zotero.etiqueta_fuera_del_vocabulario",
          sum(1 for n, _, _ in etq if n not in fichas and not re.fullmatch(r"[⭐★]+", n)),
          [n for n, _, _ in etq if n not in fichas and not re.fullmatch(r"[⭐★]+", n)])
    rotos = 0
    for modo, ruta in q("select linkMode,path from itemAttachments where itemID not in (select itemID from deletedItems)"):
        if modo == 2 and ruta:
            p = biblioteca / ruta[12:] if ruta.startswith("attachments:") else Path(ruta)
            rotos += not p.exists()
    k.pon("zotero.adjunto_enlazado_roto", rotos)
    g = collections.defaultdict(list)
    for i in ids:
        if titulo.get(i):
            g[(norm(titulo[i]), (re.search(r"\d{4}", fecha.get(i, "")) or [""])[0])].append(i)
    k.pon("zotero.duplicado.titulo_y_anio", sum(1 for x in g.values() if len(x) > 1))
    # ---- cruce
    por_clave = {r[1]: r[0] for r in items}
    enlazadas = {x.strip() for x in cal["zkey"].values()}
    k.pon("cruce.clave_de_calibre_muerta_en_zotero", sum(1 for x in enlazadas if x not in por_clave))
    k.pon("cruce.item_de_zotero_sin_libro", len(set(por_clave) - enlazadas))
    mapa = {"Software": "computerProgram", "Computer Program": "computerProgram"}
    a_zotero = lambda t: mapa.get(t) or (t[:1].lower() + t[1:].replace(" ", "") if t else None)   # noqa: E731
    a_iso1 = {cod: f["iso639_1"] for cod, f in v["idiomas"].items()}
    for b, clave in cal["zkey"].items():
        i = por_clave.get(clave.strip())
        if not i or b not in cal["libros"]:
            continue
        _, ti, orden, pubdate, _ = cal["libros"][b]
        if ti != titulo.get(i, ""):
            k.suma("cruce.titulo_distinto", b)
        anio_z = (re.search(r"\d{4}", fecha.get(i, "")) or [None])[0]
        anio_c = None if (pubdate or "").startswith("0101") else (pubdate or "")[:4]
        if anio_c and anio_z and anio_c != anio_z:
            k.suma("cruce.anio_distinto", b)
        elif anio_z and not anio_c:
            k.suma("cruce.anio_solo_en_zotero", b)
        elif anio_c and not anio_z:
            k.suma("cruce.anio_solo_en_calibre", b)
        ec, ez = cal["editorial"].get(b), editorial.get(i)
        if ec and ez and norm(ec) != norm(ez):
            k.suma("cruce.editorial_distinta", b)
        ic, iz = cal["idioma"].get(b), idioma.get(i)
        if ic and iz and a_iso1.get(ic, ic) != iz:
            k.suma("cruce.idioma_distinto", b)
        for nombre, lado in (("isbn", isbn), ("doi", doi)):
            x, y = cal["por_libro"][b].get(nombre), lado.get(i)
            limpia = lambda s: re.sub(r"[^0-9a-z./]", "", s.lower().replace("https://doi.org/", ""))   # noqa: E731
            if x and y and limpia(x) != limpia(y):
                k.suma(f"cruce.{nombre}_distinto", b)
            elif x and not y:
                k.suma(f"cruce.{nombre}_solo_en_calibre", b)
            elif y and not x:
                k.suma(f"cruce.{nombre}_solo_en_zotero", b)
        if a_zotero(cal["tipo"].get(b)) != tipo[i]:
            k.suma("cruce.tipo_distinto", b)
        if norm(orden or "") in ("", "unknown", "desconocido") and creadores.get(i):
            k.suma("cruce.autor_solo_en_zotero", b)
    z.close()


def correr(calibre_db, zotero_db=None, biblioteca=None) -> dict:
    k = Cifras()
    datos = calibre(calibre_db, k)
    if zotero_db and Path(zotero_db).exists():
        zotero(zotero_db, datos, k, Path(biblioteca or Path(calibre_db).parent))
    return {"esquema": 1, "generado": datetime.now().astimezone().isoformat(timespec="seconds"),
            "cifras": dict(sorted(k.n.items())), "ejemplos": {a: b for a, b in sorted(k.ej.items())}}


NEUTRAS = ("calibre.libros", "zotero.items")   # no son defectos: crecen con la biblioteca


def comparar(actual: dict, base: dict) -> list[str]:
    """Las cifras que empeoraron respecto de la línea base (las nuevas no cuentan)."""
    peor = []
    for clave, n in actual["cifras"].items():
        antes = base.get("cifras", {}).get(clave)
        if clave not in NEUTRAS and antes is not None and n > antes:
            peor.append(f"{clave}: {antes} → {n}")
    return peor


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--json", action="store_true", help="salida en JSON")
    ap.add_argument("--guardar", action="store_true", help="deja el JSON en el estado de usuario")
    ap.add_argument("--linea-base", metavar="ARCHIVO", help="compara con una corrida guardada; sale 1 si algo empeoró")
    ap.add_argument("--sin-zotero", action="store_true")
    a = ap.parse_args(argv)
    r = correr(env.CALIBRE_DB, None if a.sin_zotero else env.ZOTERO_DB, env.BIBLIOTECA_DIR)
    if a.guardar:
        destino = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "biblioteca" / "auditoria.json"
        destino.parent.mkdir(parents=True, exist_ok=True)
        temporal = destino.with_suffix(".json.tmp")
        temporal.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
        temporal.replace(destino)
    if a.json:
        json.dump(r, sys.stdout, ensure_ascii=False, indent=1)
        print()
    else:
        grupo = None
        for clave, n in r["cifras"].items():
            g = clave.rsplit(".", 1)[0]
            if g != grupo:
                print(f"\n{g}")
                grupo = g
            print(f"  {n:6d}  {clave.rsplit('.', 1)[1].replace('_', ' ')}")
    if a.linea_base:
        peor = comparar(r, json.loads(Path(a.linea_base).read_text(encoding="utf-8")))
        for p in peor:
            print(f"✗ empeoró {p}", file=sys.stderr)
        if not peor:
            print("auditoría: ninguna cifra empeoró respecto de la línea base", file=sys.stderr)
        return 1 if peor else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
