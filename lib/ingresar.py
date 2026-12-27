#!/usr/bin/env python3
"""lib/ingresar.py — ingresar obras por su DOI o su ISBN: los pasos 00 a 03 del Método Documental para una lista de obras
identificadas (decisiones §9.10; la primera, las del FLUJO_DE_CONOCIMIENTO del 2026-11-18).

Objetivo: que una obra que funda una norma, un prompt o una revisión entre a la biblioteca entera, con o sin archivo:
  su registro en Calibre con sus metadatos e identificadores (y el PDF si es de acceso abierto desde la sede oficial),
  su ítem en Zotero con su clave de Better BibTeX, su etiqueta y su colección, y el puente entre los dos (`#zotero_key` y el
  adjunto enlazado al archivo de Calibre), sin duplicar lo que ya existe.
Método: la lista es un JSON de obras ya cotejadas (autores, año, título, revista o editorial, DOI, ISBN, URL del PDF libre;
  la forma de `obras-flujo.json`). `plan` SOLO LEE: compara cada obra con Calibre y con Zotero por DOI, ISBN y título
  (`mode=ro`), arma su registro de Calibre (autor «Nombre, Apellido», `#item_type`, `#clasificador` de su enumeración) y su
  ítem de Zotero (los campos válidos de su tipo; lo que el tipo no admite va a Extra) y su clave con la fórmula del
  ecosistema (`auth.lower + shorttitle(3, 3) + year`, docs/citar.md §2; única frente a todas las de Zotero). `aplicar`:
  baja los PDF (solo `%PDF` y de la URL dada) a `entrada/<lote>/`, abre la puerta de Calibre (`escribir.puerta`: Calibre
  cerrado, candado, respaldo verificado) y añade cada registro con la orden `add` de calibredb (`--empty` sin archivo) y
  `set_metadata`; abre la de Zotero (cerrado, candado, respaldo) y crea los ítems con las primitivas `z_*`; vuelve a la de
  Calibre para escribir `#zotero_key`; deja la ficha de catalogación de cada obra, sus filas en `resumen_catalogacion.tsv`
  (y en `ingesta.tsv` las que tienen archivo) y el resultado en JSON. Lo que ya existía solo recibe la etiqueta y la
  colección.
Fundamento: normativa 9.6 (primero en la biblioteca, después la cita); docs/citar.md (Zotero manda en la clave);
  METODO_DOCUMENTAL.md pasos 00–03; las descargas solo de la sede oficial y de acceso abierto (regla 9 de la noche).
Límite: no busca obras ni descarga de otra parte que la URL dada; no inventa metadatos (los trae la lista). Con Calibre o
  Zotero abiertos sale 75 sin escribir.
Una decisión judicial o arbitral (2026-12-23, §9.34) entra por la misma lista con `"tipo": "sentencia"`: `tribunal` (por
  omisión, el Tribunal Constitucional), `expediente`, `fecha` de la decisión y, si se quiere, `partes`, `materia`,
  `numero_sentencia`, `clase` (sentencia, auto, casacion, laudo, resolucion, acuerdo) y `pdf_oa`. El título, el autor
  institucional, el tipo `case` de Zotero (con `court` y `docketNumber`), `Case`/«Normativa» en Calibre y el identificador
  `norma:stc_…` los pone `de_sentencia`; ya existe solo la que tiene el mismo expediente.
`adjuntar` (2026-11-18): el PDF que faltaba a un libro que ya entró sin archivo (la sede no dejaba bajarlo, o el escaneado
  pedía OCR). La lista es `[{calibre_id, url | archivo, sede, ocr, sin_control_de_anio}]` (`archivo`: el PDF que el
  autor bajó con el navegador, cuando la sede no deja a un programa); sin `--aplicar` SOLO LEE y dice qué
  haría (el libro existe y no tiene PDF, su `#zotero_key` y su ítem sin adjunto PDF); con `--aplicar` baja el PDF (solo
  `%PDF` de la URL dada; `ocr`: `ocrmypdf -l <idioma>` antes de comprobarlo), comprueba que sea la obra (el año, salvo
  `sin_control_de_anio` con su motivo, que va a la ficha), lo añade como formato por la puerta de Calibre
  (`add_format --dont-replace`), crea el adjunto enlazado (`linkMode=2`) en Zotero por su puerta y anota el origen en la
  ficha de catalogación y en `ingesta.tsv`.

    python3 lib/ingresar.py plan <obras.json> [--etiqueta flujo-de-conocimiento] [--coleccion «Flujo de conocimiento»] [--json]
    python3 lib/ingresar.py aplicar <obras.json> --lote <nombre> [--etiqueta …] [--coleccion …] [--proyecto prompts]
                                    [--motivo «…»] [--salida resultado.json]
`fundir` (2026-12-23): un libro que entró dos veces (una corrida cortada antes de escribir el registro no deja huella y
  la siguiente lo da por nuevo). La lista es `[{conservar, retirar, zotero_key, archivo_distinto}]`; sin `--aplicar`
  SOLO LEE y dice qué haría. Se funde solo si los dos traen el mismo archivo (SHA-256), ningún `fuentes.yml` cita al que
  sale y su ítem de Zotero no guarda notas ni anotaciones: el que queda recibe `#zotero_key`, la ficha de catalogación y
  las filas de registro; el otro sale de Calibre (`remove --permanent`, tras el respaldo de la puerta) y de Zotero.

    python3 lib/ingresar.py adjuntar <lista.json> [--aplicar --lote <nombre>] [--salida resultado.json]
    python3 lib/ingresar.py fundir <lista.json> [--aplicar] [--salida resultado.json]
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import json
import os
import re
import sqlite3
import sys
import unicodedata
import urllib.request
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
SALIDA_PUERTA = 75
MAX_PDF = 80 * 1024 * 1024
AGENTE = "biblioteca-studio/3 (ingresar)"

# el tipo de Zotero → (#item_type, #clasificador) de la enumeración de Calibre
TIPOS = {"journalArticle": ("Journal Article", "Artículo de revista"), "book": ("Book", "Libro"),
         "bookSection": ("Book Section", "Capítulo de libro"), "report": ("Report", "Informe técnico"),
         "document": ("Document", "Guía"), "webpage": ("Webpage", "Guía"), "statute": ("Statute", "Normativa"),
         # una decisión judicial o arbitral: como las deja la ingesta (la 11024 es Case/Normativa); sin esta fila caía en
         # Document/«Guía» (los veinte ingresos del 2026-12-23)
         "case": ("Case", "Normativa"),
         "manuscript": ("Manuscript", "Documento de trabajo"), "preprint": ("Preprint", "Documento de trabajo"),
         "conferencePaper": ("Conference Paper", "Artículo de revista"), "computerProgram": ("Computer Program", "Guía")}
IDIOMAS = {"en": "eng", "es": "spa", "fr": "fra", "pt": "por", "de": "deu", "it": "ita"}

# ------------------------------------------------------------------ la clave de Better BibTeX (docs/citar.md §2)
# `auth.lower + shorttitle(3, 3) + year`: el apellido del primer autor (o el nombre entero de la institución) en minúsculas
# y sin tildes; las tres primeras palabras con contenido del título, cada una con mayúscula inicial; el año. Contrastada con
# las 4 687 claves de Zotero el 2026-11-18: coincide en el 85 %; el resto son claves fijadas con un título o un año de antes.
SALTAR = set("""a ab aboard about above across after against al along amid among an and anti around as at before behind below
beneath beside besides between beyond but by d da das de del dell dello dei degli della delle dem den der des despite die do
down du during ein eine einem einen einer eines el en et except excepting excluding following for from i il in inside into is
l la las le les like lo los minus near nor of off on onto opposite or outside over past per plus regarding round save since so
some than the through to toward towards under underneath unlike until up upon versus via von whilst with within without yet zu
zum y e un una unos unas u o""".split())
TRANS = {"æ": "ae", "Æ": "AE", "ø": "o", "Ø": "O", "ß": "ss", "œ": "oe", "Œ": "OE", "ł": "l", "Ł": "L", "đ": "d"}


def _ascii(t: str) -> str:
    t = "".join(TRANS.get(c, c) for c in str(t or "")).replace("°", "deg")
    return unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode()


def clave_bbt(autores: list[dict], titulo: str, anio) -> str:
    a = autores[0] if autores else {}
    auth = re.sub(r"[^a-z0-9.\-+]", "", _ascii(a.get("corporativo") or a.get("apellido") or "").lower())
    palabras = [re.sub(r"[^A-Za-z0-9+]", "", w) for w in re.split(r"[\s/:;,!?¿¡()\[\]\"“”«»–—]+", _ascii(titulo)) if w]
    palabras = [w for w in palabras if len(w) > 1 and w.lower() not in SALTAR][:3]
    m = re.search(r"\d{4}", str(anio or ""))
    return auth + "".join(w[:1].upper() + w[1:] for w in palabras) + (m.group() if m else "")


def unica(clave: str, usadas: set[str]) -> str:
    """La clave, o con «a», «b»… si ya existe (como Better BibTeX)."""
    if clave not in usadas:
        return clave
    for letra in "abcdefghijklmnopqrstuvwxyz":
        if clave + letra not in usadas:
            return clave + letra
    raise ValueError(f"demasiadas obras con la clave {clave}")


# ------------------------------------------------------------------ utilidades
def _cargar(nombre: str, ruta: Path):
    if nombre in sys.modules:
        return sys.modules[nombre]
    s = importlib.util.spec_from_file_location(nombre, ruta)
    m = importlib.util.module_from_spec(s)
    sys.modules[nombre] = m
    s.loader.exec_module(m)
    return m


def _env():
    return _cargar("biblioteca_indice", RAIZ / "lib" / "indice.py")._env()


def _vi():
    return _cargar("biblioteca_verificar_ids", RAIZ / "lib" / "verificar_ids.py")


def _ro(db: Path) -> sqlite3.Connection:
    uri = Path(db).resolve().as_uri()
    c = sqlite3.connect(uri + "?mode=ro", uri=True)
    try:
        c.execute("select 1 from sqlite_master limit 1")
    except sqlite3.OperationalError:
        c.close()
        c = sqlite3.connect(uri + "?mode=ro&immutable=1", uri=True)
    return c


def _normal(t: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", _ascii(t).lower()).strip()


def _titulo_corto(t: str) -> str:
    """El título sin subtítulo, normalizado (para cotejar «Complex surveys» con «Complex surveys: a guide…»). El punto de
    la abreviatura «N.°» no abre el subtítulo: con él, todo «Informe N.° …» o «Ley N.° …» de un mismo autor se reducía a
    «informe n» y el plan lo daba por ya catalogado (los informes anuales de la Sunat, 2026-12-23)."""
    t = re.sub(r"\b(N|Nro|Núm|Num|No)\.\s*(?=[°ºo]?\s*\d)", r"\1 ", t or "", flags=re.I)
    return _normal(re.split(r"[:.?]", t, maxsplit=1)[0])


def _autores_calibre(autores: list[dict]) -> str:
    """«Matthew J., Page & Joanne E., McKenzie»: la grafía de la biblioteca (nombre, apellido); una institución, tal cual."""
    # la coma separa el nombre del apellido en Calibre: un «Henry L., III» pasa a «Henry L. III»
    # los editores de un capítulo no son autores del registro (sí van a Zotero con su rol); una obra editada sin autores, sí
    propios = [a for a in autores if (a.get("rol") or "author") == "author"] or autores
    return " & ".join(a["corporativo"] if a.get("corporativo") else (f"{a['nombre'].replace(',', '')}, {a['apellido']}" if a.get("nombre") else a["apellido"])
                      for a in propios) or "Unknown"


def _slug(t: str, n: int = 50) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", _ascii(t).lower()).strip("-")
    return s[:n].rsplit("-", 1)[0] if len(s) > n else s


# ------------------------------------------------------------------ sentencias y otras decisiones (§9.34)
# Una obra con `"tipo": "sentencia"` no trae título ni autor: trae su tribunal, su expediente y la fecha en que se decidió,
# y de ahí sale lo demás con la grafía de las que ya están («Sentencia del Tribunal Constitucional. Expediente N.°
# 014-2002-AI/TC (Colegio de Abogados del Cusco; reforma total de la Constitución)», la 11024). `clase` la cambia para lo
# que no es una sentencia: clase → (cómo se llama, cómo se rotula su número).
DECISIONES = {"sentencia": ("Sentencia", "Expediente N.°"), "auto": ("Auto", "Expediente N.°"),
              "casacion": ("Casación", "Expediente N.°"), "laudo": ("Laudo", "Caso N.°"),
              "resolucion": ("Resolución", "N.°"), "acuerdo": ("Acuerdo", "N.°")}
TRIBUNAL_POR_OMISION = "Tribunal Constitucional"
# el Tribunal Constitucional renombró sus procesos (AI → PI, AA → PA…): el expediente es el mismo con una u otra sigla
PROCESOS_TC = {"AI": "PI", "AA": "PA", "HC": "PHC", "HD": "PHD", "AC": "PC", "CC": "PCC"}
RE_EXP_TC = re.compile(r"(?<![\d-])0*(\d{1,5})\s*-\s*((?:19|20)\d{2})\s*-\s*(P?[A-Z]{1,3})\b(?:\s*/\s*TC)?", re.I)


def claves_de_expediente(texto: str) -> set[str]:
    """Los expedientes del Tribunal Constitucional que nombra un texto, cada uno como «14-2002-PI»: sin ceros a la izquierda
    y con la sigla de hoy, para que «014-2002-AI/TC» y «00014-2002-PI/TC» sean el mismo."""
    return {f"{int(n)}-{a}-{PROCESOS_TC.get(t.upper(), t.upper())}" for n, a, t in RE_EXP_TC.findall(str(texto or ""))}


def _expediente_llano(e: str) -> str:
    """Un expediente que no es del Tribunal Constitucional («ARB/20/14», «1234-2019-Lima»), para buscarlo en un título."""
    return " ".join(str(int(x)) if x.isdigit() else x for x in _normal(e).split())


def mismo_expediente(expediente: str, titulo: str) -> bool:
    """¿El título nombra este expediente? Por su clave si es del Tribunal Constitucional; si no, por sus números y letras
    seguidos y enteros (el caso ARB/20/14 no es el ARB/20/140)."""
    mias = claves_de_expediente(expediente)
    if mias:
        return bool(mias & claves_de_expediente(titulo))
    llano = _expediente_llano(expediente)
    return bool(llano) and f" {llano} " in f" {_expediente_llano(titulo)} "


def _de(tribunal: str) -> str:
    return ("de la " if re.match(r"(corte|sala|comisi[oó]n|junta|c[aá]mara|superintendencia)\b", tribunal, re.I) else "del ") + tribunal


def de_sentencia(o: dict) -> dict:
    """La obra de una decisión, con lo que `plan` espera de cualquier obra: título, autor institucional, tipo `case`, el
    expediente como número del documento y su identificador. Lo que la lista ya trae (un título propio, un autor) se
    respeta. ValueError si falta el expediente: sin él no hay cómo saber si ya está."""
    # «Exp. N.° 014-2002-AI/TC» → «014-2002-AI/TC»: el rótulo lo pone el título
    exp = re.sub(r"^(?:exp(?:ediente)?\.?\s*)?(?:n(?:ro|úm|um)?\.?\s*[°ºo]?\s+)?", "", " ".join(str(o.get("expediente") or "").split()), flags=re.I)
    if not exp:
        raise ValueError("una sentencia pide su expediente")
    clase, rotulo = DECISIONES.get(str(o.get("clase") or "sentencia").lower(), DECISIONES["sentencia"])
    tribunal = " ".join(str(o.get("tribunal") or TRIBUNAL_POR_OMISION).split())
    fecha = str(o.get("fecha") or o.get("anio") or "").strip()
    numero = f" {o['numero_sentencia']}" if o.get("numero_sentencia") else ""
    entre = "; ".join(x for x in (str(o.get("partes") or "").strip(), str(o.get("materia") or "").strip()) if x)
    titulo = o.get("titulo") or f"{clase} {_de(tribunal)}{numero}. {o.get('rotulo') or rotulo} {exp}" + (f" ({entre})" if entre else "")
    del_tc = bool(claves_de_expediente(exp)) and _normal(tribunal) == _normal(TRIBUNAL_POR_OMISION)
    ids = []
    if del_tc:
        n, a, t = RE_EXP_TC.search(exp).groups()
        ids.append(f"norma:stc_{int(n):05d}-{a}-{t.lower()}")       # la grafía de la ingesta (norma:stc_00014-2002-ai)
    return {**o, "tipo_zotero": "case", "titulo": titulo, "autores": o.get("autores") or [{"corporativo": tribunal}],
            "tribunal": tribunal, "expediente": exp, "numero_doc": o.get("numero_doc") or exp, "editorial": o.get("editorial") or tribunal,
            "fecha": fecha, "anio": o.get("anio") or (re.search(r"\d{4}", fecha) or [""])[0], "idioma": o.get("idioma") or "es",
            "titulo_corto": o.get("titulo_corto") or (f"STC {exp}" if del_tc and clase == "Sentencia" else f"{clase} {exp}"),
            "catalogo": o.get("catalogo") or tribunal, "identificadores": ids + list(o.get("identificadores") or []),
            # la dirección de la sede es parte del registro (identificador `url:` y campo de Zotero), haya o no descarga
            "url": o.get("url") or (o.get("pdf_oa") or {}).get("url") or ""}


# ------------------------------------------------------------------ lo que ya existe
def existentes(env) -> dict:
    """Los DOI, ISBN y títulos de Calibre y de Zotero, y las claves de cita, para no duplicar (solo lectura)."""
    vi = _vi()
    cal = vi.de_calibre(Path(env.CALIBRE_DB))
    zot = vi.de_zotero(Path(env.ZOTERO_DB))
    autores: dict[int, str] = {}
    c = _ro(Path(env.CALIBRE_DB))
    try:
        for b, n in c.execute("select l.book, a.name from books_authors_link l join authors a on a.id=l.author order by l.id"):
            autores.setdefault(b, n)
        rutas = {b: p for b, p in c.execute("select id, path from books")}
    finally:
        c.close()
    return {"cal": cal, "zot": zot, "autor_cal": autores, "rutas": rutas, "claves": set(zot)}


def _apellido(a: dict) -> str:
    return _normal(a.get("corporativo") or a.get("apellido") or "").split(" ")[-1] if (a.get("corporativo") or a.get("apellido")) else ""


def cotejar(obra: dict, ex: dict) -> dict:
    """{calibre: [ids], zotero: [{key, clave}]} de lo que ya es esta obra: el mismo DOI o ISBN, o el mismo título (sin
    subtítulo) con el mismo primer apellido. Una decisión (`expediente`) es la misma solo por su expediente: todas las
    sentencias de un tribunal comparten título corto y autor, y con la regla del título la segunda ya «existía»."""
    if obra.get("expediente"):
        exp = obra["expediente"]
        return {"calibre": sorted(b for b, d in ex["cal"].items() if mismo_expediente(exp, d["titulo"])),
                "zotero": [{"key": d["zotero_key"], "clave": k} for k, d in ex["zot"].items() if mismo_expediente(exp, d["titulo"])]}
    vi = _vi()
    doi = vi.normalizar_doi(obra.get("doi"))
    isbn = vi.normalizar_isbn(obra.get("isbn"))[0] if obra.get("isbn") else ""
    corto = _titulo_corto(obra.get("titulo", ""))
    ap = _apellido((obra.get("autores") or [{}])[0])
    cal = []
    for b, d in ex["cal"].items():
        if (doi and d["doi"] == doi) or (isbn and d["isbn"] == isbn) or (
                corto and _titulo_corto(d["titulo"]) == corto and ap and ap in _normal(ex["autor_cal"].get(b, ""))):
            cal.append(b)
    zot = []
    for k, d in ex["zot"].items():
        if (doi and d["doi"] == doi) or (isbn and d["isbn"] == isbn) or (corto and _titulo_corto(d["titulo"]) == corto and ap and k.startswith(ap.replace(" ", "")[:4])):
            zot.append({"key": d["zotero_key"], "clave": k})
    return {"calibre": sorted(set(cal)), "zotero": zot}


# ------------------------------------------------------------------ el plan
def _esquema_zotero(db: Path) -> dict:
    c = _ro(db)
    try:
        validos: dict[str, set[str]] = {}
        for t, f in c.execute("select t.typeName, f.fieldName from itemTypeFields itf join itemTypes t on t.itemTypeID=itf.itemTypeID "
                              "join fields f on f.fieldID=itf.fieldID"):
            validos.setdefault(t, set()).add(f)
        base: dict[tuple[str, str], str] = {}
        for t, b, f in c.execute("select t.typeName, fb.fieldName, f.fieldName from baseFieldMappings m join itemTypes t on t.itemTypeID=m.itemTypeID "
                                 "join fields fb on fb.fieldID=m.baseFieldID join fields f on f.fieldID=m.fieldID"):
            base[(t, b)] = f
        roles = {t: {r for (r,) in c.execute("select ct.creatorType from itemTypeCreatorTypes x join itemTypes it on it.itemTypeID=x.itemTypeID "
                                             "join creatorTypes ct on ct.creatorTypeID=x.creatorTypeID where it.typeName=?", (t,))} for t in validos}
    finally:
        c.close()
    return {"validos": validos, "base": base, "roles": roles}


def fecha_zotero(v) -> str:
    """La fecha como la guarda Zotero en su base («2023-00-00 2023», «2024-03-05 2024-03-05»): la parte SQL y el texto
    original. Así queda desde el principio lo que Zotero reescribía al sincronizar (los 111 del 2026-11-18)."""
    t = str(v or "").strip().replace("/", "-").strip("-")
    if not t:
        return ""
    m = re.fullmatch(r"(\d{4})(?:-(\d{1,2}))?(?:-(\d{1,2}))?", t)
    if m:
        a, mes, dia = m.group(1), int(m.group(2) or 0), int(m.group(3) or 0)
        return f"{a}-{mes:02d}-{dia:02d} {t}"
    m = re.search(r"\b(\d{4})\b", t)
    return f"{m.group(1) if m else '0000'}-00-00 {t}"


def campos_zotero(obra: dict, tipo: str, esquema: dict, clave: str, hoy: str) -> dict:
    """Los campos del ítem: los genéricos se traducen al campo de su tipo (publisher → institution en un informe, number →
    publicLawNumber en una norma…); lo que el tipo no admite va a Extra («DOI: …», «ISBN: …»), como hace Zotero. Además de
    los de `obras-flujo.json`, entiende los de un registro de `lib/importar_zotero.py` (fecha completa, título corto, serie,
    número del documento, páginas del libro, resumen, ISSN, el libro de un capítulo y el catálogo de origen)."""
    validos = esquema["validos"].get(tipo, set())
    genericos = {"title": obra.get("titulo"), "date": fecha_zotero(obra.get("fecha") or obra.get("anio")), "url": obra.get("url"),
                 "language": obra.get("idioma"), "DOI": obra.get("doi"), "ISBN": obra.get("isbn"),
                 "publicationTitle": obra.get("revista"), "publisher": obra.get("editorial"), "volume": obra.get("volumen"),
                 "issue": obra.get("numero"), "pages": obra.get("paginas"), "edition": obra.get("edicion"), "place": obra.get("lugar"),
                 "shortTitle": obra.get("titulo_corto"), "series": obra.get("serie"), "seriesNumber": obra.get("serie_numero"),
                 "number": obra.get("numero_doc"), "numPages": obra.get("num_paginas"), "abstractNote": obra.get("resumen"),
                 "ISSN": obra.get("issn"), "bookTitle": obra.get("libro"), "court": obra.get("tribunal"),
                 "citationKey": clave, "accessDate": f"{hoy} 00:00:00" if obra.get("url") else "",
                 "libraryCatalog": obra.get("catalogo") or ("Crossref" if obra.get("doi_cotejado") else ("Open Library" if obra.get("isbn") else ""))}
    campos, extra = {}, []
    for g, v in genericos.items():
        if v in (None, ""):
            continue
        f = g if g in validos else esquema["base"].get((tipo, g))
        if f and f in validos:
            campos[f] = v
        elif g in ("DOI", "ISBN"):
            extra.append(f"{g}: {v}")
        elif g == "publicationTitle" and "websiteTitle" in validos:
            campos["websiteTitle"] = v
        elif g == "series" and "seriesTitle" in validos:
            campos["seriesTitle"] = v
    if extra:
        campos["extra"] = "\n".join(extra)
    return campos


def plan(obras: list[dict], ex: dict, esquema: dict, etiqueta: str, coleccion: str, hoy: str | None = None) -> list[dict]:
    hoy = hoy or date.today().isoformat()
    usadas = set(ex["claves"])
    salida = []
    for o in obras:
        if not o.get("incluir", True):
            salida.append({"ref": o.get("ref", ""), "accion": "omitir", "motivo": o.get("motivo") or "no se incluye"})
            continue
        if o.get("tipo") == "sentencia":
            try:
                o = de_sentencia(o)
            except ValueError as e:
                salida.append({"ref": o.get("ref", ""), "accion": "omitir", "motivo": str(e)})
                continue
        tipo = o.get("tipo_zotero") or "document"
        if tipo not in esquema["validos"]:
            tipo = "document"
        ya = cotejar(o, ex)
        clave_previa = ya["zotero"][0]["clave"] if ya["zotero"] else ""
        clave = clave_previa or unica(clave_bbt(o.get("autores") or [], o.get("titulo", ""), o.get("anio")), usadas)
        usadas.add(clave)
        item_type, clasificador = TIPOS.get(tipo, ("Document", "Guía"))
        vi = _vi()
        ids = [f"doi:{vi.normalizar_doi(o['doi'])}" if vi.normalizar_doi(o.get("doi")) else "",
               f"isbn:{vi.normalizar_isbn(o['isbn'])[0]}" if o.get("isbn") and vi.normalizar_isbn(o["isbn"])[1] else "",
               *(o.get("identificadores") or []), f"url:{o['url']}" if o.get("url") else ""]
        rol = "author" if "author" in esquema["roles"].get(tipo, {"author"}) else sorted(esquema["roles"].get(tipo) or ["author"])[0]
        creadores = [{"apellido": a["corporativo"], "nombre": "", "modo": 1, "rol": a.get("rol") or rol} if a.get("corporativo")
                     else {"apellido": a["apellido"], "nombre": a.get("nombre") or "", "modo": 0, "rol": a.get("rol") or rol}
                     for a in o.get("autores") or []]
        materias = [m for m in (o.get("materias") or []) if m]
        p = {"ref": o.get("ref", ""), "titulo": o.get("titulo", ""), "clave": clave, "tipo_zotero": tipo,
             "calibre_existente": ya["calibre"][0] if ya["calibre"] else None, "zotero_existente": ya["zotero"][0]["key"] if ya["zotero"] else "",
             "duplicados": ya, "pdf": (o.get("pdf_oa") or {}).get("url") or "", "expediente": o.get("expediente") or "",
             "calibre": {"title": o.get("titulo", ""), "authors": _autores_calibre(o.get("autores") or []),
                         "publisher": o.get("revista") or o.get("editorial") or "",
                         "pubdate": str((o.get("fecha") if o.get("expediente") else "") or o.get("anio") or ""),
                         "identifiers": ",".join(x for x in ids if x), "tags": _cargar("biblioteca_escribir", RAIZ / "lib" / "escribir.py").etiquetas_vigentes(materias + [etiqueta]),
                         "languages": IDIOMAS.get(str(o.get("idioma") or "en")[:2], "eng"), "#item_type": item_type,
                         "#clasificador": clasificador},
             "zotero": {"tipo": tipo, "campos": campos_zotero(o, tipo, esquema, clave, hoy), "creadores": creadores,
                        "etiquetas": [etiqueta], "coleccion": coleccion}}
        p["accion"] = ("enlazar" if ya["calibre"] and ya["zotero"] else "zotero" if ya["calibre"] else "calibre" if ya["zotero"] else "nueva")
        salida.append(p)
    return salida


def resumen(planes: list[dict]) -> dict:
    cuenta: dict[str, int] = {}
    for p in planes:
        cuenta[p["accion"]] = cuenta.get(p["accion"], 0) + 1
    cuenta["con_pdf"] = sum(1 for p in planes if p.get("pdf") and p["accion"] in ("nueva", "calibre"))
    return cuenta


# ------------------------------------------------------------------ aplicar
def _app_abierta(patron: str) -> bool:
    return _cargar("biblioteca_escribir", RAIZ / "lib" / "escribir.py")._app_abierta(patron)


def bajar(url: str, destino: Path) -> dict:
    """El PDF de la URL dada a `destino`: solo si responde un PDF (`%PDF`) de menos de 80 MB. {sha256, bytes} o {error}."""
    req = urllib.request.Request(url, headers={"User-Agent": AGENTE, "Accept": "application/pdf,*/*;q=0.8"})
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            datos = r.read(MAX_PDF + 1)
    except Exception as e:  # noqa: BLE001 — una descarga fallida se dice y la obra entra sin archivo
        return {"error": f"{type(e).__name__}: {e}"}
    if len(datos) > MAX_PDF:
        return {"error": "más de 80 MB"}
    if not datos.startswith(b"%PDF"):
        return {"error": "no es un PDF (la sede respondió otra cosa)"}
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(datos)
    return {"sha256": hashlib.sha256(datos).hexdigest(), "bytes": len(datos)}


def es_la_obra(pdf: Path, titulo: str, anio="", expediente: str = "") -> str:
    """«» si las primeras hojas del PDF traen el título de la obra (y su año, si se da); si no, por qué no: la sede pudo
    servir otra obra u otra versión (Unpaywall daba PDF de otras obras para dos libros de Mayer, 2026-11-18). Una decisión
    se reconoce por su `expediente`, que va en la cabecera de cada hoja: el título lo arma la biblioteca y el PDF no lo
    trae, y el año del expediente no es el de la decisión."""
    import subprocess
    r = subprocess.run(["pdftotext", "-l", "4", "-q", str(pdf), "-"], capture_output=True, text=True, errors="replace", timeout=120)
    texto = r.stdout or ""
    if not texto.strip():
        return "el PDF no tiene texto para comprobar que sea la obra"
    if expediente:
        return "" if mismo_expediente(expediente, texto[:20000]) else f"el PDF no nombra el expediente {expediente} en sus primeras hojas"
    if _vi().mismo_titulo(re.split(r"[:?]", titulo, maxsplit=1)[0], texto[:20000]) is not True:
        palabras = _vi()._palabras(re.split(r"[:?]", titulo, maxsplit=1)[0])
        if not palabras or sum(w in _normal(texto) for w in palabras) / len(palabras) < 0.8:
            return "el PDF no trae el título de la obra en sus primeras hojas"
    # otra versión: la portada lleva otro año (una preimpresión de arXiv, una traducción anterior) y el citado no aparece;
    # un documento sin año en la portada (DCAS v1.0) no se descarta por eso
    a = str(anio or "")[:4]
    if a.isdigit() and a not in texto[:40000]:
        otros = sorted(set(re.findall(r"\b(?:19|20)\d{2}\b", texto[:1500])) - {a})
        if otros:
            return f"el PDF es de otra versión: su portada dice {', '.join(otros)} y la obra citada es de {a}"
    return ""


def _fecha_calibre(anio: str) -> str:
    dia = re.match(r"\d{4}-\d{2}-\d{2}", anio or "")
    if dia:                                             # la fecha entera de una decisión
        return f"{dia.group()} 05:00:00+00:00"
    m = re.search(r"\d{4}", anio or "")
    return f"{m.group()}-01-01 05:00:00+00:00" if m else ""


def _id_anadido(salida: str) -> str:
    m = re.search(r"(?:Added book ids?|ID de libros? a[ñn]adidos?|ids?)\s*:\s*([0-9]+)", salida, re.I)
    return m.group(1) if m else ""


def calibre_anadir(E, biblioteca: Path, p: dict, archivo: Path | None) -> str:
    """Añade el registro (con su archivo o vacío) y le pone sus metadatos en una llamada; devuelve su id."""
    c = p["calibre"]
    args = ["add", "--title", c["title"], "--authors", c["authors"], "--tags", c["tags"], "--languages", c["languages"]]
    args += ["--automerge", "ignore", str(archivo)] if archivo else ["--empty"]
    r = E.calibredb(biblioteca, *args)
    bid = _id_anadido(r.stdout + r.stderr)
    if not bid:
        raise RuntimeError(f"la orden add de Calibre no devolvió id: {(r.stdout + r.stderr).strip()[:200]}")
    # `#clasificador` del plan es el rótulo de género de la catalogación: la puerta lo lleva a su columna (§2.21)
    campos = ["--field", f"#item_type:{c['#item_type']}", *E.campos_de_tipo(c["#clasificador"])]
    if c["publisher"]:
        campos += ["--field", f"publisher:{c['publisher']}"]
    if _fecha_calibre(c["pubdate"]):
        campos += ["--field", f"pubdate:{_fecha_calibre(c['pubdate'])}"]
    if c["identifiers"]:
        campos += ["--field", f"identifiers:{c['identifiers']}"]
    sm = E.calibredb(biblioteca, "set_metadata", bid, *campos)
    if sm.returncode:
        print(f"  [WARN] set_metadata {bid}: {(sm.stdout + sm.stderr).strip()[:200]}", file=sys.stderr)
    return bid


def _pdf_de(env, bid: int) -> str:
    """`attachments:<carpeta>/<archivo>.pdf` del PDF del libro en Calibre (lo que guarda Zotero), o «»."""
    c = _ro(Path(env.CALIBRE_DB))
    try:
        fila = c.execute("select b.path, d.name from books b join data d on d.book=b.id where b.id=? and d.format='PDF'", (bid,)).fetchone()
    finally:
        c.close()
    return f"attachments:{fila[0]}/{fila[1]}.pdf" if fila else ""


MOTIVO_FLUJO = "Obra del flujo de producción de conocimiento (prompts/00 metodo/FLUJO_DE_CONOCIMIENTO.md, {hoy})"


def _ficha_catalogacion(bid: str, p: dict, origen: str, sha: str, zkey: str, hoy: str, lote: str,
                        proyecto: str = "prompts", motivo: str = "") -> tuple[str, str]:
    """La ficha de catalogación de una obra ingresada: `proyecto` es el que la cita y `motivo`, por qué entró (por omisión, el
    flujo de conocimiento, el primer lote); el nombre lleva «flujo» para prompts y el proyecto en los demás."""
    c = p["calibre"]
    a0 = (c["authors"].split(" & ")[0].split(", ")[-1] if c["authors"] else "anonimo")
    prefijo = "flujo" if proyecto == "prompts" else _slug(proyecto, 16)
    motivo = (motivo or MOTIVO_FLUJO).format(hoy=hoy)
    nombre = f"{bid}_{prefijo}-{_slug(a0, 24)}_{c['pubdate'][:4] or 'sf'}_{_slug(p['titulo'], 48)}.md"
    texto = f"""---
