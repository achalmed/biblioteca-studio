"""biblioteca_app/controladores/libros.py — el catálogo bibliográfico (reingeniería B2–B8, `docs/reingenieria.md`): los
libros de Calibre con sus metadatos editoriales y su lectura en KOReader (`servicios/catalogo.py`, en solo lectura) unidos
al índice de `lib/indice.py` (claves de Zotero y para citar, fichas, nota); la búsqueda avanzada, los filtros por
colección, autor, década y tipo, el orden y la cuadrícula o la lista; las portadas en miniatura (`gui_comun.miniaturas.ProveedorMiniaturas`);
la ficha editorial del libro actual y lo que se hace con él (abrir el documento con su aplicación, mostrarlo en Dolphin,
abrir en Calibre y en Zotero, la nota, copiar la clave); y las bandejas de trabajo. El enlace `biblioteca-studio://libro/<id>`
de los complementos lo abre. La ventana no escribe: lo que cambia la biblioteca es una operación (la CLI de su suite).
2026-11-22 (pedido del autor): el orden por colección e índice de serie, agrupar la lista con títulos (colección, autor,
tipo, década), el orden de cada grupo de filtros (más libros, nombre, recientes) y, además de metadata.db, el vigilante
mira el índice (lo reescribe el timer cada 30 min) y `zotero.sqlite`: si Zotero cambió, el índice se rehace solo (solo lee las
bases y escribe el JSON); lo que va de Zotero a Calibre sigue siendo la operación «Zotero ⇄ Calibre», por la puerta."""

from __future__ import annotations

import json
import os
import random
import subprocess
import sys
import threading
from pathlib import Path

from gui_comun.modelos import ModeloFiltrado, ModeloLista
from gui_comun.qt import QFileSystemWatcher, QObject, QSettings, QTimer, Property, Signal, Slot

from biblioteca_app.servicios import bibliografia as biblio
from biblioteca_app.servicios import catalogo as cat
from biblioteca_app.servicios import catalogo_epub, datos

ROLES = ("id", "titulo", "autores", "año", "serie", "tipo", "portada", "fuente", "zotero", "clave", "koProgreso", "koEstado",
         "fichas", "etiquetas", "seccion", "otro", "detalle", "nivel", "grupo", "paginas", "estrellas")
FILTROS = (("estrellas", "Estrellas"), ("coleccion", "Colección"), ("autor", "Autor"), ("decada", "Año"), ("tipo", "Tipo"))
TEXTO_KO = {"reading": "leyendo", "complete": "terminado", "abandoned": "abandonado"}


def _relaciones():
    """`lib/relaciones.py` del repo, el único escritor de los libros relacionados a mano (§9.33)."""
    if str(datos.REPO / "lib") not in sys.path:
        sys.path.insert(0, str(datos.REPO / "lib"))
    import relaciones
    return relaciones


def _mesas():
    """`lib/mesas.py` del repo, el único escritor de las mesas de trabajo propias (§9.25)."""
    if str(datos.REPO / "lib") not in sys.path:
        sys.path.insert(0, str(datos.REPO / "lib"))
    import mesas
    return mesas


def _hex(nombre: str) -> str:
    return "_hex_-" + nombre.encode("utf-8").hex()


def _miniatura(ruta: str) -> bytes | None:
    """La portada a 300 px de ancho, en JPEG (el catálogo en EPUB); None si no se deja leer."""
    from gui_comun.qt import QImage, Qt
    try:
        from PySide6.QtCore import QBuffer
    except ImportError:
        from PyQt6.QtCore import QBuffer
    img = QImage(ruta)
    if img.isNull():
        return None
    if img.width() > 300:
        img = img.scaledToWidth(300, Qt.TransformationMode.SmoothTransformation)
    b = QBuffer()
    b.open(QBuffer.OpenModeFlag.WriteOnly)
    return bytes(b.data()) if img.save(b, "JPEG", 80) else None


def _bytes(n: int) -> str:
    for unidad in ("B", "KB", "MB", "GB"):
        if n < 1024 or unidad == "GB":
            return f"{n:.0f} {unidad}" if unidad == "B" else f"{n:.1f} {unidad}"
        n /= 1024
    return ""


def _serie(l: dict) -> str:
    if not l["serie"]:
        return ""
    i = l["serie_indice"]
    return f"{l['serie']} [{i:g}]" if i is not None else l["serie"]


def fila(l: dict, seccion: str = "", grupo: str = "") -> dict:
    """Una tarjeta del catálogo (o de una bandeja); `grupo`, el título de su grupo en la lista agrupada."""
    return {"id": l["id"], "titulo": l["titulo"], "autores": " · ".join(l["autores"]) or "sin autor", "año": str(l["año"] or ""),
            "serie": _serie(l), "tipo": l["tipo"], "portada": bool(l["portada"]), "fuente": f"image://portadas/{l['id']}" if l["portada"] else "",
            "zotero": bool(l["zotero_key"]), "clave": l["clave"], "koProgreso": -1.0 if l["ko_progreso"] is None else float(l["ko_progreso"]),
            "koEstado": l["ko_estado"], "fichas": len(l["fichas"]), "etiquetas": ", ".join(l["etiquetas"]), "seccion": seccion,
            "otro": False, "detalle": "", "nivel": "", "grupo": grupo, "paginas": l.get("paginas") or 0,
            "estrellas": l.get("estrellas") or 0}


def copiar_archivos(elegidos: list[tuple[str, Path | None]], destino: Path) -> dict:
    """Copia cada archivo a `destino` con su nombre de Calibre. Si ya hay uno igual (mismo nombre y tamaño), no lo
    repite; si hay otro distinto con ese nombre, la copia lleva « (2)», « (3)»…; nunca se sobrescribe nada."""
    import shutil
    destino.mkdir(parents=True, exist_ok=True)
    copiados, estaban, faltan = [], [], []
    for titulo, ruta in elegidos:
        if ruta is None or not ruta.is_file():
            faltan.append(titulo)
            continue
        final = destino / ruta.name
        if final.exists() and final.stat().st_size == ruta.stat().st_size:
            estaban.append(final)
            continue
        n = 2
        while final.exists():
            final = destino / f"{ruta.stem} ({n}){ruta.suffix}"
            n += 1
        shutil.copy2(ruta, final)
        copiados.append(final)
    return {"copiados": copiados, "estaban": estaban, "faltan": faltan, "error": ""}


ESPERA_DB_MS = 1500
ESPERA_ZOTERO_MS = 20_000              # Zotero escribe a ráfagas mientras se edita: el índice se rehace cuando se calma
ENTRE_INDICES_S = 120                  # y no más de una vez cada dos minutos (Zotero también escribe al sincronizar)


def firma(ruta: Path) -> tuple:
    """(mtime en ns, tamaño) de un archivo, y los de su diario de SQLite si existen; () si no está."""
    partes = []
    for r in (ruta, ruta.with_name(ruta.name + "-wal"), ruta.with_name(ruta.name + "-journal")):
        try:
            st = os.stat(r)
        except OSError:
            continue
        partes.append((r.name, st.st_mtime_ns, st.st_size))
    return tuple(partes)



def texto_ids(d: dict) -> str:
    """«DOI resuelto en Crossref (2026-11-18)» o «DOI que no existe»: lo que el índice dice del identificador del libro (C12.5)."""
    v = d.get("verificacion_ids") or {}
    partes = []
    for tipo, nombre in (("doi", "DOI"), ("isbn", "ISBN")):
        e = v.get(tipo)
        if not d.get(tipo) or not e or e == "sin_identificador":
            continue
        partes.append({"existe": f"{nombre} resuelto", "no_existe": f"{nombre} que no existe", "discrepa": f"{nombre} de otro título: revísalo",
                       "mal_formado": f"{nombre} mal formado", "no_hallado": f"{nombre} no hallado en Open Library",
                       "sin_consultar": f"{nombre} sin consultar"}.get(e, e))
    return (" · ".join(partes) + (f" ({v['fecha']})" if v.get("fecha") else "")) if partes else ""

