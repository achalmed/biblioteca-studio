# traer.py — los pasos 00 a 03 del Método Documental para UNA norma peruana, de la cita al libro de Calibre y su RIS
# para Zotero: lo que corre `main.py traer` y, por él, «Traer una norma nueva» de Inteligencia Legislativa (Qillqa).
#
# No es un escritor: orquesta las órdenes que ya existen y escribe por ellas (la puerta única, §2.5):
#   00 verificar   biblioteca.existe (resolutor, solo lectura)
#   01 localizar   fuentes/gobpe (ficha: sumilla, fecha, emisor) y fuentes/congreso (el PDF de las leyes) → descargar
#                  a entrada/ con hash y procedencia (fuentes_descargadas.tsv)
#   02 catalogar   ingesta/main.sh bib (la ficha y la fila de pendientes.tsv desde un .bib que se arma aquí) y
#                  ingesta/main.sh catalogar --aplicar --solo <el archivo> (Calibre cerrado, candado, respaldo)
#   03 Zotero      ingesta/lib/ris.py rehace el único RIS de lo pendiente (ingesta/salida_ris/pendientes.ris), con ese libro;
#                  importarlo es de lib/importar_zotero.py --aplicar, que escribe la clave en Calibre y lo vacía
# Una SENTENCIA u otra decisión (2026-12-23, decisiones §9.34) no pasa por la ingesta, que solo sabe de normas: entra por
# `lib/ingresar.py` con su tipo `sentencia` (registro de Calibre, ítem `case` de Zotero y el puente, por la puerta).
#   00 verificar   el mismo expediente en Calibre o en Zotero (`ingresar.cotejar`, solo lectura)
#   01 localizar   fuentes/tc (el PDF en la sede del Tribunal Constitucional) o la dirección dada con --url
#   02 y 03        ingresar.plan → ingresar.aplicar (Calibre y Zotero cerrados, candado, respaldo)
# Simula por omisión: `plan()` no descarga ni escribe nada y dice si la puerta está libre. `aplicar()` vuelve a
# verificar (por si otra persona la trajo mientras tanto) y sale con 75 sin descargar si Calibre está abierto.
from __future__ import annotations

import fcntl
import importlib
import json
import os
import re
import sqlite3
import subprocess
import sys
from pathlib import Path

import config
from lib import comun

sys.path.insert(0, str(config.PY_COMMON))
import biblioteca as bib  # noqa: E402

SALIDA_PUERTA = 75
# Las etiquetas que se proponen salen del vocabulario cerrado; «documento_oficial» no es de una norma.
TAGS_BASE = ["norma", "legislacion"]
TAGS_FUERA = {"documento_oficial"}
TIPOS_DEL_CONGRESO = {"ley", "decreto_legislativo", "decreto_ley", "decreto_de_urgencia"}


def _fuente(nombre):
    return importlib.import_module(f"fuentes.{nombre}.config"), importlib.import_module(f"fuentes.{nombre}.localizar")


def _db():
    return sqlite3.connect(f"file:{Path(config.BIBLIOTECA) / 'metadata.db'}?mode=ro", uri=True)


# ------------------------------------------------------------------ la puerta, vista desde fuera (no la abre)
def estado_puerta() -> dict:
    """¿Se podría escribir ahora? Calibre o Zotero abiertos, y el candado de Calibre (otra suite escribiendo)."""
    comm = subprocess.run(["ps", "-eo", "comm"], capture_output=True, text=True).stdout.splitlines()
    abierta = lambda patron: any(re.match(patron, l.strip(), re.I) for l in comm)  # noqa: E731
    sys.path.insert(0, str(config.PY_COMMON))
    import candado  # noqa: E402
    ocupado = False
    ruta = candado.ruta("calibre")
    if ruta.exists():
        with open(ruta) as fd:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                fcntl.flock(fd, fcntl.LOCK_UN)
            except BlockingIOError:
                ocupado = True
    calibre = abierta(r"^calibre")
    aviso = ("Calibre está abierto: ciérrelo para catalogar." if calibre else
             "Otra herramienta está escribiendo en la biblioteca; reintente en unos minutos." if ocupado else "")
    return {"libre": not (calibre or ocupado), "calibre_abierto": calibre, "candado_ocupado": ocupado,
            "zotero_abierto": abierta(r"^zotero"), "aviso": aviso}


