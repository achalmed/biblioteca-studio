---
tipo: ficha_catalogacion
calibre_id: 11311
zotero_key:
clave_bibtex:
proyecto:
verificacion:
  estado: verificado
  metodo: cotejo de bytes contra lo publicado y lectura de las tres páginas
  fecha: 2026-12-02
---

> Ficha de catalogación de la «Guía rápida para la redacción de proposiciones legislativas (edición de octubre de 2026)». Generada por `ingesta/lib/identificar.py` el 2026-12-02 y **corregida a mano** el mismo día: el clasificador solo leyó el nombre del archivo descargado. Confianza: **alta**.

## Origen

`https://diputados.congreso.gob.pe/wp-content/uploads/2026/10/Guia-proposiciones-legislativas.pdf`, enlazada desde
`https://diputados.congreso.gob.pe/modelos-formatos-y-guias/` · traída por `main.py descargar articulo … --aplicar`
(fuente `citation_pdf_url`, ledger `fuentes_descargadas.tsv`) · SHA-256
`ad9d280d7ef16c7dca5377b9f4fe2c5c4f1f125b970399f2ea85be74282ffe04` · 184 641 bytes, iguales a los publicados · 3 págs ·
con texto · PDF creado el 2026-10-06.

## Zotero
| Campo | Valor |
|---|---|
| Item Type | Report |
| Title | Guía rápida para la redacción de proposiciones legislativas (edición de octubre de 2026) |
| Author | Congreso de la República |
| Contributor | Área de Técnica Legislativa |
| Date | 2026-10-06 |
| Publisher / Institution | Cámara de Diputados, Congreso de la República |
| Place | Lima, Perú |
| URL | https://diputados.congreso.gob.pe/wp-content/uploads/2026/10/Guia-proposiciones-legislativas.pdf |
| Language | es |
| Extra | Edición vigente; supera la edición de agosto de 2026 (Calibre 10350) |
| Tags | documento_oficial, guia, tecnica_legislativa, edicion_vigente |

RIS listo para importar: `ingesta/salida_ris/guia_redaccion_proposiciones_2026-10_11311.ris`.

## Calibre
| Campo | Valor |
|---|---|
| Title | Guía rápida para la redacción de proposiciones legislativas (edición de octubre de 2026) |
| Authors | Congreso de la República |
| Publisher | Congreso de la República |
| Pubdate | 2026-10-06 |
| Languages | spa |
| Tags | documento_oficial, guia, tecnica_legislativa, edicion_vigente |
| #clasificador | Informe |
| #item_type | Report |

## Las dos ediciones: cuál manda

La biblioteca tenía ya esta guía en su **edición de agosto de 2026** (libro **10350**, 102 572 bytes, PDF creado el
2026-08-12). No se reemplazó: **manda la de octubre (11311)** y la de agosto se conserva rotulada como edición
anterior, con el título y las etiquetas que lo dicen (`edicion_vigente` frente a `edicion_superada`) y un comentario
en cada libro que apunta al otro.

El porqué de conservarla: la edición de agosto es la que se cotejó, el 2026-11-29, para escribir las reglas del
verificador de técnica legislativa del Taller (`yachay/yachay/tecnica.py`). Si se sobrescribía el archivo, ese cotejo
dejaba de ser auditable y nadie podría volver a comprobar contra qué se escribió cada regla. Una guía que el Congreso
republica sin número de edición solo se distingue por su fecha y sus bytes, así que la fecha va en el título.

## Qué cambió entre las dos ediciones

Las **siete secciones, sus nombres y su numeración son los mismos** (1 Formato del documento, 2 Objeto, finalidad y
contenido, 3 Lenguaje y redacción, 4 Números, mayúsculas y signos, 5 Título y estructura de la ley, 6 El artículo,
7 Modificatorias, derogatorias y referencias). Las diferencias son cuatro:

1. **§3, fila nueva «Reglas de ortografía y gramática»**: remite a la Real Academia Española, al *Diccionario de la
   lengua española*, al *Diccionario panhispánico de dudas* y al *Diccionario panhispánico del español jurídico*, con
   hipervínculos. Es la primera fila de la sección y empuja a las demás.
2. **§3, fila «Género», reescrita**: de «se prefiere el masculino; para preservar el lenguaje inclusivo se usa el
   plural (p. ej., "los enfermeros")» a «el uso de lenguaje inclusivo no implica el desdoblamiento del lenguaje para
   referirse a mujeres y hombres», con fundamento en la **Ley 32003**, que modifica la Ley 28983. El resultado
   práctico coincide; el fundamento, no.
3. **Cabecera**: la vigente la firma el **Área de Técnica Legislativa** y titula «GUÍA RÁPIDA **PARA LA** REDACCIÓN…»,
   donde la anterior decía «GUÍA RÁPIDA: REDACCIÓN…».
4. **Párrafo de cierre nuevo** sobre el Manual de Técnica Legislativa, con el hipervínculo al Manual.

Ninguna regla del verificador cambia de sección ni de contenido por este cambio de edición.

## Qué gobierna frente al Manual

Esta guía reúne las especificaciones del **Manual de Técnica Legislativa, 3.ª ed. 2021** (libro **10098**). El Manual
es buena práctica de forma y no norma vigente; lo vigente y específico es esta guía. En lo que ambos digan, manda la
guía; lo que solo está en el Manual se cita por el Manual.
