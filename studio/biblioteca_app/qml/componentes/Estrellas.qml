// Estrellas.qml — las estrellas de un libro, las mismas de Calibre (decisiones §9.39). Tocar una la pone; tocar la última, la quita.
import QtQuick
import QtQuick.Controls as QQC2
import org.kde.kirigami as Kirigami
import GuiComun.Diseno

Row {
    id: raiz
    property int valor: 0
    property string libro: ""
    signal poner(int cuantas)

    Accessible.role: Accessible.Grouping
    Accessible.name: "Estrellas: " + valor + " de 5"
    Repeater {
        model: 5
        delegate: QQC2.AbstractButton {
            id: estrella
            required property int index
            readonly property bool puesta: index < raiz.valor
            padding: Math.round(Kirigami.Units.smallSpacing / 2)
            hoverEnabled: true
            onClicked: raiz.poner(index + 1 === raiz.valor ? 0 : index + 1)
            Accessible.name: (index + 1 === raiz.valor ? "Quitar las estrellas" : "Poner " + (index + 1) + (index ? " estrellas" : " estrella")) + (raiz.libro ? " a " + raiz.libro : "")
            QQC2.ToolTip.text: index + 1 === raiz.valor ? "Quitar las estrellas" : (index + 1) + (index ? " estrellas" : " estrella")
            QQC2.ToolTip.visible: hovered
            QQC2.ToolTip.delay: Kirigami.Units.toolTipDelay
            background: Rectangle {
                radius: Kirigami.Units.cornerRadius
                color: "transparent"
                border.width: estrella.visualFocus ? 1 : 0
                border.color: Kirigami.Theme.focusColor
            }
            contentItem: QQC2.Label {                       // el signo, no el icono del tema: Breeze lo dibuja como un círculo azul
                text: estrella.puesta ? "★" : "☆"
                color: estrella.puesta ? Kirigami.Theme.neutralTextColor : Kirigami.Theme.textColor
                opacity: estrella.puesta ? 1 : 0.7
                font.pointSize: Diseno.puntosTitular
                horizontalAlignment: Text.AlignHCenter
                Accessible.ignored: true
            }
        }
    }
}
