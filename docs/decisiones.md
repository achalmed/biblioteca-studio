---
tipo: decision
titulo: "Decisiones de biblioteca-studio: autoridad de los datos, escritura segura, organización y Método Documental"
genero: explicacion
estado: activo
---
# Decisiones de `biblioteca-studio`

Registro acumulativo, por tema y con la fecha de cada decisión. **Los números son identificadores
permanentes**: una entrada no se renumera ni se borra; si deja de regir, lleva *Superada por §X*.
Lo pendiente vive en [`../estado.md`](../estado.md) §Por hacer (desde la ola 2a, K9). La crónica de
las campañas hasta 2026-10-01, en `historial/campanas-sobre-la-biblioteca.md`; la de las
posteriores, en su commit.


**Fusión (ola 2, fase E, 2026-10-05).** `biblioteca-studio` y `scripts_for_fuentes` son un solo repo. Las
secciones §1–§4 son las de Calibre; las del Método Documental (antes §5–§8 de este registro)
son ahora §5–§8 con el mismo segundo número: su §1.x es §5.x, §2.x es §6.x, §3.x es §7.x y §4.x es §8.x.

## 1. Autoridad de los datos

### §1.1 Calibre manda en los metadatos bibliográficos (2026-07-28)

*Superada por §1.6 (2026-10-06) en cuanto a la autoridad y por §1.7 (2026-10-08) en el sincronizador.*

En conflicto gana Calibre y se propaga a Zotero; Zotero solo rellena vacíos en Calibre y puebla las
columnas espejo `#zotero_*`. Vacío en el origen nunca borra en el destino. Política campo a campo:
`../sincronizar-zotero/README.md`; autoridad por dato en el workspace:
`meta/docs/historial/MODELO_METADATOS.md`.

### §1.2 Título y autor no se escriben en Calibre por sincronización ni verificación (2026-07-28)

Zotero enlaza los adjuntos por la ruta `Autor/Título (id)`. Desde 2026-09-30 se admite una
excepción: una campaña aprobada que reescriba en la misma operación las rutas y los datos de Zotero
(hoy con `lib/adjuntos_zotero.py`, §2.9).

### §1.3 Los relojes de lectura no se copian entre sí (2026-08-09)

`#ko_tiempo` es de KOReader, `#zot_tiempo` de Zotero (Ethereal Style) y `#tiempo_estudio` los suma:
ningún segundo entra dos veces al mismo contador, así que no hay deduplicación que implementar.
Diseño: `historial/diseno-ecosistema-lectura-2026-08.md` §3.

### §1.4 Estado de lectura y estado de estudio son columnas distintas (2026-08-09)

`#estado_estudio` lo calculan las suites; `#estudio` es manual y ningún script lo toca.

### §1.5 El título se compara exacto entre Calibre y Zotero (2026-10-01)

Los demás campos siguen comparándose normalizados. Con `norm()` una corrección de tildes o
mayúsculas en Calibre nunca llegaba a Zotero.

### §1.6 Zotero manda en citas y metadatos; Calibre, en los archivos (Edison, 2026-10-06)

Zotero es la autoridad de los metadatos, las referencias y las citas en todo el ecosistema
(`escritura`, SGDP, Obsidian, LibreOffice), por sus complementos: la clave de cita es la de Better
BibTeX y la fuente de los `.bib` es su exportación automática (`ZOTERO_BIB` de `core/env.sh`).
Calibre organiza los archivos y da su ubicación por `calibre_id`; el puente es la ruta del adjunto
en Zotero, `<Autor>/<Título> (<calibre_id>)/`. Cómo se cita: [citar.md](citar.md). No se reescribe
de golpe: la política de `sincronizar-zotero` (§1.1), `manifiesto bib` (§8.5) y la regla N 9.6 de
la normativa cambian en su propio ciclo (`../estado.md` §Por hacer; `meta/estado.md`).

### §1.7 El sincronizador solo rellena lo vacío en Zotero (director, 2026-10-08)

Aplica §1.6 en `sincronizar-zotero` sin invertir la política campo a campo: `CONFLICT_POLICY="zotero"`
(`config.sh`). Calibre → Zotero solo escribe donde Zotero está vacío (título, fecha, editorial, ISBN,
serie, páginas, edición, etiquetas, resumen, creadores); un valor que Zotero ya tiene se deja y se
reporta (`reporte (Zotero manda: no se sobrescribe)`), y el tipo de ítem no cambia. Siguen como reglas
duras, por ser del archivo o del formato y no del contenido: el idioma se normaliza a ISO 639-1 y las
rutas de adjunto y la línea de ruta de `Extra` se reparan. Zotero → Calibre no cambia (relleno de
vacíos y columnas espejo; §1.2). Por qué no invertir campo a campo: Zotero → Calibre ya rellena lo
vacío, y sobrescribir Calibre desde Zotero tocaría título y autor (§1.2) o exigiría excepciones que
el relleno de vacíos no necesita; en ambos sistemas vale «vacío en el origen nunca borra». La política
anterior queda disponible (`POLITICA=calibre`) y fijada por la caracterización (`tests/calibre`,
referencia de git); la nueva tiene su prueba propia. El timer `ecosistema-metadatos` se reactiva con
esta política.

## 2. Escritura segura

### §2.1 Un solo escritor de `metadata.db` a la vez (auditoría C5, 2026-08-09)

Un candado `flock` compartido; los timers lo pasan al hijo por descriptor
(`ECOSISTEMA_LOCK_HELD=1`). *Precisión (2026-10-05, ola 2, C1):* el candado ya no es
`.lock_calibre_write` de la raíz del repo sino `LOCK_CALIBRE` de `core/env.sh` (estado de usuario), y
ocupado sale 75; lo toman todos los escritores por la puerta (§2.5).

### §2.2 Simulación por defecto y `--aplicar` explícito (2026-07-28)

Con respaldo verificado antes de escribir y `PRAGMA integrity_check` después. Desde la ola 2a no
quedan excepciones: `metadatos_calibre` también simula por defecto (K5) y, desde el 2026-11-18 (§3.3), `--apuntes`
de `koreader_estudio` también simula y escribe con `--aplicar`.

### §2.3 Tras escribir por SQLite, `calibredb backup_metadata --all` (2026-07-28)

*Superada por §2.7:* Calibre ya no se escribe por SQLite.

### §2.4 Zotero se escribe por SQL directo, con ambas apps cerradas y `synced=0` (2026-07-28)

Para que la cuenta suba cada ítem tocado. *Precisión (ola 2a):* el SQL vive solo en
`lib/escribir_zotero.py`; lo usan `sincronizar_zotero` y `lib/adjuntos_zotero.py`.

### §2.5 Una sola puerta de escritura (ola 2a, K2, 2026-10-05)

`lib/escribir.sh` (Bash) y `lib/escribir.py` / `lib/escribir_zotero.py` (Python) son los únicos que
escriben en `metadata.db` y en `zotero.sqlite`. Abrir la puerta de Calibre es, en este orden y todo o
nada: Calibre cerrado (detección canónica de `core/shell-lib/detectar_apps.sh`), candado
`LOCK_CALIBRE` y respaldo verificado (`backup_metadata_db` de `core`); la de Zotero, igual con
`LOCK_ZOTERO` y un respaldo verificado de `zotero.sqlite`. Después se escribe con
`calibredb_escribe`, con la API de Calibre (`set_campos`, que exige `PUERTA_CALIBRE=abierta` para esa
biblioteca) o con las primitivas `z_*`. `tests/calibre/test_puerta.py` hace fallar a cualquier escritor
fuera de la puerta. Fuente: normativa 9.1 y RQ-PRE-06.

### §2.6 Los respaldos viven fuera del repo (ola 2a, K2 y K8, 2026-10-05)

Los de cada escritura, en `$PUERTA_RESPALDOS/<suite>/{calibre,zotero}/` (5 de
`metadata.db`, 3 de `zotero.sqlite`): sobreviven a la fusión y al renombre del repo y no se mezclan
con el código. Los que vivían dentro del repo se copiaron verificados a
`$RESPALDOS_DIR/biblioteca/<suite>/` y los originales quedaron en los residuos del programa del disco interno hasta el 2026-10-25, cuando fueron a
la papelera tras verificarlos contra el SSD.

**Al SSD externo (2026-10-25, pedido de Edison).** El disco interno tiene unos 15 GB libres y los timers respaldan
`metadata.db` cada media hora (12 MB cada uno): `PUERTA_RESPALDOS` es ahora `$RESPALDOS_DIR/biblioteca/puerta`
cuando el SSD está montado (`mountpoint`). Sin el SSD, la escritura no se detiene: el respaldo cae en
`$XDG_STATE_HOME/biblioteca/respaldos` con un aviso por stderr (superado por §2.16: sin el SSD ya no hay respaldo local). Los 392 MB que había en el disco interno se
movieron al SSD, verificados con `sha256sum -c`. Las pruebas fijan `ARCHDISK_DIR` a una carpeta sin montar.

### §2.7 Calibre se escribe por su API o por `calibredb`, nunca por SQL (ola 2a, K3, 2026-10-05)

El SQL directo choca con los disparadores de Calibre (`title_sort`: el relleno de `pubdate` de
`sincronizar_zotero` fallaba después de haber escrito Zotero) y no marca los libros para su OPF.
`sincronizar_zotero` deja su plan en `plan_calibre.json` y lo aplica `escribir.py aplicar-plan`
dentro de `calibre-debug`; las columnas se resuelven por etiqueta. Como la API marca los libros
cambiados, basta `calibredb backup_metadata` sin `--all` (0,6 s en vez de 20 s).

### §2.8 La caracterización precede al cambio (ola 2a, K1, 2026-10-05)

`tests/` corre cada sincronizador vivo sobre copias de las bases (biblioteca espejo de enlaces,
HOME, XDG y candado propios, `unshare -rn` contra el socket de instancia única de Calibre) y compara
reporte y delta de las bases con un commit de referencia (`467c8a7`). Nunca toca las bases reales.
Un defecto hallado se fija primero como `xfail` estricto y su arreglo lo vuelve verde.

### §2.9 Un solo escritor de rutas de adjuntos en Zotero (ola 2a, K4, 2026-10-05)

`lib/adjuntos_zotero.py` (`rutas`, `titulos`, `autores`, `verificar`) sustituye a las diez copias
de `aplicar_zotero.py` de las campañas: simula por defecto y, tras reescribir, exige 0 rutas nuevas
rotas.

### §2.10 Biblioteca Studio y los complementos no abren una segunda puerta (2026-10-31)

El autor aprobó (`meta/programa/08-mantenimiento/biblioteca-studio-2026-10-31.md`) que el repo entre a la familia de
studios sin cambiar de nombre: la aplicación es **Biblioteca Studio** (`studio/`, `gui-comun`, acento sepia) y la
acompañan tres complementos, uno por aplicación: `calibre-plugin/`, `koreader-plugin/` y `zotero-plugin/`. Ninguno
es una puerta nueva:

- **El Studio no escribe por su cuenta**: cada tarjeta corre la CLI de su suite, primero simulando; «Aplicar» pide
  confirmación y se desactiva con la aplicación de la base abierta (el catálogo de operaciones, hoy `studio/biblioteca_app/servicios/operaciones.py`, §2.12).
- **Los complementos solo leen las bases** (la excepción, las colecciones por series de Zotero, es §2.11). Lo que saben de un libro lo leen de `lib/indice.py`
  (`$XDG_STATE_HOME/biblioteca/indice.json`, generado en `mode=ro`; lo regenera cada 30 min el `ExecStartPost` de
  `koreader-calibre-sync.service`, con un «-» para que su fallo no haga fallar la sincronización): KOReader no abre `metadata.db` ni Zotero la de
  Calibre. Lo único que escriben son archivos de texto fuera de las bases: la nota de lectura (KOReader añade al final
  sus resaltados, nunca reescribe) y la cola `por-verificar.tsv` (Calibre). El enlace de una nota nueva en
  `#apuntes` lo pide KOReader a `koreader/main.sh --apuntes`, y `lib/enlazar_notas.py` enlaza después las que se
  crearon con Calibre abierto; ambos por la puerta.
- **La nota de un libro es una sola**: la de `#apuntes` si la hay; si no, `notas/<clave para citar en minúsculas>.md`,
  la misma ruta que usa Zotero Integration en Obsidian.
- **`biblioteca-studio://libro/<id>`** es el enlace común: lo registra `studio/install.sh` y lo abren los tres
  complementos; con la ventana abierta va a ella.

### §2.11 «Organizar por series» pasa a la extensión de Zotero: excepción declarada a la puerta (2026-10-31)

`zotero-series/series_organizer.js` se pegaba a mano en la consola de Zotero y movía ítems entre colecciones con
Zotero abierto, fuera de la puerta. Lo reemplaza la orden «Organizar por series…» de `zotero-plugin/` (Herramientas y
el menú de la colección): arma el plan, lo muestra y solo escribe si se acepta, una transacción por serie con la API
de Zotero (`Zotero.Collection`, `addItems`, `removeItems`). Escribe colecciones con Zotero abierto, como antes: el
riesgo no cambia, pero ahora tiene vista previa. Es **la única escritura fuera de la puerta**, solo en colecciones
(nunca en campos de ítems ni en adjuntos), y queda declarada aquí; `zotero-series/` pasa a `retirado`.

El resto de la extensión solo lee: la sección del panel del ítem saca el `calibre_id` de la ruta del adjunto (la
misma expresión que `lib/indice.py`) y lo demás del índice (§2.10). El `manifest.json` lleva un `update_url` de un
dominio que no existe (`example.invalid`) porque Zotero lo exige y el repo es público; las versiones nuevas se
instalan a mano desde `zotero-plugin/dist/`.

### §2.12 Biblioteca Studio pasa a QML + Kirigami como espacio de trabajo, y sigue sin ser una puerta (fase 5, 2026-11-02)

La ventana de 1.x (`gui-comun` 1.1, Widgets: ocho páginas de tarjetas con Simular y Aplicar) se reescribe sobre
`gui-comun` 2.x (QML + Qt Quick + Kirigami, el diseño aprobado para toda la familia: `docs/rediseno.md`). Lo que
cambia para la puerta: nada. La ventana sigue sin escribir en `metadata.db` ni en `zotero.sqlite`: cada operación es
la CLI de su suite, elegida en la lista de la barra o en el menú Método; **F5 la corre sin `--aplicar`** (la suite
simula por omisión; las que solo leen se ejecutan) y **Ctrl+Intro la corre con `--aplicar`** tras un diálogo que muestra
la orden exacta, las bases que toca y el estado de la puerta, y que no se ofrece con la aplicación abierta o el candado
ocupado (la puerta lo volvería a comprobar y saldría 75). Lo que gana: la tabla de lo que cada etapa maneja (la zona de
entrada cruzada con los ledgers, las filas de catalogación, las fichas con su verificación, los manifiestos, las
comprobaciones de coherencia calculadas del índice sin correr nada, los respaldos, los timers), el plan y el registro
de cada operación conservados en la caché del studio, y el libro de los complementos como fila de la vista Libros.
Las suites de Python se invocan con `CORE_PYTHON` (el mismo intérprete de los timers), nunca con el de la ventana
(`/usr/bin/python3`, el único cuyo Qt trae Kirigami). Las pruebas y las capturas corren sobre una biblioteca de
muestra con libros ficticios (`studio/muestra.py`; `calibredb` en un temporal), nunca sobre la real; ninguna prueba
aplica una suite que escriba en una base. `studio/tests` pasa a `tests/run.sh` (`tests/studio/`). Los complementos
«Ecosistema» no cambian.

### §2.13 Biblioteca Studio es un gestor bibliográfico, lee lo editorial por `lib/` y muestra los seis pasos de la puerta sin darlos (reingeniería, 2026-11-02)

La reingeniería de los diez studios (`docs/reingenieria.md`, decisiones B1–B12) cambia la ventana de nueve tablas al
mismo nivel por un gestor bibliográfico sobre la biblioteca de Calibre: **Catálogo** con portadas (o lista compacta),
búsqueda por campo y filtros por colección, autor, año y tipo, con la **ficha editorial** del libro a la derecha;
**Bandejas** de trabajo; y las etapas del **Método Documental** y de la **Coherencia**, donde las tablas de los ledgers
siguen. Tres reglas nuevas, ninguna sobre la puerta:

- **Lo editorial se lee por `lib/`, nunca desde la ventana**: `editorial(db)` de `lib/indice.py` lee `metadata.db` en solo
  lectura (año, serie, etiquetas, editorial, idiomas, identificadores, descripción, tipo, páginas, lectura de KOReader;
  columnas por etiqueta) y la ventana lo une al índice. Es aditiva: el JSON del índice y `lib/indice.py --aplicar` no
  cambian (los complementos no la necesitan y KOReader leería un índice mayor). `test_la_ventana_no_escribe_en_las_bases`
  sigue prohibiendo `sqlite3.connect` en `studio/biblioteca_app`.
- **Las portadas son miniaturas de caché**: `cover.jpg` se lee en solo lectura, se escala al leerlo y la miniatura va a
  `$XDG_CACHE_HOME/biblioteca-studio/portadas/` con un tope (200 MB); nada se escribe en la carpeta de la biblioteca.
- **Los seis pasos de la puerta se ven, no se dan**: la ventana no abre ni cierra la puerta (eso sigue en
  `lib/escribir.*` dentro de cada suite). Muestra el estado previo de los dos primeros (aplicación cerrada, candado
  libre), lee en la salida de la suite la línea «── Backup:» del respaldo verificado y los «✗» de la puerta, y al
  terminar comprueba en solo lectura la integridad (`lib/escribir.py integridad`, la misma función de la puerta) y que
  el candado quedó libre.

La muestra de las pruebas (`studio/muestra.py`) gana metadatos editoriales, lectura de KOReader y portadas que genera el
propio Calibre (`calibre-debug`, `create_cover`), sobre su biblioteca temporal; se guarda como plantilla en la caché.
`tests/calibre/test_puerta.py` la exime (como a `tests/`): escribe solo en esa biblioteca temporal de muestra.

### §2.14 Un adjunto cuyo linkMode cambió renace con clave nueva (2026-11-18)

Zotero mostraba «Cannot change attachment linkMode» y no sincronizaba: ocho adjuntos del ingreso del 2026-10-25
(Calibre 10537 a 10544) subieron como copia guardada (`imported_file`) y después se volvieron enlazados al archivo de
Calibre por SQL; zotero.org no deja cambiar el linkMode de un adjunto que ya tiene. La salida es la de Zotero al
«convertir en archivo enlazado»: un adjunto nuevo con clave nueva, la misma ruta y título, las anotaciones pasadas al
nuevo, y el viejo borrado con su clave en `syncDeleteLog` para que la cuenta borre también la copia del servidor. Lo
hace la puerta (`z_rehacer_adjunto` de `lib/escribir_zotero.py`, orden `lib/adjuntos_zotero.py linkmode`, que simula
por defecto y detecta los adjuntos sin sincronizar cuyo linkMode no es el que el servidor conoce o de los que no queda
copia en `syncCache`). Regla: **el linkMode de un adjunto existente nunca se cambia en sitio**; se rehace.

### §2.15 Lo que se importaba a mano en Zotero entra por la puerta, fusionado y sin duplicar (2026-11-18)

Zotero se alimentaba importando a mano los RIS de `ingesta/salida_ris/` (Archivo › Importar, «enlazar a los archivos»), y
se acumulaban pendientes de importar; un RIS repetido o uno viejo duplicaba ítems, y un adjunto que nacía copiado y luego
se enlazaba por SQL rompía la sincronización (§2.14). Desde hoy lo hace `lib/importar_zotero.py`, como el ingreso del flujo
de conocimiento (§9.10): toma uno o varios RIS, BibTeX o CSL-JSON, los **fusiona** (un registro repetido en otro archivo es
una sola obra, por DOI, ISBN, id de Calibre o título + año + primer apellido), los **coteja** en solo lectura con Calibre y
con Zotero y clasifica cada obra en **nueva**, **ya estaba** (la `#zotero_key` del libro, un adjunto que enlaza su carpeta,
DOI, ISBN, clave de cita, o título, año y autor) o **dudosa** (el mismo título con otro año o autor, un ítem en la papelera,
un id de Calibre que es de otra obra, un tipo que Calibre ya cambió). Simula por defecto y deja el informe y el RIS fusionado
de lo que falta en `$XDG_STATE_HOME/biblioteca/importar-zotero/`; con `--aplicar` crea solo las nuevas por la puerta, con
el mapeo de campos de `lib/ingresar.py` (que ahora entiende también fecha completa, título corto, serie, número del
documento y resumen, y guarda la fecha como Zotero, «2023-00-00 2023»), la colección del lote, las etiquetas del archivo y el
adjunto **enlazado desde el principio** al archivo de Calibre (`linkMode=2`); después escribe `#zotero_key` en Calibre.
Reglas: **lo que ya está en Zotero no se reescribe** (Zotero manda en metadatos, §1.7); **las dudosas no se crean** salvo
`--incluir-dudosos`, tras revisarlas; **no cataloga**: una obra sin libro en Calibre entra en Zotero sin archivo. En
Biblioteca Studio es «Fusionar e importar a Zotero» (Método › Entrada), con los archivos elegidos en el diálogo de KDE y el
resumen del plan en la pestaña Plan.

### §2.16 Ningún respaldo en la laptop: sin el SSD, la puerta no se abre (2026-11-21)

Hasta hoy la puerta respaldaba en el SSD (`$RESPALDOS_DIR/biblioteca/puerta`) y, si no estaba montado, caía al estado de
usuario (`~/.local/state/biblioteca/respaldos`) con un aviso. Allí se habían juntado 259 MB en un disco casi lleno (93 %),
y el autor pidió no tener ningún respaldo en la laptop. Desde hoy `raiz_respaldos` (`lib/escribir.py`) y `_puerta_raiz`
(`lib/escribir.sh`) **no tienen respaldo local**: sin el SSD montado salen con 75, el mismo código de la puerta ocupada,
así que los timers se saltan esa corrida y nada se escribe sin respaldo. `PUERTA_RESPALDOS` sigue mandando (las pruebas lo
fijan a un temporal). Pasan por la misma función los respaldos de la base de lectura (§9.6), del repaso (§9.9) y de las
exportaciones a KOReader y Okular. Los de `koreader/main.sh --migrar-sdr` van a la misma carpeta del SSD y, sin él,
tampoco corren. Biblioteca Studio lista los respaldos desde el SSD y no muestra ninguno si no está montado. Lo que había
en la laptop se movió al SSD con su suma verificada. Pruebas: `tests/calibre/test_escribir.py` (`test_sin_el_ssd_*`).

### §2.17 Un solo RIS de lo pendiente de Zotero, que se vacía al importar (2026-12-22)

`ingesta/salida_ris/` había juntado 59 archivos: cada corrida de `ingesta/main.sh zotero` dejaba un `ingesta_<sello>.ris`
con todo lo pendiente y cada norma traída su `traer_<id>.ris`. Eran 2523 registros de solo 738 libros, y 614 de ellos ya
estaban en Zotero: no se sabía cuál importar, y un archivo viejo repetía lo ya importado. El autor pidió uno solo, que se
actualice y del que salga lo que ya subió. Como el RIS es una vista de Calibre (lo catalogado que aún no tiene
`#zotero_key`, §6.7), no hace falta añadirle ni quitarle entradas: **se reescribe entero**. Desde hoy hay un único
`ingesta/salida_ris/pendientes.ris` (`config.RIS_PENDIENTES`), que rehacen `ingesta/main.sh zotero`, `main.py traer` y
`lib/importar_zotero.py`; este, **sin archivos**, lo rehace, lo lee y, tras `--aplicar`, lo rehace otra vez, de modo que
lo importado sale solo y el archivo queda vacío cuando no hay nada pendiente. Para que se vacíe de verdad, una obra que
**ya estaba** en Zotero pero cuyo libro no tenía puente recibe su `#zotero_key` en Calibre (el ítem de Zotero no se toca,
§1.7), salvo que esa clave ya sea el puente de otro libro: sin esto se quedaría en la cola para siempre. El RIS fusionado
de lo que falta es también uno solo (`faltan.ris`, reescrito; los informes sí llevan su sello), y el de `lectura/main.sh
--enlazar --ris`, `enlazar.ris`. `RIS_IDS` de `ingesta/lib/ris.py` se retiró: el RIS de un solo libro, escrito en el
archivo único, truncaría la cola. En Biblioteca Studio es «Importar a Zotero lo pendiente» (Método › Entrada). Los 57
archivos sueltos derivados y `obsoletos_2026-09-30/` fueron a la papelera tras comprobar que la cola cubría cada libro;
el primer vaciado creó 66 ítems y enlazó 18 que ya estaban. Pruebas: `tests/calibre/test_importar_zotero.py`
(`test_la_cola_unica_se_vacia_al_importar`).

### §2.18 Ningún valor fuera del vocabulario entra por la puerta (M0, 2026-12-27)

La auditoría del 2026-12-27 (`meta/programa/08-mantenimiento/metadatos-biblioteca-2026-12-27.md`) halló que lo que la
ola 2b había limpiado volvió a crecer: `#clasificador` con un valor que no es unidad docente pasó de 1 170 libros a
2 380, y la etiqueta `documento_oficial` de 223 a 533. La causa: el archivo de vocabulario que el modelo de metadatos
pide (§4.4, R-M2) no existía, y «vocabulario cerrado» quería decir «lo que ya hay en la base». Edison aprobó empezar
por aquí («Empieza M0»).

- **`vocabulario/` es la única sede** de las etiquetas (`etiquetas.yml`), la unidad docente (`unidad_docente.yml`),
  los subtipos (`subtipos.yml`), los idiomas (`idiomas.yml`) y las grafías de editorial (`editoriales.yml`).
  `niveles.yml` es propuesta: la columna `#nivel` espera la decisión del autor y la puerta no la mira.
- **La puerta lo exige** (`lib/vocabulario.py`, llamado por `set_campos`, `aplicar_campana` y `calibredb` de
  `lib/escribir.py`, y por `calibredb_escribe` y `calibredb_escribir` de `lib/escribir.sh`): un valor que no está en
  su archivo niega la escritura (salida 65) antes de tocar nada. Añadir un término es añadir una fila.
- **Tres estados, para no romper la ingesta viva**: `vigente` pasa; `revisar` pasa (espera una decisión del autor: las
  etiquetas de proyecto y `preuniversitario`); `obsoleta` pasa con aviso hasta que su campaña la migre (M1 las
  etiquetas, M2 el tipo documental). Cuando una campaña cierra, sus obsoletas se borran del archivo y la puerta ya
  las niega. Una editorial que es grafía de otra solo avisa: la lista de editoriales es abierta.
- **`VOCABULARIO_MODO=avisar`** no niega: existe para ensayar una campaña que aún escribe valores de transición, no
  para la ingesta. Dentro de `calibre-debug` no hay PyYAML: `cargar()` pide el vocabulario en JSON al intérprete de
  las suites (`volcar`).
- **La siembra**: las 374 etiquetas vivas, más 38 destinos nuevos de las que llevan espacio, tilde o mayúscula; 88 con
  su concepto del tesauro UNESCO (calibre_id 10508, cruce por el rótulo preferido en español). La faceta y el padre de
  las locales se completan en M1; el cruce automático solo halló padre para 15.
- **La suite `auditoria`** (solo lee) repite la auditoría: cifras «cuanto menos, mejor», `--linea-base` sale 1 si
  alguna empeoró. `auditoria/linea-base.json` se rehace al cerrar cada campaña.
- **`TYPE_MAP` del sincronizador no se tocó**: le faltan `Standard`, `Preprint` y `Computer Program` (23 libros
  quedan «sin mapeo de tipo»), pero añadirlos cambia lo que el sincronizador hace con `POLITICA=calibre` y rompe la
  caracterización contra la referencia (se probó: tres pruebas). Va en M2, con la campaña del tipo documental y la
  caracterización actualizada a propósito.

Pruebas: `tests/calibre/test_vocabulario.py` (8) y `tests/auditoria` (4). Lo que **no** se hizo: ningún dato cambió;
las suites que escriben (`ingresar`, `catalogar`) aún no validan en su simulación, así que un valor desconocido se
descubre al aplicar (pendiente en `estado.md`).

### §2.19 Las seis decisiones del programa de metadatos y la higiene en dos lados (M1, 2026-12-27)

Edison aceptó las seis recomendaciones de §8 de `meta/programa/08-mantenimiento/metadatos-biblioteca-2026-12-27.md`
(«Acepto las recomendadas»):

1. **Los títulos en inglés van con mayúscula solo inicial**, como los de español y como pide APA (campaña M5; mueve
   carpetas y reescribe Zotero en la misma operación).
