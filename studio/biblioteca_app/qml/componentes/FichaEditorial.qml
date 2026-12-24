// FichaEditorial — el libro leído como en un catálogo de biblioteca (reingeniería B7; reordenada el 2026-11-18, decisiones
// §9.9; con secciones desde la modernización del 2026-12-24, decisiones §9.35). Es el panel de detalle del catálogo: la
// lista sigue a la vista y utilizable a su lado (R30).
// Arriba, fijo: la portada, el título, el autor y el año, la clave para citar en monoespaciada (Zotero manda en citas) con
// su botón de copiar, «Abrir» (la acción rellena), «Nueva ficha», «Estudiar con la IA» y «Citar en LaTeX» (copia
// \parencite{clave}). Debajo, cuatro secciones en un selector (← y → con el foco en él; Ctrl+AvPág y Ctrl+RePág desde
// cualquier parte de la ficha), cada una con su propio desplazamiento:
//   Citar       el estado en Zotero, la descripción bibliográfica (tipo, identificadores y si existen), las materias, la
//               descripción, los formatos y «Abrir en» Dolphin, Calibre y Zotero;
//   Lectura     lo leído y los subrayados (de la base de lectura), KOReader y la nota de lectura;
//   Fichas      «Usado en» (los escritos), la ficha de obra de la persona en Yachay (§9.13: las seis respuestas, temas,
//               signo, con «Llevar a un escrito» y «Corregir…») y las fichas canónicas;
//   Relaciones  los relacionados a mano (§9.33) y los parecidos, con su porqué (§9.32).
// Antes era una sola columna de 450 líneas que obligaba a desplazarse para llegar a las fichas o a los relacionados.
// Solo lee: lo que cambia la biblioteca es una operación. Desde aquí se ficha el libro en un escrito y se estudia con la
// IA (DialogoFicha y DialogoEstudioObra, §9.4 y §9.5): eso escribe solo en las fichas del escrito, nunca en Calibre ni en
// Zotero; «Corregir…» (DialogoObraYachay) lleva las seis respuestas a Yachay tras confirmar, sin pasar por un escrito.
import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as QQC2
import org.kde.kirigami as Kirigami
import GuiComun
import GuiComun.Diseno

