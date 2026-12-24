// EspacioEtapas — el Método Documental (Adquirir → Entrada → Catalogar → Fichas → Manifiestos) o la Coherencia
// (Sincronizar, Puerta, Tareas automáticas) (reingeniería B10; rediseño del 2026-11-18, decisiones §9.9). Arriba, en
// Coherencia, tres tarjetas (Calibre ⇄ Zotero, Calibre ⇄ KOReader y Tareas automáticas: un punto de estado, una línea tenue
// y su botón). Después, a la izquierda, las etapas en una lista (`ListaEtapas`: en el Método, numeradas; cada una con su
// contador; ↑ y ↓ las recorren) y, a su lado, la descripción de la etapa, «Simular (F5)» y «Aplicar (Ctrl+Intro)» (la acción rellena de
// la vista) con la línea tenue «respaldo verificado · se puede deshacer» cuando la operación escribe en una base. Y lo de
// siempre: la tabla de lo que maneja la etapa y, a la derecha, el elemento elegido, la operación con los pasos de la
// puerta, el plan, el registro y la salida de la CLI, en el `PanelDetalles` de la base.
// Modernización del 2026-12-24 (decisiones §9.35): las etapas eran una segunda fila de píldoras y el lado una tercera,
// iguales a las de las áreas; ahora cada nivel tiene su forma (áreas arriba, etapas en lista, pestañas en su panel).
// Sobre la tabla (2026-11-19), sus filtros por columna: el clic derecho en una celda filtra por su valor, «Filtrar» elige
// columna y valor, y cada filtro es un chip que se quita con un toque; «Ampliar la tabla» oculta el panel de la derecha (y
// el divisor entre los dos se arrastra y se recuerda). El clic en una cabecera ordena y arrastrar su borde la ensancha.
// En Entrada y Catalogar, «Catalogar con un chat» (Ctrl+Shift+I, decisiones §9.15).
import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as QQC2
import org.kde.kirigami as Kirigami
import GuiComun
import GuiComun.Diseno
import QtCore

