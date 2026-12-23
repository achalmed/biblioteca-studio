#!/usr/bin/env python3
"""lib/texto.py — buscar en el texto completo de los libros (decisiones §9.33): el ÚNICO escritor de
`<datos>/biblioteca/texto.sqlite`, un índice FTS5 propio con una fila por página.

Por qué uno propio y no el de Calibre: `full-text-search.db` vive dentro de la biblioteca, solo lo arma Calibre y no sabe
de páginas (dice en qué libro, no en qué hoja). Este vive fuera (`$XDG_DATA_HOME/biblioteca/`, o `TEXTO_DB`), con la misma
guarda de rutas que la base de lectura (`comprobar_ruta`: nunca dentro de Calibre ni de Zotero), y de la biblioteca solo
lee: `metadata.db` en solo lectura y los archivos con `pdftotext`. No es dato del autor: se borra y se rehace.

El índice no guarda el texto (FTS5 `content=''`): con él pesaría el triple (medido el 2026-12-23 en 24 libros al azar:
1,35 GB contra 0,44 GB para los 4739). El fragmento que se enseña se saca del archivo al pedirlo. La fila de la página `n`
del libro `b` es `b * PAGINAS_MAX + n`: no hace falta otra tabla, y quitar un libro es quitar un rango.

Es incremental: cada libro guarda la firma de su archivo (tamaño y fecha) y solo se relee lo que cambió. Cada libro es una
transacción, así que pararlo a la mitad no pierde nada. Un PDF escaneado sin texto queda como `sin_texto` (no se vuelve a
leer hasta que cambie: el OCR es de Raphi).

    python3 lib/texto.py estado                               # cuántos libros hay, cuántos faltan, cuánto pesa
    python3 lib/texto.py indexar [--limite 200] [--aplicar]   # sin --aplicar dice qué leería; --json, una línea por libro
    python3 lib/texto.py buscar 'descomposición "línea de pobreza" -extrema' [--libros 40]
    python3 lib/texto.py fragmentos <calibre_id> 'consulta'   # las páginas de ese libro, con su contexto
    python3 lib/texto.py borrar [--aplicar]

La consulta: todas las palabras en la misma página, sin mirar tildes ni mayúsculas; «"entre comillas"», tal cual; `-no`,
sin esa palabra; `a | b`, una u otra; `econom*`, por el comienzo.
"""
from __future__ import annotations

import argparse
import fcntl
import json
import os
import re
import signal
import sqlite3
import subprocess
import sys
import unicodedata
import zipfile
from datetime import datetime
from html import escape, unescape
from pathlib import Path
from urllib.parse import unquote

