// GrafoConceptos — el lienzo del mapa de conceptos (§9.21, pedido del autor: «lo quería interactivo e intuitivo»).
// Los nodos se colocan solos con una simulación de fuerzas (se repelen, las relaciones tiran como resortes, el centro
// atrae) que se enfría sola y se recalienta cuando algo cambia. Se puede arrastrar un nodo (queda fijo mientras se
// sujeta), mover el lienzo con el fondo, acercar con la rueda hacia donde apunta el ratón, y al pasar por encima el
// nodo y sus vecinos se encienden mientras el resto se apaga. Doble clic: vuelve a encuadrar todo.
// Solo pinta lo que recibe (`conceptos`, `relaciones`, `elegido`) y avisa con `elegir`: no lee nada por su cuenta.
// Con el teclado (modernización del 2026-12-24, §9.35; antes solo respondía al ratón): Tab le da el foco; ← y → (o ↑ y ↓)
// eligen el concepto anterior o el siguiente; + y − acercan y alejan; 0 vuelve a encuadrar; Ctrl+flechas mueven el lienzo.
import QtQuick
import QtQuick.Controls as QQC2
import org.kde.kirigami as Kirigami

Item {
    id: raiz
    property var conceptos: []
    property var relaciones: []
    property string elegido: ""
    property var nombresTipo: ({})
    property bool conTemas: false            // los nodos con `tema: true` se pintan del segundo color
    signal elegir(string termino)

    readonly property bool hay: conceptos.length > 0
    property real escala: 1
    property real panX: 0
    property real panY: 0
    property string encima: ""
    property int sujeto: -1

    activeFocusOnTab: true
    Accessible.role: Accessible.Graphic
    Accessible.name: "Mapa de conceptos" + (elegido !== "" ? ": " + elegido : "")
    Accessible.description: conceptos.length + " conceptos y " + relaciones.length + " relaciones. Flechas: otro concepto; "
                            + "más y menos: acercar y alejar; cero: encuadrar; Control y flechas: mover el lienzo."

    function elegirVecino(paso) {
        const n = motor.nodos
        if (!n.length) return
        const i = n.findIndex(p => p.termino === raiz.elegido)
        raiz.elegir(n[i < 0 ? 0 : (i + paso + n.length) % n.length].termino)
    }
    function acercar(factor) {                   // hacia el centro de la vista
        const nueva = Math.max(0.2, Math.min(3.5, raiz.escala * factor))
        const m = motor.enMundo(width / 2, height / 2)
        raiz.escala = nueva
        raiz.panX = width / 2 - m.x * nueva
        raiz.panY = height / 2 - m.y * nueva
        lienzo.requestPaint()
    }
    function mover(dx, dy) { raiz.panX += dx; raiz.panY += dy; lienzo.requestPaint() }
    Keys.onPressed: ev => {
        const paso = Kirigami.Units.gridUnit * 2
        const conCtrl = ev.modifiers & Qt.ControlModifier
        ev.accepted = true
        switch (ev.key) {
        case Qt.Key_Left: case Qt.Key_Up: conCtrl ? mover(ev.key === Qt.Key_Left ? paso : 0, ev.key === Qt.Key_Up ? paso : 0) : elegirVecino(-1); break
        case Qt.Key_Right: case Qt.Key_Down: conCtrl ? mover(ev.key === Qt.Key_Right ? -paso : 0, ev.key === Qt.Key_Down ? -paso : 0) : elegirVecino(1); break
        case Qt.Key_Plus: case Qt.Key_Equal: acercar(1.12); break
        case Qt.Key_Minus: acercar(1 / 1.12); break
        case Qt.Key_0: motor.encuadrar(); lienzo.requestPaint(); break
        default: ev.accepted = false
        }
    }

    onConceptosChanged: motor.sembrar()
    onWidthChanged: motor.encuadrar()
    onHeightChanged: motor.encuadrar()

    // ---------------------------------------------------------------- el motor
    QtObject {
        id: motor
        property var nodos: []
        property var aristas: []
        property real calor: 0

        function sembrar() {
            const n = raiz.conceptos.length
            const anchoFicticio = Math.max(raiz.width, 200), altoFicticio = Math.max(raiz.height, 200)
            const maxVeces = Math.max(1, ...raiz.conceptos.map(c => c.veces || 1))
            const indice = {}
            nodos = raiz.conceptos.map((c, i) => {
                indice[c.termino.toLowerCase()] = i
                const ang = -Math.PI / 2 + 2 * Math.PI * i / Math.max(1, n)   // un círculo de partida, y la física hace el resto
                const r = Math.min(anchoFicticio, altoFicticio) / 3.2
                return {
                    termino: c.termino, tema: !!c.tema, veces: c.veces || 1,
                    // con el buscador puesto (§9.22), lo que casa va al frente y el vecindario queda de contexto
                    casa: c.casa === undefined ? true : !!c.casa,
                    x: anchoFicticio / 2 + r * Math.cos(ang), y: altoFicticio / 2 + r * Math.sin(ang),
                    vx: 0, vy: 0, fijo: false,
                    radio: Kirigami.Units.smallSpacing * (2.2 + 2.4 * Math.sqrt((c.veces || 1) / maxVeces))
                }
            })
            aristas = []
            for (const rel of raiz.relaciones) {
                const a = indice[(rel.de || "").toLowerCase()], b = indice[(rel.a || "").toLowerCase()]
                if (a !== undefined && b !== undefined && a !== b) aristas.push({ a: a, b: b, tipo: rel.tipo })
            }
            // se asienta en frío antes del primer dibujo: quien abre el área ve el mapa hecho, no el baile
            calor = 1
            for (let k = 0; k < 160 && calor > 0; k++) paso(true)
            calor = 0
            encuadrar()
        }

        function vecinos(termino) {
            const fuera = {}
            if (!termino) return fuera
            const t = termino.toLowerCase()
            for (const e of aristas) {
                const na = nodos[e.a], nb = nodos[e.b]
                if (na.termino.toLowerCase() === t) fuera[nb.termino.toLowerCase()] = true
                if (nb.termino.toLowerCase() === t) fuera[na.termino.toLowerCase()] = true
            }
            return fuera
        }

        // un paso de la simulación: repulsión entre todos, resortes en las relaciones, el centro que recoge
        function paso(enFrio) {
            const n = nodos.length
            if (!n) { reloj.stop(); return }
            const cx = raiz.width / 2, cy = raiz.height / 2
            const repulsion = 13000, largo = Kirigami.Units.gridUnit * 9, rigidez = 0.016, gravedad = 0.011
            for (let i = 0; i < n; i++) {
                const p = nodos[i]
                let fx = (cx - p.x) * gravedad, fy = (cy - p.y) * gravedad
                for (let j = 0; j < n; j++) {
                    if (i === j) continue
                    const q = nodos[j]
                    let dx = p.x - q.x, dy = p.y - q.y
                    let d2 = dx * dx + dy * dy
                    if (d2 < 1) { dx = (Math.random() - 0.5); dy = (Math.random() - 0.5); d2 = 1 }   // dos encima: se separan
                    const f = repulsion / d2
                    const d = Math.sqrt(d2)
                    fx += dx / d * f; fy += dy / d * f
                }
                p.fx = fx; p.fy = fy
            }
            for (const e of aristas) {
                const a = nodos[e.a], b = nodos[e.b]
                const dx = b.x - a.x, dy = b.y - a.y
                const d = Math.max(1, Math.hypot(dx, dy))
                const f = (d - largo) * rigidez
                a.fx += dx / d * f; a.fy += dy / d * f
                b.fx -= dx / d * f; b.fy -= dy / d * f
            }
            let movimiento = 0
            for (const p of nodos) {
                if (p.fijo) { p.vx = p.vy = 0; continue }
                p.vx = (p.vx + p.fx) * 0.82 * calor
                p.vy = (p.vy + p.fy) * 0.82 * calor
                p.x += p.vx; p.y += p.vy
                movimiento += Math.abs(p.vx) + Math.abs(p.vy)
            }
            calor = Math.max(0, calor - 0.006)
            if (enFrio) return                      // asentando: ni se pinta ni se apaga el reloj
            lienzo.requestPaint()
            if (calor <= 0 || movimiento < 0.4) {   // quieto: se vuelve a encuadrar, que para eso se movió
                calor = 0
                reloj.stop()
                encuadrar()
            }
        }

        function recalentar(cuanto) {
            calor = Math.max(calor, cuanto === undefined ? 0.55 : cuanto)
            reloj.start()
        }

        // encaja todos los nodos en el lienzo, con margen para los rótulos
        function encuadrar() {
            if (!nodos.length || raiz.width <= 0) return
            let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity
            for (const p of nodos) {
                x0 = Math.min(x0, p.x); x1 = Math.max(x1, p.x)
                y0 = Math.min(y0, p.y); y1 = Math.max(y1, p.y)
            }
            const margen = Kirigami.Units.gridUnit * 3
            const ancho = Math.max(1, x1 - x0), alto = Math.max(1, y1 - y0)
            raiz.escala = Math.max(0.25, Math.min(3.0, Math.min((raiz.width - margen * 2) / ancho,
                                                                (raiz.height - margen * 2) / alto)))
            raiz.panX = raiz.width / 2 - ((x0 + x1) / 2) * raiz.escala
            raiz.panY = raiz.height / 2 - ((y0 + y1) / 2) * raiz.escala
            lienzo.requestPaint()
        }

        function enPantalla(p) { return { x: p.x * raiz.escala + raiz.panX, y: p.y * raiz.escala + raiz.panY } }
        function enMundo(x, y) { return { x: (x - raiz.panX) / raiz.escala, y: (y - raiz.panY) / raiz.escala } }

        function enQueNodo(x, y) {
            const m = enMundo(x, y)
            for (let i = nodos.length - 1; i >= 0; i--) {
                const p = nodos[i]
                if (Math.hypot(p.x - m.x, p.y - m.y) <= p.radio + Kirigami.Units.smallSpacing * 2) return i
            }
            return -1
        }
    }

    Timer { id: reloj; interval: 16; repeat: true; onTriggered: motor.paso() }

    // ---------------------------------------------------------------- el lienzo
    Canvas {
        id: lienzo
        anchors.fill: parent
        Connections { target: Kirigami.Theme; function onTextColorChanged() { lienzo.requestPaint() } }

        onPaint: {
            const ctx = getContext("2d")
            ctx.reset()
            if (!raiz.hay || !motor.nodos.length) return
            const texto = Kirigami.Theme.textColor, tenue = Kirigami.Theme.disabledTextColor
            const acento = Kirigami.Theme.highlightColor, segundo = Kirigami.Theme.positiveTextColor
            // se apaga el resto solo mientras el ratón señala un nodo; lo elegido se marca, pero no apaga a nadie
            const foco = raiz.encima
            const cerca = motor.vecinos(foco)
            const apagar = foco !== ""
            const elegido = (raiz.elegido || "").toLowerCase()

            ctx.translate(raiz.panX, raiz.panY)
            ctx.scale(raiz.escala, raiz.escala)
            const cuerpo = Math.max(9, Kirigami.Theme.smallFont.pointSize * 1.3)
            ctx.lineCap = "round"

            // las relaciones
            for (const e of motor.aristas) {
                const a = motor.nodos[e.a], b = motor.nodos[e.b]
                const toca = n => n === foco.toLowerCase() || (!apagar && n === elegido)
                const suya = toca(a.termino.toLowerCase()) || toca(b.termino.toLowerCase())
                const ang = Math.atan2(b.y - a.y, b.x - a.x)
                const x1 = a.x + Math.cos(ang) * a.radio, y1 = a.y + Math.sin(ang) * a.radio
                const x2 = b.x - Math.cos(ang) * (b.radio + 3), y2 = b.y - Math.sin(ang) * (b.radio + 3)
                ctx.strokeStyle = suya ? acento : tenue
                ctx.fillStyle = ctx.strokeStyle
                ctx.globalAlpha = suya ? 1 : (apagar ? 0.12 : 0.45)
                ctx.lineWidth = suya ? 2.2 : 1.1
                ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke()
                ctx.beginPath(); ctx.moveTo(x2, y2)
                ctx.lineTo(x2 - 9 * Math.cos(ang - 0.4), y2 - 9 * Math.sin(ang - 0.4))
                ctx.lineTo(x2 - 9 * Math.cos(ang + 0.4), y2 - 9 * Math.sin(ang + 0.4))
                ctx.closePath(); ctx.fill()
                if (suya && apagar && raiz.escala > 0.55) {   // el tipo se lee al señalar, no siempre: con todos puestos no se lee nada
                    ctx.globalAlpha = 1
                    ctx.fillStyle = texto
                    ctx.font = cuerpo + "px '" + Kirigami.Theme.defaultFont.family + "'"
                    ctx.textAlign = "center"; ctx.textBaseline = "bottom"
                    ctx.fillText(raiz.nombresTipo[e.tipo] || e.tipo, (x1 + x2) / 2, (y1 + y2) / 2 - 4)
                }
            }

            // los nodos
            for (const p of motor.nodos) {
                const clave = p.termino.toLowerCase()
                const esFoco = apagar && clave === foco.toLowerCase()
                const esVecino = apagar && cerca[clave]
                const esElegido = clave === elegido
                const color = p.tema ? segundo : acento
                const contexto = !p.casa ? 0.5 : 1      // vecino traído por el filtro: se ve, pero no compite
                ctx.globalAlpha = (!apagar || esFoco || esVecino ? 1 : 0.2) * contexto
                ctx.fillStyle = esFoco || esElegido ? color
                                       : Kirigami.ColorUtils.tintWithAlpha(Kirigami.Theme.backgroundColor, color, esVecino ? 0.55 : 0.3)
                ctx.strokeStyle = color
                ctx.lineWidth = esFoco || esElegido ? 2.5 : 1.5
                ctx.beginPath(); ctx.arc(p.x, p.y, p.radio, 0, 2 * Math.PI); ctx.fill(); ctx.stroke()
                if (raiz.escala > 0.45 || esFoco || esVecino) {
                    ctx.fillStyle = texto
                    ctx.textAlign = "center"; ctx.textBaseline = "top"
                    ctx.font = ((esFoco || esElegido) && p.casa ? "600 " : "") + cuerpo + "px '" + Kirigami.Theme.defaultFont.family + "'"
                    ctx.fillText(p.termino, p.x, p.y + p.radio + 3)
                }
            }
            ctx.globalAlpha = 1
        }
    }

    // ---------------------------------------------------------------- el ratón
    MouseArea {
        id: raton
        anchors.fill: parent
        hoverEnabled: true
        acceptedButtons: Qt.LeftButton
        Accessible.ignored: true                 // el nombre y las teclas son del grafo (su padre)
        property real tomoX: 0
        property real tomoY: 0
        property bool moviendoLienzo: false
        cursorShape: raiz.sujeto >= 0 || moviendoLienzo ? Qt.ClosedHandCursor
                                                        : (raiz.encima !== "" ? Qt.PointingHandCursor : Qt.OpenHandCursor)

        onPositionChanged: mouse => {
            if (raiz.sujeto >= 0) {
                const m = motor.enMundo(mouse.x, mouse.y)
                const p = motor.nodos[raiz.sujeto]
                p.x = m.x; p.y = m.y; p.vx = p.vy = 0
                motor.recalentar(0.35)
                lienzo.requestPaint()
                return
            }
            if (moviendoLienzo) {
                raiz.panX += mouse.x - tomoX; raiz.panY += mouse.y - tomoY
                tomoX = mouse.x; tomoY = mouse.y
                lienzo.requestPaint()
                return
            }
            const i = motor.enQueNodo(mouse.x, mouse.y)
            const nuevo = i >= 0 ? motor.nodos[i].termino : ""
            if (nuevo !== raiz.encima) { raiz.encima = nuevo; lienzo.requestPaint() }
        }
        onExited: { raiz.encima = ""; lienzo.requestPaint() }
        onPressed: mouse => {
            raiz.forceActiveFocus()
            const i = motor.enQueNodo(mouse.x, mouse.y)
            if (i >= 0) {
                raiz.sujeto = i
                motor.nodos[i].fijo = true
                raiz.elegir(motor.nodos[i].termino)
            } else {
                moviendoLienzo = true
                tomoX = mouse.x; tomoY = mouse.y
            }
        }
        onReleased: {
            if (raiz.sujeto >= 0) { motor.nodos[raiz.sujeto].fijo = false; motor.recalentar(0.3) }
            raiz.sujeto = -1
            moviendoLienzo = false
        }
        onDoubleClicked: mouse => { if (motor.enQueNodo(mouse.x, mouse.y) < 0) motor.encuadrar() }
        onWheel: rueda => {
            const factor = rueda.angleDelta.y > 0 ? 1.12 : 1 / 1.12
            const nueva = Math.max(0.2, Math.min(3.5, raiz.escala * factor))
            // se acerca hacia donde apunta el ratón, no hacia el centro
            const m = motor.enMundo(rueda.x, rueda.y)
            raiz.escala = nueva
            raiz.panX = rueda.x - m.x * nueva
            raiz.panY = rueda.y - m.y * nueva
            lienzo.requestPaint()
        }
    }

    // el foco del teclado, a la vista (R13)
    Rectangle {
        anchors.fill: parent
        visible: raiz.activeFocus
        color: "transparent"
        border.width: Math.max(2, Math.round(Kirigami.Units.smallSpacing / 2))
        border.color: Kirigami.Theme.focusColor
        radius: Kirigami.Units.cornerRadius
    }

    // la ayuda de la esquina, que se va al primer gesto
    QQC2.Label {
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.margins: Kirigami.Units.smallSpacing
        visible: raiz.hay && raiz.escala === 1 && raiz.encima === ""
        font: Kirigami.Theme.smallFont
        color: Kirigami.Theme.disabledTextColor
        text: raiz.activeFocus ? "← → otro concepto · + − acercar · 0 encuadrar · Ctrl+flechas mover"
                               : "arrastre un concepto · rueda para acercar · doble clic para encuadrar"
    }
}
