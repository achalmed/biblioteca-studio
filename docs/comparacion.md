---
tipo: doc
titulo: "Comparación con Calibre y Zotero: qué hace cada uno, qué tiene Biblioteca Studio y qué se deja fuera a propósito"
estado: activo
genero: referencia
---

# Comparación con Calibre y Zotero

Revisión del 2026-12-23 sobre Calibre 9.19 y Zotero 10.0.10, menú por menú. La parte de los lectores (KOReader, Okular y el
visor de Calibre) está en `nawinchay/docs/comparacion.md`. Las decisiones, en [decisiones.md](decisiones.md) §9.32.

**Cómo se lee la última columna**: *ya estaba* · **nuevo** (2026-12-23) · *allá* (se hace en su programa, a propósito) ·
*no está* (no se ha hecho; no hay una razón de fondo en contra).

## Calibre

| grupo | qué ofrece | en Biblioteca Studio |
|---|---|---|
| Buscar | campos, `and`/`or`/`not`, valor exacto, comparaciones, presencia de un dato | **nuevo**: `-` niega, `\|` alternativas, `=` exacto, `>` `<` y rangos, `tiene:`, `falta:` y siete campos más |
| Búsquedas guardadas y bibliotecas virtuales | guardar una consulta con nombre y volver a ella | **nuevo**: guardar la búsqueda, en el panel de filtros |
| Navegador de etiquetas | autores, series, etiquetas, editoriales, con sus cuentas | *ya estaba*: colección, autor, década y tipo (F9) |
| Ordenar y agrupar | por cualquier columna | *ya estaba*; **nuevo**: por última lectura, avance y páginas |
| Libros parecidos | mismo autor, serie, etiquetas, editorial | **nuevo**: «Parecidos» en la ficha, cada uno con su motivo |
| Buscar duplicados (complemento) | por título, autor o identificador, y fundir | **nuevo**: bandeja «Posibles duplicados», que solo señala; fundir, *allá* |
| Libro al azar | uno cualquiera | **nuevo**: Ctrl+Mayús+R, de los visibles |
| Explorar anotaciones | las de todos los libros, con filtro, y exportarlas | **nuevo**: Ctrl+Alt+F busca en los subrayados y notas de todos los lectores; los de un libro se copian o guardan en Markdown |
| Crear catálogo | CSV, XML, BibTeX, EPUB, MOBI | **nuevo**: BibTeX, RIS, CSL-JSON, CSV y APA 7 (Ctrl+Mayús+B); y el catálogo en EPUB, con portadas e índice |
| Portadas, lista y detalles | cuadrícula, lista, panel del libro | *ya estaba*: portadas, lista compacta (Ctrl+G) y ficha editorial |
| Guardar en disco, abrir la carpeta | copiar los archivos fuera | *ya estaba*: copiar los PDF a Descargas (Ctrl+Mayús+D) y abrir en Dolphin |
| Buscar en el texto completo de los libros | índice de todo el contenido | **nuevo**: Ctrl+Mayús+T, con índice propio por página; abre Ñawinchay en la hoja |
| Editar metadatos, portada, mapeadores | uno a uno o en bloque | *allá* o por las etapas de Coherencia, con sus seis pasos |
| Convertir, pulir, editar el libro, su índice | 22 formatos de entrada y 20 de salida | *allá* |
| Dispositivos, servidor, correo, noticias, tienda | enviar, compartir, descargar | *allá*: el lector del ecosistema es KOReader y se sincroniza solo |
| Quitar libros, cambiar de biblioteca, mantenimiento | borrar, varias bibliotecas, comprobar | *allá* |
| Preferencias y complementos | 21 páginas | *allá*; el complemento «Ecosistema» lleva de un programa a otro |

![Buscar en el texto completo de los libros](figuras/biblioteca-studio-texto.png)

![Buscar en los subrayados de todos los libros](figuras/biblioteca-studio-subrayados.png)

## Zotero

| grupo | qué ofrece | en Biblioteca Studio |
|---|---|---|
| Añadir por identificador | DOI, ISBN, PMID, arXiv | *ya estaba*: la etapa Entrada, y verificar los DOI y los ISBN de una lista |
| Importar | RIS, BibTeX, CSL-JSON, desde el portapapeles | *ya estaba*: «Fusionar e importar a Zotero» |
| Exportar y crear bibliografía | formatos de intercambio y estilos CSL | **nuevo**: cinco formatos; otros estilos que APA 7, *allá* |
| Búsqueda avanzada y guardada | condiciones combinadas | **nuevo**: la misma consulta de arriba |
| Elementos duplicados | detectar y fundir | **nuevo** señalar; fundir, *allá* |
| Elementos sin archivo, sin clasificar | listas de lo que falta | *ya estaba*: las bandejas; **nuevo**: `falta:` con cualquier dato |
| Leído recientemente | lo último que se abrió | *ya estaba* en Inicio; **nuevo**: orden «Última lectura» |
| Colecciones y selector de etiquetas | carpetas y etiquetas | *ya estaba*: colección y filtros; las etiquetas, en la búsqueda (`etiqueta:`) |
| Notas y anotaciones | notas por elemento, anotar el PDF | *ya estaba*: la nota de Obsidian, las fichas y la base de lectura; anotar, en Ñawinchay |
| Elementos relacionados | enlaces puestos a mano | **nuevo**: Ctrl+Mayús+L, con un porqué; los puestos en Zotero se leen y se ven juntos |
| Citar en el procesador de textos | Word, LibreOffice, Docs | *allá* ([citar.md](citar.md)); aquí, copiar la clave o «Citar en LaTeX» |
| Editar datos, papelera, grupos, fuentes RSS, mis publicaciones, informe, escaneo RTF | gestión propia de Zotero | *allá* |

![Relacionar un libro con otros](figuras/biblioteca-studio-relacionar.png)

![Exportar la bibliografía](figuras/biblioteca-studio-bibliografia.png)

## Por qué hay cosas que se quedan allá

- **Zotero manda en metadatos y citas y Calibre en los archivos.** Una segunda ventana que edite lo mismo sería otra
  autoridad, y la sincronización tendría que adivinar cuál vale.
- **Lo que no se deshace** (borrar, fundir) se hace donde hay papelera. Aquí se señala y se abre el libro allí.
- **Convertir y editar libros** ya lo resuelve Calibre; repetirlo no acerca a leer ni a escribir.
