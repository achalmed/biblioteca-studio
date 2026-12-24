---
tipo: readme
estado: activo
---
# studio/ — Biblioteca Studio, el gestor bibliográfico (QML + Kirigami sobre gui-comun 4.6) de la biblioteca: Calibre, Zotero y KOReader
<!-- suite:inicio -->
**Suite `biblioteca_studio`** · objetivo *biblioteca* · estado *activo* · python · interfaz gui

Gestor bibliográfico sobre la biblioteca de Calibre (QML + Kirigami sobre gui-comun 4.6): Inicio con lo de hoy; el catálogo con portadas, la búsqueda por campo y los filtros por colección, autor, año y tipo; la ficha editorial con la clave para citar, Zotero y la lectura; la base de lectura; las fichas de los escritos con su repaso Leitner; las etapas del Método Documental, la coherencia y las bandejas de trabajo. Cada operación es la CLI de su suite: F5 simula, Ctrl+Intro aplica tras confirmar, con los seis pasos de la puerta a la vista.

- Escribe en: calibre, zotero, archivos · simula por defecto: sí
- Depende de: /usr/bin/python3 con PySide6 del sistema (python3-pyside6.*) y Kirigami (qml6-module-org-kde-kirigami), {'gui-comun 4.6 (módulo QML GuiComun': 'VentanaBase, escritorio, estados de operación)'}, las suites de este repo (escriben por lib/escribir*, la puerta)
- Nota: No escribe por su cuenta en Calibre ni en Zotero ni abre sus bases (lo editorial lo lee lib/indice.editorial en solo lectura; las portadas, en miniatura a su caché); lo único que escribe es la base del repaso de las fichas (repaso.sqlite, REPASO_DB, por lib/repaso.py). Corre la CLI de cada suite, primero simulando (F5); «Aplicar» (Ctrl+Intro) confirma con la orden exacta y los pasos de la puerta, y se desactiva con Calibre o Zotero abiertos o el candado ocupado.

Comandos:

```bash
main.py
main.py biblioteca-studio://libro/48
main.py --smoke
install.sh
```

<sub>Bloque generado desde `suite.yml` por `core/suites.py generar` (2026-11-18); no se edita a mano.</sub>
<!-- suite:fin -->

## Qué es

Un gestor bibliográfico sobre la biblioteca de Calibre (`../docs/reingenieria.md`), en `VentanaBase` de `gui-comun` 4.6,
con ocho áreas en chips (Ctrl+1–7: las seis del rediseño del 2026-11-18 y Revisión, `../docs/decisiones.md` §9.9 y §9.10;
Mapa, Ctrl+9, §9.19) y Bandejas (Ctrl+8):

![El catálogo con portadas y la ficha editorial](../docs/figuras/biblioteca-studio-claro.png)

- **Inicio**: la fecha y lo de hoy, sin saludo. Una tira de cuatro cifras que llevan a su lugar (leído esta semana, con
  la tendencia de doce semanas, subrayados nuevos de los últimos siete días, fichas
  por revisar y pendientes de las bandejas), «Seguir leyendo» (hasta tres libros en curso, con la barra del color de la
  herramienta donde se leen) y «Siguiente paso» (fichar los subrayados sin ficha, el repaso del día, el escrito con
  fuentes nuevas en LaTeX Studio, las bandejas con algo). Lo que no tiene datos no se muestra.
