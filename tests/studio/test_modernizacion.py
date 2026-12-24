"""tests/studio/test_modernizacion.py — lo que corrigió y reordenó la modernización del 2026-12-24 (decisiones §9.35).

Unas pruebas leen el QML como texto (son reglas que no deben volver a romperse: nombre accesible, capas, medidas con
nombre) y otras abren la ventana sin pantalla sobre la muestra y miran lo que se pinta. Ninguna aplica una suite.
"""
from __future__ import annotations

import json
import re
import sys

import pytest

from conftest import STUDIO, correr_python, entorno_gui, requiere_binding, requiere_sistema

QML = STUDIO / "biblioteca_app" / "qml"
COMPONENTES = QML / "componentes"

# ------------------------------------------------------------------ el analizador: bloques de QML y sus propiedades propias
CAMPOS = ("QQC2.TextField", "QQC2.TextArea", "QQC2.ComboBox", "QQC2.SpinBox", "QQC2.Slider", "Kirigami.SearchField", "Kirigami.ActionTextField")
BOTONES = ("QQC2.ToolButton", "QQC2.Button", "QQC2.AbstractButton", "QQC2.RoundButton", "QQC2.CheckBox", "QQC2.Switch", "QQC2.RadioButton",
           "QQC2.ItemDelegate", "MouseArea")


def _sin_comentarios(texto: str) -> str:
    return re.sub(r"//[^\n]*", lambda m: " " * len(m.group()), texto)


def _bloques(texto: str):
    """(tipo, línea, cuerpo) de cada `Tipo { … }` de QQC2, de Kirigami o `MouseArea`."""
    for m in re.finditer(r"(?<![\w.])((?:QQC2|Kirigami)\.\w+|MouseArea)\s*\{", texto):
        i, n = m.end(), 1
        while n and i < len(texto):
            n += {"{": 1, "}": -1}.get(texto[i], 0)
            i += 1
        yield m.group(1), texto[:m.start()].count("\n") + 1, texto[m.end():i - 1]


def _propio(cuerpo: str) -> str:
    """El cuerpo sin sus bloques hijos: las propiedades del control, no las de lo que contiene."""
    salida, n = [], 0
    for c in cuerpo:
        if c == "{":
            n += 1
        elif c == "}":
            n -= 1
        elif n == 0:
            salida.append(c)
    return "".join(salida)


def controles_sin_nombre(ruta) -> list[str]:
    malos = []
    for tipo, linea, cuerpo in _bloques(_sin_comentarios(ruta.read_text(encoding="utf-8"))):
        p = _propio(cuerpo)
        if "Accessible.name" in p:
            continue
        if tipo in CAMPOS:
            malos.append(f"{ruta.name}:{linea}: {tipo}")
        elif tipo in BOTONES:
            con_texto = re.search(r"(?:^|[;\n])\s*text\s*:", p) or re.search(r"\bacci[oó]n\s*:|\baction\s*:", p)
            if tipo == "MouseArea" and ("Qt.NoButton" in p or "Accessible.ignored: true" in p):
                continue
            if not con_texto or "IconOnly" in p:
                malos.append(f"{ruta.name}:{linea}: {tipo}")
    return malos


def test_todo_control_tiene_nombre_accesible():
    """R14: un campo, una lista desplegable o un botón sin texto dice qué es a quien no lo ve (eran 25 el 2026-12-24:
    14 en Revisión, 4 en «Nueva ficha», el grafo, los buscadores de los filtros y del mapa…)."""
    malos = [m for qml in sorted(QML.rglob("*.qml")) for m in controles_sin_nombre(qml)]
    assert not malos, "\n".join(malos)


def test_el_analizador_ve_un_control_sin_nombre(tmp_path):
    """La prueba de arriba no pasa por ciega: un campo sin nombre y un botón de solo icono se detectan; con nombre, no."""
    malo = tmp_path / "Malo.qml"
    malo.write_text('Item {\n QQC2.TextField { id: a; placeholderText: "x" }\n QQC2.ToolButton { icon.name: "go-next" }\n'
                    ' QQC2.ToolButton { text: "Ir"; display: QQC2.AbstractButton.IconOnly }\n'
                    ' QQC2.Button { text: "Guardar" }\n QQC2.TextField { Accessible.name: "Tema" }\n}\n', encoding="utf-8")
    assert [m.split(":")[1] for m in controles_sin_nombre(malo)] == ["2", "3", "4"]


