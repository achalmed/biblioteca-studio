#!/usr/bin/env python3
"""lib/vocabulario.py — el vocabulario cerrado de la biblioteca y su validador (modelo de metadatos §4.4, R-M2; M0).

Objetivo: que un valor fuera del vocabulario no entre a Calibre. Hasta el 2026-12-27 «vocabulario cerrado» quería
  decir «lo que ya hay en la base»: lo que una campaña limpiaba volvía con la ingesta siguiente.
Método: `vocabulario/*.yml` es la única sede (etiquetas, unidad docente, subtipos, idiomas, editoriales). La puerta
  (`lib/escribir.py`, `lib/escribir.sh`) llama aquí antes de cada escritura:
    - un valor que no está en su archivo se NIEGA (salida 65) y nada se escribe;
    - uno `obsoleta` se admite con aviso hasta que su campaña lo migre (decirlo no rompe la ingesta viva);
    - uno `vigente` o `revisar` pasa en silencio; una editorial que es grafía variante de otra, con aviso.
  Solo se miran los campos gobernados (`tags`, `#clasificador`, `#sub_tipo`, `languages`, `publisher`).
Uso:
    vocabulario.py verificar [--biblioteca metadata.db]  → los archivos son coherentes; con la base (solo lectura),
                                                           además qué valores en uso no están en el vocabulario
    vocabulario.py validar-args ORDEN ARGS…              → los argumentos de un `calibredb ORDEN` (lo llama escribir.sh)
    vocabulario.py validar-plan PLAN.json                → un plan {campo: {libro: valor}} o una campaña
    vocabulario.py volcar                                → todo en JSON (para quien no tiene PyYAML: calibre-debug)
Entorno: VOCABULARIO_DIR (otra carpeta: las pruebas); VOCABULARIO_MODO=avisar (no niega: solo para ensayar una
  campaña que todavía escribe valores de transición; por omisión, `exigir`).
Límite: no lee ni escribe ninguna base salvo `verificar --biblioteca`, que abre `metadata.db` con mode=ro.
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
import subprocess
import sys
from pathlib import Path

LIB = Path(__file__).resolve().parent
SALIDA_FUERA = 65          # EX_DATAERR: el dato no es válido
ARCHIVOS = ("etiquetas", "unidad_docente", "subtipos", "idiomas", "editoriales", "niveles", "generos")
# campo de Calibre → (archivo, clave raíz); `publisher` va aparte (lista abierta con variantes)
GOBERNADOS = {"tags": "etiquetas", "#clasificador": "unidad_docente", "#sub_tipo": "subtipos", "languages": "idiomas"}
ADMITIDOS = {"vigente", "revisar"}
_SLUG = re.compile(r"[a-z0-9]+(_[a-z0-9]+)*")
_cache: dict | None = None


class FueraDeVocabulario(ValueError):
    """Un valor que no está en el vocabulario: la escritura no se hace."""


def raiz() -> Path:
    return Path(os.environ.get("VOCABULARIO_DIR") or LIB.parent / "vocabulario")


def cargar(fresco: bool = False) -> dict:
    """{archivo: {valor: ficha}} de `vocabulario/*.yml`. Sin PyYAML (dentro de calibre-debug) lo pide al intérprete
    de las suites, que sí lo tiene."""
    global _cache
    if _cache is not None and not fresco:
        return _cache
    try:
        import yaml
    except ImportError:
        r = subprocess.run([os.environ.get("CORE_PYTHON") or "/usr/bin/python3", str(Path(__file__).resolve()), "volcar"],
                           capture_output=True, text=True, env=dict(os.environ))
        if r.returncode:
            raise RuntimeError(f"no se pudo leer el vocabulario: {r.stderr.strip()[:300]}")
        _cache = json.loads(r.stdout)
        return _cache
    v = {}
    for nombre in ARCHIVOS:
        ruta = raiz() / f"{nombre}.yml"
        if not ruta.exists():
            raise RuntimeError(f"falta {ruta}: sin vocabulario la puerta no escribe")
        v[nombre] = (yaml.safe_load(ruta.read_text(encoding="utf-8")) or {}).get(nombre) or {}
    _cache = v
    return v


def tipo_documental(rotulo) -> dict | None:
    """Dónde va en Calibre el rótulo de género de la catalogación (§2.21): {"#clasificador": v} si es una unidad docente
    vigente, {"#sub_tipo": x} o {} (lo dice `#item_type`) si es un género de `generos.yml`; None si no se conoce."""
    v, rotulo = cargar(), str(rotulo or "").strip()
    if (v["unidad_docente"].get(rotulo) or {}).get("estado") == "vigente":
        return {"#clasificador": rotulo}
    if rotulo in v["generos"]:
        sub = (v["generos"][rotulo] or {}).get("sub_tipo")
        return {"#sub_tipo": sub} if sub else {}
    return None


def rotulos() -> list[str]:
    """Los rótulos que la catalogación puede usar: las unidades docentes vigentes y los géneros."""
    v = cargar()
    return [k for k, f in v["unidad_docente"].items() if (f or {}).get("estado") == "vigente"] + list(v["generos"])


def _campo(nombre: str) -> str:
    n = nombre.strip()
    return "#" + n if n in ("clasificador", "sub_tipo") else n


def _lista(valor) -> list[str]:
    if valor is None:
        return []
    if isinstance(valor, (list, tuple, set, frozenset)):
        return [str(x).strip() for x in valor if str(x).strip()]
    return [x.strip() for x in str(valor).split(",") if x.strip()]


def revisar(campo: str, valores) -> tuple[list[str], list[str]]:
    """(errores, avisos) de escribir `valores` en `campo`. Un campo que el vocabulario no gobierna no da nada."""
    campo = _campo(campo)
    v = cargar()
    errores, avisos = [], []
    if campo == "publisher":
        variantes = {x: canon for canon, f in v["editoriales"].items() for x in (f or {}).get("variantes") or []}
        for x in ([str(valores).strip()] if valores else []):
            if x in variantes:
                avisos.append(f"publisher «{x}» es una grafía de «{variantes[x]}» (vocabulario/editoriales.yml)")
        return errores, avisos
    archivo = GOBERNADOS.get(campo)
    if not archivo:
        return errores, avisos
    fichas = v[archivo]
    solo_uno = campo in ("#clasificador", "#sub_tipo")
    for x in ([str(valores).strip()] if solo_uno and valores not in (None, "") else [] if solo_uno else _lista(valores)):
        f = fichas.get(x)
        if f is None:
            if campo == "languages":
                canon = next((k for k, g in fichas.items() if x in ((g or {}).get("variantes") or [])), None)
                pista = f"; escriba «{canon}»" if canon else ""
            else:
                pista = ""
            errores.append(f"{campo} «{x}» no está en vocabulario/{archivo}.yml{pista}")
        elif campo != "languages" and (f or {}).get("estado", "vigente") not in ADMITIDOS:
            destino = (f or {}).get("destino")
            avisos.append(f"{campo} «{x}» es {f.get('estado')}" + (f": pasa a «{destino}»" if destino else ": se vacía")
                          + f" (vocabulario/{archivo}.yml)")
    return errores, avisos


def de_plan(plan: dict) -> dict[str, list]:
    """Los valores gobernados de un plan {campo: {libro: valor}} o de una campaña (`campos`, `items_renombrar`)."""
    campos = plan.get("campos") if isinstance(plan.get("campos"), dict) else None
    if campos is None and not any(k in plan for k in ("enum_antes", "enum_despues", "items_renombrar", "autores_renombrar",
                                                     "autores_sort", "columnas_borrar")):
        campos = plan
    salida: dict[str, list] = {}
    for campo, valores in (campos or {}).items():
        c = _campo(campo)
        if c in GOBERNADOS or c == "publisher":
            for x in (valores or {}).values():
                salida.setdefault(c, []).append(x)
    for campo, pares in (plan.get("items_renombrar") or {}).items() if campos is not plan else ():
        c = _campo(campo)
        if c in GOBERNADOS or c == "publisher":
            salida.setdefault(c, []).extend(pares.values())
    return salida


_OPC_ADD = {"--tags": "tags", "-T": "tags", "--languages": "languages", "-l": "languages", "--publisher": "publisher",
            "-p": "publisher"}


def de_args(orden: str, args) -> dict[str, list]:
    """Los valores gobernados de los argumentos de `calibredb ORDEN` (add, set_metadata, set_custom)."""
    args = [str(a) for a in args]
    salida: dict[str, list] = {}
    if orden == "set_custom":
        pos = [a for a in args if not a.startswith("-")]
        if len(pos) >= 3 and _campo(pos[0].lstrip("#")) in GOBERNADOS:
            salida.setdefault(_campo(pos[0].lstrip("#")), []).append(pos[2])
        return salida
    i = 0
    while i < len(args):
        a = args[i]
        opcion, _, pegado = a.partition("=") if a.startswith("--") else (a, "", "")
        valor = pegado if pegado else (args[i + 1] if i + 1 < len(args) else "")
        if opcion in ("--field", "-f") and orden == "set_metadata":
            nombre, _, texto = valor.partition(":")
            c = _campo(nombre)
            if c in GOBERNADOS or c == "publisher":
                salida.setdefault(c, []).append(texto)
            i += 1 if pegado else 2
            continue
        if opcion in _OPC_ADD and orden in ("add", "add_format", "set_metadata"):
            salida.setdefault(_OPC_ADD[opcion], []).append(valor)
            i += 1 if pegado else 2
            continue
        i += 1
    return salida


def exigir(valores_por_campo: dict[str, list], quien: str = "") -> list[str]:
    """Niega (FueraDeVocabulario) si algún valor no está en el vocabulario; devuelve los avisos, ya impresos."""
    errores, avisos = [], []
    for campo, valores in valores_por_campo.items():
        for v in valores:
            e, a = revisar(campo, v)
            errores += e
            avisos += a
    avisos = list(dict.fromkeys(avisos))
    errores = list(dict.fromkeys(errores))
    for a in avisos:
        print(f"[AVISO] vocabulario: {a}", file=sys.stderr)
    if errores:
        texto = (f"vocabulario{' (' + quien + ')' if quien else ''}: " + "; ".join(errores[:8])
                 + (f" … y {len(errores) - 8} más" if len(errores) > 8 else "")
                 + ". Añada una fila al archivo (con su rótulo y su padre) o use un valor que ya esté.")
        if os.environ.get("VOCABULARIO_MODO") == "avisar":
            print(f"[AVISO] {texto} (VOCABULARIO_MODO=avisar: no se niega)", file=sys.stderr)
        else:
            raise FueraDeVocabulario(texto)
    return avisos


# ------------------------------------------------------------------ coherencia de los archivos
def verificar(biblioteca: str | None = None) -> tuple[list[str], list[str]]:
    """(fallos, notas): los archivos entre sí y, con `biblioteca` (metadata.db, solo lectura), contra lo que está en uso."""
    v = cargar(fresco=True)
    fallos, notas = [], []
    et = v["etiquetas"]
    for nombre, f in et.items():
        f = f or {}
        estado = f.get("estado")
        if estado not in ("vigente", "revisar", "obsoleta"):
            fallos.append(f"etiquetas «{nombre}»: estado «{estado}» desconocido")
        if estado == "vigente" and not _SLUG.fullmatch(str(nombre)):
            fallos.append(f"etiquetas «{nombre}»: vigente y no es snake_case sin tildes")
        destino = f.get("destino")
        if estado == "obsoleta" and destino and not str(destino).startswith("#"):
            if destino not in et:
                fallos.append(f"etiquetas «{nombre}»: su destino «{destino}» no existe")
            elif (et[destino] or {}).get("estado") == "obsoleta":
                fallos.append(f"etiquetas «{nombre}»: su destino «{destino}» también es obsoleta")
        if estado == "obsoleta" and destino and str(destino).startswith("#sub_tipo:") \
                and destino.split(":", 1)[1] not in v["subtipos"]:
            fallos.append(f"etiquetas «{nombre}»: el subtipo de destino «{destino}» no existe")
        padre = f.get("padre")
        if padre:
            if padre not in et:
                fallos.append(f"etiquetas «{nombre}»: su padre «{padre}» no existe")
            else:
                visto, p = {nombre}, padre
                while p:
                    if p in visto:
                        fallos.append(f"etiquetas «{nombre}»: ciclo de padres en «{p}»")
                        break
                    visto.add(p)
                    p = (et.get(p) or {}).get("padre")
        if f.get("fuente") == "unesco" and not str(f.get("uri", "")).startswith("http://vocabularies.unesco.org/"):
            fallos.append(f"etiquetas «{nombre}»: fuente unesco sin su uri")
    for nombre, f in v["generos"].items():
        sub = (f or {}).get("sub_tipo")
        if sub and (v["subtipos"].get(sub) or {}).get("estado") != "vigente":
            fallos.append(f"generos «{nombre}»: su subtipo «{sub}» no es un subtipo vigente")
        if (v["unidad_docente"].get(nombre) or {}).get("estado") == "vigente":
            fallos.append(f"generos «{nombre}»: es también una unidad docente vigente")
    for nombre, f in v["unidad_docente"].items():
        d = (f or {}).get("destino") or ""
        if d.startswith("#sub_tipo:") and d.split(":", 1)[1] not in v["subtipos"]:
            fallos.append(f"unidad_docente «{nombre}»: el subtipo de destino «{d}» no existe")
    for nombre, f in v["subtipos"].items():
        d = (f or {}).get("destino")
        if d and d not in v["subtipos"]:
            fallos.append(f"subtipos «{nombre}»: su destino «{d}» no existe")
    vistas = {}
    for canon, f in v["editoriales"].items():
        for x in (f or {}).get("variantes") or []:
            if x in v["editoriales"] or x in vistas:
                fallos.append(f"editoriales: «{x}» es variante de «{canon}» y también de otra forma o forma única")
            vistas[x] = canon
    codigos = {}
    for k, f in v["idiomas"].items():
        if not re.fullmatch(r"[a-z]{3}", str(k)):
            fallos.append(f"idiomas «{k}»: la clave no es ISO 639-2")
        for x in (f or {}).get("variantes") or []:
            if x in codigos or x in v["idiomas"]:
                fallos.append(f"idiomas: «{x}» repetida")
            codigos[x] = k
    cuenta = {e: sum(1 for f in et.values() if (f or {}).get("estado") == e) for e in ("vigente", "revisar", "obsoleta")}
    notas.append(f"etiquetas: {len(et)} ({cuenta['vigente']} vigentes, {cuenta['revisar']} por revisar, "
                 f"{cuenta['obsoleta']} obsoletas); con concepto UNESCO {sum(1 for f in et.values() if (f or {}).get('fuente') == 'unesco')}; "
                 f"con padre {sum(1 for f in et.values() if (f or {}).get('padre'))}")
    if biblioteca:
        c = sqlite3.connect(f"file:{biblioteca}?mode=ro", uri=True)
        try:
            col = {l: (i, n) for i, l, n in c.execute("select id,label,normalized from custom_columns")}

            def en_uso(etiqueta):
                if etiqueta not in col or not col[etiqueta][1]:
                    return []
                i = col[etiqueta][0]
                return c.execute(f"select v.value,count(*) from books_custom_column_{i}_link l join custom_column_{i} v "
                                 f"on v.id=l.value group by 1").fetchall()
            usos = {"tags": c.execute("select t.name,count(l.book) from tags t join books_tags_link l on l.tag=t.id "
                                      "group by t.id").fetchall(),
                    "#clasificador": en_uso("clasificador"), "#sub_tipo": en_uso("sub_tipo"),
                    "languages": c.execute("select g.lang_code,count(*) from books_languages_link l join languages g "
                                           "on g.id=l.lang_code group by 1").fetchall()}
        finally:
            c.close()
        for campo, filas in usos.items():
            fichas = v[GOBERNADOS[campo]]
            fuera = [(x, n) for x, n in filas if x not in fichas]
            obsoletas = [(x, n) for x, n in filas if (fichas.get(x) or {}).get("estado") == "obsoleta"]
            if fuera:
                fallos.append(f"{campo}: {len(fuera)} valores en uso fuera del vocabulario "
                              f"({sum(n for _, n in fuera)} libros): " + ", ".join(f"«{x}»" for x, _ in fuera[:10]))
            notas.append(f"{campo}: {len(filas)} valores en uso; obsoletos por migrar {len(obsoletas)} "
                         f"({sum(n for _, n in obsoletas)} libros)")
    return fallos, notas


def main(argv) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0 if argv else 2
    orden, args = argv[0], argv[1:]
    try:
        if orden == "volcar":
            json.dump(cargar(), sys.stdout, ensure_ascii=False)
            return 0
        if orden == "validar-args":
            if args:
                exigir(de_args(args[0], args[1:]), f"calibredb {args[0]}")
            return 0
        if orden == "validar-plan":
            exigir(de_plan(json.loads(Path(args[0]).read_text(encoding="utf-8"))), Path(args[0]).name)
            return 0
        if orden == "tipo-documental":      # para Bash: un «campo:valor» por línea; 1 si el rótulo no se conoce
            campos = tipo_documental(args[0] if args else "")
            if campos is None:
                return 1
            print("\n".join(f"{k}:{x}" for k, x in campos.items()), end="\n" if campos else "")
            return 0
        if orden == "rotulos":
            print("\n".join(rotulos()))
            return 0
        if orden == "verificar":
            biblioteca = args[args.index("--biblioteca") + 1] if "--biblioteca" in args else None
            fallos, notas = verificar(biblioteca)
            for n in notas:
                print(f"  {n}")
            for f in fallos:
                print(f"✗ {f}")
            print("vocabulario: " + ("coherente" if not fallos else f"{len(fallos)} fallos"))
            return 1 if fallos else 0
    except FueraDeVocabulario as e:
        print(f"✗ {e}", file=sys.stderr)
        return SALIDA_FUERA
    print(f"orden desconocida: {orden}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
