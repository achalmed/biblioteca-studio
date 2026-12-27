"""migraciones/pasos/m3.py — M3: lo que falta en Calibre y una fuente local ya tiene (`docs/decisiones.md` §2.24).

Solo rellena vacíos: nunca cambia un valor que el libro ya tiene, y no sale a la red. Cada valor lleva su fuente:
  zotero   el ítem del libro (`#zotero_key`) ya lo tiene: editorial, fecha, DOI, ISBN, resumen, páginas y, si el libro
           no tiene ninguna etiqueta, las etiquetas manuales del ítem que están vigentes en el vocabulario;
  archivo  el número de páginas del PDF (`pdfinfo`);
  texto    el ISBN de un libro o el DOI de un artículo, leídos de las primeras páginas del PDF, solo cuando el texto
           los rotula («ISBN», «doi:») y hay uno solo y válido; con varios distintos no se elige: se revisa a mano;
  titulo   la clave `norma:` de una ley, sentencia o proyecto, deducida de su título (`core/py-common/biblioteca.py`).
Zotero recibe lo que le falte por el sincronizador de cada madrugada (Calibre rellena en Zotero lo vacío): no hace falta
un paso propio. Lo que ninguna fuente local tiene (resúmenes, materias, fechas) queda para el cotejo con fuentes
abiertas, que sale a la red y se aprueba aparte. No mueve carpetas ni toca título o autor."""
import importlib.util
from datetime import date
import json
import os
import re
import sqlite3
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

AQUI = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AQUI))
import higiene as H  # noqa: E402

sys.path.insert(0, str(AQUI.parents[1] / "core"))
import env  # noqa: E402  (core/env.py: BIBLIOTECA_DIR, ZOTERO_DB)

_s = importlib.util.spec_from_file_location("biblioteca_m3", Path(env.__file__).resolve().parent / "py-common" / "biblioteca.py")
bib = importlib.util.module_from_spec(_s)
_s.loader.exec_module(bib)

MUEVE_CARPETAS = False
CLAVE = re.compile(r"\b[A-Z0-9]{8}\b")
EDITORIAL = ("publisher", "institution", "university")
# solo la norma misma: una sentencia o un proyecto de ley citan una ley en su título, y esa clave no es la suya
ES_NORMA = re.compile(r"^(Ley( Org[aá]nica)? N\.° \d|Decreto (Supremo|Legislativo|Ley|de Urgencia) N\.° \d|Resoluci[oó]n Legislativa N\.° \d)")
ISBN_TEXTO = re.compile(r"ISBN(?:[- ]?1[03])?\s*[:.]?\s*((?:97[89][- ]?)?(?:\d[- ]?){9}[\dXx])", re.I)
DOI_TEXTO = re.compile(r"(?:doi\s*[:=]\s*|doi\.org/)\s*(10\.\d{4,9}/[^\s\"<>,;]+)", re.I)
CACHE = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "migraciones" / "m3-archivos.json"
ESTRELLAS = re.compile(r"^[⭐★]+$")


def _columna(c, etiqueta, enlazada=True):
    i = c.execute("select id from custom_columns where label = ?", (etiqueta,)).fetchone()[0]
    t = f"custom_column_{i}"
    if enlazada:
        return dict(c.execute(f"select l.book, v.value from books_{t}_link l join {t} v on v.id = l.value"))
    return dict(c.execute(f"select book, value from {t}"))


def _zotero() -> dict[str, dict]:
    """{clave: {campo: valor, "etiquetas": [manuales]}} de los ítems vivos; la base real, en solo lectura e inmutable."""
    ruta = Path(env.ZOTERO_DB)
    if not ruta.exists():
        return {}
    z = sqlite3.connect(f"file:{ruta}?mode=ro&immutable=1", uri=True)
    try:
        items = {i: {"key": k, "etiquetas": []} for i, k in z.execute("select itemID, key from items where itemID not in (select itemID from deletedItems)")}
        campos = (*EDITORIAL, "date", "DOI", "ISBN", "abstractNote", "numPages")
        for i, f, v in z.execute(f"select d.itemID, f.fieldName, v.value from itemData d join fields f on f.fieldID = d.fieldID "
                                 f"join itemDataValues v on v.valueID = d.valueID where f.fieldName in ({','.join('?' * len(campos))})", campos):
            if i in items:
                items[i][f] = v
        for i, n in z.execute("select it.itemID, t.name from itemTags it join tags t on t.tagID = it.tagID where it.type = 0"):
            if i in items:
                items[i]["etiquetas"].append(n)
    finally:
        z.close()
    return {d["key"]: d for d in items.values()}