# ------------------------------------------------------------------ lo que la biblioteca ya sabe (solo lectura)
def series_marco_legal() -> list[str]:
    with _db() as c:
        return [s for (s,) in c.execute("SELECT name FROM series WHERE name LIKE 'Marco legal%' ORDER BY name")]


def siguiente_indice(serie: str) -> int:
    with _db() as c:
        r = c.execute("SELECT max(b.series_index) FROM books b JOIN books_series_link l ON l.book = b.id "
                      "JOIN series s ON s.id = l.series WHERE s.name = ?", (serie,)).fetchone()
    return int((r[0] or 0) // 1) + 1


def libros_de_normas(normas: list[str]) -> list[dict]:
    """Los libros de Calibre con esos identificadores `norma:` (la ley que la nueva modifica o reglamenta)."""
    if not normas:
        return []
    with _db() as c:
        marcas = ",".join("?" * len(normas))
        filas = c.execute(f"SELECT i.val, b.id, b.title, (SELECT s.name FROM books_series_link l JOIN series s ON "
                          f"s.id = l.series WHERE l.book = b.id), (SELECT group_concat(t.name, ', ') FROM "
                          f"books_tags_link bt JOIN tags t ON t.id = bt.tag WHERE bt.book = b.id) FROM identifiers i "
                          f"JOIN books b ON b.id = i.book WHERE i.type = 'norma' AND i.val IN ({marcas})", normas).fetchall()
    return [{"norma": n, "calibre_id": i, "titulo": t, "serie": s or "", "tags": [x.strip() for x in (g or "").split(",") if x.strip()]}
            for n, i, t, s, g in filas]


def normas_por_nombre(texto: str) -> list[str]:
    """«Aprueban Reglamento de la Ley de Canon» no da el número: las normas de Calibre cuyo título es «… N.° X. Ley de
    Canon» (el nombre exacto tras el número). Solo nombres de ley de al menos dos palabras tras «Ley»."""
    nombres = {m.group(0).strip() for m in re.finditer(r"\bLey (?:Org[aá]nica |Marco |General )?(?:de|del|sobre) [^,.;]+", texto or "")}
    if not nombres:
        return []
    with _db() as c:
        out = []
        for n in nombres:
            for (val,) in c.execute("SELECT i.val FROM identifiers i JOIN books b ON b.id = i.book WHERE i.type = 'norma' "
                                    "AND b.title LIKE ? ESCAPE '\\'", (f"%. {n}",)):
                out.append(val)
    return out


def normas_citadas(texto: str, propia: str) -> list[str]:
    out = []
    for m in bib.RE_NORMA.finditer(bib.norm_ligera(texto or "")):
        n = re.sub(r"\s+", "_", m.group(1).strip()) + "_" + m.group(2)
        if n != propia and n not in out:
            out.append(n)
    return out


# ------------------------------------------------------------------ una sentencia u otra decisión (§9.34)
# Cómo empieza la cita de una decisión → (clase de `ingresar.DECISIONES`, el órgano si la clase ya lo dice).
DECISION = ((r"(?:stc|sentencia|auto|exp(?:ediente)?\.?)\b", "sentencia", ""),
            (r"casaci[oó]n\b", "casacion", "Corte Suprema de Justicia de la República"),
            (r"laudo\b", "laudo", ""), (r"rtf\b", "resolucion", "Tribunal Fiscal"))
ETIQUETA_DECISION, COLECCION_DECISION = "derecho", "Jurisprudencia"
# Los campos de `case` de Zotero, por si su base no está (una máquina sin Zotero aún puede simular).
ESQUEMA_CASE = {"validos": {"case": {"caseName", "court", "dateDecided", "docketNumber", "shortTitle", "url", "accessDate",
                                     "language", "citationKey", "extra", "abstractNote"}},
                "base": {("case", "title"): "caseName", ("case", "date"): "dateDecided", ("case", "number"): "docketNumber"},
                "roles": {"case": {"author", "contributor", "counsel"}}}


def _ingresar():
    from lib import ingresar
    return ingresar


def partir_decision(cita: str, emisor: str = "") -> dict | None:
    """«STC 0008-2003-AI/TC» → {clase, tribunal, expediente}; None si la cita no empieza como una decisión (es una norma).
    Un «Auto» es de la clase auto; lo demás de la primera fila, sentencia."""
    t = " ".join(str(cita or "").split())
    for patron, clase, organo in DECISION:
        m = re.match(patron, t, re.I)
        if not m:
            continue
        _, tc = _fuente("tc")
        resto = t[m.end():].strip(" .:")
        if clase == "sentencia":
            if re.match(r"auto\b", t, re.I):
                clase = "auto"
            resto = re.sub(r"^(?:del\s+tribunal\s+constitucional\b)?[\s.,:]*(?:exp(?:ediente)?\.?\s*)?", "", resto, flags=re.I)
        exp = (tc.expediente(resto) if not emisor else "") or resto
        tribunal = emisor or organo or ("Tribunal Constitucional" if tc.partir(resto) else "")
        return {"clase": clase, "tribunal": tribunal, "expediente": exp}
    return None


def plan_decision(cita: str, d: dict, tags: str = "", titulo: str = "", fecha: str = "", url: str = "", partes: str = "",
                  materia: str = "", etiqueta: str = "", coleccion: str = "") -> dict:
    """Pasos 00 a 03 de una decisión, sin escribir nada."""
    ing = _ingresar()
    if not d["tribunal"]:
        return {"estado": "no-reconocida", "cita": cita,
                "mensaje": "Diga qué órgano la dictó con --emisor (el del laudo: CIADI, Cámara de Comercio de Lima…)."}
    if not d["expediente"]:
        return {"estado": "no-reconocida", "cita": cita, "mensaje": "Falta el expediente (STC 0008-2003-AI/TC)."}
    env = ing._env()
    obra = {"ref": cita, "tipo": "sentencia", **d, "titulo": titulo, "fecha": fecha, "partes": partes, "materia": materia,
            "materias": [t.strip() for t in tags.split(",") if t.strip()]}
    # 00 — ¿ya está? El mismo expediente, en Calibre o en Zotero
    ex = ing.existentes(env)
    ya = ing.cotejar(ing.de_sentencia(obra), ex)
    pasos = [{"paso": "00", "nombre": "Verificar si ya existe", "resultado": "existe" if ya["calibre"] else "no-existe",
              "detalle": f"expediente {d['expediente']}: " + (f"libro {ya['calibre'][0]}" if ya["calibre"] else
                         f"en Zotero ({ya['zotero'][0]['clave']}), sin libro" if ya["zotero"] else "ni en Calibre ni en Zotero")}]
    if ya["calibre"]:
        bid = ya["calibre"][0]
        return {"estado": "existe", "cita": cita, "expediente": d["expediente"], "calibre_id": bid,
                "titulo": ex["cal"][bid]["titulo"], "pasos": pasos,
                "mensaje": f"Ya está en la biblioteca (libro {bid}): súmela a la colección desde la búsqueda."}
    # 01 — localizar: la sede del Tribunal, o la dirección que dio quien la pide
    origen, error = "la dirección dada", ""
    if not url and d["tribunal"] == "Tribunal Constitucional":
        cfg_t, tc = _fuente("tc")
        r = tc.localizar(d["expediente"], cfg_t)
        url, origen, error = r.get("url", ""), r.get("fuente", "tc.gob.pe"), r.get("error", "")
        obra["fecha"] = obra["fecha"] or r.get("publicada", "")      # sin la fecha de la decisión, el año en que se publicó
    pasos.append({"paso": "01", "nombre": "Localizar en la fuente oficial", "resultado": "localizada" if url else "no-localizada",
                  "detalle": f"{origen}: {url}" if url else (error or "dé la dirección del PDF en la sede del órgano con --url")})
    if not url:
        return {"estado": "no-localizada", "cita": cita, "expediente": d["expediente"], "pasos": pasos,
                "mensaje": error or "Dé la dirección del PDF en la sede del órgano que la dictó con --url."}
    obra.update(url=url, pdf_oa={"url": url, "sede": origen})
    # 02 y 03 — el registro de Calibre y el ítem de Zotero que tendrá
    zdb = Path(env.ZOTERO_DB)
    esquema = ing._esquema_zotero(zdb) if zdb.is_file() else ESQUEMA_CASE
    p = ing.plan([obra], ex, esquema, etiqueta or ETIQUETA_DECISION, coleccion or COLECCION_DECISION)[0]
    c = p["calibre"]
    meta = {"titulo": c["title"], "autores": c["authors"], "fecha": c["pubdate"], "expediente": d["expediente"], "url": url,
            "origen": origen, "editorial": c["publisher"], "item_type": c["#item_type"], "clasificador": c["#clasificador"],
            "identificadores": c["identifiers"], "serie": "", "serie_indice": None, "tags": [t.strip() for t in c["tags"].split(",")],
            "idioma": c["languages"], "clave": p["clave"], "coleccion": p["zotero"]["coleccion"]}
    pasos.append({"paso": "02", "nombre": "Catalogar en Calibre", "resultado": "por-aplicar",
                  "detalle": f"«{meta['titulo']}» · {meta['autores']} · {meta['fecha']} · Case, Normativa"})
    pasos.append({"paso": "03", "nombre": "Pasar a Zotero", "resultado": "enlazar" if p["zotero_existente"] else "por-aplicar",
                  "detalle": (f"ya tiene ítem ({p['clave']}): se enlaza" if p["zotero_existente"] else
                              f"ítem de tipo case con su tribunal y su expediente, clave {p['clave']}, colección «{meta['coleccion']}»")})
    return {"estado": "por-traer", "cita": cita, "expediente": d["expediente"], "metadatos": meta, "pasos": pasos,
            "puerta": {**estado_puerta(), "zotero_db": zdb.is_file()}, "ingreso": p,
            "ordenes": [f"lib/ingresar.py aplicar (una obra de tipo sentencia) --etiqueta {p['zotero']['etiquetas'][0]} "
                        f"--coleccion \"{meta['coleccion']}\"   (Calibre y Zotero cerrados, candado, respaldo)"]}


def aplicar_decision(p: dict) -> tuple[int, dict]:
    import contextlib
    from datetime import date
    ing = _ingresar()
    puerta = p["puerta"]
    if not puerta["libre"] or puerta["zotero_abierto"]:
        return SALIDA_PUERTA, {**p, "estado": "puerta-cerrada",
                               "mensaje": puerta["aviso"] or "Zotero está abierto: ciérrelo para crear el ítem."}
    if not puerta["zotero_db"]:
        return 1, {**p, "estado": "fallo", "mensaje": "No encuentro la base de Zotero: una sentencia entra con su ítem."}
    hoy = date.today().isoformat()
    try:
        with contextlib.redirect_stdout(sys.stderr):        # la salida de `--json` es solo el resultado
            h = ing.aplicar([p["ingreso"]], ing._env(), f"{hoy}-traer", hoy, proyecto="fuentes",
                            motivo=f"Traída por main.py traer desde {p['metadatos']['origen']} ({hoy})")[0]
    except SystemExit as e:
        if e.code == SALIDA_PUERTA:
            return SALIDA_PUERTA, {**p, "estado": "puerta-cerrada",
                                   "mensaje": "Calibre o Zotero se abrieron, o la biblioteca está ocupada: no se catalogó; reintente."}
        raise
    pasos = [x if x["paso"] in ("00", "01") else {**x, "resultado": "hecho"} for x in p["pasos"]]
    sin_pdf = [] if h.get("pdf") else [f"Entró sin archivo ({h.get('pdf_error') or 'la sede no lo entregó'}): bájelo con el navegador y "
                                       "adjúntelo con lib/ingresar.py adjuntar (una lista con su calibre_id y `archivo`)."]
    return 0, {**p, "estado": "catalogada", "calibre_id": h.get("calibre_id"), "zotero_key": h.get("zotero_key", ""),
               "pdf": bool(h.get("pdf")), "pasos": pasos, "siguiente": sin_pdf}


# ------------------------------------------------------------------ el plan (simulación)
def plan(cita: str, serie: str = "", tags: str = "", titulo: str = "", fecha: str = "", emisor: str = "", url: str = "",
         partes: str = "", materia: str = "", etiqueta: str = "", coleccion: str = "") -> dict:
    """Pasos 00 a 03 sin escribir nada. Los argumentos no vacíos reemplazan lo que propone la fuente. Una cita que empieza
    como una decisión (STC, Sentencia, Exp., Auto, Casación, Laudo, RTF) va por `plan_decision`; `url`, `partes`,
    `materia`, `etiqueta` y `coleccion` son solo suyos."""
    d = partir_decision(cita, emisor)
    if d:
        return plan_decision(cita, d, tags=tags, titulo=titulo, fecha=fecha, url=url, partes=partes, materia=materia,
                             etiqueta=etiqueta, coleccion=coleccion)
    cfg_g, gobpe = _fuente("gobpe")
    par = gobpe.partir(cita)
    if not par:
        return {"estado": "no-reconocida", "cita": cita,
                "mensaje": "No reconozco la norma: escriba su tipo y su número (Ley 28077, D.S. 005-2002-EF)."}
    tipo, num = par
    norma = f"{tipo}_{num}"
    # 00 — ¿ya está?
    v = bib.existe(norma=norma)
    pasos = [{"paso": "00", "nombre": "Verificar si ya existe", "resultado": v["resultado"],
              "detalle": "; ".join(f"{b['metodo']}: {b['resultados']}" for b in v.get("busquedas", []))}]
    if v["resultado"] == "existe":
        c = v["candidatos"][0]
        return {"estado": "existe", "cita": cita, "norma": norma, "calibre_id": c["calibre_id"],
                "titulo": c.get("titulo", ""), "pasos": pasos,
                "mensaje": f"Ya está en la biblioteca (libro {c['calibre_id']}): súmela a la colección desde la búsqueda."}
    # 01 — localizar: la ficha en gob.pe y el PDF oficial (el del Congreso para las leyes)
    ficha = gobpe.localizar(cita, cfg_g)
    pdf, origen = "", ""
    if tipo in TIPOS_DEL_CONGRESO:
        cfg_c, congreso = _fuente("congreso")
        r = congreso.localizar(f"{gobpe.ROTULO.get(tipo, tipo)} {num}", cfg_c)
        pdf, origen = r.get("url", ""), r.get("fuente", "")
    if not pdf and ficha.get("url"):
        pdf, origen = ficha["url"], "gob.pe"
    pasos.append({"paso": "01", "nombre": "Localizar en la fuente oficial", "resultado": "localizada" if pdf else "no-localizada",
                  "detalle": f"{origen}: {pdf}" if pdf else (ficha.get("error") or "ninguna fuente oficial la tiene")})
    if not pdf:
        return {"estado": "no-localizada", "cita": cita, "norma": norma, "pasos": pasos,
                "mensaje": ficha.get("error") or "No la encontré en el Congreso ni en gob.pe."}
    # 02 — los metadatos que tendrá en Calibre
    citadas = normas_citadas(ficha.get("sumilla", ""), norma) or normas_por_nombre(ficha.get("sumilla", ""))
    relacionadas = libros_de_normas(citadas)
    serie = serie or next((r["serie"] for r in relacionadas if r["serie"].startswith("Marco legal")), "")
    propuestas = list(TAGS_BASE) + [t for r in relacionadas for t in r["tags"]]
    tags_l = [t.strip() for t in tags.split(",") if t.strip()] if tags else list(dict.fromkeys(t for t in propuestas if t not in TAGS_FUERA))
    rotulo = ficha.get("rotulo") or f"{gobpe.ROTULO.get(tipo, tipo)} N.° {num.upper() if '-' in num else num}"
    meta = {"titulo": titulo or ficha.get("titulo") or rotulo, "autores": emisor or ficha.get("emisor") or "",
            "fecha": fecha or ficha.get("fecha", ""), "norma": norma, "url": pdf, "origen": origen,
            "pagina": ficha.get("pagina", ""), "editorial": "Diario Oficial El Peruano", "item_type": "Statute",
            "clasificador": "Normativa", "serie": serie, "serie_indice": siguiente_indice(serie) if serie else None,
            "tags": tags_l, "idioma": "spa", "relacionadas": relacionadas}
    pasos.append({"paso": "02", "nombre": "Catalogar en Calibre", "resultado": "por-aplicar",
                  "detalle": f"«{meta['titulo']}» · {meta['autores']} · {meta['fecha']} · {serie or 'sin serie'}"})
    pasos.append({"paso": "03", "nombre": "Pasar a Zotero", "resultado": "por-aplicar",
                  "detalle": "entra al único .ris de lo pendiente (tipo statute, con su número y su fecha) para importar en Zotero"})
    return {"estado": "por-traer", "cita": cita, "norma": norma, "metadatos": meta, "pasos": pasos,
            "series": series_marco_legal(), "puerta": estado_puerta(),
            "ordenes": ordenes(norma, meta)}


def _bib(norma: str, meta: dict) -> str:
    limpio = lambda s: re.sub(r"[{}\"\n]", "", str(s or ""))  # noqa: E731
    campos = {"title": meta["titulo"], "emisor": meta["autores"], "date": meta["fecha"],
              "year": (meta["fecha"] or "")[:4], "url": meta["url"], "note": f"Traída por main.py traer desde {meta['origen']}"
              f"{' (ficha: ' + meta['pagina'] + ')' if meta.get('pagina') else ''}"}
    cuerpo = "".join(f"  {k} = {{{limpio(v)}}},\n" for k, v in campos.items() if v)
    return f"@legislation{{{norma},\n{cuerpo}}}\n"


def ordenes(norma: str, meta: dict) -> list[str]:
    """Las órdenes que correrá `aplicar`, tal cual (para mostrarlas antes de confirmar)."""
    arch = f"entrada/{norma}.pdf"
    return [f"main.py descargar (desde {meta['origen']}) → {arch}",
            f"ingesta/main.sh bib {norma}.bib --serie \"{meta['serie']}\" --indice {meta['serie_indice'] or ''} "
            f"--tags \"{', '.join(meta['tags'])}\" --archivo {norma}={arch}",
            f"ingesta/main.sh catalogar --aplicar --solo '{norma}\\.pdf$'   (Calibre cerrado, candado, respaldo)",
            "ingesta/lib/ris.py → ingesta/salida_ris/pendientes.ris (el único RIS de lo pendiente de Zotero)"]


# ------------------------------------------------------------------ aplicar
def _correr(*args, env=None) -> subprocess.CompletedProcess:
    return subprocess.run([str(a) for a in args], cwd=config.RAIZ, capture_output=True, text=True,
                          env={**os.environ, **(env or {})})


def aplicar(cita: str, **cambios) -> tuple[int, dict]:
    p = plan(cita, **cambios)
    if p["estado"] != "por-traer":
        return 0 if p["estado"] == "existe" else 1, p
    if p.get("ingreso"):
        return aplicar_decision(p)
    if not p["puerta"]["libre"]:
        return SALIDA_PUERTA, {**p, "estado": "puerta-cerrada", "mensaje": p["puerta"]["aviso"]}
    norma, meta = p["norma"], p["metadatos"]
    # 01 — descargar con hash y procedencia
    config.ENTRADA.mkdir(exist_ok=True)
    try:
        ruta, sha, n = comun.descargar(meta["url"], config.ENTRADA, norma)
    except Exception as exc:
        return 1, {**p, "estado": "fallo", "mensaje": f"No se pudo descargar: {type(exc).__name__}: {str(exc)[:120]}"}
    comun.anotar({"sha256": sha, "fuente": "gobpe" if meta["origen"] == "gob.pe" else "congreso", "tipo": norma.rsplit("_", 1)[0],
                  "referencia": cita, "titulo": meta["titulo"], "url": meta["url"], "origen": meta["origen"],
                  "archivo": ruta.name, "bytes": n, "estado": "descargado"})
    ya = bib.existe(archivo=str(ruta))
    if ya["candidatos"]:   # el mismo archivo ya está, con otro identificador: no se duplica
        c = ya["candidatos"][0]
        ruta.unlink(missing_ok=True)
        return 0, {**p, "estado": "existe", "calibre_id": c["calibre_id"], "titulo": c.get("titulo", ""),
                   "mensaje": f"El mismo PDF ya está en la biblioteca (libro {c['calibre_id']})."}
    # 02 — la ficha desde un .bib (en la caché, fuera del repo) y la catalogación por la puerta
    cache = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "biblioteca" / "traer"
    cache.mkdir(parents=True, exist_ok=True)
    bibf = cache / f"{norma}.bib"
    bibf.write_text(_bib(norma, meta), encoding="utf-8")
    args = ["bash", "ingesta/main.sh", "bib", bibf, "--tags", ", ".join(meta["tags"]), "--archivo", f"{norma}={ruta}"]
    if meta["serie"]:
        args += ["--serie", meta["serie"], "--indice", str(meta["serie_indice"])]
    r = _correr(*args)
    if r.returncode:
        return 1, {**p, "estado": "fallo", "mensaje": "La ficha no se pudo preparar.", "salida": (r.stdout + r.stderr)[-1500:]}
    r = _correr("bash", "ingesta/main.sh", "catalogar", "--aplicar", "--solo", rf"{re.escape(norma)}\.pdf$")
    salida = r.stdout + r.stderr
    if r.returncode == SALIDA_PUERTA:
        return SALIDA_PUERTA, {**p, "estado": "puerta-cerrada", "mensaje": "Calibre se abrió o la biblioteca está ocupada: no se catalogó; reintente.",
                               "salida": salida[-1500:]}
    m = re.search(r"\[✓\] id=(\d+)|\[=\] ya en Calibre \(id (\d+)\)", salida)
    if r.returncode or not m:
        return 1, {**p, "estado": "fallo", "mensaje": "La catalogación no terminó.", "salida": salida[-1500:]}
    cid = int(m.group(1) or m.group(2))
    # 03 — el libro entra al único RIS de lo pendiente (se rehace entero: no hay un .ris por norma)
    ris = config.RIS_PENDIENTES
    rr = _correr(sys.executable, "ingesta/lib/ris.py", config.LEDGER_INGESTA, ris, env={"PY_COMMON": str(config.PY_COMMON)})
    pasos = [x if x["paso"] in ("00", "01") else {**x, "resultado": "hecho"} for x in p["pasos"]]
    return 0, {**p, "estado": "catalogada", "calibre_id": cid, "pasos": pasos, "ris": str(ris) if ris.exists() else "",
               "salida": (salida + rr.stdout + rr.stderr)[-1500:],
               "siguiente": ["Con Zotero y Calibre cerrados: python3 lib/importar_zotero.py --aplicar (crea el ítem con su archivo "
                             "enlazado, escribe la clave de Zotero en Calibre y lo saca del .ris de lo pendiente).",
                             "El original queda en entrada/ hasta ingesta/main.sh archivar --aplicar."]}


def imprimir(r: dict) -> None:
    print(f"traer «{r.get('cita', '')}» — {r['estado']}\n" + "─" * 62)
    for x in r.get("pasos", []):
        print(f"  {x['paso']} {x['nombre']:<32} {x['resultado']:<14} {x['detalle'][:90]}")
    if r.get("metadatos"):
        m = r["metadatos"]
        print(f"\n  Título   {m['titulo']}\n  Emisor   {m['autores']}\n  Fecha    {m['fecha']}\n  Serie    {m['serie'] or '—'}"
              f" [{m['serie_indice'] or ''}]\n  Etiquetas {', '.join(m['tags'])}\n  PDF      {m['url']}")
        if m.get("clave"):
            print(f"  Clave    {m['clave']}\n  Zotero   case · colección «{m['coleccion']}»")
    if r.get("puerta") and not r["puerta"]["libre"]:
        print(f"\n  ✗ {r['puerta']['aviso']}")
    elif r.get("ingreso") and r["puerta"]["zotero_abierto"]:
        print("\n  ✗ Zotero está abierto: ciérrelo para crear el ítem.")
    if r.get("mensaje"):
        print(f"\n  {r['mensaje']}")
    for s in r.get("siguiente", []):
        print(f"  · {s}")
    if r["estado"] == "por-traer":
        print("\n  Simulación: nada se descargó ni se escribió. Con --aplicar se trae (Calibre cerrado).")


def json_de(r: dict) -> str:
    return json.dumps(r, ensure_ascii=False, indent=2, default=str)
