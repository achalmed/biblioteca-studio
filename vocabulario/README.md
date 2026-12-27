---
tipo: readme
estado: activo
creado: 2026-12-27
---
# vocabulario/ — el vocabulario cerrado que la puerta de escritura exige

El vocabulario cerrado de la biblioteca (`docs/decisiones.md` §2.18; modelo de metadatos §4.4). Es dato, no una
suite: lo lee `lib/vocabulario.py`, que la puerta de escritura llama antes de cada escritura en Calibre.

| archivo | campo de Calibre | regla en la puerta |
|---|---|---|
| `etiquetas.yml` | `tags` | lo que no está se niega; lo obsoleto avisa |
| `unidad_docente.yml` | `#clasificador` | igual |
| `subtipos.yml` | `#sub_tipo` | igual |
| `idiomas.yml` | `languages` | solo las claves ISO 639-2; da la forma de Zotero y de biblatex |
| `editoriales.yml` | `publisher` | lista abierta: solo avisa de una grafía variante |
| `niveles.yml` | `#nivel` (propuesta) | ninguna, hasta que la columna exista |
| `generos.yml` | ninguno: traduce | el rótulo de género de la catalogación va a `#sub_tipo` o a ninguna columna (§2.21) |

## Añadir un término

Una fila en su archivo, con `rotulo`, `faceta`, `estado: vigente`, `fuente` (`unesco` con su `uri`, o `local`) y, en
las etiquetas, `padre`. Después:

```bash
python3 lib/vocabulario.py verificar --biblioteca "$CALIBRE_DB"
```

La clave de una etiqueta vigente va en minúsculas, sin tildes y con guion bajo. Una etiqueta es una materia, un
método, un enfoque o una fuente de datos: nunca un tipo de documento (va en `#item_type` o `#sub_tipo`), un proyecto
ni un estado de proceso.

## Retirar un término

No se borra la fila: pasa a `estado: obsoleta` con su `destino`. La campaña que migra los libros borra la fila al
cerrar, y desde entonces la puerta niega el valor.
