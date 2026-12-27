"""migraciones/pasos/m3r.py — M3R: el cotejo con fuentes abiertas (`docs/decisiones.md` §2.25).

Lo que falta en Calibre y la agencia del identificador sí tiene. Solo rellena vacíos; nunca cambia un valor:
  doi   → Crossref (`api.crossref.org/works/<doi>`): editorial, fecha y resumen;
  isbn  → Open Library (`openlibrary.org/api/books`, de 50 en 50): editorial, fecha, páginas y descripción.
Antes de tomar nada se coteja el título que devuelve la agencia con el de la biblioteca (`verificar_ids.mismo_titulo`):
si no es el mismo, el identificador puede ser de otra obra o de una traducción y el libro queda «para revisar a mano».
Sale a la red: envía a las dos agencias los DOI y los ISBN de la biblioteca y nada más (ni títulos ni correo). Las
respuestas se guardan en `$XDG_CACHE_HOME/migraciones/m3r-fuentes.json`: la aplicación usa lo que la simulación trajo,
y un fallo de red no se guarda ni se toma por «no existe». Sin identificador no hay cotejo: no inventa datos."""
import html
import importlib.util
import json
import os
import re
import sys
import time
from datetime import date
from pathlib import Path

AQUI = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AQUI))
import higiene as H  # noqa: E402

_s = importlib.util.spec_from_file_location("verificar_ids_m3r", AQUI.parent / "lib" / "verificar_ids.py")
V = importlib.util.module_from_spec(_s)
_s.loader.exec_module(V)

