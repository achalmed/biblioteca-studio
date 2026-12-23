"""biblioteca_app/controladores/texto.py — «Buscar en el texto de los libros» (Ctrl+Mayús+T, §9.33): la consulta, los libros
y sus páginas, y el índice que los lee (`lib/texto.py`, su único escritor).

La búsqueda y los fragmentos corren en un hilo; leer los libros, en un proceso aparte con la prioridad más baja, que no es una
`Tarea` a propósito: la primera vez dura cerca de una hora y una tarea bloquearía las operaciones de la puerta. Pararlo (o
cerrar la ventana) no pierde nada: cada libro leído ya está guardado y se sigue desde ahí."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
from pathlib import Path

from gui_comun.qt import QProcess, QObject, Property, Signal, Slot

from biblioteca_app.servicios import datos

LIB = datos.REPO / "lib"
PUESTA_AL_DIA = 150           # con el índice ya hecho, hasta tantos libros nuevos se leen solos al abrir el diálogo


def _lib():
    if str(LIB) not in sys.path:
        sys.path.insert(0, str(LIB))
    import texto
    return texto


def nawinchay() -> Path | None:
    """El lector del ecosistema (repo hermano), o None si no está."""
    ruta = Path(os.environ.get("NAWINCHAY_MAIN") or datos.REPO.parent / "nawinchay" / "studio" / "main.py")
    return ruta if ruta.is_file() else None


class Texto(QObject):
    cambiado = Signal()               # el índice o su lectura
    resultadosCambiados = Signal()
    fragmentosCambiados = Signal()
    aviso = Signal(str, str)
    _estadoListo = Signal(object)
    _hallado = Signal(int, object)
    _fragmentosListos = Signal(int, str, object)
    _linea = Signal(object)

    def __init__(self, libros, consola, parent=None):
        super().__init__(parent)
        self.libros, self.consola = libros, consola
        self._estado: dict = {}
        self._consulta, self._gen, self._buscando = "", 0, False
        self._r: dict = {"libros": [], "total_libros": 0, "total_paginas": 0}
        self._abierto, self._fragmentos, self._cargando = "", [], False
        self._proceso: subprocess.Popen | None = None
        self._n = self._total = 0
        self._parado = False
        self._estadoListo.connect(self._poner_estado)
        self._hallado.connect(self._poner_resultados)
        self._fragmentosListos.connect(self._poner_fragmentos)
        self._linea.connect(self._avance)

    @staticmethod
    def _hilo(trabajo) -> None:
        threading.Thread(target=trabajo, name="texto", daemon=True).start()

    # ------------------------------------------------------------------------------------------------- el índice
    @Slot()
    def preparar(self) -> None:
        """Al abrir el diálogo: mira cómo está el índice (comparar 4700 firmas toma un momento) y lee lo recién llegado."""
        def trabajo():
            try:
                self._estadoListo.emit(_lib().estado())
            except Exception as e:                  # noqa: BLE001  se dice en el diálogo, no tumba el hilo
                self._estadoListo.emit({"error": str(e)})
        self._hilo(trabajo)

    def _poner_estado(self, e: dict) -> None:
        self._estado = e
        self.cambiado.emit()
        if e.get("libros") and 0 < e.get("faltan", 0) <= PUESTA_AL_DIA and not self._parado:
            self.indexar()

    @Property("QVariantMap", notify=cambiado)
    def estado(self) -> dict:
        e = self._estado
        if not e or e.get("error"):
            return {"listo": bool(e), "hay": False, "faltan": 0, "texto": e.get("error", "Mirando el índice…")}
        leidos = e["libros"] - e["con_error"]
        t = f"{leidos} de {e['total']} libros leídos"
        if e["paginas"]:
            t += f" · {e['paginas']:,} páginas · {e['bytes'] / 1e6:,.0f} MB".replace(",", " ")
        if e["sin_texto"]:
            t += f" · {e['sin_texto']} escaneados sin texto"
        if e["con_error"]:
            t += f" · {e['con_error']} que no se dejan leer"
        return {"listo": True, "hay": e["libros"] > 0, "faltan": e["faltan"], "texto": t}

    @Property(bool, notify=cambiado)
    def indexando(self) -> bool:
        return self._proceso is not None

    @Property(float, notify=cambiado)
    def fraccion(self) -> float:
        return self._n / self._total if self._total else 0.0

    @Property(str, notify=cambiado)
    def avance(self) -> str:
        return f"Leyendo los libros: {self._n} de {self._total}" if self._total else "Leyendo los libros…"

    @Slot()
    def indexar(self) -> None:
        if self._proceso is not None:
            return
        self._n = self._total = 0
        self._parado = False
        orden = ["nice", "-n", "19", sys.executable, str(LIB / "texto.py"), "indexar", "--aplicar", "--json"]
        try:
            p = subprocess.Popen(orden, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        except OSError as e:
            self.aviso.emit(f"No se pudieron leer los libros: {e}", "error")
            return
        self._proceso = p
        self.cambiado.emit()

        def seguir():
            ultima = ""
            for linea in p.stdout:
                try:
                    self._linea.emit(json.loads(linea))
                except ValueError:
                    ultima = linea.strip() or ultima
            self._linea.emit({"codigo": p.wait(), "ultima": ultima})
        self._hilo(seguir)

    def _avance(self, d: dict) -> None:
        if "total" in d:
            self._n, self._total = d["n"], d["total"]
            self.cambiado.emit()
        elif "codigo" in d:
            self._proceso = None
            if d["codigo"] and not self._parado:
                self.consola.registrar("error", f"Leer el texto de los libros: {d['ultima']}")
                self.aviso.emit(d["ultima"] or "La lectura de los libros se detuvo.", "aviso")
                self._parado = True                 # que releer el estado no lo relance en bucle
            self.preparar()
            if self._consulta:
                self.buscar(self._consulta)

    @Slot()
    def parar(self) -> None:
        if self._proceso is not None:
            self._parado = True
            self._proceso.terminate()

    # -------------------------------------------------------------------------------------------------- buscar
    @Slot(str)
    def buscar(self, texto: str) -> None:
        self._consulta = " ".join(texto.split())
        self._gen += 1
        gen, q = self._gen, self._consulta
        self._abierto, self._fragmentos = "", []
        self.fragmentosCambiados.emit()
        if len(q) < 2:
            self._buscando = False
            self._r = {"libros": [], "total_libros": 0, "total_paginas": 0}
            self.resultadosCambiados.emit()
            return
        self._buscando = True
        self.resultadosCambiados.emit()

        def trabajo():
            try:
                self._hallado.emit(gen, _lib().buscar(q))
            except Exception as e:                  # noqa: BLE001
                self._hallado.emit(gen, {"error": str(e)})
        self._hilo(trabajo)

    def _poner_resultados(self, gen: int, r: dict) -> None:
        if gen != self._gen:                        # ya se escribió otra cosa
            return
        self._buscando = False
        if "error" in r:
            self.aviso.emit(f"No se pudo buscar: {r['error']}", "error")
            r = {"libros": [], "total_libros": 0, "total_paginas": 0}
        self._r = r
        self.resultadosCambiados.emit()
        if r["libros"]:
            self.ver(str(r["libros"][0]["id"]))

    @Property(str, notify=resultadosCambiados)
    def consulta(self) -> str:
        return self._consulta

    @Property(bool, notify=resultadosCambiados)
    def buscando(self) -> bool:
        return self._buscando

    @Property(str, notify=resultadosCambiados)
    def resumen(self) -> str:
        r = self._r
        if len(self._consulta) < 2 or self._buscando:
            return ""
        if not r["total_libros"]:
            return f"Ninguna página dice «{self._consulta}»"
        t = f"{r['total_paginas']} página{'s' if r['total_paginas'] != 1 else ''} de {r['total_libros']} libro{'s' if r['total_libros'] != 1 else ''}"
        return t + (f" · se ven los {len(r['libros'])} más cercanos" if len(r["libros"]) < r["total_libros"] else "")

    @Property("QVariantList", notify=resultadosCambiados)
    def resultados(self) -> list:
        salida = []
        for x in self._r["libros"]:
            l = self.libros.por_id(x["id"])
            if l:                                   # el índice puede llevar uno que ya se borró de Calibre
                salida.append({"id": str(x["id"]), "titulo": l["titulo"], "n": x["n"],
                               "autores": " · ".join([*l["autores"], *([str(l["año"])] if l["año"] else [])])})
        return salida

    @Property(str, notify=fragmentosCambiados)
    def abierto(self) -> str:
        return self._abierto

    @Property(bool, notify=fragmentosCambiados)
    def cargando(self) -> bool:
        return self._cargando

    @Property("QVariantList", notify=fragmentosCambiados)
    def fragmentos(self) -> list:
        return self._fragmentos

    @Slot(str)
    def ver(self, libro_id: str) -> None:
        """Las páginas de ese libro donde está lo buscado, con su contexto."""
        self._abierto, self._fragmentos, self._cargando = str(libro_id), [], True
        self.fragmentosCambiados.emit()
        gen, q = self._gen, self._consulta

        def trabajo():
            try:
                r = _lib().fragmentos(int(libro_id), q)
            except Exception:                       # noqa: BLE001  el archivo pudo moverse: sin fragmentos
                r = []
            self._fragmentosListos.emit(gen, str(libro_id), r)
        self._hilo(trabajo)

    def _poner_fragmentos(self, gen: int, libro_id: str, r: list) -> None:
        if gen == self._gen and libro_id == self._abierto:
            self._fragmentos = [dict(x, lugar=("hoja" if x["formato"] == "PDF" else "parte") + f" {x['pagina']}") for x in r]
            self._cargando = False
            self.fragmentosCambiados.emit()

    def orden_abrir(self, libro_id: str, pagina: int, hallado: str) -> list[str]:
        """La orden que abre el libro en esa página con el pasaje seleccionado: Ñawinchay si está, y Okular para un PDF."""
        formato, archivo = _lib().libros().get(int(libro_id), ("", None))
        if archivo is None or not archivo.is_file():
            return []
        lector = nawinchay()
        if lector and formato in ("PDF", "EPUB", "MD"):
            return ["/usr/bin/python3", str(lector), str(archivo), "--hoja", str(pagina), "--pasaje", hallado]
        return ["okular", "-p", str(pagina), "--find", hallado, str(archivo)] if formato == "PDF" else ["xdg-open", str(archivo)]

    @Slot(str, int, str)
    def abrir(self, libro_id: str, pagina: int, hallado: str) -> None:
        orden = self.orden_abrir(libro_id, pagina, hallado)
        if not orden:
            self.aviso.emit("El archivo de ese libro no está en la biblioteca.", "aviso")
            return
        QProcess.startDetached(orden[0], orden[1:])
