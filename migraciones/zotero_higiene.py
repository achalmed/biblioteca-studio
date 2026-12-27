#!/usr/bin/env python3
"""migraciones/zotero_higiene.py — ZOTERO-HIGIENE: el lado de Zotero de M1 (`docs/decisiones.md` §2.19).

Objetivo: que lo que `pasos/m1.py` corrige en Calibre quede igual en Zotero. Con la política «Zotero manda» el
  sincronizador no sobrescribe un valor que Zotero ya tiene, así que una grafía corregida solo en Calibre quedaría como
  conflicto para siempre y las citas seguirían saliendo con la vieja.
Método: lee una copia de `zotero.sqlite` (solo lectura) y aplica las reglas de `higiene.py` a cada ítem vivo:
  las etiquetas manuales obsoletas pasan a su forma vigente (las automáticas no se tocan); la editorial (o institución,
  o universidad) que es una grafía variante pasa a su forma única; el ISBN-10 válido y solo pasa a 13 dígitos; el
  idioma que no es un código ISO 639-1 («spa», «English») pasa al suyo. Lo ensaya sobre otra copia: aplica, lee de
  vuelta, deshace y comprueba que todo vuelve. Solo con `--aplicar` escribe en la base real por la puerta (Zotero
  cerrado, candado, respaldo verificado), marca cada ítem como no sincronizado y deja el deshacer en `$RESPALDOS_DIR`.
Límite: título, autores, clave de cita, adjuntos y colecciones no cambian. Un campo con varios ISBN no se toca.

    python3 migraciones/zotero_higiene.py                 # simula: plan, ensayo y deshacer probado
    python3 migraciones/zotero_higiene.py --aplicar       # además lo escribe por la puerta
    python3 migraciones/zotero_higiene.py --deshacer <deshacer.json>
"""
from __future__ import annotations

import argparse
import contextlib
import csv
import json
import os
import sqlite3
import sys
from datetime import date, datetime
from pathlib import Path

AQUI = Path(__file__).resolve().parent
REPO = AQUI.parent
sys.path.insert(0, str(REPO / "lib"))
import escribir as E  # noqa: E402
import escribir_zotero as Z  # noqa: E402

sys.path.insert(0, str(AQUI))
import higiene as H  # noqa: E402

sys.path.insert(0, str(E.CORE))
import env  # noqa: E402  (core/env.py: ZOTERO_DB)

CAMPANA = "zotero-higiene"
EDITORIAL = ("publisher", "institution", "university")
TITULO = ("title", "nameOfAct", "caseName")      # el título, según el tipo del ítem
CAMPOS = (*EDITORIAL, "ISBN", "language", "date", *TITULO)


# ------------------------------------------------------------------ leer
def leer(ruta) -> dict[int, dict]:
    """{itemID: {key, campos: {campo: valor}, etiquetas: [manuales]}} de los ítems vivos (solo lectura)."""
    c = sqlite3.connect(f"file:{ruta}?mode=ro", uri=True)
    try:
        vivos = "i.itemID NOT IN (SELECT itemID FROM deletedItems)"
        items = {i: {"key": k, "campos": {}, "etiquetas": []} for i, k in c.execute(f"SELECT i.itemID, i.key FROM items i WHERE {vivos}")}
        marcas = ",".join("?" * len(CAMPOS))
        for i, campo, valor in c.execute(
                f"SELECT d.itemID, f.fieldName, v.value FROM itemData d JOIN fields f ON f.fieldID = d.fieldID "
                f"JOIN itemDataValues v ON v.valueID = d.valueID WHERE f.fieldName IN ({marcas})", CAMPOS):
            if i in items:
                items[i]["campos"][campo] = valor
        for i, nombre in c.execute("SELECT it.itemID, t.name FROM itemTags it JOIN tags t ON t.tagID = it.tagID WHERE it.type = 0"):
            if i in items:
                items[i]["etiquetas"].append(nombre)
    finally:
        c.close()
    for d in items.values():
        d["etiquetas"].sort()
    return items


