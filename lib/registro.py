#!/usr/bin/env python3
"""lib/registro.py — el registro bibliográfico: una obra, un registro, para todo el ecosistema (M7; decisiones §2.33).

Objetivo: que ningún programa tenga que abrir `metadata.db` ni `zotero.sqlite` con su propio SQL para saber qué es una
  obra. Hasta el 2026-12-27 lo hacían siete, cada uno con sus reglas; un campo nuevo había que enseñárselo a los siete.
Método: SOLO LEE (`mode=ro`) las dos bases y publica un registro por obra en CSL-JSON (lo que ya entienden Zotero,
  pandoc, Quarto y Better BibTeX) más un bloque `ecosistema` con lo que CSL no tiene. La autoridad campo por campo es la
  de la propuesta §4.2: lo bibliográfico lo manda Zotero y Calibre rellena sus vacíos; el archivo, los formatos, el tipo
  y la clasificación los manda Calibre. Cada registro lleva su `huella` (suma de su forma canónica): quien consume
  compara huellas y sabe qué cambió sin releer todo.
Entra: CALIBRE_DB y ZOTERO_DB de core/env. Sale: `$XDG_STATE_HOME/biblioteca/registro.json` (con `--aplicar`), aparte
  de `indice.json`, que KOReader lee entero y debe seguir pequeño. Aditivo: nada de lo que hoy se consume cambia.
Uso:
    python3 lib/registro.py                 # simula: cuántas obras y qué cambiaría frente a lo publicado
    python3 lib/registro.py --aplicar       # publica el registro (atómico)
    python3 lib/registro.py --obra 1234     # un registro, por calibre_id, clave de Zotero o clave para citar
    python3 lib/registro.py --ruta          # dónde vive
Límite: no escribe en ninguna base ni consulta la red. Un ítem de Zotero sin libro se publica igual (decisión 6);
  notas, adjuntos y anotaciones no son obras.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import re
import sqlite3
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
ESQUEMA = 1
IDENTIDAD = ("registro.json — el registro bibliográfico del ecosistema (lib/registro.py de biblioteca-studio; "
             "GENERADO; no editar)")
NO_SON_OBRA = ("attachment", "note", "annotation")

# tipo de Zotero → tipo de CSL (el mismo mapa que usa Zotero al exportar)
TIPO_CSL = {
    "book": "book", "bookSection": "chapter", "journalArticle": "article-journal", "magazineArticle": "article-magazine",
    "newspaperArticle": "article-newspaper", "thesis": "thesis", "report": "report", "manuscript": "manuscript",
    "document": "document", "webpage": "webpage", "blogPost": "post-weblog", "statute": "legislation", "bill": "bill",
    "case": "legal_case", "hearing": "hearing", "standard": "standard", "preprint": "article",
    "conferencePaper": "paper-conference", "presentation": "speech", "encyclopediaArticle": "entry-encyclopedia",
    "dictionaryEntry": "entry-dictionary", "dataset": "dataset", "computerProgram": "software", "patent": "patent",
    "map": "map", "letter": "personal_communication", "interview": "interview", "film": "motion_picture",
    "videoRecording": "motion_picture", "audioRecording": "song", "podcast": "song", "artwork": "graphic",
}
# variable de CSL → campos de Zotero que la traen, por orden (el nombre cambia con el tipo: una ley usa nameOfAct)
CAMPOS = {
    "title": ("title", "nameOfAct", "caseName", "subject"),
    "title-short": ("shortTitle",),
    "publisher": ("publisher", "institution", "university", "company", "studio", "label", "network", "distributor"),
    "publisher-place": ("place",),
    "edition": ("edition",),
    "number-of-pages": ("numPages",),
    "page": ("pages", "firstPage"),
    "volume": ("volume",),
    "issue": ("issue",),
    "container-title": ("publicationTitle", "bookTitle", "websiteTitle", "proceedingsTitle", "blogTitle",
                        "encyclopediaTitle", "dictionaryTitle", "code"),
    "collection-title": ("series", "seriesTitle"),
    "collection-number": ("seriesNumber",),
    "number": ("publicLawNumber", "reportNumber", "billNumber", "docketNumber", "number"),
    "genre": ("thesisType", "reportType", "manuscriptType"),
    "authority": ("court", "legislativeBody"),
    "event-title": ("meetingName", "conferenceName"),
    "section": ("section",),
    "ISBN": ("ISBN",), "DOI": ("DOI",), "ISSN": ("ISSN",), "URL": ("url",),
    "language": ("language",),
    "abstract": ("abstractNote",),
    "archive": ("archive",),
}
FECHAS = {"issued": ("date", "dateEnacted", "dateDecided", "issueDate"), "accessed": ("accessDate",)}
# rol de Zotero → rol de CSL (el presentador de una ponencia es su autor, como al exportar)
ROLES = {"author": "author", "presenter": "author", "editor": "editor", "translator": "translator",
         "contributor": "contributor", "chair": "chair", "seriesEditor": "collection-editor",
         "bookAuthor": "container-author", "director": "director", "interviewee": "author", "interviewer": "interviewer",
         "reviewedAuthor": "reviewed-author", "recipient": "recipient", "composer": "composer"}
_ETIQUETA_HTML = re.compile(r"<[^>]+>")


def _env():
    d = RAIZ
    while d != d.parent and not (d / "core" / "env.py").is_file():
        d = d.parent
    import importlib.util
    s = importlib.util.spec_from_file_location("core_env", d / "core" / "env.py")
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


def ruta_registro() -> Path:
    estado = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state")
    return estado / "biblioteca" / "registro.json"


def _leer(db: Path) -> sqlite3.Connection:
    """Solo lectura; si otro proceso tiene la base bloqueada, lo último confirmado en el archivo (`immutable`)."""
    uri = Path(db).resolve().as_uri()
    c = sqlite3.connect(uri + "?mode=ro", uri=True)
    try:
        c.execute("select 1 from sqlite_master limit 1")
    except sqlite3.OperationalError:
        c.close()
        c = sqlite3.connect(uri + "?mode=ro&immutable=1", uri=True)
    return c


# ---------------------------------------------------------------------------------------------- reglas puras
def fecha_csl(valor) -> dict | None:
    """«2019-03-00 marzo de 2019» (Zotero) o «2019-03-14T00:00:00+00:00» (Calibre) → {"date-parts": [[2019, 3]]}.
    La fecha vacía de Calibre (año 101) y un año imposible no son fecha."""
    m = re.match(r"\s*(\d{4})(?:-(\d{2}))?(?:-(\d{2}))?", str(valor or ""))
    if not m:
        return None
    anio = int(m.group(1))
    if not 1400 <= anio <= time.localtime().tm_year + 1:
        return None
    partes = [anio]
    for trozo in m.groups()[1:]:
        if not trozo or int(trozo) == 0:
            break
        partes.append(int(trozo))
    return {"date-parts": [partes]}


def nombre_csl(nombre, apellido, modo) -> dict:
    """Un creador de Zotero: de un solo campo (institución) es `literal`; si no, apellido y nombre."""
    apellido, nombre = (apellido or "").strip(), (nombre or "").strip()
    if modo == 1 or not nombre:
        return {"literal": apellido or nombre}
    return {"family": apellido, "given": nombre}


def texto_plano(marcado) -> str:
    """El resumen de Calibre es HTML: aquí, texto."""
    return re.sub(r"\s+", " ", html.unescape(_ETIQUETA_HTML.sub(" ", marcado or ""))).strip()


def huella(registro: dict) -> str:
    """La suma de la forma canónica del registro (sin su propia huella): cambia si y solo si cambia un dato."""
    cuerpo = {k: v for k, v in registro.items() if k != "huella"}
    canon = json.dumps(cuerpo, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()[:16]


def componer(libro: dict | None, item: dict | None, iso1: dict | None = None) -> dict:
    """Un registro a partir del libro de Calibre y de su ítem de Zotero (cualquiera de los dos puede faltar).

    Zotero manda en lo bibliográfico; lo que deja vacío lo rellena Calibre y queda anotado en `ecosistema.de_calibre`
    (así se ve qué falta pasar a Zotero). Calibre manda en el archivo, el tipo y la clasificación."""
    libro, item, iso1 = libro or {}, item or {}, iso1 or {}
    campos = item.get("campos") or {}
    r: dict = {}
    for variable, nombres in CAMPOS.items():
        valor = next((campos[n] for n in nombres if campos.get(n)), None)
        if valor:
            r[variable] = str(valor).strip()
    for variable, nombres in FECHAS.items():
        f = next((fecha_csl(campos[n]) for n in nombres if campos.get(n) and fecha_csl(campos[n])), None)
        if f:
            r[variable] = f
    for rol, personas in (item.get("creadores") or {}).items():
        r.setdefault(ROLES.get(rol, "contributor"), []).extend(personas)
    r["type"] = TIPO_CSL.get(item.get("tipo") or "", "document")

    de_calibre = []
    ids = libro.get("identificadores") or {}
    idioma = (libro.get("idiomas") or [""])[0]
    relleno = {
        "title": libro.get("titulo"),
        "author": [{"literal": a} for a in libro.get("autores") or [] if a and a != "Unknown"],
        "issued": fecha_csl(libro.get("pubdate")),
        "publisher": libro.get("editorial"),
        "ISBN": ids.get("isbn"), "DOI": ids.get("doi"),
        "language": iso1.get(idioma, idioma),
        "abstract": texto_plano(libro.get("descripcion")),
        "number-of-pages": str(libro["paginas"]) if libro.get("paginas") else None,
    }
    for variable, valor in relleno.items():
        if valor and not r.get(variable):
            r[variable] = valor
            if item:
                de_calibre.append(variable)

    eco = {"calibre_id": libro.get("id"), "zotero_key": item.get("key") or libro.get("zotero_key") or None,
           "clave": campos.get("citationKey") or None}
    if libro:
        eco.update({
            "tipo": libro.get("item_type") or None, "sub_tipo": libro.get("sub_tipo") or None,
            "unidad_docente": libro.get("clasificador") or None,
            "etiquetas": sorted(libro.get("etiquetas") or []),
            "serie": libro.get("serie") or None, "serie_indice": libro.get("serie_indice") if libro.get("serie") else None,
            "carpeta": libro.get("carpeta") or None, "formatos": sorted(libro.get("formatos") or []),
            "identificadores": dict(sorted(ids.items())),
        })
    elif item:
        eco["etiquetas"] = sorted(item.get("etiquetas") or [])
    if de_calibre:
        eco["de_calibre"] = sorted(de_calibre)
    r["id"] = eco["clave"] or (f"calibre-{eco['calibre_id']}" if eco["calibre_id"] else f"zotero-{eco['zotero_key']}")
    r["ecosistema"] = {k: v for k, v in eco.items() if v not in (None, [], {})}
    r["huella"] = huella(r)
    return r


def cambios(antes: dict, despues: dict) -> dict:
    """Qué obras entran, salen o cambian entre dos registros publicados, comparando solo huellas."""
    a = {k: v.get("huella") for k, v in (antes.get("obras") or {}).items()}
    d = {k: v.get("huella") for k, v in (despues.get("obras") or {}).items()}
    return {"nuevas": sorted(set(d) - set(a)), "retiradas": sorted(set(a) - set(d)),
            "cambiadas": sorted(k for k in set(a) & set(d) if a[k] != d[k])}


# ---------------------------------------------------------------------------------------------- lectores
def _columna(c, etiqueta: str) -> dict:
    fila = c.execute("select id from custom_columns where label=?", (etiqueta,)).fetchone()
    if not fila:
        return {}
    n = fila[0]
    try:
        if "book" in [x[1] for x in c.execute(f"pragma table_info(custom_column_{n})")]:
            return {b: v for b, v in c.execute(f"select book, value from custom_column_{n}") if v not in (None, "")}
        return dict(c.execute(f"select l.book, v.value from custom_column_{n} v join books_custom_column_{n}_link l "
                              f"on l.value=v.id"))
    except sqlite3.OperationalError:
        return {}


def leer_calibre(db: Path) -> dict[int, dict]:
    c = _leer(db)
    try:
        libros = {b: {"id": b, "titulo": t or "", "carpeta": p or "", "pubdate": f, "serie_indice": si, "autores": [],
                      "etiquetas": [], "idiomas": [], "identificadores": {}, "formatos": []}
                  for b, t, p, f, si in c.execute("select id, title, path, pubdate, series_index from books")}

        def poner(sql, f):
            try:
                filas = c.execute(sql).fetchall()
            except sqlite3.OperationalError:
                return
            for fila in filas:
                if fila[0] in libros:
                    f(libros[fila[0]], *fila[1:])
        poner("select l.book, a.name from books_authors_link l join authors a on a.id=l.author order by l.id",
              lambda d, n: d["autores"].append(str(n).replace("|", ",")))
        poner("select l.book, s.name from books_series_link l join series s on s.id=l.series",
              lambda d, n: d.__setitem__("serie", n))
        poner("select l.book, t.name from books_tags_link l join tags t on t.id=l.tag",
              lambda d, n: d["etiquetas"].append(n))
        poner("select l.book, p.name from books_publishers_link l join publishers p on p.id=l.publisher",
              lambda d, n: d.__setitem__("editorial", n))
        poner("select l.book, g.lang_code from books_languages_link l join languages g on g.id=l.lang_code "
              "order by l.item_order", lambda d, n: d["idiomas"].append(n))
        poner("select book, type, val from identifiers", lambda d, t, v: d["identificadores"].__setitem__(t, v))
        poner("select book, text from comments", lambda d, t: d.__setitem__("descripcion", t or ""))
        poner("select book, format from data", lambda d, f: d["formatos"].append(str(f).upper()))
        for clave, etiqueta in (("zotero_key", "zotero_key"), ("item_type", "item_type"), ("sub_tipo", "sub_tipo"),
                                ("clasificador", "clasificador"), ("paginas", "pages")):
            for b, v in _columna(c, etiqueta).items():
                if b in libros:
                    libros[b][clave] = v.strip() if isinstance(v, str) else v
    finally:
        c.close()
    return libros


def leer_zotero(db: Path) -> dict[str, dict]:
    """{clave: {key, tipo, campos, creadores por rol, etiquetas}} de los ítems que son obra y no están en la papelera."""
    if not Path(db).is_file():
        return {}
    c = _leer(db)
    try:
        items = {i: {"key": k, "tipo": t, "campos": {}, "creadores": {}, "etiquetas": []}
                 for i, k, t in c.execute(
                     "select i.itemID, i.key, t.typeName from items i join itemTypes t using(itemTypeID) "
                     "where i.itemID not in (select itemID from deletedItems) "
                     f"and t.typeName not in ({','.join('?' * len(NO_SON_OBRA))})", NO_SON_OBRA)}
        for i, campo, valor in c.execute("select d.itemID, f.fieldName, v.value from itemData d join fields f "
                                         "using(fieldID) join itemDataValues v using(valueID)"):
            if i in items:
                items[i]["campos"][campo] = valor
        for i, rol, nombre, apellido, modo in c.execute(
                "select ic.itemID, ct.creatorType, c.firstName, c.lastName, c.fieldMode from itemCreators ic "
                "join creators c using(creatorID) join creatorTypes ct using(creatorTypeID) order by ic.itemID, ic.orderIndex"):
            if i in items:
                items[i]["creadores"].setdefault(rol, []).append(nombre_csl(nombre, apellido, modo))
        for i, etiqueta in c.execute("select it.itemID, t.name from itemTags it join tags t using(tagID)"):
            if i in items:
                items[i]["etiquetas"].append(etiqueta)
    finally:
        c.close()
    return {d["key"]: d for d in items.values()}


def _iso1() -> dict:
    try:
        sys.path.insert(0, str(RAIZ / "lib"))
        import vocabulario
        return {cod: f["iso639_1"] for cod, f in vocabulario.cargar()["idiomas"].items() if (f or {}).get("iso639_1")}
    except Exception:           # sin PyYAML o sin vocabulario: el idioma queda como lo tiene Calibre
        return {}
    finally:
        sys.path.pop(0)


def construir(calibre_db: Path, zotero_db: Path, iso1: dict | None = None) -> dict:
    iso1 = _iso1() if iso1 is None else iso1
    libros, items = leer_calibre(Path(calibre_db)), leer_zotero(Path(zotero_db))
    obras, usados, repetidas = {}, set(), []

    def anotar(r):
        if r["id"] in obras:            # dos obras con la misma clave para citar: la segunda se nombra por su origen
            repetidas.append(r["id"])
            e = r["ecosistema"]
            r["id"] = f"calibre-{e['calibre_id']}" if e.get("calibre_id") else f"zotero-{e['zotero_key']}"
            r["huella"] = huella(r)
        obras[r["id"]] = r
    for b in sorted(libros):
        clave = libros[b].get("zotero_key") or ""
        item = items.get(clave)
        if item:
            usados.add(clave)
        anotar(componer(libros[b], item, iso1))
    for clave in sorted(set(items) - usados):
        anotar(componer(None, items[clave], iso1))
    todo = hashlib.sha256("".join(obras[k]["huella"] for k in sorted(obras)).encode()).hexdigest()[:16]
    return {"_": IDENTIDAD, "esquema": ESQUEMA, "generado": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "huella": todo,
            "claves_repetidas": sorted(set(repetidas)), "obras": obras}


def buscar(registro: dict, quien: str) -> dict | None:
    """Una obra por su id, su calibre_id, su clave de Zotero o su clave para citar."""
    obras = registro.get("obras") or {}
    if quien in obras:
        return obras[quien]
    for r in obras.values():
        e = r.get("ecosistema") or {}
        if quien in (str(e.get("calibre_id")), e.get("zotero_key"), e.get("clave")):
            return r
    return None


def publicado(ruta: Path | None = None) -> dict:
    ruta = ruta or ruta_registro()
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="El registro bibliográfico del ecosistema (solo lee las bases).")
    ap.add_argument("--aplicar", action="store_true", help="publica el registro (sin esto, simula)")
    ap.add_argument("--ruta", action="store_true", help="imprime dónde vive el registro y sale")
    ap.add_argument("--obra", metavar="ID", help="imprime un registro: calibre_id, clave de Zotero o clave para citar")
    a = ap.parse_args(argv)
    destino = ruta_registro()
    if a.ruta:
        print(destino)
        return 0
    env = _env()
    registro = construir(Path(env.CALIBRE_DB), Path(env.ZOTERO_DB))
    if a.obra:
        r = buscar(registro, a.obra)
        print(json.dumps(r, ensure_ascii=False, indent=1) if r else f"sin obra «{a.obra}»")
        return 0 if r else 1
    obras = registro["obras"].values()
    c = cambios(publicado(destino), registro)
    resumen = (f"{len(registro['obras'])} obras · {sum('calibre_id' in o['ecosistema'] for o in obras)} con libro · "
               f"{sum('zotero_key' in o['ecosistema'] for o in obras)} con ítem · "
               f"{sum('clave' in o['ecosistema'] for o in obras)} con clave para citar · "
               f"{sum('de_calibre' in o['ecosistema'] for o in obras)} con algún campo que solo tiene Calibre · "
               f"frente a lo publicado: {len(c['nuevas'])} nuevas, {len(c['cambiadas'])} cambiadas, "
               f"{len(c['retiradas'])} retiradas")
    if registro["claves_repetidas"]:
        resumen += f" · {len(registro['claves_repetidas'])} claves para citar repetidas"
    if not a.aplicar:
        print(f"[simulación] {resumen} → {destino} (--aplicar escribe)")
        return 0
    destino.parent.mkdir(parents=True, exist_ok=True)
    tmp = destino.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(registro, ensure_ascii=False), encoding="utf-8")
    tmp.replace(destino)                     # atómico: nadie lee un registro a medias
    print(f"✓ {resumen} → {destino}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
