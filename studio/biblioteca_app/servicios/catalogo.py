"""biblioteca_app/servicios/catalogo.py — el catálogo bibliográfico de Biblioteca Studio, sin Qt (reingeniería B2, B5,
B6 y B8; `docs/reingenieria.md`).

- `leer(calibre_db, indice)`: cada libro de Calibre con sus metadatos editoriales (año, serie y número, etiquetas,
  editorial, idiomas, identificadores, tipo, páginas, descripción) y su lectura en KOReader (`#ko_progfloat`,
  `#ko_status`, `#ko_tiempo`, `#ko_lastmod`), que `lib/indice.editorial` lee de `metadata.db` en SOLO LECTURA (la
  ventana no abre las bases), unidos al índice (clave de Zotero, clave para citar, fichas, nota). El JSON del índice y
  su orden no cambian: son contrato de los complementos.
- `consulta(texto)`, `planos(libro)` y `cumple(libro, terminos)`: la búsqueda avanzada (`titulo:`, `autor:`, `año:` o un rango,
  `serie:`, `etiqueta:`, `id:`, `clave:`; palabras sueltas en todo; comillas para agrupar), sin tildes ni mayúsculas. Desde
  el 2026-12-23 (§9.32), como la búsqueda avanzada de Calibre y de Zotero: `-` niega, `|` separa alternativas, `=` pide el
  valor exacto, `tiene:` y `falta:` miran si un dato está, y `paginas:`, `leido:` y `añadido:` aceptan `>`, `<` y rangos.
- `duplicados(libros)` y `parecidos(libro, libros)`: los que parecen el mismo libro y los que se le acercan, con su porqué.
- `facetas(libros, ordenes)`: los valores de los filtros (colección = la serie, autor, década, tipo) con su cuenta, en el
  orden que el autor elija por grupo (`ORDENES_FACETA`: más libros, nombre en orden natural, recientes; 2026-11-22).
- `clave_orden(orden)` y `grupo_de(libro, agrupar)`: el orden del catálogo (también por colección e índice de serie,
  con orden numérico: 0, 1, 2, …, 5.1, 5.2, 10) y los grupos con título de la lista (colección, autor, tipo, década).
- `bandejas(libros, entrada, fichas)`: las bandejas de trabajo y lo que hay en cada una.
"""
from __future__ import annotations

import math
import re
import shlex
import unicodedata
from html import unescape
from pathlib import Path

CAMPOS = {"titulo": "titulo", "título": "titulo", "autor": "autor", "autores": "autor", "año": "año", "ano": "año", "anio": "año",
          "serie": "serie", "coleccion": "serie", "colección": "serie", "etiqueta": "etiqueta", "etiquetas": "etiqueta", "tag": "etiqueta",
          "id": "id", "isbn": "id", "doi": "id", "clave": "clave", "tipo": "tipo",
          "editorial": "editorial", "idioma": "idioma", "formato": "formato", "descripcion": "descripcion", "resumen": "descripcion",
          "paginas": "paginas", "leido": "leido", "añadido": "añadido", "estado": "estado", "estrellas": "estrellas", "tiene": "tiene", "falta": "falta"}
ESTADOS_KO = {"leyendo": "reading", "terminado": "complete", "abandonado": "abandoned"}
# lo que miran `tiene:` y `falta:`; la clave, sin tildes ni mayúsculas
PRESENCIAS = {
    "portada": lambda l: l["portada"], "clave": lambda l: l["clave"], "zotero": lambda l: l["zotero_key"],
    "ficha": lambda l: l["fichas"], "nota": lambda l: l["nota"], "serie": lambda l: l["serie"], "coleccion": lambda l: l["serie"],
    "etiqueta": lambda l: l["etiquetas"], "etiquetas": lambda l: l["etiquetas"], "tipo": lambda l: l["tipo"], "ano": lambda l: l["año"],
    "autor": lambda l: l["autores"], "editorial": lambda l: l["editorial"], "idioma": lambda l: l["idiomas"],
    "descripcion": lambda l: l["descripcion"], "paginas": lambda l: l["paginas"], "estrellas": lambda l: l.get("estrellas"), "archivo": lambda l: l["formatos"],
    "lectura": lambda l: l["ko_progreso"] or l["ko_estado"], "isbn": lambda l: l["identificadores"].get("isbn"),
    "doi": lambda l: l["identificadores"].get("doi"), "pdf": lambda l: _con_formato(l, "pdf"), "epub": lambda l: _con_formato(l, "epub"),
}
ORDENES = (("titulo", "Título"), ("autor", "Autor"), ("año", "Año"), ("añadido", "Recién añadidos"),
           ("serie", "Colección (índice)"), ("lectura", "Última lectura"), ("progreso", "Avance de lectura"), ("paginas", "Páginas"),
           ("estrellas", "Más estrellas"))
