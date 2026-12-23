// TarjetaSubrayado — un subrayado de la base de lectura: la raya del color de la herramienta donde nació, el punto con el
// color que le dio, el texto, la nota y su lugar; al pasar el ratón, copiarlo como cita. `conLibro`: encima, el título de su
// libro, que lleva a él (la búsqueda en los subrayados de toda la biblioteca, §9.32). Salió de Lectura.qml el 2026-12-23.
import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as QQC2
import org.kde.kirigami as Kirigami
import GuiComun

Tarjeta {
    id: tarjeta
    property var subrayado: ({})
    property bool conLibro: false
    signal libroPulsado(int id)
    HoverHandler { id: sobreSubrayado }
    RowLayout {
        Layout.fillWidth: true
        spacing: Kirigami.Units.largeSpacing
        Rectangle {                    // la raya: el color de la herramienta donde nació (§9.9)
            Layout.fillHeight: true
            implicitWidth: 3
            radius: 1.5
            color: tarjeta.subrayado.colorOrigen || Kirigami.Theme.disabledTextColor
            Accessible.name: "De " + tarjeta.subrayado.origen
        }
        Rectangle {                    // el color que le dio su herramienta, como un punto
            Layout.alignment: Qt.AlignTop
            Layout.topMargin: Kirigami.Units.smallSpacing
            implicitWidth: Kirigami.Units.smallSpacing * 2
            implicitHeight: implicitWidth
            radius: width / 2
            color: tarjeta.subrayado.color || Kirigami.Theme.disabledTextColor
        }
        ColumnLayout {
            Layout.fillWidth: true
            spacing: Kirigami.Units.smallSpacing
            Kirigami.LinkButton {
                visible: tarjeta.conLibro
                Layout.fillWidth: true
                horizontalAlignment: Text.AlignLeft
                elide: Text.ElideRight
                text: tarjeta.subrayado.titulo || ""
                enabled: (tarjeta.subrayado.id ?? -1) >= 0
                onClicked: tarjeta.libroPulsado(tarjeta.subrayado.id)
            }
            QQC2.Label {
                Layout.fillWidth: true
                visible: tarjeta.subrayado.texto !== ""
                text: "“" + tarjeta.subrayado.texto + "”"
                wrapMode: Text.WordWrap
                textFormat: Text.PlainText
            }
            QQC2.Label {
                Layout.fillWidth: true
                visible: tarjeta.subrayado.nota !== ""
                text: tarjeta.subrayado.nota
                wrapMode: Text.WordWrap
                textFormat: Text.PlainText
                font.italic: true
                color: Kirigami.Theme.disabledTextColor
            }
            QQC2.Label {
                Layout.fillWidth: true
                text: tarjeta.subrayado.detalle
                font: Kirigami.Theme.smallFont
                color: Kirigami.Theme.disabledTextColor
                wrapMode: Text.WordWrap
            }
        }
        // copiar, discreto: solo el icono, en su pozo, al pasar el ratón por el subrayado
        GrupoOpciones {
            Layout.alignment: Qt.AlignTop
            opacity: sobreSubrayado.hovered ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: Kirigami.Units.shortDuration } }
            OpcionColor {
                text: "Copiar el subrayado"
                icon.name: "edit-copy"
                display: QQC2.AbstractButton.IconOnly
                descripcion: "Copiar: " + tarjeta.subrayado.cita
                onClicked: studio.lectura.copiar(tarjeta.subrayado.cita)
            }
        }
    }
}
