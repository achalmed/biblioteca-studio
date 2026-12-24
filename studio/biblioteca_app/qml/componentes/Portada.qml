// Portada — la portada de un libro o, sin ella, su sustituto: un recuadro del tema con el título y el autor (modernización
// del 2026-12-24, decisiones §9.35). Era código repetido en la tarjeta y en la ficha, y el sustituto de la tarjeta se
// pintaba encima de los diálogos (2026-11-17): aquí no sale de su recuadro (`clip`), no levanta su capa y no se pinta
// mientras la tarjeta no esté a la vista. El icono es una máscara del color tenue del tema: se ve en claro y en oscuro.
import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as QQC2
import org.kde.kirigami as Kirigami
import GuiComun.Diseno

Item {
    id: raiz
    property string fuente: ""
    property bool hay: false                     // el libro tiene portada en Calibre
    property string titulo: ""
    property string autores: ""
    property bool conTexto: true                 // falso: solo el icono (la ficha ya dice el título al lado)
    property real proporcion: 1.33               // alto / ancho del sustituto (una portada común)
    property int alineacion: Image.AlignBottom
    property int anchoImagen: 220
    readonly property bool cargada: hay && imagen.status === Image.Ready

    clip: true
    Accessible.role: Accessible.Graphic
    Accessible.name: cargada ? "Portada de " + titulo : "Sin portada: " + titulo

    Rectangle {
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: raiz.alineacion === Image.AlignBottom ? parent.bottom : undefined
        anchors.top: raiz.alineacion === Image.AlignBottom ? undefined : parent.top
        height: Math.min(parent.height, parent.width * raiz.proporcion)
        visible: !raiz.cargada
        radius: Diseno.radio
        color: Diseno.capa(Diseno.alfaPozo)
        border.width: Diseno.trazo
        border.color: Diseno.borde
        ColumnLayout {
            anchors.fill: parent
            anchors.margins: raiz.conTexto ? Kirigami.Units.largeSpacing : Diseno.ajustado
            spacing: Diseno.ajustado
            Item { Layout.fillHeight: !raiz.conTexto }
            Kirigami.Icon {
                source: "x-office-document-symbolic"
                isMask: true
                color: Kirigami.Theme.disabledTextColor
                Layout.alignment: Qt.AlignHCenter
                implicitWidth: Math.min(Kirigami.Units.iconSizes.medium, raiz.width - Diseno.separacion)
                implicitHeight: implicitWidth
            }
            QQC2.Label {
                Layout.fillWidth: true
                visible: raiz.conTexto
                text: raiz.titulo
                wrapMode: Text.WordWrap
                horizontalAlignment: Text.AlignHCenter
                maximumLineCount: 5
                elide: Text.ElideRight
                font.weight: Font.DemiBold
                textFormat: Text.PlainText
            }
            Item { Layout.fillHeight: true }
            QQC2.Label {
                Layout.fillWidth: true
                visible: raiz.conTexto
                text: raiz.autores
                horizontalAlignment: Text.AlignHCenter
                elide: Text.ElideRight
                font: Kirigami.Theme.smallFont
                color: Kirigami.Theme.disabledTextColor
                textFormat: Text.PlainText
            }
        }
    }
    Image {
        id: imagen
        anchors.fill: parent
        source: raiz.hay ? raiz.fuente : ""
        visible: raiz.hay
        asynchronous: true
        cache: true
        fillMode: Image.PreserveAspectFit
        verticalAlignment: raiz.alineacion
        sourceSize.width: raiz.anchoImagen
        smooth: true
    }
}