AGRUPAR = (("", "Sin agrupar"), ("coleccion", "Colección"), ("autor", "Autor"), ("tipo", "Tipo"), ("decada", "Año (década)"))
ORDENES_FACETA = (("n", "Más libros primero"), ("nombre", "Por nombre"), ("reciente", "Recién añadidos primero"))
# Los tipos llegan de Zotero y de Calibre en inglés (`book`, `statute`): así se buscan (`tipo:book`) y así se filtran; en
# la ventana se leen en español (decisiones §9.36). Lo que no está en la lista se muestra tal cual.
TIPOS_ES = {
    "book": "Libro", "booksection": "Capítulo de libro", "journalarticle": "Artículo de revista", "magazinearticle": "Artículo de magacín",
    "newspaperarticle": "Artículo de prensa", "report": "Informe", "thesis": "Tesis", "statute": "Norma", "bill": "Proyecto de ley",
    "case": "Sentencia", "hearing": "Audiencia", "conferencepaper": "Ponencia", "document": "Documento", "manuscript": "Manuscrito",
    "preprint": "Prepublicación", "presentation": "Presentación", "webpage": "Página web", "blogpost": "Entrada de blog",
    "dataset": "Conjunto de datos", "encyclopediaarticle": "Artículo de enciclopedia", "dictionaryentry": "Entrada de diccionario",
    "letter": "Carta", "map": "Mapa", "patent": "Patente", "interview": "Entrevista", "standard": "Norma técnica",
    "computerprogram": "Programa", "film": "Película", "videorecording": "Video", "audiorecording": "Audio", "artwork": "Obra gráfica",
    "sin tipo": "Sin tipo",
}


def nombre_tipo(tipo: str) -> str:
    """El tipo de un libro como se lee en la ventana; el valor que se busca y se filtra no cambia."""
    return TIPOS_ES.get(str(tipo or "").replace(" ", "").lower() if str(tipo or "").lower() != "sin tipo" else "sin tipo", str(tipo or ""))


SIN_GRUPO = {"coleccion": "Sin colección", "autor": "Sin autor", "tipo": "sin tipo", "decada": "sin año"}
BANDEJAS = (
    ("clasificar", "Pendientes de clasificar", "view-catalog",
     "Lo que entró y aún no está catalogado en Calibre, y los libros sin tipo", "entrada", "catalogar"),
    ("fichas", "Fichas incompletas", "document-edit-verify",
     "Fichas canónicas sin verificar y fichas que no encuentran su libro", "fichas", "fichas_estado"),
    ("sin_clave", "Sin clave para citar", "tag",
     "Enlazados con Zotero pero sin clave (la pone Better BibTeX en Zotero)", "sincronizar", "zotero_calibre"),
    ("sin_zotero", "Sin Zotero", "zotero",
     "Libros de Calibre que Zotero todavía no tiene enlazados", "sincronizar", "enlazar_zotero"),
    ("sin_portada", "Sin portada", "image-missing",
     "Libros sin cover.jpg en su carpeta de Calibre", "catalogar", "catalogacion"),
    ("duplicados", "Posibles duplicados", "edit-copy",
     "El mismo ISBN o DOI, o el mismo título y autor: se comparan aquí y se funden en Calibre", "", ""),
)