QQC2.Control {
    id: raiz
    objectName: "fichaEditorial"
    readonly property var l: studio.libros
    readonly property var f: l.ficha
    readonly property var fo: studio.lectura.fichaObra
    readonly property bool hayObra: fo.hay === true && String(fo.calibreId) === String(f.id)
    readonly property bool enBase: studio.lectura.libro.hay === true && String(studio.lectura.actualId) === String(f.id)
    readonly property real leido: enBase && studio.lectura.libro.fraccion >= 0 ? studio.lectura.libro.fraccion : (f.koProgreso ?? -1)
    // las secciones, con cuánto hay en cada una (el contador va en su píldora)
    readonly property var secciones: [
        { clave: "citar", texto: "Citar", icono: "format-text-blockquote" },
        { clave: "lectura", texto: "Lectura", icono: "view-readermode", contador: enBase ? (studio.lectura.libro.total || 0) : 0 },
        { clave: "fichas", texto: "Fichas", icono: "document-edit", contador: l.usos.length + (f.fichas || []).length + (hayObra ? 1 : 0) },
        { clave: "relaciones", texto: "Relaciones", icono: "link", contador: l.relacionados.length }
    ]
    property string seccion: "citar"
    signal cerrar()

    padding: 0
    Kirigami.Theme.colorSet: Kirigami.Theme.Window
    Kirigami.Theme.inherit: false
    background: FondoVentana {}          // un panel del marco, como `PanelDetalles` de la base
    Accessible.name: "Ficha de " + (f.titulo || "ningún libro")

    function accion(n) { return studio.acciones.accion(n) }
    // en un panel angosto las tres órdenes del libro quedan en su icono (el nombre pasa al globo y sigue siendo el accesible)
    readonly property bool angosta: width < Kirigami.Units.gridUnit * 22
    readonly property int formaOrden: angosta ? QQC2.AbstractButton.IconOnly : QQC2.AbstractButton.TextBesideIcon
    function irSeccion(paso) {
        const i = secciones.findIndex(s => s.clave === seccion)
        seccion = secciones[(i + paso + secciones.length) % secciones.length].clave
    }
    Keys.onPressed: ev => {
        if ((ev.modifiers & Qt.ControlModifier) && (ev.key === Qt.Key_PageDown || ev.key === Qt.Key_PageUp)) {
            irSeccion(ev.key === Qt.Key_PageDown ? 1 : -1); ev.accepted = true
        }
    }

    component Titulo: Kirigami.Heading { level: 4; type: Kirigami.Heading.Type.Primary; Layout.fillWidth: true; Layout.topMargin: Diseno.ajustado }
    component Tenue: QQC2.Label { font: Kirigami.Theme.smallFont; color: Kirigami.Theme.disabledTextColor; wrapMode: Text.WordWrap; Layout.fillWidth: true }
    // un dato del libro: su rótulo a la izquierda, de ancho fijo, y lo que vale a la derecha (el `FormLayout` de Kirigami
    // centra su contenido, y en un panel estrecho el dato se despega del borde que siguen las cifras y los títulos)
    component Dato: RowLayout {
        property string rotulo: ""
        default property alias contenido: valores.data
        Layout.fillWidth: true
        spacing: Diseno.separacion
        Accessible.role: Accessible.Grouping
        Accessible.name: rotulo
        QQC2.Label {
            text: rotulo
            color: Kirigami.Theme.disabledTextColor
            elide: Text.ElideRight
            Layout.preferredWidth: Kirigami.Units.gridUnit * 6
            Layout.alignment: Qt.AlignTop
        }
        ColumnLayout { id: valores; Layout.fillWidth: true; spacing: Diseno.fino }
    }
    component Vacio: Kirigami.PlaceholderMessage { Layout.fillWidth: true; Layout.topMargin: Diseno.seccion }

    contentItem: Item {
        Kirigami.PlaceholderMessage {
            anchors.centerIn: parent
            width: parent.width - Kirigami.Units.gridUnit * 2
            visible: !raiz.l.hayActual
            icon.name: "folder-book"
            text: "Elige un libro"
            explanation: "Su ficha editorial, su clave para citar y su lectura aparecen aquí"
        }
        ColumnLayout {
            anchors.fill: parent
            visible: raiz.l.hayActual
            spacing: 0

            // ---------------------------------------------------------------- la cabecera, fija
            ColumnLayout {
                Layout.fillWidth: true
                Layout.margins: Diseno.margenPagina
                Layout.topMargin: Diseno.ajustado
                Layout.bottomMargin: Diseno.separacion
                spacing: Diseno.separacion
                RowLayout {
                    Layout.fillWidth: true
                    QQC2.Label { text: "Calibre " + (raiz.f.id || ""); color: Kirigami.Theme.disabledTextColor; font: Kirigami.Theme.smallFont }
                    Item { Layout.fillWidth: true }
                    BotonCierre { text: "Cerrar la ficha"; onClicked: raiz.cerrar() }
                }
                RowLayout {
                    Layout.fillWidth: true
                    spacing: Kirigami.Units.largeSpacing
                    Portada {
                        Layout.alignment: Qt.AlignTop
                        Layout.preferredWidth: Kirigami.Units.gridUnit * 5
                        Layout.preferredHeight: Layout.preferredWidth * 1.45
                        fuente: raiz.f.fuente || ""
                        hay: raiz.f.portada === true
                        titulo: raiz.f.titulo || ""
                        conTexto: false
                        proporcion: 1.45
                        alineacion: Image.AlignTop
                        anchoImagen: 520
                    }
                    ColumnLayout {
                        Layout.fillWidth: true
                        Layout.alignment: Qt.AlignTop
                        spacing: Diseno.ajustado
                        Kirigami.Heading {
                            Layout.fillWidth: true
                            level: 3
                            type: Kirigami.Heading.Type.Primary
                            text: raiz.f.titulo || ""
                            wrapMode: Text.WordWrap
                            maximumLineCount: 3
                            elide: Text.ElideRight
                        }
                        QQC2.Label {
                            Layout.fillWidth: true
                            text: [(raiz.f.autores || []).join(" · ") || "sin autor", raiz.f.año || ""].filter(x => x).join(" · ")
                            wrapMode: Text.WordWrap
                            maximumLineCount: 2
                            elide: Text.ElideRight
                            font.italic: true
                        }
                        RowLayout {
                            Layout.fillWidth: true
                            spacing: Diseno.ajustado
                            QQC2.Label {
                                Layout.fillWidth: true
                                text: raiz.f.clave || "sin clave (la pone Better BibTeX en Zotero)"
                                font: raiz.f.clave ? Kirigami.Theme.fixedWidthFont : Kirigami.Theme.smallFont
                                color: raiz.f.clave ? Kirigami.Theme.textColor : Kirigami.Theme.neutralTextColor
                                elide: Text.ElideRight
                                Accessible.name: "Clave para citar: " + text
                            }
                            BotonAccion { accion: raiz.accion("libro.copiar_clave"); conTexto: false; flat: true; visible: !!raiz.f.clave }
                        }
                        Tenue {
                            visible: text !== ""
                            text: [raiz.f.imprenta || "", (raiz.f.serie || "") !== "" ? "Colección: " + raiz.f.serie : ""].filter(x => x).join(" · ")
                        }
                    }
                }
                // abrir (la acción rellena), fichar, estudiar con la IA (§9.4 y §9.5) y citar en LaTeX
                Flow {
                    Layout.fillWidth: true
                    spacing: Diseno.ajustado
                    BotonPrincipal {
                        readonly property var a: raiz.accion("libro.archivo")
                        text: "Abrir"
                        icon.name: "document-open"
                        enabled: a ? a.habilitada : false
                        onClicked: a.disparar()
                        QQC2.ToolTip.text: "El documento con su aplicación (Intro en el catálogo)"; QQC2.ToolTip.visible: hovered
                    }
                    GrupoOpciones {
                        titulo: "Con el libro"
                        OpcionColor {
                            objectName: "nuevaFicha"
                            text: "Nueva ficha"
                            icon.name: "document-new"
                            display: raiz.formaOrden
                            descripcion: (raiz.angosta ? "Nueva ficha: una" : "Una") + " ficha textual, de paráfrasis o de fuente en un escrito, con el PDF al lado y su cotejo"
                            onClicked: dialogoFicha.abrir()
                        }
                        OpcionColor {
                            objectName: "estudiarIA"
                            text: "Estudiar con la IA"
                            icon.name: "tools-wizard"
                            display: raiz.formaOrden
                            descripcion: (raiz.angosta ? "Estudiar con la IA: copia" : "Copia") + " el prompt de una mirada sobre unas hojas del libro y lee de vuelta lo que respondió el chat"
                            onClicked: dialogoEstudio.abrir()
                        }
                        OpcionColor {
                            objectName: "citarLatex"
                            text: "Citar en LaTeX"
                            icon.name: "edit-copy"
                            enabled: !!raiz.f.clave
                            display: raiz.formaOrden
                            descripcion: (raiz.angosta ? "Citar en LaTeX. " : "") + (raiz.f.clave ? "Copia \\parencite{" + raiz.f.clave + "}: pégalo en LaTeX Studio" : "Sin clave para citar: enlázalo con Zotero")
                            onClicked: raiz.l.copiarCita()
                        }
                    }
                }
                SelectorSegmentado {
                    objectName: "seccionesFicha"
                    Layout.maximumWidth: raiz.width - Diseno.margenPagina * 2
                    titulo: "Secciones de la ficha"
                    compacto: raiz.width < Kirigami.Units.gridUnit * 24
                    opciones: raiz.secciones.map(s => ({ clave: s.clave, texto: s.texto, icono: s.icono, contador: s.contador > 0 ? s.contador : "" }))
                    actual: raiz.seccion
                    onElegida: clave => raiz.seccion = clave
                }
            }
            Kirigami.Separator { Layout.fillWidth: true }

            // ---------------------------------------------------------------- las secciones
            StackLayout {
                objectName: "pilaFicha"
                Layout.fillWidth: true
                Layout.fillHeight: true
                currentIndex: Math.max(0, raiz.secciones.findIndex(s => s.clave === raiz.seccion))

                SeccionFicha {
                    objectName: "seccion_citar"
                    titulo: "Citar"
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: Diseno.ajustado
                        Dato {
                            rotulo: "Zotero"
                            RowLayout {
                                MarcaZotero { enZotero: raiz.f.zotero === true }
                                QQC2.Label {
                                    text: raiz.f.zotero ? "enlazado · " + raiz.f.zoteroKey : "sin enlazar (bandeja «Sin Zotero»)"
                                    font.family: raiz.f.zotero ? Kirigami.Theme.fixedWidthFont.family : Kirigami.Theme.defaultFont.family
                                    elide: Text.ElideRight
                                    Layout.fillWidth: true
                                }
                            }
                        }
                        Dato { rotulo: "Tipo"; visible: (raiz.f.tipo || "") !== ""; QQC2.Label { text: raiz.f.tipo || ""; Layout.fillWidth: true } }
                        Repeater {
                            id: idsRep
                            model: raiz.f.identificadores || []
                            delegate: Dato {
                                required property var modelData
                                rotulo: modelData.tipo
                                QQC2.Label { text: modelData.valor; font.family: Kirigami.Theme.fixedWidthFont.family; textFormat: Text.PlainText; elide: Text.ElideMiddle; Layout.fillWidth: true }
                            }
                        }
                        // ¿existe? El DOI en Crossref y el ISBN en Open Library (C12.5, §9.10), con su por qué y su fuente
                        Dato {
                            rotulo: "Existe"
                            visible: (raiz.f.ids || "") !== ""
                            QQC2.Label {
                                text: raiz.f.ids || ""
                                color: (raiz.f.ids || "").indexOf("no existe") >= 0 || (raiz.f.ids || "").indexOf("mal formado") >= 0
                                       ? Kirigami.Theme.negativeTextColor : Kirigami.Theme.disabledTextColor
                                wrapMode: Text.WordWrap
                                Layout.fillWidth: true
                            }
                            QQC2.Label {
                                text: raiz.f.porqueIds || ""
                                visible: text !== ""
                                font: Kirigami.Theme.smallFont
                                color: Kirigami.Theme.disabledTextColor
                                wrapMode: Text.WordWrap
                                Layout.fillWidth: true
                            }
                        }
                        Dato { rotulo: "Añadido"; visible: (raiz.f.añadido || "") !== ""; QQC2.Label { text: raiz.f.añadido || ""; color: Kirigami.Theme.disabledTextColor; Layout.fillWidth: true } }
                    }
                    // materias (etiquetas)
                    Flow {
                        Layout.fillWidth: true
                        visible: (raiz.f.etiquetas || []).length > 0
                        spacing: Kirigami.Units.smallSpacing
                        Repeater {
                            model: raiz.f.etiquetas || []
                            delegate: EtiquetaMateria {
                                required property string modelData
                                text: modelData
                                onClicked: raiz.l.buscar("etiqueta:\"" + modelData + "\"")
                                QQC2.ToolTip.text: "Buscar los libros con esta etiqueta"
                                QQC2.ToolTip.visible: hovered
                            }
                        }
                    }
                    QQC2.Label {
                        Layout.fillWidth: true
                        visible: text !== ""
                        text: raiz.f.descripcion || ""
                        wrapMode: Text.WordWrap
                        textFormat: Text.PlainText
                    }
                    Titulo { text: "Formatos"; visible: (raiz.f.formatos || []).length > 0 }
                    Repeater {
                        model: raiz.f.formatos || []
                        delegate: RowLayout {
                            required property var modelData
                            Layout.fillWidth: true
                            QQC2.Label { text: modelData.formato; font.weight: Font.DemiBold }
                            QQC2.Label { text: modelData.nombre; elide: Text.ElideMiddle; Layout.fillWidth: true; color: Kirigami.Theme.disabledTextColor }
                            QQC2.Label { text: modelData.tamano; color: Kirigami.Theme.disabledTextColor }
                        }
                    }
                    // lo demás del libro: su carpeta, Calibre y Zotero
                    Flow {
                        Layout.fillWidth: true
                        spacing: Kirigami.Units.smallSpacing
                        GrupoOpciones {
                        titulo: "Abrir en"
                        Repeater {
                            model: [{ n: "libro.dolphin", t: "Dolphin", i: "system-file-manager" }, { n: "libro.calibre", t: "Calibre", i: "calibre" },
                                    { n: "libro.zotero", t: "Zotero", i: "zotero" }]
                            OpcionColor {
                                required property var modelData
                                readonly property var a: raiz.accion(modelData.n)
                                text: modelData.t
                                icon.name: modelData.i
                                enabled: a ? a.habilitada : false
                                descripcion: a ? a.texto.replace("&", "") : ""
                                iconoMonocromo: false        // los iconos de las aplicaciones, con sus colores
                                onClicked: a.disparar()
                            }
                        }
                        }
                    }

                }

                SeccionFicha {
                    objectName: "seccion_lectura"
                    titulo: "Lectura"
                    // lo leído y los subrayados (los de la base de lectura, que sigue al libro elegido): una tira, sin cajas
                    TiraIndicadores {
                        Layout.fillHeight: false           // es un GridLayout: anidado, pediría todo el alto
                        Layout.fillWidth: true
                        visible: indicadores.length > 0
                        anchoMinimo: Kirigami.Units.gridUnit * 7
                        indicadores: [].concat(
                            raiz.leido >= 0 ? [{ clave: "leido", valor: Math.round(Math.max(0, raiz.leido) * 100) + " %", rotulo: "Leído" }] : [],
                            raiz.enBase ? [{ clave: "subrayados", valor: String(studio.lectura.libro.total || 0), rotulo: "Subrayados", interactiva: true,
                                             ayuda: "Verlos en Lectura (Ctrl+3)" }] : [])
                        onPulsado: clave => { if (clave === "subrayados") studio.espacio.fijarArea("lectura") }
                    }
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: Diseno.ajustado
                        Dato {
                            rotulo: "KOReader"
                            QQC2.Label { text: raiz.f.koreader || "sin abrir en KOReader"; color: raiz.f.koreader ? Kirigami.Theme.textColor : Kirigami.Theme.disabledTextColor; wrapMode: Text.WordWrap; Layout.fillWidth: true }
                            BarraLectura { visible: (raiz.f.koProgreso ?? -1) >= 0; fraccion: Math.max(0, raiz.f.koProgreso ?? 0); tono: studio.lectura.colores.koreader || ""; Layout.fillWidth: true }
                        }
                        Dato {
                            rotulo: "Nota de lectura"
                            RowLayout {
                                QQC2.Label { text: raiz.f.hayNota ? (raiz.f.notaEnlazada ? "enlazada en Calibre" : "en notas/") : "todavía no hay"; color: raiz.f.hayNota ? Kirigami.Theme.textColor : Kirigami.Theme.disabledTextColor; Layout.fillWidth: true }
                                BotonAccion { accion: raiz.accion("libro.nota"); conTexto: false; visible: raiz.f.hayNota === true }
                            }
                        }
                    }
                }

                SeccionFicha {
                    objectName: "seccion_fichas"
                    titulo: "Fichas"
                    Vacio {
                        visible: raiz.l.usos.length === 0 && !raiz.hayObra && (raiz.f.fichas || []).length === 0
                        icon.name: "document-edit"
                        text: "Sin fichas todavía"
                        explanation: "«Nueva ficha» ficha este libro en un escrito"
                    }
                    // en qué escritos se usa (§9.1)
                    Titulo { text: "Usado en"; visible: raiz.l.usos.length > 0 }
                    Repeater {
                        model: raiz.l.usos
                        delegate: QQC2.ItemDelegate {
                            required property var modelData
                            Layout.fillWidth: true
                            icon.name: "document-edit"
                            enabled: !!modelData.principal
                            contentItem: ColumnLayout {
                                spacing: 0
                                QQC2.Label { Layout.fillWidth: true; text: modelData.titulo; elide: Text.ElideRight }
                                QQC2.Label { Layout.fillWidth: true; text: modelData.proyecto + (modelData.fichas ? " · " + modelData.fichas + " ficha" + (modelData.fichas === 1 ? "" : "s") : "")
                                             elide: Text.ElideMiddle; font: Kirigami.Theme.smallFont; color: Kirigami.Theme.disabledTextColor }
                            }
                            onClicked: raiz.l.abrirEnLatex(modelData.principal)
                            Accessible.name: "Abrir en LaTeX Studio el escrito " + modelData.titulo
                            QQC2.ToolTip.text: "Abrir el escrito en LaTeX Studio"
                            QQC2.ToolTip.visible: hovered
                            QQC2.ToolTip.delay: Kirigami.Units.toolTipDelay
                        }
                    }

                    // la ficha de obra de la persona en Yachay (§9.13), como la trajo la base de lectura
                    ColumnLayout {
                        id: obraYachay
                        objectName: "fichaObraYachay"
                        readonly property var fo: raiz.fo
                        Layout.fillWidth: true
                        visible: raiz.hayObra
                        spacing: Kirigami.Units.smallSpacing
                        // el título en su línea y los botones debajo: en una sola fila, a un ancho estrecho, se pisaban (2026-11-19)
                        Kirigami.Heading { level: 4; type: Kirigami.Heading.Type.Primary; text: obraYachay.fo.procedencia || "Ficha de obra en Yachay"; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                        Flow {
                            Layout.fillWidth: true
                            spacing: Kirigami.Units.smallSpacing
                            GrupoOpciones {
                            OpcionColor {
                                objectName: "fichaObraAlEscrito"
                                text: "Llevar a un escrito"
                                icon.name: "document-new"
                                descripcion: "Una ficha de obra en un escrito, rellena con esta: ajusta «Uso que le daré» a ese escrito"
                                onClicked: dialogoFicha.abrir({ tipo: "obra", textos: Object.assign({}, obraYachay.fo.secciones) })
                            }
                            OpcionColor {
                                objectName: "fichaObraCorregir"
                                text: "Corregir…"
                                icon.name: "document-edit"
                                descripcion: "Corregir tus seis respuestas en Yachay sin pasar por un escrito: se revisa qué cambia y se lleva tras confirmar"
                                onClicked: dialogoObraYachay.abrir(obraYachay.fo, studio.libros.ficha.titulo || "")
                            }
                            }
                        }
                        QQC2.Label {
                            Layout.fillWidth: true
                            text: obraYachay.fo.detalle || ""
                            font: Kirigami.Theme.smallFont
                            color: Kirigami.Theme.disabledTextColor
                            wrapMode: Text.WordWrap
                        }
                        Repeater {
                            model: obraYachay.visible ? obraYachay.fo.preguntas : []
                            delegate: ColumnLayout {
                                required property var modelData
                                Layout.fillWidth: true
                                spacing: 0
                                QQC2.Label { text: modelData.titulo; font: Kirigami.Theme.smallFont; color: Kirigami.Theme.disabledTextColor }
                                QQC2.Label {
                                    Layout.fillWidth: true
                                    text: modelData.texto || "Sin responder"
                                    color: modelData.texto ? Kirigami.Theme.textColor : Kirigami.Theme.disabledTextColor
                                    wrapMode: Text.WordWrap
                                    textFormat: Text.PlainText
                                }
                            }
                        }
                        QQC2.Label {
                            Layout.fillWidth: true
                            visible: text !== ""
                            text: [obraYachay.fo.temas ? "Temas: " + obraYachay.fo.temas : "", obraYachay.fo.signo ? "Signo: " + obraYachay.fo.signo : ""].filter(x => x).join(" · ")
                            font: Kirigami.Theme.smallFont
                            color: Kirigami.Theme.disabledTextColor
                            wrapMode: Text.WordWrap
                        }
                    }

                    Titulo { text: "Fichas canónicas"; visible: (raiz.f.fichas || []).length > 0 }
                    Repeater {
                        model: raiz.f.fichas || []
                        delegate: QQC2.ItemDelegate {
                            required property var modelData
                            Layout.fillWidth: true
                            text: modelData.nombre + " · " + modelData.verificacion
                            icon.name: modelData.verificacion.startsWith("verificada") ? "document-edit-verify" : "document-edit"
                            onClicked: raiz.l.abrirFicha(modelData.ruta)
                        }
                    }
                }

                SeccionFicha {
                    objectName: "seccion_relaciones"
                    titulo: "Relaciones"
                    // los relacionados a mano, aquí o en Zotero (§9.33)
                    RowLayout {
                        Layout.fillWidth: true
                        Titulo { text: "Relacionados" }
                        BotonAccion { accion: raiz.accion("libro.relacionar"); conTexto: false; flat: true }
                    }
                    QQC2.Label {
                        visible: unidos.count === 0
                        text: "Ninguno todavía"
                        font: Kirigami.Theme.smallFont
                        color: Kirigami.Theme.disabledTextColor
                    }
                    Repeater {
                        id: unidos
                        model: raiz.l.relacionados
                        delegate: QQC2.ItemDelegate {
                            id: unido
                            required property var modelData
                            Layout.fillWidth: true
                            onClicked: raiz.l.irA(modelData.id)
                            Accessible.name: "Libro relacionado: " + modelData.titulo + (modelData.motivo ? ", " + modelData.motivo : "")
                            contentItem: RowLayout {
                                ColumnLayout {
                                    Layout.fillWidth: true
                                    spacing: 0
                                    QQC2.Label { Layout.fillWidth: true; text: unido.modelData.titulo; elide: Text.ElideRight; textFormat: Text.PlainText }
                                    QQC2.Label { Layout.fillWidth: true; text: unido.modelData.motivo; elide: Text.ElideRight; font: Kirigami.Theme.smallFont; color: Kirigami.Theme.disabledTextColor; textFormat: Text.PlainText }
                                }
                                QQC2.ToolButton {
                                    visible: unido.modelData.propia
                                    icon.name: "edit-delete-remove"
                                    onClicked: raiz.l.separar(unido.modelData.id)
                                    Accessible.name: "Quitar la relación con " + unido.modelData.titulo
                                    QQC2.ToolTip.text: "Quitar la relación (los libros no se tocan)"
                                    QQC2.ToolTip.visible: hovered
                                }
                            }
                        }
                    }
                    // los libros cercanos, con su porqué (§9.32)
                    Titulo { text: "Parecidos"; visible: cercanos.count > 0 }
                    Repeater {
                        id: cercanos
                        model: raiz.l.parecidos
                        delegate: QQC2.ItemDelegate {
                            id: cercano
                            required property var modelData
                            Layout.fillWidth: true
                            onClicked: raiz.l.irA(modelData.id)
                            Accessible.name: "Libro parecido: " + modelData.titulo + ", por " + modelData.motivo
                            contentItem: ColumnLayout {
                                spacing: 0
                                QQC2.Label { Layout.fillWidth: true; text: cercano.modelData.titulo; elide: Text.ElideRight }
                                QQC2.Label { Layout.fillWidth: true; text: cercano.modelData.motivo; elide: Text.ElideRight; font: Kirigami.Theme.smallFont; color: Kirigami.Theme.disabledTextColor }
                            }
                        }
                    }
                }
            }
        }
    }

    DialogoFicha { id: dialogoFicha; objectName: "dialogoFicha" }
    DialogoObraYachay { id: dialogoObraYachay; objectName: "dialogoObraYachay" }
    DialogoEstudioObra { id: dialogoEstudio; objectName: "dialogoEstudio"; dialogoFicha: dialogoFicha }
}
