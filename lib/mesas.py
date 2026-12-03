#!/usr/bin/env python3
"""lib/mesas.py — las mesas de trabajo propias (decisiones §9.25): el ÚNICO escritor de `<datos>/biblioteca/mesas/`.

Una mesa de trabajo es el puñado de obras que un trabajo tiene abiertas sobre el escritorio. El nivel A de §9.24 dio
la mesa que un escrito ya declara (`lib/consulta.py fuentes`, su `fuentes/fuentes.yml`); esta es la que el autor arma a
mano cuando lo que estudia todavía no es el `.bib` de ningún escrito: las normas de un proyecto de ley, lo elegido en
el catálogo, un `.bib` ajeno que hay que leer antes de citarlo.

Dónde vive, y por qué fuera del repo: `$XDG_DATA_HOME/biblioteca/mesas/<slug>.yml` (o `MESAS_DIR`), junto a la base de
lectura y la de repaso. Son datos del autor —una mesa puede nombrar obras del despacho— y este repo es público
(normativa 6.1): una mesa no entra en git. La guarda de rutas es la de la base de lectura (`comprobar_ruta`: nunca una
base ni una carpeta de Calibre o de Zotero) más una regla propia: tampoco dentro de este repo.

No es una puerta (§2.5) y no quiere serlo: una mesa guarda referencias, no archivos ni metadatos. Solo `calibre_id`, la
clave para citar y el porqué; **ninguna ruta física** (las da el índice al leer, como en `fuentes`), ningún campo de
Calibre ni de Zotero. Por eso este archivo se queda dentro del barrido de `tests/calibre/test_puerta.py` en vez de
entrar en su lista `PROPIAS`: no abre SQLite, así que el barrido no tiene nada que perdonarle y sí algo que vigilar.

Las cuatro entradas (decididas con el autor el 2026-12-01):
  --ids 11285,11286        lo elegido en el catálogo de Biblioteca Studio
  --bib <ruta.bib>         un `.bib` propio o ajeno, por la clave de Better BibTeX contra el índice (ni red ni títulos)
  --manifiesto <ruta.tsv>  un manifiesto de normas (`manifiestos/marco_legal/`), por el nombre del archivo en los ledgers
  --escrito <carpeta>      el `fuentes.yml` de un escrito, con su `uso` y su `nota`
Lo que una entrada no resuelve no se inventa: sale en `sin_resolver` con su porqué y no entra en la mesa. Una norma que
el manifiesto declara y la biblioteca no tiene todavía es trabajo del Método Documental, no una cita.

Simular es la regla (normativa 5.10): sin `--aplicar` nada se escribe y la salida es el plan. Una mesa que ya existe no
se pisa: `crear` falla y manda a `anadir` o a `--rehacer`. No hay respaldo junto a la mesa (los respaldos van al SSD o
a ninguna parte): la red de seguridad es que toda mesa se rehace con la orden que la creó, y que quitar y borrar simulan.

    python3 lib/mesas.py listar
    python3 lib/mesas.py ver <slug>
    python3 lib/mesas.py crear <slug> --titulo "…" (--ids … | --bib … | --manifiesto … | --escrito …) [--nota …] [--rehacer] [--aplicar]
    python3 lib/mesas.py anadir <slug> (--ids … | --bib … | --manifiesto … | --escrito …) [--aplicar]
    python3 lib/mesas.py editar <slug> <calibre_id> --uso "arts. 13 a 17" [--nota …] [--aplicar]   # el porqué, a mano
    python3 lib/mesas.py heredar <slug> [--de <escrito>] [--aplicar]   # el porqué que ya escribió un escrito, para lo vacío
    python3 lib/mesas.py quitar <slug> --ids 11285 [--aplicar]
    python3 lib/mesas.py borrar <slug> [--aplicar]
  Las leen `lib/consulta.py mesas` y `lib/consulta.py mesa <slug>`, que las resuelven contra el índice con la MISMA
  forma que `fuentes`: Ñawinchay y LaTeX Studio no distinguen una mesa propia de la mesa de un escrito.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
import unicodedata
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))
if str(RAIZ / "lib") not in sys.path:
    sys.path.insert(0, str(RAIZ / "lib"))

from lectura_base.lib.base import RutaProhibida, comprobar_ruta, env  # noqa: E402  (la misma guarda que la base de lectura)

__all__ = ["RutaProhibida", "carpeta_mesas", "comprobar_carpeta", "slug", "listar", "leer", "guardar",
           "crear", "anadir", "editar", "quitar", "borrar", "heredar", "porques_declarados",
           "desde_ids", "desde_bib", "desde_manifiesto", "desde_escrito"]

CAMPOS_OBRA = ("calibre_id", "clave_bibtex", "titulo", "uso", "nota", "anexo", "heredado", "anadida")
ORIGENES = ("catalogo", "bib", "manifiesto", "escrito", "mano")
# el tipo agrupa la columna de quien lee (§9.26): los seis de `proyecto.yaml` más los que solo una mesa puede ser
TIPOS = ("tesis", "monografia", "ensayo", "articulo", "informe", "libro", "normas", "lectura")
TIPO_DE_FAMILIA = {"reports": "informe", "theses": "tesis", "monographs": "monografia", "essays": "ensayo",
                   "articles": "articulo", "books": "libro"}
# el nombre del archivo en el ledger de ingesta lleva a su libro; `retirado` no entra en una mesa
ESTADOS_FUERA = ("retirado",)


def carpeta_mesas() -> Path:
    """`MESAS_DIR` si viene en el entorno; si no, `$XDG_DATA_HOME/biblioteca/mesas/` (junto a lectura y repaso)."""
    if os.environ.get("MESAS_DIR"):
        return Path(os.environ["MESAS_DIR"]).expanduser()
    datos = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return datos / "biblioteca" / "mesas"


def comprobar_carpeta(carpeta: Path | None = None) -> Path:
    """La carpeta de las mesas, resuelta, si puede guardarlas. `RutaProhibida` si es (o está dentro de) una base o una
    carpeta de Calibre o de Zotero —la guarda de la base de lectura— o si está dentro de este repo, que es público."""
    real = comprobar_ruta(Path(carpeta or carpeta_mesas()))     # Calibre y Zotero: solo los escribe la puerta
    repo = Path(os.path.realpath(RAIZ))
    if real == repo or repo in real.parents:
        raise RutaProhibida(f"{real} está dentro de {repo}: una mesa puede nombrar obras del despacho y el repo es público")
    return real


def slug(texto: str) -> str:
    """Un nombre de archivo estable y sin tildes para la mesa; «» si no queda nada que nombrar."""
    s = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:60].strip("-")


def tipo_de_escrito(carpeta) -> str:
    """El `tipo` que declara el `proyecto.yaml` de un escrito (tesis · monografia · ensayo · articulo · informe ·
    libro); si no lo declara, el de su familia de carpetas; «» si no hay ni lo uno ni lo otro."""
    import yaml
    p = Path(carpeta).expanduser().resolve()
    try:
        ficha = yaml.safe_load((p / "proyecto.yaml").read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        ficha = {}
    return str(ficha.get("tipo") or TIPO_DE_FAMILIA.get(p.parent.name, ""))


def _ruta(nombre: str) -> Path:
    s = slug(nombre)
    if not s:
        raise ValueError(f"«{nombre}» no da un nombre de mesa")
    return carpeta_mesas() / f"{s}.yml"


# ------------------------------------------------------------------------------------------------------------- leer
def _indice() -> dict:
    """El índice compartido, en solo lectura (como `lib/consulta.py`: si no está, se arma en memoria)."""
    import indice
    ruta = indice.ruta_indice()
    if ruta.is_file():
        return json.loads(ruta.read_text(encoding="utf-8"))
    return indice.construir()


def _por_clave(ind: dict) -> dict[str, int]:
    """{clave de Better BibTeX → calibre_id}: una búsqueda de diccionario, sin red."""
    return {d["clave"]: int(bid) for bid, d in (ind.get("libros") or {}).items() if d.get("clave")}


def _normal(t: str) -> str:
    """El título sin tildes, sin mayúsculas y sin puntuación: la misma identidad que usa `buscar` del índice."""
    s = unicodedata.normalize("NFKD", str(t)).encode("ascii", "ignore").decode().lower()
    return " ".join(re.sub(r"[^a-z0-9]+", " ", s).split())


def _por_titulo(ind: dict) -> dict[str, list[int]]:
    """{título normalizado → [calibre_id]}. Una lista, no un número: dos obras pueden llamarse igual, y entonces no se
    elige ninguna (se informa). Emparejar títulos exactos no es adivinar; adivinar sería elegir el más parecido."""
    salida: dict[str, list[int]] = {}
    for bid, d in (ind.get("libros") or {}).items():
        clave = _normal(d.get("titulo", ""))
        if clave:
            salida.setdefault(clave, []).append(int(bid))
    return salida


def leer(nombre: str) -> dict | None:
    """La mesa tal como está guardada, o None si no existe.

    Un campo vacío no se guarda (`guardar` solo escribe lo que tiene valor, para que el YAML se lea y se edite a mano),
    así que los campos de una obra se leen con `.get` y no con `[…]`: una obra sin porqué no trae la clave `uso`."""
    import yaml
    ruta = _ruta(nombre)
    if not ruta.is_file():
        return None
    try:
        d = yaml.safe_load(ruta.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError) as e:
        raise ValueError(f"{ruta.name} no se puede leer: {e}") from e
    d["mesa"] = d.get("mesa") or slug(nombre)
    d["obras"] = [o for o in (d.get("obras") or []) if isinstance(o, dict)]
    return d


def listar() -> list[dict]:
    """Las mesas guardadas, la última tocada primero: su nombre, título, tipo, cuántas obras y de dónde salieron.

    Una mesa que no se puede leer **sale igual**, con `error` y cero obras: es un YAML editable a mano, y saltársela en
    silencio hacía que una mesa mal escrita simplemente no existiera, sin aviso en ninguna parte."""
    carpeta = carpeta_mesas()
    salida = []
    for ruta in sorted(carpeta.glob("*.yml")) if carpeta.is_dir() else []:
        try:
            m = leer(ruta.stem) or {}
        except ValueError as e:     # un YAML roto a mano dejaba la mesa sin existir y sin aviso (Ñawinchay, 2026-12-02)
            salida.append({"mesa": ruta.stem, "titulo": ruta.stem, "tipo": "", "obras": 0, "origen": "", "nota": "",
                           "escrito": "", "creada": "", "actualizada": "", "error": str(e)})
            continue
        salida.append({"mesa": m.get("mesa") or ruta.stem, "titulo": str(m.get("titulo") or ruta.stem),
                       "tipo": str(m.get("tipo") or ""), "obras": len(m.get("obras") or []),
                       "origen": str(m.get("origen") or ""),
                       "nota": str(m.get("nota") or ""), "escrito": str(m.get("escrito") or ""),
                       "creada": str(m.get("creada") or ""), "actualizada": str(m.get("actualizada") or ""),
                       "error": ""})
    salida.sort(key=lambda m: (m["actualizada"], m["mesa"]), reverse=True)
    return salida


# ----------------------------------------------------------------------------------------------- las cuatro entradas
def porques_declarados() -> dict[int, list[dict]]:
    """{calibre_id: [{proyecto, uso}]}: el porqué que algún escrito ya declaró de cada obra, de UNA sola pasada por los
    `fuentes/fuentes.yml` de escritura, los escritos más nuevos primero.

    La pasada vive aquí y no en `lib/consulta.py usos`, que responde lo mismo libro por libro: `consulta` carga a `mesas`
    y no al revés, así que importarlo sería un círculo. Y libro por libro serían 19 recorridos de 91 escritos. SOLO LEE."""
    import yaml
    raiz = Path(os.environ.get("WRITING_DIR") or env("WRITING_DIR") or "")
    salida: dict[int, list[dict]] = {}
    if not raiz.is_dir():
        return salida
    for fam in TIPO_DE_FAMILIA:
        for y in sorted((raiz / fam).glob("*/fuentes/fuentes.yml")):
            try:
                data = yaml.safe_load(y.read_text(encoding="utf-8")) or {}
            except (OSError, yaml.YAMLError):
                continue
            proyecto = f"{fam}/{y.parent.parent.name}"
            for e in (data.get("fuentes") or []):
                if not isinstance(e, dict):
                    continue
                v, uso = str(e.get("calibre_id") or "").strip(), str(e.get("uso") or "").strip()
                if v.isdigit() and uso:
                    salida.setdefault(int(v), []).append({"proyecto": proyecto, "uso": uso})
    for lista in salida.values():      # el nombre de un escrito empieza por su fecha: el más nuevo, primero
        lista.sort(key=lambda c: c["proyecto"].rsplit("/", 1)[-1], reverse=True)
    return salida


def _porque_para(candidatos: list[dict], escrito: str = "") -> tuple[str, str, list[str]]:
    """(uso, de qué escrito salió, los porqués en disputa). Por orden: el del escrito al que sirve la mesa, si lo
    declara; si no, el único porqué distinto que haya (que varios escritos digan lo mismo no es una disputa); y si hay
    varios distintos, ninguno —se informan y la obra entra sin porqué, porque elegir uno sería inventarle al autor una
    razón que él escribió para otro trabajo—."""
    if not candidatos:
        return "", "", []
    if escrito:
        suyo = next((c for c in candidatos if escrito.endswith(c["proyecto"])), None)
        if suyo:
            return suyo["uso"], suyo["proyecto"], []
    distintos = list(dict.fromkeys(c["uso"] for c in candidatos))
    if len(distintos) == 1:
        return candidatos[0]["uso"], candidatos[0]["proyecto"], []
    return "", "", distintos


def _obra(cid, clave="", titulo="", uso="", nota="", anexo="", heredado="") -> dict:
    return {"calibre_id": int(cid), "clave_bibtex": str(clave or ""), "titulo": str(titulo or ""),
            "uso": str(uso or ""), "nota": str(nota or ""), "anexo": str(anexo or ""),
            "heredado": str(heredado or ""), "anadida": date.today().isoformat()}


def desde_ids(ids, escrito: str = "", heredar: bool = True) -> tuple[list[dict], list[dict]]:
    """Lo elegido en el catálogo de Biblioteca Studio: una lista de `calibre_id`.

    Hereda el porqué (pedido del autor, 2026-12-02, §9.27): era la única de las cuatro entradas que lo perdía, y para
    muchas obras ya está escrito en el `fuentes.yml` de algún escrito suyo. La obra entra con ese `uso` y con `heredado`
    diciendo de dónde salió, para que no parezca escrito a mano para esta mesa. Una obra cuyo porqué está en disputa
    entra sin él y la disputa sale en el plan (`_disputa`, que no llega al YAML: `guardar` solo escribe CAMPOS_OBRA)."""
    ind = _indice()
    libros = ind.get("libros") or {}
    porques = porques_declarados() if heredar else {}
    dentro, fuera = [], []
    for v in ids:
        s = str(v).strip()
        if not s.isdigit():
            fuera.append({"referencia": s, "porque": "no es un número de libro"})
            continue
        d = libros.get(s)
        if not d:
            fuera.append({"referencia": s, "porque": "no está en el índice de la biblioteca"})
            continue
        uso, de_donde, disputa = _porque_para(porques.get(int(s), []), escrito)
        o = _obra(int(s), d.get("clave", ""), d.get("titulo", ""), uso=uso, heredado=de_donde)
        if disputa:
            o["_disputa"] = disputa
        dentro.append(o)
    return dentro, fuera


def desde_bib(ruta) -> tuple[list[dict], list[dict]]:
    """Un `.bib`: cada entrada se resuelve por su clave de Better BibTeX contra el índice (la misma gramática que
    `ingesta/lib/desde_bib.entradas`). Lo que no está en la biblioteca se informa con su título y no entra: es trabajo
    del Método Documental, no una cita. Si la clave del `.bib` no es la de Zotero, se guarda la de Zotero (manda, §1.6)
    y la del `.bib` queda en la nota, para no perder el rastro.

    Dos pasos, porque la clave sola no basta: un `.bib` exportado de Zotero trae claves de Better BibTeX y resuelve
    entero, pero un `.bib` que generó el manifiesto de un escrito trae las suyas y no resuelve ninguna (las 6 fuentes
    del informe del Senado, 2026-12-01). Entonces se prueba el título normalizado contra el índice: si hay UNA obra con
    ese título, entra con la nota de que vino por el título; si hay varias, o ninguna, se informa y no entra. Esto es un
    puente, no la cura: la cura es decidir el pendiente de las claves (regenerar los `.bib` con las de Zotero o retirar
    `manifiesto bib`)."""
    p = Path(ruta).expanduser()
    if not p.is_file():
        raise ValueError(f"{p} no existe")
    texto = p.read_text(encoding="utf-8", errors="replace")
    ind = _indice()
    por_clave = _por_clave(ind)
    plegado = {k.lower(): v for k, v in por_clave.items()}
    por_titulo = _por_titulo(ind)
    libros = ind.get("libros") or {}
    dentro, fuera = [], []
    for _tipo, clave, campos in re.findall(r"@(\w+)\{([^,]+),(.*?)\n\}", texto, re.S):
        clave = clave.strip()
        f = {k.lower(): v for k, v in re.findall(r"(\w+)\s*=\s*[{\"](.+?)[}\"],?\n", campos + "\n")}
        titulo = re.sub(r"[{}]", "", f.get("title", "")).strip()
        cid = por_clave.get(clave) or plegado.get(clave.lower())
        por_su_titulo = False
        if not cid and titulo:
            iguales = por_titulo.get(_normal(titulo)) or []
            if len(iguales) == 1:
                cid, por_su_titulo = iguales[0], True
            elif len(iguales) > 1:
                fuera.append({"referencia": clave, "titulo": titulo,
                              "porque": f"su clave no está en la biblioteca y {len(iguales)} obras llevan ese mismo título"})
                continue
        if not cid:
            fuera.append({"referencia": clave, "titulo": titulo,
                          "porque": "su clave no está en la biblioteca y ningún título coincide"})
            continue
        suya = (libros.get(str(cid)) or {}).get("clave", "")
        nota = f"por el título; la clave del .bib ({clave}) no es la de Zotero" if por_su_titulo else (
            f"del .bib: {clave}" if suya and suya != clave else "")
        dentro.append(_obra(cid, suya or clave, (libros.get(str(cid)) or {}).get("titulo", "") or titulo, nota=nota))
    return dentro, fuera


def _rutas_ledgers() -> tuple[Path, Path]:
    """(ingesta, descargas): los dos ledgers que llevan de un archivo del manifiesto a su libro. Una sola función para
    que las pruebas trabajen sobre ledgers de juguete y nunca sobre los del repo."""
    return RAIZ / "ingesta" / "ingesta.tsv", RAIZ / "fuentes_descargadas.tsv"


def _ledger(ruta: Path) -> list[dict]:
    if not ruta.is_file():
        return []
    with ruta.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


COLUMNAS_MANIFIESTO = ("carpeta", "archivo", "url", "fuente", "nota")


def _filas_manifiesto(ruta: Path) -> list[dict]:
    """Las filas de un manifiesto de normas, lleve cabecera o no: `manifiestos/marco_legal/manifiesto.tsv` la lleva y
    sus parciales no (su primera línea ya es dato), con las mismas cinco columnas. Si la primera línea no nombra la
    columna `archivo`, se leen con los nombres fijos para no perder esa fila."""
    with ruta.open(encoding="utf-8", newline="") as f:
        primera = f.readline()
        f.seek(0)
        if "archivo" in [c.strip() for c in primera.split("\t")]:
            return list(csv.DictReader(f, delimiter="\t"))
        return list(csv.DictReader(f, delimiter="\t", fieldnames=list(COLUMNAS_MANIFIESTO)))


def desde_manifiesto(ruta) -> tuple[list[dict], list[dict]]:
    """Un manifiesto de normas (`manifiestos/marco_legal/manifiesto.tsv` y sus parciales: carpeta, archivo, url, fuente,
    nota). El manifiesto es dato de descarga y no lleva `calibre_id`: el puente es el nombre del archivo en
    `ingesta/ingesta.tsv` (190 de las 195 filas del manifiesto llegan así; por sha256, solo 1, porque el ledger de
    descargas es más joven que el manifiesto). Una norma ya catalogada entra con el título que le puso la catalogación;
    lo que no está catalogado todavía se informa."""
    p = Path(ruta).expanduser()
    if not p.is_file():
        raise ValueError(f"{p} no existe")
    filas = _filas_manifiesto(p)
    if filas and "archivo" not in filas[0]:
        raise ValueError(f"{p.name} no parece un manifiesto de normas (sin columna «archivo»)")
    ruta_ingesta, ruta_descargas = _rutas_ledgers()
    ingesta = _ledger(ruta_ingesta)
    por_nombre, por_sha = {}, {}
    for i in ingesta:
        if not (i.get("calibre_id") or "").strip().isdigit() or (i.get("estado") or "") in ESTADOS_FUERA:
            continue
        if i.get("origen"):
            por_nombre.setdefault(Path(i["origen"]).name, i)
        if i.get("sha256"):
            por_sha.setdefault(i["sha256"], i)
    sha_de = {Path(d["archivo"]).name: d.get("sha256", "") for d in _ledger(ruta_descargas) if d.get("archivo")}
    libros = (_indice().get("libros") or {})       # la clave para citar y el título los manda la biblioteca, no el ledger
    dentro, fuera = [], []
    for fila in filas:
        archivo = Path(str(fila.get("archivo") or "")).name
        if not archivo:
            continue
        i = por_nombre.get(archivo) or por_sha.get(sha_de.get(archivo, ""))
        referencia = str(fila.get("nota") or "")[:80] or archivo
        if not i:
            fuera.append({"referencia": archivo, "titulo": referencia, "porque": "todavía no está catalogada (paso 02 del Método Documental)"})
            continue
        cid = int(i["calibre_id"])
        d = libros.get(str(cid))
        if not d:
            fuera.append({"referencia": archivo, "titulo": i.get("titulo", "") or referencia,
                          "porque": f"la catalogación la dejó en {cid}, pero ese libro ya no está en la biblioteca"})
            continue
        nota = " · ".join(x for x in (str(fila.get("fuente") or ""), str(fila.get("nota") or "")) if x)[:200]
        dentro.append(_obra(cid, d.get("clave", ""), d.get("titulo", "") or i.get("titulo", ""), nota=nota))
    return dentro, fuera


def desde_escrito(carpeta) -> tuple[list[dict], list[dict]]:
    """El `fuentes.yml` de un escrito: su mesa de trabajo tal como la armó quien escribe, con el `uso` y la `nota` de
    cada obra (lo mismo que publica `lib/consulta.py fuentes`, pero guardado para poder seguir añadiendo).

    Lo que no está en Calibre no entra (pedido del autor, 2026-12-01): ni lo declarado sin `calibre_id` —un documento
    que todavía va por el paso 02 del Método Documental— ni lo que lleva número pero el índice ya no tiene. A diferencia
    de `fuentes`, que lo publica con `falta: true` porque su trabajo es decir la verdad sobre el manifiesto, una mesa es
    para abrir y leer: una obra que no se puede abrir no es una obra sobre la mesa. Se informa, eso sí, y se conserva la
    `clave_bibtex` del escrito tal cual (aquí no se corrige su `.bib`)."""
    import yaml
    p = Path(carpeta).expanduser().resolve()
    y = p / "fuentes" / "fuentes.yml"
    if not y.is_file():
        raise ValueError(f"{p} no declara fuentes (sin fuentes/fuentes.yml)")
    try:
        data = yaml.safe_load(y.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError) as e:
        raise ValueError(f"{y} no se puede leer: {e}") from e
    libros = _indice().get("libros") or {}
    dentro, fuera = [], []
    for e in (data.get("fuentes") or []):
        if not isinstance(e, dict):
            continue
        v = str(e.get("calibre_id") or "").strip()
        if not v.isdigit():
            fuera.append({"referencia": str(e.get("origen") or e.get("titulo") or "?"), "titulo": str(e.get("titulo") or ""),
                          "porque": "el escrito la declara sin calibre_id (todavía no está en la biblioteca)"})
            continue
        if v not in libros:
            fuera.append({"referencia": v, "titulo": str(e.get("titulo") or ""),
                          "porque": "el escrito la declara, pero ese libro ya no está en la biblioteca"})
            continue
        dentro.append(_obra(int(v), e.get("clave_bibtex", ""), e.get("titulo", ""), e.get("uso", ""),
                            e.get("nota", ""), e.get("anexo", "")))
    return dentro, fuera


# ----------------------------------------------------------------------------------------------------- escribir (1)
def guardar(mesa: dict, aplicar: bool = False) -> Path:
    """El ÚNICO escritor. Comprueba la carpeta (nunca Calibre, nunca Zotero, nunca este repo), y solo con `aplicar`
    escribe el YAML. Ninguna ruta física entra en el archivo: la mesa guarda referencias."""
    import yaml
    carpeta = comprobar_carpeta()
    ruta = carpeta / f"{mesa['mesa']}.yml"
    if not aplicar:
        return ruta
    carpeta.mkdir(parents=True, exist_ok=True)
    orden = ("mesa", "titulo", "tipo", "creada", "actualizada", "origen", "escrito", "nota", "obras")
    limpia = {k: mesa[k] for k in orden if mesa.get(k) not in (None, "", [])}
    limpia["obras"] = [{k: o[k] for k in CAMPOS_OBRA if o.get(k) not in (None, "")} for o in mesa.get("obras") or []]
    ruta.write_text(yaml.safe_dump(limpia, allow_unicode=True, sort_keys=False, width=120), encoding="utf-8")
    return ruta


def _unir(obras: list[dict], nuevas: list[dict]) -> tuple[list[dict], int, int]:
    """Las nuevas al final, en su orden; una obra que ya está en la mesa no se duplica ni pierde su `uso`."""
    ya = {o.get("calibre_id") for o in obras}
    unidas, repetidas = list(obras), 0
    for o in nuevas:
        if o["calibre_id"] in ya:
            repetidas += 1
            continue
        ya.add(o["calibre_id"])
        unidas.append(o)
    return unidas, len(nuevas) - repetidas, repetidas


def _plan(accion: str, mesa: dict, ruta: Path, aplicado: bool, **extra) -> dict:
    return {"accion": accion, "mesa": mesa["mesa"], "titulo": mesa.get("titulo", ""), "aplicado": aplicado,
            "obras": len(mesa.get("obras") or []), "archivo": str(ruta), **extra}


def _heredado_en(obras: list[dict]) -> dict:
    """Lo que el plan cuenta de la herencia: cuántos porqués se heredaron y cuáles quedaron en disputa."""
    return {"heredadas": sum(1 for o in obras if o.get("heredado")),
            "en_disputa": [{"calibre_id": o.get("calibre_id"), "porques": o["_disputa"]} for o in obras if o.get("_disputa")]}


def crear(nombre: str, titulo: str = "", nuevas=None, sin_resolver=None, origen: str = "mano", nota: str = "",
          escrito: str = "", tipo: str = "", rehacer: bool = False, aplicar: bool = False) -> dict:
    """Una mesa nueva. Si ya existe, falla y manda a `anadir` (o `--rehacer`, que la reemplaza entera)."""
    s = slug(nombre)
    if not s:
        raise ValueError(f"«{nombre}» no da un nombre de mesa")
    hoy = date.today().isoformat()
    antes = leer(s)
    if antes and not rehacer:
        raise ValueError(f"la mesa «{s}» ya existe con {len(antes.get('obras') or [])} obras: usa «anadir» o --rehacer")
    obras, anadidas, repetidas = _unir([], list(nuevas or []))   # una sola regla de duplicados, aquí y en `anadir`
    mesa = {"mesa": s, "titulo": titulo or (antes or {}).get("titulo") or nombre, "creada": (antes or {}).get("creada") or hoy,
            "actualizada": hoy, "origen": origen if origen in ORIGENES else "mano", "escrito": escrito,
            "tipo": tipo if tipo in TIPOS else (antes or {}).get("tipo", ""), "nota": nota, "obras": obras}
    ruta = guardar(mesa, aplicar)
    return _plan("crear" if not antes else "rehacer", mesa, ruta, aplicar, anadidas=anadidas,
                 ya_estaban=repetidas, sin_resolver=list(sin_resolver or []), **_heredado_en(mesa["obras"]))


def anadir(nombre: str, nuevas=None, sin_resolver=None, aplicar: bool = False) -> dict:
    """Más obras a una mesa que ya existe, al final y sin duplicar."""
    mesa = leer(nombre)
    if mesa is None:
        raise ValueError(f"no hay ninguna mesa «{slug(nombre)}»: créala con «crear»")
    mesa["obras"], anadidas, repetidas = _unir(mesa.get("obras") or [], list(nuevas or []))
    mesa["actualizada"] = date.today().isoformat()
    ruta = guardar(mesa, aplicar)
    return _plan("anadir", mesa, ruta, aplicar, anadidas=anadidas, ya_estaban=repetidas,
                 sin_resolver=list(sin_resolver or []), **_heredado_en(mesa["obras"]))


def editar(nombre: str, calibre_id, uso=None, nota=None, aplicar: bool = False) -> dict:
    """Cambia el porqué (`uso`) o la `nota` de UNA obra que ya está en la mesa, sin tocar nada más (§9.28).

    Faltaba una puerta para esto y era la última: `anadir` no pisa una obra que ya está —y hace bien, `_unir` protege el
    porqué que el autor escribió— y `crear --rehacer` rehace la mesa entera y se lleva todos los porqués por delante. Sin
    esta orden, Ñawinchay no puede ofrecer editar el porqué de una fila, porque desde §2.21 de su repo escribe solo por
    esta CLI. Y hace falta de verdad: las 6 obras del núcleo de la mesa de derechos de los estudiantes no las declara
    ningún escrito —ese trabajo todavía no existe como escrito—, así que para ellas no hay nada que heredar y el porqué lo
    tiene que escribir él.

    Un porqué escrito a mano deja de ser prestado: `heredado` se borra, o la ventana seguiría diciendo que ese porqué es
    de otro escrito. `--uso ""` lo vacía; no pasarlo no lo toca. Simula sin `--aplicar`, y si nada cambia no escribe."""
    mesa = leer(nombre)
    if mesa is None:
        raise ValueError(f"no hay ninguna mesa «{slug(nombre)}»")
    v = str(calibre_id).strip()
    if not v.isdigit():
        raise ValueError(f"«{calibre_id}» no es un número de libro")
    obra = next((o for o in mesa.get("obras") or [] if o.get("calibre_id") == int(v)), None)
    if obra is None:
        raise ValueError(f"el libro {v} no está en la mesa «{mesa['mesa']}»: ponlo primero con «anadir»")
    cambios = {}
    if uso is not None and str(uso) != str(obra.get("uso") or ""):
        obra["uso"], obra["heredado"] = str(uso), ""      # escrito a mano: ya no es el porqué de otro escrito
        cambios["uso"] = str(uso)
    if nota is not None and str(nota) != str(obra.get("nota") or ""):
        obra["nota"] = str(nota)
        cambios["nota"] = str(nota)
    if cambios:
        mesa["actualizada"] = date.today().isoformat()
    ruta = guardar(mesa, aplicar and bool(cambios))
    return _plan("editar", mesa, ruta, aplicar and bool(cambios), calibre_id=int(v), cambios=cambios,
                 titulo_obra=str(obra.get("titulo") or ""), sin_resolver=[])


def quitar(nombre: str, ids, aplicar: bool = False) -> dict:
    """Quita obras de la mesa por su `calibre_id`; simula sin `--aplicar`."""
    mesa = leer(nombre)
    if mesa is None:
        raise ValueError(f"no hay ninguna mesa «{slug(nombre)}»")
    fuera = {int(str(v).strip()) for v in ids if str(v).strip().isdigit()}
    quedan = [o for o in mesa.get("obras") or [] if o.get("calibre_id") not in fuera]
    quitadas = len(mesa.get("obras") or []) - len(quedan)
    mesa["obras"] = quedan
    mesa["actualizada"] = date.today().isoformat()
    ruta = guardar(mesa, aplicar)
    return _plan("quitar", mesa, ruta, aplicar, quitadas=quitadas, sin_resolver=[])


def heredar(nombre: str, de: str = "", aplicar: bool = False) -> dict:
    """Rellena el `uso` vacío de una mesa que ya existe con el que algún escrito ya declaró (§9.27).

    Para las mesas armadas con `--ids` antes de que la herencia existiera, y para las de un manifiesto de normas, cuyas
    obras suelen estar citadas en algún informe con el artículo que de verdad importa. **Nunca pisa un porqué escrito a
    mano**: solo rellena lo vacío. Lo que está en disputa entre dos escritos se informa y se queda vacío. Simula sin
    `--aplicar`.

    `de` es el escrito del que se quiere el porqué, y hace falta más de lo que parecía: medido el 2026-12-02 sobre las
    mesas del autor, 36 obras tenían porqués distintos en dos o más escritos —12 de las 19 de la mesa de derechos de los
    estudiantes—, así que sin decir de cuál la herencia casi no da nada. Con `de`, el de ese escrito gana y deja de haber
    disputa; sin él, manda el del escrito al que sirve la mesa, si lo sirve."""
    mesa = leer(nombre)
    if mesa is None:
        raise ValueError(f"no hay ninguna mesa «{slug(nombre)}»")
    porques = porques_declarados()
    escrito = de or str(mesa.get("escrito") or "")
    for o in mesa.get("obras") or []:
        if str(o.get("uso") or "").strip():
            continue                       # lo que el autor escribió manda sobre lo heredado
        uso, de_donde, disputa = _porque_para(porques.get(o.get("calibre_id"), []), escrito)
        if uso:
            o["uso"], o["heredado"] = uso, de_donde
        elif disputa:
            o["_disputa"] = disputa
    mesa["actualizada"] = date.today().isoformat()
    ruta = guardar(mesa, aplicar)
    return _plan("heredar", mesa, ruta, aplicar, sin_resolver=[], **_heredado_en(mesa["obras"]))


def borrar(nombre: str, aplicar: bool = False) -> dict:
    """Borra la mesa entera; simula sin `--aplicar`."""
    mesa = leer(nombre)
    if mesa is None:
        raise ValueError(f"no hay ninguna mesa «{slug(nombre)}»")
    ruta = comprobar_carpeta() / f"{mesa['mesa']}.yml"
    if aplicar and ruta.is_file():
        ruta.unlink()
    return _plan("borrar", mesa, ruta, aplicar, quitadas=len(mesa.get("obras") or []), sin_resolver=[])


# ------------------------------------------------------------------------------------------------------------- CLI
def _entrada(a, contexto: str = "") -> dict:
    """{obras, fuera, origen, escrito, tipo} de la única entrada que trae la orden. El tipo se deduce de la entrada
    —un manifiesto de normas da `normas`, el `fuentes.yml` de un escrito da el suyo, el catálogo y un `.bib` dan
    `lectura`— y `--tipo` lo manda si se da. `contexto` es el escrito al que sirve la mesa a la que se añade, para que
    la herencia del porqué prefiera el suyo."""
    dadas = [bool(a.ids), bool(a.bib), bool(a.manifiesto), bool(a.escrito)]
    if sum(dadas) != 1:
        raise ValueError("hace falta UNA entrada: --ids, --bib, --manifiesto o --escrito")
    pedido = str(getattr(a, "tipo", "") or "")
    if a.ids:
        d, f = desde_ids(re.split(r"[,\s]+", a.ids.strip()), escrito=str(getattr(a, "de", "") or "") or contexto,
                         heredar=not getattr(a, "sin_heredar", False))
        return {"obras": d, "fuera": f, "origen": "catalogo", "escrito": "", "tipo": pedido or "lectura"}
    if a.bib:
        d, f = desde_bib(a.bib)
        return {"obras": d, "fuera": f, "origen": "bib", "escrito": "", "tipo": pedido or "lectura"}
    if a.manifiesto:
        d, f = desde_manifiesto(a.manifiesto)
        return {"obras": d, "fuera": f, "origen": "manifiesto", "escrito": "", "tipo": pedido or "normas"}
    d, f = desde_escrito(a.escrito)
    rutas = None
    try:                     # la referencia al escrito se guarda relativa a DOCS_ROOT (normativa 5.1, lib/rutas.py)
        import importlib.util
        s = importlib.util.spec_from_file_location("mesas_rutas", RAIZ / "lib" / "rutas.py")
        rutas = importlib.util.module_from_spec(s)
        s.loader.exec_module(rutas)
    except Exception:        # noqa: BLE001 — sin lib/rutas, la mesa no guarda el escrito
        pass
    rel = rutas.a_texto(Path(a.escrito).expanduser().resolve()) if rutas else ""
    return {"obras": d, "fuera": f, "origen": "escrito", "escrito": rel,
            "tipo": pedido or tipo_de_escrito(a.escrito)}


def _puertas(p):
    p.add_argument("--ids", default="", help="calibre_id separados por coma: lo elegido en el catálogo")
    p.add_argument("--bib", default="", help="un .bib, por la clave de Better BibTeX")
    p.add_argument("--manifiesto", default="", help="un manifiesto de normas (TSV con columna «archivo»)")
    p.add_argument("--escrito", default="", help="la carpeta de un escrito, por su fuentes/fuentes.yml")
    p.add_argument("--tipo", default="", choices=("", *TIPOS), help="el tipo con que se agrupa la mesa (se deduce de la entrada)")
    p.add_argument("--sin-heredar", action="store_true", dest="sin_heredar",
                   help="no heredar el porqué que algún escrito ya declaró de esas obras")
    p.add_argument("--de", default="", help="el escrito del que se quiere heredar el porqué, cuando varios lo declaran")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="orden", required=True)
    sub.add_parser("listar")
    v = sub.add_parser("ver"); v.add_argument("mesa")
    c = sub.add_parser("crear"); c.add_argument("mesa"); c.add_argument("--titulo", default=""); c.add_argument("--nota", default="")
    c.add_argument("--rehacer", action="store_true"); c.add_argument("--aplicar", action="store_true"); _puertas(c)
    n = sub.add_parser("anadir"); n.add_argument("mesa"); n.add_argument("--aplicar", action="store_true"); _puertas(n)
    q = sub.add_parser("quitar"); q.add_argument("mesa"); q.add_argument("--ids", required=True); q.add_argument("--aplicar", action="store_true")
    ed = sub.add_parser("editar"); ed.add_argument("mesa"); ed.add_argument("calibre_id")
    ed.add_argument("--uso", default=None, help="el porqué de esa obra en esta mesa; «» lo vacía")
    ed.add_argument("--nota", default=None); ed.add_argument("--aplicar", action="store_true")
    hr = sub.add_parser("heredar"); hr.add_argument("mesa"); hr.add_argument("--aplicar", action="store_true")
    hr.add_argument("--de", default="", help="el escrito del que se quiere el porqué (p. ej. reports/2026-11-03-…)")
    b = sub.add_parser("borrar"); b.add_argument("mesa"); b.add_argument("--aplicar", action="store_true")
    a = ap.parse_args(argv)
    try:
        if a.orden == "listar":
            r = listar()
        elif a.orden == "ver":
            r = leer(a.mesa) or {"error": f"no hay ninguna mesa «{slug(a.mesa)}»"}
        elif a.orden == "crear":
            e = _entrada(a)
            r = crear(a.mesa, a.titulo, e["obras"], e["fuera"], e["origen"], a.nota, e["escrito"], e["tipo"],
                      a.rehacer, a.aplicar)
        elif a.orden == "anadir":
            e = _entrada(a, str((leer(a.mesa) or {}).get("escrito") or ""))
            r = anadir(a.mesa, e["obras"], e["fuera"], a.aplicar)
        elif a.orden == "editar":
            r = editar(a.mesa, a.calibre_id, a.uso, a.nota, a.aplicar)
        elif a.orden == "heredar":
            r = heredar(a.mesa, a.de, a.aplicar)
        elif a.orden == "quitar":
            r = quitar(a.mesa, re.split(r"[,\s]+", a.ids.strip()), a.aplicar)
        else:
            r = borrar(a.mesa, a.aplicar)
    except (ValueError, LookupError, RutaProhibida) as e:
        print(json.dumps({"error": str(e)}, ensure_ascii=False))
        return 1
    print(json.dumps(r, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