def _plano(texto) -> str:
    """Sin tildes ni mayúsculas (para buscar «economia» y hallar «Economía»)."""
    t = unicodedata.normalize("NFKD", str(texto or "")).encode("ascii", "ignore").decode()
    return t.casefold()


_CAMPOS_PLANOS = {_plano(k): v for k, v in CAMPOS.items()}


def natural(texto) -> tuple:
    """La clave del orden natural, sin tildes ni mayúsculas: «CAF 2» antes que «CAF 10» y «caf 01» junto a «CAF 1»."""
    return tuple((0, int(x), "") if x.isdigit() else (1, 0, x) for x in re.split(r"(\d+)", _plano(texto).strip()) if x)


def _año(pubdate) -> int | None:
    """Calibre guarda «sin fecha» como el año 101."""
    m = re.match(r"(\d{4})", str(pubdate or ""))
    if not m:
        return None
    a = int(m.group(1))
    return a if a > 1000 else None


def _texto_html(html: str) -> str:
    """La descripción de Calibre es HTML: texto plano con sus párrafos."""
    t = re.sub(r"(?i)<\s*(br|/p|/div|/li)\s*/?>", "\n", html or "")
    t = unescape(re.sub(r"<[^>]+>", "", t))
    return re.sub(r"\n{3,}", "\n\n", t).strip()


def _fecha(valor) -> str:
    return str(valor or "")[:10]


def _indice_lib():
    """`lib/indice.py` del repo (la lectura de las bases en solo lectura vive en `lib/`, nunca en la ventana)."""
    import importlib.util
    ruta = Path(__file__).resolve().parents[3] / "lib" / "indice.py"
    spec = importlib.util.spec_from_file_location("biblioteca_indice", ruta)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _numero(v, tipo=float):
    try:
        return tipo(v) if v not in (None, "") else None
    except (TypeError, ValueError):
        return None


def estrellas_pedidas(puntos: dict[int, int]) -> dict[int, int]:
    """{libro: estrellas} a partir de los puntos de Calibre, con lo pedido desde otra ventana que aún no entró (§9.39)."""
    import sys
    repo = str(Path(__file__).resolve().parents[3])
    if repo not in sys.path:
        sys.path.insert(0, repo)
    from lectura_base.lib import base, valoracion
    try:
        filas = base.valoraciones()
    except Exception:       # noqa: BLE001 — sin la base de lectura valen las de Calibre
        filas = {}
    return {b: valoracion.estrellas(valoracion.vigente(p, filas.get(b))) for b, p in puntos.items()}


def leer(calibre_db: Path, indice: dict | None = None, biblioteca: Path | None = None) -> dict:
    """{libros: [ … ], inmutable: bool}: cada libro con lo que la ficha editorial y los filtros necesitan
    (`lib/indice.editorial`, en solo lectura) unido al índice."""
    indice = indice or {"libros": {}}
    biblioteca = Path(biblioteca) if biblioteca else Path(calibre_db).parent
    crudo = _indice_lib().editorial(Path(calibre_db))
    del_indice = indice.get("libros", {})
    estrellas = estrellas_pedidas({int(b): d["rating"] for b, d in crudo["libros"].items()})
    libros = []
    for b, d in crudo["libros"].items():
        i = del_indice.get(str(b), {})
        portada = (biblioteca / d["carpeta"] / "cover.jpg") if d["carpeta"] else None
        hay_portada = bool(d["has_cover"]) if d["has_cover"] is not None else bool(portada and portada.is_file())
        prog = _numero(d.get("ko_progfloat"))
        minutos = _numero(d.get("ko_tiempo"), int)
        paginas = _numero(d.get("pages"), int)
        libros.append({
            "id": str(b), "titulo": d["titulo"], "autores": d["autores"], "carpeta": d["carpeta"],
            "año": _año(d["pubdate"]), "serie": d["serie"], "serie_indice": _numero(d["serie_indice"]) if d["serie"] else None,
            "etiquetas": d["etiquetas"], "editorial": d["editorial"], "idiomas": d["idiomas"], "identificadores": d["identificadores"],
            "descripcion": _texto_html(d["descripcion"]), "tipo": str(d.get("item_type") or d.get("clasificador") or ""),
            "clasificador": str(d.get("clasificador") or ""), "paginas": paginas or None,
            "estrellas": estrellas[int(b)],
            "formatos": d["formatos"], "portada": hay_portada, "ruta_portada": str(portada) if portada else "",
            "orden_titulo": d["orden_titulo"] or d["titulo"], "orden_autor": d["orden_autor"] or " & ".join(d["autores"]),
            "añadido": _fecha(d["añadido"]),
            "ko_progreso": max(0.0, min(1.0, prog)) if prog is not None else None, "ko_estado": str(d.get("ko_status") or ""),
            "ko_minutos": minutos or 0, "ko_ultima": _fecha(d.get("ko_lastmod")),
            "zotero_key": i.get("zotero_key", ""), "clave": i.get("clave", ""), "fichas": list(i.get("fichas") or []),
            "nota": i.get("apuntes") or i.get("nota") or "", "nota_enlazada": bool(i.get("apuntes")),
            "en_indice": bool(i),
        })
    return {"libros": libros, "inmutable": crudo["inmutable"]}


