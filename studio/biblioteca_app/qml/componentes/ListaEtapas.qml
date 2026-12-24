// ListaEtapas — las etapas de un área (el Método Documental o la Coherencia) como una lista a la izquierda (modernización
// del 2026-12-24, decisiones §9.35). Antes eran una segunda fila de píldoras bajo la de las áreas, y con las pestañas del
// lado sumaban tres filas iguales. En el Método las etapas son un recorrido: llevan su número; en
// la Coherencia, su icono. Cada una dice cuántos elementos tiene. Con el teclado: ↑ y ↓ cambian de etapa (Inicio, Fin).
import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as QQC2
import org.kde.kirigami as Kirigami
import GuiComun
import GuiComun.Diseno

ListView {
    id: raiz
    property var etapas: []                      // [{nombre, texto, icono, contador}]
    property string actual: ""
    property bool numeradas: false
    property string titulo: "Etapas"
    signal elegida(string nombre)

    implicitWidth: Kirigami.Units.gridUnit * 11
    implicitHeight: contentHeight
    model: etapas
    currentIndex: Math.max(0, etapas.findIndex(e => e.nombre === actual))
    interactive: contentHeight > height
    clip: true
    activeFocusOnTab: true
    keyNavigationEnabled: false                  // las flechas eligen la etapa (no solo mueven la marca)
    spacing: Diseno.fino
    Accessible.role: Accessible.List
    Accessible.name: titulo

    function mover(paso) {
        const i = Math.max(0, Math.min(etapas.length - 1, currentIndex + paso))
        if (i !== currentIndex) elegida(etapas[i].nombre)
    }
    Keys.onUpPressed: mover(-1)
    Keys.onDownPressed: mover(1)
    Keys.onPressed: ev => {
        if (ev.key === Qt.Key_Home) { mover(-etapas.length); ev.accepted = true }
        else if (ev.key === Qt.Key_End) { mover(etapas.length); ev.accepted = true }
    }

    delegate: QQC2.ItemDelegate {
        id: fila
        required property var modelData
        required property int index
        readonly property bool esActual: raiz.actual === modelData.nombre
        readonly property string cuenta: modelData.contador !== "" && modelData.contador !== undefined ? String(modelData.contador) : ""
        width: ListView.view.width
        implicitHeight: Diseno.altoFila("amplia")
        padding: Diseno.ajustado
        leftPadding: Diseno.separacion
        rightPadding: Diseno.separacion
        highlighted: esActual
        focusPolicy: Qt.NoFocus                  // el foco es de la lista: una sola parada de tabulador
        onClicked: { raiz.forceActiveFocus(); raiz.elegida(modelData.nombre) }
        Accessible.name: (raiz.numeradas ? "Paso " + (index + 1) + ": " : "") + modelData.texto + (cuenta !== "" ? ", " + cuenta : "")
        Accessible.description: modelData.paraQue || ""
        QQC2.ToolTip.text: modelData.paraQue || ""
        QQC2.ToolTip.visible: hovered && QQC2.ToolTip.text !== ""
        QQC2.ToolTip.delay: Kirigami.Units.toolTipDelay
        background: FondoSeleccion { elegida: fila.esActual; sobre: fila.hovered; pulsada: fila.pressed; foco: fila.esActual && raiz.activeFocus }
        contentItem: RowLayout {
            spacing: Diseno.separacion
            // el número del paso (el Método) o el icono de la etapa (la Coherencia)
            Item {
                implicitWidth: Kirigami.Units.iconSizes.smallMedium
                implicitHeight: implicitWidth
                Rectangle {
                    anchors.fill: parent
                    visible: raiz.numeradas
                    radius: width / 2
                    color: "transparent"
                    border.width: fila.esActual ? Diseno.trazoGrueso : Diseno.trazo
                    border.color: fila.esActual ? Kirigami.Theme.textColor : Diseno.borde
                    QQC2.Label {
                        anchors.centerIn: parent
                        text: fila.index + 1
                        font: Kirigami.Theme.smallFont
                    }
                }
                Kirigami.Icon { anchors.fill: parent; visible: !raiz.numeradas; source: fila.modelData.icono || "" }
            }
            QQC2.Label {
                Layout.fillWidth: true
                text: fila.modelData.texto
                elide: Text.ElideRight
                font.weight: fila.esActual ? Font.DemiBold : Font.Normal
            }
            QQC2.Label {
                visible: fila.cuenta !== ""
                text: fila.cuenta
                font: Kirigami.Theme.smallFont
                color: Kirigami.Theme.disabledTextColor
                horizontalAlignment: Text.AlignRight
            }
        }
    }
}
