// TarjetaLibro — un libro en la cuadrícula del catálogo (reingeniería B3–B4): la portada en miniatura (la de Calibre por
// `image://portadas/<id>`; sin portada, un sustituto con el título y el autor en los colores del tema), la barra de
// lectura de KOReader bajo la portada, del color de KOReader (BarraLectura, §9.9), el título, el autor y el año, y las
// marcas de Zotero y de la clave.
// 2026-11-23: la selección múltiple (Ctrl+clic, Mayús+clic): la elegida lleva el anillo y una palomita en la esquina.
// 2026-12-24 (modernización, decisiones §9.35): la portada y su sustituto son `Portada` (no sale de su recuadro ni sube
// de capa: se pintaba sobre los diálogos); la marca de Zotero es `MarcaZotero` (se ve en oscuro); lo que sobra de la celda
// va abajo, no entre la portada y el título; con el teclado, Espacio elige o quita el libro de la selección múltiple, como
// la casilla de la lista, y el foco se ve.
import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as QQC2
import org.kde.kirigami as Kirigami
import GuiComun
import GuiComun.Diseno

QQC2.ItemDelegate {
    id: tarjeta

    required property int index
    required property var model
    property bool actual: false
    property bool marcado: false
    signal elegida(int indice)
    signal abierta(int indice)
    signal marcada(int indice, string modo)    // «alternar» (Ctrl+clic) o «rango» (Mayús+clic)
    TapHandler { acceptedModifiers: Qt.ControlModifier; gesturePolicy: TapHandler.ReleaseWithinBounds; onTapped: tarjeta.marcada(tarjeta.index, "alternar") }
    TapHandler { acceptedModifiers: Qt.ShiftModifier; gesturePolicy: TapHandler.ReleaseWithinBounds; onTapped: tarjeta.marcada(tarjeta.index, "rango") }

    padding: Kirigami.Units.smallSpacing
    bottomPadding: Kirigami.Units.largeSpacing
    highlighted: false                              // la elegida lleva un anillo, no el relleno (decisiones §9.2)
    hoverEnabled: true
    onClicked: elegida(index)
    // la del libro actual lleva un anillo y la marcada, además, un tinte y su palomita (nunca solo el color): la portada
    // es la protagonista y un bloque lleno la taparía (decisiones §9.2). El foco del teclado, el anillo del color de foco.
    background: Rectangle {
        radius: Diseno.radio * 2
        color: tarjeta.marcado ? Qt.alpha(Kirigami.Theme.highlightColor, Diseno.alfaBorde)
             : (tarjeta.hovered ? Diseno.capa(Diseno.alfaSobre) : "transparent")
        border.width: tarjeta.actual || tarjeta.marcado || tarjeta.visualFocus ? Diseno.trazoGrueso : 0
        border.color: tarjeta.visualFocus ? Kirigami.Theme.focusColor : Kirigami.Theme.highlightColor
        Kirigami.Icon {
            visible: tarjeta.marcado
            source: "checkbox"
            anchors.top: parent.top
            anchors.right: parent.right
            anchors.margins: Diseno.ajustado
            implicitWidth: Kirigami.Units.iconSizes.smallMedium
            implicitHeight: implicitWidth
            Accessible.name: "Elegido"
        }
    }
    Keys.onSpacePressed: marcada(index, "alternar")
    onDoubleClicked: abierta(index)
    Accessible.name: model.titulo + ", " + model.autores + (model.año ? ", " + model.año : "")

    contentItem: ColumnLayout {
        spacing: Kirigami.Units.smallSpacing
        Portada {
            Layout.fillWidth: true
            Layout.preferredHeight: width * 1.45
            fuente: tarjeta.model.fuente
            hay: tarjeta.model.portada
            titulo: tarjeta.model.titulo
            autores: tarjeta.model.autores
        }
        Item {                                        // la franja de la barra de lectura: fina y siempre la misma (los títulos, alineados)
            Layout.fillWidth: true
            implicitHeight: barra.implicitHeight
            BarraLectura {                            // la lectura en KOReader, de su color
                id: barra
                anchors.fill: parent
                visible: tarjeta.model.koProgreso >= 0
                fraccion: Math.max(0, tarjeta.model.koProgreso)
                tono: studio.lectura.colores.koreader || ""
                Accessible.name: "Leído en KOReader: " + Math.round(tarjeta.model.koProgreso * 100) + " %"
                QQC2.ToolTip.text: "KOReader: " + Math.round(tarjeta.model.koProgreso * 100) + " %"
                QQC2.ToolTip.visible: zonaLectura.hovered
                HoverHandler { id: zonaLectura }
            }
        }
        FontMetrics { id: metricas; font: Kirigami.Theme.defaultFont }
        QQC2.Label {
            Layout.fillWidth: true
            // siempre el alto de dos líneas: los títulos de una línea ya no bajan la fila de autor y año de su tarjeta
            Layout.preferredHeight: Math.ceil(metricas.lineSpacing * 2)
            verticalAlignment: Text.AlignTop
            text: tarjeta.model.titulo
            wrapMode: Text.WordWrap
            maximumLineCount: 2
            elide: Text.ElideRight
            font.weight: Font.DemiBold
            color: Kirigami.Theme.textColor
        }
        RowLayout {
            Layout.fillWidth: true
            spacing: Kirigami.Units.smallSpacing
            QQC2.Label {
                Layout.fillWidth: true
                text: tarjeta.model.autores + (tarjeta.model.año ? " · " + tarjeta.model.año : "")
                elide: Text.ElideRight
                font: Kirigami.Theme.smallFont
                color: Kirigami.Theme.disabledTextColor
            }
            QQC2.Label {
                visible: (tarjeta.model.estrellas || 0) > 0
                text: (tarjeta.model.estrellas || 0) + " ★"
                font: Kirigami.Theme.smallFont
                color: Kirigami.Theme.disabledTextColor
                Accessible.name: tarjeta.model.estrellas + " de 5 estrellas"
            }
            Kirigami.Icon {
                visible: tarjeta.model.clave !== ""
                source: "tag"
                implicitWidth: Kirigami.Units.iconSizes.small
                implicitHeight: implicitWidth
                Accessible.name: "Con clave para citar"
                QQC2.ToolTip.text: tarjeta.model.clave
                QQC2.ToolTip.visible: zonaClave.hovered
                HoverHandler { id: zonaClave }
            }
            MarcaZotero { enZotero: tarjeta.model.zotero }
        }
        Item { Layout.fillHeight: true }          // lo que sobre de la celda, abajo: no entre la portada y el título
    }
}