- **Catálogo**: las portadas de Calibre en miniatura (o la lista compacta, Ctrl+G), con su orden y la barra de lectura
  de KOReader; la búsqueda (Ctrl+F) por palabras o por campo (`titulo:`, `autor:`, `año:2010` o `año:1990-2000`,
  `serie:`, `etiqueta:`, `id:` con el ISBN, el DOI o el número de Calibre, `clave:`, `editorial:`, `idioma:`, `formato:`,
  `paginas:>300`, `leido:`, `añadido:`, `estado:`), con `-` para negar, `|` para alternativas, `=` para el valor exacto y
  `tiene:` o `falta:` para lo que está o no (§9.32); las búsquedas se guardan con nombre; «Un libro al azar»
  (Ctrl+Mayús+R) y «Exportar la bibliografía» (Ctrl+Mayús+B: BibTeX, RIS, CSL-JSON, CSV, APA 7 o el catálogo en EPUB); «Buscar en el
  texto de los libros» (Ctrl+Mayús+T) y «Relacionar con otros libros» (Ctrl+Mayús+L) (§9.33); los filtros por colección (la serie),
  autor, década y tipo con sus cuentas (F9), y arriba la fila de los puestos, que se quitan de un toque; la **selección
  múltiple** (Ctrl+clic alterna, Mayús+clic elige un rango, Ctrl+A todo lo visible, Esc la quita) con su barra y
  «Copiar los PDF a Descargas» (Ctrl+Mayús+D: el PDF —o, sin él, el primer formato— de cada uno a `DESCARGAS_DIR`, sin
  sobrescribir; solo lee la biblioteca) y «Mesa…» (Ctrl+Mayús+M: lo elegido como mesa de trabajo propia, que escribe
  `lib/mesas.py`; §9.36); y la **ficha
  editorial** del libro, con la cabecera fija (la portada, el título, el autor y el año, la clave para citar
  —Ctrl+Mayús+C—, «Abrir», «Nueva ficha», «Estudiar con la IA» y «Citar en LaTeX») y cuatro secciones (§9.35;
  Ctrl+AvPág y Ctrl+RePág pasan de una a otra): **Citar** (su estado en Zotero, tipo, identificadores, etiquetas,
  descripción, formatos, y Dolphin, Calibre y Zotero), **Lectura** (lo leído y los subrayados, KOReader, la nota),
  **Fichas** («Usado en», la ficha de obra y las canónicas) y **Relaciones** (relacionados y parecidos).
  Bajo «Usado en», la **Ficha de obra en Yachay** (§9.13): las seis respuestas, temas, signo, versión y si está leída, con
  «Llevar a un escrito» y «Corregir…» (las seis, a Yachay tras confirmar, sin pasar por un escrito); «Nueva ficha» de obra
  nace rellena con ella y, al guardar, ofrece llevarla de vuelta a Yachay.
- **Lectura** (`../lectura_base/`, `../docs/decisiones.md` §9.6 y §9.8): la base de lectura única, en solo lectura. Arriba,
  subrayados, horas en doce semanas, libros con lectura y racha; la sincronización («Sincronizar ahora» y «Cada hora»);
  el total, este mes, las barras de las doce semanas y el mapa de calor por día; los libros con lectura; y del libro
  elegido (sigue al del catálogo) su progreso y su tiempo en KOReader, Zotero, Okular y Yachay, sus subrayados (con una
  raya del color de la herramienta donde nacieron, filtrados por origen; cada uno se copia como cita) y sus sesiones.
- **Fichas**: las de todos los escritos y las canónicas, filtradas en lista (Todas, Textuales, Paráfrasis, De obra, Por
  revisar, De la IA), cada una con su cita, su obra y página, si está cotejada con el PDF y si la propuso la IA, «Abrir en
  LaTeX Studio», «Copiar la cita» (la de la IA, solo tras «Cotejé la página»: §9.10) y «Corregir…» (la que ya existe en
  su escrito, con su huella; la de obra ofrece después llevarla a Yachay), y entre las de obra las de Yachay (§9.13);
  «Nueva ficha» (también la ficha de obra, con sus seis preguntas) y «Estudiar con la IA»; y el **Repaso para estudiantes**: el sistema Leitner de cinco cajas (`../lib/repaso.py`,
  su base propia `repaso.sqlite`), con la pregunta, «Mostrar la ficha», «La sabía» y «Repasar luego».
- **Método** (Adquirir → Entrada → Catalogar → Fichas → Manifiestos, una lista de pasos numerados a la izquierda, con su
  contador; ↑ y ↓ la recorren; el elemento, la operación, el plan, el registro y la salida van en el panel de detalle, §9.35) y
  **Coherencia** (cuatro tarjetas: Calibre ⇄ Zotero, Calibre ⇄ KOReader, Tareas automáticas y Referencias, si sus DOI e
  ISBN existen, §9.10; y Sincronizar, Puerta y
  Tareas automáticas): cada etapa con su descripción, «Simular» y «Aplicar» arriba, la tabla de lo que maneja (los
  ledgers, aquí sí, son tablas), el elemento elegido y sus operaciones, con su plan, su registro y la salida de la CLI.
  En Entrada, **«Fusionar e importar a Zotero»** (`../lib/importar_zotero.py`, `../docs/decisiones.md` §2.15): se eligen
  uno o varios RIS, BibTeX o CSL-JSON en el diálogo de KDE; F5 deja en la pestaña Plan cuántas obras son nuevas, cuántas
  ya estaban y cuántas son dudosas, cada una con su título y, en una línea tenue, su fuente o su porqué; Ctrl+Intro crea
  las nuevas en Zotero por la puerta (con Zotero y Calibre cerrados).
  **«Lista de referencias de una IA»** (`../lib/lista_referencias.py`, 2026-11-22): se elige el `.txt` con la lista
  pegada (de un chat o del Deep Research de un cuaderno de Gemini Notebook); F5 dice qué ya está, qué falta y qué queda
  por identificar; Ctrl+Intro verifica cada DOI e ISBN que falta y deja `candidatos.json` en la entrada. No escribe en
  ninguna base.
  Sobre cada tabla, sus **filtros por columna** (clic derecho en una celda: «Solo este valor»; o «Filtrar», con cuántas
  filas tiene cada valor), que se quitan de un toque; el clic en una cabecera ordena, arrastrar su borde la ensancha y
  «Ampliar la tabla» oculta el panel de la derecha. En Entrada y Catalogar, **«Catalogar con un chat…»** (Ctrl+Mayús+I,
  `../lib/catalogar_ia.py`, §9.15): copia el prompt del paso 02 con la portada de la fila, lee lo que respondió el chat,
  lo comprueba sin IA y lo guarda en su registro; después se aplica como siempre, F5 y Ctrl+Intro.

  ![El plan de «Fusionar e importar a Zotero»](../docs/figuras/biblioteca-studio-importar-zotero.png)
