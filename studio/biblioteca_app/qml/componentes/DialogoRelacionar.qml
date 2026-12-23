// DialogoRelacionar — unir el libro de la ficha con otros (Ctrl+Mayús+L, decisiones §9.33), con un porqué opcional. Sin nada
// escrito propone los elegidos en el catálogo o los parecidos; escribiendo, busca con la gramática del catálogo. La relación es
// del autor (lib/relaciones.py): no toca Calibre ni Zotero.
import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as QQC2
import org.kde.kirigami as Kirigami
import GuiComun

Kirigami.Dialog {
    id: raiz
    readonly property var l: studio.libros
    property var elegidos: []
    property var candidatos: []

    title: "Relacionar con otros libros"
    padding: Kirigami.Units.largeSpacing * 2
    preferredWidth: Kirigami.Units.gridUnit * 36
    standardButtons: Kirigami.Dialog.Cancel
    showCloseButton: false
    customFooterActions: [
        Kirigami.Action {
            text: raiz.elegidos.length > 1 ? "Relacionar los " + raiz.elegidos.length : "Relacionar"
            icon.name: "link"
            enabled: raiz.elegidos.length > 0
            onTriggered: { raiz.l.relacionar(raiz.elegidos, porque.text); raiz.close() }
        }
    ]
    function abrir() {
        elegidos = []; campo.text = ""; porque.text = ""
        candidatos = l.candidatos("")
        if (l.nMarcados > 1) elegidos = candidatos.map(c => c.id)      // se eligieron en el catálogo para esto
        open()
    }
    onOpened: campo.forceActiveFocus()
    function alternar(id) { elegidos = elegidos.includes(id) ? elegidos.filter(x => x !== id) : [...elegidos, id] }

    ColumnLayout {
        spacing: Kirigami.Units.largeSpacing
        QQC2.Label { Layout.fillWidth: true; text: raiz.l.titulo; font.weight: Font.DemiBold; wrapMode: Text.WordWrap; textFormat: Text.PlainText }
        Kirigami.SearchField {
            id: campo
            objectName: "campoRelacionar"
            Layout.fillWidth: true
            placeholderText: "Buscar otro libro: título, autor:, año:…"
            Accessible.name: "Buscar el libro con que relacionar"
            onTextChanged: raiz.candidatos = raiz.l.candidatos(text)
        }
        QQC2.ScrollView {
            Layout.fillWidth: true
            Layout.preferredHeight: Kirigami.Units.gridUnit * 14
            ListView {
                clip: true
                model: raiz.candidatos
                delegate: QQC2.CheckDelegate {
                    id: opcion
                    required property var modelData
                    width: ListView.view.width
                    checked: raiz.elegidos.includes(modelData.id)
                    onToggled: { raiz.alternar(modelData.id); checked = Qt.binding(() => raiz.elegidos.includes(modelData.id)) }
                    text: modelData.titulo
                    Accessible.name: modelData.titulo + ", " + modelData.autores
                    contentItem: ColumnLayout {
                        spacing: 0
                        QQC2.Label { Layout.fillWidth: true; text: opcion.modelData.titulo; elide: Text.ElideRight; textFormat: Text.PlainText }
                        QQC2.Label { Layout.fillWidth: true; text: opcion.modelData.autores; elide: Text.ElideRight; font: Kirigami.Theme.smallFont; color: Kirigami.Theme.disabledTextColor; textFormat: Text.PlainText }
                    }
                }
            }
        }
        QQC2.TextField {
            id: porque
            Layout.fillWidth: true
            placeholderText: "Por qué (opcional): la edición anterior, le responde…"
            Accessible.name: "Por qué se relacionan"
        }
    }
}