# ---------------------------------------------------------------------------- la búsqueda avanzada
def _termino(p: str) -> tuple[str, str] | None:
    """El término de una parte de la búsqueda; con «-» delante, su campo lleva el «-» (lo que no debe cumplir)."""
    niega = len(p) > 1 and p.startswith("-")
    if niega:
        p = p[1:]
    campo, sep, valor = p.partition(":")
    if sep and _plano(campo) in _CAMPOS_PLANOS and valor:
        t = (_CAMPOS_PLANOS[_plano(campo)], _plano(valor))
    elif p.strip():
        t = ("", _plano(p))
    else:
        return None
    return ("-" + t[0], t[1]) if niega else t


def consulta(texto: str) -> list[tuple]:
    """[(campo o "", valor)] de «autor:quispe año:2019-2021 "ciudades pequeñas"»; un campo desconocido busca en todo.
    «-etiqueta:tesis» da ("-etiqueta", "tesis"). Con «|» suelto da un solo término, ("|", [consulta, consulta…]): cumple
    el que cumple cualquiera de los lados."""
    try:
        partes = shlex.split(texto or "")
    except ValueError:                       # comillas sin cerrar: se buscan las palabras tal cual
        partes = (texto or "").split()
    lados: list[list] = [[]]
    for p in partes:
        if p == "|":
            lados.append([])
        elif (t := _termino(p)) is not None:
            lados[-1].append(t)
    lados = [x for x in lados if x]          # «quispe |», a medio escribir, busca «quispe»
    if len(lados) > 1:
        return [("|", lados)]
    return lados[0] if lados else []


def _con_formato(libro: dict, formato: str) -> bool:
    return any(formato == _plano(f.get("formato")) for f in libro["formatos"])


def _en_texto(valor: str, *textos: str) -> bool:
    """¿Alguno contiene el valor? Con «=» delante, ¿alguno es exactamente ese?"""
    if len(valor) > 1 and valor.startswith("="):
        return valor[1:] in textos
    return any(valor in t for t in textos)


def _compara(n, valor: str) -> bool:
    """«300», «>300», «<=50» o «100-200» contra un número; sin número, no cumple."""
    if n is None:
        return False
    if m := re.fullmatch(r"(\d+(?:\.\d+)?)\s*-\s*(\d+(?:\.\d+)?)", valor):
        return float(m.group(1)) <= n <= float(m.group(2))
    if m := re.fullmatch(r"(>=|<=|>|<|=)?\s*(\d+(?:\.\d+)?)", valor):
        v = float(m.group(2))
        return {">": n > v, "<": n < v, ">=": n >= v, "<=": n <= v}.get(m.group(1), n == v)
    return False


