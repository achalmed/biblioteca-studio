// DialogoBibliografia — la bibliografía de los libros elegidos o de todo lo visible (Ctrl+Mayús+B, decisiones §9.32):
// el formato, lo que saldría tal cual, y copiarlo o guardarlo. Solo lee el catálogo (studio.libros.bibliografia); un libro
// sin clave para citar queda fuera de BibTeX y se dice cuál es. El «Catálogo ilustrado» (EPUB, §9.33) enseña sus capítulos:
// los grupos en que está agrupado el catálogo (o las colecciones).
import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as QQC2
import org.kde.kirigami as Kirigami
import GuiComun

Kirigami.Dialog {
    id: raiz
    readonly property var l: studio.libros
    property string formato: "bibtex"
    property string alcance: "elegidos"
    property var vista: ({})
    readonly property var infoFormato: l.formatosBibliografia.find(f => f.clave === formato) || {}

    title: formato === "epub" ? "Exportar el catálogo" : "Exportar la bibliografía"
    padding: Kirigami.Units.largeSpacing * 2
    preferredWidth: Kirigami.Units.gridUnit * 44
    standardButtons: Kirigami.Dialog.Cancel
    showCloseButton: false              // Cancelar ya está al pie
    customFooterActions: [
        Kirigami.Action { text: "Copiar"; icon.name: "edit-copy"; enabled: (raiz.vista.n || 0) > 0; visible: raiz.formato !== "epub"; onTriggered: { raiz.l.copiarBibliografia(raiz.formato, raiz.alcance); raiz.close() } },
        Kirigami.Action { text: "Guardar…"; icon.name: "document-save-as"; enabled: (raiz.vista.n || 0) > 0; onTriggered: guardar.abrir(raiz.l.carpetaGuardar, (raiz.formato === "epub" ? "catalogo." : "bibliografia.") + raiz.infoFormato.extension) }
    ]

    function abrir() {
        alcance = l.nMarcados > 0 || l.hayActual ? "elegidos" : "visibles"
        leer()
        open()
    }
    function leer() { vista = l.bibliografia(formato, alcance) }
    onFormatoChanged: if (visible) leer()
    onAlcanceChanged: if (visible) leer()

    GuardarComo {
        id: guardar
        titulo: raiz.formato === "epub" ? "Guardar el catálogo" : "Guardar la bibliografía"
        sufijo: raiz.infoFormato.extension || ""
        filtros: [(raiz.infoFormato.titulo || "") + " (*." + (raiz.infoFormato.extension || "txt") + ")"]
        conTodos: true
        onElegido: ruta => { raiz.l.guardarBibliografia(raiz.formato, raiz.alcance, ruta); raiz.close() }
    }

    ColumnLayout {
        spacing: Kirigami.Units.largeSpacing
        SelectorSegmentado {
            titulo: "Qué libros"
            opciones: [{ clave: "elegidos", texto: raiz.l.nMarcados > 0 ? "Los elegidos" : "El de la ficha", contador: raiz.l.nMarcados || "",
                         visible: raiz.l.nMarcados > 0 || raiz.l.hayActual },
                       { clave: "visibles", texto: "Todo lo visible", contador: raiz.l.visibles }]
            actual: raiz.alcance
            onElegida: clave => raiz.alcance = clave
        }
        RowLayout {
            Layout.fillWidth: true
            spacing: Kirigami.Units.smallSpacing
            QQC2.Label { text: "Formato:" }
            QQC2.ComboBox {
                Layout.fillWidth: true
                model: raiz.l.formatosBibliografia
                textRole: "titulo"
                currentIndex: raiz.l.formatosBibliografia.findIndex(f => f.clave === raiz.formato)
                onActivated: i => raiz.formato = raiz.l.formatosBibliografia[i].clave
                Accessible.name: "Formato de la bibliografía"
            }
        }
        QQC2.ScrollView {
            Layout.fillWidth: true
            Layout.preferredHeight: Kirigami.Units.gridUnit * 16
            QQC2.TextArea {
                readOnly: true
                text: raiz.vista.muestra || ""
                textFormat: TextEdit.PlainText
                font: Kirigami.Theme.fixedWidthFont
                wrapMode: TextEdit.Wrap
                Accessible.name: "Vista previa de la bibliografía"
            }
        }
        QQC2.Label {
            Layout.fillWidth: true
            text: (raiz.vista.n || 0) + ((raiz.vista.n || 0) === 1 ? " libro" : " libros") + (raiz.vista.cortada ? " · se muestra solo el principio" : "")
            font: Kirigami.Theme.smallFont
            color: Kirigami.Theme.disabledTextColor
        }
        Kirigami.InlineMessage {
            Layout.fillWidth: true
            visible: (raiz.vista.aviso || "") !== ""
            type: Kirigami.MessageType.Warning
            text: raiz.vista.aviso || ""
        }
    }
}