# ------------------------------------------------------------------ el plan (puro)
def plan(items: dict[int, dict]) -> dict:
    """{cambios: [{itemID, key, campos: {campo: [antes, después]}, etiquetas: [antes, después] | None}], revisar}. Pura."""
    mapa, formas = H.etiquetas(), H.editoriales()
    formas_idioma, cortos = H.idiomas()
    cambios, revisar = [], []
    for item_id, d in sorted(items.items()):
        campos = {}
        for campo in EDITORIAL:
            v = d["campos"].get(campo)
            if v in formas:
                campos[campo] = [v, formas[v]]
        isbn = (d["campos"].get("ISBN") or "").strip()
        if isbn and " " not in isbn and "," not in isbn and len(H._digitos(isbn)) == 10:
            n13 = H.isbn13(isbn)
            if n13:
                campos["ISBN"] = [d["campos"]["ISBN"], n13]
            else:
                revisar.append({"key": d["key"], "campo": "ISBN", "valor": isbn, "motivo": "no es un ISBN válido"})
        idioma = (d["campos"].get("language") or "").strip()
        if idioma and not H.ISO_ZOTERO.fullmatch(idioma):
            clave = formas_idioma.get(idioma.lower())
            if clave:
                campos["language"] = [d["campos"]["language"], cortos[clave]]
            else:
                revisar.append({"key": d["key"], "campo": "language", "valor": idioma, "motivo": "idioma que no está en vocabulario/idiomas.yml"})
        nuevas = sorted({mapa.get(t, t) for t in d["etiquetas"]})
        etiquetas = [d["etiquetas"], nuevas] if nuevas != d["etiquetas"] else None
        if campos or etiquetas:
            cambios.append({"itemID": item_id, "key": d["key"], "campos": campos, "etiquetas": etiquetas})
    return {"_": "plan de la campaña ZOTERO-HIGIENE (generado por migraciones/zotero_higiene.py)", "campana": CAMPANA,
            "fecha": date.today().isoformat(), "cambios": cambios, "revisar": revisar}


# ------------------------------------------------------------------ escribir (por la puerta)
def aplicar(cur, p: dict, sentido: int = 1) -> int:
    """Escribe el plan (sentido 1) o lo deshace (-1) con las primitivas de la puerta. Devuelve cuántos valores tocó."""
    n = 0
    for c in p["cambios"]:
        for campo, par in c["campos"].items():
            valor = par[1 if sentido == 1 else 0]
            if valor is None:            # None es «el campo no existe»: se quita, y deshacer lo repone
                Z.z_del_field(cur, c["itemID"], campo)
            else:
                Z.z_set_field(cur, c["itemID"], campo, valor)
            n += 1
        if c.get("etiquetas"):
            Z.z_set_manual_tags(cur, c["itemID"], set(c["etiquetas"][1 if sentido == 1 else 0]))
            n += 1
    return n


def verificar(ruta, p: dict, sentido: int = 1) -> list[str]:
    """Lee de vuelta cada valor; devuelve las diferencias (vacía si todo quedó como debía)."""
    actuales, k, mal = leer(ruta), 1 if sentido == 1 else 0, []
    for c in p["cambios"]:
        d = actuales.get(c["itemID"], {"campos": {}, "etiquetas": []})
        for campo, par in c["campos"].items():
            if d["campos"].get(campo) != par[k]:
                mal.append(f"{c['key']} {campo}: se esperaba «{par[k]}», quedó «{d['campos'].get(campo)}»")
        if c.get("etiquetas") and d["etiquetas"] != sorted(c["etiquetas"][k]):
            mal.append(f"{c['key']} etiquetas: se esperaba {c['etiquetas'][k]}, quedó {d['etiquetas']}")
    return mal