def _en_fecha(fecha: str, valor: str) -> bool:
    """«2026», «2026-11», «>2026-10-15» o «<2025» contra una fecha «AAAA-MM-DD». «>2026-10» es después de ese mes."""
    if not fecha:
        return False
    m = re.fullmatch(r"(>=|<=|>|<)?\s*(\d{4}(?:-\d{2}){0,2})", valor)
    if not m:
        return False
    f, v = fecha[:len(m.group(2))], m.group(2)
    return {">": f > v, "<": f < v, ">=": f >= v, "<=": f <= v}.get(m.group(1), f == v)


def _en_año(año: int | None, valor: str) -> bool:
    if año is None:
        return False
    if valor[:1] in "<>":
        return _compara(año, valor)
    m = re.fullmatch(r"(\d{4})?\s*-\s*(\d{4})?", valor)
    if m and (m.group(1) or m.group(2)):
        return int(m.group(1) or 0) <= año <= int(m.group(2) or 9999)
    return str(año).startswith(valor)


def planos(libro: dict) -> dict:
    """Los campos de la búsqueda ya sin tildes ni mayúsculas: se calculan una vez por libro al leer el catálogo, no en
    cada tecla (con 4775 libros, normalizar en cada búsqueda costaba de 0,2 a 0,7 s en el hilo de la ventana)."""
    return {"titulo": _plano(libro["titulo"]), "autores": [_plano(a) for a in libro["autores"]], "serie": _plano(libro["serie"]),
            "etiquetas": [_plano(t) for t in libro["etiquetas"]], "clave": _plano(libro["clave"]), "tipo": _plano(libro["tipo"]),
            "zotero": _plano(libro["zotero_key"]), "editorial": _plano(libro.get("editorial")),
            "idiomas": [_plano(i) for i in libro.get("idiomas") or []], "ids": [_plano(v) for v in libro["identificadores"].values()]}


def _cumple_uno(libro: dict, campo: str, valor, p: dict) -> bool:
    if campo == "|":
        return any(cumple(libro, lado, p) for lado in valor)
    if campo.startswith("-"):
        return not _cumple_uno(libro, campo[1:], valor, p)
    if campo == "titulo":
        return _en_texto(valor, p["titulo"])
    if campo == "autor":
        return _en_texto(valor, *p["autores"])
    if campo == "año":
        return _en_año(libro["año"], valor)
    if campo == "serie":
        return _en_texto(valor, p["serie"])
    if campo == "etiqueta":
        return _en_texto(valor, *p["etiquetas"])
    if campo == "id":
        return valor == libro["id"] or valor == p["zotero"] or any(valor in v for v in p["ids"])
    if campo == "clave":
        return _en_texto(valor, p["clave"])
    if campo == "tipo":
        return _en_texto(valor, p["tipo"]) or _en_texto(valor, _plano(nombre_tipo(libro["tipo"])))      # tipo:book y tipo:libro
    if campo == "editorial":
        return _en_texto(valor, p["editorial"])
    if campo == "idioma":
        return _en_texto(valor, *p["idiomas"])
    if campo == "formato":
        return _con_formato(libro, valor.lstrip("="))
    if campo == "descripcion":                   # larga: se normaliza solo cuando se busca en ella
        return _en_texto(valor, _plano(libro["descripcion"]))
    if campo == "paginas":
        return _compara(libro["paginas"], valor)
    if campo == "estrellas":
        return _compara(libro.get("estrellas") or 0, valor)
    if campo == "leido":
        return _compara(None if libro["ko_progreso"] is None else round(libro["ko_progreso"] * 100), valor.rstrip("%"))
    if campo == "añadido":
        return _en_fecha(libro["añadido"], valor)
    if campo == "estado":
        return bool(libro["ko_estado"]) and libro["ko_estado"] == ESTADOS_KO.get(valor, valor)
    if campo in ("tiene", "falta"):
        mira = PRESENCIAS.get(valor)             # un dato que no existe no lo cumple nadie, ni con «falta:»
        return mira is not None and bool(mira(libro)) is (campo == "tiene")
    return (valor in p["titulo"] or any(valor in a for a in p["autores"]) or valor in p["serie"]
            or any(valor in t for t in p["etiquetas"]) or valor in p["clave"] or valor == libro["id"]
            or any(valor == v for v in p["ids"]))


