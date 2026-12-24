// DialogoTextoLibros — buscar en el texto completo de los libros (Ctrl+Mayús+T, decisiones §9.33): a la izquierda, los libros que lo
// dicen, del más al menos cercano; a la derecha, las hojas del elegido con las palabras alrededor. Un clic en una hoja abre el
// libro ahí, en Ñawinchay, con el pasaje seleccionado. Abajo, el índice: cuántos libros están leídos, leer los que faltan y
// pararlo. Todo lo hace studio.texto (lib/texto.py): de la biblioteca solo se lee.
import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as QQC2
import org.kde.kirigami as Kirigami
import GuiComun

Kirigami.Dialog {
    id: raiz
    readonly property var t: studio.texto

    title: "Buscar en el texto de los libros"
    padding: Kirigami.Units.largeSpacing * 2
    preferredWidth: Math.min(Kirigami.Units.gridUnit * 60, QQC2.ApplicationWindow.window ? QQC2.ApplicationWindow.window.width * 0.9 : 1000)
    standardButtons: Kirigami.Dialog.Close
    showCloseButton: false

    function abrir(que) {
        t.preparar()
        if (que) campo.text = que
        open()
    }
    onOpened: { campo.forceActiveFocus(); campo.selectAll() }

    ColumnLayout {
        spacing: Kirigami.Units.largeSpacing
        Kirigami.SearchField {
            id: campo
            objectName: "campoTexto"
            Layout.fillWidth: true
            placeholderText: "Buscar en el texto"
            Accessible.name: "Buscar en el texto de los libros"
            QQC2.ToolTip.text: "Palabras de la misma página · \"frase exacta\" · -sin · una | otra · econom*"
            QQC2.ToolTip.visible: hovered && text === ""
            QQC2.ToolTip.delay: Kirigami.Units.toolTipDelay
            onTextChanged: espera.restart()
            onAccepted: { espera.stop(); raiz.t.buscar(text) }
            Timer { id: espera; interval: 350; onTriggered: raiz.t.buscar(campo.text) }
        }
        RowLayout {
            Layout.fillWidth: true
            Layout.preferredHeight: Kirigami.Units.gridUnit * 24
            spacing: Kirigami.Units.largeSpacing
            QQC2.ScrollView {
                Layout.fillHeight: true
                Layout.preferredWidth: Kirigami.Units.gridUnit * 20
                visible: lista.count > 0
                ListView {
                    id: lista
                    objectName: "librosTexto"
                    clip: true
                    model: raiz.t.resultados
                    delegate: QQC2.ItemDelegate {
                        id: libro
                        required property var modelData
                        width: ListView.view.width
                        highlighted: modelData.id === raiz.t.abierto
                        readonly property color tinta: highlighted ? Kirigami.Theme.highlightedTextColor : Kirigami.Theme.textColor
                        onClicked: raiz.t.ver(modelData.id)
                        Accessible.name: modelData.titulo + ", " + modelData.n + " páginas"
                        contentItem: RowLayout {
                            spacing: Kirigami.Units.smallSpacing
                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 0
                                QQC2.Label { Layout.fillWidth: true; text: libro.modelData.titulo; color: libro.tinta; elide: Text.ElideRight; textFormat: Text.PlainText }
                                QQC2.Label { Layout.fillWidth: true; text: libro.modelData.autores; color: libro.tinta; elide: Text.ElideRight; font: Kirigami.Theme.smallFont; opacity: 0.7; textFormat: Text.PlainText }
                            }
                            QQC2.Label { text: libro.modelData.n; color: libro.tinta; font.features: { "tnum": 1 }; opacity: 0.7 }
                        }
                    }
                }
            }
            Item {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Kirigami.PlaceholderMessage {
                    anchors.centerIn: parent
                    width: parent.width - Kirigami.Units.gridUnit * 4
                    visible: lista.count === 0 && !raiz.t.buscando
                    icon.name: raiz.t.estado.hay ? "search" : "documentation"
                    text: raiz.t.resumen !== "" ? raiz.t.resumen : raiz.t.estado.hay ? "Busca en el texto de los libros" : "Los libros todavía no se han leído"
                    explanation: raiz.t.estado.hay ? (raiz.t.resumen !== "" && raiz.t.estado.faltan > 0 ? "Quedan " + raiz.t.estado.faltan + " libros por leer." : "")
                                 : "La primera lectura puede durar una hora."
                }
                QQC2.BusyIndicator { anchors.centerIn: parent; running: raiz.t.buscando || raiz.t.cargando; visible: running }
                QQC2.ScrollView {
                    anchors.fill: parent
                    visible: lista.count > 0
                    ListView {
                        objectName: "hojasTexto"
                        clip: true
                        spacing: Kirigami.Units.smallSpacing
                        model: raiz.t.fragmentos
                        delegate: QQC2.ItemDelegate {
                            id: trozo
                            required property var modelData
                            width: ListView.view.width
                            onClicked: raiz.t.abrir(raiz.t.abierto, modelData.pagina, modelData.hallado)
                            Accessible.name: "Abrir en la " + modelData.lugar
                            QQC2.ToolTip.text: "Abrir el libro en la " + modelData.lugar
                            QQC2.ToolTip.visible: hovered
                            QQC2.ToolTip.delay: Kirigami.Units.toolTipDelay
                            contentItem: ColumnLayout {
                                spacing: 0
                                QQC2.Label { text: trozo.modelData.lugar.charAt(0).toUpperCase() + trozo.modelData.lugar.slice(1); font: Kirigami.Theme.smallFont; opacity: 0.7 }
                                QQC2.Label { Layout.fillWidth: true; text: trozo.modelData.html; textFormat: Text.StyledText; wrapMode: Text.WordWrap }
                            }
                        }
                    }
                }
            }
        }
        RowLayout {
            Layout.fillWidth: true
            spacing: Kirigami.Units.largeSpacing
            QQC2.Label {
                Layout.fillWidth: true
                text: raiz.t.resumen !== "" && lista.count > 0 ? raiz.t.resumen : raiz.t.estado.texto
                font: Kirigami.Theme.smallFont
                color: Kirigami.Theme.disabledTextColor
                wrapMode: Text.WordWrap
            }
            QQC2.Button {
                visible: raiz.t.abierto !== "" && lista.count > 0
                text: "Ver en el catálogo"
                icon.name: "folder-library"
                onClicked: { studio.espacio.fijarArea("catalogo"); studio.libros.irA(raiz.t.abierto); raiz.close() }
            }
        }
        RowLayout {
            Layout.fillWidth: true
            visible: raiz.t.indexando || raiz.t.estado.faltan > 0
            spacing: Kirigami.Units.largeSpacing
            QQC2.Label { text: raiz.t.indexando ? raiz.t.avance : raiz.t.estado.faltan + " libros por leer"; font: Kirigami.Theme.smallFont }
            QQC2.ProgressBar { Layout.fillWidth: true; visible: raiz.t.indexando; value: raiz.t.fraccion; indeterminate: value === 0 }
            Item { Layout.fillWidth: true; visible: !raiz.t.indexando }
            QQC2.Button {
                text: raiz.t.indexando ? "Parar" : raiz.t.estado.hay ? "Leer los que faltan" : "Leer los libros"
                icon.name: raiz.t.indexando ? "process-stop" : "system-run"
                onClicked: raiz.t.indexando ? raiz.t.parar() : raiz.t.indexar()
            }
        }
    }
}