RAIZ = Path(__file__).resolve().parents[1]
for _p in (RAIZ, RAIZ / "lib"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from lectura_base.lib.base import RutaProhibida, comprobar_ruta, env  # noqa: E402  (la misma guarda que la base de lectura)

__all__ = ["RutaProhibida", "ruta_texto", "estado", "pendientes", "indexar", "buscar", "fragmentos", "consulta_fts", "borrar"]

PAGINAS_MAX = 100_000
FORMATOS = ("PDF", "EPUB", "MD", "TXT")         # de cada libro se lee uno: el primero de estos que tenga
MINIMO_TEXTO = 40                               # caracteres en todo el libro: con menos, es un escaneado sin OCR
PLAZO_PDF = 180
A_LA_VEZ = 3
ESQUEMA = """
create table if not exists libro (id integer primary key, formato text not null, firma text not null, paginas integer not null,
                                  estado text not null, detalle text not null default '', leido text not null);
create virtual table if not exists pagina using fts5 (texto, content='', contentless_delete=1,
                                                      tokenize='unicode61 remove_diacritics 2');
"""


def ruta_texto() -> Path:
    """`TEXTO_DB` si viene en el entorno; si no, `$XDG_DATA_HOME/biblioteca/texto.sqlite`."""
    if os.environ.get("TEXTO_DB"):
        return Path(os.environ["TEXTO_DB"]).expanduser()
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / "biblioteca" / "texto.sqlite"


def _leer(ruta: Path) -> sqlite3.Connection:
    return sqlite3.connect(Path(ruta).resolve().as_uri() + "?mode=ro", uri=True, timeout=5)


def _escribir(ruta: Path) -> sqlite3.Connection:
    real = comprobar_ruta(ruta)
    real.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(real, timeout=30)
    os.chmod(real, 0o600)                        # dice qué se lee: solo de su dueño
    c.execute("pragma journal_mode=wal")         # se busca mientras se indexa
    c.executescript(ESQUEMA)
    return c


# ----------------------------------------------------------------------------------------------------- la biblioteca
def libros(calibre_db: Path | None = None, biblioteca: Path | None = None) -> dict[int, tuple[str, Path]]:
    """{id: (formato, archivo)} de cada libro de Calibre con un formato que se sabe leer (en solo lectura)."""
    db = Path(calibre_db or env("CALIBRE_DB"))
    raiz = Path(biblioteca or env("BIBLIOTECA_DIR"))
    uri = db.resolve().as_uri()
    consulta = "select b.id, b.path, d.format, d.name from data d join books b on b.id=d.book"
    try:
        c = sqlite3.connect(uri + "?mode=ro", uri=True)
        filas = c.execute(consulta).fetchall()
    except sqlite3.OperationalError:              # una suite o Calibre la tienen tomada: lo último confirmado
        c = sqlite3.connect(uri + "?mode=ro&immutable=1", uri=True)
        filas = c.execute(consulta).fetchall()
    c.close()
    salida: dict[int, tuple[str, Path]] = {}
    for b, carpeta, formato, nombre in filas:
        f = formato.upper()
        if f in FORMATOS and (b not in salida or FORMATOS.index(f) < FORMATOS.index(salida[b][0])):
            salida[b] = (f, raiz / carpeta / f"{nombre}.{formato.lower()}")
    return salida


def _firma(archivo: Path) -> str:
    try:
        s = archivo.stat()
    except OSError:
        return ""
    return f"{s.st_size}:{s.st_mtime_ns}"


# ------------------------------------------------------------------------------------------------- el texto, por páginas
def _limpio(texto: str) -> str:
    """Lo que la imprenta separa y quien busca escribe junto: las ligaduras («ﬁ») y la palabra partida al final del renglón."""
    t = unicodedata.normalize("NFKC", texto).replace("\u00ad", "")
    return re.sub(r"(\w)-\n(?=[^\W\d_])", r"\1", t)


def _sin_marcas(marcado: str) -> str:
    t = re.sub(r"(?is)<(script|style|head)\b.*?</\1>", " ", marcado)
    t = re.sub(r"(?i)</?(p|div|br|h[1-6]|li|tr|td|section|blockquote)\b[^>]*>", "\n", t)
    return unescape(re.sub(r"<[^>]+>", "", t))


def _epub(archivo: Path) -> list[str]:
    """El texto de cada documento del lomo, en su orden: la «página» de un EPUB es su capítulo, que es lo que abre Ñawinchay."""
    with zipfile.ZipFile(archivo) as z:
        opf = re.search(r'full-path="([^"]+)"', z.read("META-INF/container.xml").decode("utf-8", "replace")).group(1)
        paquete = z.read(opf).decode("utf-8", "replace")
        base = opf.rpartition("/")[0]
        piezas = {}
        for item in re.findall(r"<(?:\w+:)?item\b[^>]*>", paquete):
            a = dict(re.findall(r'([\w-]+)\s*=\s*"([^"]*)"', item))
            piezas[a.get("id", "")] = unquote(a.get("href", ""))
        salida = []
        for idref in re.findall(r'<(?:\w+:)?itemref\b[^>]*\bidref="([^"]+)"', paquete):
            nombre = os.path.normpath(f"{base}/{piezas.get(idref, '')}" if base else piezas.get(idref, ""))
            try:
                salida.append(_sin_marcas(z.read(nombre).decode("utf-8", "replace")))
            except KeyError:
                salida.append("")
        return salida


def _pdf(archivo: Path, desde: int = 0, hasta: int = 0) -> list[str]:
    rango = (["-f", str(desde)] if desde else []) + (["-l", str(hasta)] if hasta else [])
    r = subprocess.run(["pdftotext", "-enc", "UTF-8", *rango, str(archivo), "-"], capture_output=True, timeout=PLAZO_PDF)
    if r.returncode and not r.stdout:
        raise ValueError((r.stderr.decode("utf-8", "replace").strip().splitlines() or ["pdftotext no lo pudo leer"])[-1])
    hojas = [_limpio(h) for h in r.stdout.decode("utf-8", "replace").split("\f")]
    return hojas[:-1] if len(hojas) > 1 and not hojas[-1].strip() else hojas


def paginas(formato: str, archivo: Path) -> list[str]:
    if formato == "PDF":
        return _pdf(archivo)
    if formato == "EPUB":
        return _epub(archivo)
    return [archivo.read_text(encoding="utf-8", errors="replace")]


# -------------------------------------------------------------------------------------------------------- el índice
def _hechos(ruta: Path) -> dict[int, tuple[str, str]]:
    if not ruta.is_file():
        return {}
    c = _leer(ruta)
    try:
        return {i: (f, e) for i, f, e in c.execute("select id, firma, estado from libro")}
    except sqlite3.OperationalError:
        return {}
    finally:
        c.close()


def pendientes(ruta: Path | None = None, de: dict | None = None) -> dict:
    """{leer: [ids], quitar: [ids], total}: lo que falta o cambió, y lo que ya no está en la biblioteca."""
    ruta, de = Path(ruta or ruta_texto()), libros() if de is None else de
    hechos = _hechos(ruta)
    leer = [i for i, (_f, a) in de.items() if (s := _firma(a)) and hechos.get(i, ("",))[0] != s]
    return {"leer": sorted(leer, reverse=True), "quitar": sorted(set(hechos) - set(de)), "total": len(de)}      # primero, los recién llegados


def estado(ruta: Path | None = None) -> dict:
    """{hay, libros, total, faltan, sin_texto, con_error, paginas, bytes, ruta}."""
    ruta = Path(ruta or ruta_texto())
    p = pendientes(ruta)
    d = {"hay": ruta.is_file(), "ruta": str(ruta), "total": p["total"], "faltan": len(p["leer"]), "libros": 0, "sin_texto": 0,
         "con_error": 0, "paginas": 0, "bytes": 0}
    if d["hay"]:
        c = _leer(ruta)
        try:
            for e, n, s in c.execute("select estado, count(*), sum(paginas) from libro group by estado"):
                d["libros"] += n
                d["paginas"] += s or 0
                if e in ("sin_texto", "error"):
                    d["sin_texto" if e == "sin_texto" else "con_error"] = n
        except sqlite3.OperationalError:
            pass
        c.close()
        d["bytes"] = sum(x.stat().st_size for x in (ruta, ruta.with_name(ruta.name + "-wal")) if x.is_file())
    return d


def _quitar(c: sqlite3.Connection, b: int) -> None:
    c.execute("delete from pagina where rowid between ? and ?", (b * PAGINAS_MAX, b * PAGINAS_MAX + PAGINAS_MAX - 1))
    c.execute("delete from libro where id=?", (b,))


def _leer_libro(b: int, formato: str, archivo: Path) -> tuple:
    """(id, formato, firma, páginas, estado, detalle): un archivo roto no detiene a los demás."""
    firma, hojas, como, detalle = _firma(archivo), [], "ok", ""
    try:
        hojas = paginas(formato, archivo)[:PAGINAS_MAX - 1]
        if sum(len(h.strip()) for h in hojas) < MINIMO_TEXTO:
            como = "sin_texto"
    except (OSError, ValueError, AttributeError, KeyError, zipfile.BadZipFile, subprocess.TimeoutExpired) as e:
        como, detalle = "error", str(e)[:200]
    return b, formato, firma, hojas, como, detalle


def _leer_a_la_vez(cola: list[int], de: dict):
    """Lee de a pocos (lo lento es `pdftotext`, un proceso aparte) y los entrega en orden; nunca más de `A_LA_VEZ * 2`
    libros en memoria."""
    from collections import deque
    from concurrent.futures import ThreadPoolExecutor
    espera, resto = deque(), iter(cola)
    with ThreadPoolExecutor(A_LA_VEZ) as hilos:
        try:
            while True:
                while len(espera) < A_LA_VEZ * 2 and (b := next(resto, None)) is not None:
                    espera.append(hilos.submit(_leer_libro, b, *de[b]))
                if not espera:
                    return
                yield espera.popleft().result()
        finally:
            hilos.shutdown(wait=False, cancel_futures=True)      # al pararlo no se empieza ninguno más


def indexar(ruta: Path | None = None, limite: int = 0, al_leer=None) -> dict:
    """Lee lo que falta y lo pone en el índice; `al_leer(i, n, id, estado)` tras cada libro. Un solo indexador a la vez
    (`BlockingIOError` si ya hay otro): el candado es del sistema y se suelta solo aunque el proceso muera."""
    ruta = Path(ruta or ruta_texto())
    c = _escribir(ruta)
    candado = open(ruta.with_name(ruta.name + ".candado"), "w")
    try:
        fcntl.flock(candado, fcntl.LOCK_EX | fcntl.LOCK_NB)
        de = libros()
        p = pendientes(ruta, de)
        with c:
            for b in p["quitar"]:
                _quitar(c, b)
        cola = p["leer"][:limite] if limite else p["leer"]
        cuenta = {"leidos": 0, "sin_texto": 0, "error": 0, "quitados": len(p["quitar"]), "quedan": len(p["leer"]) - len(cola)}
        for n, (b, formato, firma, hojas, como, detalle) in enumerate(_leer_a_la_vez(cola, de), 1):
            with c:
                _quitar(c, b)
                c.executemany("insert into pagina(rowid, texto) values (?,?)",
                              ((b * PAGINAS_MAX + i, h) for i, h in enumerate(hojas, 1) if h.strip()))
                c.execute("insert into libro values (?,?,?,?,?,?,?)", (b, formato, firma, len(hojas), como, detalle, datetime.now().isoformat(timespec="seconds")))
            cuenta["leidos" if como == "ok" else como] += 1
            if al_leer:
                al_leer(n, len(cola), b, como)
        if len(cola) > 500:
            with c:
                c.execute("insert into pagina(pagina) values ('optimize')")
        return cuenta
    finally:
        candado.close()
        c.close()


def borrar(ruta: Path | None = None) -> list[Path]:
    """Quita el índice (se rehace leyendo la biblioteca otra vez). Devuelve lo que borró."""
    ruta = comprobar_ruta(Path(ruta or ruta_texto()))
    quitados = [x for x in (ruta.with_name(ruta.name + s) for s in ("", "-wal", "-shm", ".candado")) if x.is_file()]
    for x in quitados:
        x.unlink()
    return quitados


# --------------------------------------------------------------------------------------------------------- buscar
_TROZO = re.compile(r'(-?)"([^"]+)"|(\|)|(-?)([^\s"|]+)')


def _palabras(t: str) -> list[str]:
    return re.findall(r"\w+", t)


def _grupos(texto: str) -> list[list[tuple[bool, str, bool]]]:
    """[[(negada, palabras, por_el_comienzo)…]…]: las alternativas de `|`, cada una con sus términos."""
    grupos: list[list[tuple[bool, str, bool]]] = [[]]
    for m in _TROZO.finditer(texto or ""):
        if m.group(3):
            grupos.append([])
            continue
        frase = m.group(2) if m.group(2) is not None else m.group(5)
        p = _palabras(frase)
        if p:
            grupos[-1].append((bool(m.group(1) or m.group(4)), " ".join(p), m.group(2) is None and frase.endswith("*")))
    return [g for g in grupos if any(not neg for neg, _p, _c in g)]


def consulta_fts(texto: str) -> str:
    """La consulta en la sintaxis de FTS5, con cada palabra entre comillas: lo escrito nunca es sintaxis («AND», «NEAR(»)."""
    salida = []
    for g in _grupos(texto):
        si = " AND ".join(f'"{p}"' + ("*" if c else "") for neg, p, c in g if not neg)
        no = "".join(f' NOT "{p}"' + ("*" if c else "") for neg, p, c in g if neg)
        salida.append(f"(({si}){no})")
    return " OR ".join(salida)


def buscar(texto: str, tope_libros: int = 60, ruta: Path | None = None) -> dict:
    """{libros: [{id, n, paginas: [las mejores]}], total_libros, total_paginas}: en qué libros y en qué páginas, primero los
    libros con la página más pertinente (bm25)."""
    ruta, q = Path(ruta or ruta_texto()), consulta_fts(texto)
    vacio = {"libros": [], "total_libros": 0, "total_paginas": 0}
    if not q or not ruta.is_file():
        return vacio
    c = _leer(ruta)
    try:
        filas = c.execute("select rowid, rank from pagina where pagina match ?", (q,)).fetchall()
    except sqlite3.OperationalError as e:
        if "no such table" in str(e):
            return vacio
        raise
    finally:
        c.close()
    por: dict[int, list] = {}
    for fila, puntos in filas:
        por.setdefault(fila // PAGINAS_MAX, []).append((puntos, fila % PAGINAS_MAX))
    orden = sorted(por.items(), key=lambda x: min(x[1]))
    return {"libros": [{"id": b, "n": len(p), "paginas": sorted(n for _r, n in sorted(p)[:12])} for b, p in orden[:tope_libros]],
            "total_libros": len(por), "total_paginas": len(filas)}


def _llano(t: str) -> str:
    """Sin tildes ni mayúsculas y con el MISMO largo que `t`, para que una posición hallada aquí valga allá."""
    return "".join((unicodedata.normalize("NFD", ch)[0].lower() or ch)[0] for ch in t)


def _contexto(texto: str, grupos: list, ancho: int = 110) -> dict:
    """{antes, hallado, despues, html}: el primer término que aparece, con lo que lo rodea; los demás, también en negrita."""
    t = " ".join(texto.split())
    llano = _llano(t)
    patrones = [r"\W+".join(map(re.escape, _llano(p).split())) + ("" if c else r"\b") for g in grupos for neg, p, c in g if not neg]
    patron = re.compile(r"\b(?:" + "|".join(sorted(patrones, key=len, reverse=True)) + r")\w*?") if patrones else None
    m = patron.search(llano) if patron else None
    if m is None:
        return {"hallado": "", "html": escape(t[:ancho * 2]) + ("…" if len(t) > ancho * 2 else "")}
    a, b = max(0, m.start() - ancho), min(len(t), m.end() + ancho)
    a = t.rfind(" ", 0, a + 1) + 1 if a else 0
    b = t.find(" ", b) if b < len(t) and t.find(" ", b) != -1 else len(t)
    html, i = "", a
    for x in patron.finditer(llano, a, b):
        html += escape(t[i:x.start()]) + "<b>" + escape(t[x.start():x.end()]) + "</b>"
        i = x.end()
    return {"hallado": t[m.start():m.end()], "html": ("…" if a else "") + html + escape(t[i:b]) + ("…" if b < len(t) else "")}


def fragmentos(b: int, texto: str, tope: int = 12, ruta: Path | None = None) -> list[dict]:
    """[{pagina, hallado, html}]: las páginas del libro donde está, en orden de lectura, con su contexto sacado del archivo."""
    ruta, q = Path(ruta or ruta_texto()), consulta_fts(texto)
    if not q or not ruta.is_file():
        return []
    c = _leer(ruta)
    try:
        filas = c.execute("select rowid, rank from pagina where pagina match ? and rowid between ? and ?",
                          (q, b * PAGINAS_MAX, b * PAGINAS_MAX + PAGINAS_MAX - 1)).fetchall()
    finally:
        c.close()
    numeros = sorted(f % PAGINAS_MAX for f, _r in sorted(filas, key=lambda x: x[1])[:tope])
    formato, archivo = libros().get(b, ("", Path()))
    if not numeros or not archivo.is_file():
        return []
    todas = None if formato == "PDF" else paginas(formato, archivo)
    salida = []
    for n in numeros:
        hoja = (_pdf(archivo, n, n) or [""])[0] if todas is None else (todas[n - 1] if n <= len(todas) else "")
        salida.append({"pagina": n, "formato": formato, **_contexto(hoja, _grupos(texto))})
    return salida


# ---------------------------------------------------------------------------------------------------------- terminal
def _mb(n: int) -> str:
    return f"{n / 1e6:.0f} MB" if n < 1e9 else f"{n / 1e9:.2f} GB"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="texto.py", description="Buscar en el texto completo de los libros (índice propio, por página)")
    s = p.add_subparsers(dest="orden", required=True)
    s.add_parser("estado").add_argument("--json", action="store_true")
    i = s.add_parser("indexar", help="lee los libros que faltan o cambiaron; sin --aplicar solo dice cuántos")
    i.add_argument("--limite", type=int, default=0, help="como mucho tantos libros en esta corrida")
    i.add_argument("--aplicar", action="store_true")
    i.add_argument("--json", action="store_true", help="una línea JSON por libro (lo que lee la ventana)")
    b = s.add_parser("buscar")
    b.add_argument("texto")
    b.add_argument("--libros", type=int, default=20)
    b.add_argument("--json", action="store_true")
    f = s.add_parser("fragmentos")
    f.add_argument("id", type=int)
    f.add_argument("texto")
    s.add_parser("borrar").add_argument("--aplicar", action="store_true")
    a = p.parse_args(argv)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))      # pararlo cierra la base con orden
    try:
        if a.orden == "estado":
            e = estado()
            print(json.dumps(e, ensure_ascii=False) if a.json else
                  f"{e['libros'] - e['con_error']} de {e['total']} libros leídos ({e['paginas']} páginas, {_mb(e['bytes'])}); faltan {e['faltan']}; "
                  f"sin texto {e['sin_texto']}; con error {e['con_error']}\n{e['ruta']}")
        elif a.orden == "indexar" and not a.aplicar:
            q = pendientes()
            print(f"Leería {min(len(q['leer']), a.limite or len(q['leer']))} libros de {q['total']} y quitaría {len(q['quitar'])} del índice. "
                  "Nada se escribió: añade --aplicar.")
        elif a.orden == "indexar":
            def linea(n, total, b_, como):
                print(json.dumps({"n": n, "total": total, "id": b_, "estado": como}) if a.json else f"{n}/{total} · {b_} · {como}", flush=True)
            r = indexar(limite=a.limite, al_leer=linea)
            print(json.dumps({"fin": r}) if a.json else f"Leídos {r['leidos']}, sin texto {r['sin_texto']}, con error {r['error']}, "
                  f"quitados {r['quitados']}; quedan {r['quedan']}.", flush=True)
        elif a.orden == "buscar":
            r = buscar(a.texto, a.libros)
            print(json.dumps(r) if a.json else "\n".join([f"{r['total_paginas']} páginas de {r['total_libros']} libros"]
                  + [f"  Calibre {x['id']}: {x['n']} págs. ({', '.join(map(str, x['paginas']))})" for x in r["libros"]]))
        elif a.orden == "fragmentos":
            for x in fragmentos(a.id, a.texto):
                print(f"p. {x['pagina']}: " + unescape(re.sub(r"</?b>", "", x["html"])))
        elif a.orden == "borrar":
            r = ruta_texto()
            if a.aplicar:
                print("Borrado: " + (", ".join(str(x) for x in borrar()) or "no había índice"))
            else:
                print(f"Borraría {r} ({'existe' if r.is_file() else 'no existe'}). Nada se borró: añade --aplicar.")
    except BlockingIOError:
        print("Ya hay otro proceso leyendo los libros.", file=sys.stderr)
        return 3
    except RutaProhibida as e:
        print(str(e), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