def cumple(libro: dict, terminos: list[tuple], p: dict | None = None) -> bool:
    """¿El libro cumple todos los términos? (y lógico). `p`: sus `planos`, si ya se calcularon."""
    p = p or planos(libro)
    return all(_cumple_uno(libro, campo, valor, p) for campo, valor in terminos)


# ------------------------------------------------------------------------------- facetas y orden
def decada(año: int | None) -> str:
    return f"{año // 10 * 10}–{año // 10 * 10 + 9}" if año else "sin año"


def facetas(libros: list[dict], tope: int = 400, ordenes: dict[str, str] | None = None) -> dict[str, list[dict]]:
    """{estrellas, coleccion, autor, decada, tipo: [{valor, n}]}: por cuenta descendente (las décadas, en orden); a lo sumo `tope`.
    `ordenes` cambia el de un grupo (`ORDENES_FACETA`): «nombre» en orden natural o «reciente» (el libro añadido más
    tarde); el tope se aplica después de ordenar."""
    ordenes = ordenes or {}
    cuentas: dict[str, dict[str, int]] = {"estrellas": {}, "coleccion": {}, "autor": {}, "decada": {}, "tipo": {}}
    recientes: dict[str, dict[str, str]] = {k: {} for k in cuentas}

    def contar(grupo, valor, añadido):
        cuentas[grupo][valor] = cuentas[grupo].get(valor, 0) + 1
        if añadido > recientes[grupo].get(valor, ""):
            recientes[grupo][valor] = añadido

    for l in libros:
        añadido = l.get("añadido") or ""
        if l.get("estrellas"):
            contar("estrellas", str(l["estrellas"]), añadido)
        if l["serie"]:
            contar("coleccion", l["serie"], añadido)
        for a in l["autores"]:
            contar("autor", a, añadido)
        contar("decada", decada(l["año"]), añadido)
        contar("tipo", l["tipo"] or "sin tipo", añadido)
    salida = {}
    for k, v in cuentas.items():
        modo = ordenes.get(k, "n")
        if modo == "nombre":
            orden = sorted(v.items(), key=lambda kv: natural(kv[0]))
        elif modo == "reciente":
            orden = sorted(sorted(v.items(), key=lambda kv: natural(kv[0])), key=lambda kv: recientes[k].get(kv[0], ""), reverse=True)
        elif k == "estrellas":               # de cinco a una
            orden = sorted(v.items(), reverse=True)
        elif k == "decada":                  # de la más reciente a la más antigua; «sin año» al final
            orden = sorted((x for x in v.items() if x[0] != "sin año"), reverse=True) + [x for x in v.items() if x[0] == "sin año"]
        else:
            orden = sorted(v.items(), key=lambda kv: (-kv[1], natural(kv[0])))
        texto = {"tipo": nombre_tipo, "estrellas": lambda a: "★" * int(a)}.get(k)
        salida[k] = [{"valor": a, "n": n, "texto": texto(a)} if texto else {"valor": a, "n": n} for a, n in orden[:tope]]
    return salida


def cumple_filtros(libro: dict, filtros: dict[str, str]) -> bool:
    """Los filtros de la izquierda: estrellas, colección (serie), autor, década y tipo; vacío = todos."""
    if filtros.get("estrellas") and str(libro.get("estrellas") or 0) != filtros["estrellas"]:
        return False
    if filtros.get("coleccion") and libro["serie"] != filtros["coleccion"]:
        return False
    if filtros.get("autor") and filtros["autor"] not in libro["autores"]:
        return False
    if filtros.get("decada") and decada(libro["año"]) != filtros["decada"]:
        return False
    if filtros.get("tipo") and (libro["tipo"] or "sin tipo") != filtros["tipo"]:
        return False
    return True