2. **Las etiquetas de proyecto dejan de ser etiquetas**: pasan a mesas de trabajo y colecciones de Zotero. En
   `vocabulario/etiquetas.yml` siguen «por revisar» hasta su campaña, que escribe colecciones y no es M1.
3. **`metadatos-pdf embed` deja de escribir sobre los originales** (M8).
4. **Cuatro columnas nuevas**: `#titulo_original`, `#editores`, `#traductores` y `#nivel` (se crean con la campaña
   que las llena: M2 el nivel, M4 y M5 las otras).
5. **El vocabulario vive en `biblioteca-studio/vocabulario/`** (ya está, §2.18).
6. **Una referencia sin archivo vive solo en Zotero**: no se crea registro vacío en Calibre para los 98 ítems sin
   libro; el registro bibliográfico (M7) los publica igual.

**M1 escribe en las dos bases, con las mismas reglas.** Con la política «Zotero manda» (§1.7) el sincronizador no
lleva a Zotero un valor que Zotero ya tiene: una editorial o un ISBN corregidos solo en Calibre quedarían como
conflicto para siempre y las citas seguirían con la grafía vieja. Por eso las reglas son un módulo puro
(`migraciones/higiene.py`) que usan `migraciones/pasos/m1.py` (Calibre, por el motor de campañas) y
`migraciones/zotero_higiene.py` (Zotero, por su puerta). Cada lado ensaya sobre una copia, lee de vuelta y prueba su
deshacer; se aplican juntos, con las dos aplicaciones cerradas.

- **Qué entra**: etiquetas obsoletas con otra etiqueta por destino; grafías variantes de editorial; ISBN válido a 13
  dígitos sin guiones; DOI sin prefijo de URL; idioma que falta en Calibre y Zotero tiene; `#edition` 0; en Zotero,
  además, el idioma que no es ISO 639-1.
- **Qué no entra y sale como «revisar a mano»**: los ISBN inválidos y los pares (serie, índice) repetidos, porque
  decidir el valor correcto exige mirar la obra. Tampoco las etiquetas que pasan a `#sub_tipo` (M2) ni las de proyecto.
- **Criterio de la forma única de una editorial** (cabecera de `vocabulario/editoriales.yml`): el nombre con que firma,
  sin razón social ni artículo inicial del inglés; un sello distinto no es variante. La siembra de M0 tomaba la grafía
  más usada y daba formas contradictorias («Alianza Editorial» sin «S. A.» y «Editorial Gedisa, S.A.» con ella), además
  de un error («Econométrica» por «Econometrica»).
- **Las etiquetas automáticas de Zotero no se tocan**: no cruzan a Calibre y borrarlas sería perder información.

Pruebas: `tests/calibre/test_higiene.py` (4). Simulado el 2026-12-27 (`migraciones/m1-2026-12-27/`,
`migraciones/zotero-higiene-2026-12-27/`) y **aplicado el mismo día** con el sí del autor («Aplica M1»): 99 valores en
Calibre y 68 ítems en Zotero, leídos de vuelta sin diferencias; una segunda pasada ya no propone nada.

### §2.20 El tipo documental en su columna: M2 reubica, no vuelve a juzgar (simulada, 2026-12-27)

`#clasificador` es la unidad docente; el género de un documento va en `#sub_tipo` y el tipo en `#item_type`. La
medición del 2026-12-27 explica por qué P3b «se deshizo solo»: **toda la ingesta escribe el género en
`#clasificador`** (`TIPOS` de `lib/ingresar.py`, `ingesta/lib/identificar.py` y `catalogar.py`, `lib/traer.py`,
`ingesta/lib/paquetes.py`, `CLASIFICADOR_DEFECTO`), y casi todos los valores no docentes entraron por ahí desde
septiembre de 2026.

- **`migraciones/pasos/m2.py` reubica el dato y no juzga de nuevo ningún libro**: el valor con destino `#sub_tipo:x`
  pasa a `#sub_tipo`; el que no tiene destino («Libro», «Normativa», «Informe») se vacía solo si `#item_type` ya lo
  dice, o la serie en «Serie», «Número» y «Estudios economicos»; las etiquetas de tipo pasan a `#sub_tipo` si el libro
  no tiene otro; `#sub_tipo` cambia su enumeración heredada (84 valores en inglés, dos en uso) por los 16 del vocabulario.
- **Precedencia**: el subtipo que el libro ya tiene; después el de `#clasificador`; después las etiquetas, de la más
  específica a la menos (`organigrama` gana a `documento_oficial`, que lo incluye).
- **Lo que se contradice no se toca** y sale como «revisar a mano»: una «Monografía» que es Thesis, un «Documento de
  trabajo» que es Journal Article, una «Normativa» que es Document.
- **Queda una decisión del autor**: `documento_oficial` en un libro que ya tiene otro subtipo (un informe técnico de
  un ministerio). «Oficial» dice quién lo emite, no qué género es; `#sub_tipo` admite un solo valor. La simulación deja
  la etiqueta donde está.

**No se aplica hasta que** (1) la ingesta escriba `#sub_tipo` y deje `#clasificador` para lo docente (si no, vuelve a
crecer, y al borrar las filas obsoletas de `vocabulario/unidad_docente.yml` la puerta negaría cada alta); (2) exista el
lado de Zotero, que quite las mismas etiquetas (con «Zotero manda» el sincronizador no las quita); y (3) el autor
decida lo anterior. Fuera de este paso: la columna `#nivel` (pide juicio libro por libro) y los 23 tipos sin mapeo.

### §2.21 El rótulo de género de la catalogación se traduce al escribir (2026-12-27)

Condición (1) de §2.20, con el sí de Edison («Cambia la ingesta»). La ingesta y el TSV de catalogación nombran el
género con un rótulo («Informe técnico», «Normativa», «Guía») en su columna `clasificador`. Ese rótulo ya no se
escribe en `#clasificador`:

- **`vocabulario/generos.yml`** dice a dónde va cada rótulo: a un valor de `#sub_tipo`, o a ninguna columna cuando
  `#item_type` ya lo dice (un «Libro» es un Book). Es un archivo propio porque debe sobrevivir a M2: las filas
  «obsoletas» de `unidad_docente.yml` se borran al cerrar la campaña.
- **Un solo traductor**: `vocabulario.tipo_documental(rótulo)`, que la puerta ofrece como `campos_de_tipo()`
  (`lib/escribir.py`) y como `vocabulario.py tipo-documental` para Bash. Lo usan los cuatro escritores:
  `ingesta/lib/catalogar.py`, `lib/ingresar.py`, `ingesta/lib/paquetes.py` y `catalogacion/lib/metadata.sh`.
  Solo una unidad docente vigente llega a `#clasificador`.
- **La columna `clasificador` del TSV, del ledger y de las fichas no cambia**: es el rótulo con que se catalogó, y los
  registros ya escritos siguen leyéndose. Un rótulo válido es el que conoce el vocabulario (`rotulos()`), no la
  enumeración de Calibre; así lo validan `catalogar.py` y `lib/catalogar_ia.py`.
- **Guarda**: `tests/calibre/test_vocabulario.py` falla si un escritor de `ingesta/`, `lib/` o `catalogacion/` vuelve
  a llevar un `#clasificador:` literal.

**Va junto con M2**: hasta que la campaña cambie la enumeración de `#sub_tipo`, Calibre no admite los valores nuevos.
Este cambio y `migraciones/main.py M2 --aplicar` entran a `main` en la misma operación.

### §2.22 El lado de Zotero de M2 y el orden de aplicación (2026-12-27)

Condición (2) de §2.20. `migraciones/zotero_m2.py` quita del ítem de cada libro las mismas etiquetas de tipo que
`migraciones/pasos/m2.py` le quita en Calibre, y ninguna más: calcula el plan de Calibre sobre una copia y lo traduce por
`#zotero_key`. No decide nada por su cuenta, así los dos lados no pueden divergir.

- **El ciclo de una campaña de Zotero es uno solo**: `zotero_higiene.campana()` (plan, registro, ensayo sobre copia con
  lectura de vuelta y deshacer, y la puerta con `--aplicar`). M1 y M2 lo comparten; una campaña nueva aporta solo su plan.
- **Orden de aplicación de M2**, con Calibre y Zotero cerrados: (1) `zotero_m2.py --aplicar`; (2) `main.py M2
  --aplicar`; (3) fusionar la rama (la ingesta de §2.21). Zotero va primero porque su plan se deduce del de Calibre:
  aplicado Calibre, ya no hay de dónde deducirlo.
- **El subtipo no se escribe en Zotero**: hoy no cruza. Llevarlo a `reportType`, `manuscriptType` o `genre` es una
  decisión aparte.

Simulado y **aplicado el 2026-12-27** con el sí del autor («Aplica M2»), en ese orden: 435 ítems en Zotero y 4 024
valores en Calibre, leídos de vuelta sin diferencias. Quedó `#sub_tipo` en 1 203 libros con 12 de sus 16 valores en uso,
y `#clasificador` no docente bajó de 2 380 libros a 45 (los que el tipo contradice). Al cerrar se borraron del
vocabulario las filas obsoletas que ya nadie usa (15 de la unidad docente, 2 subtipos, 2 etiquetas): desde ahora la
puerta niega un género en `#clasificador`. **Efecto que la campaña dejó a la vista**: 170 libros tenían una etiqueta de
tipo como única etiqueta y quedaron sin ninguna (de 195 a 365 sin etiquetas); les falta materia, que es trabajo de M3.

### §2.23 `documento_oficial` sale del libro que ya tiene otro subtipo (2026-12-27)

Decisión de Edison («Quítala») sobre lo que §2.20 dejó abierto: «oficial» dice quién emite el documento, no qué género
es, y eso ya lo dice la editorial. La regla entró en `migraciones/pasos/m2.py` y se aplicó como segunda pasada
(`migraciones/pasos/m2b.py`, que solo le da registro propio): 84 ítems en Zotero y 86 libros en Calibre, en ese orden.

- **Excepción**: 4 libros con otro subtipo y **sin editorial** conservan la etiqueta, porque en ellos es lo único que
  dice que el documento es oficial. Sale cuando tengan editorial (M3).
- **Un tropiezo y su arreglo**: la segunda pasada de Zotero escribió su deshacer con el mismo nombre que la primera y
  lo pisó. El de la primera se rehízo desde su plan registrado (`migraciones/zotero-m2-2026-12-27/plan.json`, idéntico
  al aplicado) como `zotero-m2-2026-12-27-deshacer.json`; desde entonces el nombre lleva la hora. Para deshacer las
  dos, primero la segunda (`…-b-deshacer.json`).

### §2.24 M3 rellena solo vacíos, primero con lo que ya está en la máquina (2026-12-27; aplicada)

M3 se parte en dos. **M3 local** (`migraciones/pasos/m3.py`) no sale a la red y nunca cambia un valor que el libro ya
tiene: páginas del PDF (`pdfinfo`), el ISBN de un libro o el DOI de un artículo cuando las primeras páginas lo rotulan y
hay uno solo, la clave `norma:` de una ley por su título, y lo que el ítem de Zotero tenga y Calibre no. **M3 con
fuentes abiertas** (Crossref, OpenLibrary, por ISBN o DOI) es otro paso, que sale a la red y se aprueba aparte; M3
local le prepara el terreno, porque sin identificador no hay cotejo.

- **No hace falta un lado de Zotero**: son vacíos, y el sincronizador de cada madrugada rellena en Zotero lo vacío.
- **Lo que el ensayo corrigió**: la fecha `0101-01-01` de 342 ítems de Zotero es la fecha vacía de Calibre, publicada
  alguna vez; no se toma como fecha y queda como hallazgo (limpiarla es una campaña de Zotero). La clave de norma se
  deduce solo en la norma misma: una sentencia o un proyecto de ley llevan en el título la ley que citan.
- **A mano**: el libro cuyo texto da varios ISBN (impreso, electrónico, obra completa) y el ISBN que saldría para dos
  libros o que otro ya lleva.
- Simulación del 2026-12-27 (`migraciones/m3-2026-12-27/`): 1 269 valores; páginas 1 066, ISBN 173, clave de norma 16,
  resumen 7, DOI 4, editorial 3. **Aplicada el mismo día** con el sí del autor («Aplica M3»), leída de vuelta sin
  diferencias; deshacer en `$RESPALDOS_DIR/biblioteca/migraciones/M3_2026-12-27/`. Sin páginas quedan 259.

### §2.25 M3R: el cotejo con fuentes abiertas toma solo lo que no puede ser de otra obra (2026-12-27; aplicada)

`migraciones/pasos/m3r.py` pregunta a Crossref por cada DOI y a Open Library por cada ISBN (envía el identificador y
nada más) y rellena vacíos de editorial, fecha, páginas y resumen. Tres guardas, las tres salidas del ensayo:

- **El título de la agencia debe ser el de la biblioteca** (`verificar_ids.mismo_titulo`). Si no, nada se toma: 10
  libros, entre ellos identificadores que son de otra obra (hallazgo para corregir a mano) y traducciones.
- **La editorial se toma solo si la biblioteca ya la conoce con esa grafía**, tras quitarle «The» y la razón social.
  Las agencias escriben «The MIT Press», «MIT Press Ltd», «JSTOR» o «Independently Published»: tomarlas desharía M1.
  Las 43 que no se conocen quedan en la propuesta para decidir su forma en `vocabulario/editoriales.yml`.
- **El resumen en inglés de un libro en español no se toma** (4), ni el de menos de 120 caracteres.

Las respuestas quedan en caché (`$XDG_CACHE_HOME/migraciones/m3r-fuentes.json`): aplicar usa lo que la simulación trajo.
Simulación (`migraciones/m3r-2026-12-27/`): 551 libros con identificador y algún vacío; 238 valores (resumen 136,
editorial 41, páginas 37, fecha 24), **aplicada el mismo día** con el sí del autor («Aplica el cotejo»); deshacer en
`$RESPALDOS_DIR/biblioteca/migraciones/M3R_2026-12-27/`. Open Library no tiene 98 de los ISBN. **Límite**: el cotejo solo alcanza a quien
tiene DOI o ISBN (713 de 5 255 libros); para el resto no hay fuente abierta que consultar sin adivinar.

### §2.26 La fecha vacía de Calibre sale de Zotero (2026-12-27; aplicada)

342 ítems llevaban «0101-01-01», que es como Calibre guarda «sin fecha»: la publicó una versión anterior del
sincronizador (los ítems se modificaron en julio y octubre; hoy `year_of` solo admite años desde 1500 y ya no cruza).
`migraciones/zotero_fecha_vacia.py` quita el campo por la puerta; el plan de una campaña de Zotero admite desde ahora
`None` como «el campo no existe». Aplicada con la autorización general del autor del 2026-12-27; deshacer en
`$RESPALDOS_DIR/biblioteca/puerta/migraciones/zotero/`. La fecha verdadera llega de Calibre cuando el libro la tenga.

### §2.27 Un escritor no vuelve a poner una etiqueta obsoleta (2026-12-27)

La puerta admite con aviso un valor obsoleto, para no romper un lote a medias; pero entonces una ficha vieja o un
catalogador reabrirían M1 y M2 una etiqueta a la vez. `escribir.etiquetas_vigentes()` las traduce al escribir: la
que tiene otra etiqueta por destino pasa a ella, y la que se fue a otra columna o no tiene destino se quita. La usan
`ingesta/lib/catalogar.py`, `lib/ingresar.py` e `ingesta/lib/paquetes.py`.

### §2.28 M5, la parte mecánica de los títulos, en los dos lados (2026-12-27; aplicada)

`migraciones/titulos.py` tiene las tres reglas que no piden juicio: numeral romano a mayúscula, la tilde de una lista
cerrada de palabras (en libros en español) y el punto final. 140 títulos en Calibre (`migraciones/pasos/m5.py`) y 146 ítems en
Zotero (`zotero_m5.py`), revisados uno por uno antes de aplicar, con la autorización general del autor del 2026-12-27.

- **Mueve carpetas**: Calibre renombra la carpeta del libro con su título. Se probó antes con un archivo real en una
  biblioteca de juguete; después de aplicar, cada archivo que la base nombra está en disco y, tras correr el
  sincronizador (110 «reparar ruta»), ningún adjunto enlazado de Zotero quedó roto (4 857 de 4 857).
- **El deshacer no es restaurar `metadata.db`** (nombraría carpetas que ya no existen): es aplicar
  `migraciones/m5-2026-12-27/plan-inverso.json` por la API, que es lo que hace el `deshacer.sh` de
  `$RESPALDOS_DIR/biblioteca/migraciones/M5_2026-12-27/`.
- **No se hizo, porque pide leer cada caso**: las mayúsculas de 386 títulos en inglés (pasarlos a inicial sin una lista
  de nombres propios rebaja «Phillips», «Keynes» o «Bayesian»), y la edición (21), el tomo (45) y el año (21) dentro
  del título, que hay que llevar a su campo uno por uno.

### §2.29 M4: de los autores, nada se puede corregir sin leer o sin mover la biblioteca (2026-12-27)

Medido antes de escribir nada, y sin aplicar ninguna campaña:

- **La coma literal de 828 autores no se cambia a `|`.** El nombre visible es el mismo; el ensayo de `migraciones/pasos/p2.py`
  mueve 1 416 carpetas de libro (y las deja como «Jean_ Tirole»). Es un cambio estructural sin beneficio visible.
  **Decidido por el autor el 2026-12-27 («Ciérralo»): no se hace.** `migraciones/pasos/p2.py` queda como registro.
- **Los 78 de autor desconocido no tienen fuente local**: en Zotero el creador también es «Unknown». La cifra «47 los
  tiene Zotero» de la propuesta contaba ese creador. Hay que leer cada PDF.
- **Los 71 de un solo token son casi todos corporativos** (KDE, NASA, StataCorp) y están bien.
- **Variantes**: quedan 5 grupos (p. ej. «Jeffrey M| Wooldridge» y «Jeffrey M.| Wooldridge»); se unen a mano en Calibre
  en dos minutos, y moverían tres carpetas.

### §2.30 M6: los huecos se cierran solos; los duplicados los decide el autor con la evidencia (2026-12-27)

- **Huecos**: los 59 libros sin ítem eran leyes y sentencias del 22 y 23 de diciembre que esperaban en la cola;
  `lib/importar_zotero.py --aplicar` los creó por la puerta (59 nuevos, 0 dudosos) y ya ningún libro está sin
  `#zotero_key`. Los 98 ítems de Zotero sin libro se aceptan (decisión 6 de §2.19).
- **Duplicados**: `migraciones/m6_informe.py` (solo lee) agrupa por identificador y por título y autor y calcula la suma
  de cada PDF. De 44 grupos, **ninguno es el mismo archivo byte a byte**: son ediciones, traducciones, versiones de una
  norma o sesiones de un curso con el mismo título. Fundir borra un registro y no se hace sin leer: el informe queda en
  `migraciones/m6-2026-12-27/duplicados.tsv` y la orden es `lib/ingresar.py fundir <lista.json> --aplicar`.

### §2.31 `embed` no escribe en los originales (2026-12-27; decisión 3 de §2.19)

`metadatos-pdf/main.sh embed --aplicar` sale con 64 si `--root` está dentro de `$BIBLIOTECA_DIR` (`all` hace solo
`register`). No corría en ningún timer: era una orden a mano que reescribía los PDF. El metadato a nivel de archivo es
el `metadata.opf` de Calibre; un PDF con metadatos incrustados, para compartir, se genera sobre una copia. Probado con
una biblioteca de juguete (dentro, 64; fuera, sigue su curso), nunca contra la real.

### §2.32 Lo que el programa de metadatos deja sin hacer, y por qué (2026-12-27)

El autor pidió seguir solo con todas las fases. Se hizo lo que una regla decide sin leer y se puede deshacer; quedó
fuera lo que pide juicio, borra registros o cambia a otros repos en producción:

- **M4** (autores) y lo no mecánico de **M5** (títulos): §2.28 y §2.29.
- **Fundir duplicados** (M6): borra un registro; el informe está listo (§2.30).
- **Etiquetas de proyecto a colecciones** (decisión 2): 18 etiquetas en unos 1 170 libros. Cuatro no son de proyecto
  («congreso», «ensayos», «norma», «preuniversitario») y para las demás hay que decir qué colección o mesa las recibe;
  quitarlas antes deja al autor sin su forma de reunir cada trabajo.
- **`TYPE_MAP`** (23 libros «sin mapeo de tipo»): añadir `Standard`, `Preprint` y `Computer Program` cambia la
  conducta que fijan las pruebas de caracterización del sincronizador; va con una sesión que rehaga su referencia.
- **Columnas nuevas** (`#nivel`, `#titulo_original`, `#editores`, `#traductores`; decisión 4): crear una columna cambia
  el esquema que leen siete programas; va con M7.
- **M7** (registro bibliográfico único y migración de `core`, Yachay, Qillqa y datafw) y **M8** (libro de sincronía,
  bandeja de conflictos): son desarrollo en varios repos, uno de ellos en producción, y no una campaña de datos.

### §2.33 El registro bibliográfico: una obra, un registro (M7, primer paso; 2026-12-27)

`lib/registro.py` lee las dos bases en solo lectura y publica `$XDG_STATE_HOME/biblioteca/registro.json`: un registro
por obra en **CSL-JSON** más un bloque `ecosistema`. Es aditivo: `indice.json` y todo lo que hoy se consume siguen igual.

- **Quién manda en cada campo** (propuesta §4.2): lo bibliográfico sale de Zotero, por el campo de cada tipo (una ley,
  `nameOfAct` y `dateEnacted`); lo que Zotero no tiene lo rellena Calibre y queda nombrado en `ecosistema.de_calibre`.
  El archivo, los formatos, el tipo, la unidad docente, las etiquetas y la serie salen de Calibre.
- **`id`** es la clave para citar; sin ella, `calibre-<id>` o `zotero-<clave>`. Dos obras con la misma clave no se
  pisan: la segunda toma el nombre de su origen y la clave sale en `claves_repetidas`.
- **`huella`** de cada obra (16 hex de la suma de su forma canónica) y del registro entero: un consumidor compara
  huellas y refresca solo lo que cambió. `generado` no entra en la huella.
- Un ítem de Zotero sin libro se publica igual (decisión 6); notas, adjuntos, anotaciones y la papelera, no.
- El autor de un libro sin ítem va como `literal`: Calibre no distingue apellido de nombre y no se adivina.
- Simula por omisión y dice qué cambiaría frente a lo publicado; `--aplicar` publica de forma atómica.

Medido el 2026-12-27: 5 353 obras (5 255 con libro, 98 solo en Zotero), todas con clave para citar y ninguna
repetida; 5 MiB; un segundo. Desde el mismo día lo publica `koreader-calibre-sync` cada 30 minutos, después del índice
(`ExecStartPost` con «-»: si falla no marca fallida la sincronización). **Falta** (M7, pasos siguientes): migrar a
los lectores uno por uno (`core/py-common/biblioteca.py`, Yachay, Qillqa, datafw) y el generador único de `.bib` (§2.34).

### §2.34 Un solo generador de entradas BibLaTeX (M7; 2026-12-28)

El manifiesto de este repo y Yachay escribían el mismo bloque de `references.bib` con reglas distintas, y ganaba el
último: sobre los 5 255 libros, 2 933 entradas no coincidían. Ninguno era el bueno. El manifiesto no reconocía «Journal
Article» (con espacio) y daba los artículos como `@misc`; Yachay no escribía la edición, la sigla ni «Diapositivas», y
recortaba el número de algunas normas («Decreto Supremo 017-93-»). La revista no la escribía ninguno.

- **El generador es `core/py-common/biblatex.py`** (`entrada(libro, clave, ficha)`, pura): `core` es lo único que cargan
  los dos. El manifiesto decide qué obras van y con qué clave; Yachay le pasa además las fuentes que no son de la biblioteca.
- **El libro sale de Calibre en vivo; la ficha, del registro** (§2.33), y solo aporta la revista o el libro que contiene la
  obra, con volumen, número y páginas. Sin registro la entrada sale igual, con menos datos.
- Un artículo cuya revista no se conoce sigue como `@misc` con su institución: un `@article` no la imprimiría.
- «Unknown» no se escribe como autor. `doi` y `url` van literales: escapar el «_» rompía el enlace.
- Una fuente nueva sin clave toma la de Zotero antes que una derivada. **Las claves ya escritas no cambian.**

Frente al manifiesto anterior cambian 293 entradas, casi todas artículos que ganan su revista. Los `.bib` existentes no
se tocaron: cada uno cambia cuando se regenere. No cubre la exportación de listas de Biblioteca Studio
(`studio/biblioteca_app/servicios/bibliografia.py`), que no escribe en ningún escrito. Queda sin resolver, de antes: toda
norma lleva `note = {Perú}`, también una constitución extranjera.

## 3. KOReader

### §3.1 Sidecars por hash (2026-08-09)

`document_metadata_folder = "hash"` y los `.sdr` en `~/.config/koreader/hashdocsettings/`; renombrar
en Calibre ya no rompe el emparejamiento, que se hace por el MD5 parcial de KOReader cacheado en
`#ko_md5`.

### §3.2 El respaldo de KOReader va a un repo de datos propio (FG3, 2026-09-15)

`KOREADER_RESPALDO_DIR`, no `~/.dotfiles`, y excluye `settings.reader.lua` porque lleva credenciales
`kosync`. *Precisión (ola 2a, K6):* el volcado de `statistics.sqlite3` se hace con `CORE_PYTHON`
(`iterdump`), porque los timers ya no llevan el `sqlite3` de anaconda.

### §3.3 `--apuntes` simula por omisión (2026-11-18)

`koreader/main.sh --apuntes ID RUTA [TEXTO]` escribía en `#apuntes` al invocarse: era la última orden de la suite sin
simulación previa (normativa 5.10; lo halló la guía práctica del flujo, `prompts/00 metodo/GUIA_FLUJO_DE_CONOCIMIENTO.md`
§9). Ahora dice qué enlace escribiría y en qué libro, sin abrir la puerta, y solo con `--aplicar` escribe (Calibre cerrado,
candado y respaldo). Los dos llamadores del repo piden `--aplicar` (`lib/enlazar_notas.py`, que ya simulaba por su
cuenta, y el complemento de KOReader, que lo pide tras el gesto del lector; `koreader-plugin/prueba_koreader.sh` lo
comprueba). De paso, el TEXTO opcional ya no se traga la opción siguiente, y sin TEXTO la orden ya no salía en silencio
(el `shift` de más con `set -e`). Lo que la llama desde fuera (el preset `apuntes_clase` de la skill `learning`, el paso
08 del Método, la guía del flujo) añade `--aplicar` tras simular; si no, el enlace no se escribe y la orden lo dice.

## 4. Organización del repositorio

### §4.1 `lib_comun/` son envoltorios de `core/` (FS2, 2026-09-07)

No se amplían; el código nuevo carga `core/env.sh` o `core/env.py` directamente. Desde la ola 2a
ninguna suite de este repo los usa; quedan para `scripts_for_fuentes` hasta C4.

### §4.2 Una campaña es una carpeta con su registro y su deshacer (2026-09-30)

*Superada por §4.8.*

### §4.3 `catalogacion/fichas/` y `resumen_catalogacion.tsv` son el registro de esa suite (D12, 2026-09-20)

Las fichas y las filas nuevas las escribe `scripts_for_fuentes/ingesta`; aquí solo se aplican al
catálogo. Una ficha cita su proyecto por id (`proyecto: meta`), no por ruta (normativa 1.10, K7).

### §4.4 Un solo incrustador de PDF (auditoría A7, 2026-08-10)

`metadatos-pdf embed`, con InfoDict y XMP Dublin Core; el de `scripts_for_zotero` quedó
absorbido.

### §4.5 Los timers se instalan con la herramienta (2026-09-20)

*Superada por §4.9.*

### §4.6 La crónica de una campaña nueva va a su carpeta y al commit (2026-10-04)

La bitácora `historial/campanas-sobre-la-biblioteca.md` cubre hasta 2026-10-01, está cerrada y no
se reabre.

### §4.7 La interfaz que usan otros repos vive en `consumidores.md` (2026-10-04)

`lib_comun/`, el registro de catalogación, la puerta y el candado. `lib_comun/` se conserva
mientras tenga consumidores.

### §4.8 Las campañas cerradas salen al historial de git (ola 2a, K8, 2026-10-05)

`script_normalizacion_metadatos` (11 campañas aplicadas) salió del árbol con `git rm`; se lee en
`467c8a7`. Las campañas de la ola 2b usarán la plantilla común de `migraciones/` (simular,
respaldar, aplicar, reescribir `attachments:`, verificar, deshacer) por la puerta.

### §4.9 Los timers son plantillas en `systemd/` (ola 2a, K6, 2026-10-05)