def _fecha_zotero(v: str) -> str | None:
    """«2019-05-00 May 2019» → la fecha ISO que guarda Calibre; sin año, None."""
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", v or "")
    if not m or not 1400 <= int(m.group(1)) <= date.today().year + 1:
        return None   # «0101-01-01» es la fecha vacía de Calibre, que alguna vez se publicó a Zotero: no es una fecha
    a, mes, dia = m.group(1), max(m.group(2), "01"), max(m.group(3), "01")
    return f"{a}-{mes}-{dia}T00:00:00+00:00"


def _leer_pdf(tarea):
    """(páginas | None, texto de las primeras páginas) de un PDF; nunca escribe."""
    ruta, hojas = tarea
    paginas, texto = None, ""
    try:
        r = subprocess.run(["pdfinfo", ruta], capture_output=True, text=True, timeout=60)
        m = re.search(r"^Pages:\s+(\d+)", r.stdout, re.M)
        paginas = int(m.group(1)) if m else None
        if hojas:
            texto = subprocess.run(["pdftotext", "-l", str(hojas), "-q", ruta, "-"], capture_output=True, text=True, timeout=90).stdout
    except (subprocess.SubprocessError, OSError):
        pass
    return paginas, texto


def _de_los_archivos(pedidos: dict[int, tuple[str, int]]) -> dict[int, dict]:
    """{libro: {paginas, isbn: [..], doi: [..]}} con caché por ruta, tamaño y fecha del archivo."""
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    salida, faltan = {}, []
    for b, (ruta, hojas) in pedidos.items():
        st = os.stat(ruta)
        clave = f"{ruta}|{st.st_size}|{int(st.st_mtime)}|{hojas}"
        if clave in cache:
            salida[b] = cache[clave]
        else:
            faltan.append((b, clave, ruta, hojas))
    with ThreadPoolExecutor(8) as ex:
        for (b, clave, _, _), (paginas, texto) in zip(faltan, ex.map(_leer_pdf, [(r, h) for _, _, r, h in faltan])):
            isbn = sorted({n for x in ISBN_TEXTO.findall(texto) if (n := H.isbn13(x))})
            doi = sorted({x.rstrip(".)]}").lower() for x in DOI_TEXTO.findall(texto)})
            salida[b] = cache[clave] = {"paginas": paginas, "isbn": isbn, "doi": [d for d in doi if H.DOI.match(d)]}
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    CACHE.write_text(json.dumps(cache), encoding="utf-8")
    return salida