- **Revisión** (Ctrl+7, `../lib/revision.py` y `../lib/prisma.py`, §9.10): la revisión de literatura de cada escrito, en
  su `<escrito>/fuentes/revision.yml`: el tipo de revisión y lo que exige, la pregunta y los criterios, la bitácora de búsqueda
  (base, cadena exacta, filtros, fecha, resultados; copiar la cadena, importar la exportación RIS o BibTeX), el cribado
  en dos fases con sus motivos y el diagrama PRISMA 2020 (`<escrito>/fuentes/prisma.pdf`, «Generar el diagrama»).
- **Bandejas** (Ctrl+8, desde Inicio, el menú Ver o la paleta): pendientes de clasificar (la zona de entrada sin
  catalogar y los libros sin tipo), fichas incompletas, sin clave para citar, sin Zotero y sin portada; cada una con lo
  que tiene y la operación que la vacía.
- **Mapa** (Ctrl+9, §9.19 a §9.22): el mapa de toda la biblioteca y, sobre todo, dónde estoy y qué me falta. Arriba, las cifras
  (libros, leídos, en curso, sin abrir, conceptos) y el grafo de los conceptos de todas las sesiones guiadas de
  Ñawinchay, con el mismo componente que el mapa de un libro; abajo, los temas del vocabulario cerrado de Calibre, del
  que menos se ha leído al que más, cada uno con su barra (leído · en curso · sin abrir) y sus conceptos. Un tema con
  libros y sin conceptos es un tema que la biblioteca tiene y el lector todavía no. Bajo cada tema, de qué trata
  según OpenAlex («según N de M», §9.20: la caché de `../lib/materias.py`, que la ventana solo lee). El grafo es
  interactivo (§9.21): los nodos se colocan solos y se arrastran, la rueda acerca hacia el puntero, señalar enciende
  un nodo con sus vecinos, y los temas de la biblioteca entran como nodos propios. El buscador **filtra** el grafo a
  lo que casa y su vecindario (§9.22). Solo lee.

![El mapa de la biblioteca: lo estudiado y lo que falta por tema](../docs/figuras/biblioteca-studio-mapa-biblioteca-oscuro.png)

**La ventana no escribe en ninguna base de Calibre ni de Zotero, ni las abre.** Lo único que escribe es la base del repaso
(`$XDG_DATA_HOME/biblioteca/repaso.sqlite`, `REPASO_DB`), del usuario y por su único escritor, `../lib/repaso.py`, y, en los
escritos, la revisión (`<escrito>/fuentes/revision.yml` y `<escrito>/fuentes/prisma.*`) y el cotejo de una ficha (§9.10). Lo editorial lo lee `../lib/indice.py` (`editorial`, solo lectura)
y las portadas se leen en solo lectura y se guardan en miniatura en la caché del studio (`$XDG_CACHE_HOME/biblioteca-studio/portadas/`,
con tope). Cada operación es la CLI de su suite: **Simular (F5)**, la orden sin `--aplicar`; **Aplicar (Ctrl+Intro)**, con
`--aplicar` tras un diálogo con la orden exacta, las bases que toca y **los seis pasos de la puerta** (aplicación
cerrada, candado, respaldo verificado, aplicar, integridad, liberar). Los pasos los da `../lib/escribir.*` dentro de la
suite; la ventana los sigue en la salida y, al terminar, comprueba en solo lectura la integridad y el candado.