tipo: ficha_catalogacion
calibre_id: {bid}
zotero_key: {zkey}
clave_bibtex: {p['clave']}
proyecto: {proyecto}
verificacion:
  estado: pendiente
  metodo:
  fecha:
---

> Ficha de catalogación de «{p['titulo']}». {motivo}, ingresada por `lib/ingresar.py` (lote `{lote}`): metadatos cotejados en {'Crossref' if 'doi:' in c['identifiers'] else 'Open Library' if 'isbn:' in c['identifiers'] else 'su sede oficial'}. Confianza: **alta**.

## Origen

{f"`{origen}` · SHA-256 `{sha[:16]}…` · {p['pdf']}" if origen else "Sin archivo: la obra no tiene un PDF de acceso abierto en su sede oficial; queda el registro con sus metadatos e identificadores."}

## Zotero
| Campo | Valor |
|---|---|
| Item Type | {p['tipo_zotero']} |
| Citation Key | {p['clave']} |
| Collection | {p['zotero']['coleccion']} |
| Tags | {', '.join(p['zotero']['etiquetas'])} |

## Calibre
| Campo | Valor |
|---|---|
| Title | {c['title']} |
| Authors | {c['authors']} |
| Publisher | {c['publisher']} |
| Pubdate | {c['pubdate']} |
| Identifiers | {c['identifiers']} |
| Tags | {c['tags']} |
| #clasificador | {c['#clasificador']} |
| #item_type | {c['#item_type']} |