@contextlib.contextmanager
def _puerta_de_copia(ruta):
    """La puerta abierta solo para una COPIA de trabajo (el ensayo): nunca para la base real."""
    if os.path.realpath(ruta) == os.path.realpath(env.ZOTERO_DB):
        raise E.PuertaCerrada("el ensayo no se hace sobre la base real")
    antes = {k: os.environ.get(k) for k in ("PUERTA_ZOTERO", "PUERTA_ZOTERO_DB")}
    os.environ.update(PUERTA_ZOTERO=E.ABIERTA, PUERTA_ZOTERO_DB=str(ruta))
    try:
        yield
    finally:
        for k, v in antes.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)


def _otros(ruta) -> tuple:
    """Lo que la campaña no debe mover: cuántos ítems, etiquetas automáticas, creadores y colecciones hay."""
    c = sqlite3.connect(f"file:{ruta}?mode=ro", uri=True)
    try:
        return tuple(c.execute(q).fetchone()[0] for q in (
            "SELECT count(*) FROM items", "SELECT count(*) FROM itemTags WHERE type = 1", "SELECT count(*) FROM itemCreators",
            "SELECT count(*) FROM collectionItems", "SELECT count(*) FROM itemAttachments"))
    finally:
        c.close()


def ensayar(copia, p: dict) -> list[str]:
    """Aplica sobre la copia, verifica, deshace y verifica de nuevo. Devuelve los problemas."""
    antes = _otros(copia)
    with _puerta_de_copia(copia):
        con = Z.conexion_zotero(copia)
        with con:
            aplicar(con.cursor(), p, 1)
        problemas = verificar(copia, p, 1)
        if _otros(copia) != antes:
            problemas.append(f"cambió algo ajeno a la campaña: {antes} → {_otros(copia)}")
        with con:
            aplicar(con.cursor(), p, -1)
        con.close()
    return problemas + [f"deshacer: {x}" for x in verificar(copia, p, -1)]


# ------------------------------------------------------------------ registro
def cuenta(p: dict) -> dict:
    n = {k: sum(k in c["campos"] for c in p["cambios"]) for k in CAMPOS}
    n["etiquetas"] = sum(bool(c.get("etiquetas")) for c in p["cambios"])
    return n


def resumen(p: dict) -> str:
    n = cuenta(p)
    return (f"{len(p['cambios'])} ítems con cambios: etiquetas {n['etiquetas']} · editorial "
            f"{n['publisher'] + n['institution'] + n['university']} · ISBN a 13 dígitos {n['ISBN']} · idioma a ISO 639-1 "
            f"{n['language']}; a revisar a mano: {len(p['revisar'])}")