# ------------------------------------------------------------------ lo roto del diagnóstico
def test_la_carpeta_de_descargas_no_es_un_literal():
    """N 5.1: ningún módulo de la ventana compone una ruta desde la carpeta de inicio; la de descargas la da core/env.py."""
    malos = []
    for py in sorted((STUDIO / "biblioteca_app").rglob("*.py")):
        for n, linea in enumerate(py.read_text(encoding="utf-8").splitlines(), 1):
            codigo = linea.split("#")[0]
            if "XDG_" not in codigo and ("Path.home()" in codigo or '"Downloads"' in codigo or "expanduser" in codigo and "~" in codigo and "Downloads" in codigo):
                malos.append(f"{py.relative_to(STUDIO)}:{n}: {linea.strip()}")
    assert not malos, "\n".join(malos)


@requiere_binding
def test_sin_carpeta_de_descargas_se_dice_y_no_se_copia(app, entorno, monkeypatch):
    """Sin DESCARGAS_DIR (un entorno roto) «Copiar los PDF a Descargas» avisa y no inventa un destino."""
    from biblioteca_app import aplicacion
    from gui_comun.nucleo import Aplicacion
    marco = Aplicacion("biblioteca-studio", "Biblioteca Studio", version="prueba", nombre_ajustes="BibliotecaStudio")
    try:
        libros = aplicacion.construir(marco, vigilar_puerta=False)["libros"]
        monkeypatch.setenv("DESCARGAS_DIR", str(entorno.raiz / "Descargas"))
        monkeypatch.setattr(libros.env, "DESCARGAS_DIR", "", raising=False)
        assert libros.destino_descargas() == entorno.raiz / "Descargas"      # la del entorno, si core/env no la trae
        monkeypatch.delenv("DESCARGAS_DIR")
        assert libros.destino_descargas() is None
        avisos = []
        libros.aviso.connect(lambda texto, tipo: avisos.append((texto, tipo)))
        libros.fijarFila(0)
        libros.copiarADescargas()
        assert not libros.copiando and avisos and avisos[-1][1] == "error" and "DESCARGAS_DIR" in avisos[-1][0]
    finally:
        marco.cerrar()


def test_ningun_icono_se_pinta_sobre_los_dialogos():
    """«Una portada vacía se pinta encima de los diálogos» (2026-11-17) no era la tarjeta: sin pantalla pinta el
    renderizador de software, que solo repinta lo que cambió, y un icono de máscara que se tiñe de nuevo con un diálogo
    abierto quedaba sobre el fondo del diálogo. El capturador repinta la escena entera (un píxel de ancho, ida y vuelta)
    en el mismo turno en que captura; y ningún delegado de libro levanta su `z` ni deja salir su sustituto (`clip`)."""
    capturador = (STUDIO / "capturar.py").read_text(encoding="utf-8")
    cuerpo = capturador[capturador.index("        def capturar():"):capturador.index("        QTimer.singleShot(espera, capturar)")]
    assert cuerpo.index('"width", args.ancho + 1') < cuerpo.index('"width", args.ancho)') < cuerpo.index("grabWindow()")
    for nombre in ("TarjetaLibro.qml", "FilaLibro.qml", "Portada.qml"):
        codigo = _sin_comentarios((COMPONENTES / nombre).read_text(encoding="utf-8"))
        assert not re.search(r"(?<![\w.])z\s*:\s*[1-9]", codigo), nombre
    assert "clip: true" in _sin_comentarios((COMPONENTES / "Portada.qml").read_text(encoding="utf-8"))


