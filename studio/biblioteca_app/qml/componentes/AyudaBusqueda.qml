// AyudaBusqueda — la sintaxis de la búsqueda del catálogo, en una ventana emergente junto al campo (modernización del
// 2026-12-24, decisiones §9.35). Antes vivía en dos sitios y en los dos se cortaba: como marcador del campo («…falta:,
// -no, | (Ct…») y como un párrafo al pie del panel de filtros. Aquí cada forma es una fila con su ejemplo y lo que
// hace; un clic (o Intro) escribe el ejemplo en la búsqueda. Se abre con su botón o con F1 en el campo, y Esc la cierra.
import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as QQC2
import org.kde.kirigami as Kirigami
import GuiComun.Diseno

QQC2.Popup {
    id: raiz
    signal elegido(string ejemplo)

    readonly property var grupos: [
        { titulo: "Por campo", filas: [
            { ejemplo: "autor:sen", que: "también titulo: serie: editorial: idioma: formato: descripcion: clave:" },
            { ejemplo: "año:1990-2000", que: "un año (año:2010) o un rango" },
            { ejemplo: "etiqueta:\"desarrollo local\"", que: "comillas para varias palabras; etiqueta:=desarrollo, exactamente esa" },
            { ejemplo: "id:9780000000000", que: "un ISBN, un DOI o el número de Calibre" },
            { ejemplo: "estado:leyendo", que: "cómo va su lectura" }] },
        { titulo: "Lo que hay y lo que falta", filas: [
            { ejemplo: "tiene:doi", que: "clave, zotero, ficha, nota, serie, etiquetas, tipo, pdf, epub, lectura…" },
            { ejemplo: "falta:portada", que: "lo mismo, al revés" }] },
        { titulo: "Con medida", filas: [
            { ejemplo: "paginas:>300", que: "más de trescientas páginas" },
            { ejemplo: "estrellas:>=4", que: "con cuatro o cinco estrellas de Calibre" },
            { ejemplo: "leido:50-99", que: "leído entre el 50 y el 99 %" },
            { ejemplo: "añadido:2026-11", que: "añadido ese mes" }] },
        { titulo: "Combinar", filas: [
            { ejemplo: "-etiqueta:tesis", que: "el guion niega" },
            { ejemplo: "autor:sen | autor:nussbaum", que: "cualquiera de los dos" }] }
    ]
    // todo el texto de la ayuda, seguido: lo lee un lector de pantalla y lo comprueban las pruebas
    readonly property string sintaxis: grupos.map(g => g.titulo + ": " + g.filas.map(f => f.ejemplo + " (" + f.que + ")").join("; ")).join(". ")

    padding: Diseno.separacion
    modal: false
    focus: true
    closePolicy: QQC2.Popup.CloseOnEscape | QQC2.Popup.CloseOnPressOutside

    contentItem: ColumnLayout {
        spacing: Diseno.ajustado
        Accessible.role: Accessible.Pane
        Accessible.name: "Cómo se busca en el catálogo"
        Accessible.description: raiz.sintaxis
        Kirigami.Heading { level: 4; text: "Cómo se busca"; Layout.fillWidth: true }
        QQC2.Label {
            Layout.fillWidth: true
            Layout.maximumWidth: Diseno.anchoFormulario
            text: "Sin campo: título, autor y clave. Un clic escribe el ejemplo."
            wrapMode: Text.WordWrap
            font: Kirigami.Theme.smallFont
            color: Kirigami.Theme.disabledTextColor
        }
        Repeater {
            model: raiz.grupos
            delegate: ColumnLayout {
                id: grupo
                required property var modelData
                Layout.fillWidth: true
                spacing: 0
                QQC2.Label {
                    Layout.topMargin: Diseno.ajustado
                    text: grupo.modelData.titulo
                    font.weight: Font.DemiBold
                }
                Repeater {
                    model: grupo.modelData.filas
                    delegate: QQC2.ItemDelegate {
                        id: fila
                        required property var modelData
                        Layout.fillWidth: true
                        Layout.maximumWidth: Diseno.anchoFormulario
                        padding: Diseno.ajustado
                        onClicked: { raiz.elegido(modelData.ejemplo); raiz.close() }
                        Accessible.name: "Buscar " + modelData.ejemplo + ": " + modelData.que
                        contentItem: RowLayout {
                            spacing: Diseno.separacion
                            QQC2.Label {
                                Layout.preferredWidth: Kirigami.Units.gridUnit * 11
                                text: fila.modelData.ejemplo
                                font.family: Kirigami.Theme.fixedWidthFont.family
                                elide: Text.ElideRight
                            }
                            QQC2.Label {
                                Layout.fillWidth: true
                                text: fila.modelData.que
                                font: Kirigami.Theme.smallFont
                                color: Kirigami.Theme.disabledTextColor
                                wrapMode: Text.WordWrap
                            }
                        }
                    }
                }
            }
        }
    }
}
