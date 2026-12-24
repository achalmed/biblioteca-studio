// MarcaZotero — si el libro está enlazado con Zotero: una palomita del color positivo o, sin él, una interrogación en un
// círculo tenue (modernización del 2026-12-24, decisiones §9.35). La interrogación era el icono `dialog-question-symbolic`
// del tema y en un esquema oscuro no se pintaba (ni como máscara): ahora la dibuja el propio componente con la letra y
// el color tenue del tema, así que se ve con cualquier tema de iconos. El estado va también en el nombre accesible y en
// la ayuda emergente (R16: nunca solo el color).
import QtQuick
import QtQuick.Controls as QQC2
import org.kde.kirigami as Kirigami
import GuiComun.Diseno

Item {
    id: raiz
    property bool enZotero: false
    implicitWidth: Kirigami.Units.iconSizes.small
    implicitHeight: implicitWidth
    Accessible.role: Accessible.Indicator
    Accessible.name: enZotero ? "En Zotero" : "Sin Zotero"

    Kirigami.Icon {
        anchors.fill: parent
        visible: raiz.enZotero
        source: "checkmark"
        isMask: true
        color: Kirigami.Theme.positiveTextColor
    }
    Rectangle {
        anchors.fill: parent
        visible: !raiz.enZotero
        radius: width / 2
        color: "transparent"
        border.width: Diseno.trazo
        border.color: Kirigami.Theme.disabledTextColor
        QQC2.Label {
            anchors.centerIn: parent
            text: "?"
            font: Kirigami.Theme.smallFont
            color: Kirigami.Theme.disabledTextColor
        }
    }
    QQC2.ToolTip.text: enZotero ? "Enlazado con Zotero" : "Sin Zotero: no se puede citar todavía"
    QQC2.ToolTip.visible: zona.hovered
    QQC2.ToolTip.delay: Kirigami.Units.toolTipDelay
    HoverHandler { id: zona }
}