def test_la_marca_sin_zotero_no_depende_del_tema_de_iconos():
    """«Sin Zotero» era un icono del tema que en un esquema oscuro no se pintaba: la marca la dibuja el componente (una
    interrogación con la letra y el color del tema) y la usan la tarjeta, la fila y la ficha; dice su estado con palabras."""
    marca = _sin_comentarios((COMPONENTES / "MarcaZotero.qml").read_text(encoding="utf-8"))
    assert "dialog-question" not in marca and 'text: "?"' in marca and "disabledTextColor" in marca
    assert '"Sin Zotero"' in marca and '"En Zotero"' in marca and "opacity" not in marca
    for nombre in ("TarjetaLibro.qml", "FilaLibro.qml", "FichaEditorial.qml"):
        codigo = _sin_comentarios((COMPONENTES / nombre).read_text(encoding="utf-8"))
        assert "MarcaZotero" in codigo and "dialog-question" not in codigo, nombre


# ------------------------------------------------------------------ la ventana, sin pantalla y sobre la muestra
VENTANA = """
import sys, json; sys.path.insert(0, sys.argv[1])
from biblioteca_app import aplicacion
from gui_comun.nucleo import Aplicacion
from gui_comun.qt import QTimer, QObject, QMetaObject
try:
    from PySide6.QtCore import Q_ARG, QEvent, Qt, QCoreApplication
    from PySide6.QtGui import QKeyEvent
except ImportError:
    from PyQt6.QtCore import Q_ARG, QEvent, Qt, QCoreApplication
    from PyQt6.QtGui import QKeyEvent
def tecla(item, clave, modificador=None, texto=""):
    # pulsa y suelta una tecla en `item` con el foco puesto, como lo haría el teclado (sin QtTest)
    item.forceActiveFocus()
    mod = modificador if modificador is not None else Qt.KeyboardModifier.NoModifier
    for tipo in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
        QCoreApplication.sendEvent(item, QKeyEvent(tipo, clave, mod, texto))
    for _ in range(6):
        app.app.processEvents()
app = Aplicacion("biblioteca-studio", "Biblioteca Studio", version="prueba", nombre_ajustes="BibliotecaStudio")
piezas = aplicacion.construir(app, vigilar_puerta=False)
errores = []
app.motor.warnings.connect(lambda avisos: errores.extend(a.toString() for a in avisos))
ok = app.cargar(aplicacion.QML_DIR / "Main.qml")
raiz = app.motor.rootObjects()[0]
raiz.setProperty("width", int(sys.argv[2])); raiz.setProperty("height", int(sys.argv[3]))
espacio, libros = piezas["espacio"], piezas["libros"]
def hijo(nombre):
    return raiz.findChild(QObject, nombre)
def lista(v):
    return v.toVariant() if hasattr(v, "toVariant") else v
def vueltas(n=6):
    for _ in range(n):
        app.app.processEvents()
datos = {"ok": ok}
def medir():
    try:
        exec(sys.argv[4], globals())
    except Exception as e:                    # sin esto la ventana no se cierra y la prueba espera al tope de tiempo
        datos["excepcion"] = repr(e)
    finally:
        datos["errores"] = errores
        app.app.quit()
QTimer.singleShot(900, medir); app.app.exec(); app.cerrar()
print(json.dumps(datos))
"""


def _ventana(tmp_path, muestra, guion: str, ancho: int = 1440, alto: int = 900) -> dict:
    r = correr_python(VENTANA, entorno_gui(tmp_path, muestra), str(ancho), str(alto), guion)
    assert r.returncode == 0, r.stderr[-3000:]
    datos = json.loads(r.stdout.strip().splitlines()[-1])
    graves = [e for e in datos["errores"] if "TypeError" in e or "ReferenceError" in e or "is not a type" in e or "Cannot assign" in e]
    assert "excepcion" not in datos, datos["excepcion"]
    assert datos["ok"] and not graves, "\n".join(graves)
    return datos


