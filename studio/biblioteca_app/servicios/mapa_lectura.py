"""biblioteca_app/servicios/mapa_lectura.py — el mapa de lo leído (pedido del autor, 2026-11-19): lo que la IA estructuró
en las sesiones guiadas de Ñawinchay (los conceptos con su definición y su lugar, sus relaciones y los temas), por libro y
entre libros. Solo lee: el diario de cada libro de Ñawinchay (`<datos>/diario/c<calibre_id>.json`, sus
`estudio.guia.sesiones[*].estructura`) y el contrato que lo junta, `nawinchay/studio/nawinchay_app/mapa.py`, cargado por
ruta (como `manifiesto/`). Sin Ñawinchay o sin sesiones, un mapa vacío. Nada se escribe ni se exporta.

El mapa de TODA la biblioteca (pedido del autor, 2026-11-24; §9.19), sobre lo mismo y sin base nueva:

- `mapa_global()`: un solo barrido de los diarios, con caché por la huella de la carpeta (`_sello`). Cada concepto sabe
  en qué libros aparece y cada relación, de qué libros sale. `mapa_libro` se arma de aquí, así que ver un libro ya no
  reconstruye el mapa de todos los demás (antes era O(n²): un barrido entero por cada libro que se abría).
- `red(libros)`: el grafo del área (§9.21): los conceptos más los temas de los libros de donde salieron, como nodos
  propios unidos por `se_estudia_en`, para que el mapa muestre por qué parte de la biblioteca anda cada concepto.
- `filtrar(red, texto)`: la red reducida a lo que casa y sus vecinos (§9.22), para que el buscador del área filtre el
  grafo en vez de solo señalar dentro de él.
- `cobertura(libros)`: dónde estoy y qué me falta, por tema, y de qué trata cada tema según OpenAlex (§9.20: las
  materias de la caché de `lib/materias.py`, que la ventana solo lee). Cruza las etiquetas del vocabulario cerrado de Calibre
  (las de `catalogo.leer`, que el área ya tiene) con lo leído en KOReader y con los conceptos del mapa: cuántos libros
  tiene cada tema, cuántos están leídos, en curso o sin abrir, y cuántos conceptos salieron de ellos. Un tema sin
  ningún concepto es un tema que la biblioteca tiene y el lector todavía no.

Los datos de Ñawinchay: `NAWINCHAY_DATOS` o `$XDG_DATA_HOME/nawinchay` (las pruebas y las capturas apuntan a la muestra).
Lo que devuelven `mapa_global` y `_global` es de solo lectura: está en la caché y quien lo reciba no debe modificarlo
(`mapa_libro` entrega copias).
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
VACIO = {"conceptos": [], "relaciones": [], "etiquetas": []}
GLOBAL_VACIO = {"conceptos": [], "relaciones": [], "etiquetas": [], "libros": 0, "sesiones": 0}
DIARIO = re.compile(r"^c(\d+)$")

# El estado de lectura de un libro, de `#ko_status` y `#ko_progfloat` de KOReader (la biblioteca real, 2026-11-24:
# 35 «complete», 236 «reading» y 4 524 sin nada de 4 795 libros).
LEIDO, EN_CURSO, SIN_ABRIR = "leido", "en_curso", "sin_abrir"
TERMINADO = 0.95  # un progreso igual o mayor cuenta como leído aunque KOReader no haya puesto «complete»


def datos_nawinchay() -> Path:
    if os.environ.get("NAWINCHAY_DATOS"):
        return Path(os.environ["NAWINCHAY_DATOS"])
    xdg = os.environ.get("XDG_DATA_HOME") or str(Path(os.path.expanduser("~")) / ".local" / "share")
    return Path(xdg) / "nawinchay"


@lru_cache(maxsize=1)
def contrato():
    """`nawinchay_app/mapa.py` del espacio de trabajo (el repo hermano `nawinchay/`), o None si no está."""
    d = REPO
    while d != d.parent:
        ruta = d / "nawinchay" / "studio" / "nawinchay_app" / "mapa.py"
        if ruta.is_file():
            s = importlib.util.spec_from_file_location("nawinchay_mapa", ruta)
            m = importlib.util.module_from_spec(s)
            s.loader.exec_module(m)
            return m
        d = d.parent
    return None


def _sesiones(ruta: Path) -> list[dict]:
    try:
        d = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    sesiones = ((d.get("estudio") or {}).get("guia") or {}).get("sesiones") or []
    return [s for s in sesiones if isinstance(s, dict) and s.get("estructura")]


def _sello(carpeta: Path) -> tuple:
    """La huella de los diarios (nombre, tamaño y fecha de cada uno): cambia cuando Ñawinchay escribe, y con ella la
    caché de `_global`. Así el mapa de toda la biblioteca se rehace solo cuando hay algo nuevo que leer."""
    if not carpeta.is_dir():
        return ()
    huellas = []
    for ruta in sorted(carpeta.glob("c*.json")):
        try:
            e = ruta.stat()
        except OSError:
            continue
        huellas.append((ruta.name, e.st_size, e.st_mtime_ns))
    return tuple(huellas)


@lru_cache(maxsize=4)
def _global(sello: tuple) -> dict:
    """El barrido de todos los diarios, cacheado por `sello` (que no se usa dentro: es la clave de la caché).

    Devuelve, además de lo del contrato, `por_libro` (calibre_id → su mapa) y, en cada concepto y cada relación, los
    libros de donde salen."""
    m = contrato()
    carpeta = datos_nawinchay() / "diario"
    if m is None or not carpeta.is_dir():
        return dict(GLOBAL_VACIO, por_libro={})

    conceptos: dict[str, dict] = {}
    relaciones: dict[tuple, dict] = {}
    etiquetas: dict[str, int] = {}
    por_libro: dict[int, dict] = {}
    sesiones = 0

    for ruta in sorted(carpeta.glob("c*.json")):
        casa = DIARIO.match(ruta.stem)
        if not casa:
            continue
        libro = int(casa.group(1))
        propias = _sesiones(ruta)
        if not propias:
            continue
        salida = m.mapa(propias)
        por_libro[libro] = dict(salida, sesiones=len(propias))
        sesiones += len(propias)
        for c in salida["conceptos"]:
            k = m.clave(c["termino"])
            d = conceptos.setdefault(k, {"termino": c["termino"], "definiciones": [], "lugares": [],
                                         "etiquetas": [], "veces": 0, "libros": []})
            d["veces"] += c["veces"]
            if libro not in d["libros"]:
                d["libros"].append(libro)
            for campo in ("definiciones", "lugares", "etiquetas"):
                for v in c[campo]:
                    if v not in d[campo]:
                        d[campo].append(v)
        for r in salida["relaciones"]:
            k = (m.clave(r["de"]), r["tipo"], m.clave(r["a"]))
            d = relaciones.setdefault(k, {"de": r["de"], "tipo": r["tipo"], "a": r["a"], "libros": []})
            if libro not in d["libros"]:
                d["libros"].append(libro)
        for e, n in salida["etiquetas"]:
            etiquetas[e] = etiquetas.get(e, 0) + n

    for d in conceptos.values():
        d["nlibros"] = len(d["libros"])
    lista = sorted(conceptos.values(), key=lambda c: (-c["nlibros"], -c["veces"], m.clave(c["termino"])))
    return {"conceptos": lista, "relaciones": list(relaciones.values()),
            "etiquetas": sorted(([e, n] for e, n in etiquetas.items()), key=lambda x: (-x[1], x[0])),
            "libros": len(por_libro), "sesiones": sesiones, "por_libro": por_libro}


def mapa_global() -> dict:
    """{conceptos, relaciones, etiquetas, libros, sesiones}: el mapa de toda la biblioteca (2026-11-24). Cada concepto
    trae `libros` (los calibre_id donde aparece) y `nlibros`; cada relación, los libros de donde sale. Solo lectura."""
    g = _global(_sello(datos_nawinchay() / "diario"))
    return {k: v for k, v in g.items() if k != "por_libro"}


def mapa_libro(calibre_id: int) -> dict:
    """{conceptos, relaciones, etiquetas, sesiones, otros}: el mapa del libro y, por concepto, en qué otros libros aparece
    (`otros`: término normalizado → número de libros), para ver lo que conecta las lecturas."""
    m = contrato()
    if m is None or calibre_id is None or int(calibre_id) < 0:
        return dict(VACIO, sesiones=0, otros={})
    g = _global(_sello(datos_nawinchay() / "diario"))
    propio = g["por_libro"].get(int(calibre_id))
    if not propio:
        return dict(VACIO, sesiones=0, otros={})
    otros = {m.clave(c["termino"]): c["nlibros"] - 1
             for c in g["conceptos"] if int(calibre_id) in c["libros"] and c["nlibros"] > 1}
    conceptos = [dict(c, otros=otros.get(m.clave(c["termino"]), 0)) for c in propio["conceptos"]]
    return {"conceptos": conceptos, "relaciones": [dict(r) for r in propio["relaciones"]],
            "etiquetas": [list(e) for e in propio["etiquetas"]], "sesiones": propio["sesiones"], "otros": otros}


@lru_cache(maxsize=1)
def _lib_materias():
    """`lib/materias.py` del repo (§9.20), cargado por ruta como hace `catalogo` con `lib/indice.py`; None si no
    está. Solo se le pide la caché: la ventana nunca consulta la red."""
    ruta = REPO / "lib" / "materias.py"
    if not ruta.is_file():
        return None
    s = importlib.util.spec_from_file_location("biblioteca_materias", ruta)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


def materias_por_libro() -> dict:
    """{calibre_id: [materias]} de la caché de los catálogos (§9.20), o {} si no hay nada traído todavía."""
    m = _lib_materias()
    try:
        return m.por_libro() if m is not None else {}
    except (OSError, ValueError):
        return {}


def _clave_texto(texto: str) -> str:
    """Para comparar: sin tildes, en minúsculas y con los espacios colapsados, como `clave` del contrato."""
    t = unicodedata.normalize("NFKD", texto or "")
    return " ".join("".join(c for c in t if not unicodedata.combining(c)).lower().split())


def _entero(valor) -> int | None:
    """El calibre_id como número: `catalogo.leer` lo entrega en texto («id»: str) y el mapa lo tiene en número (del
    nombre del diario, `c<calibre_id>.json`). Sin esto no casa ninguno y todo tema diría «0 conceptos»."""
    try:
        return int(valor)
    except (TypeError, ValueError):
        return None


def estado_lectura(libro: dict) -> str:
    """`leido`, `en_curso` o `sin_abrir`, de la lectura en KOReader de un libro de `catalogo.leer`."""
    estado = str(libro.get("ko_estado") or "").lower()
    progreso = libro.get("ko_progreso")
    if estado == "complete" or (progreso is not None and progreso >= TERMINADO):
        return LEIDO
    if estado or (progreso is not None and progreso > 0):
        return EN_CURSO
    return SIN_ABRIR


def red(libros: list[dict], mapa: dict | None = None, tope_temas: int = 24) -> dict:
    """{conceptos, relaciones}: el grafo del área Mapa (§9.21), con dos clases de nodo.

    A los conceptos de Ñawinchay se les suman, como nodos propios (`tema: True`), las etiquetas del vocabulario
    cerrado de los libros de donde salieron, unidas a cada concepto con `se_estudia_en`. Así el mapa deja de ser una
    isla de conceptos sueltos y se ve por qué parte de la biblioteca anda cada uno. Se toman las `tope_temas`
    etiquetas con más conceptos: con las 317 enteras no se leería nada."""
    g = mapa if mapa is not None else mapa_global()
    etiquetas_de: dict[int, list[str]] = {}
    for libro in libros:
        b = _entero(libro.get("id"))
        if b is not None:
            etiquetas_de[b] = list(libro.get("etiquetas") or [])

    cuenta: dict[str, int] = {}
    por_concepto: dict[str, set] = {}
    for c in g["conceptos"]:
        suyas = {e for b in c["libros"] for e in etiquetas_de.get(b, [])}
        por_concepto[c["termino"]] = suyas
        for e in suyas:
            cuenta[e] = cuenta.get(e, 0) + 1

    temas = [e for e, _ in sorted(cuenta.items(), key=lambda x: (-x[1], x[0]))[:tope_temas]]
    conceptos = [dict(c, tema=False) for c in g["conceptos"]]
    conceptos += [{"termino": e, "veces": cuenta[e], "tema": True, "definiciones": [], "lugares": [],
                   "etiquetas": [], "libros": [], "nlibros": 0, "otros": 0} for e in temas]
    relaciones = [dict(r) for r in g["relaciones"]]
    vivos = set(temas)
    for termino, suyas in por_concepto.items():
        for e in sorted(suyas & vivos):
            relaciones.append({"de": termino, "tipo": "se_estudia_en", "a": e, "libros": []})
    return {"conceptos": conceptos, "relaciones": relaciones, "temas": len(temas),
            "sesiones": g.get("sesiones", 0), "libros": g.get("libros", 0), "etiquetas": g.get("etiquetas", [])}


def filtrar(red: dict, texto: str) -> dict:
    """La red reducida a lo que casa con `texto` **y sus vecinos** (§9.22, pedido del autor).

    Los vecinos entran porque un nodo solo no dice nada: lo que explica un concepto es con quién se une. Lo que casa
    se marca `casa: True`, para que el grafo lo encienda y deje el contexto en segundo plano. Sin texto, la red
    entera; si nada casa, una red vacía con `nada: True`, que la vista convierte en un aviso."""
    q = _clave_texto(texto)
    total = len(red["conceptos"])            # nodos del mapa entero: conceptos y temas, que es lo que se compara
    if not q:
        return dict(red, filtro="", nada=False, total=total, casan=total)
    casan = {c["termino"] for c in red["conceptos"] if q in _clave_texto(c["termino"])}
    if not casan:
        return dict(red, conceptos=[], relaciones=[], filtro=texto, nada=True, total=total, casan=0)
    vecinos = set()
    for r in red["relaciones"]:
        if r["de"] in casan:
            vecinos.add(r["a"])
        if r["a"] in casan:
            vecinos.add(r["de"])
    dentro = casan | vecinos
    conceptos = [dict(c, casa=c["termino"] in casan) for c in red["conceptos"] if c["termino"] in dentro]
    relaciones = [dict(r) for r in red["relaciones"] if r["de"] in dentro and r["a"] in dentro]
    return dict(red, conceptos=conceptos, relaciones=relaciones, filtro=texto, nada=False,
                total=total, casan=len(casan))


def cobertura(libros: list[dict], mapa: dict | None = None, materias: dict | None = None) -> dict:
    """{temas: [ … ], libros, leidos, en_curso, sin_abrir, conceptos}: dónde estoy y qué me falta (2026-11-24).

    `libros` son los de `catalogo.leer` (etiquetas del vocabulario cerrado y lectura de KOReader); `mapa`, el de
    `mapa_global` (si no se da, se lee). Por tema: cuántos libros tiene, cuántos leídos, en curso y sin abrir, y
    cuántos conceptos del mapa salieron de sus libros. Los temas van de menos a más estudiado (el que más libros sin
    abrir tiene, primero), que es el orden en que esto se mira."""
    g = mapa if mapa is not None else mapa_global()
    de_materia = materias if materias is not None else materias_por_libro()
    de_concepto: dict[int, int] = {}
    for c in g["conceptos"]:
        for b in c["libros"]:
            de_concepto[b] = de_concepto.get(b, 0) + 1

    temas: dict[str, dict] = {}
    total = {LEIDO: 0, EN_CURSO: 0, SIN_ABRIR: 0}
    for libro in libros:
        estado = estado_lectura(libro)
        total[estado] += 1
        b = _entero(libro.get("id"))
        conceptos = de_concepto.get(b, 0)
        suyas = de_materia.get(b) or []
        for etiqueta in libro.get("etiquetas") or []:
            t = temas.setdefault(etiqueta, {"tema": etiqueta, "libros": 0, LEIDO: 0, EN_CURSO: 0, SIN_ABRIR: 0,
                                            "conceptos": 0, "con_materias": 0, "_materias": {}})
            t["libros"] += 1
            t[estado] += 1
            t["conceptos"] += conceptos
            if suyas:
                t["con_materias"] += 1
                for nombre in suyas:
                    t["_materias"][nombre] = t["_materias"].get(nombre, 0) + 1

    for t in temas.values():                 # las tres materias que más se repiten: de qué trata el tema según OpenAlex
        t["materias"] = [n for n, _ in sorted(t.pop("_materias").items(), key=lambda x: (-x[1], x[0]))[:3]]
    lista = sorted(temas.values(), key=lambda t: (-t[SIN_ABRIR], -t["libros"], t["tema"]))
    return {"temas": lista, "libros": len(libros), LEIDO: total[LEIDO], EN_CURSO: total[EN_CURSO],
            SIN_ABRIR: total[SIN_ABRIR], "conceptos": len(g["conceptos"]),
            "con_materias": sum(1 for l in libros if de_materia.get(_entero(l.get("id"))))}
