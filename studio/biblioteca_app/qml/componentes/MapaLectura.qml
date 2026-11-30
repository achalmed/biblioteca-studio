// MapaLectura — el mapa de lo leído de un libro (2026-11-19, pedido del autor): los conceptos que la IA estructuró en
// las sesiones guiadas de Ñawinchay y sus relaciones, dibujados como un grafo (cada concepto un nodo, más grande cuanto
// más aparece; cada relación una flecha con su tipo); un clic en un nodo o en su píldora lo elige y muestra su tarjeta
// (definiciones, lugares, en cuántos otros libros aparece). Solo lee (`studio.lectura.mapa`); lo propuso la IA.
import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as QQC2
import org.kde.kirigami as Kirigami
import GuiComun

ColumnLayout {
    id: raiz
    property var mapa: ({ conceptos: [], relaciones: [], etiquetas: [], sesiones: 0 })
    property string elegido: ""
    // el mismo grafo sirve para un libro y para toda la biblioteca (§9.19): sólo cambian los rótulos
    property string titulo: "Mapa de lo leído"
    property string resumen: ""
    property string vacio: "Aún no hay mapa: lo arman las sesiones guiadas de Ñawinchay cuyo prompt devolvió su bloque de conceptos y relaciones."
    readonly property var conceptos: mapa.conceptos || []
    readonly property var relaciones: mapa.relaciones || []
    readonly property bool hay: conceptos.length > 0
    readonly property var actual: conceptos.find(c => c.termino === elegido) || null
    readonly property var nombresTipo: ({ causa: "causa", contrasta: "contrasta con", ejemplifica: "ejemplifica", define: "define",
                                          parte_de: "es parte de", depende_de: "depende de", se_relaciona: "se relaciona con",
                                          se_estudia_en: "se estudia en" })
    readonly property var soloConceptos: conceptos.filter(c => !c.tema)   // los temas son nodos del grafo, no píldoras
    spacing: Kirigami.Units.smallSpacing
    onMapaChanged: elegido = soloConceptos.length ? soloConceptos[0].termino : ""

    Kirigami.Heading {
        type: Kirigami.Heading.Type.Primary
        level: 4
        Layout.topMargin: Kirigami.Units.largeSpacing
        text: raiz.titulo
    }
    QQC2.Label {
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        font: Kirigami.Theme.smallFont
        color: Kirigami.Theme.disabledTextColor
        text: !raiz.hay ? raiz.vacio : (raiz.resumen !== "" ? raiz.resumen
              : raiz.conceptos.length + " conceptos · " + raiz.relaciones.length + " relaciones · de " + raiz.mapa.sesiones
                + (raiz.mapa.sesiones === 1 ? " sesión guiada" : " sesiones guiadas") + " en Ñawinchay. Lo propuso la IA: cotéjelo con el texto.")
    }

    // el grafo, interactivo (§9.21): los nodos se colocan solos, se arrastran, se acercan y encienden a sus vecinos
    Rectangle {
        visible: raiz.hay
        Layout.fillWidth: true
        Layout.preferredHeight: Kirigami.Units.gridUnit * 20
        radius: Kirigami.Units.cornerRadius * 2
        clip: true
        readonly property bool oscuro: Kirigami.ColorUtils.brightnessForColor(Kirigami.Theme.backgroundColor) === Kirigami.ColorUtils.Dark
        color: Kirigami.ColorUtils.linearInterpolation(Kirigami.Theme.backgroundColor, Kirigami.Theme.textColor, oscuro ? 0.04 : 0.025)
        border.width: 1
        border.color: Kirigami.ColorUtils.linearInterpolation(Kirigami.Theme.backgroundColor, Kirigami.Theme.textColor, oscuro ? 0.12 : 0.10)
        GrafoConceptos {
            id: grafo
            anchors.fill: parent
            anchors.margins: Kirigami.Units.largeSpacing
            conceptos: raiz.conceptos
            relaciones: raiz.relaciones
            elegido: raiz.elegido
            nombresTipo: raiz.nombresTipo
            onElegir: termino => raiz.elegido = termino
        }
    }

    // los conceptos como píldoras (y con el teclado)
    Flow {
        visible: raiz.hay
        Layout.fillWidth: true
        spacing: Kirigami.Units.smallSpacing
        Repeater {
            model: raiz.soloConceptos
            delegate: OpcionColor {
                required property var modelData
                text: modelData.termino + (modelData.veces > 1 ? "  " + modelData.veces : "")
                elegida: raiz.elegido === modelData.termino
                descripcion: modelData.otros > 0 ? "También en " + modelData.otros + (modelData.otros === 1 ? " libro más" : " libros más") : modelData.termino
                onClicked: raiz.elegido = modelData.termino
            }
        }
    }

    // la tarjeta del concepto elegido
    Rectangle {
        visible: raiz.actual !== null
        Layout.fillWidth: true
        implicitHeight: tarjeta.implicitHeight + Kirigami.Units.largeSpacing * 2
        radius: Kirigami.Units.cornerRadius * 2
        color: Kirigami.ColorUtils.tintWithAlpha(Kirigami.Theme.backgroundColor, Kirigami.Theme.highlightColor, 0.08)
        border.width: 1
        border.color: Kirigami.ColorUtils.tintWithAlpha(Kirigami.Theme.backgroundColor, Kirigami.Theme.highlightColor, 0.35)
        ColumnLayout {
            id: tarjeta
            anchors.fill: parent
            anchors.margins: Kirigami.Units.largeSpacing
            spacing: Kirigami.Units.smallSpacing
            RowLayout {
                QQC2.Label { text: raiz.actual ? raiz.actual.termino : ""; font.weight: Font.DemiBold; Layout.fillWidth: true; wrapMode: Text.Wrap }
                EtiquetaNivel {
                    visible: raiz.actual !== null && raiz.actual.otros > 0
                    nivel: "activo"
                    text: raiz.actual ? "también en " + raiz.actual.otros + (raiz.actual.otros === 1 ? " libro más" : " libros más") : ""
                }
            }
            Repeater {
                model: raiz.actual ? raiz.actual.definiciones : []
                delegate: QQC2.Label { required property string modelData; Layout.fillWidth: true; wrapMode: Text.Wrap; text: modelData }
            }
            QQC2.Label {
                Layout.fillWidth: true
                visible: text !== ""
                wrapMode: Text.Wrap
                font: Kirigami.Theme.smallFont
                color: Kirigami.Theme.disabledTextColor
                text: raiz.actual && raiz.actual.lugares.length ? "Dónde: " + raiz.actual.lugares.join(" · ") : ""
            }
            QQC2.Label {
                Layout.fillWidth: true
                visible: text !== ""
                wrapMode: Text.Wrap
                font: Kirigami.Theme.smallFont
                color: Kirigami.Theme.disabledTextColor
                text: {
                    if (!raiz.actual) return ""
                    const suyos = raiz.relaciones.filter(r => r.tipo === "se_estudia_en" && r.de === raiz.actual.termino)
                    return suyos.length ? "Se estudia en: " + suyos.map(r => r.a).join(" · ") : ""
                }
            }
            Repeater {
                model: raiz.actual ? raiz.relaciones.filter(r => r.tipo !== "se_estudia_en"
                                     && (r.de === raiz.actual.termino || r.a === raiz.actual.termino)) : []
                delegate: QQC2.Label {
                    required property var modelData
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    textFormat: Text.StyledText
                    text: "<b>" + modelData.de + "</b> " + (raiz.nombresTipo[modelData.tipo] || modelData.tipo) + " <b>" + modelData.a + "</b>"
                }
            }
        }
    }

    // los temas
    Flow {
        visible: (raiz.mapa.etiquetas || []).length > 0
        Layout.fillWidth: true
        spacing: Kirigami.Units.smallSpacing
        Repeater {
            model: raiz.mapa.etiquetas || []
            delegate: EtiquetaNivel { required property var modelData; nivel: "activo"; text: modelData[0] + (modelData[1] > 1 ? " · " + modelData[1] : "") }
        }
    }
}
