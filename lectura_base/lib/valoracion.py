"""lectura_base/lib/valoracion.py — las estrellas de un libro, desde cualquier ventana (decisiones §9.39).

Objetivo: que una estrella puesta en Qillqa, Ñawinchay, Biblioteca Studio o Calibre sea la misma en todas.
Método: el dueño es Calibre (`rating`, de 0 a 10; dos puntos por estrella) y no hay otra copia. Calibre no admite que se
  le escriba abierto, así que lo pedido desde fuera se apunta en `valoraciones` con el valor que Calibre tenía
  (`vista`) y se lleva por la puerta en cuanto se puede (`llevar`: al pedirlo o en el ciclo de cada hora). Mientras,
  todas muestran lo pedido. Si Calibre cambió después de pedirlo, manda Calibre.
  `quitada` recuerda que un libro se quedó sin estrellas en Calibre, para que la sincronía con Zotero quite allí la
  etiqueta en vez de devolverla.
Límite: con Calibre abierto, lo pedido entra al cerrarlo.
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

from lectura_base.lib import base

ORIGENES = ("base", "nawinchay", "yachay")
ESTRELLAS = re.compile(r"^[⭐★]+$")


class SinLibro(LookupError):
    """El libro no está en Calibre."""


def estrellas(puntos) -> int:
    """De 0 a 10 puntos de Calibre a 0 a 5 estrellas (la media sube, como en la sincronía con Zotero)."""
    return min(5, int((puntos or 0) / 2 + 0.5))


# ------------------------------------------------------------------------------------------------------- lo que hay en Calibre
def _calibre() -> sqlite3.Connection:
    return sqlite3.connect(Path(base.env("CALIBRE_DB")).resolve().as_uri() + "?mode=ro", uri=True, timeout=5)


def _hay_tabla(c, nombre: str) -> bool:
    return c.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (nombre,)).fetchone() is not None


def de_calibre() -> dict[int, int]:
    """{libro: puntos} de todos los libros de Calibre (0 si no tiene). Solo lee."""
    c = _calibre()
    try:
        salida = {int(i): 0 for (i,) in c.execute("SELECT id FROM books")}
        if _hay_tabla(c, "books_ratings_link"):
            for libro, puntos in c.execute("SELECT l.book, r.rating FROM books_ratings_link l JOIN ratings r ON r.id = l.rating"):
                if libro in salida:
                    salida[int(libro)] = int(puntos or 0)
        return salida
    finally:
        c.close()


# ------------------------------------------------------------------------------------------------------------ las reglas, puras
def vigente(calibre: int, fila: dict | None) -> int:
    """Los puntos que se muestran: lo pedido, mientras Calibre siga como estaba al pedirlo; si no, lo de Calibre."""
    if fila and fila["pedida"] is not None and fila["vista"] == calibre:
        return fila["pedida"]
    return calibre


def al_dia(libro: int, calibre: int, fila: dict | None, momento: str) -> dict | None:
    """La fila de un libro tras mirar Calibre; None si no hay nada que apuntar."""
    if fila is None:
        return {"calibre_id": libro, "vista": calibre, "pedida": None, "origen": "", "momento": momento, "quitada": None} if calibre else None
    if calibre == fila["vista"]:
        return fila
    quitada = None if calibre else (momento if fila["vista"] else fila["quitada"])
    return {**fila, "vista": calibre, "pedida": None, "momento": momento, "quitada": quitada}


# --------------------------------------------------------------------------------------------------------------- lo que se hace
def leer() -> dict[int, dict]:
    """{libro: {estrellas, puntos, pendiente}} de los que tienen estrellas o algo pedido. Solo lee."""
    filas, salida = base.valoraciones(), {}
    for libro, calibre in de_calibre().items():
        puntos = vigente(calibre, filas.get(libro))
        if puntos or puntos != calibre:
            salida[libro] = {"estrellas": estrellas(puntos), "puntos": puntos, "pendiente": puntos != calibre}
    return salida


def pedir(libro: int, cuantas: int, origen: str = "base", aplicar: bool = False) -> dict:
    """Pone `cuantas` estrellas (0 las quita). Apunta lo pedido; llevarlo a Calibre es `llevar`."""
    if not 0 <= int(cuantas) <= 5:
        raise ValueError("las estrellas van de 0 a 5")
    if origen not in ORIGENES:
        raise ValueError(f"origen desconocido: {origen} (uno de {', '.join(ORIGENES)})")
    actual = de_calibre()
    if libro not in actual:
        raise SinLibro(f"el libro {libro} no está en Calibre")
    calibre, puntos, momento = actual[libro], int(cuantas) * 2, base.ahora()
    igual = estrellas(calibre) == int(cuantas)          # 4,5 estrellas ya son 5: pedir 5 no las toca

    def cambio(filas: dict) -> list[dict]:
        antes = filas.get(libro)
        fila = al_dia(libro, calibre, antes, momento) or {"calibre_id": libro, "vista": calibre, "quitada": None}
        if igual and antes is None:
            return []
        return [{**fila, "pedida": None if igual else puntos, "origen": origen, "momento": momento}]

    if aplicar:
        base.cambiar_valoraciones(cambio)
    return {"calibre_id": libro, "estrellas": int(cuantas), "antes": estrellas(calibre), "pendiente": not igual}


def observar() -> int:
    """Pone la bitácora al día con Calibre (y con Zotero, si hay estrellas quitadas por llevar). Cuántas filas cambió."""
    calibre, filas, momento = de_calibre(), base.valoraciones(), base.ahora()
    hechas = _sin_estrella_en_zotero([b for b, f in filas.items() if f["quitada"]])

    def cambio(ahora_: dict) -> list[dict]:
        salida = []
        for libro in calibre.keys() | ahora_.keys():
            antes = ahora_.get(libro)
            fila = al_dia(libro, calibre.get(libro, 0), antes, momento)
            if fila and fila["quitada"] and (libro in hechas and antes["quitada"] == fila["quitada"] or libro not in calibre):
                fila = {**fila, "quitada": None}
            if fila is not None and fila != antes:
                salida.append(fila)
        return salida

    if not cambio(filas):            # una hora sin cambios no abre la base para escribir
        return 0
    return len(base.cambiar_valoraciones(cambio))


def _sin_estrella_en_zotero(libros: list[int]) -> set[int]:
    """De esos libros, los que ya no tienen la etiqueta de estrellas en Zotero (o no están allí)."""
    if not libros:
        return set()
    from lectura_base.lib.adaptadores import zotero
    c = _calibre()
    try:
        col = c.execute("SELECT id FROM custom_columns WHERE label = 'zotero_key'").fetchone()
        claves = {int(b): str(v).strip() for b, v in c.execute(f"SELECT book, value FROM custom_column_{int(col[0])}") if v} if col else {}
    finally:
        c.close()
    try:
        with zotero.copia(zotero.ruta_zotero()) as z:
            con = {k for k, t in z.execute("SELECT i.key, t.name FROM itemTags it JOIN tags t ON t.tagID = it.tagID "
                                           "JOIN items i ON i.itemID = it.itemID WHERE it.type = 0") if ESTRELLAS.match(t)}
    except (sqlite3.Error, OSError):
        return set()                 # Zotero no se pudo leer: se vuelve a mirar en la próxima vuelta
    return {b for b in libros if claves.get(b) not in con}


def quitadas() -> set[int]:
    """Los libros que se quedaron sin estrellas en Calibre y aún las tienen en Zotero: lo que pregunta su sincronía."""
    return {b for b, f in base.valoraciones().items() if f["quitada"]}


def pendientes() -> dict[int, int]:
    """{libro: puntos} pedidos que Calibre aún no tiene."""
    calibre, salida = de_calibre(), {}
    for libro, fila in base.valoraciones().items():
        if libro in calibre and vigente(calibre[libro], fila) != calibre[libro]:
            salida[libro] = fila["pedida"]
    return salida


@contextmanager
def _a_stderr():
    """Lo que imprimen la puerta y calibre-debug va a stderr: stdout es del informe y del JSON."""
    import contextlib
    with contextlib.redirect_stdout(sys.stderr):
        yield


def _escribir_en_calibre(plan: dict[int, int]) -> None:
    """Los puntos, por la puerta: Calibre cerrado, candado, respaldo verificado y su propia API."""
    sys.path.insert(0, str(base.REPO / "lib"))
    import escribir
    biblioteca = base.env("BIBLIOTECA_DIR")
    with escribir.puerta("estrellas", calibre=biblioteca), tempfile.TemporaryDirectory() as tmp:
        archivo = Path(tmp) / "plan.json"
        archivo.write_text(json.dumps({"rating": {str(b): p for b, p in plan.items()}}), encoding="utf-8")
        r = subprocess.run(["calibre-debug", "-e", str(base.REPO / "lib" / "escribir.py"), "aplicar-plan", biblioteca, str(archivo)],
                           capture_output=True, text=True, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
        if r.returncode != 0:
            raise RuntimeError(f"Calibre no aceptó las estrellas: {(r.stderr or r.stdout).strip()[-400:]}")


def desde_ventana(libro: int, cuantas: int, origen: str) -> dict:
    """Lo que hace una ventana al tocar una estrella (en un hilo): la misma orden de terminal que usa Qillqa, en otro proceso,
    porque la puerta cambia el entorno y la salida del proceso que la abre. {estrellas, pendiente, motivo} o RuntimeError."""
    r = subprocess.run([sys.executable or "python3", str(base.REPO / "lectura_base" / "main.py"), "estrellas", str(int(libro)),
                        str(int(cuantas)), "--origen", origen, "--aplicar", "--json"], capture_output=True, text=True, timeout=300)
    if r.returncode != 0:
        raise RuntimeError((r.stderr.strip().splitlines() or ["sin respuesta"])[-1])
    return json.loads(r.stdout)


def llevar(aplicar: bool = False) -> dict:
    """Lo pedido → Calibre. {llevadas: {libro: puntos}, pendientes: {…}, motivo}: con Calibre abierto, otra escritura en
    curso o sin el SSD de respaldos no se lleva nada, queda pendiente y `motivo` lo dice. Lo que se pida mientras tanto (quien
    lo pidió halló la puerta ocupada) se lleva en otra vuelta."""
    r = _llevar_tanda(aplicar)
    llevadas = dict(r["llevadas"])
    for _vuelta in range(3):
        if r["motivo"] or not r["llevadas"] or not r["pendientes"]:
            break
        r = _llevar_tanda(aplicar)
        llevadas.update(r["llevadas"])
    return {**r, "llevadas": llevadas}


def _llevar_tanda(aplicar: bool) -> dict:
    plan = pendientes()
    if not plan or not aplicar:
        return {"llevadas": {}, "pendientes": plan, "motivo": ""}
    try:
        with _a_stderr():
            _escribir_en_calibre(plan)
    except SystemExit:
        return {"llevadas": {}, "pendientes": plan, "motivo": "el SSD de respaldos no está conectado"}
    except Exception as e:  # noqa: BLE001 — abierto, ocupado o rechazado: queda pendiente y se dice
        return {"llevadas": {}, "pendientes": plan, "motivo": str(e)}
    quedo, momento = de_calibre(), base.ahora()
    llevadas = {b: p for b, p in plan.items() if quedo.get(b) == p}

    def cambio(filas: dict) -> list[dict]:
        """Se apunta lo llevado, no «lo que hay»: si alguien pidió otra cosa mientras tanto, sigue pedida."""
        salida = []
        for libro, puntos in llevadas.items():
            f = filas[libro]
            quitada = None if puntos else (momento if f["vista"] else f["quitada"])
            salida.append({**f, "vista": puntos, "pedida": None if f["pedida"] == puntos else f["pedida"], "quitada": quitada})
        return salida

    if llevadas:
        base.cambiar_valoraciones(cambio)
    quedan = pendientes()
    return {"llevadas": llevadas, "pendientes": quedan, "motivo": "" if len(llevadas) == len(plan) else "Calibre no guardó todas"}