## Notas
- Referencia del fundamento: {p['ref'][:300]}
"""
    return nombre, texto


def aplicar(planes: list[dict], env, lote: str, hoy: str | None = None, proyecto: str = "prompts", motivo: str = "") -> list[dict]:
    """Escribe por la puerta: los PDF, Calibre, Zotero y el `#zotero_key`. Devuelve una fila por obra."""
    hoy = hoy or date.today().isoformat()
    en_registro = "flujo de conocimiento" if proyecto == "prompts" else f"citada por {proyecto}"
    E = _cargar("biblioteca_escribir", RAIZ / "lib" / "escribir.py")
    if _app_abierta(r"^calibre") or _app_abierta(r"^zotero"):
        raise SystemExit(SALIDA_PUERTA)
    sys.path.insert(0, str(RAIZ / "lib"))
    Z = _cargar("escribir_zotero", RAIZ / "lib" / "escribir_zotero.py")
    biblioteca = Path(env.BIBLIOTECA_DIR)
    # INGRESAR_DATOS: dónde van la entrada, las fichas y los registros (el repo; un temporal en el ensayo sobre copias)
    datos = Path(os.environ.get("INGRESAR_DATOS") or RAIZ)
    entrada = datos / "entrada" / lote
    hechos = []
    # 1. los PDF de acceso abierto
    archivos: dict[str, dict] = {}
    for p in planes:
        if p["accion"] in ("nueva", "calibre") and p.get("pdf"):
            destino = entrada / f"{p['clave']}.pdf"
            r = bajar(p["pdf"], destino)
            if not r.get("error"):
                fallo = es_la_obra(destino, p["titulo"], p["calibre"]["pubdate"], p.get("expediente", ""))
                if fallo:
                    destino.unlink(missing_ok=True)
                    r = {"error": fallo}
            archivos[p["clave"]] = {**r, "ruta": destino} if not r.get("error") else r
            print(f"  PDF {p['clave']}: {'✓ ' + str(r['bytes']) + ' bytes' if not r.get('error') else '✗ ' + r['error']}")
    # 2. Calibre: los registros que faltan
    ids: dict[str, str] = {}
    with E.puerta("ingresar", calibre=biblioteca):
        for p in planes:
            if p["accion"] not in ("nueva", "calibre"):
                continue
            a = archivos.get(p["clave"]) or {}
            ids[p["clave"]] = calibre_anadir(E, biblioteca, p, a.get("ruta") if not a.get("error") else None)
            print(f"  Calibre {ids[p['clave']]}: {p['titulo'][:70]}")
        # lo que ya estaba: solo la etiqueta (sumada a las suyas)
        c = _ro(Path(env.CALIBRE_DB))
        try:
            for p in planes:
                if p["accion"] in ("zotero", "enlazar") and p.get("calibre_existente"):
                    actuales = [t for (t,) in c.execute("select t.name from books_tags_link l join tags t on t.id=l.tag where l.book=?",
                                                        (p["calibre_existente"],))]
                    etiqueta = p["zotero"]["etiquetas"][0]
                    if etiqueta not in actuales:
                        E.calibredb(biblioteca, "set_metadata", str(p["calibre_existente"]), "--field", "tags:" + ", ".join(actuales + [etiqueta]))
                    ids[p["clave"]] = str(p["calibre_existente"])
        finally:
            c.close()
        E.calibredb(biblioteca, "backup_metadata")
    # 3. Zotero: los ítems que faltan, la etiqueta y la colección
    zkeys: dict[str, str] = {}
    zdb = Path(env.ZOTERO_DB)
    with E.puerta("ingresar", zotero=zdb):
        con = Z.conexion_zotero(zdb)
        try:
            cur = con.cursor()
            libreria = cur.execute("SELECT libraryID FROM libraries WHERE type='user'").fetchone()[0]
            col = Z.z_coleccion(cur, libreria, planes[0]["zotero"]["coleccion"] if planes else "Flujo de conocimiento")
            for p in planes:
                if p["accion"] == "omitir":
                    continue
                if p["accion"] in ("nueva", "zotero"):
                    item, key = Z.z_nuevo_item(cur, libreria, p["zotero"]["tipo"], p["zotero"]["campos"], p["zotero"]["creadores"])
                    pdf = _pdf_de(env, int(ids[p["clave"]])) if p["clave"] in ids else ""
                    if pdf:
                        Z.z_adjunto_enlazado(cur, libreria, item, pdf, "PDF")
                else:
                    key = p["zotero_existente"]
                    item = cur.execute("SELECT itemID FROM items WHERE key=? AND libraryID=?", (key, libreria)).fetchone()[0]
                Z.z_etiquetar(cur, item, p["zotero"]["etiquetas"])
                Z.z_en_coleccion(cur, col, item)
                zkeys[p["clave"]] = key
            con.commit()
            bien = con.execute("PRAGMA integrity_check").fetchone()[0] == "ok" and not con.execute("PRAGMA foreign_key_check").fetchall()
        finally:
            con.close()
        if not bien:
            raise RuntimeError("zotero.sqlite no pasó integrity_check o foreign_key_check: restaure el respaldo de la puerta")
    # 4. Calibre: el puente (#zotero_key)
    with E.puerta("ingresar", calibre=biblioteca):
        for p in planes:
            if p.get("clave") in ids and p.get("clave") in zkeys:
                # `#zotero_key` es una columna de texto largo: `set_metadata --field` no la admite, `set_custom` sí
                r = E.calibredb(biblioteca, "set_custom", "zotero_key", ids[p["clave"]], zkeys[p["clave"]])
                if r.returncode:
                    print(f"  [WARN] #zotero_key {ids[p['clave']]}: {(r.stdout + r.stderr).strip()[:200]}", file=sys.stderr)
        E.calibredb(biblioteca, "backup_metadata")
    # 5. las fichas y los registros
    fichas = datos / "catalogacion" / "fichas"
    fichas.mkdir(parents=True, exist_ok=True)
    filas_cat, filas_led = [], []
    for p in planes:
        if p["accion"] == "omitir":
            hechos.append({"ref": p["ref"], "accion": "omitir"})
            continue
        bid = ids.get(p["clave"], "")
        a = archivos.get(p["clave"]) or {}
        # El respaldo de un origen que no cae bajo la carpeta de datos NO es la ruta absoluta: es `rutas.a_texto`,
        # la única función del ecosistema para las rutas de un ledger (F5, RQ-SEC-01), que la deja relativa a
        # DOCS_ROOT. Escribirla absoluta mete la carpeta de inicio del usuario en un repo público y pone en rojo
        # `tests/fuentes/test_privacidad_rutas.py`; pasó con la fila 11322 y antes con otras cuatro, que se
        # corrigieron a mano sin tocar al escritor que las producía (2026-12-03).
        origen = (str(Path(a["ruta"]).relative_to(datos.parent)) if Path(a["ruta"]).is_relative_to(datos.parent)
                  else _cargar("biblioteca_rutas", RAIZ / "lib" / "rutas.py").a_texto(a["ruta"])) if a.get("ruta") else ""
        if p["accion"] in ("nueva", "calibre") and bid:
            nombre, texto = _ficha_catalogacion(bid, p, origen, a.get("sha256", ""), zkeys.get(p["clave"], ""), hoy, lote, proyecto, motivo)
            (fichas / nombre).write_text(texto, encoding="utf-8")
            c = p["calibre"]
            filas_cat.append([bid, c["authors"], c["title"], p["tipo_zotero"], c["#clasificador"], c["publisher"], c["pubdate"], c["identifiers"],
                              {"eng": "English", "spa": "Spanish"}.get(c["languages"], c["languages"]), c["tags"], "alta",
                              f"ingresar {hoy} ({lote}); {en_registro}; " + ("PDF de acceso abierto de " + p["pdf"] if origen else "sin archivo: registro con sus identificadores")])
            if origen:
                filas_led.append([hoy, a["sha256"], origen, c["title"], c["authors"], p["tipo_zotero"], c["#clasificador"], c["pubdate"],
                                  c["publisher"], c["tags"], bid, "", zkeys.get(p["clave"], ""), "catalogado"])
        hechos.append({"ref": p["ref"], "titulo": p["titulo"], "accion": p["accion"], "calibre_id": int(bid) if bid else None,
                       "zotero_key": zkeys.get(p["clave"], ""), "clave": p["clave"], "pdf": bool(origen),
                       "pdf_error": a.get("error", "") if p.get("pdf") else ""})
    if filas_cat:
        with open(datos / "catalogacion" / "resumen_catalogacion.tsv", "a", encoding="utf-8", newline="") as fh:
            csv.writer(fh, delimiter="\t", lineterminator="\n").writerows(filas_cat)
    if filas_led:
        (datos / "ingesta").mkdir(parents=True, exist_ok=True)
        with open(datos / "ingesta" / "ingesta.tsv", "a", encoding="utf-8", newline="") as fh:
            csv.writer(fh, delimiter="\t", lineterminator="\n").writerows(filas_led)
    return hechos


# ------------------------------------------------------------------ adjuntar: el PDF que faltaba a un libro que ya entró
def plan_adjuntar(lista: list[dict], env) -> list[dict]:
    """SOLO LEE (`mode=ro`): para cada `{calibre_id, url, sede, ocr}` dice qué haría. `adjuntar`: el libro existe, no tiene
    PDF y su ítem de Zotero (por `#zotero_key`) no tiene adjunto PDF; `calibre`: solo el formato (sin clave o sin ítem, o el
    ítem ya tiene un PDF); `omitir`, con su motivo (no existe el libro, ya tiene PDF, falta la URL)."""
    c = _ro(Path(env.CALIBRE_DB))
    try:
        sys.path.insert(0, str(RAIZ / "lib"))
        indice = _cargar("biblioteca_indice", RAIZ / "lib" / "indice.py")
        zkeys = indice._columna(c, "zotero_key")
        libros = {b: {"titulo": t, "pubdate": d or "", "path": pa} for b, t, d, pa in c.execute("select id, title, pubdate, path from books")}
        con_pdf = {b for (b,) in c.execute("select book from data where format='PDF'")}
    finally:
        c.close()
    z = _ro(Path(env.ZOTERO_DB))
    try:
        items = {k: i for i, k in z.execute("select itemID, key from items")}
        con_adjunto = {pa for (pa,) in z.execute("select parentItemID from itemAttachments where parentItemID is not null "
                                                 "and contentType='application/pdf'")}
    finally:
        z.close()
    salida = []
    for e in lista:
        bid = int(e.get("calibre_id") or 0)
        p = {"calibre_id": bid, "url": e.get("url") or "", "archivo": e.get("archivo") or "", "sede": e.get("sede") or "",
             "ocr": e.get("ocr") or "",
             "sin_control_de_anio": e.get("sin_control_de_anio") or "",
             "titulo": (libros.get(bid) or {}).get("titulo", ""), "anio": str((libros.get(bid) or {}).get("pubdate", ""))[:4],
             "zotero_key": zkeys.get(bid, ""), "accion": "adjuntar", "motivo": ""}
        if bid not in libros:
            p.update(accion="omitir", motivo="no hay libro con ese id en Calibre")
        elif bid in con_pdf:
            p.update(accion="omitir", motivo="el libro ya tiene un PDF")
        elif not p["url"] and not p["archivo"]:
            p.update(accion="omitir", motivo="falta la URL de la sede (o el archivo ya bajado)")
        elif p["archivo"] and not Path(p["archivo"]).expanduser().is_file():
            p.update(accion="omitir", motivo=f"no existe el archivo {p['archivo']}")
        elif not p["zotero_key"] or p["zotero_key"] not in items:
            p.update(accion="calibre", motivo="sin ítem de Zotero (#zotero_key vacía o ausente): solo el formato en Calibre")
        elif items[p["zotero_key"]] in con_adjunto:
            p.update(accion="calibre", motivo="el ítem de Zotero ya tiene un adjunto PDF: no se duplica")
        salida.append(p)
    return salida


def _copiar_pdf(origen: Path, destino: Path) -> dict:
    """El PDF que el autor bajó con el navegador (la sede no deja a un programa): las mismas reglas que `bajar`."""
    datos = origen.read_bytes()
    if len(datos) > MAX_PDF:
        return {"error": "más de 80 MB"}
    if not datos.startswith(b"%PDF"):
        return {"error": "no es un PDF"}
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(datos)
    return {"sha256": hashlib.sha256(datos).hexdigest(), "bytes": len(datos)}


def _ocr(pdf: Path, idioma: str) -> str:
    """El PDF escaneado con su capa de texto (`ocrmypdf -l <idioma>`, como los del Congreso): «» si salió, o el error."""
    import subprocess
    salida = pdf.with_suffix(".ocr.pdf")
    r = subprocess.run(["ocrmypdf", "-q", "-l", idioma, "--skip-text", str(pdf), str(salida)], capture_output=True, text=True, timeout=1800)
    if r.returncode or not salida.is_file():
        salida.unlink(missing_ok=True)
        return f"ocrmypdf salió {r.returncode}: {(r.stderr or '').strip()[:160]}"
    salida.replace(pdf)
    return ""


def _anotar_ficha(fichas: Path, bid: int, linea: str) -> str:
    """Cambia en la ficha de catalogación de `bid` el «Sin archivo: …» de su §Origen por la línea del PDF. Devuelve la ficha."""
    for f in sorted(fichas.glob(f"{bid}_*.md")):
        texto = f.read_text(encoding="utf-8")
        nuevo = re.sub(r"^Sin archivo:.*$", lambda _m: linea, texto, count=1, flags=re.M)
        if nuevo == texto:
            nuevo = texto.rstrip("\n") + f"\n- {linea}\n"
        f.write_text(nuevo, encoding="utf-8")
        return f.name
    return ""


def aplicar_adjuntar(planes: list[dict], env, lote: str, hoy: str | None = None) -> list[dict]:
    """Escribe por la puerta: baja cada PDF, lo comprueba, lo añade como formato y crea su adjunto enlazado en Zotero."""
    hoy = hoy or date.today().isoformat()
    E = _cargar("biblioteca_escribir", RAIZ / "lib" / "escribir.py")
    if _app_abierta(r"^calibre") or _app_abierta(r"^zotero"):
        raise SystemExit(SALIDA_PUERTA)
    sys.path.insert(0, str(RAIZ / "lib"))
    Z = _cargar("escribir_zotero", RAIZ / "lib" / "escribir_zotero.py")
    biblioteca = Path(env.BIBLIOTECA_DIR)
    datos = Path(os.environ.get("INGRESAR_DATOS") or RAIZ)
    entrada = datos / "entrada" / lote
    hechos: list[dict] = []
    listos = []
    # 1. bajar, OCR si se pide, y comprobar que sea la obra
    for p in planes:
        if p["accion"] == "omitir":
            hechos.append({**p, "pdf": False})
            continue
        destino = entrada / f"{p['calibre_id']}.pdf"
        r = bajar(p["url"], destino) if not p.get("archivo") else _copiar_pdf(Path(p["archivo"]).expanduser(), destino)
        if not r.get("error") and p.get("ocr"):
            err = _ocr(destino, p["ocr"])
            r = {"error": err} if err else {**r, "sha256": hashlib.sha256(destino.read_bytes()).hexdigest(), "bytes": destino.stat().st_size}
        if not r.get("error"):
            # el control del año se omite solo con su motivo declarado (un escaneado cuya portada no lleva el año)
            fallo = es_la_obra(destino, p["titulo"], "" if p.get("sin_control_de_anio") else p["anio"])
            if fallo:
                r = {"error": fallo}
        if r.get("error"):
            destino.unlink(missing_ok=True)
            hechos.append({**p, "pdf": False, "pdf_error": r["error"]})
            print(f"  PDF {p['calibre_id']}: ✗ {r['error']}")
            continue
        listos.append({**p, "ruta": destino, "sha256": r["sha256"], "bytes": r["bytes"]})
        print(f"  PDF {p['calibre_id']}: ✓ {r['bytes']} bytes")
    if not listos:
        return hechos
    # 2. Calibre: el formato (sin reemplazar uno que ya estuviera)
    with E.puerta("ingresar", calibre=biblioteca):
        for p in listos:
            out = E.calibredb(biblioteca, "add_format", "--dont-replace", str(p["calibre_id"]), str(p["ruta"]))
            p["formato"] = not out.returncode
            if out.returncode:
                p["pdf_error"] = f"add_format: {(out.stdout + out.stderr).strip()[:200]}"
                print(f"  Calibre {p['calibre_id']}: ✗ {p['pdf_error']}", file=sys.stderr)
        E.calibredb(biblioteca, "backup_metadata")
    # 3. Zotero: el adjunto enlazado al archivo de Calibre
    con_item = [p for p in listos if p.get("formato") and p["accion"] == "adjuntar"]
    if con_item:
        zdb = Path(env.ZOTERO_DB)
        with E.puerta("ingresar", zotero=zdb):
            con = Z.conexion_zotero(zdb)
            try:
                cur = con.cursor()
                libreria = cur.execute("SELECT libraryID FROM libraries WHERE type='user'").fetchone()[0]
                for p in con_item:
                    ruta = _pdf_de(env, p["calibre_id"])
                    item = cur.execute("SELECT itemID FROM items WHERE key=? AND libraryID=?", (p["zotero_key"], libreria)).fetchone()
                    if ruta and item:
                        Z.z_adjunto_enlazado(cur, libreria, item[0], ruta, "PDF")
                        p["adjunto"] = ruta
                con.commit()
                bien = con.execute("PRAGMA integrity_check").fetchone()[0] == "ok" and not con.execute("PRAGMA foreign_key_check").fetchall()
            finally:
                con.close()
            if not bien:
                raise RuntimeError("zotero.sqlite no pasó integrity_check o foreign_key_check: restaure el respaldo de la puerta")
    # 4. la ficha de catalogación y el ledger
    fichas = datos / "catalogacion" / "fichas"
    filas = []
    c = _ro(Path(env.CALIBRE_DB))
    try:
        for p in listos:
            if not p.get("formato"):
                hechos.append({k: v for k, v in p.items() if k != "ruta"} | {"pdf": False})
                continue
            origen = str(p["ruta"].relative_to(datos.parent)) if p["ruta"].is_relative_to(datos.parent) else str(p["ruta"])
            p["ficha"] = _anotar_ficha(fichas, p["calibre_id"], f"`{origen}` · SHA-256 `{p['sha256'][:16]}…` · "
                                       f"{p['url'] or 'bajado con el navegador de ' + (p['sede'] or 'su sede')}"
                                       f" (añadido el {hoy} por `lib/ingresar.py adjuntar`{', con OCR' if p.get('ocr') else ''}"
                                       f"{'; sin control del año: ' + p['sin_control_de_anio'] if p.get('sin_control_de_anio') else ''})")
            t, a, d, pu = c.execute("select b.title, (select group_concat(replace(name, '|', ','), ' & ') from authors x join books_authors_link l "
                                    "on l.author=x.id where l.book=b.id), b.pubdate, (select name from publishers x join "
                                    "books_publishers_link l on l.publisher=x.id where l.book=b.id) from books b where b.id=?",
                                    (p["calibre_id"],)).fetchone()
            filas.append([hoy, p["sha256"], origen, t, a or "", "", "", str(d or "")[:10], pu or "", "", str(p["calibre_id"]), "",
                          p["zotero_key"], "catalogado"])
            hechos.append({k: v for k, v in p.items() if k != "ruta"} | {"pdf": True, "origen": origen})
    finally:
        c.close()
    if filas:
        (datos / "ingesta").mkdir(parents=True, exist_ok=True)
        with open(datos / "ingesta" / "ingesta.tsv", "a", encoding="utf-8", newline="") as fh:
            csv.writer(fh, delimiter="\t", lineterminator="\n").writerows(filas)
    return hechos


# ------------------------------------------------------------------ fundir un duplicado (2026-12-23)
RAICES_DE_USO = ("escritura", "docencia", "datafw", "prompts", "radio", "divulgacion", "yachay", "simuladores", "web")
PODA = {".git", "node_modules", "_site", "_freeze", ".quarto", ".venv", "__pycache__", "biblioteca", "site_libs"}


def usos_de(bid: int, raiz: Path, raices=RAICES_DE_USO) -> list[str]:
    """Los manifiestos (`fuentes.yml`) que citan ese libro por su id, relativos a `raiz`. SOLO LEE."""
    patron, hallados = re.compile(rf"^\s*-?\s*calibre_id:\s*['\"]?{int(bid)}['\"]?\s*$", re.M), []
    for nombre in raices:
        for carpeta, subs, archivos in os.walk(raiz / nombre):
            subs[:] = [s for s in subs if s not in PODA]
            if "fuentes.yml" in archivos:
                ruta = Path(carpeta) / "fuentes.yml"
                try:
                    if patron.search(ruta.read_text(encoding="utf-8", errors="replace")):
                        hallados.append(str(ruta.relative_to(raiz)))
                except OSError:
                    pass
    return sorted(hallados)


def decidir_fusion(par: dict, libros: dict, zotero: dict, usos: list[str]) -> dict:
    """Qué se hace con un par `{conservar, retirar}` (pura). `libros`: id → {titulo, sha256, zotero_key}; `zotero`: clave →
    {adjuntos, notas, anotaciones}. Se funde solo si los dos libros existen, traen el MISMO archivo (su SHA-256, o
    `archivo_distinto` con su motivo), nada cita al que sale y su ítem de Zotero no guarda notas ni anotaciones. El que
    queda conserva su ítem de Zotero (`zotero_key` del par o su `#zotero_key`); si no tiene, hereda el del que sale."""
    c, r = int(par.get("conservar") or 0), int(par.get("retirar") or 0)
    lc, lr = libros.get(c), libros.get(r)
    p = {"conservar": c, "retirar": r, "accion": "fundir", "motivo": "", "titulo": (lc or {}).get("titulo", ""),
         "titulo_retirado": (lr or {}).get("titulo", ""), "zotero_conservar": "", "zotero_retirar": (lr or {}).get("zotero_key", ""),
         "hereda_zotero": False, "usos": usos}
    def omitir(motivo: str) -> dict:
        return {**p, "accion": "omitir", "motivo": motivo}
    if not c or not r or c == r:
        return omitir("el par pide dos ids distintos: conservar y retirar")
    if lc is None or lr is None:
        return omitir(f"no hay libro {c if lc is None else r} en Calibre")
    if lc.get("sha256") != lr.get("sha256") and not par.get("archivo_distinto"):
        return omitir("los dos libros no traen el mismo archivo (SHA-256 distinto): declare `archivo_distinto` con su motivo")
    if usos:
        return omitir("lo cita " + ", ".join(usos[:3]) + (f" y {len(usos) - 3} más" if len(usos) > 3 else "") + ": cambie la cita antes de retirarlo")
    zr = zotero.get(p["zotero_retirar"]) if p["zotero_retirar"] else None
    if zr and (zr.get("notas") or zr.get("anotaciones")):
        return omitir("el ítem de Zotero del que sale tiene notas o anotaciones: páselas antes al que queda")
    zc = par.get("zotero_key") or lc.get("zotero_key") or ""
    if zc and zc not in zotero:
        return omitir(f"no hay ítem {zc} en Zotero para el libro que queda")
    if zc and zc == p["zotero_retirar"]:
        zr = None                                     # comparten ítem: en Zotero no hay nada que retirar
        p["zotero_retirar"] = ""
    if not zc and zr:
        return {**p, "zotero_conservar": p["zotero_retirar"], "hereda_zotero": True}
    return {**p, "zotero_conservar": zc}


def _sha_de(ruta: str) -> str:
    try:
        return hashlib.sha256(Path(ruta).read_bytes()).hexdigest() if ruta else ""
    except OSError:
        return ""


def plan_fundir(lista: list[dict], env) -> list[dict]:
    """SOLO LEE (`mode=ro`): por cada par `{conservar, retirar[, zotero_key, archivo_distinto]}`, lo que haría `fundir`."""
    indice = _cargar("biblioteca_indice", RAIZ / "lib" / "indice.py")
    ids = {int(e.get(k) or 0) for e in lista for k in ("conservar", "retirar")} - {0}
    c = _ro(Path(env.CALIBRE_DB))
    try:
        zkeys = indice._columna(c, "zotero_key")
        titulos = {b: t for b, t in c.execute("select id, title from books") if b in ids}
    finally:
        c.close()
    libros = {b: {"titulo": t, "sha256": _sha_de(_pdf_de(env, b)), "zotero_key": zkeys.get(b, "")} for b, t in titulos.items()}
    claves = {e.get("zotero_key") for e in lista} | {l["zotero_key"] for l in libros.values()}
    z = _ro(Path(env.ZOTERO_DB))
    try:
        zotero = {}
        for clave in claves - {None, ""}:
            fila = z.execute("select itemID from items where key=?", (clave,)).fetchone()
            if fila:
                hijos = [h for (h,) in z.execute("select itemID from itemAttachments where parentItemID=?", (fila[0],))]
                marcas = ",".join("?" * len(hijos)) or "null"
                zotero[clave] = {"adjuntos": len(hijos),
                                 "notas": z.execute("select count(*) from itemNotes where parentItemID=?", (fila[0],)).fetchone()[0],
                                 "anotaciones": z.execute(f"select count(*) from itemAnnotations where parentItemID in ({marcas})", hijos).fetchone()[0]}
    finally:
        z.close()
    raiz = Path(os.environ.get("DOCS_ROOT") or RAIZ.parent)
    return [decidir_fusion(e, libros, zotero, usos_de(int(e.get("retirar") or 0), raiz) if int(e.get("retirar") or 0) in libros else [])
            for e in lista]


def _registros_fundidos(datos: Path, p: dict, hoy: str) -> dict:
    """La ficha de catalogación y las filas de los registros del libro que sale pasan al que queda (o se quitan si este ya
    tenía las suyas). Devuelve qué tocó."""
    c, r, hecho = str(p["conservar"]), str(p["retirar"]), {"ficha": "", "resumen": 0, "ingesta": 0}
    fichas = datos / "catalogacion" / "fichas"
    propia = sorted(fichas.glob(f"{c}_*.md")) if fichas.is_dir() else []
    for vieja in (sorted(fichas.glob(f"{r}_*.md")) if fichas.is_dir() else []):
        if propia:
            vieja.unlink()
            continue
        texto = re.sub(rf"(?<!\d){r}(?!\d)", c, vieja.read_text(encoding="utf-8"))
        if p["zotero_retirar"] and p["zotero_conservar"]:
            texto = texto.replace(p["zotero_retirar"], p["zotero_conservar"])
        nueva = fichas / (c + vieja.name[len(r):])
        nueva.write_text(texto, encoding="utf-8")
        vieja.unlink()
        propia = [nueva]
        hecho["ficha"] = _anotar_ficha(fichas, int(c), f"fundido el {hoy} con el registro {r}, su duplicado (el mismo archivo); queda este")
    for nombre, col_id, col_z, clave in (("catalogacion/resumen_catalogacion.tsv", 0, None, "resumen"), ("ingesta/ingesta.tsv", 10, 12, "ingesta")):
        ruta = datos / nombre
        if not ruta.is_file():
            continue
        with open(ruta, encoding="utf-8", newline="") as fh:
            filas = list(csv.reader(fh, delimiter="\t"))
        ya = any(len(f) > col_id and f[col_id] == c for f in filas[1:])
        salida = []
        for f in filas:
            if len(f) > col_id and f[col_id] == r and f is not filas[0]:
                hecho[clave] += 1
                if ya:
                    continue
                f = list(f)
                f[col_id] = c
                if col_z is not None and len(f) > col_z and p["zotero_conservar"]:
                    f[col_z] = p["zotero_conservar"]
                if col_z is None:
                    f[-1] = f[-1] + f"; fundido con {r}, su duplicado ({hoy})"
            salida.append(f)
        if hecho[clave]:
            with open(ruta, "w", encoding="utf-8", newline="") as fh:
                csv.writer(fh, delimiter="\t", lineterminator="\n").writerows(salida)
    return hecho


def aplicar_fundir(planes: list[dict], env, hoy: str | None = None) -> list[dict]:
    """Escribe por la puerta: `#zotero_key` del libro que queda y la baja del duplicado en Calibre (`remove --permanent`,
    con el respaldo verificado de la puerta), la baja de su ítem de Zotero con sus adjuntos (o su herencia) y el paso de
    su ficha y de sus filas de registro. Un par que no se pudo retirar en Calibre no toca Zotero ni los registros."""
    hoy = hoy or date.today().isoformat()
    E = _cargar("biblioteca_escribir", RAIZ / "lib" / "escribir.py")
    if _app_abierta(r"^calibre") or _app_abierta(r"^zotero"):
        raise SystemExit(SALIDA_PUERTA)
    sys.path.insert(0, str(RAIZ / "lib"))
    Z = _cargar("escribir_zotero", RAIZ / "lib" / "escribir_zotero.py")
    biblioteca, datos = Path(env.BIBLIOTECA_DIR), Path(os.environ.get("INGRESAR_DATOS") or RAIZ)
    vivos = [p for p in planes if p["accion"] == "fundir"]
    hechos = [{**p, "hecho": False} for p in planes if p["accion"] != "fundir"]
    if not vivos:
        return hechos
    with E.puerta("ingresar", calibre=biblioteca):
        for p in vivos:
            if p["zotero_conservar"]:
                r = E.calibredb(biblioteca, "set_custom", "zotero_key", str(p["conservar"]), p["zotero_conservar"])
                if r.returncode:
                    p["error"] = f"#zotero_key: {(r.stdout + r.stderr).strip()[:200]}"
                    continue
            r = E.calibredb(biblioteca, "remove", "--permanent", str(p["retirar"]))
            if r.returncode:
                p["error"] = f"remove: {(r.stdout + r.stderr).strip()[:200]}"
        E.calibredb(biblioteca, "backup_metadata")
    zdb = Path(env.ZOTERO_DB)
    with E.puerta("ingresar", zotero=zdb):
        con = Z.conexion_zotero(zdb)
        try:
            cur = con.cursor()
            libreria = cur.execute("SELECT libraryID FROM libraries WHERE type='user'").fetchone()[0]
            for p in vivos:
                if p.get("error"):
                    continue
                pdf = _pdf_de(env, p["conservar"])
                fila = cur.execute("SELECT itemID FROM items WHERE key=?", (p["zotero_conservar"],)).fetchone() if p["zotero_conservar"] else None
                if p["hereda_zotero"] and fila:
                    for (adj,) in cur.execute("SELECT itemID FROM itemAttachments WHERE parentItemID=? AND contentType='application/pdf'", (fila[0],)).fetchall():
                        if pdf:
                            Z.z_set_attachment_path(cur, adj, pdf)
                    continue
                viejo = cur.execute("SELECT itemID FROM items WHERE key=?", (p["zotero_retirar"],)).fetchone() if p["zotero_retirar"] else None
                if viejo:
                    for (adj,) in cur.execute("SELECT itemID FROM itemAttachments WHERE parentItemID=?", (viejo[0],)).fetchall():
                        Z.z_borrar_item(cur, adj)
                    Z.z_borrar_item(cur, viejo[0])
                if fila and pdf and not cur.execute("SELECT 1 FROM itemAttachments WHERE parentItemID=? AND contentType='application/pdf'", (fila[0],)).fetchone():
                    Z.z_adjunto_enlazado(cur, libreria, fila[0], pdf, "PDF")
            con.commit()
            bien = con.execute("PRAGMA integrity_check").fetchone()[0] == "ok" and not con.execute("PRAGMA foreign_key_check").fetchall()
        finally:
            con.close()
        if not bien:
            raise RuntimeError("zotero.sqlite no pasó integrity_check o foreign_key_check: restaure el respaldo de la puerta")
    for p in vivos:
        hechos.append({**p, "hecho": not p.get("error"), "registros": {} if p.get("error") else _registros_fundidos(datos, p, hoy)})
    return hechos


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="orden", required=True)
    for n in ("plan", "aplicar"):
        s = sub.add_parser(n)
        s.add_argument("obras")
        s.add_argument("--etiqueta", default="flujo-de-conocimiento")
        s.add_argument("--coleccion", default="Flujo de conocimiento")
        s.add_argument("--json", action="store_true")
        s.add_argument("--salida", default="")
        if n == "aplicar":
            s.add_argument("--lote", required=True)
            s.add_argument("--proyecto", default="prompts", help="el que cita las obras (va a la ficha de catalogación)")
            s.add_argument("--motivo", default="", help="por qué entran, para la ficha (por omisión, el flujo de conocimiento)")
    s = sub.add_parser("adjuntar", help="el PDF que faltaba a libros que ya entraron (simula; --aplicar escribe)")
    s.add_argument("lista")
    s.add_argument("--aplicar", action="store_true")
    s.add_argument("--lote", default="")
    s.add_argument("--json", action="store_true")
    s.add_argument("--salida", default="")
    s = sub.add_parser("fundir", help="un libro repetido: queda uno con todo y el otro sale (simula; --aplicar escribe)")
    s.add_argument("lista")
    s.add_argument("--aplicar", action="store_true")
    s.add_argument("--json", action="store_true")
    s.add_argument("--salida", default="")
    a = ap.parse_args(argv)
    env = _env()
    if a.orden == "fundir":
        planes = plan_fundir(json.loads(Path(a.lista).read_text(encoding="utf-8")), env)
        if not a.aplicar:
            for p in planes:
                print(f"  {p['accion']:7} queda {p['conservar']} · sale {p['retirar']} · {p['titulo'][:50]}"
                      + (f" · {p['motivo']}" if p["motivo"] else f" · Zotero queda {p['zotero_conservar'] or 'ninguno'}"
                         + (" (heredado)" if p["hereda_zotero"] else f", sale {p['zotero_retirar'] or 'ninguno'}")))
            print("[simulación] " + " · ".join(f"{k} {sum(1 for p in planes if p['accion'] == k)}" for k in ("fundir", "omitir"))
                  + ("\n  Calibre o Zotero abiertos: --aplicar saldría 75" if _app_abierta(r"^calibre") or _app_abierta(r"^zotero") else "")
                  + "\n  Nada se escribió. Para hacerlo: la misma orden con --aplicar.")
            if a.salida:
                Path(a.salida).write_text(json.dumps(planes, ensure_ascii=False, indent=1), encoding="utf-8")
            return 0
        try:
            hechos = aplicar_fundir(planes, env)
        except SystemExit as e:
            if e.code == SALIDA_PUERTA:
                print("[puerta] Calibre o Zotero abiertos: no se escribió nada; reintente con los dos cerrados (75)", file=sys.stderr)
                return SALIDA_PUERTA
            raise
        if a.salida:
            Path(a.salida).write_text(json.dumps(hechos, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
        for h in hechos:
            if h.get("error"):
                print(f"  [ERROR] {h['retirar']}: {h['error']}", file=sys.stderr)
        print(json.dumps(hechos, ensure_ascii=False, default=str) if a.json else
              f"✓ {sum(1 for h in hechos if h.get('hecho'))} fundidos · {sum(1 for h in hechos if h.get('error'))} con error · "
              f"{sum(1 for h in hechos if h['accion'] == 'omitir')} omitidos")
        return 1 if any(h.get("error") for h in hechos) else 0
    if a.orden == "adjuntar":
        planes = plan_adjuntar(json.loads(Path(a.lista).read_text(encoding="utf-8")), env)
        if not a.aplicar:
            for p in planes:
                print(f"  {p['accion']:8} {p['calibre_id']} {p['titulo'][:60]}" + (f" · {p['motivo']}" if p["motivo"] else f" ← {p['archivo'] or p['sede'] or p['url']}"))
            print("[simulación] " + " · ".join(f"{k} {sum(1 for p in planes if p['accion'] == k)}" for k in ("adjuntar", "calibre", "omitir"))
                  + ("\n  Calibre o Zotero abiertos: --aplicar saldría 75" if _app_abierta(r"^calibre") or _app_abierta(r"^zotero") else "")
                  + "\n  Nada se escribió. Para hacerlo: la misma orden con --aplicar --lote <nombre>.")
            if a.salida:
                Path(a.salida).write_text(json.dumps(planes, ensure_ascii=False, indent=1), encoding="utf-8")
            return 0
        if not a.lote:
            ap.error("adjuntar --aplicar pide --lote")
        try:
            hechos = aplicar_adjuntar(planes, env, a.lote)
        except SystemExit as e:
            if e.code == SALIDA_PUERTA:
                print("[puerta] Calibre o Zotero abiertos: no se escribió nada; reintente con los dos cerrados (75)", file=sys.stderr)
                return SALIDA_PUERTA
            raise
        if a.salida:
            Path(a.salida).write_text(json.dumps(hechos, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
        print(json.dumps(hechos, ensure_ascii=False, default=str) if a.json else
              f"✓ {sum(1 for h in hechos if h.get('pdf'))} PDF añadidos · {sum(1 for h in hechos if h.get('adjunto'))} adjuntos en Zotero · "
              f"{sum(1 for h in hechos if not h.get('pdf'))} sin archivo")
        return 0
    obras = json.loads(Path(a.obras).read_text(encoding="utf-8"))
    ex = existentes(env)
    planes = plan(obras, ex, _esquema_zotero(Path(env.ZOTERO_DB)), a.etiqueta, a.coleccion)
    if a.orden == "plan":
        r = {"resumen": resumen(planes), "obras": planes, "calibre_abierto": _app_abierta(r"^calibre"),
             "zotero_abierto": _app_abierta(r"^zotero")}
        if a.salida:
            Path(a.salida).write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
        print(json.dumps(r, ensure_ascii=False) if a.json else
              f"[simulación] {len(planes)} obras · " + " · ".join(f"{k} {n}" for k, n in r["resumen"].items())
              + ("\n  Calibre abierto: aplicar saldría 75" if r["calibre_abierto"] else "") + ("\n  Zotero abierto: aplicar saldría 75" if r["zotero_abierto"] else ""))
        return 0
    try:
        hechos = aplicar(planes, env, a.lote, proyecto=a.proyecto, motivo=a.motivo)
    except SystemExit as e:
        if e.code == SALIDA_PUERTA:
            print("[puerta] Calibre o Zotero abiertos: no se escribió nada; reintente con los dos cerrados (75)", file=sys.stderr)
            return SALIDA_PUERTA
        raise
    if a.salida:
        Path(a.salida).write_text(json.dumps(hechos, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(hechos, ensure_ascii=False) if a.json else f"✓ {len(hechos)} obras · " + " · ".join(
        f"{k} {sum(1 for h in hechos if h['accion'] == k)}" for k in ("nueva", "calibre", "zotero", "enlazar", "omitir")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