![Aplicar con los seis pasos de la puerta](../docs/figuras/biblioteca-studio-aplicar.png)

## Estructura

| archivo | qué es |
|---|---|
| `main.py` | el punto de entrada, sin lógica (`/usr/bin/python3`); una sola instancia (`QLocalServer`) |
| `biblioteca_app/aplicacion.py` | arma la aplicación: controladores, el proveedor de portadas (`gui_comun.miniaturas.ProveedorMiniaturas`, `image://portadas/<id>`), el registro de acciones (menú, paleta, atajos, estados de operación) y `biblioteca_app/qml/Main.qml` |
| `biblioteca_app/servicios/` | sin Qt: `catalogo` (une lo editorial al índice; búsqueda por campo, facetas, orden, bandejas), `pasos` (los seis pasos de la puerta vistos desde fuera), `operaciones` (el catálogo de órdenes), `puerta` (procesos, candados, respaldos, timers), `datos` (el índice, los ledgers, las fichas, los manifiestos, la coherencia) |
| `biblioteca_app/controladores/` | lo que QML ve: `espacio` (áreas, etapa, barra de estado, rutas), `libros` (el catálogo, la ficha, las bandejas), `etapas`, `operaciones` (la actual, Simular y Aplicar, plan, registro y pasos), `puerta`, `ajustes`, `lectura` (la base de lectura, solo lee), `fichas` (las fichas de los escritos y las canónicas, y el repaso), `inicio` (lo de hoy) |
| `biblioteca_app/qml/` | `Main.qml` sobre `GuiComun.VentanaBase` y `componentes/` (Inicio, Catalogo, TarjetaLibro, FilaLibro, PanelFiltros, FichaEditorial, Lectura, MapaLectura, MapaBiblioteca, Fichas, EspacioEtapas, Operacion, Elemento, Plan, Registro, Bandejas; y las piezas Tarjeta, BarraLectura y Chip) |
| `biblioteca_app/recursos/marca.svg` | el icono del lanzador: la única marca del studio |
| `muestra.py` | la biblioteca de muestra (libros ficticios con `calibredb`, metadatos y portadas por la API de Calibre, Zotero mínimo, ledgers y fichas) de las pruebas y las capturas; nunca la real |
| `capturar.py` | las capturas de la documentación sobre la muestra, con `HOME` temporal |
| `install.sh` | el acceso directo del menú y el esquema `biblioteca-studio://` (`gui_comun.lanzador`) |

## Uso

```bash
/usr/bin/python3 studio/main.py                               # desde biblioteca-studio/, en la sesión real
/usr/bin/python3 studio/main.py biblioteca-studio://libro/48   # abre el libro 48 (lo piden los complementos)
QT_QPA_PLATFORM=offscreen /usr/bin/python3 studio/main.py --smoke     # construye la interfaz y sale
studio/install.sh                                             # acceso directo en el menú y el esquema (con -n, simula)
/usr/bin/python3 studio/capturar.py docs/figuras/biblioteca-studio-oscuro.png --esquema <LliphiOscuro.colors> --libro 4
/usr/bin/python3 studio/capturar.py salida.png --area metodo --vista entrada --operacion catalogar --pestana 1 --dialogo
tests/run.sh                                                  # desde biblioteca-studio/: servicios, controladores, cada QML y --smoke sobre la muestra
```

Los complementos: `../calibre-plugin/`, `../koreader-plugin/`, `../zotero-plugin/` (no cambian con la ventana).

## Límite honesto

- **El catálogo se lee al abrir, con F6 o Ctrl+R y cuando `metadata.db` cambia** (Ver › Vigilar la biblioteca de Calibre,
  activado por omisión): un vigilante mira el archivo y su diario y, cuando Calibre o una suite dejan de escribir, relee
  en solo lectura como F6.
  Con una suite escribiendo, la base se lee como estaba confirmada (`immutable`) y la barra lo dice.
- **Los pasos de la puerta se deducen de la salida de la suite** (`── Backup:` y los `✗` de `lib/escribir.*`) y de dos
  comprobaciones de solo lectura al terminar; una suite que escribiera sin imprimir su respaldo saldría como «no abrió
  la puerta».
- **Las suites de Python corren con `CORE_PYTHON`** (`/usr/bin/python3`, el de los timers); la ventana nunca les presta el suyo.
- **La vista Manifiestos se lee al mostrarse** (recorre `escritura` y los datos crudos de `datafw`).
- **El plan y el registro se guardan por operación**, no por corrida; restaurar un respaldo sigue siendo a mano (Puerta).