@requiere_sistema
def test_la_busqueda_no_corta_su_texto_y_la_ayuda_se_abre(tmp_path, muestra):
    """El marcador de la búsqueda cabía a medias («…falta:, -no, | (Ct…») y la sintaxis se cortaba al pie de los filtros:
    ahora el marcador es corto y cabe, y la sintaxis vive en una ayuda que se abre con su botón (o F1 en el campo)."""
    d = _ventana(tmp_path, muestra, """
espacio.fijarArea("catalogo"); vueltas()
b, ayuda = hijo("busqueda"), hijo("ayudaBusqueda")
datos["marcador"] = b.property("placeholderText")
datos["cabe"] = b.property("marcadorCabe")
datos["antes"] = ayuda.property("visible")
hijo("botonAyudaBusqueda").clicked.emit(); vueltas()
datos["despues"] = ayuda.property("visible")
datos["sintaxis"] = ayuda.property("sintaxis")
datos["filtros"] = hijo("ayudaFiltros") is not None
""")
    assert d["cabe"] is True and len(d["marcador"]) <= 32, d["marcador"]
    assert d["antes"] is False and d["despues"] is True
    assert all(c in d["sintaxis"] for c in ("autor:", "año:", "tiene:", "falta:", "etiqueta:", "paginas:", "leido:"))
    assert d["filtros"] is False                 # ya no hay un párrafo de sintaxis al pie del panel de filtros


@requiere_sistema
def test_la_ficha_editorial_tiene_secciones_y_no_pierde_nada(tmp_path, muestra):
    """La ficha era una columna de 450 líneas; ahora la cabecera (portada, título, clave, Abrir y lo que se hace con el
    libro) queda fija y lo demás va en secciones. Cada dato de antes sigue en alguna."""
    d = _ventana(tmp_path, muestra, """
espacio.fijarArea("catalogo"); libros.abrirUrl("biblioteca-studio://libro/1"); vueltas(10)
f = hijo("fichaEditorial")
datos["secciones"] = [s["clave"] for s in lista(f.property("secciones"))]
datos["actual"] = f.property("seccion")
datos["botones"] = [hijo(n) is not None for n in ("nuevaFicha", "estudiarIA", "citarLatex", "fichaObraAlEscrito", "fichaObraCorregir")]
datos["paginas"] = [hijo("seccion_" + c) is not None for c in datos["secciones"]]
f.setProperty("seccion", "lectura"); vueltas()
datos["cambia"] = hijo("pilaFicha").property("currentIndex")
f.irSeccion(1); vueltas()
datos["siguiente"] = f.property("seccion")
""")
    assert d["secciones"] == ["citar", "lectura", "fichas", "relaciones"] and d["actual"] == "citar"
    assert all(d["botones"]) and all(d["paginas"])
    assert d["cambia"] == 1 and d["siguiente"] == "fichas"


@requiere_sistema
@pytest.mark.parametrize("area,objeto", [("metodo", "metodo"), ("coherencia", "coherencia")])
def test_las_etapas_no_apilan_tres_selectores(tmp_path, muestra, area, objeto):
    """Método y Coherencia tenían tres filas de píldoras iguales (áreas, etapas, lado). Las etapas son ahora una lista a la
    izquierda (con su número en el Método) y el lado son pestañas subrayadas: en cada área queda un solo selector
    segmentado a la vista, el de las áreas, y el lado es el `PanelDetalles` de la familia."""
    d = _ventana(tmp_path, muestra, f"""
espacio.fijarArea("{area}"); vueltas(10)
e = hijo("{objeto}")
caja = e.findChild(QObject, "listaEtapas")
datos["etapas"] = caja.property("count")
datos["numeradas"] = e.property("recorrido")
lado = e.findChild(QObject, "ladoEtapa")
datos["pestanas"] = len(lista(lado.property("pestanas")))
QMetaObject.invokeMethod(e, "elegirEtapa", Q_ARG("QVariant", 1)); vueltas()
datos["vista"] = espacio.vista
QMetaObject.invokeMethod(e, "mostrarPestana", Q_ARG("QVariant", 3)); vueltas()
datos["pestana"] = e.property("pestana")
datos["actual"] = lado.property("pestanaActual")
""")
    assert d["etapas"] == (5 if area == "metodo" else 3) and d["numeradas"] is (area == "metodo")
    assert "SelectorSegmentado" not in _sin_comentarios((COMPONENTES / "EspacioEtapas.qml").read_text(encoding="utf-8"))
    assert d["pestanas"] == 5 and d["vista"] == ("entrada" if area == "metodo" else "puerta")
    assert d["pestana"] == 3 and d["actual"] == 3