class Libros(QObject):
    cambiado = Signal()                 # el catálogo, las facetas, las bandejas y los contadores
    filtroCambiado = Signal()           # la búsqueda, los filtros, el orden o la forma (cuadrícula · lista)
    actualCambiado = Signal()           # el libro de la ficha
    bandejaCambiada = Signal()
    facetasCambiadas = Signal()         # las cuentas de los filtros (cambian con la búsqueda)
    vigilarCambiado = Signal()
    seleccionar = Signal(int)           # QML: lleva la cuadrícula a ese índice visible
    aviso = Signal(str, str)
    usosCambiados = Signal()            # los escritos que usan el libro de la ficha (decisiones §9.1)
    _usosListos = Signal(str, "QVariantList")
    _leido = Signal(object)             # la relectura en segundo plano terminó (llega al hilo de la ventana)
    _estrellasListas = Signal(str, int, int, object, str)   # libro, las que tenía, las pedidas, la respuesta y el error
    _indiceListo = Signal(int, str)     # el índice rehecho en un hilo (código, última línea)
    sincroniaCambiada = Signal()
    marcasCambiadas = Signal()          # la selección múltiple (o la copia a Descargas en curso)
    guardadasCambiadas = Signal()       # las búsquedas guardadas (§9.32)
    relacionesCambiadas = Signal()      # los libros relacionados a mano (§9.33)
    _catalogoListo = Signal(str, int, str)      # el catálogo en EPUB terminó: ruta, libros, error
    _copiado = Signal(object, str)      # la copia a Descargas terminó (llega al hilo de la ventana)

    def __init__(self, espacio, consola, env, ruta_indice: Path | None = None, escritorio=None, repo: Path = datos.REPO,
                 portadas=None, parent=None):
        super().__init__(parent)
        self.espacio, self.consola, self.env, self.escritorio, self.repo = espacio, consola, env, escritorio, Path(repo)
        self.portadas = portadas
        self._ruta_indice = ruta_indice
        self._s = QSettings()
        self._indice: dict = {"libros": {}}
        self._libros: list[dict] = []
        self._por_id: dict[str, dict] = {}
        self._planos: dict[str, dict] = {}      # los campos de la búsqueda ya normalizados, por id (catalogo.planos)
        self._coinciden: set[str] | None = None  # los ids que cumplen la búsqueda; None = sin búsqueda
        self._leyendo = False                   # una relectura en segundo plano en curso
        self._releer_otra = False               # y otra pedida mientras tanto
        self._leido.connect(self._aplicar)
        self._estrellasListas.connect(self._estrellas_listas)
        self._inmutable = False
        self._error = ""
        self._usos: list = []
        self._usos_de = ""
        self._usosListos.connect(self._poner_usos)
        self._busqueda = ""
        self._terminos: list = []
        self._filtros = {k: "" for k, _t in FILTROS}
        self._orden = str(self._s.value("catalogo/orden", "titulo") or "titulo")
        self._agrupar = str(self._s.value("catalogo/agrupar", "") or "")
        if self._agrupar not in dict(cat.AGRUPAR):
            self._agrupar = ""
        try:
            self._orden_facetas = {k: v for k, v in json.loads(str(self._s.value("catalogo/orden_facetas", "{}") or "{}")).items()
                                   if v in dict(cat.ORDENES_FACETA)}
        except (ValueError, AttributeError):
            self._orden_facetas = {}
        try:
            crudas = json.loads(str(self._s.value("catalogo/guardadas", "[]") or "[]"))
            self._guardadas = [{"nombre": str(g["nombre"]), "busqueda": str(g.get("busqueda", "")),
                                "filtros": {k: str(v) for k, v in dict(g.get("filtros") or {}).items() if k in self._filtros and v}} for g in crudas]
        except (ValueError, TypeError, KeyError):
            self._guardadas = []
        self._lista = str(self._s.value("catalogo/forma", "cuadricula") or "cuadricula") == "lista"
        self._facetas: dict = {}
        self._bandejas: dict = {}
        self._bandeja = ""
        self._entrada: list[dict] = []
        self._fichas_meta: list[dict] = []
        self._actual: dict = {}
        self._marcas: list[str] = []            # la selección múltiple, en el orden en que se eligió
        self._marcas_set: set[str] = set()
        self._version_marcas = 0
        self._ancla = -1
        self._copiando = False
        self._copiado.connect(self._copia_lista)
        self._filas = ModeloLista(ROLES, parent=self)
        self._modelo = ModeloFiltrado(self._filas, parent=self)
        self._modelo.aceptar_con(self._acepta)
        self._bandeja_filas = ModeloLista(ROLES, parent=self)
        # el vigilante de metadata.db (solo mira: la firma del archivo; releer es leer en solo lectura, como F6)
        self._db: Path | None = None
        self._firma_db: tuple = ()
        self._vigilar = str(self._s.value("catalogo/vigilar", "true")).lower() in ("true", "1")
        self._vigilante = QFileSystemWatcher(self)
        self._vigilante.fileChanged.connect(self._db_cambio)
        self._vigilante.directoryChanged.connect(self._db_cambio)
        self._espera_db = QTimer(self)
        self._espera_db.setSingleShot(True)
        self._espera_db.setInterval(ESPERA_DB_MS)
        self._espera_db.timeout.connect(self._releer_si_cambio)
        # Zotero (solo se mira la firma de zotero.sqlite): si cambió después del índice, el índice se rehace en un hilo
        self._zotero: Path | None = None
        self._firma_zotero: tuple = ()
        self._rehaciendo = False
        self._ultimo_indice = ""
        self._rehecho_en = float("-inf")
        self._espera_zotero = QTimer(self)
        self._espera_zotero.setSingleShot(True)
        self._espera_zotero.setInterval(ESPERA_ZOTERO_MS)
        self._espera_zotero.timeout.connect(self._zotero_calmo)
        self._indiceListo.connect(self._indice_listo)
        self.actualCambiado.connect(self.relacionesCambiadas)
        self._relaciones: list[dict] = []           # las de lib/relaciones.py y las de Zotero (§9.33)
        self._de_zotero: dict = {}
        self._haciendo_catalogo = False
        self._catalogoListo.connect(self._catalogo_listo)
        self.recargar()

    modelo = Property(QObject, lambda self: self._modelo, constant=True)
    bandejaModelo = Property(QObject, lambda self: self._bandeja_filas, constant=True)

    # ------------------------------------------------------------------ leer
    @Slot()
    def recargar(self) -> None:
        """Relee el índice y Calibre (en solo lectura), la entrada y las fichas: tras «Actualizar el índice», F6 o una aplicación."""
        self._aplicar(self._leer())

    def recargar_en_segundo_plano(self) -> None:
        """La misma relectura, fuera del hilo de la ventana (la pide el vigilante de metadata.db: Calibre o la
        sincronización de KOReader escriben a cualquier hora, y releer 4775 libros y la zona de entrada toma 1 a 2 s)."""
        if self._leyendo:
            self._releer_otra = True
            return
        import threading
        self._leyendo, self._releer_otra = True, False

        def trabajo():
            try:
                r = self._leer()
            except Exception as e:                  # noqa: BLE001  se informa en la ventana, no tumba el hilo
                r = {"fallo": str(e)}
            self._leido.emit(r)
        threading.Thread(target=trabajo, name="catalogo", daemon=True).start()

    def _leer(self) -> dict:
        """Todo lo que la relectura necesita, sin tocar la ventana (corre también en un hilo)."""
        indice = datos.leer_indice(self._ruta_indice)
        biblioteca = Path(indice.get("biblioteca") or self.env.BIBLIOTECA_DIR)
        db = Path(getattr(self.env, "CALIBRE_DB", "") or biblioteca / "metadata.db")
        r = {"indice": indice, "db": db, "firma": firma(db), "error": ""}
        try:
            leido = cat.leer(db, indice, biblioteca)
            r["libros"], r["inmutable"] = leido["libros"], leido["inmutable"]
        except Exception as e:      # noqa: BLE001  una base que no se puede leer no tumba la ventana
            r["libros"], r["inmutable"], r["error"] = [], False, f"No se pudo leer la biblioteca de Calibre: {e}"
        r["planos"] = {l["id"]: cat.planos(l) for l in r["libros"]}
        try:
            r["entrada"] = datos.entrada(self.repo, Path(self.env.DOCS_ROOT))
            r["fichas"] = datos.fichas(self.repo)
        except OSError:
            r["entrada"], r["fichas"] = [], []
        r["relaciones"], r["de_zotero"] = self._leer_relaciones()
        r["bandejas"] = cat.bandejas(r["libros"], r["entrada"], r["fichas"])
        return r

    def _aplicar(self, r: dict) -> None:
        """Pone lo leído en los modelos (en el hilo de la ventana)."""
        en_hilo, self._leyendo = self._leyendo, False
        if "fallo" in r:
            self.consola.registrar("error", f"No se pudo releer el catálogo: {r['fallo']}")
        else:
            self._indice, self._db, self._firma_db = r["indice"], r["db"], r["firma"]
            self._firma_indice = firma(self._ruta_indice_actual())
            self._vigilar_db()
            self._libros, self._inmutable, self._error = r["libros"], r["inmutable"], r["error"]
            if self._error:
                self.consola.registrar("error", self._error)
            self._por_id = {l["id"]: l for l in self._libros}
            self._poner_marcas(self._marcas)          # lo elegido que ya no está en la biblioteca sale de la selección
            self._planos = r["planos"]
            if self.portadas is not None:
                self.portadas.fijar_rutas({l["id"]: l["ruta_portada"] for l in self._libros if l["portada"]})
            self._entrada, self._fichas_meta, self._bandejas = r["entrada"], r["fichas"], r["bandejas"]
            self._relaciones, self._de_zotero = r["relaciones"], r["de_zotero"]
            self._pintar()
            self._pintar_bandeja()
            self.cambiado.emit()
            if self._actual:
                self._fijar(self._por_id.get(self._actual["id"], {}))
        if en_hilo and self._releer_otra:
            self.recargar_en_segundo_plano()

    # ------------------------------------------------------------------ el vigilante de metadata.db
    def _ruta_indice_actual(self) -> Path:
        return self._ruta_indice or datos.ruta_indice()

    def _vigilar_db(self) -> None:
        """Vigila metadata.db y su carpeta (Calibre puede reemplazar el archivo o escribir su diario al lado), el índice
        (lo reescriben el timer de cada 30 min y Ctrl+R) y zotero.sqlite (solo su firma)."""
        actuales = set(self._vigilante.files()) | set(self._vigilante.directories())
        if actuales:
            self._vigilante.removePaths(list(actuales))
        zotero = Path(getattr(self.env, "ZOTERO_DB", "") or "")
        self._zotero = zotero if str(zotero) not in ("", ".") and zotero.is_file() else None
        if self._zotero is not None and not self._firma_zotero:
            self._firma_zotero = firma(self._zotero)
        if not self._vigilar or self._db is None:
            return
        indice = self._ruta_indice_actual()
        rutas = [str(r) for r in (self._db, self._db.parent, indice) if r.exists()]
        if self._zotero is not None:
            rutas.append(str(self._zotero))
        if rutas:
            self._vigilante.addPaths(rutas)

    def _db_cambio(self, ruta: str = "") -> None:
        if not self._vigilar:
            return
        if self._zotero is not None and ruta == str(self._zotero):
            self._espera_zotero.start()         # Zotero: el índice se rehace cuando deja de escribir
            self.sincroniaCambiada.emit()
            return
        self._espera_db.start()                 # Calibre escribe en ráfagas: se relee cuando se calma

    def _releer_si_cambio(self) -> None:
        indice = self._ruta_indice_actual()
        if self._vigilar and indice.exists() and str(indice) not in self._vigilante.files():
            self._vigilante.addPath(str(indice))         # reescrito (os.replace): se vuelve a vigilar
        firma_indice = firma(indice)
        if self._db is None or (firma(self._db) == self._firma_db and firma_indice == getattr(self, "_firma_indice", ())):
            if self._db is not None and str(self._db) not in self._vigilante.files() and self._db.exists():
                self._vigilante.addPath(str(self._db))   # reemplazado por uno nuevo: se vuelve a vigilar
            return
        self.consola.registrar("info", "metadata.db o el índice cambiaron (Calibre, una suite o el timer): el catálogo se relee en solo lectura.")
        self.recargar_en_segundo_plano()

    # ------------------------------------------------------------------ Zotero: el índice se rehace solo
    def _zotero_calmo(self) -> None:
        if self._zotero is None or not self._vigilar:
            return
        if str(self._zotero) not in self._vigilante.files() and self._zotero.exists():
            self._vigilante.addPath(str(self._zotero))
        f = firma(self._zotero)
        if f == self._firma_zotero:
            return
        import time
        falta = self._rehecho_en + ENTRE_INDICES_S - time.monotonic()
        if falta > 0:                           # se rehízo hace poco: se mira otra vez cuando toque
            QTimer.singleShot(int(falta * 1000) + 50, self._zotero_calmo)
            return
        self._firma_zotero = f
        self._rehecho_en = time.monotonic()
        self.rehacerIndice()

    @Slot()
    def rehacerIndice(self) -> None:
        """`lib/indice.py --aplicar` en un hilo: relee Calibre y Zotero en solo lectura (claves de Zotero y para citar) y
        reescribe el JSON; el vigilante del índice relee el catálogo. No toca ninguna base: no pasa por la puerta."""
        if self._rehaciendo:
            return
        self._rehaciendo = True
        self.sincroniaCambiada.emit()
        orden = [sys.executable or "python3", str(datos.REPO / "lib" / "indice.py"), "--aplicar"]

        def trabajo():
            try:
                r = subprocess.run(orden, capture_output=True, text=True, timeout=300, check=False)
                salida = (r.stdout if r.returncode == 0 else (r.stderr or r.stdout)) or ""
                self._indiceListo.emit(r.returncode, (salida.strip().splitlines() or [""])[-1])
            except (OSError, subprocess.TimeoutExpired) as e:
                self._indiceListo.emit(1, str(e))
        threading.Thread(target=trabajo, name="indice", daemon=True).start()

    def _indice_listo(self, codigo: int, linea: str) -> None:
        self._rehaciendo = False
        if codigo == 0:
            from datetime import datetime
            self._ultimo_indice = datetime.now().strftime("%H:%M")
            self.consola.registrar("info", f"Zotero cambió: índice rehecho ({linea})")
            self.recargar_en_segundo_plano()
        else:
            self.consola.registrar("warn", f"No se pudo rehacer el índice tras un cambio en Zotero: {linea}")
        self.sincroniaCambiada.emit()

    @Property(bool, notify=sincroniaCambiada)
    def rehaciendoIndice(self) -> bool:
        return self._rehaciendo

    @Property(str, notify=sincroniaCambiada)
    def estadoSincronia(self) -> str:
        """Lo que dice el botón «Sincronizar» del catálogo: qué se sigue solo y cuándo se rehízo el índice."""
        if not self._vigilar:
            return "Vigilancia apagada: el catálogo se relee con F6 y el índice con Ctrl+R"
        partes = ["Calibre: al momento", "Zotero: claves al momento; metadatos con «Zotero ⇄ Calibre» (04:30, o ahora)"]
        if self._rehaciendo:
            partes.append("rehaciendo el índice…")
        elif self._ultimo_indice:
            partes.append(f"índice rehecho a las {self._ultimo_indice}")
        return " · ".join(partes)

    def _vigilar_set(self, v: bool) -> None:
        self._vigilar = bool(v)
        self._s.setValue("catalogo/vigilar", "true" if self._vigilar else "false")
        self._vigilar_db()
        self.vigilarCambiado.emit()

    vigilar = Property(bool, lambda self: self._vigilar, _vigilar_set, notify=vigilarCambiado)

    def _pintar(self, facetas: bool = True) -> None:
        """Las filas en su orden (y, si se agrupa, por grupo y dentro en ese orden); el proxy las filtra al recibirlas (no
        hace falta otra pasada). Las facetas no dependen del orden: cambiar el orden no las recuenta."""
        if facetas:
            self._buscar_ids()
        orden = sorted(self._libros, key=cat.clave_orden(self._orden))
        if self._agrupar:
            orden = sorted(orden, key=cat.clave_grupo(self._agrupar))       # estable: dentro de cada grupo sigue el orden
        self._filas.poner([fila(l, grupo=cat.grupo_de(l, self._agrupar)) for l in orden])
        if facetas:
            self._contar_facetas()

    def _buscar_ids(self) -> None:
        """Los ids que cumplen la búsqueda, una vez por búsqueda (el filtro de cada fila solo mira el conjunto)."""
        if self._terminos:
            self._coinciden = {l["id"] for l in self._libros if cat.cumple(l, self._terminos, self._planos.get(l["id"]))}
        else:
            self._coinciden = None

    def _contar_facetas(self) -> None:
        """Las facetas se cuentan sobre lo que cumple la búsqueda (no los filtros: se ve cuánto da cada uno)."""
        buscados = self._libros if self._coinciden is None else [l for l in self._libros if l["id"] in self._coinciden]
        self._facetas = cat.facetas(buscados, ordenes=self._orden_facetas)
        self.facetasCambiadas.emit()

    def _recalcular(self) -> None:
        """Tras cambiar la búsqueda: el conjunto, el filtro (una pasada) y las facetas."""
        self._buscar_ids()
        self._modelo.aceptar_con(self._acepta)
        self._contar_facetas()

    def _acepta(self, i: int) -> bool:
        bid = self._filas.fila(i).get("id", "")
        l = self._por_id.get(bid)
        return bool(l) and (self._coinciden is None or bid in self._coinciden) and cat.cumple_filtros(l, self._filtros)

    @property
    def indice(self) -> dict:
        return self._indice

    @property
    def libros(self) -> list[dict]:
        return self._libros

    @Property(int, notify=cambiado)
    def total(self) -> int:
        return len(self._libros)

    @Property(int, notify=filtroCambiado)
    def visibles(self) -> int:
        return self._modelo.rowCount()

    @Property(bool, notify=cambiado)
    def hayIndice(self) -> bool:
        return bool(self._indice.get("libros"))

    @Property(bool, notify=cambiado)
    def inmutable(self) -> bool:
        return self._inmutable

    @Property(str, notify=cambiado)
    def error(self) -> str:
        return self._error

    @Property(str, notify=cambiado)
    def generado(self) -> str:
        return datos.antiguedad_indice(self._indice)

    @Property("QVariantMap", notify=cambiado)
    def contadores(self) -> dict:
        b = self._bandejas
        return {"todos": len(self._libros), **{k: v["n"] for k, v in b.items()},
                "con_portada": sum(l["portada"] for l in self._libros), "leyendo": sum(l["ko_estado"] == "reading" for l in self._libros)}

    @Property(str, notify=cambiado)
    def resumen(self) -> str:
        c = self.contadores
        if not self._libros:
            return self._error or "Sin libros: falta la biblioteca de Calibre o el índice (Ctrl+R)"
        return (f"{c['todos']} libros · {c.get('sin_zotero', 0)} sin Zotero · {c.get('sin_clave', 0)} sin clave para citar · "
                f"{c.get('fichas', 0)} con la ficha incompleta · {c['leyendo']} leyéndose en KOReader"
                + (" · Calibre ocupado: lo último confirmado" if self._inmutable else ""))

    # ------------------------------------------------------- búsqueda, filtros, orden y forma
    @Property(str, notify=filtroCambiado)
    def busqueda(self) -> str:
        return self._busqueda

    @Slot(str)
    def buscar(self, texto: str) -> None:
        texto = (texto or "").strip()
        if texto != self._busqueda:
            self._busqueda, self._terminos = texto, cat.consulta(texto)
            self._recalcular()
            self.filtroCambiado.emit()

    @Property("QVariantMap", notify=filtroCambiado)
    def filtros(self) -> dict:
        return dict(self._filtros)

    @Slot(str, result=str)
    def nombreTipo(self, tipo: str) -> str:
        """El tipo en español (la búsqueda y el filtro siguen con el valor de Zotero)."""
        return cat.nombre_tipo(tipo)

    @Property("QVariantList", constant=True)
    def nombresFiltros(self) -> list:
        return [{"clave": k, "titulo": t} for k, t in FILTROS]

    @Slot(str, str)
    def fijarFiltro(self, clave: str, valor: str) -> None:
        if clave in self._filtros and self._filtros[clave] != valor:
            self._filtros[clave] = valor
            self._modelo.aceptar_con(self._acepta)
            self.filtroCambiado.emit()

    @Slot()
    def limpiarFiltros(self) -> None:
        cambio = any(self._filtros.values()) or self._busqueda
        self._filtros = {k: "" for k in self._filtros}
        self._busqueda, self._terminos = "", []
        if cambio:
            self._recalcular()
            self.filtroCambiado.emit()

    @Property(bool, notify=filtroCambiado)
    def hayFiltros(self) -> bool:
        return bool(self._busqueda or any(self._filtros.values()))

    # --------------------------------------------------------- las búsquedas guardadas (§9.32)
    @Property("QVariantList", notify=guardadasCambiadas)
    def guardadas(self) -> list:
        """[{nombre, busqueda, filtros, detalle}]: lo que en Calibre es una búsqueda guardada y en Zotero, además, sus filtros."""
        titulos = dict(FILTROS)
        return [dict(g, detalle=" · ".join([g["busqueda"]] * bool(g["busqueda"]) + [f"{titulos[k]}: {v}" for k, v in g["filtros"].items()]))
                for g in self._guardadas]

    def _poner_guardadas(self, lista: list[dict]) -> None:
        self._guardadas = lista
        self._s.setValue("catalogo/guardadas", json.dumps(lista, ensure_ascii=False))
        self.guardadasCambiadas.emit()

    @Slot(str, result=bool)
    def guardarBusqueda(self, nombre: str) -> bool:
        """La búsqueda y los filtros puestos, con un nombre; con uno que ya existe, la reemplaza en su sitio."""
        nombre = " ".join((nombre or "").split())
        if not nombre or not self.hayFiltros:
            self.aviso.emit("Escribe un nombre y ten puesta una búsqueda o un filtro.", "aviso")
            return False
        nueva = {"nombre": nombre, "busqueda": self._busqueda, "filtros": {k: v for k, v in self._filtros.items() if v}}
        lista = [nueva if g["nombre"] == nombre else g for g in self._guardadas]
        if nueva not in lista:
            lista = sorted(lista + [nueva], key=lambda g: cat.natural(g["nombre"]))
        self._poner_guardadas(lista)
        return True

    @Slot(str)
    def aplicarGuardada(self, nombre: str) -> None:
        g = next((x for x in self._guardadas if x["nombre"] == nombre), None)
        if g is None:
            return
        self.espacio.fijarArea("catalogo")
        self._filtros = {k: g["filtros"].get(k, "") for k in self._filtros}
        self._busqueda, self._terminos = g["busqueda"], cat.consulta(g["busqueda"])
        self._recalcular()
        self.filtroCambiado.emit()

    @Slot(str)
    def quitarGuardada(self, nombre: str) -> None:
        self._poner_guardadas([g for g in self._guardadas if g["nombre"] != nombre])

    @Slot()
    def alAzar(self) -> None:
        """Un libro cualquiera de los visibles (con la búsqueda y los filtros puestos), distinto del actual."""
        ids = [i for i in (self._id_visible(f) for f in range(self._modelo.rowCount())) if i != self.id]
        if ids:
            self.irA(random.choice(ids))

    @Property("QVariantMap", notify=facetasCambiadas)
    def facetas(self) -> dict:
        return dict(self._facetas)

    @Property("QVariantList", constant=True)
    def ordenes(self) -> list:
        return [{"clave": k, "titulo": t} for k, t in cat.ORDENES]

    @Property(str, notify=filtroCambiado)
    def orden(self) -> str:
        return self._orden

    @Slot(str)
    def fijarOrden(self, orden: str) -> None:
        if orden in dict(cat.ORDENES) and orden != self._orden:
            self._orden = orden
            self._s.setValue("catalogo/orden", orden)
            self._pintar(facetas=False)
            self.filtroCambiado.emit()

    @Property("QVariantList", constant=True)
    def agrupaciones(self) -> list:
        return [{"clave": k, "titulo": t} for k, t in cat.AGRUPAR]

    @Property(str, notify=filtroCambiado)
    def agrupar(self) -> str:
        return self._agrupar

    @Slot(str)
    def fijarAgrupar(self, clave: str) -> None:
        """Agrupa la lista con títulos (colección, autor, tipo, década); en la cuadrícula no hay títulos: pasa a la lista."""
        if clave in dict(cat.AGRUPAR) and clave != self._agrupar:
            self._agrupar = clave
            self._s.setValue("catalogo/agrupar", clave)
            self._pintar(facetas=False)
            if clave and not self._lista:
                self.enLista = True
            self.filtroCambiado.emit()

    @Property("QVariantList", constant=True)
    def ordenesFaceta(self) -> list:
        return [{"clave": k, "titulo": t} for k, t in cat.ORDENES_FACETA]

    @Property("QVariantMap", notify=facetasCambiadas)
    def ordenFacetas(self) -> dict:
        return {k: self._orden_facetas.get(k, "n") for k, _t in FILTROS}

    @Slot(str, str)
    def fijarOrdenFaceta(self, grupo: str, orden: str) -> None:
        """El orden de los valores de un grupo de filtros (p. ej., las colecciones por nombre); se recuerda."""
        if grupo in self._filtros and orden in dict(cat.ORDENES_FACETA) and self._orden_facetas.get(grupo, "n") != orden:
            self._orden_facetas[grupo] = orden
            self._s.setValue("catalogo/orden_facetas", json.dumps(self._orden_facetas))
            self._contar_facetas()

    def _lista_get(self) -> bool:
        return self._lista

    def _lista_set(self, v: bool) -> None:
        if bool(v) != self._lista:
            self._lista = bool(v)
            self._s.setValue("catalogo/forma", "lista" if v else "cuadricula")
            self.filtroCambiado.emit()

    enLista = Property(bool, _lista_get, _lista_set, notify=filtroCambiado)

    @Slot()
    def alternarForma(self) -> None:
        self.enLista = not self._lista

    # --------------------------------------------------------------------- bandejas
    @Property("QVariantList", notify=cambiado)
    def bandejas(self) -> list:
        return [{"clave": k, "titulo": t, "icono": i, "descripcion": d, "etapa": e, "operacion": o, "n": self._bandejas.get(k, {}).get("n", 0)}
                for k, t, i, d, e, o in cat.BANDEJAS]

    @Property(str, notify=bandejaCambiada)
    def bandeja(self) -> str:
        return self._bandeja

    @Property("QVariantMap", notify=bandejaCambiada)
    def bandejaInfo(self) -> dict:
        return next((b for b in self.bandejas if b["clave"] == self._bandeja), {})

    @Slot(str)
    def fijarBandeja(self, clave: str) -> None:
        clave = clave if clave in self._bandejas else ""
        if clave != self._bandeja:
            self._bandeja = clave
            self._pintar_bandeja()
            self.bandejaCambiada.emit()

    def _pintar_bandeja(self) -> None:
        b = self._bandejas.get(self._bandeja, {})
        filas = []
        for e in b.get("otros", []):
            filas.append({"id": "", "titulo": e.get("titulo") or e.get("archivo", ""), "autores": e.get("autores", "") or "—", "año": "",
                          "serie": "", "tipo": e.get("tipo", ""), "portada": False, "fuente": "", "zotero": False, "clave": "", "koProgreso": -1.0,
                          "koEstado": "", "fichas": 0, "etiquetas": "", "seccion": e.get("seccion", ""), "otro": True,
                          "detalle": f"{e.get('origen', '')} · {e.get('paso', '')}" + (f" · confianza {e['confianza']}" if e.get("confianza") else ""),
                          "nivel": e.get("nivel", ""), "grupo": "", "paginas": 0})
        for g in b.get("grupos", []):            # los duplicados, juntos y con su porqué por título
            filas += [fila(self._por_id[i], f"{g['motivo']} · {g['titulo']}") for i in g["ids"] if i in self._por_id]
        libros = [] if b.get("grupos") else sorted((self._por_id[i] for i in b.get("libros", []) if i in self._por_id), key=cat.clave_orden("titulo"))
        filas += [fila(l, "En Calibre") for l in libros]
        self._bandeja_filas.poner(filas)

    # --------------------------------------------------------------------- el libro de la ficha
    def _fijar(self, l: dict) -> None:
        self._actual = dict(l) if l else {}
        self.actualCambiado.emit()
        self._pedir_usos()

    # --------------------------------------------------------------------- en qué escritos se usa (§9.1)
    def _pedir_usos(self) -> None:
        """Los escritos de escritura que declaran el libro o tienen fichas de él (lib/consulta.py, en un hilo)."""
        import threading
        bid = str(self._actual.get("id") or "")
        self._usos, self._usos_de = [], bid
        self.usosCambiados.emit()
        if not bid.isdigit():
            return

        def trabajo():
            try:
                import importlib.util
                spec = importlib.util.spec_from_file_location("biblioteca_consulta", datos.REPO / "lib" / "consulta.py")
                consulta = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(consulta)
                r = consulta.usos(int(bid))
            except Exception as e:                         # sin escritura o con un fuentes.yml roto: sin usos, con aviso
                self.consola.registrar("warn", f"Usos del libro {bid}: {e}")
                r = []
            self._usosListos.emit(bid, r)
        threading.Thread(target=trabajo, name="usos", daemon=True).start()

    def _poner_usos(self, bid: str, usos: list) -> None:
        if bid == self._usos_de:
            self._usos = list(usos)
            self.usosCambiados.emit()

    @Property("QVariantList", notify=usosCambiados)
    def usos(self) -> list:
        return self._usos

    @Slot(str)
    def abrirEnLatex(self, principal: str) -> None:
        """El escrito en LaTeX Studio (latex-studio/studio/main.py junto a la raíz de los documentos)."""
        import subprocess
        main = Path(os.environ.get("LATEX_STUDIO_DIR") or Path(self.env.DOCS_ROOT) / "latex-studio") / "studio" / "main.py"
        if not main.is_file() or not principal:
            self.aviso.emit("No encuentro LaTeX Studio (latex-studio/studio/main.py)", "aviso")
            return
        subprocess.Popen(["/usr/bin/python3", str(main), principal], start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    @Slot(str)
    def fijarId(self, libro_id: str) -> None:
        self._fijar(self._por_id.get(str(libro_id), {}))

    @Slot(int)
    def fijarFila(self, fila_visible: int) -> None:
        """El libro de esa posición visible del catálogo (cuadrícula o lista)."""
        if 0 <= fila_visible < self._modelo.rowCount():
            self.fijarId(self._filas.fila(self._modelo.filaOrigen(fila_visible)).get("id", ""))
        else:
            self._fijar({})

    @Slot(str, result=int)
    def filaDe(self, libro_id: str) -> int:
        for i, f in enumerate(self._filas.todas()):
            if f.get("id") == str(libro_id):
                return self._modelo.filaVisible(i)
        return -1

    @Slot(str, result=bool)
    def irA(self, libro_id: str) -> bool:
        """Abre el libro en el catálogo (quita lo que lo oculte): lo que piden los complementos y la paleta."""
        libro_id = str(libro_id)
        if libro_id not in self._por_id:
            self.aviso.emit(f"El libro {libro_id} no está en la biblioteca: Actualizar el índice (Ctrl+R).", "aviso")
            return False
        self.espacio.fijarArea("catalogo")
        if self.filaDe(libro_id) < 0:
            self.limpiarFiltros()
        self.fijarId(libro_id)
        self.seleccionar.emit(self.filaDe(libro_id))
        return True

    @Slot(str, result=bool)
    def abrirUrl(self, url: str) -> bool:
        """`biblioteca-studio://libro/<id>`: lo que piden los complementos de Calibre, KOReader y Zotero."""
        partes = url.split("://", 1)[-1].strip("/").split("/")
        if len(partes) >= 2 and partes[0] == "libro":
            return self.irA(partes[1])
        return False

    @Property(bool, notify=actualCambiado)
    def hayActual(self) -> bool:
        return bool(self._actual)

    @Property(str, notify=actualCambiado)
    def id(self) -> str:
        return str(self._actual.get("id", ""))

    @Property(str, notify=actualCambiado)
    def titulo(self) -> str:
        return self._actual.get("titulo", "")

    @Property(str, notify=actualCambiado)
    def autores(self) -> str:
        return " · ".join(self._actual.get("autores") or []) or "sin autor"

    @Property(str, notify=actualCambiado)
    def zoteroKey(self) -> str:
        return self._actual.get("zotero_key") or ""

    @Property(str, notify=actualCambiado)
    def clave(self) -> str:
        return self._actual.get("clave") or ""

    @Property(int, notify=actualCambiado)
    def nFichas(self) -> int:
        return len(self._actual.get("fichas") or [])

    @Property("QVariantMap", notify=actualCambiado)
    def ficha(self) -> dict:
        """La ficha editorial del libro actual, ya redactada para QML."""
        l = self._actual
        if not l:
            return {}
        estados = {f["ficha"]: f.get("verificacion", "pendiente") for f in self._fichas_meta}
        imprenta = [x for x in (l["editorial"], str(l["año"] or ""), ", ".join(l["idiomas"]), f"{l['paginas']} págs." if l["paginas"] else "") if x]
        ids = [{"tipo": k.upper() if k in ("isbn", "doi", "issn") else k, "valor": v} for k, v in sorted(l["identificadores"].items())]
        ko = l["ko_estado"]
        lectura = ""
        if l["ko_progreso"] is not None or ko:
            lectura = TEXTO_KO.get(ko, ko or "abierto")
            if l["ko_progreso"] is not None:
                lectura += f" · {l['ko_progreso'] * 100:.0f} %"
            if l["ko_minutos"]:
                lectura += f" · {l['ko_minutos'] // 60} h {l['ko_minutos'] % 60:02d} min"
            if l["ko_ultima"]:
                lectura += f" · última lectura {l['ko_ultima']}"
        nota = l["nota"]
        return {
            "id": l["id"], "titulo": l["titulo"], "autores": l["autores"], "año": str(l["año"] or ""), "imprenta": " · ".join(imprenta), "serie": _serie(l),
            "tipo": l["tipo"], "estrellas": l.get("estrellas") or 0, "etiquetas": l["etiquetas"], "identificadores": ids, "descripcion": l["descripcion"],
            "portada": l["portada"], "fuente": f"image://portadas/{l['id']}/grande" if l["portada"] else "",
            "clave": l["clave"], "zotero": bool(l["zotero_key"]), "zoteroKey": l["zotero_key"],
            "koreader": lectura, "koProgreso": -1.0 if l["ko_progreso"] is None else float(l["ko_progreso"]), "koEstado": ko,
            "fichas": [{"nombre": Path(f).name, "ruta": str(self.repo / f) if not Path(f).is_absolute() else f,
                        "verificacion": estados.get(Path(f).name, "pendiente")} for f in l["fichas"]],
            "nota": nota, "hayNota": bool(nota) and Path(nota).is_file(), "notaEnlazada": l["nota_enlazada"],
            "formatos": [{"formato": f["formato"], "nombre": f["nombre"], "tamano": _bytes(f["bytes"]) if f["bytes"] else ""} for f in l["formatos"]],
            "carpeta": l["carpeta"], "añadido": l["añadido"], "ids": texto_ids(self._indice.get("libros", {}).get(str(l["id"])) or {}),
            "porqueIds": "Una referencia inventada tiene un DOI que no existe o que es de otra obra: se resuelve antes de entregar. · ICMJE (2025); Jergas y Baethge (2015)",
        }

    # ------------------------------------------------------------------ las estrellas (§9.39)
    @Slot(int)
    def ponerEstrellas(self, cuantas: int) -> None:
        """Las estrellas del libro de la ficha (0 las quita). Se ven al momento; la orden `lectura_base/main.py estrellas` las
        apunta y las lleva a Calibre por la puerta (con Calibre abierto, al cerrarlo)."""
        if not self._actual or not 0 <= cuantas <= 5:
            return
        libro, antes = self._actual["id"], self._actual.get("estrellas") or 0
        self._pintar_estrellas(libro, cuantas)

        def trabajo():
            from lectura_base.lib import valoracion
            try:
                self._estrellasListas.emit(libro, antes, cuantas, valoracion.desde_ventana(int(libro), cuantas, "base"), "")
            except Exception as e:      # noqa: BLE001  se informa en la ventana
                self._estrellasListas.emit(libro, antes, cuantas, {}, str(e))
        threading.Thread(target=trabajo, name="estrellas", daemon=True).start()

    def _pintar_estrellas(self, libro: str, cuantas: int) -> None:
        l = self._por_id.get(libro)
        if l is None:
            return
        l["estrellas"] = cuantas
        self._pintar()
        if self._actual.get("id") == libro:
            self._actual["estrellas"] = cuantas
            self.actualCambiado.emit()

    def _estrellas_listas(self, libro: str, antes: int, cuantas: int, r, error: str) -> None:
        if error:
            self.consola.registrar("error", f"No se guardaron las estrellas del libro {libro}: {error}")
            self.aviso.emit("No se guardaron las estrellas; el motivo está en el registro.", "error")
            if (self._por_id.get(libro) or {}).get("estrellas") == cuantas:      # si no se tocó otra mientras tanto
                self._pintar_estrellas(libro, antes)
        elif r.get("pendiente"):
            self.consola.registrar("info", f"Estrellas del libro {libro} apuntadas; entran a Calibre en cuanto se pueda ({r.get('motivo') or 'pendiente'}).")

    @Property("QVariantList", notify=actualCambiado)
    def parecidos(self) -> list:
        """Los libros cercanos al de la ficha, con su porqué (autor, colección, etiquetas en común; §9.32)."""
        return cat.parecidos(self._actual, self._libros) if self._actual else []

    # ------------------------------------------------------------------ los relacionados a mano (§9.33)
    def por_id(self, libro_id) -> dict:
        return self._por_id.get(str(libro_id), {})

    def _leer_relaciones(self) -> tuple[list[dict], dict]:
        rel = _relaciones()
        try:
            propias = rel.leer()
        except (OSError, ValueError, KeyError, TypeError) as e:
            self.consola.registrar("error", f"No se pudieron leer los libros relacionados ({rel.ruta_relaciones()}): {e}")
            propias = []
        try:
            de_zotero = rel.de_zotero(Path(getattr(self.env, "ZOTERO_DB", "") or "no-hay"))
        except Exception as e:      # noqa: BLE001  sin Zotero siguen las propias
            self.consola.registrar("aviso", f"No se pudo leer lo «Relacionado» en Zotero: {e}")
            de_zotero = {}
        return propias, de_zotero

    @Property("QVariantList", notify=relacionesCambiadas)
    def relacionados(self) -> list:
        """[{id, titulo, motivo, propia}]: los libros unidos a mano con el de la ficha, aquí o en Zotero (esos se quitan allá)."""
        if not self._actual:
            return []
        salida = {r["id"]: {"nota": r["nota"], "propia": True} for r in _relaciones().de_libro(self._actual["id"], self._relaciones)}
        claves = self._de_zotero.get(self._actual["zotero_key"], ()) if self._actual["zotero_key"] else ()
        if claves:
            for l in self._libros:
                if l["zotero_key"] in claves:
                    salida.setdefault(int(l["id"]), {"nota": "", "propia": False})
        filas = [{"id": str(i), "titulo": l["titulo"], "propia": d["propia"],
                  "motivo": " · ".join(x for x in (d["nota"], ", ".join(l["autores"]), "" if d["propia"] else "relacionado en Zotero") if x)}
                 for i, d in salida.items() if (l := self._por_id.get(str(i)))]
        return sorted(filas, key=lambda f: cat.natural(f["titulo"]))

    @Slot(str, result="QVariantList")
    def candidatos(self, texto: str) -> list:
        """Los libros que se pueden relacionar con el de la ficha, con la misma búsqueda del catálogo; sin texto, los elegidos
        (Ctrl+clic) o, si no hay, los parecidos."""
        ya = {r["id"] for r in self.relacionados} | {self.id}
        if texto.strip():
            terminos = cat.consulta(texto)
            ls = [l for l in self._libros if l["id"] not in ya and cat.cumple(l, terminos, self._planos.get(l["id"]))][:40]
        else:
            ids = [i for i in self._marcas if i != self.id] or [p["id"] for p in self.parecidos]
            ls = [self._por_id[i] for i in ids if i in self._por_id and i not in ya]
        return [{"id": l["id"], "titulo": l["titulo"], "autores": " · ".join([*l["autores"], *([str(l["año"])] if l["año"] else [])])} for l in ls]

    @Slot("QVariantList", str)
    def relacionar(self, ids: list, nota: str) -> None:
        if not self._actual or not ids:
            return
        try:
            n = _relaciones().unir(self.id, [str(i) for i in ids], nota)
        except (OSError, ValueError, KeyError, RuntimeError) as e:
            self.aviso.emit(f"No se guardó la relación: {e}", "error")
            return
        self._relaciones = _relaciones().leer()
        self.relacionesCambiadas.emit()
        self.aviso.emit("Libro relacionado." if n == 1 else f"{n} libros relacionados.", "positivo")

    @Slot(str, result=str)
    def nombreMesa(self, titulo: str) -> str:
        """El nombre de archivo que tendría la mesa (para decirlo antes de guardar); "" si el título no da ninguno."""
        return _mesas().slug(titulo)

    @Slot(str, result=bool)
    def guardarMesa(self, titulo: str) -> bool:
        """Lo elegido en el catálogo (o el libro de la ficha) como mesa de trabajo propia (§9.25, la cuarta entrada): la
        escribe `lib/mesas.py`, su único escritor, fuera del repo y sin tocar Calibre ni Zotero. Una mesa que ya existe no
        se pisa: se dice."""
        ids = list(self._marcas) or ([self.id] if self.id else [])
        if not ids or not titulo.strip():
            return False
        m = _mesas()
        try:
            import indice
            if not indice.ruta_indice().is_file():        # sin índice, `mesas` leería las bases: la ventana no las abre
                self.aviso.emit("Falta el índice de libros (Ctrl+R).", "aviso")
                return False
            dentro, fuera = m.desde_ids(ids)
            r = m.crear(titulo.strip(), titulo=titulo.strip(), nuevas=dentro, sin_resolver=fuera, aplicar=True)
        except (OSError, ValueError, KeyError, RuntimeError) as e:
            self.aviso.emit(f"No se guardó la mesa: {e}", "error")
            return False
        self.consola.registrar("info", f"Mesa «{r['mesa']}»: {r['obras']} obras en {r['archivo']}")
        self.aviso.emit(f"Mesa «{r['mesa']}» guardada: {r['obras']} obra{'s' if r['obras'] != 1 else ''}.", "positivo")
        return True

    @Slot(str)
    def separar(self, otro: str) -> None:
        try:
            _relaciones().separar(self.id, otro)
        except (OSError, ValueError, KeyError, RuntimeError) as e:
            self.aviso.emit(f"No se quitó la relación: {e}", "error")
            return
        self._relaciones = _relaciones().leer()
        self.relacionesCambiadas.emit()

    def _biblioteca(self) -> Path:
        return Path(self._indice.get("biblioteca") or self.env.BIBLIOTECA_DIR)

    def ruta_archivo(self) -> str:
        formatos = self._actual.get("formatos") or []
        return str(self._biblioteca() / self._actual["carpeta"] / formatos[0]["nombre"]) if formatos and self._actual.get("carpeta") else ""

    @Property(str, notify=actualCambiado)
    def rutaArchivo(self) -> str:
        return self.ruta_archivo()

    @Property(str, notify=actualCambiado)
    def rutaCarpeta(self) -> str:
        return str(self._biblioteca() / self._actual["carpeta"]) if self._actual.get("carpeta") else ""

    @Property(bool, notify=actualCambiado)
    def hayNota(self) -> bool:
        return bool(self._actual.get("nota")) and Path(self._actual["nota"]).is_file()

    # ----------------------------------------------------------- acciones sobre el libro
    @Slot()
    def abrirCalibre(self) -> None:
        if self._actual:
            self.espacio.abrirEnlace(f"calibre://show-book/{_hex(self._biblioteca().name)}/{self.id}")

    @Slot()
    def abrirZotero(self) -> None:
        if self.zoteroKey:
            self.espacio.abrirEnlace(f"zotero://select/library/items/{self.zoteroKey}")
        elif self._actual:
            self.aviso.emit("Este libro todavía no está enlazado con Zotero (bandeja «Sin Zotero»).", "aviso")

    def _escritorio(self, metodo: str, ruta: str) -> None:
        if self.escritorio is not None:
            getattr(self.escritorio, metodo)(ruta)
        elif metodo == "mostrarEnDolphin":
            self.espacio.abrirDolphin(ruta)
        else:
            self.espacio.abrir(ruta)

    @Slot()
    def abrirArchivo(self) -> None:
        ruta = self.ruta_archivo()
        if ruta:
            self._escritorio("abrirConAplicacion", ruta)
        elif self._actual:
            self.aviso.emit("Este libro no tiene ningún archivo en Calibre.", "aviso")

    @Slot()
    def mostrarEnDolphin(self) -> None:
        ruta = self.ruta_archivo() or self.rutaCarpeta
        if ruta:
            self._escritorio("mostrarEnDolphin", ruta)

    @Slot()
    def abrirNota(self) -> None:
        if self.hayNota:
            self._escritorio("abrirConAplicacion", self._actual["nota"])
        elif self._actual:
            self.aviso.emit("Todavía no hay nota de lectura: la crean el complemento de KOReader o Zotero Integration (Obsidian).", "informacion")

    @Slot()
    def copiarClave(self) -> None:
        if self.clave:
            self.espacio.copiar(self.clave)
            self.aviso.emit(f"Clave copiada: {self.clave}", "positivo")
        elif self._actual:
            self.aviso.emit("Este libro no tiene clave para citar (Zotero manda: enlázalo primero).", "aviso")

    @Slot()
    def copiarCita(self) -> None:
        """«Citar en LaTeX» (decisiones §9.9): «\\parencite{clave}» al portapapeles, lista para pegar en LaTeX Studio."""
        if self.clave:
            cita = f"\\parencite{{{self.clave}}}"
            self.espacio.copiar(cita)
            self.aviso.emit(f"Copiado: {cita}. Pégalo en LaTeX Studio.", "positivo")
        elif self._actual:
            self.aviso.emit("Este libro no tiene clave para citar (Zotero manda: enlázalo primero).", "aviso")

    @Slot(str)
    def abrirFicha(self, ruta: str) -> None:
        if ruta:
            self._escritorio("abrirConAplicacion", ruta)

    # ----------------------------------------------------------- la selección múltiple y la copia a Descargas
    # 2026-11-23 (pedido del autor): elegir varios libros (Ctrl+clic, Mayús+clic, Ctrl+A) y copiar sus PDF a Descargas.
    # Copiar solo lee la biblioteca (como abrir el documento): no toca metadata.db y no pasa por la puerta.
    def _id_visible(self, fila_visible: int) -> str:
        if 0 <= fila_visible < self._modelo.rowCount():
            return str(self._filas.fila(self._modelo.filaOrigen(fila_visible)).get("id", ""))
        return ""

    def _poner_marcas(self, ids) -> None:
        nuevos = [i for i in dict.fromkeys(str(x) for x in ids) if i in self._por_id]
        if nuevos != self._marcas:
            self._marcas = nuevos
            self._marcas_set = set(nuevos)
            self._version_marcas += 1
            self.marcasCambiadas.emit()

    @Slot(int, str)
    def marcar(self, fila_visible: int, modo: str = "alternar") -> None:
        """«alternar» (Ctrl+clic) suma o quita ese libro; «rango» (Mayús+clic), del último marcado hasta él; «solo»
        (clic simple) deja la selección vacía y fija el ancla. El libro de la ficha cuenta como elegido al empezar."""
        bid = self._id_visible(fila_visible)
        if not bid:
            return
        if modo == "solo":
            self._ancla = fila_visible
            self._poner_marcas([])
            return
        if modo == "rango":
            ancla = self._ancla if 0 <= self._ancla < self._modelo.rowCount() else self.filaDe(self.id)
            if ancla < 0:
                ancla = fila_visible
            a, b = sorted((ancla, fila_visible))
            self._poner_marcas([self._id_visible(i) for i in range(a, b + 1)])
            return
        marcas = list(self._marcas)
        if not marcas and self.id and self.id != bid and self.filaDe(self.id) >= 0:
            marcas.append(self.id)               # el que ya estaba en la ficha entra con el primer Ctrl+clic
        marcas = [m for m in marcas if m != bid] if bid in self._marcas_set else marcas + [bid]
        self._ancla = fila_visible
        self._poner_marcas(marcas)

    @Slot()
    def marcarTodos(self) -> None:
        """Ctrl+A en el catálogo: todo lo visible (tras la búsqueda y los filtros)."""
        self._poner_marcas([self._id_visible(i) for i in range(self._modelo.rowCount())])

    @Slot()
    def limpiarMarcas(self) -> None:
        self._ancla = -1
        self._poner_marcas([])

    @Slot(str, result=bool)
    def marcado(self, libro_id: str) -> bool:
        return str(libro_id) in self._marcas_set

    @Property(int, notify=marcasCambiadas)
    def versionMarcas(self) -> int:
        return self._version_marcas

    @Property(int, notify=marcasCambiadas)
    def nMarcados(self) -> int:
        return len(self._marcas)

    @Property("QVariantList", notify=marcasCambiadas)
    def marcados(self) -> list:
        return list(self._marcas)

    def destino_descargas(self) -> Path | None:
        """La carpeta de descargas del escritorio: la resuelve `core/env.py` (DESCARGAS_DIR, de `xdg-user-dir`), nunca un
        literal de la carpeta de inicio (N 5.1). Sin ella no se copia a ninguna parte: se dice."""
        destino = getattr(self.env, "DESCARGAS_DIR", "") or os.environ.get("DESCARGAS_DIR") or ""
        return Path(destino) if str(destino).strip() else None

    def archivos_elegidos(self) -> list[tuple[str, Path | None]]:
        """(título, ruta del PDF o, sin él, del primer formato) de cada libro marcado o, sin marcas, del de la ficha."""
        ids = self._marcas or ([self.id] if self.id else [])
        salida = []
        for bid in ids:
            l = self._por_id.get(bid)
            if not l:
                continue
            formatos = l.get("formatos") or []
            f = next((x for x in formatos if str(x.get("formato", "")).upper() == "PDF"), formatos[0] if formatos else None)
            ruta = self._biblioteca() / l["carpeta"] / f["nombre"] if f and l.get("carpeta") else None
            salida.append((l["titulo"], ruta))
        return salida

    @Property(bool, notify=marcasCambiadas)
    def copiando(self) -> bool:
        return self._copiando

    @Slot()
    def copiarADescargas(self) -> None:
        """Los PDF de lo elegido a la carpeta de descargas del escritorio (DESCARGAS_DIR de core/env), en un hilo."""
        if self._copiando:
            return
        elegidos = self.archivos_elegidos()
        if not elegidos:
            self.aviso.emit("Elige uno o más libros (Ctrl+clic, Mayús+clic o Ctrl+A).", "aviso")
            return
        destino = self.destino_descargas()
        if destino is None:
            self.aviso.emit("No se sabe cuál es la carpeta de descargas: define DESCARGAS_DIR (la resuelve core/env.py).", "error")
            return
        self._copiando = True
        self.marcasCambiadas.emit()

        def trabajo():
            try:
                r = copiar_archivos(elegidos, destino)
            except OSError as e:
                r = {"copiados": [], "estaban": [], "faltan": [], "error": str(e)}
            self._copiado.emit(r, str(destino))
        threading.Thread(target=trabajo, name="descargas", daemon=True).start()

    def _copia_lista(self, r: dict, destino: str) -> None:
        self._copiando = False
        self.marcasCambiadas.emit()
        if r.get("error"):
            self.aviso.emit(f"No se pudo copiar a {destino}: {r['error']}", "error")
            return
        n, e, f = len(r["copiados"]), len(r["estaban"]), r["faltan"]
        partes = [f"{n} copiado{'s' if n != 1 else ''} a {destino}"]
        if e:
            partes.append(f"{e} ya estaba{'n' if e != 1 else ''}")
        if f:
            partes.append(f"sin archivo: {', '.join(f[:3])}{'…' if len(f) > 3 else ''}")
        self.consola.registrar("info", "Copiados a Descargas: " + "; ".join(str(p) for p in r["copiados"]) if n else "Nada nuevo que copiar a Descargas.")
        self.aviso.emit(" · ".join(partes), "aviso" if f else "positivo")

    # --------------------------------------------------------- la bibliografía de lo elegido (§9.32)
    @Property("QVariantList", constant=True)
    def formatosBibliografia(self) -> list:
        return [{"clave": k, "titulo": t, "extension": e} for k, t, e in biblio.FORMATOS]

    @Property(str, constant=True)
    def carpetaGuardar(self) -> str:
        """Dónde se abre el diálogo de guardar: la carpeta de descargas del escritorio."""
        return str(self.destino_descargas())

    def _para_bibliografia(self, alcance: str) -> list[dict]:
        if alcance == "visibles":
            ids = [self._id_visible(i) for i in range(self._modelo.rowCount())]
        else:
            ids = self._marcas or ([self.id] if self.id else [])
        return [self._por_id[i] for i in ids if i in self._por_id]

    @Slot(str, str, result="QVariantMap")
    def bibliografia(self, formato: str, alcance: str) -> dict:
        """{n, muestra, cortada, aviso}: lo que saldría, para verlo antes de copiarlo o guardarlo. `alcance`: «elegidos»
        (lo marcado o el de la ficha) o «visibles»."""
        if formato == "epub":
            libros = self._para_bibliografia(alcance)
            gs = catalogo_epub.grupos(libros, self._agrupar or "coleccion")
            return {"n": len(libros), "cortada": len(gs) > 60, "aviso": "", "muestra": "\n".join(f"{g} ({len(ls)})" for g, ls in gs[:60])}
        r = biblio.exportar(self._para_bibliografia(alcance), formato)
        s = r["sin_clave"]
        aviso = ""
        if s:
            aviso = (f"{len(s)} sin clave para citar queda{'n' if len(s) != 1 else ''} fuera (la clave la pone Better BibTeX en Zotero): "
                     + ", ".join(s[:3]) + ("…" if len(s) > 3 else ""))
        return {"n": r["n"], "muestra": r["texto"][:6000], "cortada": len(r["texto"]) > 6000, "aviso": aviso}

    @Slot(str, str)
    def copiarBibliografia(self, formato: str, alcance: str) -> None:
        r = biblio.exportar(self._para_bibliografia(alcance), formato)
        if r["n"]:
            self.espacio.copiar(r["texto"])
            self.aviso.emit(f"Bibliografía copiada: {r['n']} libro{'s' if r['n'] != 1 else ''}.", "positivo")

    @Slot(str, str, str)
    def guardarBibliografia(self, formato: str, alcance: str, ruta: str) -> None:
        """La escribe donde se eligió en el diálogo (que ya preguntó si existía); nunca dentro de la biblioteca de Calibre."""
        if not ruta:
            return
        destino = Path(ruta).expanduser().resolve()
        if destino.is_relative_to(self._biblioteca().resolve()):
            self.aviso.emit("La carpeta de la biblioteca es de Calibre: guarda la bibliografía en otro lugar.", "aviso")
            return
        if formato == "epub":
            self._hacer_catalogo(self._para_bibliografia(alcance), destino)
            return
        r = biblio.exportar(self._para_bibliografia(alcance), formato)
        try:
            destino.write_text(r["texto"], encoding="utf-8")
        except OSError as e:
            self.aviso.emit(f"No se pudo guardar: {e}", "error")
            return
        self.aviso.emit(f"Bibliografía de {r['n']} libro{'s' if r['n'] != 1 else ''} en {destino}", "positivo")

    def _hacer_catalogo(self, libros: list[dict], destino: Path) -> None:
        """El catálogo en EPUB, en un hilo: achicar miles de portadas toma su rato."""
        if self._haciendo_catalogo or not libros:
            return
        self._haciendo_catalogo = True
        self.aviso.emit(f"Armando el catálogo de {len(libros)} libros…", "informacion")
        agrupar = self._agrupar or "coleccion"

        def trabajo():
            try:
                n, error = catalogo_epub.escribir(libros, destino, agrupar, miniatura=_miniatura), ""
            except Exception as e:                  # noqa: BLE001  se dice en la ventana
                n, error = 0, str(e)
            self._catalogoListo.emit(str(destino), n, error)
        threading.Thread(target=trabajo, name="catalogo-epub", daemon=True).start()

    def _catalogo_listo(self, ruta: str, n: int, error: str) -> None:
        self._haciendo_catalogo = False
        if error:
            self.aviso.emit(f"No se pudo guardar el catálogo: {error}", "error")
        else:
            self.aviso.emit(f"Catálogo de {n} libro{'s' if n != 1 else ''} en {ruta}", "positivo")

    # --------------------------------------------------------------------------- paleta
    def entradas_paleta(self, texto: str) -> list[dict]:
        """«Libro: …» para la paleta (solo cuando hay algo escrito: la biblioteca tiene miles), con la misma búsqueda."""
        t = texto.strip()
        if len(t) < 2:
            return []
        terminos = cat.consulta(t)
        salida = [{"nombre": f"guardada.{g['nombre']}", "texto": f"Búsqueda guardada: {g['nombre']}", "grupo": "Catálogo", "icono": "folder-saved-search",
                   "ejecutar": lambda n=g["nombre"]: self.aplicarGuardada(n)} for g in self._guardadas if cat._plano(t) in cat._plano(g["nombre"])]
        for l in self._libros:
            if cat.cumple(l, terminos, self._planos.get(l["id"])):
                salida.append({"nombre": f"libro.{l['id']}", "texto": f"Libro: {l['titulo']}", "grupo": "Catálogo", "icono": "folder-book",
                               "ejecutar": lambda i=l["id"]: self.irA(i)})
                if len(salida) >= 40:
                    break
        return salida