Con `@RAIZ@` → `%h/<ruta bajo el HOME>`, `SuccessExitStatus=75` y un PATH sin anaconda (P221).
`systemd/instalar.sh` simula por defecto, instala con `--aplicar` y compara lo instalado con la
plantilla con `--verificar`; `--instalar-timer` de las suites lo delega. `~/.dotfiles` no las
gestiona; si el repo cambia de carpeta, se reinstalan con la herramienta.

### §4.10 Las rutas salen de `core/env.sh` (ola 2a, K6, 2026-10-05)

Los `config.sh` cargan `core/env.sh`: ni `$HOME/Documents` ni `~/Zotero` de respaldo. El estado de
las suites (marca de la orquestación, último sync, plan de Calibre) vive en
`$XDG_STATE_HOME/biblioteca/<suite>/`.

## 5. Qué es este repo

### §5.1 Dos adquisiciones, dos sistemas (2026-09-06)

Datos y documentos se adquieren por separado: los datos, `datafw/connectors` hacia
`datafw/data/raw/`; los documentos, este repo hacia Calibre y Zotero. Confundirlos fue el error que
originó el sistema: un artículo y una serie no se guardan ni se citan igual. Comparten la
maquinaria de red y hash (§7.1) y el modelo de procedencia, no el destino.

### §5.2 El único lugar de fuentes del ecosistema (2026-09-06; M10 D6, 2026-09-15)

Aquí se descarga, se identifica y se cataloga; un proyecto (informe, curso, post) solo conserva su
`fuentes.yml`. La ingesta del CIL del despacho (`CIL/00_ingesta`), el manifiesto del marco legal y
`script_ingesta_recursos` de `biblioteca-studio` se mudaron aquí; cuando el CIL se disolvió
(M10 D6), `entrada/` pasó a ser la zona de aterrizaje. Nada del despacho queda en el repo: el
marco legal es dato público, no del cliente. La procedencia de cada carpeta:
[historial/procedencia-de-las-carpetas.md](historial/procedencia-de-las-carpetas.md).

### §5.3 Ningún proyecto escribe su propio descargador (2026-09-06)

Si un documento hace falta y su fuente no existe, se añade aquí como `fuentes/<nombre>/` (dos
archivos), no como un script en el proyecto. Lo recoge `meta/docs/historial/ARQUITECTURA.md` §2 (la fila de
este repo) y `prompts/skills/fuentes-documentales/references/paso-01-localizar-descargar.md`.

### §5.4 El marco legal: el dato se queda, el código se fue (2026-09-06; M10 D6, 2026-09-15; DOC10, 2026-10-04)

El marco legal se descargó el 2026-07-31 en el CIL del despacho con dos scripts propios (una descarga
y un localizador de normas); lo que no se pudo bajar, recortar ni leer quedó anotado en el registro
que hoy es `registro/marco-legal-pendientes.md`. El 2026-09-06 el código se retiró: localizar una norma
por su número pasó a `fuentes/congreso/` y la descarga a la maquinaria compartida (§7.1). Cuando el CIL
se disolvió (M10 D6), los PDF quedaron en Calibre (serie «Marco legal NN - …») y en
`manifiestos/marco_legal/` se quedó solo el dato: el manifiesto que `ingesta` lee para los metadatos
de las normas y los dos scripts que lo arman, que desde entonces exigen `MARCO_LEGAL`. Esa carpeta
llevaba un README `archivado` con esta bitácora; como la carpeta sigue viva, su README volvió a ser
una puerta `activa` (§15.2 no prevé un README archivado para una carpeta en uso) y la bitácora vive
aquí y en `git log -- manifiestos/marco_legal/README.md`.

## 6. Ingesta y catalogación

### §6.1 Subir no es catalogar (2026-09-06)

Una ingesta de material de cursos encontró que la mayor parte de los PDF «nuevos» ya estaban en
la biblioteca. Desde entonces `ingesta` e `ingesta_cursos` (hoy `ingesta cursos`, §6.8) deduplican por huella y por título
normalizado más páginas antes de `calibredb add`, no inventan grafías de autor (por tokens contra
los autores existentes, o `Unknown`) ni etiquetas fuera del vocabulario cerrado.

### §6.2 Cómo queda un documento en Calibre (2026-09-06)

Serie = la carpeta de origen; en documentos oficiales el autor es la institución y nunca el
`Author` del PDF; títulos de norma con su número; etiquetas solo del vocabulario cerrado. Todo en
**una** llamada `set_metadata` por libro: eran siete y costaban unos cuarenta minutos por cada
doscientos documentos. La tabla completa: `ingesta/README.md`.

### §6.3 Paquetes: un libro por ley, no uno por anexo (2026-09-06)

Los anexos del presupuesto del MEF (decenas por ley) catalogados sueltos habrían dado cientos de
entradas para una decena de documentos. El principal es el libro; los anexos van a la carpeta
`data/` de su entrada en Calibre (`PAQUETES_JSON`). Los principales se reconocen por **prefijo**,
no por subcadena, porque un anexo puede llevar el nombre de la ley.

### §6.4 Las variantes OCR son formatos, no libros (2026-09-06)

`X.ocr.pdf`, `X_ocr_buscable.pdf` y `X_texto.pdf` pasan a ser el formato con texto del libro de
`X.pdf` (`ingesta/main.sh ocr`). Los PDF oficiales del Congreso tienen la capa de texto corrupta
(hallazgo del 2026-07-31, `fuentes/congreso/README.md`): todo documento del Congreso pasa por
`ocrmypdf -l spa`.

### §6.5 Primero el manifiesto, después el borrado (2026-09-11)

Dos PDF de una tesis se borraron sin quedar registrados porque `archivar` borraba antes de
escribir el manifiesto. El orden se invirtió: si registrar falla, el original sigue en su sitio.

### §6.6 La ficha de catalogación canónica vive en `biblioteca-studio` (D12, 2026-09-20)

`ingesta/fichas/<sha8>_<slug>.md` es un borrador; `catalogar --aplicar` escribe la ficha con id en
`biblioteca-studio/catalogacion/fichas/` y su fila en
`resumen_catalogacion.tsv`. Las fichas existentes no se mudan. El doctor avisa si
`ingesta/fichas/` conserva borradores.

### §6.7 El `.ris` sale de Calibre, no del ledger (2026-09-30)

Los `.ris` que `zotero` generaba desde las columnas del ledger nunca llegaron a importarse y no
servían: enlazaban rutas que Calibre ya había movido y escribían `AU` en el orden que Zotero lee
al revés. Desde entonces cada entrada sale de Calibre tal como está (`biblioteca.ris` del
resolutor). Los antiguos se retiraron, fuera de git, a una carpeta de obsoletos con su explicación,
que fue a la papelera el 2026-12-22 con los demás `.ris` sueltos (§2.17).

### §6.8 `ingesta_cursos` se funde en `ingesta cursos` (ola 2, F3, 2026-10-05)

Las dos suites compartían ledger, catalogación y, desde F2, la puerta de escritura; la de cursos llevaba su
propia configuración, su respaldo dentro del repo y un envoltorio propio del resolutor. Pasa a
ser el comando `ingesta/main.sh cursos` con sus módulos `ingesta/lib/cursos_*`, sus valores en
`ingesta/config.sh` §Cursos y el resolutor de `core/py-common` llamado directamente. La simulación anuncia
lo mismo que antes (`tests/fuentes/test_ingesta_cursos.py`) pero ya no deja informes; `ORIGINALES_DIR` deja la carpeta
retirada de `meta/reparaciones/` y va a `$RESPALDOS_DIR/biblioteca/fuentes/originales-cursos`.

### §6.9 Las fichas provisionales no se versionan (ola 2, F6, 2026-10-05)

`ingesta/fichas/` acumulaba 812 borradores sin rastrear. Se clasificaron por su cabecera (la primera línea y el
frontmatter, sin leer el cuerpo) y por su fila en `ingesta.tsv`: ninguno correspondía a una obra con
`calibre_id` (la ficha de lo catalogado ya está, con su id, en `biblioteca-studio`); 35 llevaban la marca
«sustituida» y 777 eran borradores sin obra (773 de filas de `pendientes.tsv` aún sin catalogar, de
`datafw/data/raw`, y 4 sin fila). Los 812 se copiaron con `SHA256SUMS` verificado a
`$RESPALDOS_DIR/biblioteca/fuentes/ingesta-fichas-provisionales/` (con `clasificacion.tsv`) y se movieron a los
residuos del programa; `.gitignore` declara la carpeta temporal. Si una de esas filas se cataloga, su borrador
se recupera de la copia o se regenera con `identificar` tras quitar la fila de `pendientes.tsv`.

### §6.10 Los expedientes presupuestales del Congreso: una carpeta por libro (2026-11-16)

Los 18 expedientes del ciclo presupuestal 2022-2027 (378 archivos del portal de proyectos de ley) no se catalogan
uno por archivo: `identificar` les ponía títulos como «61710 AU2909», autor desconocido o el MEF en un reporte de
la DIDP. Se reordenan en `datafw/data/raw/congreso/presupuesto/<año>-<PL>-<etapa>/` con `doc_<id>.pdf` (proyecto,
dictamen, texto sustitutorio aprobado, autógrafa) y `adj_<id>_<nombre>.pdf` (oficios, votación, Junta de
Portavoces, adhesiones, anexos), y `PAQUETES_JSON` los trata como paquete; los metadatos salen del índice del
portal (número, etapa, fecha y descripción), no del nombre del archivo. Serie `datafw congreso - Presupuesto <año>`,
autor del dictamen `Congreso de la República. Comisión de Presupuesto y Cuenta General de la República` (desde 2027,
la Comisión Bicameral), como el 10841. Por decisión de Edison entran solo los anexos sin otra copia; los que repiten
los del MEF van a la papelera. Los escaneados se pasan por `ocrmypdf -l spa --skip-text` antes de catalogar.
Una trampa: en las leyes 2022 y 2023 (10263, 10264), el «PDF de 7 KB» del libro era su **anexo 1** puesto como
formato provisional por `sin_principal`; al entrar el texto de la ley por `add_format` se devolvió a `data/` y se
corrigió su entrada en el manifiesto. Antes de reemplazar el formato de un libro `sin_principal`, mirar qué es.

### §6.11 Las dos verificaciones contra bases públicas eligen libros distintos (2026-11-18)

Biblioteca Studio ofrecía «Verificar contra bases públicas» (`verificacion/main.sh`) y «Verificar por ISBN»
(`--modo isbn`), y como el modo por omisión ya es `isbn` las dos corrían lo mismo (lo halló la guía práctica del flujo,
`prompts/00 metodo/GUIA_FLUJO_DE_CONOCIMIENTO.md` §9). La suite tiene dos selecciones que no se pisan: `isbn`, los
libros con ISBN (o Google, Amazon, Goodreads), con coincidencia exacta en Open Library; y `titulo`, los publicados
**sin** identificador, buscados por título y autor en Open Library y Crossref, con su confianza aproximada. Quedan las
dos operaciones con su nombre: «Verificar por ISBN» (id `verificacion`, `--modo isbn` explícito) y «Verificar por título
y autor» (`verificacion_titulo`, `--modo titulo`), que la ventana no ofrecía. Se descartó unirlas en una sola: la de
título es aproximada y lenta (una consulta por libro, sin caché) y su informe se lee con otra cautela que el de una
coincidencia exacta. De paso, `verificacion/lib/db.sh` resuelve `#item_type` y `#pages` por su etiqueta y no por el
número de su columna (eran la 39 y la 31).

## 7. Maquinaria y dependencias

### §7.1 Se importa la maquinaria de `datafw`, no se reimplementa (2026-09-06)

Superada por §7.4 (2026-10-05).

### §7.2 Solo acceso abierto (FD5, 2026-09-07)

La fuente `articulo` busca un PDF libre por DOI o URL: Unpaywall, después Crossref, después la
etiqueta `citation_pdf_url` de la página. Sin credenciales ni proxies: lo que está tras un muro de
pago no se descarga.

### §7.3 Zotero se alimenta por RIS (2026-09-06)

`zotero` deja un `.ris` que se importa a mano; el alta por el conector local de Zotero es un
intento sin garantía. Ninguna suite toca `zotero.sqlite` ni `metadata.db`.

### §7.4 La red sale de `core/py-common/red.py` (ola 2, F4 y C3, 2026-10-05)

La dependencia de §7.1 hacía un ciclo `datafw ↔ scripts_for_fuentes` (RQ-MAN-04; excepción E5 con plazo
«ola 2»). La red con reintentos, el hash durante la descarga y la validación por bytes mágicos pasan a
`core/py-common/red.py` (stdlib puro); `lib/comun.py` lo carga por `PY_COMMON` y `datafw` se pasa a él en
la ola 3. Dos cambios de comportamiento, a propósito: `descargar` ahora comprueba `%PDF-` en los PDF (el
original no comprobaba nada para esa extensión: una página de WAF servida como PDF entraba en `entrada/`),
y los intermedios TLS que `_lib` traía en `intermedios/` se indican con `RED_INTERMEDIOS` si un portal los
vuelve a pedir. `tests/fuentes/test_red_fuentes.py` corre sin `datafw` en la caja de arena.

### §7.5 Rutas relativas a la raíz y nada personal en el repo (ola 2, F5, 2026-10-05)

Los ledgers `ingesta/ingesta.tsv` y `ingesta/pendientes.tsv` guardaban 2 220 rutas absolutas de la máquina
(`origen` y `ruta_calibre`). Se reescribieron solo en su forma (se quitó el prefijo de la raíz; las que
apuntan a archivos que ya no existen quedan como texto) y el código escribe y lee por `lib/rutas.py`: lo
relativo que empieza por una carpeta de la raíz es relativo a `DOCS_ROOT`; lo demás, a la zona de entrada,
como siempre. El correo de Unpaywall sale del entorno (`FUENTES_CORREO_CONTACTO`, P248); ninguna
configuración carga ya `biblioteca-studio/lib_comun` ni la carpeta personal; `fichas grafia` y `migrar`
respaldan en `$RESPALDOS_DIR/biblioteca/fuentes/fichas/` (P240). `manifiesto todo` en seco da la misma
salida antes y después. `tests/fuentes/test_privacidad_rutas.py` lo vigila.

## 8. El proyecto declara qué usa, no dónde está

### §8.1 Paso 00 ejecutable (FD2, 2026-09-07)

`main.py verificar` responde existe, otra edición o no existe, con las búsquedas hechas, por el
resolutor de la biblioteca y, con `--archivo`, también por los dos ledgers. Con él nacieron las
suites `fichas` y `lecturas`.

### §8.2 `fuentes.yml` en vez de enlaces simbólicos (FD4, 2026-09-07)

Un proyecto referencia cada obra por `calibre_id`, `zotero_key` y `clave_bibtex`; la ruta física la
da el resolutor. `archivar` registra en el manifiesto en vez de dejar un enlace; el modo `enlace`
queda solo por compatibilidad.

### §8.3 Formato único de ficha (FD3, 2026-09-07)

`fichas/config.py` transcribe `prompts/00 metodo/fichas_formato_y_voz.md`; `migrar` llevó las
fichas anteriores a ese formato y es de un solo uso.

### §8.4 El manifiesto de un proyecto de `escritura` vive en `fuentes/` (P5, 2026-09-08)

Cuando la raíz que dicta `REGLAS_RAIZ` tiene una carpeta `fuentes/`, el `fuentes.yml` va ahí, para
que un documento archivado desde `referencias/` no deje el manifiesto suelto en la raíz. Las reglas
se prueban primero contra la ruta tal como se dio y después contra la resuelta, porque
`datafw/data` es un enlace simbólico a un disco externo (2026-09-29).

### §8.5 `references.bib` se genera desde Calibre (2026-09-16)

*Superada por §1.6 (2026-10-06) para los documentos nuevos: citan desde la exportación de Better
BibTeX; los existentes conservan su `references.bib` generado hasta migrarlos.*

`manifiesto/main.py bib` escribe el bloque generado de `references.bib` (APA 7 vía biblatex) y la
`clave_bibtex` de cada entrada; un error se corrige en Calibre y se regenera. Informes y libros se
fechan por año; la fecha completa, solo en normas.

### §8.6 `traer`: los pasos 00 a 03 de una norma, para Inteligencia Legislativa (2026-11-15)

Edison pidió subir normas desde Qillqa sin un módulo nuevo. `main.py traer` no escribe por su cuenta: orquesta lo que
ya existe y pasa por la puerta (`lib/traer.py`): verificar con el resolutor; la ficha en gob.pe (sumilla, fecha,
emisor; fuente nueva `fuentes/gobpe`, que el Congreso no tiene decretos supremos) y el PDF del Congreso para las leyes;
`ingesta bib` con un `.bib` que arma en la caché (campos propios `emisor` y `date`, y `--indice` para el siguiente lugar
de la serie) y `catalogar --aplicar --solo <el archivo>`; el RIS de ese libro (`RIS_IDS`). Simula por omisión; con
Calibre abierto o el candado ocupado sale 75 antes de descargar. Propone la serie y las etiquetas de la norma que la
nueva modifica o reglamenta (por su número o por su nombre en la sumilla). Qillqa (Yachay) solo corre esta orden con
`--json`. Importar el RIS en Zotero sigue a mano (Zotero abierto) y `lectura --enlazar` cierra el puente.

### §8.7 La campaña NORMAS y el RIS de las normas (2026-11-15)

44 normas de «Marco legal» (las tandas del 2026-11-03) entraron como `Document`/«Documento oficial»: su RIS sale `GEN`.
`migraciones/main.py NORMAS` las deja `Statute`/«Normativa» y cambia `documento_oficial` por `norma` y `legislacion`,
sin tocar título, autor, fecha ni serie; se aplica solo con el «sí» de Edison. El RIS de una norma (`core`,
`biblioteca.ris`) lleva ahora su número, fecha completa, título corto y URL, y ya no la serie en `T2`/`M1`, que en
`statute` son el código y el número: unas 300 normas de Zotero quedaron así y piden una campaña propia de Zotero.

## 9. La familia de los studios y Yachay trabajan juntos

Pedido del autor el 2026-11-17: que Biblioteca Studio, LaTeX Studio, Datafw Studio y Yachay (Qillqa) trabajen
sincronizados y se complementen, con lo que Yachay ya hace (el fichado textual, los prompts del ecosistema) también en
los studios, y que un cambio en uno se vea en los demás. Decisiones del autor (preguntadas ese día): **el canal con
Yachay es su API con un token personal** (no la base directa ni copias en archivos); **una sola base de lectura**, de
Biblioteca Studio, donde se juntan los subrayados, notas y resaltados de KOReader, Zotero, Okular y el lector de Yachay,
y también las horas y estadísticas de lectura, para que todas las herramientas lean y escriban ahí; y **primero los
studios**, luego el fichado y los prompts en ellos, y al final la sincronía con Yachay.

Lo que ya estaba sincronizado sin hacer nada: el texto de un escrito y sus fichas viven en `escritura/` (Yachay no
guarda copia en su base): una coma en Yachay es la misma coma en LaTeX Studio, que vigila el archivo y lo recarga; y
al revés, Yachay protege lo suyo con la huella del archivo (409 si cambió).

### §9.1 La biblioteca en LaTeX Studio, y los escritos en Biblioteca Studio (2026-11-17)

`lib/consulta.py` sirve la biblioteca a los otros programas, en JSON: `buscar` (el índice compartido, más el año de
`metadata.db` en solo lectura), `fichas <proyecto>` (las de la carpeta fuentes/fichas del escrito, con el lector único de
`fichas/lib/ficha.py`, y lo que se inserta: la textual como «“cita” \parencite[p.~N]{clave}»), `citar <proyecto>
<calibre_id>` (la única que escribe, y solo en el proyecto: añade el libro a su `fuentes.yml` con la clave de Better
BibTeX y regenera su `references.bib` con el manifiesto, que conserva toda clave existente; simula sin `--aplicar`) y
`usos <calibre_id>` (los escritos que lo declaran o tienen fichas de él). Escritura lo declara en la sección
`biblioteca:` de su `escritura/core/config/latex-studio.yml` (contrato §9 de LaTeX Studio): la pestaña «Citas» busca en toda la
biblioteca con portada y cita (si el libro aún no es fuente, lo añade tras confirmar), muestra las fichas del proyecto
y abre el libro aquí (`biblioteca-studio://libro/<id>`). La ficha editorial suma «Usado en»: los escritos que usan el
libro, y un clic los abre en LaTeX Studio. Las capturas apuntan `WRITING_DIR` a la muestra: ningún escrito real en una
imagen.

### §9.2 La piel de la familia (2026-11-17)

La barra de arriba deja las pestañas y el óvalo de la puerta: las cuatro áreas son chips (la elegida, rellena), la
puerta es un punto con una línea, y lo demás sigue en ⋮ y Ctrl+K, como en Datafw Studio y LaTeX Studio (el mismo
`Chip`). La tarjeta del libro elegido lleva un anillo del color de acento en vez de pintarse entera, y los botones de la
ficha son chips. Sin colores propios, como siempre.

### §9.3 Lo que sigue del programa (en orden)

1. **El fichado y los prompts de Yachay en los studios**: crear y editar fichas textuales desde el PDF (Biblioteca
   Studio y LaTeX Studio) con la norma de fichas y su verificación contra el PDF; los prompts de `prompts/` (los de las
   partes de un escrito y el estudio de obra) para copiar con su traductor y pegar de vuelta, como en Yachay.
2. **La base de lectura** (una sola, de Biblioteca Studio): subrayados, notas y resaltados con su origen (KOReader,
   Zotero, Okular, Yachay) y las sesiones y estadísticas de lectura, con adaptadores de ida y vuelta; lo que se escribe
   en Calibre o Zotero pasa por la puerta (aplicación cerrada, candado, respaldo).
3. **Yachay por su API con token**: un token personal emitido desde Qillqa y una ruta de cambios (las fichas de los
   estudios, los resaltados del lector, el progreso) que los studios consultan y a la que escriben con la huella; toca
   Qillqa en producción, y su reinicio lo corre el autor.

### §9.4 Fichar desde los studios, como en Yachay (2026-11-17)

El punto 1 de §9.3, la mitad de las fichas. `lib/fichar.py` crea y corrige las fichas de un escrito (textual, paráfrasis,
síntesis y fuente) en su carpeta de fichas (fuentes/fichas del escrito) con el lector y escritor único (`fichas/lib/ficha.py`: el frontmatter en su
orden, las secciones de cada tipo, los once rótulos) y la forma de Yachay (`fuentes_escritura.py` de los estudios de Yachay): el
nombre `<clave>-pNNN-<tipo>-<tema>.md` (o `sNN` si la obra no pagina), el literal entre comillas tipográficas, la
localización, «Proviene de» la ficha de fuente, que lista la nueva entre sus derivadas (y nace si falta), y la firma
«Ficha hecha en Biblioteca Studio el <fecha>» en «Observaciones». Corregir exige la **huella sha256 del archivo entero**
con que se abrió: si en disco es otra (Yachay, LaTeX Studio o una mano la cambiaron), no se pisa y se responde
`{"codigo": "ficha_cambiada", "actual": …}`, lo que Yachay responde con 409; una página o un tipo nuevos cambian el
nombre y los enlaces de las otras fichas se corrigen. Cada guardado se **coteja contra el PDF** con el verificador de la
suite (`fichas/lib/verificar.py`): una textual o paráfrasis nueva, o con otro literal, sale `verificada_script` u
`observada` con su detalle; lo que verificó el autor no baja si el literal no cambió.

`lib/consulta.py` lo sirve con `formulario` (los tipos, sus secciones editables y los rótulos: las ventanas pintan el
formulario sin saber de la norma), `ficha`, `nueva_ficha` y `guardar_ficha` (simulan; escriben con `--aplicar`, solo en
la carpeta de fichas y, si el libro aún no es fuente del escrito, en su `fuentes.yml` y su `references.bib` por `citar`) y
`escritos` (todos los de escritura, para elegir el destino). En **Biblioteca Studio**, la ficha editorial suma «Nueva
ficha»: el PDF del libro a la izquierda (el visor de gui-comun) y a la derecha el escrito (primero los que ya usan el
libro), el tipo, la página impresa (con la hoja del PDF al lado), la categoría y las secciones; «Revisar» muestra el
nombre, el cotejo y lo que la norma objeta, y «Guardar la ficha» escribe lo revisado (`studio/biblioteca_app/controladores/fichado.py`,
`studio/biblioteca_app/qml/componentes/DialogoFicha.qml`). En **LaTeX Studio**, la pestaña Citas › Fichas (su decisión §1.19, por las
órdenes que escritura declara en su `latex-studio.yml`). Ninguna de las dos toca Calibre ni Zotero: no son puertas.

Trampa: `fichas/lib/verificar.py` hace `from lib import ficha`, y en Biblioteca Studio `lib` es el paquete de este repo (un
paquete regular le gana a la carpeta sin `__init__` de la suite): `fichar._verificador()` lo carga por su ruta bajo un
`lib` propio y devuelve el de antes (`tests/fuentes/test_fichar_y_ayuda.py` lo vigila).

### §9.5 Los prompts del ecosistema en los studios (2026-11-17)

La otra mitad del punto 1 de §9.3. `lib/ayuda_ia.py` copia el prompt y lee lo pegado, **sin llamar a ningún modelo**: el
autor lo lleva a su chat y trae la respuesta. Qué prompt sirve a cada parte de un escrito lo dice el cuadro de Yachay
(`prompts_por_parte.py` de sus estudios) y cuáles son las veinticinco miradas del estudio de una obra, su catálogo
(`catalogo.py`): los dos son puros y se **cargan por su ruta** (`YACHAY_CODIGO`, por omisión `~/Documents/yachay`), como el
traductor `prompts/scripts/para_ia_externa.py`, para que el cuadro viva una sola vez; sin Yachay, el prompt general de
redacción y ninguna mirada. No se importa el paquete de Yachay (arrastra Tiqsi y su base): el canal con Yachay es su API
(§9.3, punto 3).

