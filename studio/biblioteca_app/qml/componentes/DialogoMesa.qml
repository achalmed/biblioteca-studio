// DialogoMesa — guardar lo elegido en el catálogo como mesa de trabajo propia (Ctrl+Mayús+M, decisiones §9.25): pide el
// título y dice con qué nombre queda. La escribe lib/mesas.py, fuera del repo; no toca Calibre ni Zotero.
import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as QQC2
import org.kde.kirigami as Kirigami

Kirigami.Dialog {
    id: raiz
    readonly property var l: studio.libros
    readonly property int cuantos: Math.max(1, l.nMarcados)
    readonly property string nombre: l.nombreMesa(titulo.text)

    title: cuantos === 1 ? "Guardar 1 libro como mesa" : "Guardar " + cuantos + " libros como mesa"
    padding: Kirigami.Units.largeSpacing * 2
    preferredWidth: Kirigami.Units.gridUnit * 24
    standardButtons: Kirigami.Dialog.Cancel
    showCloseButton: false
    customFooterActions: [
        Kirigami.Action {
            text: "Guardar"
            icon.name: "document-save"
            enabled: raiz.nombre !== ""
            onTriggered: raiz.guardar()
        }
    ]
    function abrir() { titulo.text = ""; open() }
    function guardar() { if (nombre !== "" && l.guardarMesa(titulo.text)) close() }
    onOpened: titulo.forceActiveFocus()

    ColumnLayout {
        spacing: Kirigami.Units.smallSpacing
        QQC2.TextField {
            id: titulo
            objectName: "tituloMesa"
            Layout.fillWidth: true
            placeholderText: "Título de la mesa"
            Accessible.name: "Título de la mesa"
            onAccepted: raiz.guardar()
        }
        QQC2.Label {
            Layout.fillWidth: true
            visible: raiz.nombre !== ""
            text: raiz.nombre + ".yml"
            font: Kirigami.Theme.smallFont
            color: Kirigami.Theme.disabledTextColor
            elide: Text.ElideMiddle
        }
    }
}
