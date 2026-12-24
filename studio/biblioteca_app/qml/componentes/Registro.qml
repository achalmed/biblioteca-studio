// Registro — la salida íntegra de la última aplicación (--aplicar) de la operación elegida, con su fecha y su orden.
import QtQuick
import GuiComun

VistaTexto {
    readonly property var o: studio.operaciones
    texto: o.registro
    definicion: "Bash"
    mensajeVacio: !o.hayOperacion ? "Sin operaciones" : (o.escribe ? "Sin registro todavía" : "Sin modo «aplicar»")
    iconoVacio: "dialog-ok-apply"
    nombreAccesible: "Registro de " + o.titulo
}
