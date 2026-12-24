// DialogoAjustesStudio — «Configurar Biblioteca Studio…» (Ctrl+Mayús+,): General (la terminal y el panel inferior).
import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as QQC2
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.formcard as FormCard
import GuiComun

DialogoAjustes {
    id: dialogo
    title: "Configurar Biblioteca Studio"
    readonly property var a: studio.ajustes
    modulos: [{ titulo: "General", icono: "configure", pagina: paginaGeneral }]
    onGuardado: { dialogo.a.guardar(); ventana.mensajes.mostrar("Preferencias guardadas.", "positivo") }

    Component {
        id: paginaGeneral
        ColumnLayout {
            function guardar() { dialogo.a.terminal = terminal.text; dialogo.a.abrirInferior = abrir.checked }
            FormCard.FormHeader { title: "Sistema" }
            FormCard.FormCard {
                FormCard.FormTextFieldDelegate { id: terminal; label: "Terminal"; text: dialogo.a.terminal; placeholderText: "konsole" }
                FormCard.FormCheckDelegate { id: abrir; text: "Abrir el panel inferior al correr una operación"; checked: dialogo.a.abrirInferior }
            }
        }
    }
}