def plan(c):
    voc_etiquetas = H.vocabulario.cargar()["etiquetas"]
    formas = H.editoriales()
    tipo, paginas = _columna(c, "item_type"), _columna(c, "pages", enlazada=False)
    claves = {b: m.group(0) for b, v in _columna(c, "zotero_key", enlazada=False).items() if (m := CLAVE.search(v or ""))}
    con = lambda tabla: {b for (b,) in c.execute(f"select distinct book from {tabla}")}   # noqa: E731
    con_editorial, con_etiquetas, con_resumen = con("books_publishers_link"), con("books_tags_link"), con("comments")
    ids = {}
    for b, t, v in c.execute("select book, type, val from identifiers"):
        ids.setdefault(b, {})[t] = v
    libros = c.execute("select id, title, pubdate, path from books order by id").fetchall()
    pdf = {b: n for b, n in c.execute("select book, name from data where format = 'PDF'")}
    zot = _zotero()
    raiz = Path(env.BIBLIOTECA_DIR)

    pedidos = {}
    for b, titulo, _, ruta in libros:
        if b not in pdf:
            continue
        archivo = raiz / ruta / f"{pdf[b]}.pdf"
        hojas = 8 if (tipo.get(b) == "Book" and "isbn" not in ids.get(b, {})) else 2 if (tipo.get(b) == "Journal Article" and "doi" not in ids.get(b, {})) else 0
        if (not paginas.get(b) or hojas) and archivo.is_file():
            pedidos[b] = (str(archivo), hojas)
    archivos = _de_los_archivos(pedidos)

    veces = {}
    for f in archivos.values():
        if len(f.get("isbn") or []) == 1:
            veces[f["isbn"][0]] = veces.get(f["isbn"][0], 0) + 1
    ya_isbn = {H.isbn13(v.get("isbn", "")) for v in ids.values()} - {None}
    for f in archivos.values():   # un ISBN que el texto da a dos libros, o que ya lleva otro, no se elige: a mano
        if len(f.get("isbn") or []) == 1 and (veces[f["isbn"][0]] > 1 or f["isbn"][0] in ya_isbn):
            f["isbn"] = [f["isbn"][0], "(repetido en otro libro)"]
    campos = {k: {} for k in ("publisher", "pubdate", "identifiers", "comments", "#pages", "tags")}
    propuesta = [("libro", "campo", "fuente", "valor")]
    n = {}

    def pon(campo, b, valor, fuente, muestra=None, rotulo=None):
        campos[campo][str(b)] = valor
        n[(rotulo or campo, fuente)] = n.get((rotulo or campo, fuente), 0) + 1
        propuesta.append((b, rotulo or campo, fuente, str(muestra if muestra is not None else valor)[:140]))

    for b, titulo, pubdate, _ in libros:
        z = zot.get(claves.get(b, ""), {})
        f = archivos.get(b, {})
        t = tipo.get(b, "")
        if b not in con_editorial:
            e = next((z[k].strip() for k in EDITORIAL if (z.get(k) or "").strip()), "")
            if e:
                pon("publisher", b, formas.get(e, e), "zotero")
        if str(pubdate or "").startswith("0101") and _fecha_zotero(z.get("date")):
            pon("pubdate", b, _fecha_zotero(z["date"]), "zotero")
        nuevos = dict(ids.get(b, {}))
        if "doi" not in nuevos:
            d = H.doi_limpio(z.get("DOI") or "")
            if H.DOI.match(d):
                nuevos["doi"] = d
                n[("doi", "zotero")] = n.get(("doi", "zotero"), 0) + 1
                propuesta.append((b, "doi", "zotero", d))
            elif t == "Journal Article" and len(f.get("doi") or []) == 1:
                nuevos["doi"] = f["doi"][0]
                n[("doi", "texto")] = n.get(("doi", "texto"), 0) + 1
                propuesta.append((b, "doi", "texto", f["doi"][0]))
            elif t == "Journal Article" and len(f.get("doi") or []) > 1:
                propuesta.append((b, "doi (revisar a mano)", "texto", " | ".join(f["doi"])[:140]))
                n[("doi a mano", "texto")] = n.get(("doi a mano", "texto"), 0) + 1
        if "isbn" not in nuevos:
            zi = (z.get("ISBN") or "").strip()
            if zi and H.isbn13(zi):
                nuevos["isbn"] = H.isbn13(zi)
                n[("isbn", "zotero")] = n.get(("isbn", "zotero"), 0) + 1
                propuesta.append((b, "isbn", "zotero", nuevos["isbn"]))
            elif t == "Book" and len(f.get("isbn") or []) == 1:
                nuevos["isbn"] = f["isbn"][0]
                n[("isbn", "texto")] = n.get(("isbn", "texto"), 0) + 1
                propuesta.append((b, "isbn", "texto", f["isbn"][0]))
            elif t == "Book" and len(f.get("isbn") or []) > 1:
                propuesta.append((b, "isbn (revisar a mano)", "texto", " | ".join(f["isbn"])[:140]))
                n[("isbn a mano", "texto")] = n.get(("isbn a mano", "texto"), 0) + 1
        if t == "Statute" and "norma" not in nuevos and ES_NORMA.match(titulo or ""):
            clave = bib.norma_id(titulo)
            if clave:
                nuevos["norma"] = clave
                n[("norma", "titulo")] = n.get(("norma", "titulo"), 0) + 1
                propuesta.append((b, "norma", "titulo", clave))
        if nuevos != ids.get(b, {}):
            campos["identifiers"][str(b)] = nuevos
        if b not in con_resumen and (z.get("abstractNote") or "").strip():
            pon("comments", b, z["abstractNote"].strip(), "zotero", muestra=z["abstractNote"].strip()[:80] + "…", rotulo="resumen")
        if not paginas.get(b):
            zp = re.fullmatch(r"\d{1,5}", (z.get("numPages") or "").strip())
            if zp and int(zp.group(0)) > 0:
                pon("#pages", b, int(zp.group(0)), "zotero")
            elif f.get("paginas"):
                pon("#pages", b, f["paginas"], "archivo")
        if b not in con_etiquetas:
            vigentes = sorted(e for e in z.get("etiquetas", []) if not ESTRELLAS.match(e) and (voc_etiquetas.get(e) or {}).get("estado") == "vigente")
            if vigentes:
                pon("tags", b, vigentes, "zotero", muestra=", ".join(vigentes))

    total = lambda campo: sum(v for (k, _), v in n.items() if k == campo)   # noqa: E731
    por = lambda campo: ", ".join(f"{v} de {fu}" for (k, fu), v in sorted(n.items()) if k == campo) or "0"   # noqa: E731
    resumen = (f"se rellenan sin salir a la red: páginas {total('#pages')} ({por('#pages')}); editorial {total('publisher')}; "
               f"fecha {total('pubdate')}; DOI {total('doi')} ({por('doi')}); ISBN {total('isbn')} ({por('isbn')}); clave de norma "
               f"{total('norma')}; resumen {total('resumen')}; etiquetas de {total('tags')} libros que no tenían ninguna. A mano: "
               f"{total('isbn a mano')} libros con varios ISBN en el texto y {total('doi a mano')} artículos con varios DOI")
    return {"campos": {k: v for k, v in campos.items() if v}}, resumen, propuesta
