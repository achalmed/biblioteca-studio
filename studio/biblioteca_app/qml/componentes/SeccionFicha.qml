// SeccionFicha — una sección de la ficha editorial (modernización del 2026-12-24, decisiones §9.35): su contenido en
// columna, con el margen de la página y su propio desplazamiento. La ficha era una sola columna larga; ahora cada sección
// cabe casi siempre sin desplazarse y la cabecera del libro queda fija arriba.
import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as QQC2
import org.kde.kirigami as Kirigami
import GuiComun.Diseno

QQC2.ScrollView {
    id: raiz
    property string titulo: ""
    default property alias contenido: columna.data
    readonly property Flickable flick: contentItem

    contentWidth: availableWidth
    contentHeight: columna.implicitHeight + Diseno.margenPagina * 2
    QQC2.ScrollBar.horizontal.policy: QQC2.ScrollBar.AlwaysOff
    Accessible.role: Accessible.Pane
    Accessible.name: titulo

    ColumnLayout {
        id: columna
        x: Diseno.margenPagina
        y: Diseno.margenPagina
        width: raiz.availableWidth - Diseno.margenPagina * 2
        spacing: Diseno.separacion
    }
}