def clave_orden(orden: str):
    """La función de orden de `sorted` para cada criterio de `ORDENES`."""
    if orden == "autor":
        return lambda l: (_plano(l["orden_autor"]) or "~", _plano(l["orden_titulo"]))
    if orden == "año":
        return lambda l: (-(l["año"] or 0), _plano(l["orden_titulo"]))
    if orden == "añadido":
        return lambda l: (l["añadido"] == "", "".join(chr(0x10FFFF - ord(ch)) for ch in l["añadido"]), _plano(l["orden_titulo"]))
    if orden == "serie":                     # por colección y, dentro, por el índice que el autor puso en Calibre (5.1 < 5.2 < 10)
        return lambda l: (not l["serie"], natural(l["serie"]), l.get("serie_indice") is None, l.get("serie_indice") or 0.0,
                          _plano(l["orden_titulo"]))
    if orden == "lectura":                   # la última lectura en KOReader primero; lo que no se abrió, al final
        return lambda l: (l["ko_ultima"] == "", "".join(chr(0x10FFFF - ord(ch)) for ch in l["ko_ultima"]), _plano(l["orden_titulo"]))
    if orden == "progreso":
        return lambda l: (-(l["ko_progreso"] or 0.0), _plano(l["orden_titulo"]))
    if orden == "paginas":
        return lambda l: (not l["paginas"], l["paginas"] or 0, _plano(l["orden_titulo"]))
    if orden == "estrellas":
        return lambda l: (-(l.get("estrellas") or 0), _plano(l["orden_titulo"]))
    return lambda l: _plano(l["orden_titulo"])


def grupo_de(libro: dict, agrupar: str) -> str:
    """El título del grupo de un libro en la lista agrupada (`AGRUPAR`); "" sin agrupar."""
    if agrupar == "coleccion":
        return libro["serie"] or SIN_GRUPO["coleccion"]
    if agrupar == "autor":
        return libro["autores"][0] if libro["autores"] else SIN_GRUPO["autor"]
    if agrupar == "tipo":
        return nombre_tipo(libro["tipo"] or SIN_GRUPO["tipo"])
    if agrupar == "decada":
        return decada(libro["año"])
    return ""