@requiere_sistema
def test_las_cifras_son_una_tira_de_indicadores(tmp_path, muestra):
    """Inicio y Lectura mostraban cuatro cajas; ahora, una tira de `Indicador` (gui-comun 4.6): en Inicio cada cifra lleva
    a su lugar, y «Leído» trae la tendencia de las doce semanas."""
    d = _ventana(tmp_path, muestra, """
espacio.fijarArea("inicio"); vueltas(10)
t = hijo("cifrasInicio")
ind = lista(t.property("indicadores"))
datos["inicio"] = [(i["rotulo"], bool(i.get("interactiva"))) for i in ind]
datos["tendencia"] = [len(i.get("tendencia") or []) for i in ind]
t.pulsado.emit(ind[-1]["clave"]); vueltas()
datos["area"] = espacio.area
espacio.fijarArea("lectura"); vueltas(10)
datos["lectura"] = [i["rotulo"] for i in lista(hijo("cifrasLectura").property("indicadores"))]
datos["altos"] = [hijo("cifrasLectura").property("height"), raiz.property("height")]
""")
    assert len(d["inicio"]) == 4 and all(interactiva for _r, interactiva in d["inicio"])
    assert d["tendencia"][0] == 12 and d["area"] == "bandejas"
    assert len(d["lectura"]) == 4
    # la tira es un `GridLayout`: sin `Layout.fillHeight: false` se repartía el alto de la página con lo de debajo
    assert 0 < d["altos"][0] < d["altos"][1] / 6, d["altos"]
    for nombre in ("Lectura.qml", "Inicio.qml", "MapaBiblioteca.qml", "FichaEditorial.qml", "ResumenImportacion.qml"):
        codigo = (COMPONENTES / nombre).read_text(encoding="utf-8")
        assert codigo.count("TiraIndicadores {") == codigo.count("Layout.fillHeight: false           // es un GridLayout"), nombre


@requiere_sistema
def test_a_1024_por_640_nada_queda_cortado(tmp_path, muestra):
    """R6: en una ventana pequeña la cabecera cabe (la búsqueda cede ancho y acorta su marcador) y el catálogo con la ficha
    abierta reparte sus tres paneles sin que la barra del centro se salga."""
    d = _ventana(tmp_path, muestra, """
espacio.fijarArea("catalogo"); libros.abrirUrl("biblioteca-studio://libro/1"); vueltas(10)
c, b = hijo("cabecera"), hijo("busqueda")
visibles = [h for h in c.childItems() if h.property("visible") and h.property("width") > 0]
datos["fuera"] = [h.metaObject().className() for h in visibles if h.property("x") + h.property("width") > c.property("width") + 1]
# el selector de áreas y los botones no ceden ancho: si la fila no cupiera, el diseño los estrecharía por debajo de lo suyo
datos["estrechos"] = [h.metaObject().className() for h in visibles
                      if h is not b and h.property("implicitWidth") > 0 and h.property("width") < h.property("implicitWidth") - 1]
datos["fila"] = [c.property("x") + c.property("width"), raiz.property("width")]
datos["busqueda"] = [b.property("width"), b.property("marcadorCabe")]
cat = hijo("catalogo"); barra = hijo("barraCatalogo")
datos["barra"] = [barra.property("implicitWidth"), barra.property("width"), cat.property("estrecho")]
""", ancho=1024, alto=640)
    assert not d["fuera"] and not d["estrechos"], d
    assert d["fila"][0] <= d["fila"][1], d["fila"]
    assert d["busqueda"][0] > 0 and d["busqueda"][1] is True, d["busqueda"]
    assert d["barra"][2] is True and d["barra"][0] <= d["barra"][1] + 1, d["barra"]