- **Una parte de un escrito** (`prompt_parte`, `pegar_parte`; LaTeX Studio, Ctrl+Alt+I): el prompt de su `\componente`,
  traducido, con su sección «4 Entrada» rellena (el escrito, el texto de la parte sin comentarios, las fichas que la
  respaldan por su `uso`, las claves de su bibliografía) y el formato de vuelta de Yachay (un bloque ```latex). Lo pegado
  se comprueba como en `ayuda_componente.verificar`: sin `\componente`, `\section` ni preámbulo, solo claves de su
  bibliografía, las llaves cerradas, las marcas de trabajo (`[H]`, `[VERIFICAR: …]`) quitadas o vueltas `[dato pendiente:
  …]`; vuelve el tramo de antes y el de después, y la ventana lo pone en el editor si el autor acepta (se guarda con Ctrl+S).
- **Un estudio de obra** (`miradas`, `prompt_obra`, `pegar_obra`; Biblioteca Studio, «Estudiar con la IA»): el prompt de
  la mirada (`prompts/14 estudio`) con el paquete del tramo: la obra y sus hojas del PDF como unidades «[uN] hoja N» (Yachay
  usa las de su acervo). Lo pegado es el bloque `tipo: estudio-de-obra` del contrato de Qillqa (`estudio-de-obra.yml`): sus
  fichas propuestas se cotejan en su hoja (o se dice en cuál están) y cada una se lleva a un escrito con «Nueva ficha» ya
  rellena, que se revisa antes de guardar. Las afirmaciones y lo demás del estudio no se guardan aquí: viven en Yachay.

Las pruebas: `tests/fuentes/test_fichar_y_ayuda.py` (un escrito en un temporal, el texto del PDF simulado) y
`tests/studio/test_fichado.py` (el controlador sobre la muestra, que trae un informe en escritura y un libro con texto).

### §9.6 Una sola base de lectura, de Biblioteca Studio (2026-11-17)

Pedido del autor: «yo puedo usar KOReader, otra vez Zotero, otra vez Okular o desde mi Yachay: todas esas notas,
subrayados y resaltados deben sincronizar en una misma base de datos, en Biblioteca Studio, incluso sus horas de lectura y
sus estadísticas». La suite `lectura_base/` la construye:

- **Dónde**: `$XDG_DATA_HOME/biblioteca/lectura.sqlite` (`LECTURA_DB`). Son datos del usuario (lo subrayado solo en Yachay
  no está en otra parte), así que no van a la caché ni al estado, y nunca a una base de Calibre o de Zotero ni a un repo.
  `lectura_base/lib/base.py` es su único escritor y se niega a abrir `CALIBRE_DB`, `ZOTERO_DB` o algo dentro de la
  biblioteca o de la carpeta de Zotero; `tests/calibre/test_puerta.py` la declara «base propia» (`PROPIAS`): las reglas
  de la puerta valen para Calibre y Zotero, no para ella. Antes de escribir, el respaldo verificado de la puerta
  (`escribir.respaldar`) en `<respaldos de la puerta>/lectura/`.
- **El modelo**: una anotación por pasaje (libro por `calibre_id` y MD5 parcial de KOReader, hoja del PDF, página o
  capítulo, texto, rectángulos como fracciones de la hoja con el origen arriba, igual que Yachay, color, tipo,
  intención, nota, fechas, huella) y sus **presencias** (en qué herramienta vive y con qué identificador). Un mismo
  subrayado en KOReader y en Zotero es una anotación con dos presencias, no dos anotaciones. Aparte, las sesiones (solo
  KOReader guarda la hora de cada página) y el progreso por libro y por origen. Los relojes no se copian (como
  `#ko_tiempo` y `#zot_tiempo`): cada origen guarda su tiempo y las estadísticas los suman.
- **Sin duplicados**: un registro nuevo se une a la anotación de otro origen que sea el mismo pasaje (la misma huella:
  libro, hoja y comienzo del texto normalizado; o el texto casi igual en la misma hoja o la vecina; o los rectángulos
  solapados, que es como se reconoce lo de Okular, que no guarda texto). Dos subrayados iguales de una misma herramienta
  siguen siendo dos. Lo que la base escribe en una herramienta queda como presencia y vuelve como la misma anotación.
- **Conciliar, no copiar**: un cambio en un origen llega a la base si es más nuevo; lo que un origen leyó entero y ya no
  trae queda «ausente» allí, y la anotación ausente en todos, «borrada» en la base. Borrar en una herramienta no borra
  en las demás.
- **La cola de cambios**: cada alta, cambio o baja la apuntan disparadores de SQLite en `cambios`; un consumidor lee
  desde su cursor (`main.py cambios --consumidor X`). Es el canal de los studios y del adaptador de Yachay.
- **Leer es seguro**: KOReader por sus `metadata.*.lua` y `statistics.sqlite3` (`mode=ro`); Zotero de una copia de
  `zotero.sqlite` (API de respaldo de SQLite; con Zotero abierto, una copia del archivo); Okular por su docdata (el
  texto se recorta del PDF con `pdftotext`, porque Okular no lo guarda); Calibre en `mode=ro` (títulos, archivos,
  `#ko_md5`); Yachay solo por su API con token (§9.3.3), con el cliente que trae la fase 3b.
- **En la ventana**: el área **Lectura** (Ctrl+5): el resumen de la base (horas, este mes, racha, sesiones, de dónde vienen
  los subrayados), las horas de las últimas doce semanas, los libros con lectura y, del libro elegido (sigue al del
  catálogo), su progreso y tiempo en cada herramienta, sus subrayados filtrados por origen con los chips (cada uno se
  copia como cita) y sus sesiones. Solo lee; la base la escriben las operaciones «Base de lectura» y «Subrayados de la
  base → Zotero» de Coherencia › Sincronizar.

La primera simulación sobre los datos reales (2026-11-17, sin escribir): 61 resaltados de KOReader en 19 libros, 65
anotaciones de Zotero, 128 sesiones de KOReader, ningún pasaje en común entre ellos y nada en el docdata de Okular.
KOReader escribe `nan` en algunos sidecars (`percent_finished`); el lector Lua de la base lo entiende y reescribe los 287
sidecars reales idénticos byte a byte (probado en memoria).

### §9.7 La vuelta: qué se escribe en cada herramienta (2026-11-17)

La sincronía de ida y vuelta lleva a cada herramienta lo que la base tiene y ella no (`main.py exportar <destino>`;
simula siempre). Qué destino se escribe es decisión del autor, y por ahora:

- **Zotero, sí, por la puerta**: Zotero cerrado, `LOCK_ZOTERO`, respaldo verificado, la primitiva nueva
  `z_anadir_anotacion` de `lib/escribir_zotero.py` (un ítem «annotation» y su fila de `itemAnnotations` en el adjunto PDF del
  libro, sin sincronizar para que la cuenta lo suba) e `integrity_check` al final. Con Zotero abierto no se escribe.
- **KOReader y Okular, sí** (el autor, 2026-11-17: «También KOReader y Okular»): `exportar.ESCRIBE` los incluye.
  KOReader, en el `metadata.pdf.lua` de cada PDF que ya abrió (no crea sidecars); Okular, en el docdata del PDF (lo crea
  si falta), **nunca en el PDF**, que cambiaría su MD5 de KOReader. Los dos solo con la aplicación cerrada (al cerrar un
  libro reescriben su archivo con lo que tienen en memoria y borrarían lo escrito), con respaldo verificado en
  `<respaldos de la puerta>/lectura/<herramienta>/`, escritura atómica y relectura antes de reemplazar. El `.lua` sale
  con el formato de KOReader (idéntico byte a byte en los 287 sidecars reales) y la entrada con la misma forma que los
  resaltados que hace KOReader en un PDF; lo escrito en Okular lleva `uniqueName` = `okular-<uid de la base>` y vuelve
  como la misma anotación aunque su texto no se pueda recortar del PDF (un escaneo, una franja fina).
- **Las hojas giradas no se exportan** (a ninguna herramienta): en una hoja con `rot` 90 o 270 cada una mide sus
  rectángulos a su modo y el subrayado caería en otro lugar; tampoco los rectángulos fuera de la hoja. Se quedan en la
  base, con su aviso. Ensayo sobre copias de los datos reales (2026-11-17): 9 subrayados de Zotero a KOReader, 115 a
  Okular, 8 retenidos por hoja girada (un solo libro escaneado de lado); la segunda pasada, 0 cambios.
- **Yachay, por su API** (habilitado el 2026-11-17, con el cliente de la fase 3b ya fusionado y el token del autor en
  el llavero): `exportar yachay --aplicar` escribe con `POST /lector/{id}/resaltados`, con el `uid` de la base como
  `origen_id` para que Yachay no duplique. Admite el subrayado sin rectángulos (solo el texto). Las hojas giradas
  también se quedan en la base: el lector de Yachay mide sobre el mismo PDF. Ensayo: 115 a Yachay, 8 retenidos.
- **Cada hora** (el autor lo aprobó el 2026-11-17): `systemd/lectura-base.timer` corre `main.py ciclo`, la ida y la
  vuelta. Primero simula y escribe solo si hay algo, así una hora sin cambios no deja respaldos. Una herramienta
  abierta, Yachay sin token o un ciclo aún corriendo (candado `ciclo.lock` junto a la base) salen 75, «reintentar
  luego». El Python del sistema no trae `keyring`: el token se lee con `secret-tool` (`libsecret-tools`), que
  encuentra el mismo secreto (atributos `service=qillqa`, `username=studios`).


### §9.8 Sincronizar desde la ventana (2026-11-17)

- **Botón y timer, en el mismo lugar.** El área Lectura abre con la tarjeta «Sincronización». «Sincronizar ahora» corre
  una vuelta, `main.py ciclo --json`, la misma del timer, en un hilo. Al terminar dice qué trajo, qué llevó y qué quedó
  para la próxima vuelta. El interruptor «Cada hora» enciende o apaga `lectura-base.timer`, y lo instala con
  `systemd/instalar.sh` si falta. Apagado, la base se sincroniza solo con el botón: es el ajuste manual de lo automático.
- **La próxima vuelta se calcula.** Con `OnUnitActiveSec=1h`, systemd da la próxima solo en tiempo monótono. La ventana
  la cuenta desde la última vuelta, del timer o a mano (`ExecMainStartTimestamp` del servicio), más una hora.
- **Las llamadas al sistema van por `Sincronia`**, que las pruebas reemplazan por una falsa: ninguna prueba toca el timer
  real ni corre una vuelta sobre los datos reales.

### §9.9 El rediseño de la ventana y el repaso de las fichas (2026-11-18)

Pedido del autor: rehacer Biblioteca Studio según una maqueta que aprobó, más interactiva, intuitiva y fácil de usar, sin
perder nada de lo que hace, y sumar un repaso de las fichas para estudiantes.

- **La cabecera**: seis áreas como chips, en este orden y con Ctrl+1 a Ctrl+6: **Inicio · Catálogo · Lectura · Fichas ·
  Método · Coherencia**; después, la búsqueda y el punto de la puerta. **Bandejas** deja de ser chip pero no desaparece:
  Ctrl+7, el menú Ver, la paleta (Ctrl+K) y, desde Inicio, la cifra «Pendientes» y cada fila de «Siguiente paso» que la
  nombra (`SIN_CHIP` en `studio/biblioteca_app/controladores/espacio.py`). La ventana abre en Inicio. La maqueta ponía el nombre del studio antes
  de los chips; no se puso, porque la familia no lleva nombre ni logotipo dentro de la ventana (gui-comun, y
  `tests/studio/test_studio.py` lo vigila): el título lo pone KWin. Si el autor lo quiere, se decide para toda la familia.
- **Inicio** (`studio/biblioteca_app/controladores/inicio.py` y su `Inicio.qml`): «Esto es lo de hoy» con el estado breve de la sincronización;
  cuatro cifras (leído esta semana, subrayados nuevos de los últimos siete días, fichas por revisar y pendientes de las
  bandejas), «Seguir leyendo» (hasta tres libros en curso con su portada y la barra del color de la herramienta donde se
  leyeron por última vez) y «Siguiente paso» (hasta cuatro filas: fichar los subrayados que ninguna ficha de su libro
  contiene, con el primero ya puesto en «Nueva ficha»; el repaso del día; el escrito cuyo `fuentes.yml` cambió en la
  semana, «Abrir en LaTeX Studio»; las bandejas con algo). Lo que no tiene datos no se muestra: sin base de lectura no
  hay horas ni «Seguir leyendo».
- **Catálogo**: la fila de los filtros puestos (y la búsqueda), que se quitan de un toque; la barra de lectura bajo cada
  portada, del color de KOReader; y la ficha del libro reordenada: portada, título, autor y año, clave en monoespaciada,
  dos cifras (Leído y Subrayados, de la base de lectura), «Abrir» (la acción rellena), «Nueva ficha», «Estudiar con la IA»
  y «Citar en LaTeX» (copia `\parencite{clave}`), «Usado en», y lo de antes debajo.
- **Lectura**: cuatro cifras arriba (subrayados, horas en doce semanas, libros con lectura, racha), el mapa de calor de
  horas por día (7 × 12, más oscuro con más horas: `dias` de `lectura_base/lib/consulta.py`) y una raya a la izquierda de cada
  subrayado con el color de la herramienta donde nació. **Los colores de las herramientas son de la maqueta y viven en
  Python** (`COLORES` en `studio/biblioteca_app/controladores/lectura.py`: KOReader `#378ADD`, Zotero `#D85A30`, Okular `#1D9E75`, Yachay `#7F77DD`):
  el QML no lleva colores propios. Las consultas nuevas (`dias`, `nuevas`, `en_curso`, `subrayados`) solo leen.
- **Fichas** (`studio/biblioteca_app/controladores/fichas.py` y su `Fichas.qml`): las de todos los escritos (`lib/consulta.py` `escritos` y
  `fichas`, que ahora da también el tema y la paráfrasis) y las canónicas, con los filtros en lista (Todas, Textuales,
  Paráfrasis, Por revisar, con su cuenta); cada ficha con su cita en letra de lectura y, tenue, la obra, la página, el
  tipo, si está cotejada con el PDF y el escrito, con «Abrir en LaTeX Studio» (LaTeX Studio no recibe una inserción
  desde fuera: lo más cercano es abrir el escrito) y «Copiar la cita» (lo que se insertaría). «Ver en Yachay» no se puso:
  Yachay no tiene una dirección por ficha de escrito. «Nueva ficha» y «Estudiar con la IA» son los diálogos de §9.4 y
  §9.5, sobre el libro de la ficha elegida.
- **Método y Coherencia** (`EspacioEtapas.qml`): el Método es un recorrido de pasos numerados con su contador, la elegida
  resaltada; debajo, la descripción de la etapa, «Simular (F5)» y «Aplicar (Ctrl+Intro)» con la línea tenue «respaldo
  verificado · se puede deshacer» cuando la operación escribe en una base (en la pestaña Operación ya no se repiten). La
  Coherencia suma arriba tres tarjetas (Calibre ⇄ Zotero, Calibre ⇄ KOReader y Tareas automáticas: un punto de estado,
  una línea tenue y el botón que elige su operación o su etapa; `etapas.tarjetasCoherencia`). La tabla, el elemento, el
  plan, el registro y la salida siguen igual.
- **Piezas comunes**: `Tarjeta` (la de Lectura, ahora un componente: el fondo de la vista, una línea fina y esquinas
  suaves), `Cifra` y `BarraLectura`.

**El repaso para estudiantes** (`lib/repaso.py`). Se apoya en dos resultados: la **práctica de recuperación**, recordar
fija más que releer (Roediger y Karpicke, 2006), y el **repaso espaciado**, repasos separados retienen más que los
seguidos (Cepeda et al., 2006). Por eso la tarjeta muestra primero la pregunta (la categoría o el tema de la ficha y su
obra) y solo con «Mostrar la ficha» la cita, y por eso cada ficha vuelve cada vez más tarde: el **sistema Leitner de
cinco cajas**. Una ficha nueva entra en la caja 1; «La sabía» la sube una caja (hasta la 5) y «Repasar luego» la vuelve
a la 1. La caja 1 vuelve cada día, la 2 cada 2, la 3 cada 4, la 4 cada 8 y la 5 cada 16. Toca hoy lo vencido y lo nunca
repasado, primero la caja más baja. Entran las textuales, las paráfrasis y las síntesis con texto.

- **Su base**: `$XDG_DATA_HOME/biblioteca/repaso.sqlite` (`REPASO_DB`), junto a la base de lectura y por la misma razón:
  es del usuario. No es Calibre ni Zotero, así que no pasa por la puerta; `lib/repaso.py` es su único escritor, su
  conexión de escritura pasa por la guarda de rutas de la base de lectura (`comprobar_ruta`), y `tests/calibre/test_puerta.py`
  la declara base propia. Antes de la primera escritura de cada día deja un respaldo verificado (`escribir.respaldar`)
  en `<respaldos de la puerta>/repaso/`: uno por día y no uno por tarjeta, para no llenar el disco con copias. Una ficha
  se nombra por su clave (`<familia>/<escrito>/<nombre>`), no por su ruta.
- **Simular**: `python3 lib/repaso.py responder <clave> --sabia` dice lo que haría; con `--aplicar` lo escribe. La
  ventana escribía al pulsar; desde el 2026-11-18 simula y guarda al final (§9.11).
- **Las pruebas**: `tests/studio/test_repaso.py` (las cajas, subir, bajar, qué toca hoy, la simulación, el respaldo del
  día, la guarda), `tests/studio/test_inicio.py` (Inicio y Fichas sobre la muestra, que trae dos fichas en su informe y
  una tarjeta ya repasada) y `tests/lectura_base/test_consulta.py` (las consultas nuevas). Las capturas, con
  `studio/capturar.py --area inicio|fichas|…` (y `--repaso --mostrar`), sobre la muestra.

Referencias: Cepeda, N. J., Pashler, H., Vul, E., Wixted, J. T. y Rohrer, D. (2006). Distributed practice in verbal recall
tasks: A review and quantitative synthesis. *Psychological Bulletin, 132*(3), 354–380. Roediger, H. L. y Karpicke, J. D.
(2006). Test-enhanced learning: Taking memory tests improves long-term retention. *Psychological Science, 17*(3), 249–255.
Las dos están en la biblioteca desde el 2026-11-18 (Calibre 11219 y 11159; §9.10).

### §9.10 El flujo de producción de conocimiento en Biblioteca Studio (2026-11-18)

El autor aprobó la norma `prompts/00 metodo/FLUJO_DE_CONOCIMIENTO.md` (67 mejoras en 13 campos, con su fundamento) y pidió
que los programas la cumplan de manera estricta. A Biblioteca Studio le tocan siete: C2.1, C2.2, C2.3, C3.1, C3.3, C12.1 (su
parte) y C12.5. Cada una vive en la biblioteca (`lib/`), en una orden de la CLI y en la ventana, con su línea tenue «por qué
· fuente» tal como la cita el fundamento, y con pruebas en temporales.

- **La revisión de literatura de un escrito** (C2.1, C2.2 y C2.3; `lib/revision.py`, `lib/prisma.py`, el área **Revisión**).
  Una sola fuente de verdad por escrito, `<escrito>/fuentes/revision.yml`, junto a `fuentes.yml` y `<escrito>/fuentes/fichas/`: el **tipo** de
  revisión (narrativa, de alcance, sistemática, metaanálisis, rápida, paraguas; Grant y Booth, 2009, y Snyder, 2019) con lo
  que exige cada uno (obligatorio o recomendado: la pregunta, los criterios, la bitácora, el cribado y el diagrama); la
  **bitácora** de cada búsqueda con su base, su cadena exacta, sus filtros, su fecha y sus resultados (Rethlefsen et al.,
  2021); los **registros**, a mano o desde la exportación de la base (RIS o BibTeX), con los duplicados marcados por DOI o
  por título y año; y el **cribado en dos fases**: título y resumen, y texto completo, donde toda exclusión lleva su motivo
  (Page et al., 2021). El **diagrama PRISMA 2020** se dibuja de las cuentas (Haddaway et al., 2022): TikZ en un
  `standalone`, compilado con LuaLaTeX en un temporal, y solo si compila se escriben `<escrito>/fuentes/prisma.tex` y
  `<escrito>/fuentes/prisma.pdf`, listos para `\includegraphics{fuentes/prisma}`. La primera línea del `.tex` guarda la huella de las
  cuentas: si la bitácora cambia, la ventana dice que el diagrama quedó viejo. Las cuentas avisan cuando no cuadran
  (identificados − duplicados − eliminados ≠ cribados, o una búsqueda con más resultados que registros), que es el criterio
  de aprobación de la etapa 1 del flujo. Los textos de las cajas son los de la traducción al español (Calibre 11074).
  - **Por qué en el escrito y no en una base propia**: la revisión es parte del escrito (la lee LaTeX Studio, la cita el
    escrito, viaja con su repositorio) y un YAML legible se puede corregir a mano; como las fichas, se escribe con la
    huella del archivo (si otro lo cambió, no se pisa).
  - **Por qué el área va al final de los chips** (Revisión, Ctrl+7; Bandejas pasa a Ctrl+8): ponerla junto al Catálogo
    habría movido los atajos de la maqueta aprobada en §9.9.
  - **Escribir al pulsar** (retirado el mismo día por §9.11): cada acción de la ventana se escribía al pulsar; ahora se
    simula y «Aplicar» la escribe.
- **El origen de cada ficha y el cotejo antes de citar** (C3.3; `fichas/lib/ficha.py`, `lib/fichar.py`, `lib/consulta.py`,
  el área Fichas). La ficha lleva un bloque opcional `origen` (`autor: persona | llm`, `herramienta`, `fecha`) entre `uso` y
  `verificacion`: la norma de fichas 1.1 (su §1, su §2 y su §8; en `main` de prompts, 476018d). Opcional, para que las fichas de antes sigan válidas, y solo cuando la propuso alguien
  distinto de quien la firma: la del LLM. Una ficha del LLM **no se cita** hasta que la persona
  coteja su página (`verificada_autor`; COPE, 2023; Jergas y Baethge, 2015): `consulta.py fichas` la entrega con
  `insertar` vacío, `citable: false` y su motivo, así que ni Biblioteca Studio ni LaTeX Studio la insertan; tampoco una
  ficha `observada` (no casa con el PDF). «Cotejé la página» (la tarjeta de la ficha, tras confirmar; `cotejar_ficha`)
  cambia solo el bloque `verificacion`, byte a byte lo demás. Para que la marca sobreviva a una herramienta que reescriba
  el frontmatter sin conocer el bloque (Yachay, por ahora), queda también en el método de la verificación («propuesta por
  IA; …», la marca de §8) y en «Observaciones», y `ficha.origen_de` la reconoce en cualquiera de los tres.
- **El registro de la IA** (C12.1, la parte de Biblioteca Studio). Una ficha que propuso el LLM (el estudio de obra, §9.5)
  entra al registro de uso de IA de su escrito, `<escrito>/ia/registro.yml`, y a su declaración, por la orden de escritura que ya los
  escribe (`scripts/antes_de_entregar.py registrar_ia`), para que cada escrito tenga un solo registro y LaTeX Studio
  genere la declaración con todo. Sin el código de escritura a mano, la ficha queda marcada y se dice.
- **La ficha de obra generativa** (C3.1, la parte de Biblioteca Studio; Fiorella y Mayer, 2016; Chi y Wylie, 2014; Keshav,
  2007). Un tipo nuevo, `ficha_obra` (`<clave>-obra.md`, una por obra en cada escrito), con seis preguntas fijas
  (Pregunta, Método, Datos, Hallazgo, Límites, Uso que le daré) que se responden con palabras propias: si el texto repite
  ocho palabras seguidas del PDF del libro, la ficha queda `observada` y no se guarda (Roig, 2015, la paráfrasis demasiado
  cercana). Se hace con «Nueva ficha» (las preguntas, en cada campo) y, cuando un libro está terminado y no la tiene,
  Inicio la propone en «Siguiente paso»: así no se da por leída una obra sin ella.
- **La referencia que no existe** (C12.5; `lib/verificar_ids.py`, la tarjeta «Referencias» de Coherencia, la ficha
  editorial). Cada DOI se resuelve en Crossref y, si Crossref no lo tiene, en doi.org (un DOI de DataCite, como Zenodo,
  existe aunque Crossref no lo conozca); cada ISBN se valida por su dígito de control y se busca en Open Library, donde
  faltar no prueba que no exista («no hallado», aviso). El título que devuelve la agencia se compara con el de la
  biblioteca, tolerando erratas: un DOI real de otra obra «discrepa» (para revisar). La caché vive junto al índice
  (`$XDG_STATE_HOME/biblioteca/identificadores.json`; lo que existe se vuelve a mirar a los 180 días, lo que no a los 30;
  un error de red no se guarda) y el índice compartido publica, en cada libro, `doi`, `isbn`, `doi_verificado`,
  `isbn_verificado` y `verificacion_ids`, y arriba `referencias` por clave de cita (también los ítems de Zotero que no
  están en Calibre): campos nuevos, los consumidores de antes leen lo mismo (`tests/fuentes/test_verificar_ids.py`). El
  índice no consulta la red. Primera corrida (2026-11-18): 306 identificadores; los 129 DOI existen; 63 ISBN no están en
  Open Library; 8 títulos discrepan (traducciones y una referencia cambiada).
- **Ingresar obras por su DOI o ISBN** (`lib/ingresar.py`): los pasos 00 a 03 para una lista ya cotejada, con o sin
  archivo. Plan en solo lectura (cotejo por DOI, ISBN y título con Calibre y Zotero; la clave con la fórmula de Better
  BibTeX de `docs/citar.md` §2, contrastada con las 4 687 claves de Zotero: coincide en el 85 % y el resto son claves
  fijadas con datos viejos); aplicar por la puerta: el PDF solo si es `%PDF` de la URL de su sede oficial, Calibre
  (`calibredb add`, `--empty` sin archivo), Zotero con las primitivas nuevas de `lib/escribir_zotero.py` (`z_nuevo_item`,
  `z_etiquetar`, `z_coleccion`, `z_en_coleccion`, `z_adjunto_enlazado`; el ítem sin sincronizar, la clave fijada en
  `citationKey`, `integrity_check` y `foreign_key_check` al final) y otra vez Calibre para `#zotero_key`. Lo que ya existía
  solo recibe la etiqueta y la colección. Antes de la base real, el ensayo entero sobre copias de las dos bases. El ensayo
  atrapó dos fallos que la prueba de unidad no veía: `set_metadata --field` no admite `#zotero_key` (columna de texto
  largo: va con `set_custom`) y la obra omitida no tiene clave. Resultado del 2026-11-18: las 111 obras del fundamento
  del flujo (§3 y §12.2; ninguna existía) en Calibre 11137 a 11247 y en la colección «Flujo de conocimiento» de Zotero,
  todas con `#zotero_key`; 14 con su PDF. El control de contenido descartó tres PDF de otra versión (dos preimpresiones de
  arXiv y una traducción de 2007): se ingresa la versión que cita el fundamento.

Referencias: Chi, M. T. H. y Wylie, R. (2014). The ICAP framework. *Educational Psychologist, 49*(4), 219–243. COPE
(2023). *Authorship and AI tools*. Fiorella, L. y Mayer, R. E. (2016). Eight ways to promote generative learning.
*Educational Psychology Review, 28*(4), 717–741. Grant, M. J. y Booth, A. (2009). A typology of reviews. *Health
Information & Libraries Journal, 26*(2), 91–108. Haddaway, N. R. et al. (2022). PRISMA2020. *Campbell Systematic Reviews,
18*(2), e1230. ICMJE (2025). *Recommendations*. Jergas, H. y Baethge, C. (2015). Quotation accuracy in medical journal
articles. *PeerJ, 3*, e1364. Keshav, S. (2007). How to read a paper. *ACM SIGCOMM CCR, 37*(3), 83–84. Page, M. J. et al.
(2021). The PRISMA 2020 statement (Calibre 11073; traducción, 11074). Penabad-Camacho et al. (2024; Calibre 3110).
Rethlefsen, M. L. et al. (2021). PRISMA-S. *Systematic Reviews, 10*, 39. Roig, M. (2015). *Avoiding plagiarism*. ORI.
Snyder, H. (2019). Literature review as a research methodology. *Journal of Business Research, 104*, 333–339.
### §9.11 Simular antes de escribir en la ventana, la descarga y la muestra de paráfrasis (2026-11-18)

La guía práctica del flujo (`prompts/00 metodo/GUIA_FLUJO_DE_CONOCIMIENTO.md` §9) halló tres escrituras sin simulación
previa, contra la normativa 5.10 y la convención de la ventana (F5 simula, Ctrl+Intro aplica):

- **El área Revisión** (`studio/biblioteca_app/controladores/revision.py`): cada botón (el tipo, una búsqueda, importar, un registro, cribar)
  cambia una copia en memoria que la ventana pinta (`lib/revision.py ver(escrito, r)`), suma un cambio sin aplicar y guarda
  la diferencia unificada; una barra dice «N cambios sin aplicar: …» con «Ver la diferencia», «Descartar» y «Aplicar». Se
  aplica de una vez con la huella con que se leyó: si otro cambió la bitácora del escrito («fuentes/revision.yml») entre la simulación y «Aplicar», no
  se pisa (se avisa, se descarta y la diferencia queda en la consola). Con cambios sin aplicar no se cambia de escrito ni se
  genera el diagrama, que sale del archivo. Se descartó confirmar cada clic: el cribado son decenas de decisiones seguidas.
- **El repaso** (`studio/biblioteca_app/controladores/fichas.py`): «La sabía» y «Repasar luego» simulan (`repaso.responder` sin `aplicar`, que
  ya existía) y la respuesta queda en la sesión; «Guardar el repaso» las escribe por el único escritor, con su respaldo del
  día, y «Descartar» las devuelve a la cola de hoy.
- **`main.py descargar`** simula por omisión (localiza y dice qué archivo bajaría) y `--aplicar` descarga y anota en el
  ledger; la operación de la ventana pasa a tener «Simular» y «Aplicar». Su mensaje final apuntaba a una ruta retirada
  (`scripts_for_fuentes/ingesta`): ahora, `bash ingesta/main.sh todo`.
- **La muestra de paráfrasis** (C14.3; `fichas/lib/muestra.py`, `fichas/main.py muestra` y `muestra-resultado`, la
  operación «Muestra de paráfrasis para cotejar» de la etapa Fichas): ⌈20 %⌉ de las `ficha_parafrasis` en orden de nombre
  con `random.Random(semilla)`, registrada con su semilla en `registro/` del escrito y con el resultado de cada cotejo
  (`coincide`, o `difiere` con su nota). Fuente: fundamento §8.2; Jergas y Baethge (2015). Pruebas:
  `tests/fuentes/test_muestra_parafrasis.py`, `tests/studio/test_flujo.py` y `tests/studio/test_inicio.py`.


### §9.12 Las obras de los métodos de datafw y el PDF que faltaba, por la misma puerta (2026-11-18)

Las fichas de los métodos de datafw (`datafw/docs/biblio/fichas/ficha-descomposiciones.md`, `ficha-incidencia.md` y
`ficha-mincer-oaxaca.md`) citaban dieciséis obras «fuera de la biblioteca» con DOI escritos de memoria. Entraron por
`lib/ingresar.py` como las del flujo (§9.10), con la etiqueta `datafw-metodos` y la colección «Métodos de datafw»
(Calibre 11248 a 11263). El cotejo: los trece DOI existen y son de esa obra (Crossref); Huppi y Ravallion (1991) y
Kolenikov y Shorrocks (2005) no traían DOI y se hallaron en Crossref; las páginas finales de los cinco artículos de JSTOR,
que Crossref no da, y los subtítulos que Crossref corta, se cotejaron en RePEc; los editores del manual de Heckman et al.
(2006), en Open Library. Una grafía por autor: Oaxaca y Shorrocks con la de su obra más reciente. Solo Jann (2008) tiene PDF
de acceso abierto en su sede (Stata Journal); Mincer (1974) es libre en la NBER pero en doce PDF, uno por capítulo, y
queda sin archivo; las demás son de pago. Dos cambios de `lib/ingresar.py`:

- **`--proyecto` y `--motivo`**: la ficha de catalogación decía siempre «obra del flujo» y `proyecto: prompts`; ahora dice
  quién cita la obra y por qué entró (por omisión, lo de antes). Los editores de un capítulo van a Zotero con su rol y no
  son autores del registro de Calibre.
- **`adjuntar`**: el PDF que faltaba a un libro que ya entró sin archivo. Simula por omisión (el libro existe y no tiene
  PDF, su `#zotero_key` y su ítem sin adjunto PDF) y con `--aplicar` baja el PDF de la URL dada o toma el que el autor
  bajó con el navegador (`archivo`; solo `%PDF` en los dos casos), le pasa
  OCR si se pide (`ocrmypdf -l`), comprueba que sea la obra (`es_la_obra`; el control del año se omite solo con
  `sin_control_de_anio` y su motivo, que queda en la ficha), lo añade con `add_format --dont-replace` por la puerta de
  Calibre y crea el adjunto enlazado (`linkMode=2`) por la de Zotero; anota el origen en la ficha y en `ingesta.tsv`. Se
  descartó `metadatos-pdf register`, que pide dejar antes el PDF dentro de la carpeta del libro. Con él entraron siete de
  los 28 PDF del flujo que esperaban: cuatro editoriales que hoy responden a un programa (APA, Springer y dos de BMC), dos
  del conjunto abierto de PMC de la NLM y el Código de CONCYTEC con OCR. Los otros 21 responden 403 o un desafío y se bajan
  con el navegador (`estado.md`).

### §9.13 La ficha de obra de Yachay y la del escrito: una de la persona, una copia por escrito (2026-11-19)

Yachay publicó en producción (2026-11-19, su commit `fd2dcf5`) la ficha de obra de su lector en la ruta de cambios, la entidad
`ficha_obra`, y su escritura con `version_base` (contrato en `yachay/estado.md`, «Contrato: leer y escribir la ficha de obra
de Yachay»). Biblioteca Studio ya tenía la suya (§9.10, C3.1): el tipo `ficha_obra` de `lib/fichar.py`, `<clave>-obra.md` en
las fichas del escrito («fuentes/fichas»). Las dos responden las mismas seis preguntas con los mismos títulos. La decisión:

- **La de Yachay es la ficha de la persona sobre la obra**: una por libro (`calibre_id`) y por persona, independiente de todo
  escrito, con lo que no cabe en un escrito (los temas, el signo y si la dio por leída). **La del escrito es su copia para
  ese escrito**: nace de la de Yachay, cuando existe, y se puede ajustar (sobre todo «Uso que le daré», que cambia de un
  escrito a otro), se versiona con el escrito y la citan sus herramientas. Por qué no una sola: la del escrito viaja con
  su repositorio y la lee LaTeX Studio sin red; la de Yachay vive en una base del despacho y es de la persona, no de un
  escrito. Por qué no dos independientes: la persona respondería lo mismo dos veces y las dos se separarían en silencio.
- **Leer**: la base de lectura trae la ficha de obra con los resaltados de Yachay (`lectura_base/lib/adaptadores/yachay.py`
  `leer_fichas`), pedida solo por esa entidad y con su propio cursor («yachay-fichas-obra»): el de los resaltados ya iba
  más adelante cuando Yachay la publicó, y la primera lectura debe empezar en 0. Va a la tabla nueva `fichas_obra` (esquema
  2 de la base, aditivo: `CREATE TABLE IF NOT EXISTS`; una por libro y origen), con sus disparadores en la cola de cambios.
  Una fila con `escritas: 0` (una lectura con pasadas o mapa, sin ficha) se guarda, porque su versión es la que una vuelta
  debe mandar, pero no se muestra. En la ventana: la ficha editorial la muestra bajo «Usado en» como «Ficha de obra en
  Yachay» (las seis, temas, signo, versión, leída) y el área Fichas la lista entre las «De obra», sin escrito ni archivo.
- **«Nueva ficha» de obra se rellena con la de Yachay** si existe (de la base, sin llamar a la red), con un aviso de que es
  la copia para ese escrito.
- **La vuelta** (la de §9.7, para la ficha): `lectura_base/lib/ficha_obra.py` y `main.py ficha-a-yachay`. Viaja la ficha
  entera (la de la base con las respuestas nuevas encima), porque el PUT de Yachay la reemplaza, y la `version_base` de la
  base. Simula por omisión: dice qué preguntas cambian, sobre qué versión y qué falta para darla por leída. Con `--aplicar`,
  por el cliente de Yachay; lo aceptado entra a la base (su único escritor, tras su respaldo) para que la ventana muestre
  la versión nueva sin esperar a la sincronía; `--leida` pide después darla por leída (un 422 deja la ficha guardada y dice
  qué falta). **Un 409 no pisa**: no se escribe nada en Yachay ni en la base, sale 4 y se muestra lo que hay en Yachay; la
  persona elige llevar la suya sobre esa versión (`--sobre N`) o quedarse con la de Yachay (la sincronía de Yachay). En la
  ventana, al guardar la ficha de obra del escrito, si la simulación dice que algo cambiaría, se ofrece «¿Llevarla también a
  Yachay?» con la versión y lo que cambia; un 409 abre «Tu ficha de obra cambió en Yachay» con las dos respuestas lado a lado
  y «Llevar la mía sobre la versión N» o «Quedarme con la de Yachay». La ventana no escribe la base ni guarda el token:
  corre la CLI (`CanalYachay` de `studio/biblioteca_app/controladores/fichado.py`, que las pruebas reemplazan).
- **Lo que no se hace aquí**: las palabras propias las mide Yachay al guardar (su revisión vuelve en la respuesta) y
  `lib/fichar.py` en la del escrito; la vuelta no escribe en Calibre, en Zotero ni en el escrito. La vuelta no es
  automática: el ciclo de cada hora trae la ficha, pero llevarla es siempre una decisión de la persona.

Pruebas: `tests/lectura_base/test_ficha_obra.py` (un Yachay falso en memoria: la ida con su cursor, un cambio y una baja, la
simulación, la escritura con `version_base`, el 409, el 422 y la migración del esquema 1 al 2), `tests/studio/test_fichado.py`
(el canal falso: simular, el 409, «sobre la versión» y quedarse; el canal de verdad simula por la CLI sobre la muestra) y
`tests/studio/test_inicio.py` (la de Yachay en Fichas y en la ficha editorial). Primera lectura de producción (2026-11-19,
solo `cambios`): la entidad responde y aún no hay fichas de obra.

**Nota del 2026-11-19: corregir también lleva a Yachay.** Faltaban dos caminos de la vuelta: corregir la ficha de obra de un
escrito que ya existe y corregir la de Yachay sin pasar por un escrito. Los dos usan la misma vuelta, sin otro canal:

- **Una sola vuelta en la ventana**: `VueltaYachay.qml` (de `DialogoFicha.qml`, que tenía los diálogos dentro) simula, abre
  «¿Llevarla…?», envía con `version_base` y, ante un 409, abre «Tu ficha de obra cambió en Yachay» con «Llevar la mía sobre
  la versión N» o «Quedarme con la de Yachay». La usan los tres diálogos y solo atiende la señal `yachay` mientras el suyo
  está abierto. En `Fichado`, `simularYachayDe` y `llevarAYachayDe` reciben el libro explícito (las de antes los llaman con
  el preparado); el canal sigue siendo `CanalYachay`, la CLI `ficha-a-yachay`.
- **Corregir la ficha de un escrito** (área Fichas, «Corregir…» en las textuales, de paráfrasis, de fuente y de obra de un
  escrito): abre el diálogo de la ficha con el PDF al lado, con el escrito y el tipo fijos; `leerFicha` la lee con su huella
  (`lib/fichar.py leer`) y `corregir` la reescribe por `lib/consulta.py guardar_ficha` (simula; «Guardar la corrección»
  escribe con la huella con que se abrió). Si otro la cambió en disco, `ficha_cambiada`: no se pisa, el diálogo pone la de
  ahora y pide revisarla de nuevo. La de obra corregida simula y ofrece la vuelta igual que al crearla.
- **Corregir la de Yachay** («Corregir…» del bloque «Ficha de obra en Yachay» de la ficha editorial): `DialogoObraYachay.qml`
  con las seis respuestas; «Revisar» dice qué cambiaría y sobre qué versión, y «Llevar a Yachay…» la envía tras confirmar
  («¿Llevarla a Yachay?»). No toca ningún escrito: las copias que ya están en uno quedan como están (la de Yachay es de la
  persona; la del escrito, su copia). «Ahora no» deja seguir corrigiendo; temas y signo siguen corrigiéndose en Yachay.

Pruebas: `tests/studio/test_fichado.py` (corregir con la huella, la vieja no pisa, la vuelta con el libro explícito y la de
Yachay sin tocar los escritos) y `tests/studio/test_studio.py::test_corregir_una_ficha_de_obra_y_la_de_yachay_en_la_ventana`
(los dos diálogos en la ventana sin pantalla, con un Yachay falso: la simulación, la confirmación, el 409 y el envío).

### §9.14 Ñawinchay como origen y la posición en un EPUB (esquema 3, 2026-11-19)

Ñawinchay (`../nawinchay`, el lector del ecosistema) anota en PDF, EPUB y Markdown y vuelca su diario a esta base con
`base.importar`, cargado por ruta, como un origen más (`nawinchay`). Hasta hoy entraba sin estar registrado: `importar`
acepta cualquier origen, pero el área Lectura del studio buscaba su nombre con `NOMBRES[o]` y habría fallado con el primer
volcado, y lo anotado en un EPUB no podía volver a KOReader porque la base no guardaba dónde está un pasaje en un libro de
flujo (solo hoja y rectángulos, que un EPUB no tiene). La decisión:

- **Dos clases de origen**: `LEIDOS` (KOReader, Zotero, Okular y Yachay: `sincronizar` los lee desde aquí) y `CLIENTES`
  (Ñawinchay: trae su propia lectura y la vuelca; `sincronizar` no lo lee). `ORIGENES` es la suma (los recuentos por
  origen) y `NOMBRES` y los colores del área Lectura lo incluyen (Ñawinchay, el ámbar `#BA7517` de la misma paleta: el verde
  azulado ya es de Okular). `main.py sincronizar --origen` acepta solo los `LEIDOS`. La conexión espera hasta 5 s
  (`ESPERA_MS`, `busy_timeout`) si otro escribe, para que un volcado de Ñawinchay durante el ciclo no falle. No se pasó a WAL:
  las lecturas son de corta duración y WAL añadiría `-wal` y `-shm` junto a la base y al respaldo, sin necesidad todavía.
- **La columna `posicion`** (`anotaciones.posicion`, JSON, esquema 3, aditiva: `ALTER TABLE … ADD COLUMN` con `'{}'` por
  omisión; una base anterior la gana al abrirse para escribir y se sigue leyendo sin ella). Guarda, en un EPUB, `pos0` y
  `pos1` (los xpointers de crengine, como KOReader: `/body/DocFragment[9]/body/p[1]/text().28`, **fin exclusivo**) y
  `cita` (`exacto`, `prefijo`, `sufijo`: el TextQuoteSelector de la W3C, que vuelve a encontrar el pasaje si el archivo
  cambió). `posicion_limpia` descarta lo demás. KOReader trae los `pos0`/`pos1` de sus EPUB; Ñawinchay los calcula con la
  forma de crengine, cotejados con los tres resaltados reales de KOReader en EPUB (los tres iguales, carácter por carácter).
- **Sin tocar la huella**: `posicion` no entra en `CAMPOS` (la `huella_origen`), porque eso cambiaría la de todas las
  presencias y la sincronía siguiente tomaría cada anotación como editada, pisando entre orígenes lo unido. La posición se
  completa si falta (al unir, `_rellenar`; en una presencia ya vista, sin contar como cambio: `Plan.posiciones`) y cambia solo
  con una edición real del origen (`_actualizar`). La cola de cambios no la registra: ningún consumidor la usa todavía. En
  la base real, la primera sincronía tras el cambio (simulada el 2026-11-19 sobre una copia en memoria) da 71 leídas,
  0 cambios y 3 posiciones.
- **La vuelta a KOReader en un EPUB** (`exportar koreader`, con la aprobación de §9.7): son candidatas también las anotaciones
  sin hoja con `pos0` y `pos1`. Se escriben en `metadata.epub.lua` del MD5 parcial que trae la anotación (el del archivo
  anotado; el de `libros` puede ser el del PDF), solo si KOReader ya abrió ese EPUB y está cerrado, con el mismo respaldo y
  la escritura atómica. La entrada lleva `page` = `pos0`, `pos0`, `pos1`, capítulo, color, texto y nota; además el sidecar
  recibe `annotations_externally_modified = true`, la marca que usa KOHighlights: KOReader, al abrir el libro, recalcula
  la página de cada resaltado y los ordena (`readerannotation.lua`, `onReadSettings`), así no hay que imitar su paginación.
  Zotero y Okular no reciben lo de un EPUB (no tiene hoja ni rectángulos).

Pruebas: `tests/lectura_base/test_posicion.py` (los orígenes; `posicion_limpia`; la migración desde el esquema 2; los
`pos0`/`pos1` de KOReader; la posición que llega sin contar como edición; un vacío que no la borra; la vuelta de lo de
Ñawinchay a un sidecar de EPUB y su reconocimiento en la lectura siguiente; sin sidecar no hay dónde escribir). Sin
probar: abrir en KOReader un EPUB con una entrada escrita así (se verá en la primera vuelta real).

### §9.15 Catalogar con un chat y los filtros por columna de las etapas (2026-11-19)

La catalogación de `identificar` es heurística: lee el título y el autor del PDF y, en un artículo, puede tomar el nombre
de la revista por título y a la OIT por autor (`entrada/2026-11-01-cka-peru/acunaascencio2024incidence.pdf`). El método
para corregirla ya existía (el paso 02, `prompts/skills/fuentes-documentales/references/paso-02-catalogar.md`), pero había
que copiar a mano la portada, la ficha y los vocabularios. La decisión, con el mismo trato que §9.5:

- **`lib/catalogar_ia.py`, sin llamar a ningún modelo**: `prompt` rellena la «4 Entrada» del paso 02 con lo que la fila tiene
  (el archivo, su carpeta, `pdfinfo` y el texto de las primeras hojas —seis si las tres primeras son imagen—, la ficha
  heurística, la clave de cita si el nombre del archivo lo es, y los vocabularios cerrados de Calibre: clasificador,
  item_type y las 160 etiquetas más usadas, leídos en solo lectura y por etiqueta de columna) y pide de vuelta un solo
  bloque ```yaml `tipo: catalogacion`. `leer` lo comprueba sin IA: tipo de Zotero, clasificador e item_type en su
  enumeración (la grafía se corrige si solo difiere en mayúsculas o tildes), autores sin «Desconocido», fecha AAAA o
  AAAA-MM-DD que no esté en el futuro, serie e índice juntos; las etiquetas que no existen en Calibre se quitan y se
  proponen en la nota (si no queda ninguna, se conservan las de la fila); una grafía de autor nueva que se parece a una
  que ya existe se avisa; y, en un libro con ítem en Zotero, cambiar título o autor se avisa (CLAUDE.md). La nota dice
  «revisada con un chat y por el autor el <fecha>» y lleva lo que el chat marcó por verificar.
- **Dónde se guarda**: solo la fila de su registro, `ingesta/pendientes.tsv` (Entrada, por la ruta del archivo o su
  huella; con `csv.DictWriter`, como `identificar`, que no reescribe una fila que ya existe) o
  `catalogacion/resumen_catalogacion.tsv` (Catalogar, por el id; sin comillas, porque lo lee Bash por tabuladores). Lo que
  el registro no tiene (item_type y serie en el resumen) no se guarda y se dice. Simula por defecto; con problemas no
  escribe. Calibre y Zotero no se tocan: lo aplica después la operación de siempre, que queda elegida («Catalogar en
  Calibre» o «Aplicar la catalogación»: F5 simula, Ctrl+Intro aplica por la puerta).
- **En la ventana**: «Catalogar con un chat…» (Ctrl+Mayús+I; menú Método, el botón junto a «Simular» y el clic derecho en
  una fila), en Entrada (solo un archivo identificado) y en Catalogar: copiar el prompt, pegar la respuesta, revisar los
  cambios (ahora → propuesto, los problemas que impiden guardar y los avisos) y «Guardar en el registro»
  (`controladores/catalogado.py`, `DialogoCatalogarIA.qml`). Ctrl+Alt+I ya era la paleta.

Y en las tablas de las etapas, a pedido del autor: **filtros por columna** (`Etapas.filtrarColumna`, `valoresDe`,
`filtrosColumna`; el criterio va por `ModeloFiltrado.aceptar_con` y se suma a la búsqueda de la cabecera): el clic derecho
en una celda filtra por su valor y «Filtrar» elige columna y valor con cuántas filas tiene cada uno; cada filtro es un chip.
«Ampliar la tabla» oculta el panel de la derecha y el divisor se recuerda (`Settings`); ordenar con un clic en la cabecera
y ensanchar arrastrando su borde ya lo daba `TablaDatos` de gui-comun, y ahora la barra lo dice. En el catálogo, los tres
paneles van en un `SplitView` que se recuerda, los grupos de filtros se pliegan, «Ver los N» es una fila entera (el botón
se cortaba en «Ver los …») y un grupo de más de quince valores tiene su buscador. El panel Elemento partía cada valor palabra
por palabra: pedía `availableWidth` al contentItem del Flickable, que no lo tiene.

Pruebas: `tests/fuentes/test_catalogar_ia.py` (un repo y una metadata.db mínimos en un temporal: el prompt, lo que se
corrige, lo que se rechaza, simular, no escribir con problemas, reescribir solo la fila) y, en `tests/studio/
test_controladores.py`, los filtros por columna y «Catalogar con un chat» sobre la muestra. Capturas: `studio/capturar.py
--catalogar-ia`, `--filtro-columna` y `--sin-panel`.

### §9.16 El mapa de lo leído: lo que la IA estructuró en Ñawinchay, visto aquí (2026-11-19)

El autor pidió que la respuesta de la IA en la lectura guiada de Ñawinchay no fuera solo texto: que trajera lo
estructurado y que con ello se armara un mapa de conceptos. Ñawinchay pide al final de cada prompt un bloque yaml
`nawinchay:` (lo captado, lo omitido, conceptos con definición y lugar, preguntas, etiquetas, relaciones) y lo guarda
con la sesión en el diario del libro (Ñawinchay `49189e9`). **El mapa se ve aquí, no en Ñawinchay ni en Obsidian**
(decisión del autor): el área Lectura muestra, para el libro elegido, el grafo de conceptos y relaciones, la tarjeta del
concepto (definiciones, lugares, en cuántos otros libros aparece) y los temas.

- Fuente: el diario de Ñawinchay (`NAWINCHAY_DATOS` o `$XDG_DATA_HOME/nawinchay`, `diario/c<calibre_id>.json`), leído
  en solo lectura por `studio/biblioteca_app/servicios/mapa_lectura.py`; el agrupado es el contrato de Ñawinchay,
  `nawinchay/studio/nawinchay_app/mapa.py` (`mapa()`, `clave()`), cargado por ruta como `manifiesto/`. Sin Ñawinchay,
  el mapa queda vacío y el área no cambia.
- No es una base ni una puerta: nada se escribe, nada va a Zotero ni a Calibre, y lo propuesto por la IA se rotula como
  tal («cotéjelo con el texto»). La muestra trae su diario (`muestra._diario_nawinchay`) y fija `NAWINCHAY_DATOS`.
- Alternativa descartada: exportar notas a Obsidian (lo pidió y lo retiró el autor) y llevar los conceptos a la base de
  lectura (no son anotaciones; si un día hacen falta en otro lector, se decide con Ñawinchay).


### §9.17 El catálogo ordenado como lo piensa el autor y lo que se sincroniza solo (2026-11-22)

El autor pidió, con capturas: que la cabecera «Colección» no se pierda al recorrer sus más de 300 colecciones, elegir el
orden de las colecciones, ver una colección en el orden del índice de serie que pone en Calibre (`[0]`, `[5.1]`, `[10]`),
agrupar aparte de ordenar, algo más útil que la clave para citar en cada fila, y saber si lo que cambia en Calibre o en
Zotero llega solo.

- **La cabecera fija**: cada grupo de filtros desplaza su cabecera (y su buscador) con el desplazamiento, sin salirse del
  grupo (`fija` en `PanelFiltros.qml`, un `Translate` y no un segundo encabezado: el plegado y la búsqueda son los
  mismos); plegarla desde ahí devuelve la vista al grupo. El botón de orden de cada grupo (salvo «Año») elige entre
  **más libros**, **nombre** en orden natural («CAF 2» antes que «CAF 10») y **recién añadidos** (el libro añadido más
  tarde); se recuerda (`catalogo/orden_facetas`). El tope de 400 valores se aplica después de ordenar.
- **«Colección (índice)»** en «Orden»: por colección en orden natural y, dentro, por `serie_indice` como número
  (0, 1, 2, …, 5.1, 5.2, 10); los libros sin colección, al final. **«Agrupar»** (colección, autor, tipo, década) ordena
  primero por grupo y deja el orden elegido dentro (`sorted` es estable) y pone el título del grupo en la lista, fijo
  arriba (`section` del `ListView`); la cuadrícula no tiene títulos, así que agrupar pasa a la lista.
- **La fila dice lo leído** («83 % · 4 subrayados · 1 h 13 min», de la base de lectura por `Lectura.cifraDe`; si aún no
  se lee, las páginas). La clave para citar sigue en la ficha, con su botón de copiar, y en la búsqueda `clave:`.
- **Lo que se sincroniza solo** (la pregunta del autor): lo que se edita en **Calibre** se ve al momento: el vigilante de
  `metadata.db` relee el catálogo en solo lectura 1,5 s después de que Calibre escribe (ya existía; ahora mira también el
  índice). De **Zotero**, la ventana mira la firma de `zotero.sqlite`: cuando cambia y Zotero se calma (20 s), rehace el
  índice (`lib/indice.py --aplicar`, que solo lee las bases y escribe el JSON) y el catálogo trae las claves de Zotero y
  para citar. **Los metadatos que Zotero manda** (título, autores, año…) llegan a Calibre solo por la puerta: la
  orquestación de las 04:30 (`ecosistema-metadatos.timer`, si las dos aplicaciones están cerradas y algo cambió) o
  «Zotero ⇄ Calibre» cuando el autor quiera. No se automatiza más: escribir en Calibre exige la aplicación cerrada,
  candado y respaldo (§2.5), y Zotero suele estar abierto. El botón «Sincronizar» del catálogo dice esto y da los dos
  caminos (traer las claves ya, Ctrl+R; abrir «Zotero ⇄ Calibre» para simular y aplicar).
- Pruebas: `test_servicios.py` (orden natural, índice, facetas, grupos), `test_controladores.py` (agrupar, orden de
  facetas, Zotero rehace el índice sin tocar ninguna base), `test_lectura.py` (la cifra) y `test_studio.py` (la cabecera
  fija con 303 colecciones, sin avisos de QML). `studio/capturar.py` gana `--agrupar`, `--orden` y `--orden-colecciones`.

**Nota (2026-11-22, tarde).** Agrupada, el título del grupo que queda fijo arriba no tenía fondo y se sobreponía a la
fila que pasaba por debajo: ahora lo lleva (el de la ventana). Las etiquetas de la ficha son `EtiquetaMateria`: una pestaña
con punta y ojal, en un tono neutro del texto (el acento de Lliphi Oscuro es rojo y parecerían errores), que busca su
etiqueta al pulsarla. `studio/capturar.py --ficha-al-final` muestra la ficha desplazada hasta las etiquetas.


### §9.19 El mapa de toda la biblioteca: dónde estoy y qué me falta (2026-11-24)

El autor pidió que el mapa de §9.16 no fuera solo de un libro ni solo de lo estudiado: un mapa de toda la biblioteca
que diga **dónde está, qué estudió y qué le falta**, y que crezca mientras lee, estudia o enseña. Se hace sobre lo que
ya hay, sin base nueva ni puerta nueva, en `servicios/mapa_lectura.py`:

- **`mapa_global()`**: un solo barrido de los diarios de Ñawinchay, con caché por la huella de la carpeta (`_sello`:
  nombre, tamaño y fecha de cada diario), que se invalida sola cuando Ñawinchay escribe. Cada concepto trae `libros`
  (los `calibre_id` donde aparece) y `nlibros`; cada relación, los libros de donde sale. `mapa_libro` se arma de aquí y
  entrega copias: la caché no se ensucia. De paso corrige el costo de §9.16, que era O(n²) — abrir un libro rehacía el
  mapa de todos los demás solo para contar en cuántos otros aparecía cada concepto.
- **`cobertura(libros)`**: lo que falta, por tema. Cruza las etiquetas del vocabulario cerrado de Calibre (las que ya
  trae `catalogo.leer`) con la lectura de KOReader (`estado_lectura`: `complete` o un progreso ≥ 0,95 es **leído**;
  algo empezado, **en curso**; lo demás, **sin abrir**) y con los conceptos del mapa. Los temas salen de menos a más
  estudiado —primero el que más libros sin abrir tiene—, que es el orden en que esto se mira. Un tema con libros y
  cero conceptos es un tema que la biblioteca tiene y el lector todavía no.
- **No es una base ni una puerta**: nada se escribe, nada va a Calibre ni a Zotero, y no se abre ninguna base (los
  libros los da `catalogo.leer`, que ya los tiene leídos). Sin Ñawinchay, la cobertura sigue valiendo: las etiquetas y
  la lectura de KOReader no dependen de él.
- **El defecto que encontró la primera corrida real**: `catalogo.leer` entrega el `id` en texto y el mapa lo tiene en
  número (sale del nombre del diario, `c<calibre_id>.json`), así que no casaba ninguno y todos los temas decían «0
  conceptos». Lo arregla `_entero`; la prueba usa ahora ids en texto, como el catálogo, que es lo que la habría hecho
  fallar antes del código.
- **Lo que mide hoy** (biblioteca real, 2026-11-24): 4 795 libros, 44 leídos, 227 en curso, 4 524 sin abrir; 28
  conceptos de los dos únicos libros con sesiones guiadas, bajo `economia` (28), `politica_monetaria` (23),
  `economia_internacional` (23), `finanzas_internacionales` (23) y `macroeconomia` (5). El mapa fino nace pequeño
  porque nace de lo leído con guía; poblarlo sin leer es lo que viene (anclar los conceptos a vocabularios abiertos:
  STW y JEL para economía, OpenAlex por el DOI de cada obra para el resto, que la biblioteca ya tiene verificado).
- **La vista es un área propia, «Mapa»** (`MapaBiblioteca.qml`, chip al final, Ctrl+9: va después de Bandejas para no
  mover los atajos de las demás, como hizo Revisión en §9.10). Arriba, las cinco cifras (libros, leídos, en curso, sin
  abrir, conceptos) y el grafo de todo lo estudiado; abajo, «Dónde estoy»: los temas con su barra (leído · en curso ·
  sin abrir) y sus conceptos, los 40 primeros y un botón que los muestra todos. El grafo es el mismo componente del
  mapa de un libro (`MapaLectura.qml`), al que se le dieron `titulo`, `resumen` y `vacio` en vez de duplicarlo; por eso
  el controlador entrega `otros` (en cuántos libros más aparece el concepto) ya calculado, y la vista no sabe si mira
  un libro o la biblioteca. Lo sirve el controlador de Lectura (`mapaGlobal`, `cobertura`), que ya tenía el catálogo y
  el mapa del libro: no se añadió un controlador nuevo.
- **Capturar sin pantalla** (`docs/figuras/biblioteca-studio-mapa-biblioteca-{oscuro,claro}.png`): en una sesión sin
  sesión gráfica, `studio/capturar.py` moría con SIGSEGV (salida 245) antes de pintar, con cualquier área. Ya no fija
  `QT_QPA_PLATFORM` a la fuerza (`setdefault`) y pone `QT_QUICK_BACKEND=software` si nadie lo fijó, así que la captura
  sale dentro de Xvfb: `xvfb-run -a --server-args="-screen 0 1600x1000x24" env QT_QPA_PLATFORM=xcb
  /usr/bin/python3 studio/capturar.py <salida>.png --area mapa`. Con pantalla de verdad, todo sigue igual. La muestra
  trae ahora una caché de materias inventadas (`muestra._materias`) para que la captura enseñe la línea de §9.20.


### §9.20 De qué trata lo que no he leído: las materias de los catálogos abiertos (2026-11-24)

El mapa de §9.19 nace de las sesiones guiadas de Ñawinchay, así que solo sabe de los libros que ya se estudiaron: 28
conceptos de 2 libros frente a 4 795. El autor pidió poblarlo sin leer. Lo hace `lib/materias.py`:

- **Qué trae**, según lo que cada obra tenga, y las dos si tiene las dos:
  · por **DOI**, `api.openalex.org/works/doi:<doi>` (CC0, sin clave ni registro): sus `topics` con score ≥ 0,05 —con
    su jerarquía materia > subcampo > campo > dominio— y sus `keywords`. Los `concepts` heredados no se usan: traen
    ruido («Perspective (graphical)» en un artículo de política monetaria).
  · por **ISBN**, `openlibrary.org/isbn/<isbn>.json` y, si lo tiene, su `work`: las materias de catálogo suelen estar
    en la obra y no en la edición. Son materias de biblioteca —irregulares, en varios idiomas— y el catálogo guarda
    además los autores como materia: se descartan los encabezados con año («Hayek, Friedrich A. von, 1899-1992») sin
    tocar los que solo llevan coma («Economics, Mathematical», que sí es una materia), y se toman las 12 primeras,
    porque una obra traía 63 y se comía el recuento de su tema.
  El módulo se llamó `lib/temas_openalex.py` las primeras horas del día; al entrar la segunda fuente pasó a
  `lib/materias.py` (no estaba commiteado, no tenía consumidores) y la caché, de `temas-openalex.json` a
  `materias.json`, con una entrada por fuente y por libro; `leer_cache` trae sola las entradas del formato anterior.
- **No es catalogación ni una puerta**: nada entra en `metadata.db` ni en `zotero.sqlite`. Es una caché de consulta en
  `$XDG_STATE_HOME/biblioteca/materias.json`, junto al índice y a la de `verificar_ids` (§9.10), con la misma
  regla: lo hallado se vuelve a mirar a los 180 días, lo no hallado a los 30, y un error de red no se guarda. Sin
  `--aplicar` no se toca la red. **Las etiquetas del vocabulario cerrado de Calibre son del autor y no se tocan**: las
  materias viven aparte y en inglés, que es como las publica la fuente.
- **Lo que dieron las dos corridas** (2026-11-24): de 4 795 libros, 222 tienen DOI y 204 ISBN.
  · **OpenAlex reconoció los 222** (2 065 materias, 129 distintas, 1 335 palabras clave; por dominio: 276 Ciencias
    Sociales, 54 Físicas, 13 Salud, 9 Vida).
  · **Open Library halló materias en 94 de los 204** (46 %): 101 obras están en el catálogo pero sin materias y el
    resto no está. Se midió antes de escribir el código (6 de 15 en una muestra) y la corrida lo confirmó; **Google
    Books se descartó porque devolvió 0 categorías en los mismos 15**. Los errores de red no se guardan, así que las
    17 que fallaron se recuperaron repitiendo la orden, hasta dejar 1.
  · **En total, 298 libros con materias y 136 de los 317 temas** dicen ya de qué tratan. El resto —documentos
    oficiales del INEI, del Congreso y de los ministerios— no está en ningún catálogo internacional y no lo estará:
    para esos, las etiquetas de Calibre son lo único que hay.
  **Corrige una cuenta que se dio por buena en la sesión**: los 4 731 son los libros con ítem en Zotero, no con DOI.
- **La tercera vía, por título y autor** (`openalex_titulo`, 2026-11-24): para lo que no tiene DOI ni ISBN ni
  materias ya. Es la única que puede emparejar mal, así que: se piden cinco candidatos y se toma el que más se
  parezca, con umbral 0,87 del título (0,75 si además coincide un apellido, porque la traducción lo cambia); un
  título de menos de ocho letras no se busca («Ley» encuentra cualquier cosa); y la entrada queda marcada `incierta`
  con su `parecido`, para poder auditarla o retirarla sin tocar las otras dos fuentes. `traer` **no** la gasta si no
  se le pide (`--fuente openalex_titulo`): son más de cuatro mil consultas.
  En la muestra de 60 dio **25 coincidencias, todas con parecido ≥ 0,97** y correctas a la vista («Del origen del
  dinero» → «El origen del dinero», «La acción humana» → «La acción humana»). Lo que el umbral deja fuera son sobre
  todo documentos oficiales. Un defecto que solo salió corriéndola de verdad: un autor cuyo nombre no deja letras
  latinas (ideogramas) rompía la comparación de apellidos; tiene su prueba.
- **El límite de la sede, aprendido a la mala** (2026-11-24): la corrida sobre los 4 328 restantes **agotó el
  presupuesto diario de OpenAlex** —1 000 peticiones por IP sin clave, repuestas a medianoche UTC— y las 4 266
  siguientes volvieron con 429 («Insufficient budget… shared by everyone on your network's IP address»). Se habían
  consultado ya 222 por DOI y 60 de la muestra. Resultado: 43 coincidencias por título (25 + 18), **341 libros con
  materias y 141 de los 317 temas**; lo que no llegó a consultarse no se perdió, porque los errores no se guardan y
  la cola los vuelve a tomar.
  **Lo que estaba mal era el código, no la sede**: `traer` seguía pidiendo 4 266 veces algo que la sede ya había
  dicho que no iba a servir. Ahora un 429 **para la corrida en seco**, guarda lo que lleva, lee `Retry-After` y dice
  cuántos quedan y en cuántas horas volver (`ESPERA`, `sin_presupuesto`; su prueba).
- **Lo que cuesta una búsqueda, medido** (2026-11-30): repuesto el cupo, la corrida se paró sola tras **100
  consultas** por título, no tras las 990 que anunciaba `X-RateLimit-Remaining`. El presupuesto de OpenAlex es en
  dinero («$0 remaining»), no en peticiones, y **una búsqueda por título cuesta mucho más que un lookup por DOI**:
  por eso 222 DOI cupieron de sobra y 100 búsquedas agotan el día. Al ritmo anónimo, los 4 166 que quedan son **unos
  42 días**; la vía por título no se termina sin identificarse. Lo de hoy: 30 coincidencias de 100 (371 libros con
  materias, 142 de los 317 temas), y la parada en seco funcionó: un solo 429 y a otra cosa.
- **El «polite pool», que el autor enciende si quiere** (2026-11-30): OpenAlex sube el cupo muy por encima de las
  1 000 diarias a quien pone un correo de contacto. `cortesia()` lo añade a sus dos consultas **solo** si el entorno
  trae `FUENTES_CORREO_CONTACTO` (o `CROSSREF_MAILTO`, la que ya usa `verificar_ids`); sin esa variable no se manda
  nada y la vía por título se reparte en varios días. El correo no se escribe nunca en el repo, que es público: esa
  es la misma regla de `verificar_ids` con Crossref y Unpaywall, y tiene su prueba.
- **Lo que hubo que limpiar de Open Library**, con su prueba: los autores que el catálogo guarda como materia
  («Hayek, Friedrich A. von, 1899-1992», reconocidos por el año del encabezado y no por llevar coma, que
  «Economics, Mathematical» sí es materia); los encabezados genéricos (`GENERICAS`: «General», «Fiction - General»…,
  que dejaban `filosofia` como «General · Fiction - General · Philosophy»); y las marcas de público («Spanish: Adult
  Nonfiction»). El filtro se aplica al traer **y al leer**, así que afinar no obliga a volver a consultar.
- **Dónde se ve**: en el área Mapa, bajo cada tema, «según N de M: materia · materia · materia» (`cobertura` las suma
  por etiqueta y se queda con las tres que más se repiten). El «según N de M» va porque con 222 libros repartidos en
  317 temas una materia puede apoyarse en un solo libro: `gestion_publica` sale hoy como «Municipal Solid Waste
  Management» según 1 de 236. Es un indicio, no el tema, y la vista lo dice.


### §9.21 El mapa, interactivo: nodos que se colocan solos y temas dentro del grafo (2026-11-30)

El autor miró el área Mapa de §9.19 y dijo que la esperaba «mucho más moderna y avanzada», que se veía «hecha sin
ganas» y que la quería «interactiva e intuitiva». Tenía razón: era un lienzo estático con los conceptos repartidos en
un círculo, sin arrastre, sin acercar y sin exploración. El dibujo pasa a `GrafoConceptos.qml`, que usan tanto el mapa
de un libro (§9.16) como el de la biblioteca:

- **Los nodos se colocan solos** con una simulación de fuerzas (se repelen, las relaciones tiran como resortes, el
  centro recoge) que se enfría sola. **Se asienta en frío antes del primer dibujo** —160 pasos sin pintar— para que
  quien abre el área vea el mapa hecho y no el baile; al terminar un movimiento se vuelve a encuadrar.
- **Se explora**: arrastrar un concepto (queda fijo mientras se sujeta y recalienta la simulación al soltarlo), mover
  el lienzo desde el fondo, acercar con la rueda **hacia donde apunta el ratón** —no hacia el centro, que es lo que
  desorienta—, y doble clic para volver a encuadrar. Una línea en la esquina lo dice, y se va al primer gesto.
- **Se apaga el resto solo al señalar con el ratón**: el nodo y sus vecinos quedan encendidos y lo demás baja a 0,2.
  Lo *elegido* se marca (relleno sólido, borde grueso) pero no apaga a nadie: el primer intento dejaba el mapa en
  penumbra nada más abrirlo, porque el concepto elegido al cargar hacía de foco. El rótulo de cada relación aparece
  al señalar, no siempre: con los diecisiete puestos a la vez no se lee ninguno.
- **Los temas entran en el grafo** (`red()` en el servicio): las etiquetas del vocabulario cerrado de los libros de
  donde salió cada concepto son nodos propios, de otro color, unidos con `se_estudia_en`. Así el mapa deja de ser una
  isla de conceptos y muestra por qué parte de la biblioteca anda cada uno. Se toman las 24 etiquetas que más
  conceptos reúnen: con las 317 no se leería nada. Las píldoras y la tarjeta siguen siendo solo de conceptos, y las
  relaciones con temas van en una línea («Se estudia en: …») en vez de una por una.
- **Un buscador** sobre el grafo elige el primer concepto o tema que casa, y el grafo lo enciende con sus vecinos.


### §9.22 El buscador filtra el grafo, no solo señala dentro de él (2026-11-30)

Pedido del autor, y primero de los pendientes que §9.21 dejó anotados. El buscador del área Mapa elegía el nodo que
casaba, pero el grafo seguía entero: con muchos nodos, eso es buscar una aguja encendiendo la aguja. Ahora el texto
**reduce la red**:

- `filtrar(red, texto)` (en el servicio, con su prueba; la vista solo escribe) deja lo que casa **y sus vecinos**. Los
  vecinos entran porque un nodo solo no dice nada: lo que explica un concepto es con quién se une. Lo que casa va
  marcado (`casa: True`) y el grafo lo pinta al frente, con el vecindario al 50 % como contexto.
- Se compara sin tildes ni mayúsculas (`_clave_texto`, la misma regla que el contrato de Ñawinchay usa para agrupar),
  así que «economia» encuentra «Economía de aglomeración».
- Sin texto, la red entera. Si no casa nada, una red vacía con `nada: True` que la vista convierte en un aviso con la
  palabra buscada y cómo salir («Esc lo quita»), en vez de un lienzo en blanco sin explicación.
- El resumen dice cuántos casan y cuántos nodos se ven **de los del mapa**: el primer intento ponía «6 de 5
  conceptos», porque contaba nodos (conceptos + temas) contra conceptos. Nodos con nodos.
- `studio/capturar.py --area mapa --buscar <texto>` escribe en ese buscador (el mismo argumento que en el catálogo
  busca libros), para poder documentarlo y verlo sin tocar la ventana.

### §9.23 La capa de texto se mide por densidad, no en la portada (2026-11-30)

Al catalogar el *Manual de Calidad Legislativa* (11284) la ingesta lo marcó «OCR pendiente» teniendo 260 390
caracteres de texto nativo: `texto_primeras(p, n=2)` servía a la vez para clasificar y para decidir si hacía falta OCR,
y en los PDF del Congreso la portada y los créditos son imágenes. El recuento del día: de las 94 fichas que decían «SIN
TEXTO», **68 lo decían de documentos con texto**, una con 1 638 144 caracteres. El riesgo no es cosmético: la regla del
repo manda pasar los PDF del Congreso por `ocrmypdf -l spa`, y hacerlo sobre texto nativo lo degrada.

Ahora son dos preguntas distintas (`ingesta/lib/identificar.py`):

- `texto_primeras` sigue dando **la portada**, que es lo que se clasifica (título, norma, institución). Intacta.
- `tiene_capa_de_texto(p, paginas)` mide **caracteres por página** en una muestra repartida (el documento entero si
  tiene seis páginas o menos) y pide más de 150. OCR es cosa de PDF: un `.docx` ya no sale con «OCR pendiente».

El criterio llegó a su forma en tres vueltas, cada una corrigiendo lo que la biblioteca real desmintió, y las tres
quedaron fijadas como prueba en `tests/fuentes/test_ingesta.py`:

1. *Mirar más adentro y sumar la muestra*: daba por legible el 10352, un escaneado de 20 hojas con 411 caracteres en la
   última y nada en las 19 anteriores, y también las migajas de un membrete por hoja.
2. *Exigir que la mitad de las páginas muestreadas traiga texto*: los informes largos llevan portada, contraportada y
   separadores en blanco, así que salían «SIN TEXTO» el informe anual de la Defensoría (1 760 173 caracteres), la
   Memoria 2025 y el manual de identidad visual del Congreso.
3. *Densidad media de la muestra*: coincide con la densidad real del documento completo en los 94 casos (69 corregidos,
   25 confirmados, 0 discrepancias), midiendo seis páginas en vez de las 174 del manual.

Las 68 fichas ya escritas conservan el «SIN TEXTO» falso: regenerarlas es una campaña aparte, con su simulación.

### §9.24 La mesa de trabajo: abrir las fuentes de un trabajo sin buscarlas una por una (2026-12-01)

Pedido del autor: «seleccionar varios documentos, digamos los de un `.bib`, y abrir un perfil de trabajo en Ñawinchay
para leer esas referencias, sin perder tiempo buscando cada libro en la biblioteca; sirve también para las normas que
estamos analizando: me pierdo buscando por número, por autor». Hoy, para leer las seis fuentes de un informe hay que
buscar seis veces en un catálogo de 11 000 libros, sabiendo de antemano cuáles son. Lo que falta no es un buscador
mejor: es un **sustantivo compartido**, una lista nombrada de obras con el porqué de cada una, que un programa escriba
y los otros abran. Se llama **mesa de trabajo** (decidido con el autor el 2026-12-01).

Se hace en dos niveles, y el primero no inventa ningún artefacto:

- **Nivel A, el escrito ya es una mesa** (hecho hoy). Cada escrito declara qué usa en su `fuentes/fuentes.yml` (§8.2 y
  §8.5), con `calibre_id`, `clave_bibtex`, `uso` y `nota`: eso *es* una lista curada, con su porqué, y de ella sale su
  `references.bib`. Así que no hay nada que guardar: basta publicarla resuelta. `lib/consulta.py fuentes <escrito>`
  (SOLO LEE: el manifiesto, el índice compartido y `metadata.db` en `mode=ro`) da, en el orden del manifiesto, cada obra
  con su título y autores de la biblioteca, su año, el **archivo que abre un lector**, su portada, su `uso`, cuántas
  fichas lleva ya en ese escrito y lo que se inserta para citarla. Ñawinchay la pintará como un estante (`escrito:<id>`,
  junto a `curso:…` y `serie:…`, que ya existen) y LaTeX Studio, al lado del documento.
- **Nivel B, mesas propias** (hecho el mismo día: §9.25, que corrige tres de las previsiones de este párrafo).
  Las que no son un escrito: «las normas que estoy analizando ahora». Un YAML
  por mesa en `$XDG_DATA_HOME/biblioteca/mesas/<slug>.yml` —fuera de los repos, porque este es público y una mesa puede
  nombrar obras del despacho—, con un solo escritor (`lib/mesas.py`) que **no es una puerta**: no toca `metadata.db` ni
  `zotero.sqlite`, con la misma guarda de rutas que `lectura_base/lib/base.py` y `lib/repaso.py` (§9.6, §9.9) y su
  entrada en `PROPIAS` de `test_puerta.py`. Sin rutas físicas: la ruta la da el índice. Cuatro puertas de entrada, las
  cuatro aprobadas por el autor: lo elegido en el catálogo (la selección múltiple y su barra existen desde el
  2026-11-23), un `.bib` (cada entrada se resuelve **por su clave contra el índice**, que ya publica la de Better
  BibTeX: no hay que cotejar títulos; lo que no resuelva pasa por `lib/lista_referencias.py` y queda como «no está en la
  biblioteca», rumbo al Método Documental y no a la cita), un manifiesto de normas
  (`manifiestos/marco_legal/manifiesto.tsv`, que ya es una tabla de normas con su `calibre_id`) y el `fuentes.yml` de un
  escrito, congelado como mesa editable.

Dos decisiones del nivel A que conviene no redescubrir:

- **Dos claves, porque hoy no coinciden.** `clave` es la del manifiesto, con la que compila *ese* escrito, y es la que
  va en `insertar`; `clave_zotero` es la de Better BibTeX, que manda por norma (§1.6). En el informe del Reglamento del
  Senado **las seis discrepan**, lo que confirma el pendiente del 2026-10-06 (`manifiesto bib` escribe claves propias):
  citar con la de Zotero rompería el `.bib` hasta regenerarlo. La mesa publica las dos y marca `discrepa_clave`, así que
  es el primer sitio donde la divergencia se ve en vez de morder al compilar.
- **El `fuentes.yml` se lee con `yaml.safe_load`, como en `usos`**, y no con `manifiesto/lib/manifiesto.py`: su
  `from lib import …` resuelve al paquete `lib` de este repo en cuanto algo lo importó (pytest, por ejemplo), no a
  `manifiesto/lib/`. Dos carpetas llamadas `lib` en el mismo `sys.path`. `citar` tiene ese mismo `from lib import` y
  solo se salva cuando `manifiesto/` entra antes en el path: queda anotado en `estado.md`.

Nada se inventa: lo que el manifiesto declara y el índice ya no tiene sale con `falta: true`; lo que está en la
biblioteca sin archivo, con `archivo` vacío; y una fuente sin `calibre_id` (un documento todavía sin catalogar) sale sin
id, que es su verdad: pertenece al paso 02 del Método Documental, no a la cita.

### §9.25 Las mesas de trabajo propias: el nivel B, y las tres cosas que §9.24 previó mal (2026-12-01)

El nivel B de §9.24, hecho: las mesas que el autor arma a mano, para cuando lo que estudia todavía no es el `.bib` de
ningún escrito —«las normas que estoy analizando ahora»—. Un YAML por mesa en `$XDG_DATA_HOME/biblioteca/mesas/<slug>.yml`
(o `MESAS_DIR`), con un solo escritor, `lib/mesas.py`, y cuatro entradas: `--ids` (lo elegido en el catálogo), `--bib`,
`--manifiesto` y `--escrito`. `lib/consulta.py mesas` las lista y `lib/consulta.py mesa <slug>` las resuelve **por el
mismo resolvedor que `fuentes`** (`_resolver`, un solo sitio), así que Ñawinchay y LaTeX Studio no distinguen una mesa
propia de la mesa de un escrito: una forma, dos orígenes. Fuera de los repos porque este es público y una mesa puede
nombrar obras del despacho (normativa 6.1); sin ninguna ruta física, porque las da el índice al leer, y así una mesa
sigue valiendo cuando un libro cambia de carpeta.

Tres previsiones de §9.24 que el contacto con los datos corrigió, y conviene no volver a creer:

- **El manifiesto de normas no tiene `calibre_id`.** `manifiestos/marco_legal/manifiesto.tsv` es dato de descarga
  (`carpeta`, `archivo`, `url`, `fuente`, `nota`): nunca supo de Calibre. El puente al libro es el **nombre del archivo**
  en `ingesta/ingesta.tsv`, que sí lleva `calibre_id`: resuelve 190 de las 195 filas. Por `sha256` (manifiesto →
  `fuentes_descargadas.tsv` → ingesta) resuelve 1, porque el ledger de descargas nació después del manifiesto; queda
  como segundo intento, no como el primero. De las 195 filas: 188 obras en la mesa, 2 repetidas y 5 informadas —y una de
  esas cinco es un hallazgo: la catalogación dejó el `calibre_id` 10180 (`inei_evolucion_pobreza_monetaria_2016_2025.pdf`)
  y ese libro ya no está en la biblioteca.
- **La clave sola no resuelve un `.bib`: el del propio autor resolvió 0 de 6.** Un `.bib` exportado de Zotero trae
  claves de Better BibTeX y resuelve entero con una búsqueda de diccionario contra el índice, como §9.24 suponía. Pero el
  `.bib` que genera `manifiesto bib` trae las suyas, y las seis del informe del Senado —las mismas seis que marcan
  `discrepa_clave`— no están en el índice. Entonces hay un segundo paso: el **título normalizado** (sin tildes, sin
  mayúsculas, sin puntuación) contra el índice. Si hay UNA obra con ese título, entra, y su nota dice que entró por el
  título y con qué clave venía; si hay varias, se informa y no entra. Emparejar un título exacto no es adivinar; adivinar
  sería elegir la más parecida de dos. Es un puente, no la cura: la cura sigue siendo decidir el pendiente de las claves.
- **`lib/mesas.py` NO entra en `PROPIAS` de `test_puerta.py`.** `PROPIAS` es la lista de bases propias en SQLite a las
  que el barrido de la puerta perdona su `sqlite3.connect` de escritura (la de lectura, §9.6, y la de repaso, §9.9), y
  exige a cambio que lleven `comprobar_ruta` y `RutaProhibida`. Una mesa es un YAML: `lib/mesas.py` no abre ninguna base,
  así que el barrido no tiene nada que perdonarle y sí algo que vigilar —si alguien le añade un `UPDATE` o un `calibredb
  add`, la prueba de la puerta lo tumba—. Sí reusa `comprobar_ruta` de la base de lectura, y le suma una regla propia:
  tampoco dentro de este repo.

Lo demás, por disciplina y no por invención: simular es la regla (sin `--aplicar` no se crea ni la carpeta); una mesa que
existe no se pisa (`crear` falla y manda a `anadir`, o `--rehacer` la reemplaza conservando su fecha de creación);
`quitar` y `borrar` también simulan; añadir no duplica ni pisa el `uso` que el autor escribió. **Sin respaldo junto a la
mesa**: los respaldos van al SSD o a ninguna parte, y la red de seguridad de una mesa es que se rehace con la misma orden
que la creó. En Biblioteca Studio las tres entradas que piden una ruta o un nombre son operaciones del catálogo
(`servicios/operaciones.py`, etapa «Manifiestos»: F5 simula, Ctrl+Intro aplica); la cuarta, «Guardar lo elegido como
mesa», necesita la selección del catálogo y queda pendiente, con la CLI ya lista (`--ids`).

### §9.26 El tipo se publica, no se deduce: agrupar las mesas por monografía, tesis o ley (2026-12-02)

Pedido del autor sobre una captura de Ñawinchay: «esta sección de mesa de trabajo quiero poder agrupar por tipo,
monografías, leyes, tesis… etc y no estoy viendo de las leyes, ya quiero ver las leyes en la mesa de trabajo». La columna
le salía como una lista plana de unas 22 entradas donde no distinguía una monografía de un informe, y las normas no
estaban porque nadie las había puesto: la entrada `--manifiesto` existía desde §9.25, pero el 2026-12-01 el autor pidió
mesas solo de monografías, tesis y proyectos de ley.

Lo que cambia aquí es un dato, no una vista. **El tipo ya existe y lo declara el escrito**: cada `proyecto.yaml` trae
`tipo` con vocabulario cerrado (tesis · monografia · ensayo · articulo · informe · libro), y hoy son 61 monografías, 23
informes, 3 tesis, 3 ensayos y 1 artículo. Así que `lib/consulta.py escritos` lo publica, y `mesas` publica el de cada
mesa. La alternativa —que la ventana cortara el prefijo de `proyecto` (`monographs/…`)— habría puesto el mismo dato en
dos sitios con dos autoridades: hoy coinciden, y el día que un escrito viva en otra carpeta o declare otra cosa, la
columna mentiría. El tipo lo dice quien lo sabe; los rótulos («Monografías», «Leyes») los pone quien pinta.

El tipo de una mesa **se deduce de su entrada** y no se pregunta: un manifiesto de normas da `normas`, el `fuentes.yml`
de un escrito da el que declara su `proyecto.yaml`, y el catálogo o un `.bib` dan `lectura`; `--tipo` manda si se da, y
un valor fuera de `TIPOS` no se guarda. El autor no debería etiquetar a mano lo que la entrada ya dice.

Dos cosas que costó descubrir, las dos de los datos y no del código:

- **Los parciales de `manifiestos/marco_legal/` no llevan cabecera**: su primera línea ya es dato, con las mismas cinco
  columnas que el manifiesto principal, que sí la lleva. Leídos con `csv.DictReader` a secas, la primera norma de cada
  parcial se perdía en silencio y el resto se desalineaba. `_filas_manifiesto` mira si la primera línea nombra la columna
  `archivo` y, si no, usa los nombres fijos. De ahí salió la mesa `delegacion-facultades-2026` (31 obras).
- **El manifiesto principal no cubre a sus parciales, pero casi**: 194 archivos frente a 19 nombres que solo están en los
  parciales, y buena parte de esos 19 no son nombres de archivo sino referencias («Ley N.° 31410», «2018744»), así que no
  resuelven y se informan. El corpus sólido es el principal: 188 obras, 5 informadas.

Quedan creadas `marco-legal` (188 obras, `normas`) y `delegacion-facultades-2026` (31, `normas`), que no vienen de ningún
escrito y por tanto se listan siempre. Agrupar la columna por tipo y hacer ajustables las dos columnas laterales es de
Ñawinchay, no de aquí.

### §9.27 Una mesa hereda el porqué que ya estaba escrito, y no elige por el autor (2026-12-02)

Pedido del autor, llegado por la sesión de Ñawinchay: «que una mesa herede el “porqué” de cada obra cuando ya está
declarado». De las cuatro entradas de §9.25, `--ids` era la única que lo perdía: construía la obra con el número, la clave
y el título, y nada más. Se vio armando su mesa de derechos de los estudiantes no universitarios: entró con 19 normas y
ninguna con `uso`, cuando para buena parte el porqué ya estaba escrito por él en el `fuentes.yml` de su informe del
Programa de Alimentación Escolar («Arts. 4 y 13 c: alimentación escolar obligatoria en inicial y primaria»). Ñawinchay
enseña ese porqué delante del detalle de cada fila (§2.18), así que la mesa salía muda.

Ahora `--ids` hereda, y `heredar <slug>` rellena una mesa que ya existe (las armadas antes, y las de un manifiesto de
normas, cuyas obras suelen estar citadas en algún informe con el artículo que de verdad importa). Nunca pisa un porqué
escrito a mano: solo rellena lo vacío. Y cada obra guarda `heredado`, el escrito del que se copió, que `_resolver`
publica: sin eso, un porqué heredado parecería escrito para esta mesa, y en los datos del autor se ve por qué importa —la
Ley 29973 llegó a la mesa de los estudiantes con «apartados 8», que él escribió en su monografía de anomalías genéticas.

**La regla para elegir fue lo difícil, y el diseño cambió al medirla.** La primera versión se negaba a elegir cuando dos
escritos declaraban la misma obra con porqués distintos: la obra entraba sin porqué y la disputa salía en el plan, porque
poner en esta mesa una razón que el autor escribió para otro trabajo es inventarle una intención. Correcto, y casi
inútil: sobre sus nueve mesas, 38 porqués se heredaban y **36 quedaban en disputa**, 12 de las 19 de la mesa de los
estudiantes. Sus normas más usadas —la Constitución, la Ley General de Educación— están citadas en varios informes, que es
justo lo que las hace útiles. De ahí `--de <escrito>`: el autor dice de qué trabajo quiere el porqué y la disputa
desaparece. Con `--de reports/2026-11-03-programa-alimentacion-escolar-pae`, esas 12 pasaron a 0 y heredó 13 de 19. El
orden de preferencia quedó: lo que diga `--de`, si no el escrito al que sirve la mesa, si no el único porqué distinto que
haya (que varios digan lo mismo no es disputa), y si no, ninguno.

En total se recuperaron 50 porqués ya escritos: 13 en la mesa de los estudiantes, 34 en `marco-legal` y 3 en la de
delegación de facultades.

Dos defectos que trajo la misma sesión, de los que solo uno era defecto:

- **Una mesa con el YAML roto no existía, y nadie lo decía.** `listar()` se saltaba en silencio el archivo que no podía
  leer, así que una mesa mal escrita a mano desaparecía sin aviso. Ahora sale en la lista con `error` y cero obras: un
  archivo pensado para editarse a mano se rompe a mano, y esconderlo es peor que mostrarlo roto.
- **`consulta.mesa(<slug>)` lanza `LookupError` en vez de devolver `{"error": …}`.** Eso no se cambia: lo que devuelve
  `{"error": …}` es la CLI, que convierte la excepción, y las demás funciones del módulo también lanzan. Lo que faltaba
  era decirlo en `docs/consumidores.md`, para quien lo carga como módulo y no por la terminal.

### §9.28 Escribir el porqué a mano: la última puerta que le faltaba a una mesa (2026-12-02)

El autor pidió poder escribir el porqué de una obra desde la ventana de Ñawinchay. Hacía falta de verdad y la razón está
medida: de las 19 obras de su mesa de derechos de los estudiantes, 6 —el núcleo del tema: la Ley 30512 y su reglamento,
el D.S. 011-2012-ED, la Ley 32304, el Código de los Niños y Adolescentes y la Convención sobre los derechos del niño— no
tienen nada que heredar, porque ningún escrito suyo las declara: ese trabajo todavía no existe como escrito. Para ellas
el porqué solo puede escribirlo él.

Y no había puerta. `anadir` no pisa una obra que ya está en la mesa —y hace bien: `_unir` protege justamente el porqué que
el autor escribió— y `crear --rehacer` rehace la mesa entera, llevándose todos los porqués por delante. Ñawinchay no podía
ofrecer «editar el porqué de esta fila» sin saltarse su regla de escribir solo por esta CLI (§2.21 de su repo), y no se la
saltó: la pidió. De ahí `editar <slug> <calibre_id> --uso "…" [--nota "…"]`, que cambia esa obra y nada más, simula como
todas, y no escribe si lo que se pide es lo que ya estaba.

Dos cosas que conviene no redescubrir:

- **Un porqué escrito a mano deja de ser prestado**: `editar --uso` borra `heredado`. Si no, la ventana seguiría diciendo
  «el porqué es de tal escrito» sobre una frase que acaba de escribir el autor. Y por el mismo motivo, lo escrito a mano
  sobrevive a `heredar`, que solo rellena lo vacío.
- **Un campo vacío no se guarda.** `guardar` escribe solo los campos con valor, para que el YAML se lea y se edite a mano,
  así que una obra sin porqué **no trae la clave `uso`**: los campos de una obra se leen con `.get` y no con `[…]`. Tres
  pruebas nuevas murieron con `KeyError` antes de que lo recordara.


### §9.29 Traer UN documento con 1617 en la cola: `--solo` en `identificar` y el archivado que no revienta (2026-12-03)

Trayendo el informe de gastos tributarios de la Sunat para el proyecto de ley de derogatoria de exoneraciones
aparecieron dos cosas que solo se ven cuando hace falta **un** documento y la zona de entrada tiene 1617 esperando.

**`identificar` acepta `--solo REGEX`**, como `catalogar` desde siempre. Sin eso, traer uno obligaba a identificar los
1617, que además de costar una eternidad toca el trabajo de otras sesiones que dejaron sus PDF en `entrada/`. Si el
regex no casa con nada, sale con error en vez de identificar todo: es el accidente que la opción viene a evitar, y por
eso no se deja pasar en silencio. Dice cuántos eligió de cuántos, para que quien lo corre vea que filtró.

**`archivar` ya no revienta por una fila mal registrada.** 64 filas del ledger están catalogadas sin su
`ruta_calibre` (de los ensayos del flujo de conocimiento de noviembre): `R.resolver` devuelve `None` y el
`dst.is_file()` de `archivar.py` lanzaba `AttributeError`, de modo que **una** fila impedía archivar **todas** las
demás, y el paso 03 del Método Documental estaba caído desde entonces sin que nadie lo notara. Ahora avisa de la fila
y sigue. Al volver a funcionar quedaron a la vista tres documentos de otra sesión listos para archivar y tres leyes
catalogadas cuya copia en Calibre no está en su carpeta, que es un hallazgo aparte.

**Lo que NO se cambió, y es la parte interesante**: el clasificador tomó el informe por una ley del Congreso (autor
«Congreso de la República», tipo `Statute`, identificador `norma:ley_27269`, editorial «Diario Oficial El Peruano»)
porque el PDF lleva al pie la mención de la Ley 27269, de Firmas y Certificados Digitales, con que la SUNAT firma sus
documentos electrónicos. La ficha se corrigió a mano antes de catalogar, que es exactamente para lo que el Método
Documental deja ese borrador. No se tocó el clasificador: un informe firmado digitalmente que cita la ley de firmas es
un caso, no una regla, y una heurística nueva por cada caso es como se arruina un clasificador que acierta en 1617.

**El renombrado del repo había dejado muerta la zona de aterrizaje** (misma sesión, al cerrar el paso 03 del informe).
`archivar.py` decidía si un documento está en la zona de aterrizaje —donde el original se borra sin escribir
manifiesto, porque el proyecto hace el suyo con `--bib`— comparando la ruta contra el literal
`"/scripts_for_fuentes/entrada/"`. Desde que el repo se llama `biblioteca-studio` esa comparación **no casaba nunca**,
así que un documento de `entrada/` se trataba como documento de proyecto. Se vio simulando antes de aplicar, que es
para lo que la simulación existe. Ahora se compara contra `CIL`, que es la zona de entrada de la configuración
(`CIL_DIR`) y no el nombre de nadie.

**Qué rompía, con el motivo medido y no el que se escribió primero.** Aquí se dijo que el `fuentes.yml` «caía dentro
de este repo, que es público», y eso daba a entender que se publicaba: no es así, `.gitignore` lleva `entrada/*` y git
no rastrea nada de ahí (`git check-ignore` lo confirma). Lo que la deriva rompe es la regla de **un manifiesto por
proyecto**: `raiz_de` no tiene regla para `entrada/` y devuelve la carpeta del archivo, y las filas catalogadas
pendientes están repartidas en **nueve subcarpetas de lote** (20 en `2026-11-30-anomalias-geneticas`, 14 en
`flujo-de-conocimiento-2026-11-18`, 11 en `2026-11-19-lectura-guiada-adjuntos`, 8 en `2026-11-19-lectura-guiada`, 8 en
`scripts-biblioteca/entrada`, 7 en `2026-11-19-flujo-pdf`, 3 en `2026-11-23-radiografia-jne`, 3 en
`2026-11-23-aprender-ensenar` y 1 en `2026-11-18-datafw-metodos`), así que archivarlas habría dejado **un `fuentes.yml`
suelto por lote, ninguno de un proyecto**: justo lo que las `REGLAS_RAIZ` existen para evitar. Y el argumento limpio de
que la zona de aterrizaje no necesita manifiesto es que **no se pierde nada**: el ledger ya guarda origen, sha256 y
`calibre_id` de cada documento, y los ledgers son la verdad de la procedencia. Las 54 filas que están directamente en
`entrada/` son el único caso inocuo, porque ahí el manifiesto existe a propósito (`proyecto: ingesta`, 285 entradas,
hecho con `manifiesto/main.py generar`) y una entrada más se añade a él. Afecta a los documentos que el arreglo del
refresco de rutas (§9.30) acaba de volver archivables, no solo al de esta sesión. El motivo corregido con la sesión
que trabajó las normas del PL-2026-010, que midió las carpetas.

**Y la simulación decía «manifiesto» cuando iba a borrar.** El rótulo salía del modo global, no de lo que la fila iba
a recibir, así que la única pantalla donde se decide si aplicar mostraba lo contrario de lo que pasaría. Ahora dice
«borrar (zona de aterrizaje)», y la línea de la aplicación usa el mismo rótulo: las dos cuentan lo mismo.

**El escritor que metía la carpeta de inicio en el ledger, arreglado en su origen.** `5a4e5cd` corrigió a mano cuatro
filas con `origen` absoluto y `6a97a88` dejó el pendiente; la quinta llegó con la Ley 27037 (11322) porque el escritor
seguía igual. `lib/ingresar.py` se relativizaba a mano contra la carpeta de datos y, cuando no casaba, guardaba
`str(a["ruta"])`, es decir la ruta absoluta, en vez de `lib/rutas.py::a_texto`, que es la única función del ecosistema
para las rutas de un ledger (F5, RQ-SEC-01) y deja la ruta relativa a `DOCS_ROOT`. Ya usa `a_texto`, cargado con el
`_cargar` que el módulo ya aplica al resto. `identificar.py` nunca fue el culpable: resuelve bien desde sus líneas 348
y 349. Y el pendiente de `estado.md` tenía un efecto de segundo orden digno de contarse: **escribió la ruta absoluta
como ejemplo**, de modo que documentar el problema reproducía el problema y `test_privacidad_rutas.py` marcaba
`estado.md`. Se retiró al cumplirse, y con él el hallazgo.

**La Ley 27037, legible.** El PDF que sirve el portal del Congreso es el escaneo de *El Peruano* de 1998 con la
codificación de fuentes rota: `pdftotext` y QtPdf devuelven glifos basura, así que la norma entraba a Calibre pero no
se podía glosar ni indexar, y las glosas son el sustento de las citas por página. Pasó por la puerta `ocr` del repo
(`ocrmypdf -l spa`), y hay un detalle que cuesta: **`--redo-ocr` no sirve aquí**, porque conserva el texto que
considera válido y el texto válido ES la basura; hace falta `--force-ocr`, que rasteriza la página y rehace el OCR
desde la imagen. Con eso el texto sale limpio (0 glifos irreconocibles en 442 líneas) y el numeral 14.1, que exonera a
Loreto, Ucayali y Madre de Dios, se lee. `./main.sh ocr --aplicar` dejó el formato buscable en el libro y cerró el
tránsito de los dos archivos.

**Y al montarse el disco de respaldos salieron a la luz dos rojos que llevaban escondidos.** Las pruebas de la puerta
se **saltan** cuando no hay base de Calibre que copiar (`tests/fuentes/conftest.py`, línea 154), y la caché de pytest
—1,5 GB en un disco al 96 %— las hacía erra con `sqlite3.OperationalError: disk I/O error` antes de llegar a la
aserción. Con `--basetemp` limpio se ejecutan, y entonces `test_candado_ocupado_sale_75_y_no_escribe` falla en los
tres comandos que escriben en Calibre **por gramática y no por comportamiento**: la puerta devuelve 75 y no escribe,
que es el contrato, pero el mensaje trata de usted («ciérrelo y reintente luego») y la aserción buscaba el tuteo
(«reintenta»). Los dos están en HEAD desde la fusión, así que el desfase es viejo. La aserción pasa a comprobar la
**raíz** («reintent»), que es lo que la prueba quiere decir: que el mensaje pida reintentar, no en qué persona lo
pida. Lección de método: **una prueba que se salta no es una prueba verde**, y un entorno que la salta por falta de
disco la convierte en un rojo con fecha de caducidad.

### §9.39 Las estrellas, desde cualquier ventana y con un solo dueño: Calibre (2027-01-01)

Edison: «esas estrellas debo poder asignar desde aquí también» y «lo mejor sería usar una misma base de datos para que
cualquier cambio de cualquier lector modifique solo una cosa». Lo que rige:

- **La valoración es la de Calibre (`rating`) y no tiene copia.** Biblioteca Studio, Ñawinchay y Qillqa la leen de
  `metadata.db`; favorito es el libro con una estrella o más. Las horas son las de `progreso`, sumadas de todos los lectores.
- **Ponerla es una sola orden**, `lectura_base/main.py estrellas ID N --aplicar`. La apunta en la base de lectura (tabla
  `valoraciones`, esquema 4) y la lleva a Calibre por la puerta (§2.10). Con Calibre abierto, otra escritura en curso o sin
  el SSD de respaldos queda pedida, las ventanas la muestran igual y la lleva la orden siguiente o el ciclo de cada hora.
- **Si Calibre cambió después de pedirla, manda Calibre**: la fila recuerda qué estrellas se veían al pedir. Por eso la tabla
  guarda un pedido, no otra valoración.
- **Zotero sigue a Calibre.** La etiqueta ⭐ se escribe aunque el ítem ya tenga otras etiquetas, y quitar la estrella en
  Calibre quita la etiqueta; antes la sincronía la devolvía a Calibre desde Zotero.

Descartado: una base de favoritos aparte (sería la segunda verdad que se quería evitar) y escribir `metadata.db` por SQL con
Calibre abierto (§2.10 y §2.12). Límite: con Calibre abierto, su ventana muestra la estrella puesta fuera solo al reabrirlo.

### §9.38 La nota de un pasaje largo llega a la base: la huella de origen, entera y con versión (2026-12-25)

`huella_origen` cortaba a 160 caracteres y la nota y la intención van al final: en un pasaje largo, cambiarlas dejaba la
huella igual y el volcado decía `cambios: 0` (visto desde Ñawinchay el 2026-12-03). Ahora resume todos los campos sin
cortar y lleva el prefijo `2:`. Una huella sin prefijo se compara con la fórmula anterior y se renueva sin contar como
cambio: si se comparasen fórmulas distintas, un origen sin nota podría vaciar la que puso otro. Excepción: si la
anotación solo ha tenido ese origen y este es más nuevo, se toma lo que trae, y así vuelve lo que la fórmula anterior
perdió. Simulado sobre una copia de la base real con los cuatro orígenes: los mismos recuentos que antes.

### §9.37 Qué es una serie: un conjunto con sustento, nunca la procedencia (2026-12-24)

Edison, al ver «datafw minedu» con un solo libro: «un datafw no tiene nada que ver en colecciones». Una serie de
Calibre es un conjunto ordenado con sustento: un curso (CAF 12), un marco legal, un proyecto (tesis, monografía,
proyecto de ley) o una publicación periódica con dos números o más. De dónde vino un archivo no es una serie: la
institución va en la editorial y la carpeta de origen, en el ledger de la ingesta.

La campaña `migraciones/series-2026-12-24` (paso `pasos/series.py`, por la puerta) renombró 14 series que sí son
conjuntos (331 libros; «datafw inei - ENAPRES cuestionarios» → «ENAPRES - Cuestionarios», «datafw mef - Presupuesto
aprobado» → «Presupuesto público - Leyes aprobadas»…), dejó sin serie los 23 documentos sueltos de 12 series por
institución y ordenó por año y mes los informes del INPE. `serie_de()` de `ingesta/lib/identificar.py` ya no produce
«datafw …»: de datafw solo es serie la carpeta que es un conjunto con su año; un documento suelto no lleva serie.

Queda fuera: los 23 índices repetidos de «ENAPRES - Cuestionarios», que ya estaban; y los `fuentes.yml` generados,
que tomarán los nombres nuevos cuando se regeneren.

### §9.36 Menos letras en la ventana, los tipos en español y dos pendientes cerrados (2026-12-24)

Segunda ronda de la modernización, pedida por el autor al ver la primera: la ventana tenía «muchas letras» y las
indicaciones fijas la hacían parecer un asistente que explica en vez de una herramienta. La regla que queda:

- **La vista dice qué es y qué hay; el porqué va al globo, a la descripción accesible o al manual.** Se retiraron los
  párrafos bajo los títulos de los diálogos (ficha, catalogar con un chat, ficha de obra de Yachay, ajustes), las
  explicaciones de los estados vacíos («Elige un libro» ya no añade qué aparecerá), la pista fija del grafo (ratón y
  teclado siguen en su `Accessible.description`), la pista de la tabla de etapas, la línea de Leitner y el porqué del
  origen repetido en cada tarjeta de Fichas, las notas entre paréntesis («sin clave (la pone Better BibTeX…)») y la
  frase «Calibre y Zotero no se tocan», que la ventana repetía en cinco sitios.
- **La descripción de una etapa ya no ocupa dos líneas sobre su tabla**: es el globo y la descripción accesible de su
  fila en `ListaEtapas` (`filasMetodo` y `filasCoherencia` la mandan como `paraQue`). La cabecera de la etapa queda con
  la operación elegida y sus botones. Lo mismo las bandejas: su descripción sale de la lista y queda en la cabecera.
- **La confirmación de «Aplicar» dice la orden, las bases y el estado de la puerta**, sin el párrafo sobre el respaldo
  (los seis pasos se ven en la línea de pasos, que es donde ocurren).
- **Una prueba lo vigila** (`test_la_ventana_no_lleva_parrafos_ni_indicaciones`): ningún literal visible de un QML pasa
  de 64 caracteres ni un marcador de campo de 40, y una lista de textos retirados no vuelve. Quedan fuera los globos,
  lo accesible y la ayuda de la búsqueda (F1), que es ayuda y se abre a pedido.
- **Los tipos se leen en español y se buscan como antes** (cierra el pendiente del 2026-12-24): `TIPOS_ES` y
  `nombre_tipo` de `servicios/catalogo.py` traducen solo al mostrar (filtro «Tipo», su ficha puesta, la ficha editorial,
  la fila de la lista y el título del grupo). El valor del filtro y `tipo:book` no cambian; `tipo:libro` también casa.
  Un tipo que no está en la lista se muestra tal cual.
- **`Cifra.qml` se retiró**: los totales de Lectura y el resumen de la importación a Zotero son `TiraIndicadores`, como
  las demás cifras.
- **«Mesa…» en la barra de la selección** (Ctrl+Mayús+M; pendiente del 2026-12-01, la cuarta entrada de §9.25): pide
  el título, dice con qué nombre de archivo queda y la escribe `lib/mesas.py` (`desde_ids` y `crear`), su único
  escritor. No pisa una mesa que ya existe y, sin el índice, no guarda: `mesas` lo armaría leyendo las bases y la
  ventana no las abre. `studio/muestra.py` fija `MESAS_DIR` para que ni pruebas ni capturas toquen las del autor.
- **El nombre de un tema del Mapa lleva al catálogo** con `etiqueta:"<tema>"` buscado (parte del pendiente del
  2026-11-30).
- **En Revisión, cada porqué deja a la vista solo su fuente** («Grant y Booth (2009)»); la frase va al globo y a la
  descripción accesible.
- **Contraste medido** (WCAG, sobre los esquemas Lliphi con que se capturó): el texto normal da 15,5 en claro y 11,8 a
  15,1 en oscuro, y la selección 5,4 y 4,6. Quedan por debajo de 4,5 y **son del tema, no de la ventana**: en claro el
  texto atenuado (4,4), el de aviso (2,8) y el positivo (2,9); en oscuro el negativo sobre la ventana (2,8). La ventana
  no los usa para texto que haya que leer sin otro signo (van con icono o con su palabra); se avisa a `lliphi`.
- **Las teclas se prueban pulsándolas**: `tecla()` del guion de `tests/studio/test_modernizacion.py` manda
  `QKeyEvent` al ítem con foco (sin QtTest); así se comprueban ↓ ↑ Inicio y Fin en la lista de etapas y → ← + − y
  Ctrl+→ en el grafo.

### §9.35 La modernización de la ventana: un fichero de biblioteca (2026-12-24)

Parte del programa de modernización de las quince aplicaciones de escritorio
(`meta/programa/08-mantenimiento/modernizacion-escritorio-2026-12-24/`): su diagnóstico de esta ventana, las reglas
R1–R33 de `fundamentos.md` y el sistema de diseño de `gui-comun` 4.6. La personalidad que se fijó, en una frase: **un
fichero de biblioteca, denso, de tres paneles y sobrio, donde la tabla y la ficha del libro son las protagonistas**.
No se quitó ninguna función; cambió dónde vive cada una.

- **La ficha editorial tiene secciones** (R30; sistema de diseño §4). Era una sola columna de unas dos pantallas en un
  panel de 26 unidades. Ahora la cabecera queda fija (portada, título, clave con su copia, «Abrir» y las tres órdenes:
  nueva ficha, estudiar con la IA, citar en LaTeX) y debajo hay cuatro secciones con contador: **Citar** (Zotero,
  tipo, identificadores, si existen, etiquetas, descripción, formatos, «Abrir en»), **Lectura** (leído y subrayados en
  una tira, KOReader, la nota), **Fichas** (usado en, la ficha de obra de Yachay, las canónicas) y **Relaciones**
  (relacionados y parecidos). `Ctrl+AvPág` y `Ctrl+RePág` pasan de una a otra. Los datos van en pares rótulo–valor
  alineados a la izquierda (`Dato`): el `FormLayout` de Kirigami centra su contenido y en un panel estrecho lo
  despega del borde.
- **Método y Coherencia ya no apilan tres selectores** (R5, R8). Áreas, etapas y lado eran tres filas de píldoras
  iguales, una bajo otra. Las etapas son una lista a la izquierda (`ListaEtapas`: numeradas en el Método, porque son un
  camino; con su icono en la Coherencia; con su contador y ↑ ↓ Inicio Fin) y el lado es el `PanelDetalles` de la
  familia. Queda un solo selector segmentado a la vista: el de las áreas.
- **Las cifras son una tira, no cajas** (sistema de diseño §4): Inicio, Lectura y el Mapa usan `TiraIndicadores` de
  `gui-comun` 4.6. En Inicio cada cifra lleva a su lugar (`inicio.irCifra`) y «Leído esta semana» trae la tendencia de
  doce semanas. Inicio ya no saluda (R33): dice la fecha. `Cifra.qml` sigue en el resumen de una importación y en los
  dos totales de Lectura, donde es un dato dentro de un párrafo y no una tira. La tira es un `GridLayout`: sobre algo
  que llena la página lleva `Layout.fillHeight: false`, o se reparte el alto con ello (pasó en Lectura; hay prueba).
- **A 1024 × 640 nada se corta** (R6): se cortaban el último botón de la cabecera, la barra del catálogo con la ficha
  abierta y «Citar en LaTeX». Ahora ceden: los lados del catálogo se estrechan (10 y 20 unidades en vez de 16 y 24), la
  barra deja los rótulos «Agrupar:» y «Orden:», las tres órdenes de la ficha quedan en su icono y la búsqueda acorta su
  marcador. Cada control que pierde el texto conserva su nombre accesible y su globo.
- **La sintaxis de la búsqueda sale de los filtros** (R6): el párrafo al pie del panel de filtros se cortaba. Es
  ahora un globo (`AyudaBusqueda`, F1 o el botón junto al campo) con ejemplos que se añaden al pulsarlos; el campo
  de búsqueda se estrecha con la ventana y acorta su marcador antes que cortarlo.
- **«Sin Zotero» no depende del tema de iconos** (R16): `dialog-question-symbolic` no se pintaba en Lliphi Oscuro.
  `MarcaZotero` dibuja la marca (palomita o un círculo con «?») y la nombra.
- **Nombres accesibles** (R14): 25 controles no decían qué eran (14 campos de Revisión, 4 de «Nueva ficha», los
  buscadores de los filtros y del mapa, dos delegados, el grafo). `tests/studio/test_modernizacion.py` lee cada QML y
  falla si un campo, o un botón sin texto, no tiene `Accessible.name`. Las zonas que solo sirven a un globo de ayuda
  son `HoverHandler`, que no entra en el árbol de accesibilidad.
- **El grafo de conceptos se recorre con el teclado** (R12): flechas entre vecinos, `+` `−` `0` para acercar, `Ctrl` y
  flechas para mover, y el anillo de foco.
- **La carpeta de descargas no es un literal** (normativa 5.1): `copiarADescargas` toma `DESCARGAS_DIR` de `core/env.py`
  y, si no la hay, lo dice y no copia. Cierra el fallo de `test_privacidad_rutas` anotado el 2026-11-24.

**La «portada vacía sobre los diálogos» no era la tarjeta.** El pendiente del 2026-11-17 mandaba mirar
`TarjetaLibro.qml`. Lo que pasa: sin pantalla pinta el renderizador de software de Qt Quick, que repinta solo lo que
cambió, y un icono de máscara que se tiñe de nuevo con un diálogo modal ya abierto queda pintado sobre el fondo
translúcido del diálogo. Ocurre también con los iconos de `OpcionColor` y `BotonPrincipal`, no solo con la portada.
`animated: false` no lo evita, ni forzar un repintado medio segundo antes. Lo que sí: `studio/capturar.py` cambia el
ancho un píxel, ida y vuelta, y captura **en el mismo turno**, lo que obliga a repintar la escena entera en su orden.
Es un defecto de las capturas, no de la ventana en una pantalla con GPU; aun así, la portada vive ahora en
`Portada.qml` con `clip` y sin subir de capa. Queda propuesto para `Aplicacion.capturar` de `gui-comun`.

**Lo que no se tocó y por qué**: el filtro «Tipo» sigue mostrando los tipos de Zotero en inglés (`book`, `report`,
`statute`), porque ese texto es también el valor de la búsqueda `tipo:` y traducirlo pide decidir la sintaxis; el
acento rojo de Lliphi Oscuro en las píldoras es asunto de la familia; la captura clara del Mapa sigue sin poder
hacerse sin pantalla (2026-11-30).

### §9.34 Una sentencia entra por la puerta con su tipo, no solo por la ingesta (2026-12-23)

La investigación sobre el régimen económico constitucional leyó en un día más de cuarenta decisiones (sentencias del
Tribunal Constitucional, casaciones, resoluciones del Tribunal Fiscal, laudos) y no tenía cómo ingresarlas: `main.py
traer` solo reconocía normas y `lib/ingresar.py` las aceptaba con `tipo_zotero: "case"` pero las dejaba mal. Tres
defectos, los tres vistos en los veinte ingresos de ese día:

- **Calibre las clasificaba `Document`/«Guía»**: `TIPOS` no tenía fila para `case`. Las que entraron por la ingesta (la
  11024, la 11490) son `Case`/«Normativa»; ahora las dos puertas dicen lo mismo.
- **La segunda sentencia ya «existía»**: `cotejar` compara el título sin subtítulo y el primer apellido, y todas las
  sentencias de un tribunal son «Sentencia del Tribunal Constitucional» del mismo autor. Para esquivarlo se titularon
  «Sentencia del Tribunal Constitucional en el expediente…», distinto de las ya catalogadas. Ahora una decisión es la
  misma **solo por su expediente** (`mismo_expediente`): el del Tribunal Constitucional se compara sin ceros a la
  izquierda y con la sigla de hoy (`014-2002-AI/TC` y `00014-2002-PI/TC` son uno, porque el Tribunal renombró sus
  procesos); el de otro órgano, por sus números y letras seguidos y enteros (el caso `ARB/20/14` no es el `ARB/20/140`).
- **El PDF se rechazaba o no se comprobaba**: `es_la_obra` busca el título en las primeras hojas, y el título de una
  sentencia lo arma la biblioteca. Una decisión se reconoce por su expediente, que va en la cabecera; el año no se
  coteja, porque el del expediente no es el de la decisión.

**Lo que se decidió.** Una obra con `"tipo": "sentencia"` en la lista de `ingresar.py` no trae título ni autor: trae
`tribunal` (por omisión, el Tribunal Constitucional), `expediente`, `fecha` de la decisión y, si se quiere, `partes`,
`materia`, `numero_sentencia`, `clase` (`sentencia`, `auto`, `casacion`, `laudo`, `resolucion`, `acuerdo`) y `pdf_oa`.
`de_sentencia` arma lo demás con la grafía de las que ya están: «Sentencia del Tribunal Constitucional. Expediente N.°
014-2002-AI/TC (partes; materia)», autor institucional, `Case`/«Normativa», la fecha entera en `pubdate`, el
identificador `norma:stc_00014-2002-ai` de la ingesta (solo las del Tribunal Constitucional) y la dirección de la sede;
en Zotero, un ítem `case` con `caseName`, `court`, `docketNumber`, `dateDecided` y el título corto «STC …». Un título o
un autor que la lista ya traiga se respetan. Sin expediente la obra se omite y el plan dice por qué.

La clave de Better BibTeX sigue la fórmula de todas (`auth.lower + shorttitle(3, 3) + year`): sale
`tribunalconstitucionalSentenciaTribunalConstitucional2003` con su letra cuando se repite, que es lo mismo que haría
Better BibTeX. No se inventó una fórmula propia para las sentencias: Zotero manda en la clave (§1.6) y una clave distinta
aquí se desharía en la primera regeneración.

**`main.py traer`** reconoce la cita de una decisión por cómo empieza (STC, Sentencia, Exp., Auto, Casación, Laudo, RTF)
y la manda por `lib/ingresar.py` en vez de por la ingesta, que solo sabe de normas (su paso `bib`, su RIS y el
`norma_id` de `core` no conocen una decisión, y enseñárselo era tocar tres sitios para llegar al mismo registro). El
paso 00 es el cotejo por expediente; el 01, la fuente nueva `fuentes/tc`, que prueba la carpeta del año del expediente y
las seis siguientes con la sigla dada y con su par (la sede guarda el `00001-2022-PI` como `00001-2022-AI.pdf`, en la
carpeta del año en que se publicó); el 02 y el 03, `ingresar.plan` y `ingresar.aplicar`, con Calibre **y Zotero**
cerrados. Lo que no es del Tribunal Constitucional pide `--emisor` (un laudo) y `--url` (la sede no se adivina). Etiqueta
por omisión, `derecho`; colección de Zotero, «Jurisprudencia»; las dos se cambian con `--etiqueta` y `--coleccion`.

**Límites.** No pone serie (las de la ingesta están en «Marco legal 17 - Jurisprudencia»; la serie se asigna después). Un
PDF escaneado sin capa de texto no se puede comprobar y la sentencia entra sin archivo: se baja a mano y se adjunta con
`adjuntar` y `ocr`. La sede del Tribunal no publica la fecha de la decisión en la dirección: sin `--fecha` queda el año
de publicación. Las pruebas cubren el plan, el cotejo, la localización sin red, la salida 75 y `aplicar` de punta a punta
en la caja de arena, sobre copias de las dos bases (`test_traer.py`: el libro `Case`/«Normativa» con su fecha y su
`norma:stc_…`, el ítem `case` con su tribunal, su expediente, su colección y el PDF enlazado, y la segunda vez «existe»
aunque el expediente llegue con otra grafía). La sede real se consultó solo simulando: `traer "STC 06316-2008-PA/TC"`
halló el PDF en la carpeta de 2010 y con la sigla `AA`, y las que ya están (11024, 11593, 11603) salieron «existe».

De paso: las pruebas de `traer` usaban la Ley 28077 como norma «que no está», y el mismo día entró a la biblioteca real
(libro 11648); como la caja copia esa base, tres pruebas pasaron a rojo sin que el código cambiara. Ahora usan un número
que no existe (99977). Lección: **una prueba que copia la base real no puede apoyarse en que algo real falte**.

### §9.33 El texto completo, el catálogo en EPUB y los libros relacionados (2026-12-23)

Edison: «Implementa las que faltan», ante lo que [comparacion.md](comparacion.md) dejaba como *no está*. Lo del lector, en
`nawinchay/docs/decisiones.md` §2.26 a §2.29. Las dos bases nuevas son propias, viven en `$XDG_DATA_HOME/biblioteca/` y
niegan las rutas de Calibre y de Zotero, como la de lectura: no pasan por la puerta porque no tocan nada de ellos.

**El texto completo (`lib/texto.py`, `texto.sqlite`).** El índice de Calibre dice en qué libro está algo; este dice en qué
hoja, y abre Ñawinchay ahí. Es FTS5 sin guardar el texto: medido en 24 libros al azar, 0,44 GB para los 4739 contra 1,35 GB
guardándolo; el fragmento que se enseña se lee del archivo al pedirlo. Es incremental y se puede parar. La primera lectura
la empieza el autor («Leer los libros»), porque ocupa la máquina un buen rato. Un escaneado sin OCR queda anotado como tal.
No es dato del autor: se borra y se rehace.

**El catálogo en EPUB (`servicios/catalogo_epub.py`)** sale del mismo diálogo que la bibliografía, con lo elegido o lo
visible, para llevarlo en el lector.

**Los relacionados (`lib/relaciones.py`, `relaciones.json`).** Una relación es del autor, no un metadato del libro: por eso
no va a Zotero. Las que ya hizo allá se leen y se enseñan junto a estas, y se quitan allá. `relaciones.json` sí es dato del
autor, a diferencia del índice: no se rehace, y hoy el espejo diario de `waqaychay` no copia su carpeta.

### §9.32 Lo que Calibre y Zotero hacen y aquí faltaba (2026-12-23)

Edison: revisar «todas sus herramientas, funciones, opciones» de Calibre, Zotero, KOReader y Okular y llevarlas a Biblioteca
Studio y a Ñawinchay, para que sean «más completas, avanzadas y complementarias». El inventario completo, con lo que ya
estaba, lo nuevo y lo que se deja fuera, está en [comparacion.md](comparacion.md); lo del lector, en
`nawinchay/docs/decisiones.md` §2.25.

**El criterio.** Entra lo que ayuda a encontrar, comparar o sacar algo de la biblioteca, porque solo lee. No entra lo que
edita, convierte, borra o funde: Zotero manda en metadatos y citas (N 9.6), Calibre en los archivos, y las escrituras van
por la puerta.

**La búsqueda.** Una sola gramática en `servicios/catalogo.py` para el campo de búsqueda y para las guardadas: `-` niega,
`|` separa alternativas, `=` pide el valor exacto, `>`, `<` y los rangos valen en los campos numéricos, y `tiene:` y
`falta:` miran si un dato está. Una búsqueda guardada es ese texto con un nombre, en QSettings: no crea nada en Calibre.

**Posibles duplicados.** Una bandeja los agrupa por ISBN o DOI y por título y primer autor; los tomos de una colección con
distinto número no cuentan. Solo señala.

**Parecidos.** Por autor, colección y etiquetas en común; una etiqueta que llevan pocos libros acerca más que una que llevan
todos. Cada uno dice su motivo.

**La bibliografía.** `servicios/bibliografia.py` da BibTeX, RIS, CSL-JSON, CSV y APA 7 de lo elegido o de lo visible, sin
tocar ninguna base. En BibTeX un libro sin clave queda fuera y se dice: la clave es la de Better BibTeX y no se inventa. El
`references.bib` de un escrito sigue saliendo de Zotero y de su marco.

**Los subrayados.** Se busca en los de todos los libros y todos los lectores (`lectura_base/lib/consulta.py buscar`, en solo
lectura) y los de un libro se copian o se guardan en Markdown.

### §9.31 `taller`: lo que está en el Taller de Qillqa, para quien pinta una columna de trabajos (2026-12-21)

Edison: los trabajos del Taller de Qillqa «deben estar en sincronización con Biblioteca Studio y Ñawinchay». La lista
la decide el Taller (Yachay, `api_taller.tablero`) y la deja en `$YACHAY_DIR/taller.json` cada vez que su dueño lo abre;
`lib/consulta.py taller` la lee y la entrega con lo que un lector necesita: la `carpeta` de cada escrito y de su
presentación (su mesa es la de `fuentes`) y las obras de cada proyecto de ley y de cada post ya resueltas por
`_resolver`, la misma forma de una mesa. Una clave de Zotero se lleva a su libro por el índice; la que el índice no
tiene sale con `falta`. Solo lee, como las demás órdenes salvo `citar`. Aquí no se repite la regla del Taller (qué
escritos, qué posts): eso sería una segunda fuente de verdad.

### §9.30 La ruta que caduca y el refresco que llevaba un mes callado: el paso 03 de las normas del PL-2026-010 (2026-12-03)

Cerrando el paso 03 de las seis normas que sustentan el proyecto de ley de derechos de los estudiantes de educación
superior no universitaria, tres leyes del Congreso salían como «copia de Calibre ausente» al simular el archivado: la fe
de erratas de la Ley 32304 (11286), la Ley 29394 (11317) y la Ley 27942 (11320). El archivo estaba, en su sitio y byte a
byte idéntico al original de la zona de entrada. Lo que apuntaba mal era la fila, y por una razón que el código ya
preveía: **Calibre renombra la carpeta del libro cuando cambian su título o su autor**, y una pasada editorial canonizó
el autor de «Congreso de la Republica» a «Congreso de la Republica del Peru». Los tres decretos del MINEDU se salvaron
por casualidad, no por estar mejor registrados: su autor no cambió, así que su ruta vieja sigue siendo la buena.

**Lo grave es por qué el refresco no lo arregló, que es para lo único que existe.** `archivar.py` pide a Calibre la ruta
actual de cada libro con `calibredb list -s "id:N or id:M or …"`. Con los 1220 ids del ledger esa consulta mide 14 603
caracteres y revienta el analizador de búsquedas de Calibre, que es recursivo (`RecursionError` con 973 marcos
repetidos): sale con `rc=1` y la salida vacía. Y como la salida se leía con `json.loads(out.stdout or "[]")`, la cadena
vacía se volvía una lista vacía **sin lanzar nada**: ningún `except`, ningún aviso, ninguna ruta refrescada. El
mecanismo llevaba callado desde que el ledger pasó de unos 970 ids, en noviembre, y nadie podía notarlo porque su único
síntoma es un aviso que parece decir otra cosa («la copia no está» cuando la copia sí está y la fila no sabe dónde).
Ahora el refresco se pide por lotes de 100 ids, 13 llamadas sobre el ledger de hoy, y un lote que falle lo dice con su
`rc` y la última línea de su error. La medida de que estaba callado: al arreglarlo, la simulación del lote entero pasó
de 4 documentos archivables a 43, y de 4 copias ausentes a ninguna.

**`archivar` acepta `--solo REGEX`**, como `catalogar` desde siempre y como `identificar` desde §9.29. No es simetría por
simetría: `archivar --aplicar` sin acotar **retira los originales de todas las filas catalogadas**, también los de otras
sesiones que dejaron sus PDF en la zona de entrada. Hoy habría retirado el informe de gastos tributarios de la Sunat de
otra sesión junto con nuestras seis normas. Filtra por la ruta de origen, como `catalogar`; si el regex no casa con
nada sale con error en vez de archivar todo, y en una corrida acotada **no corre el barrido global de enlaces rotos**,
porque acotar tiene que acotar de verdad. Con `--solo`, nuestras seis piezas se archivaron (modo manifiesto: la entrada
queda en `entrada/fuentes.yml` y el original se borra) y las 1234 filas restantes del ledger quedaron intactas,
comprobado comparando el ledger con su respaldo: 7 líneas cambiadas, ninguna ajena.

**El cuarto caso no es el mismo, y por eso no se tocó.** La Ley 32304 en sí (11285) también apuntaba mal, y al refrescar
su ruta apareció lo de debajo: el PDF que guarda Calibre **no es el original de la zona de entrada**. En la biblioteca
está la publicación oficial de El Peruano (11 páginas, 17 de abril de 2025, 2 592 163 bytes) y en la entrada quedó el
texto sistematizado del SPIJ con sus concordancias (28 páginas, 3 836 592 bytes, generado con jsPDF el 30 de noviembre).
`archivar` se niega con «difiere del original (¿convertido?)» y hace bien: borrar ese original sería perder un documento
distinto, no una copia. Cuál de los dos textos debe estar en la biblioteca, o si el sistematizado entra como segundo
formato del mismo libro, es una decisión editorial y está en `estado.md` §Por hacer.

Dos cosas que se vieron y **no** se cambiaron:

- **`en_entrada` busca `/scripts_for_fuentes/entrada/`, el nombre anterior de este repo**, así que la comprobación da
  falso y lo archivado desde la zona de aterrizaje deja su entrada en un manifiesto, que es lo contrario de lo que el
  comentario de esa línea declara. **Aquí se dijo que no era un defecto, y lo es**: lo corrigió el mismo día la sesión
  del informe de la Sunat, comparando contra `CIL` (la zona de entrada de la configuración) y no contra el nombre de
  nadie, y de paso arregló que la simulación rotulara «manifiesto» una fila que iba a borrarse. El error de este
  análisis fue leer mal la prueba: `entrada/fuentes.yml` **no** lo escribió esta deriva, lo generó a propósito
  `manifiesto/main.py generar` el 4 de noviembre (lo dice su propia cabecera, con `proyecto: ingesta` y 285 entradas),
  y de las 93 filas archivadas desde la zona de aterrizaje, 28 lo fueron en septiembre y octubre, cuando el literal aún
  casaba y no se registraba nada. Así que el archivo no probaba nada sobre `archivar`. Lo que no se midió es el daño que
  viene: los 41 documentos que quedan por archivar están en **nueve subcarpetas** de la zona de entrada
  (`2026-11-30-anomalias-geneticas` con 20, `flujo-de-conocimiento-2026-11-18` con 14, `2026-11-19-lectura-guiada-adjuntos`
  con 11…), y como `raiz_de` no tiene regla para `entrada/` devuelve la carpeta del archivo, de modo que archivarlos
  habría creado **ocho `fuentes.yml` nuevos**, uno por lote, ninguno de un proyecto. Las seis normas de este trabajo
  estaban directamente en `entrada/`, donde ese manifiesto hecho a propósito ya existía, así que se añadieron a él y
  nada se dispersó: se vio el único caso en que la deriva es inocua. Y no se pierde nada por no registrar, que era el
  miedo: el ledger ya guarda origen, SHA-256 y `calibre_id`, y los ledgers son la verdad. Las seis entradas que este
  trabajo dejó en `entrada/fuentes.yml` se quedan: borrar un registro de procedencia para cuadrar con una regla que
  dice no escribirlo es destruir información por simetría. El argumento del repo público, en cambio, no se sostiene por
  ningún lado: `.gitignore` lleva `entrada/*` desde siempre, así que ese `fuentes.yml` nunca llegó a publicarse.
- **La columna `zotero_key` del ledger no la escribe nadie.** El puente real es `#zotero_key` de Calibre, que es lo que
  `ris.py` consulta para no volver a exportar una obra ya enlazada, de modo que nada se duplica. Pero `main.sh estado`
  cuenta «pendientes de Zotero» con la columna del ledger, así que las siete normas de hoy seguirán saliendo como
  pendientes aunque tengan su ficha. Es un informe que miente, no un dato que falte: se arregla en `estado`, leyendo
  el puente donde está.

Las siete normas quedaron con su ficha en Zotero por `lib/importar_zotero.py --aplicar` (7 nuevas, 0 dudosas, ninguna ya
estaba), cada una con su clave de Better BibTeX, su adjunto enlazado al archivo de Calibre (`linkMode=2`, relativo a la
raíz de la biblioteca como las otras 4 569) y su colección del lote; después la puerta escribió las siete
`#zotero_key` en Calibre. Dos claves salieron pobres, `ministeriodeeducacionDecretoSupremoNdeg2021` y la de 2019, porque
la fórmula toma las primeras palabras del título y en un decreto supremo esas palabras son «Decreto Supremo N.°»: son
únicas y válidas, y Zotero manda en la clave (§1.6), así que se quedan.

**Y la contradicción de fondo tampoco hay que decidirla: se mide.** Quedaba en pie que el código declara que la zona de
aterrizaje no lleva manifiesto mientras en el disco hay un `entrada/fuentes.yml` deliberado, con 285 entradas. Ni es un
índice que `archivar` deba alimentar ni un residuo que haya que retirar: es un **índice derivado**, y lo dicen dos
hechos. Primero, `CIL_DIR` está en `RAICES_VIGILADAS` de `manifiesto/config.py`, así que la zona de entrada es una raíz
que la suite del manifiesto vigila a propósito, y `manifiesto/main.py todo` la recorre con las otras dos. Segundo, al
simular `manifiesto/main.py generar entrada` hoy saldrían **1 244 entradas**: 0 de enlaces, **1 039 del ledger** y 285
del archivo previo. O sea que el índice se reconstruye del ledger, que es la verdad de la procedencia. De ahí que
`archivar` no tenga que escribirlo, y no deba, porque lo dispersaría por lote, y que no haya nada que retirar: el
archivo se regenera cuando se quiera y lo que dice ya está en el ledger. Lo único que estaba mal era el literal muerto.

**La canonización de un autor invalida todo almacén que guarde la ruta, y hay más de uno.** Mover la carpeta de
«Congreso de la Republica» a «Congreso de la Republica del Peru» dejó dos rastros apuntando a la vieja, no uno: las
filas del ledger, que es lo que arrancó esto, y el **diario de Ñawinchay del libro 11285, con siete glosas detrás de una
ruta muerta** (`<datos>/diario/c11285.json` guarda `libro.ruta`). Las glosas estaban intactas; lo que no resolvía era el
camino, así que el lector las habría dado por perdidas. Se comprobó primero que fueran del mismo documento, porque el
`md5` parcial del diario es el del PDF que Calibre tiene hoy y no el del texto sistematizado del SPIJ que quedó en la
entrada, y se re-apuntó por la API del propio lector (`Libro` + `Diario.abrir` + `guardar`, nunca el JSON a mano): una
sola línea distinta y las siete anotaciones en su sitio. Lo encontró la sesión del PL-2026-008 al avisar de que a ella
le había pasado con cinco. Quien renombre un autor en Calibre tiene que mirar, además del ledger, el diario de
Ñawinchay y los enlaces `attachments:` de Zotero.

De paso, la misma clase de deriva que el literal muerto, en los dos generadores del manifiesto: la cabecera que escriben
citaba `scripts_for_fuentes/manifiesto/main.py`, el nombre anterior del repo, en 30 archivos ya rastreados de `escritura`
y `datafw`. Ahora dice `biblioteca-studio/manifiesto/main.py`; esos 30 lo tomarán cuando se regeneren, que es su camino
normal («no se edita a mano: se corrige en Calibre y se regenera»).

**Coda, el mismo día: la ruta absoluta volvió, y el escritor sí estaba identificable.** Mientras se escribía esto, una
fila nueva del ledger (11322, `ley_27037.pdf`, de la sesión del paso 0 del PL de exoneraciones, que comparte este
checkout) entró con el `origen` absoluto, lo que puso en rojo dos pruebas de `tests/fuentes/test_privacidad_rutas.py` en
un repo público. No era el dato lo que había que arreglar, como en `5a4e5cd`: `identificar.py` resuelve bien el origen
(líneas 348 y 349, relativo a `CIL_DIR` o por `R.a_texto`), y el que escribía absoluto era `lib/ingresar.py:552`, que se
relativizaba a mano contra `datos.parent` y, si no casaba, guardaba la ruta tal cual en vez de usar `lib/rutas.py::a_texto`,
la única función del ecosistema para las rutas de un ledger (F5, RQ-SEC-01). Lo arregló la sesión del informe de la
Sunat en cuanto se le dijo, y las dos líneas ya escritas las corrigió la sesión que las había puesto: el ledger no tiene
hoy ninguna ruta absoluta. La lección es la de `5a4e5cd` al revés: corregir las filas a mano y no al escritor solo
compra tiempo hasta la siguiente norma que entre por esa puerta.

Y una trampa pequeña que costó un rato: **escribir `/` + `home` + `/` como marcador en un archivo rastreado pone la
prueba en rojo igual que una ruta de verdad**, porque `test_ningun_archivo_rastreado_lleva_home_ni_correo` busca el
literal, no un patrón con el nombre del usuario (el propio archivo de la prueba lo parte en tres para no contarse a sí
mismo). Documentar un defecto de rutas sin nombrar la ruta se hace diciendo «la carpeta de inicio del usuario, y luego
tal cosa», que además es lo que hay que escribir en un repo público.

**Tercera trampa, y la más fácil de confundir con un defecto: dos sesiones no pueden medir a la vez.** La sesión del
PL-2026-008 midió `tests/fuentes` entera y le dio 4 fallidas y 188 pasadas, cuando a esta le había dado 1 y 195 un rato
antes; corriéndolas solas, las tres de diferencia fallaban 2 de 3, o sea intermitentes. La causa no es el azar: las tres
son `test_candado_ocupado_sale_75_y_no_escribe[catalogar|ocr|paquetes]`, que ocupan el candado y esperan **su** mensaje,
y reciben el de «Calibre está abierto (o corre otro calibredb)». Está en el orden de las dos puertas, comprobado:
`lib/escribir.sh:110` llama a `calibre_abierto` antes de tomar el candado, y `lib/escribir.py:149` comprueba
`_app_abierta(r"^calibre")` antes de `candado("calibre")`. Así que la suite de `tests/calibre` de una sesión, que lanza
`calibredb`, hace fallar las pruebas de candado de la otra. **Un recuento de rojas medido mientras otra sesión corre
estas suites no vale**, y conviene decir cuándo se mide.

Lo que lo hace traicionero es que `CLAUDE.md` ya avisa de lo vecino —«si corre otro `calibre*`, las pruebas de escritura
de `fuentes` se saltan (75)»— y eso tranquiliza: saltarse no es fallar. Las de candado no se saltan, fallan, porque
afirman sobre el texto del error y el error que llega es el de la comprobación anterior. Descontadas esas tres, las dos
sesiones coinciden: las rojas reproducibles del árbol son dos, `test_codigo_sin_lib_comun_ni_reparaciones` (por el
`Path.home() / "Downloads"` de `studio/biblioteca_app/controladores/libros.py:927`, que además es inalcanzable porque
`core/env.py:77` define `DESCARGAS_DIR` siempre: el arreglo es borrar ese respaldo, no sustituirlo) y
`test_register_aplica_por_la_puerta` (la k5 del SSD). Ninguna de las dos está en HEAD; las dos son de cambios sin
comitear de otras sesiones.

Las tres trampas del día son la misma: **el verificador que uno se inventa confirma lo que uno espera.** El regex propio
más estrecho que el de la prueba, el `COLLATE NOCASE` que convierte una discrepancia en un cero, y un recuento tomado
mientras otro mide. Se arreglan igual: con el patrón que usa la prueba, comparando donde la comparación no miente, y
sabiendo quién más está corriendo.

**Corrección a la tercera trampa: la causa que se escribió arriba era falsa.** Aquí se atribuyeron las tres rojas de
`test_candado_ocupado_sale_75_y_no_escribe` a que la suite de una sesión, al lanzar `calibredb`, hacía fallar las
pruebas de candado de la otra. El mecanismo existe —el orden de las dos puertas es el que se comprobó, con
`calibre_abierto` antes del candado— pero **no era lo que pasaba**, y la prueba de que no lo era estaba en la propia
aserción que la otra sesión citó: `assert 'reintenta' in '… ciérrelo y reintente luego (salida 75)'`. Lo que falla ahí
es la aguja, no la rama. La aserción de HEAD (`tests/fuentes/test_puerta.py:50`) busca **«reintenta»**, en tuteo, y
todos los mensajes de la puerta tratan de **usted** («ciérrelo y reintente luego», «conéctelo y reintente», «reintente
luego»): falla sola, en un árbol limpio, sin nadie midiendo al lado, y por el mismo motivo con el mensaje del candado
que con el de la aplicación abierta. Es un desfase de HEAD, de la fusión, y lo arregló la sesión del informe de la Sunat
comparando la raíz («reintent») con el porqué escrito al lado.

Y la intermitencia, que fue lo que hizo creíble la historia de la colisión, tiene su propia causa, también medida por
esa sesión: las pruebas de la puerta **se saltan** cuando no hay base de Calibre que copiar (`conftest.py:154`), y la
caché de pytest, 1,2 GB en un disco al 96 %, las hacía **errar** con `sqlite3.OperationalError: disk I/O error` antes de
llegar a su aserción. Con `--basetemp` limpio fallan las tres, siempre. De ahí su lección, que es mejor que la de
arriba: **una prueba que se salta no es una prueba verde.**

Lo que queda en pie de la trampa: el orden de las dos puertas es real y conviene conocerlo, y dos sesiones midiendo a la
vez sigue siendo mala idea. Lo que no queda en pie es que fuera la explicación de estos tres fallos. El error de este
análisis fue leer el mensaje del error en vez de la aguja de la aserción, justo después de haber verificado el orden de
las comprobaciones: tener recién confirmado un mecanismo es lo que hace atractivo atribuirle el siguiente síntoma. Es la
cuarta vez en el día que una conclusión se corrige, y las cuatro por la misma razón, mirando los datos para confirmar lo
que ya se esperaba.

**Los dos textos del 11285 ya dejaron rastro en la base de lectura, y eso amplía la decisión pendiente.** Buscando en
solo lectura un pasaje duplicado que otra sesión mencionó, salieron cinco grupos de anotaciones vivas repetidas y **tres
son de este libro**. No las dejó el re-apuntado del diario de hoy, que no vuelca: las cuatro parejas se crearon el
2026-11-30 en dos volcados separados por 49 minutos, y la diferencia entre ellos lo dice todo. El de las 22:06 ancla en
hojas 1, 9, 22 y 27 con `pagina` igual a `hoja`, o sea sin cotejar, y 27 hojas solo caben en el texto sistematizado del
SPIJ (28 páginas). El de las 22:55 ancla en hojas 1, 4, 9 y 11 con páginas 4, 7, 12 y 14, que son las de la publicación
oficial de El Peruano (11 páginas) y las que tiene el diario de hoy. Son los **mismos cuatro pasajes leídos sobre dos
documentos distintos**, y la base no pudo unirlos porque su huella difiere: cambió la posición.

Así que la decisión de §Por hacer no es solo qué original se queda en la entrada: hay que decidir también **qué pasa con
las cuatro glosas hechas sobre el texto que no quedó**. Si el libro es la publicación oficial, esas cuatro apuntan a
páginas que ese PDF no tiene, y citarlas daría una página falsa, que es peor que no tenerlas. No se tocan aquí: la base
de lectura solo la escribe `lectura_base/lib/base.py` y cuál de las dos lecturas sobrevive es editorial. Los otros dos
grupos no son de este trabajo: el del libro 10126 se creó hoy a las 19:47 y es el que su sesión reconoció, y el del
1052 es anterior.

De paso, una trampa de esa base para quien la consulte: **`borrada` es una marca de tiempo, no un booleano** (NULL
mientras la anotación vive). Un `where borrada = 0` no casa con nada y devuelve «0 anotaciones», que parece una base
vacía y es una consulta mal escrita; de sus 664 anotaciones, 369 están vivas.

**Corrección al párrafo anterior: son tres grupos, no cuatro, y el reparto importa.** Lo contó la sesión del informe de
la Sunat y aquí se comprobó: cada volcado dejó cuatro anotaciones, pero el cuarto de cada uno es un pasaje distinto (la
del 22:06 cita a la Sunedu en la hoja 22; la del 22:55, la potestad sancionadora en la hoja 9), así que no emparejan.
Lo que se contó mal fue anotaciones por volcado, llamándolas parejas. Los tres grupos vivos del 11285, agrupando por
pasaje (`group by calibre_id, texto_normal having count(*) > 1` sobre `borrada is null`), son:

- **563 y 570**, «regular la creación, gestión institucional y pedagógica»: **misma huella** (las dos en la hoja 1), o
  sea un duplicado simple, sin nada editorial que decidir. Pero no da igual cuál se queda: la 563 trae `pagina` «1», que
  es su hoja sin cotejar, y la 570 trae «4», la página impresa del texto oficial. Se queda la cotejada.
- **564 y 571** y **566 y 573**: **huellas distintas**, el mismo pasaje en la hoja 9 contra la 4 y en la 27 contra la 11.
  Ahí está la decisión editorial, porque son dos documentos.

Y la consecuencia práctica, que es de esa sesión y aquí no se había sacado: **una puerta que reúna duplicados agrupando
por huella se deja fuera justo los que necesitan decisión**, porque la huella incluye la posición y lo que hay que
detectar es el mismo pasaje anclado en dos ediciones. Por huella salen tres grupos en toda la base; por pasaje, cinco.
Quien la construya tiene que agrupar por el texto y mirar la huella después, para saber si lo que tiene delante es un
volcado repetido o dos lecturas.

**Y el alcance es mayor: la lectura del SPIJ está exportada a tres lectores.** Lo avisó la sesión del informe de la
Sunat, que vio su propio duplicado exportado por el ciclo de los 30 minutos, y en el 11285 se comprobó mirando
`presencias`. De las cuatro anotaciones del volcado de las 22:06, las del texto sistematizado, siguen vivas **4 en
Okular, 4 en Yachay y 2 en Zotero** (`563` → `3NNWYMY5`, `564` → `UAECRVQP`; las de las hojas 22 y 27 no llegaron a
Zotero), con los identificadores `okular-c78ddc12e847a738`, `okular-2bcb2e3e0c8f1082`, `okular-4765d794ffa67ec1`,
`okular-654eff8a5fc5cb5b` y Yachay 262 a 265. **Ñawinchay sí las retiró**: sus cuatro presencias quedaron `ausente` a
las 22:55:20, justo cuando entró el volcado del texto oficial, que es el comportamiento correcto. Lo que no se deshizo
fue la exportación a los otros tres.

Así que la decisión pendiente no toca 4 filas de la base: toca **4 filas y 10 presencias vivas en tres herramientas**,
todas ancladas a páginas que el PDF del libro no tiene. Nada de eso se arregla aquí ni a mano en cada herramienta: la
base la escribe solo `lectura_base/lib/base.py` y lo que va a Zotero pasa por la puerta.

De paso, la misma trampa de esa base **dos veces en la misma tabla**: `ausente` de `presencias` también es una marca de
tiempo, no un booleano (301 con valor, 1 345 en NULL). Un recuento con `ausente is not 1` cuenta como vivas las que
están retiradas, y así salió primero que Ñawinchay conservaba las cuatro del SPIJ, que es lo contrario de lo que pasa.
Lo correcto es `ausente is null`, igual que `borrada is null` en `anotaciones`.