MUEVE_CARPETAS = False
CACHE = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "migraciones" / "m3r-fuentes.json"
LOTE, PAUSA = 50, 0.25
RESUMEN_MIN = 120      # una frase suelta no es un resumen
MESES = {m: i for i, m in enumerate("january february march april may june july august september october november december".split(), 1)}
MESES.update({m: i for i, m in enumerate("enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split(), 1)})


def limpio(texto) -> str:
    """El resumen sin las marcas de JATS ni HTML, en un párrafo por línea."""
    if isinstance(texto, dict):
        texto = texto.get("value", "")
    t = re.sub(r"</(jats:)?(p|title|sec)>", "\n", str(texto or ""))
    t = html.unescape(re.sub(r"<[^>]+>", "", t))
    t = re.sub(r"^\s*(abstract|resumen)\s*[:.]?\s*", "", t.strip(), flags=re.I)
    return "\n\n".join(p for p in (re.sub(r"\s+", " ", x).strip() for x in t.split("\n")) if p)


def fecha_iso(anio, mes=1, dia=1) -> str | None:
    try:
        a = int(anio)
        if not 1400 <= a <= date.today().year + 1:
            return None
        return f"{date(a, int(mes or 1), int(dia or 1)).isoformat()}T00:00:00+00:00"
    except (TypeError, ValueError):
        return None


def fecha_de_texto(v: str) -> str | None:
    """«March 2004», «2004», «Sep 12, 1998» → fecha ISO; lo que no trae año, None."""
    m = re.search(r"\b(1[4-9]\d\d|20\d\d)\b", v or "")
    if not m:
        return None
    mes = next((n for p, n in MESES.items() if p[:3] in (v or "").lower()), 1)
    d = re.search(r"\b([0-3]?\d)(?:,|\s+de\b|\s+\D)", v or "")
    return fecha_iso(m.group(1), mes, d.group(1) if d and mes != 1 and int(d.group(1)) <= 28 else 1)


def de_crossref(m: dict) -> dict:
    partes = ((m.get("issued") or {}).get("date-parts") or [[None]])[0]
    return {"titulo": " ".join(m.get("title") or []), "editorial": (m.get("publisher") or "").strip(),
            "fecha": fecha_iso(*partes[:3]) if partes and partes[0] else None, "resumen": limpio(m.get("abstract")), "paginas": None}


def de_openlibrary(datos: dict, detalles: dict) -> dict:
    d = (detalles or {}).get("details") or {}
    ed = next((e.get("name", "").strip() for e in datos.get("publishers") or [] if e.get("name")), "")
    pag = datos.get("number_of_pages")
    return {"titulo": datos.get("title") or d.get("title") or "", "editorial": ed, "fecha": fecha_de_texto(datos.get("publish_date") or ""),
            "resumen": limpio(d.get("description")), "paginas": pag if isinstance(pag, int) and 0 < pag < 20000 else None}


def traer(dois: list[str], isbns: list[str], pedir=None, cache_ruta: Path | None = None) -> dict:
    """{«doi:x» | «isbn:x»: ficha | {} si la agencia no lo tiene}; solo consulta lo que la caché no trae."""
    pedir, ruta = pedir or V._pedir, cache_ruta or CACHE
    cache = json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else {}
    for doi in dois:
        if f"doi:{doi}" in cache:
            continue
        codigo, r = pedir("https://api.crossref.org/works/" + V.urllib.parse.quote(doi, safe="/"))
        if codigo == 200 and r:
            cache[f"doi:{doi}"] = de_crossref(r.get("message") or {})
        elif codigo == 404:
            cache[f"doi:{doi}"] = {}
        time.sleep(PAUSA)
    faltan = [i for i in isbns if f"isbn:{i}" not in cache]
    for k in range(0, len(faltan), LOTE):
        lote = faltan[k:k + LOTE]
        claves = ",".join(f"ISBN:{i}" for i in lote)
        c1, datos = pedir(f"https://openlibrary.org/api/books?bibkeys={claves}&format=json&jscmd=data", 60)
        c2, det = pedir(f"https://openlibrary.org/api/books?bibkeys={claves}&format=json&jscmd=details", 60)
        if c1 == 200 and c2 == 200 and isinstance(datos, dict) and isinstance(det, dict):
            for i in lote:
                cache[f"isbn:{i}"] = de_openlibrary(datos[f"ISBN:{i}"], det.get(f"ISBN:{i}")) if f"ISBN:{i}" in datos else {}
        time.sleep(PAUSA)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    return cache


RAZON = re.compile(r"(\s*\([^)]*\)|,?\s+(Ltd|LLC|BV|Inc|S\.R\.L|S\.A\.C|S\.A)\.?)+$")
INGLES = re.compile(r"\b(the|and|of|this|that|with|which|are)\b", re.I)


def forma_editorial(nombre: str, formas: dict, conocidas: set[str]) -> tuple[str, bool]:
    """(forma, ¿se toma?). Se toma solo la editorial que la biblioteca ya conoce con esa grafía: una agencia escribe
    «The MIT Press», «MIT Press Ltd» y «Oxford University Press (OUP)», y cada una sería una variante nueva (§2.19)."""
    n = formas.get(nombre, nombre)
    if n not in conocidas:
        n = RAZON.sub("", re.sub(r"^The\s+", "", n)).strip()
        n = formas.get(n, n)
    return n, n in conocidas


def proponer(libros: list[dict], fichas: dict, formas: dict, conocidas: set[str]) -> tuple[dict, list, dict]:
    """Pura. `libros`: {id, titulo, idioma, doi, isbn, sin: {campos vacíos}}. Devuelve (campos del plan, propuesta, cuentas)."""
    campos = {k: {} for k in ("publisher", "pubdate", "comments", "#pages")}
    propuesta, n = [("libro", "campo", "fuente", "valor")], {}

    def cuenta(k):
        n[k] = n.get(k, 0) + 1

    for L in libros:
        tomado = set()
        for fuente, clave in (("crossref", f"doi:{L['doi']}" if L["doi"] else ""), ("openlibrary", f"isbn:{L['isbn']}" if L["isbn"] else "")):
            if not clave:
                continue
            if clave not in fichas:
                cuenta(f"sin respuesta de {fuente}")
                continue
            f = fichas[clave]
            if not f:
                cuenta(f"no está en {fuente}")
                continue
            if V.mismo_titulo(L["titulo"], f["titulo"]) is not True:
                cuenta(f"título distinto en {fuente}")
                propuesta.append((L["id"], "título distinto (revisar a mano)", fuente, f"{f['titulo'][:110]}"))
                continue
            editorial, se_toma = forma_editorial(f["editorial"], formas, conocidas)
            if editorial and not se_toma and "publisher" in L["sin"]:
                propuesta.append((L["id"], "editorial nueva (revisar a mano)", fuente, editorial))
                cuenta("editorial que la biblioteca no conoce, a mano")
            resumen = f["resumen"] if len(f["resumen"]) >= RESUMEN_MIN else ""
            if resumen and "comments" in L["sin"] and L.get("idioma") == "spa" and len(INGLES.findall(resumen)) >= 5:
                propuesta.append((L["id"], "resumen en otro idioma (revisar a mano)", fuente, resumen[:140].replace("\n", " ")))
                cuenta("resumen en inglés de un libro en español, a mano")
                resumen = ""
            for campo, valor, rotulo in (("publisher", editorial if se_toma else "", "editorial"), ("pubdate", f["fecha"], "fecha"),
                                         ("comments", resumen, "resumen"), ("#pages", f["paginas"], "páginas")):
                if valor and campo in L["sin"] and campo not in tomado:
                    campos[campo][str(L["id"])] = valor
                    tomado.add(campo)
                    cuenta(f"{rotulo} de {fuente}")
                    propuesta.append((L["id"], rotulo, fuente, str(valor)[:140].replace("\n", " ")))
    return {k: v for k, v in campos.items() if v}, propuesta, n


def plan(c):
    con = lambda tabla: {b for (b,) in c.execute(f"select distinct book from {tabla}")}   # noqa: E731
    con_editorial, con_resumen = con("books_publishers_link"), con("comments")
    i = c.execute("select id from custom_columns where label = 'pages'").fetchone()[0]
    paginas = {b for b, v in c.execute(f"select book, value from custom_column_{i}") if v}
    ids = {}
    for b, t, v in c.execute("select book, type, val from identifiers where type in ('doi', 'isbn')"):
        ids.setdefault(b, {})[t] = v
    idioma = dict(c.execute("select l.book, g.lang_code from books_languages_link l join languages g on g.id = l.lang_code"))
    conocidas = {n for (n,) in c.execute("select p.name from publishers p where p.id in (select publisher from books_publishers_link)")}
    libros = []
    for b, titulo, pubdate in c.execute("select id, title, pubdate from books order by id"):
        if b not in ids:
            continue
        sin = {k for k, falta in (("publisher", b not in con_editorial), ("pubdate", str(pubdate or "").startswith("0101")),
                                  ("comments", b not in con_resumen), ("#pages", b not in paginas)) if falta}
        doi = H.doi_limpio(ids[b].get("doi", ""))
        isbn = H.isbn13(ids[b].get("isbn", "")) or ""
        if sin and (H.DOI.match(doi) or isbn):
            libros.append({"id": b, "titulo": titulo, "idioma": idioma.get(b), "doi": doi if H.DOI.match(doi) else "", "isbn": isbn, "sin": sin})
    fichas = traer(sorted({L["doi"] for L in libros if L["doi"]}), sorted({L["isbn"] for L in libros if L["isbn"]}))
    campos, propuesta, n = proponer(libros, fichas, H.editoriales(), conocidas)
    suma = lambda r: sum(v for k, v in n.items() if k.startswith(r + " de "))   # noqa: E731
    otros = "; ".join(f"{k} {v}" for k, v in sorted(n.items()) if k.split(" de ")[0] not in ("resumen", "editorial", "fecha", "páginas")) or "nada"
    resumen = (f"de {len(libros)} libros con DOI o ISBN y algún vacío, las agencias dan: resumen {suma('resumen')}; editorial "
               f"{suma('editorial')}; fecha {suma('fecha')}; páginas {suma('páginas')}. No se toma: {otros}")
    return {"campos": campos}, resumen, propuesta