def test_los_paneles_propios_usan_el_fondo_de_la_ventana():
    """Pendiente de gui-comun/estado.md: los paneles laterales propios se pintan con `FondoVentana` (translúcidos con la
    ventana, como los del marco) y las filas elegidas con `FondoSeleccion`, no con rectángulos de color propio."""
    for nombre in ("PanelFiltros.qml", "FichaEditorial.qml"):
        assert "FondoVentana" in _sin_comentarios((COMPONENTES / nombre).read_text(encoding="utf-8")), nombre
    for nombre in ("FilaLibro.qml", "ListaEtapas.qml"):
        assert "FondoSeleccion" in _sin_comentarios((COMPONENTES / nombre).read_text(encoding="utf-8")), nombre


def test_lo_nuevo_toma_sus_medidas_de_diseno():
    """R18 y sistema de diseño §5.3: los componentes nuevos no traen alfas, radios ni duraciones sueltas."""
    for nombre in ("Portada.qml", "MarcaZotero.qml", "AyudaBusqueda.qml", "ListaEtapas.qml", "SeccionFicha.qml"):
        codigo = _sin_comentarios((COMPONENTES / nombre).read_text(encoding="utf-8"))
        assert "import GuiComun.Diseno" in codigo, nombre
        assert not re.search(r"Qt\.alpha\([^)]*,\s*0?\.\d+\)", codigo), nombre
        assert not re.search(r"\b(duration|radius)\s*:\s*\d", codigo), nombre


# ------------------------------------------------------------------ segunda ronda (§9.36): teclado, tipos y menos texto
@requiere_sistema
def test_la_lista_de_etapas_se_recorre_con_las_teclas(tmp_path, muestra):
    """R12: con el foco en la lista del Método, ↓ ↑ Fin e Inicio cambian de etapa (teclas de verdad, no la función)."""
    d = _ventana(tmp_path, muestra, """
espacio.fijarArea("metodo"); espacio.fijarVista("adquirir"); vueltas(10)
caja = hijo("metodo").findChild(QObject, "listaEtapas")
pasos = []
for clave in (Qt.Key.Key_Down, Qt.Key.Key_Down, Qt.Key.Key_Up, Qt.Key.Key_End, Qt.Key.Key_Home):
    tecla(caja, clave); pasos.append(espacio.vista)
datos["pasos"] = pasos
datos["foco"] = caja.property("activeFocus")
""")
    assert d["pasos"] == ["entrada", "catalogar", "entrada", "manifiestos", "adquirir"], d["pasos"]
    assert d["foco"] is True


@requiere_sistema
def test_el_grafo_de_conceptos_se_maneja_con_las_teclas(tmp_path, muestra):
    """R12: en el Mapa, → y ← pasan de un concepto a otro, + y − acercan y alejan, y Ctrl+→ mueve el lienzo."""
    d = _ventana(tmp_path, muestra, """
espacio.fijarArea("mapa"); vueltas(30)
g = next(x for x in raiz.findChildren(QObject, "grafoConceptos") if x.isVisible())
antes = g.property("elegido")
tecla(g, Qt.Key.Key_Right); uno = g.property("elegido")
tecla(g, Qt.Key.Key_Right); dos = g.property("elegido")
tecla(g, Qt.Key.Key_Left); vuelta = g.property("elegido")
datos["elegidos"] = [antes, uno, dos, vuelta]
e0 = g.property("escala"); tecla(g, Qt.Key.Key_Plus, texto="+"); e1 = g.property("escala")
tecla(g, Qt.Key.Key_Minus, texto="-"); tecla(g, Qt.Key.Key_Minus, texto="-"); e2 = g.property("escala")
datos["escalas"] = [e0, e1, e2]
x0 = g.property("panX"); tecla(g, Qt.Key.Key_Right, Qt.KeyboardModifier.ControlModifier); datos["pan"] = [x0, g.property("panX")]
datos["sigue"] = g.property("elegido") == vuelta
datos["foco"] = g.property("activeFocus")
""")
    antes, uno, dos, vuelta = d["elegidos"]
    assert uno and dos and uno != dos and vuelta == uno, d["elegidos"]
    assert d["escalas"][1] > d["escalas"][0] and d["escalas"][2] < d["escalas"][1], d["escalas"]
    assert d["pan"][1] < d["pan"][0] and d["sigue"] and d["foco"] is True, d