def clave_grupo(agrupar: str):
    """El orden de los grupos: colección, autor y tipo por nombre (natural); las décadas de la más reciente; sin valor, al final."""
    if agrupar == "decada":
        return lambda l: (l["año"] is None, -((l["año"] or 0) // 10))
    return lambda l: (grupo_de(l, agrupar) == SIN_GRUPO.get(agrupar), natural(grupo_de(l, agrupar)), grupo_de(l, agrupar))


# ------------------------------------------------------------------------- duplicados y parecidos
def _primer_autor(libro: dict) -> tuple:
    """Las palabras del primer autor, sin orden ni iniciales: «Rosa, Quispe», «Quispe, Rosa» y «Rosa M. Quispe» son el mismo."""
    return tuple(sorted(x for x in re.findall(r"[a-z0-9]+", _plano(libro["autores"][0])) if len(x) > 1)) if libro["autores"] else ()


def duplicados(libros: list[dict]) -> list[dict]:
    """[{motivo, ids}]: los grupos que parecen el mismo libro, por ISBN o DOI y por título y primer autor. Los tomos de una
    colección con el mismo título (distinto número) no lo son. Solo señala: fundir es de Calibre, a mano."""
    grupos: dict[tuple, list[dict]] = {}
    for l in libros:
        for tipo in ("isbn", "doi"):
            v = re.sub(r"[^0-9a-z./]", "", _plano((l.get("identificadores") or {}).get(tipo)))
            if len(v) >= 8:
                grupos.setdefault((tipo, v), []).append(l)
        titulo = re.sub(r"[^0-9a-z]+", " ", _plano(l["titulo"])).strip()
        if titulo and l["autores"]:
            grupos.setdefault(("titulo", titulo, _primer_autor(l), l.get("serie_indice") if l["serie"] else None), []).append(l)
    salida, vistos = [], set()
    for clave, g in grupos.items():
        ids = tuple(sorted((l["id"] for l in g), key=natural))
        if len(ids) < 2 or ids in vistos:
            continue
        vistos.add(ids)
        if clave[0] == "titulo":
            años = {l["año"] for l in g if l["año"]}
            motivo = "Mismo título y autor" + (", de distinto año (¿otra edición?)" if len(años) > 1 else "")
        else:
            motivo = f"Mismo {clave[0].upper()} {clave[1]}"
        salida.append({"motivo": motivo, "ids": list(ids), "titulo": g[0]["titulo"]})
    return sorted(salida, key=lambda d: natural(d["titulo"]))


def parecidos(libro: dict, libros: list[dict], tope: int = 6) -> list[dict]:
    """[{id, titulo, motivo}]: los más cercanos por autor, colección y etiquetas en común; una etiqueta que llevan pocos
    libros acerca más que una que llevan todos."""
    cuenta: dict[str, int] = {}
    for l in libros:
        for e in l["etiquetas"]:
            cuenta[e] = cuenta.get(e, 0) + 1
    mias, autores = set(libro["etiquetas"]), set(libro["autores"])
    puntos = []
    for l in libros:
        if l["id"] == libro["id"]:
            continue
        a = [x for x in l["autores"] if x in autores]
        e = [x for x in l["etiquetas"] if x in mias]
        s = bool(libro["serie"]) and l["serie"] == libro["serie"]
        n = 3.0 * len(a) + 2.0 * s + sum(2.0 / (1 + math.log(cuenta[x])) for x in e)
        if n:
            motivo = " · ".join(x for x in (", ".join(a), l["serie"] if s else "", ", ".join(sorted(e, key=lambda x: cuenta[x])[:3])) if x)
            puntos.append((-n, natural(l["orden_titulo"]), l["id"], {"id": l["id"], "titulo": l["titulo"], "motivo": motivo}))
    return [x[-1] for x in sorted(puntos, key=lambda x: x[:3])[:tope]]


# ------------------------------------------------------------------------------------- bandejas
def ficha_completa(libro: dict, estados: dict[str, str]) -> bool:
    """Una ficha canónica y verificada (por script o a mano)."""
    return bool(libro["fichas"]) and all(estados.get(Path(f).name, "pendiente").startswith("verificada") for f in libro["fichas"])


def bandejas(libros: list[dict], entrada: list[dict], fichas: list[dict]) -> dict[str, dict]:
    """{bandeja: {libros: [ids], otros: [filas de la entrada], n}}: lo que hay que trabajar en cada una («duplicados» lleva
    además sus `grupos`)."""
    estados = {f["ficha"]: f.get("verificacion", "pendiente") for f in fichas}
    ids = {l["id"] for l in libros}
    sin_catalogar = [dict(e, seccion="En la zona de entrada") for e in entrada if e.get("paso") in ("recibido", "identificado")]
    salida = {
        "clasificar": {"libros": [l["id"] for l in libros if not l["tipo"]], "otros": sin_catalogar},
        "fichas": {"libros": [l["id"] for l in libros if l["fichas"] and not ficha_completa(l, estados)],
                   "otros": [dict(f, paso=f.get("verificacion", ""), archivo=f["ficha"], origen=f"catalogacion/fichas/{f['ficha']}",
                                  seccion="Fichas sin su libro en Calibre")
                             for f in fichas if not str(f.get("calibre_id", "")).strip() or str(f["calibre_id"]) not in ids]},
        "sin_clave": {"libros": [l["id"] for l in libros if l["zotero_key"] and not l["clave"]], "otros": []},
        "sin_zotero": {"libros": [l["id"] for l in libros if not l["zotero_key"]], "otros": []},
        "sin_portada": {"libros": [l["id"] for l in libros if not l["portada"]], "otros": []},
    }
    grupos = duplicados(libros)
    salida["duplicados"] = {"libros": list(dict.fromkeys(i for g in grupos for i in g["ids"])), "otros": [], "grupos": grupos}
    for v in salida.values():
        v["n"] = len(v["libros"]) + len(v["otros"])
    return salida