ColumnLayout {
    id: raiz
    required property var filas                  // etapas.filasMetodo o etapas.filasCoherencia
    property bool recorrido: true                 // un camino de pasos numerados (el Método); si no, chips (la Coherencia)
    property bool tarjetas: false                 // las tres tarjetas de arriba de Coherencia
    readonly property var etapas: studio.etapas
    readonly property var ops: studio.operaciones
    readonly property string vista: studio.espacio.vista
    property int pestana: 1                       // el lado: 0 Elemento · 1 Operación · 2 Plan · 3 Registro · 4 Salida
    property alias conPanel: recuerdo.conPanel        // falso: la tabla ocupa todo el ancho
    readonly property var filtrosPuestos: etapas.filtrosColumna[vista] || []
    readonly property bool catalogable: vista === "entrada" || vista === "catalogar"
    spacing: 0

    function tabla() { return tablas.children[tablas.currentIndex] }
    function accion(n) { return studio.acciones.accion(n) }
    function mostrarPestana(i) { raiz.pestana = i; raiz.conPanel = true }
    function elegirEtapa(i) { if (i >= 0 && i < filas.length) studio.espacio.fijarVista(filas[i].nombre) }

    Settings {
        id: recuerdo
        category: "etapas/" + (raiz.recorrido ? "metodo" : "coherencia")
        property bool conPanel: true
        property var divisor
    }

    // las cuatro tarjetas de Coherencia (la de Referencias, §9.10)
    GridLayout {
        Layout.fillWidth: true
        Layout.margins: Kirigami.Units.largeSpacing
        Layout.bottomMargin: 0
        visible: raiz.tarjetas
        columns: width >= Kirigami.Units.gridUnit * 64 ? 4 : (width >= Kirigami.Units.gridUnit * 32 ? 2 : 1)
        columnSpacing: Kirigami.Units.largeSpacing
        rowSpacing: Kirigami.Units.smallSpacing
        Repeater {
            model: raiz.tarjetas ? raiz.etapas.tarjetasCoherencia : []
            delegate: Tarjeta {
                id: tarjeta
                required property var modelData
                Layout.preferredWidth: 1
                RowLayout {
                    Layout.fillWidth: true
                    spacing: Kirigami.Units.smallSpacing
                    Rectangle {
                        implicitWidth: Kirigami.Units.smallSpacing * 2; implicitHeight: implicitWidth; radius: width / 2
                        color: tarjeta.modelData.estado === "positivo" ? Kirigami.Theme.positiveTextColor
                             : (tarjeta.modelData.estado === "negativo" ? Kirigami.Theme.negativeTextColor : Kirigami.Theme.neutralTextColor)
                        Accessible.name: tarjeta.modelData.estado === "positivo" ? "en orden" : "requiere atención"
                    }
                    QQC2.Label { Layout.fillWidth: true; text: tarjeta.modelData.titulo; font.weight: Font.DemiBold; elide: Text.ElideRight }
                    GrupoOpciones {
                        OpcionColor {
                            text: tarjeta.modelData.boton
                            descripcion: tarjeta.modelData.operacion !== "" ? "Elige la operación: se simula con F5 y se aplica con Ctrl+Intro" : "Ver la etapa"
                            onClicked: {
                                studio.espacio.fijarVista(tarjeta.modelData.vista)
                                if (tarjeta.modelData.operacion !== "") { studio.operaciones.fijar(tarjeta.modelData.operacion); raiz.mostrarPestana(1) }
                            }
                        }
                    }
                }
                QQC2.Label {
                    Layout.fillWidth: true
                    text: tarjeta.modelData.linea
                    font: Kirigami.Theme.smallFont
                    color: Kirigami.Theme.disabledTextColor
                    elide: Text.ElideRight
                }
            }
        }
    }

    // las etapas a la izquierda y, a su lado, la etapa elegida
    RowLayout {
        Layout.fillWidth: true
        Layout.fillHeight: true
        spacing: 0
        QQC2.Control {
            Layout.fillHeight: true
            Layout.preferredWidth: Math.min(listaEtapas.implicitWidth, raiz.width / 4)
            padding: Diseno.ajustado
            topPadding: Diseno.separacion
            Kirigami.Theme.colorSet: Kirigami.Theme.Window
            Kirigami.Theme.inherit: false
            background: FondoVentana {}
            contentItem: ColumnLayout {
                spacing: Diseno.ajustado
                QQC2.Label {
                    Layout.leftMargin: Diseno.separacion
                    text: raiz.recorrido ? "Método Documental" : "Coherencia"
                    font: Kirigami.Theme.smallFont
                    color: Kirigami.Theme.disabledTextColor
                }
                ListaEtapas {
                    id: listaEtapas
                    objectName: "listaEtapas"
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    etapas: raiz.filas
                    actual: raiz.vista
                    numeradas: raiz.recorrido
                    titulo: raiz.recorrido ? "Etapas del Método Documental" : "Etapas de la Coherencia"
                    onElegida: nombre => studio.espacio.fijarVista(nombre)
                }
            }
        }
        Kirigami.Separator { Layout.fillHeight: true }
        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 0

            // la etapa elegida: qué es, y simular o aplicar su operación
            RowLayout {
                Layout.fillWidth: true
                Layout.leftMargin: Kirigami.Units.largeSpacing
                Layout.rightMargin: Kirigami.Units.largeSpacing
                Layout.bottomMargin: Kirigami.Units.largeSpacing
                spacing: Kirigami.Units.largeSpacing
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 0
                    QQC2.Label {
                        Layout.fillWidth: true
                        text: studio.espacio.paraQue
                        wrapMode: Text.WordWrap
                        maximumLineCount: 2
                        elide: Text.ElideRight
                    }
                    QQC2.Label {
                        Layout.fillWidth: true
                        visible: raiz.ops.hayOperacion
                        text: raiz.ops.titulo + (raiz.ops.escribe && raiz.ops.bases !== "" ? " · respaldo verificado · se puede deshacer"
                                                                                           : (raiz.ops.escribe ? "" : " · solo lee"))
                        font: Kirigami.Theme.smallFont
                        color: Kirigami.Theme.disabledTextColor
                        elide: Text.ElideRight
                    }
                }
                BotonAccion { accion: raiz.accion("metodo.catalogar_ia"); visible: raiz.catalogable }
                BotonAccion { accion: raiz.accion("op.cancelar"); conTexto: false; visible: raiz.ops.enCurso }
                BotonAccion { accion: raiz.accion("op.simular"); visible: raiz.ops.hayOperacion }
                // la acción principal de la vista, rellena del acento (con Kvantum, `highlighted` no pintaba nada)
                BotonPrincipal {
                    accion: raiz.accion("op.aplicar")
                    visible: raiz.ops.hayOperacion && raiz.ops.escribe
                    QQC2.ToolTip.text: accion.descripcion + " (" + accion.atajoTexto + ")"; QQC2.ToolTip.visible: hovered
                }
            }
            Kirigami.Separator { Layout.fillWidth: true }

            // los filtros de la tabla y su ancho
            RowLayout {
                id: barraTabla
                readonly property var modelo: raiz.etapas.modeloDe(raiz.vista)
                readonly property var origen: raiz.etapas.tablaDe(raiz.vista)
                Layout.fillWidth: true
                Layout.leftMargin: Kirigami.Units.largeSpacing
                Layout.rightMargin: Kirigami.Units.smallSpacing
                Layout.topMargin: Kirigami.Units.smallSpacing / 2
                Layout.bottomMargin: Kirigami.Units.smallSpacing / 2
                spacing: Kirigami.Units.smallSpacing
                QQC2.Label {
                    text: !barraTabla.modelo || !barraTabla.origen ? ""
                          : (barraTabla.modelo.filas === barraTabla.origen.filas ? barraTabla.origen.filas + " filas"
                                                                                 : barraTabla.modelo.filas + " de " + barraTabla.origen.filas + " filas")
                    font: Kirigami.Theme.smallFont
                    color: Kirigami.Theme.disabledTextColor
                }
                Flow {
                    Layout.fillWidth: true
                    spacing: Kirigami.Units.smallSpacing
                    Repeater {
                        model: raiz.filtrosPuestos
                        delegate: OpcionColor {
                            required property var modelData
                            elegida: true                     // un filtro puesto: teñido, y un toque lo quita
                            text: modelData.titulo + ": " + modelData.valor
                            icon.name: "edit-delete-remove"
                            descripcion: "Quitar este filtro"
                            onClicked: raiz.etapas.filtrarColumna(raiz.vista, modelData.columna, "")
                        }
                    }
                    QQC2.Label {
                        visible: raiz.filtrosPuestos.length === 0
                        text: "Clic en una cabecera: ordenar · arrastrar su borde: ensanchar · clic derecho en una celda: filtrar por su valor"
                        font: Kirigami.Theme.smallFont
                        color: Kirigami.Theme.disabledTextColor
                        elide: Text.ElideRight
                        width: Math.min(implicitWidth, barraTabla.width - Kirigami.Units.gridUnit * 16)
                    }
                }
                QQC2.ToolButton {
                    visible: raiz.filtrosPuestos.length > 1
                    text: "Quitar todo"
                    font: Kirigami.Theme.smallFont
                    onClicked: raiz.etapas.quitarFiltrosColumna(raiz.vista)
                }
                QQC2.ToolButton {
                    id: botonFiltrar
                    text: "Filtrar"
                    icon.name: "view-filter"
                    onClicked: elegirFiltro.abrir(-1)
                    QQC2.ToolTip.text: "Solo las filas con un valor en una columna (se suma a la búsqueda, Ctrl+F)"
                    QQC2.ToolTip.visible: hovered
                }
                QQC2.ToolButton {
                    icon.name: raiz.conPanel ? "view-fullscreen" : "view-split-left-right"
                    text: raiz.conPanel ? "Ampliar la tabla" : "Mostrar el panel"
                    display: QQC2.AbstractButton.IconOnly
                    onClicked: raiz.conPanel = !raiz.conPanel
                    QQC2.ToolTip.text: raiz.conPanel ? "Ampliar la tabla: ocultar el panel de la derecha (elemento, operación, plan…)" : "Mostrar el panel de la derecha"
                    QQC2.ToolTip.visible: hovered
                    Accessible.name: text
                }
            }

            // elegir el filtro: la columna y uno de sus valores, con cuántas filas tiene cada uno
            QQC2.Popup {
                id: elegirFiltro
                property int columna: 0
                readonly property var valores: visible ? raiz.etapas.valoresDe(raiz.vista, columna) : []
                function abrir(c) {
                    columna = c >= 0 ? c : Math.max(0, columnaFiltro.currentIndex)
                    columnaFiltro.currentIndex = columna
                    buscaValor.text = ""
                    open()
                    buscaValor.forceActiveFocus()
                }
                x: barraTabla.x + barraTabla.width - width
                y: barraTabla.y + barraTabla.height
                width: Kirigami.Units.gridUnit * 20
                height: Math.min(Kirigami.Units.gridUnit * 26, implicitHeight)
                padding: Kirigami.Units.smallSpacing
                contentItem: ColumnLayout {
                    spacing: Kirigami.Units.smallSpacing
                    QQC2.ComboBox {
                        id: columnaFiltro
                        Layout.fillWidth: true
                        model: raiz.etapas.columnasDe(raiz.vista).map(c => c.titulo)
                        onActivated: i => elegirFiltro.columna = i
                        Accessible.name: "Columna"
                    }
                    Kirigami.SearchField {
                        id: buscaValor
                        Layout.fillWidth: true
                        placeholderText: "Buscar un valor"
                    Accessible.name: "Buscar un valor de la columna"
                    }
                    ListView {
                        id: listaValores
                        Layout.fillWidth: true
                        Layout.preferredHeight: Math.min(contentHeight, Kirigami.Units.gridUnit * 18)
                        clip: true
                        model: elegirFiltro.valores.filter(v => buscaValor.text === "" || v.valor.toLowerCase().indexOf(buscaValor.text.toLowerCase()) >= 0)
                        QQC2.ScrollBar.vertical: QQC2.ScrollBar {}
                        delegate: QQC2.ItemDelegate {
                            required property var modelData
                            width: listaValores.width
                            onClicked: { raiz.etapas.filtrarColumna(raiz.vista, elegirFiltro.columna, modelData.valor); elegirFiltro.close() }
                        Accessible.name: modelData.valor + ", " + modelData.n + " filas"
                            contentItem: RowLayout {
                                QQC2.Label { Layout.fillWidth: true; text: modelData.valor; elide: Text.ElideRight }
                                QQC2.Label { text: modelData.n; font: Kirigami.Theme.smallFont; color: Kirigami.Theme.disabledTextColor }
                            }
                        }
                    }
                    QQC2.Label {
                        visible: listaValores.count === 0
                        text: "Ningún valor"
                        color: Kirigami.Theme.disabledTextColor
                    }
                }
            }

            // el clic derecho en una celda de la tabla
            QQC2.Menu {
                id: menuTabla
                property int fila: -1
                property int columna: -1
                property string valor: ""
                property string titulo: ""
                onAboutToShow: {
                    const t = raiz.tabla()
                    const c = t ? t.celdaSobre : null
                    fila = c ? c.row : (t ? t.filaActual : -1)
                    columna = c ? c.column : -1
                    valor = columna >= 0 ? raiz.etapas.valorCelda(raiz.vista, fila, columna) : ""
                    const cols = raiz.etapas.columnasDe(raiz.vista)
                    titulo = columna >= 0 && columna < cols.length ? cols[columna].titulo : ""
                }
                QQC2.MenuItem {
                    visible: menuTabla.columna >= 0
                    height: visible ? implicitHeight : 0
                    text: "Solo «" + (menuTabla.valor.length > 40 ? menuTabla.valor.slice(0, 40) + "…" : menuTabla.valor) + "» en " + menuTabla.titulo
                    icon.name: "view-filter"
                    onTriggered: raiz.etapas.filtrarColumna(raiz.vista, menuTabla.columna, menuTabla.valor)
                }
                QQC2.MenuItem {
                    visible: menuTabla.columna >= 0
                    height: visible ? implicitHeight : 0
                    text: "Filtrar " + menuTabla.titulo + " por otro valor…"
                    icon.name: "view-list-details"
                    onTriggered: elegirFiltro.abrir(menuTabla.columna)
                }
                QQC2.MenuItem {
                    visible: raiz.filtrosPuestos.length > 0
                    height: visible ? implicitHeight : 0
                    text: "Quitar los filtros"
                    icon.name: "edit-clear-all"
                    onTriggered: raiz.etapas.quitarFiltrosColumna(raiz.vista)
                }
                QQC2.MenuSeparator {}
                QQC2.MenuItem {
                    visible: raiz.catalogable
                    height: visible ? implicitHeight : 0
                    readonly property var a: raiz.accion("metodo.catalogar_ia")
                    text: a.textoPlano
                    icon.name: a.icono
                    enabled: a.habilitada
                    onTriggered: a.disparar()
                }
                QQC2.MenuItem {
                    text: "Abrir"
                    icon.name: "document-open"
                    enabled: raiz.etapas.hayElemento && raiz.etapas.elementoRuta !== ""
                    onTriggered: raiz.etapas.abrirElemento()
                }
                QQC2.MenuItem {
                    visible: menuTabla.columna >= 0
                    height: visible ? implicitHeight : 0
                    text: "Copiar el valor"
                    icon.name: "edit-copy"
                    onTriggered: studio.espacio.copiar(menuTabla.valor)
                }
                QQC2.MenuItem {
                    text: raiz.conPanel ? "Ampliar la tabla" : "Mostrar el panel"
                    icon.name: raiz.conPanel ? "view-fullscreen" : "view-split-left-right"
                    onTriggered: raiz.conPanel = !raiz.conPanel
                }
            }

            QQC2.SplitView {
                id: divisor
                Layout.fillWidth: true
                Layout.fillHeight: true
                orientation: Qt.Horizontal
                Component.onCompleted: if (recuerdo.divisor) divisor.restoreState(recuerdo.divisor)
                onResizingChanged: if (!resizing) recuerdo.divisor = divisor.saveState()

                StackLayout {
                    id: tablas
                    QQC2.SplitView.fillWidth: true
                    QQC2.SplitView.minimumWidth: Kirigami.Units.gridUnit * 20
                    currentIndex: Math.max(0, raiz.filas.findIndex(f => f.nombre === raiz.vista))

                    Repeater {
                        model: raiz.filas
                        delegate: TablaDatos {
                            required property var modelData
                            readonly property string nombre: modelData.nombre
                            modelo: raiz.etapas.modeloDe(nombre)
                            claveAjustes: nombre
                            umbralEstrecho: Kirigami.Units.gridUnit * 36
                            mensajeVacio: ({
                                adquirir: "Ninguna descarga en fuentes_descargadas.tsv: «Descargar» (desde una fuente abierta) deja aquí su fila",
                                entrada: "La zona de entrada está vacía y no hay filas pendientes: deja aquí lo que haya que ingerir (Archivo › Abrir la zona de entrada)",
                                catalogar: "No hay filas en catalogacion/resumen_catalogacion.tsv: las escribe «Catalogar en Calibre» (Entrada)",
                                fichas: "No hay fichas canónicas en catalogacion/fichas/: las escribe «Catalogar en Calibre» al aplicar",
                                manifiestos: "Ningún fuentes.yml en las raíces vigiladas: «Generar el de un proyecto» crea uno",
                                sincronizar: "Sin comprobaciones: hace falta el índice de libros (Ctrl+R)",
                                puerta: "Sin respaldos todavía: cada escritura por la puerta deja aquí el suyo",
                                tareas: "systemd no responde"
                            })[nombre] || ""
                            iconoVacio: modelData.icono
                            columnas: ({
                                adquirir: [{ ancho: 9, secundaria: true }, { ancho: 7 }, { ancho: 12, mono: true }, { ancho: 0, minimo: 12 }, { ancho: 12, secundaria: true, estrecho: true }, { ancho: 7, semantica: true }],
                                entrada: [{ ancho: 0, minimo: 14, conIcono: true }, { ancho: 7, semantica: true }, { ancho: 16, secundaria: true, estrecho: true }, { ancho: 6, secundaria: true, estrecho: true }, { ancho: 5, alinear: "derecha", mono: true }, { ancho: 14, secundaria: true, estrecho: true, visible: false }],
                                catalogar: [{ ancho: 5, alinear: "derecha", mono: true }, { ancho: 12, secundaria: true, estrecho: true }, { ancho: 0, minimo: 14, conIcono: true }, { ancho: 7, secundaria: true, estrecho: true }, { ancho: 5, secundaria: true, estrecho: true }, { ancho: 6, secundaria: true, estrecho: true }, { ancho: 4, semantica: true }],
                                fichas: [{ ancho: 16, mono: true, conIcono: true, estrecho: true }, { ancho: 5, alinear: "derecha", mono: true }, { ancho: 0, minimo: 14 }, { ancho: 7, secundaria: true, estrecho: true }, { ancho: 7, semantica: true }],
                                manifiestos: [{ ancho: 0, minimo: 10, conIcono: true }, { ancho: 16, secundaria: true, estrecho: true }, { ancho: 5, alinear: "derecha" }, { ancho: 5, alinear: "derecha", semantica: true }, { ancho: 7, secundaria: true, estrecho: true }],
                                sincronizar: [{ ancho: 0, minimo: 14, conIcono: true }, { ancho: 14, semantica: true }, { ancho: 14, secundaria: true, estrecho: true }],
                                puerta: [{ ancho: 0, minimo: 10, conIcono: true }, { ancho: 6, alinear: "derecha" }, { ancho: 9, secundaria: true }, { ancho: 18, secundaria: true, estrecho: true }],
                                tareas: [{ ancho: 0, minimo: 12, conIcono: true }, { ancho: 7, secundaria: true }, { ancho: 9, secundaria: true, estrecho: true }, { ancho: 9, secundaria: true, estrecho: true }, { ancho: 14, semantica: true }]
                            })[nombre] || []
                            menuContextual: menuTabla
                            onOrdenar: (columna, descendente) => modelo.ordenar(columna, descendente)
                            onFilaActualCambiada: fila => { raiz.etapas.fijarFila(nombre, fila); if (fila >= 0 && raiz.pestana > 1) raiz.pestana = 0 }
                            onActivada: fila => { raiz.etapas.fijarFila(nombre, fila); raiz.etapas.abrirElemento() }
                        }
                    }
                }
                // el lado: el panel de detalle de la base (gui-comun), con su título (el elemento elegido o la etapa) y sus cinco
                // pestañas. Antes era una tercera fila de píldoras bajo las de las áreas y las de las etapas.
                PanelDetalles {
                    id: lado
                    objectName: "ladoEtapa"
                    visible: raiz.conPanel
                    QQC2.SplitView.preferredWidth: Kirigami.Units.gridUnit * 28
                    QQC2.SplitView.minimumWidth: anchoMinimo
                    titulo: raiz.etapas.hayElemento && raiz.etapas.elementoTitulo !== "" ? raiz.etapas.elementoTitulo : studio.espacio.textoVista
                    subtitulo: raiz.ops.hayOperacion ? "Operación: " + raiz.ops.titulo : ""
                    pestanas: [{ titulo: "Elemento" }, { titulo: "Operación" }, { titulo: "Plan" }, { titulo: "Registro" }, { titulo: "Salida" }]
                    onPestanaActualChanged: if (raiz.pestana !== pestanaActual) raiz.pestana = pestanaActual
                    Binding { target: lado; property: "pestanaActual"; value: raiz.pestana }
                    Elemento {}
                    Operacion { conBotones: false }      // Simular y Aplicar, arriba (§9.9)
                    Plan {}
                    Registro {}
                    PanelInferior { consola: studio.consola }
                }
            }
        }
    }
}