def test_los_tipos_se_leen_en_espanol_y_se_buscan_como_antes():
    """El filtro «Tipo», la ficha y los grupos dicen «Libro», «Informe», «Norma»; el valor del filtro y la búsqueda
    `tipo:book` no cambian, y `tipo:libro` también casa."""
    sys.path.insert(0, str(STUDIO))
    from biblioteca_app.servicios import catalogo as cat
    assert [cat.nombre_tipo(x) for x in ("book", "report", "statute", "journalArticle", "sin tipo", "rareza")] == \
        ["Libro", "Informe", "Norma", "Artículo de revista", "Sin tipo", "rareza"]
    libros = [{"serie": "", "autores": ["A"], "año": 2020, "tipo": "book", "añadido": ""},
              {"serie": "", "autores": ["B"], "año": 2021, "tipo": "", "añadido": ""}]
    tipos = cat.facetas(libros)["tipo"]
    assert {(x["valor"], x["texto"]) for x in tipos} == {("book", "Libro"), ("sin tipo", "Sin tipo")}
    assert cat.cumple_filtros(libros[0], {"tipo": "book"}) and not cat.cumple_filtros(libros[1], {"tipo": "book"})
    assert cat.cumple_filtros(libros[1], {"tipo": "sin tipo"})
    for nombre in ("PanelFiltros.qml", "FichaEditorial.qml", "FilaLibro.qml", "Catalogo.qml"):
        codigo = (COMPONENTES / nombre).read_text(encoding="utf-8")
        assert "nombreTipo(" in codigo or "modelData.texto || modelData.valor" in codigo, nombre


VISIBLES = re.compile(r"(?<![\w.])(text|title|label|subtitle|explanation|placeholderText|mensajeVacio|titulo|rotulo)\s*:")
RETIRADOS = ("aparecen aquí", "Aquí aparecen", "Elige primero", "Lo que ves es", "Ten en cuenta", "Recuerda que", "no te preocupes",
             "¡", "se te ofrece", "Clic en una cabecera", "arrastre un concepto", "Así está la puerta", "tal cual en la fuente",
             "Calibre y Zotero no se tocan", "cotéjelo con el texto", "La ventana no escribe")


def textos_visibles(ruta: Path):
    """(línea, propiedad, cadena) de cada literal que la vista pinta; los globos, lo accesible y las descripciones no cuentan."""
    for n, linea in enumerate(_sin_comentarios(ruta.read_text(encoding="utf-8")).splitlines(), 1):
        if re.search(r"ToolTip\.|Accessible\.|descripcion\s*:|ayuda\s*:|console\.|mensajes\.mostrar", linea):
            continue
        m = VISIBLES.search(linea)
        if not m:
            continue
        for cadena in re.findall(r'"((?:[^"\\]|\\.)*)"', linea[m.end():]):
            yield n, m.group(1), cadena


def test_la_ventana_no_lleva_parrafos_ni_indicaciones():
    """Segunda ronda (pedido del autor, 2026-12-24): menos letras. Un literal visible no pasa de 64 caracteres, un marcador
    de campo de 40 y la explicación de un estado vacío de una línea; y los textos retirados no vuelven. La ayuda de la
    búsqueda (F1) es ayuda: sus ejemplos se quedan."""
    largos, vueltos = [], []
    for qml in sorted(QML.rglob("*.qml")):
        codigo = _sin_comentarios(qml.read_text(encoding="utf-8"))
        vueltos += [f"{qml.name}: «{t}»" for t in RETIRADOS if t in codigo]
        if qml.name == "AyudaBusqueda.qml":
            continue
        for n, propiedad, cadena in textos_visibles(qml):
            tope = 40 if propiedad == "placeholderText" else 64
            if len(cadena) > tope:
                largos.append(f"{qml.name}:{n}: {propiedad} de {len(cadena)}: {cadena[:60]}…")
    assert not vueltos, "\n".join(vueltos)
    assert not largos, "\n".join(largos)