def registrar(p: dict, carpeta: Path, titulo: str = "el lado de Zotero de M1") -> None:
    carpeta.mkdir(parents=True, exist_ok=True)
    (carpeta / "plan.json").write_text(json.dumps(p, ensure_ascii=False, indent=1), encoding="utf-8")
    with open(carpeta / "propuesta.tsv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter="\t")
        w.writerow(["zotero_key", "campo", "antes", "despues"])
        for c in p["cambios"]:
            for campo, (antes, despues) in c["campos"].items():
                w.writerow([c["key"], campo, antes, despues])
            if c.get("etiquetas"):
                antes, despues = (set(x) for x in c["etiquetas"])
                w.writerow([c["key"], "etiquetas", ", ".join(sorted(antes - despues)), ", ".join(sorted(despues - antes))])
        for r in p["revisar"]:
            w.writerow([r["key"], f"{r['campo']} (revisar a mano)", r["valor"], r["motivo"]])
    (carpeta / "resumen.md").write_text(
        f"---\ntipo: registro\ntitulo: \"Campaña {p['campana'].upper()} ({p['fecha']})\"\ncreado: {p['fecha']}\n---\n"
        f"# {carpeta.name}/ — {titulo}\n\n- {resumen(p)}\n"
        "- ensayo sobre copia: cada valor leído de vuelta y deshecho; ítems, etiquetas automáticas, creadores, colecciones y adjuntos intactos\n",
        encoding="utf-8")


# ------------------------------------------------------------------ principal
def campana(nombre: str, titulo: str, hacer_plan, descripcion: str, argv=None) -> int:
    """El ciclo de una campaña de Zotero: plan (`hacer_plan(items)`), registro, ensayo sobre copia con su deshacer y,
    con `--aplicar`, la escritura por la puerta. Lo usan esta campaña y `zotero_m2.py`."""
    a = argparse.ArgumentParser(description=descripcion)
    a.add_argument("--aplicar", action="store_true", help="escribir en la base real por la puerta")
    a.add_argument("--deshacer", metavar="JSON", help="volver atrás una aplicación (el deshacer.json que dejó)")
    args = a.parse_args(argv)
    real = Path(env.ZOTERO_DB)
    trabajo = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "migraciones" / nombre

    if args.deshacer:
        p = json.loads(Path(args.deshacer).read_text(encoding="utf-8"))
        with E.puerta("migraciones", zotero=real):
            con = Z.conexion_zotero(real)
            with con:
                n = aplicar(con.cursor(), p, -1)
            con.close()
        mal = verificar(real, p, -1)
        print(f"deshecho: {n} valores" + ("" if not mal else "\n" + "\n".join(mal)))
        return 1 if mal else 0

    copia = E.copia_de_trabajo(real, trabajo / "plan.sqlite")
    p = hacer_plan(leer(copia))
    # Una pasada nueva el mismo día no pisa el registro de la anterior (puede estar ya aplicada): «-b», «-c»…
    destino = AQUI / f"{nombre}-{p['fecha']}"
    for letra in "bcdefgh":
        if not destino.exists() or not p["cambios"]:
            break
        destino = AQUI / f"{nombre}-{p['fecha']}-{letra}"
    if p["cambios"] or not destino.exists():
        registrar(p, destino, titulo)
    print(resumen(p))
    problemas = ensayar(E.copia_de_trabajo(real, trabajo / "ensayo.sqlite"), p)
    if problemas:
        print("✗ el ensayo falló:\n" + "\n".join(problemas[:20]))
        return 1
    print("✓ ensayo sobre una copia: cada valor escrito, leído de vuelta y deshecho")
    if not args.aplicar:
        print("Simulación: la base real no se tocó (--aplicar para escribir por la puerta).")
        return 0
    try:
        with E.puerta("migraciones", zotero=real):
            p = hacer_plan(leer(real))   # lo que se deshace es lo que había al abrir la puerta, no en la copia del plan
            # con la hora: dos aplicaciones el mismo día nunca comparten archivo de deshacer (el 2026-12-27 la segunda
            # pasada de M2 pisó el de la primera, que hubo que rehacer desde el plan registrado)
            deshacer = E.raiz_respaldos() / "migraciones" / "zotero" / f"{destino.name}-{datetime.now():%H%M%S}-deshacer.json"
            deshacer.parent.mkdir(parents=True, exist_ok=True)
            deshacer.write_text(json.dumps(p, ensure_ascii=False, indent=1), encoding="utf-8")
            con = Z.conexion_zotero(real)
            with con:
                n = aplicar(con.cursor(), p, 1)
            con.close()
    except E.PuertaCerrada as e:
        print(f"✗ {e}")
        return 75
    mal = verificar(real, p, 1)
    print(f"aplicado: {n} valores en {len(p['cambios'])} ítems; deshacer: {deshacer}" + ("" if not mal else "\n" + "\n".join(mal)))
    return 1 if mal else 0


def main(argv=None) -> int:
    return campana(CAMPANA, "el lado de Zotero de M1", plan, __doc__.split("\n\n")[0], argv)


if __name__ == "__main__":
    raise SystemExit(main())