def test_las_etapas_no_explican_bajo_el_titulo_y_cifra_ya_no_existe():
    """La descripción de cada etapa pasó al globo de su fila (antes, dos líneas fijas sobre la tabla) y `Cifra.qml` se fue:
    todas las cifras son `TiraIndicadores`."""
    etapas = _sin_comentarios((COMPONENTES / "EspacioEtapas.qml").read_text(encoding="utf-8"))
    assert "paraQue" not in etapas and "paraQue" in (COMPONENTES / "ListaEtapas.qml").read_text(encoding="utf-8")
    assert not (COMPONENTES / "Cifra.qml").exists()
    assert not [q.name for q in QML.rglob("*.qml") if re.search(r"(?<![\w.])Cifra\s*\{", _sin_comentarios(q.read_text(encoding="utf-8")))]


@requiere_sistema
def test_lo_elegido_se_guarda_como_mesa_y_un_tema_lleva_al_catalogo(tmp_path, muestra):
    """Dos pendientes de la ventana (2026-12-01 y 2026-11-30): «Mesa…» escribe lo elegido con `lib/mesas.py` en la
    carpeta de mesas de la muestra (nunca la del autor) sin pisar una que ya existe, y el nombre de un tema del Mapa (`verTema`, lo
    que llama su enlace) abre el catálogo con su etiqueta buscada."""
    d = _ventana(tmp_path, muestra, """
import os
espacio.fijarArea("catalogo"); vueltas(10)
carpeta = os.environ["MESAS_DIR"]
datos["en_muestra"] = carpeta.startswith(os.environ["XDG_DATA_HOME"]) and os.environ["XDG_DATA_HOME"] != os.path.expanduser("~/.local/share")
libros.marcar(0, "alternar"); libros.marcar(1, "alternar"); vueltas(5)
datos["marcados"] = [str(x) for x in lista(libros.marcados)]
datos["nombre"] = libros.nombreMesa("Mesa de prueba")
datos["vacio"] = libros.nombreMesa("  ")
datos["primera"] = libros.guardarMesa("Mesa de prueba")
datos["archivos"] = sorted(os.listdir(carpeta)) if os.path.isdir(carpeta) else []
datos["texto"] = open(os.path.join(carpeta, "mesa-de-prueba.yml"), encoding="utf-8").read() if datos["archivos"] else ""
datos["segunda"] = libros.guardarMesa("Mesa de prueba")
dialogo = hijo("dialogoMesa"); QMetaObject.invokeMethod(dialogo, "abrir"); vueltas(8)
datos["dialogo"] = [dialogo.property("visible"), dialogo.property("title")]
QMetaObject.invokeMethod(dialogo, "close"); vueltas(4)
espacio.fijarArea("mapa"); vueltas(30)
mapa = hijo("mapaBiblioteca")
temas = lista(mapa.property("temas"))
datos["tema"] = temas[0]["tema"] if temas else ""
QMetaObject.invokeMethod(mapa, "verTema", Q_ARG("QVariant", datos["tema"])); vueltas(10)
datos["area"] = espacio.area
datos["busqueda"] = libros.busqueda
""")
    assert d["en_muestra"], "la carpeta de mesas no es la de la muestra"
    assert d["nombre"] == "mesa-de-prueba" and d["vacio"] == ""
    assert d["primera"] is True and d["archivos"] == ["mesa-de-prueba.yml"], d
    assert len(d["marcados"]) == 2 and all(re.search(rf"calibre_id: [\"']?{i}[\"']?\b", d["texto"]) for i in d["marcados"]), d
    assert d["segunda"] is False, "una mesa que ya existe no se pisa"
    assert d["dialogo"] == [True, "Guardar 2 libros como mesa"], d["dialogo"]
    assert d["tema"] and d["area"] == "catalogo" and d["busqueda"] == 'etiqueta:"' + d["tema"] + '"', d
