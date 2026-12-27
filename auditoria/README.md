---
tipo: readme
estado: activo
creado: 2026-12-27
---
# auditoria/ — las cifras de los metadatos de la biblioteca, en solo lectura

<!-- suite:inicio -->
**Suite `auditoria`** · objetivo *biblioteca* · estado *activo* · python · interfaz cli

Cuenta en solo lectura los vacíos, las formas fuera de norma, los valores fuera del vocabulario, los duplicados probables y las diferencias entre Calibre y Zotero, y dice si alguna cifra empeoró.

- Escribe en: ninguno · simula por defecto: sí
- Entrada: metadata.db y zotero.sqlite (mode=ro)
- Depende de: lib/vocabulario.py
- Nota: toda cifra es «cuanto menos, mejor»; lo que cuenta lo resuelven las campañas de migraciones/. La línea base versionada (linea-base.json) se rehace al cerrar cada campaña.

Comandos:

```bash
python3 main.py                       # la tabla de cifras
python3 main.py --json                # cifras y ejemplos (calibre_id) en JSON
python3 main.py --guardar             # además deja auditoria.json en el estado de usuario
python3 main.py --linea-base linea-base.json   # sale 1 si alguna cifra empeoró
```

<sub>Bloque generado desde `suite.yml` por `core/suites.py generar` (2026-12-27); no se edita a mano.</sub>
<!-- suite:fin -->

Las cifras de los metadatos de la biblioteca, en solo lectura. Nació del programa de metadatos del 2026-12-27
(`meta/programa/08-mantenimiento/metadatos-biblioteca-2026-12-27.md`, paso M0): la auditoría de ese día se hizo con
guiones sueltos, y sin una medida repetible no se sabe si una campaña mejoró algo ni si la biblioteca volvió a
desordenarse.

## Qué cuenta

| grupo | cifras |
|---|---|
| `calibre.vacio` | sin resumen, identificador, editorial, fecha, páginas, portada, archivo, etiquetas, idioma, tipo, clave de Zotero; libros sin ISBN, artículos sin DOI, normas sin `norma:` |
| `calibre.titulo` | mayúscula en cada palabra, romano en minúscula, edición, tomo o año dentro del título, palabra sin tilde |
| `calibre.autor` | coma literal, un solo token, orden igual al nombre, grupos de variantes |
| `calibre.vocabulario` | valores fuera de `vocabulario/`, obsoletos y por revisar (etiquetas, unidad docente, subtipo, idioma) |
| `calibre.identificador` · `calibre.serie` · `calibre.editorial` | ISBN inválido o de diez dígitos, DOI fuera de forma, `url:` que es un DOI; índices repetidos; grafías variantes |
| `calibre.duplicado` | mismo título y autor, mismo identificador, PDF del mismo tamaño |
| `zotero` | sin idioma, creador o colección; idioma fuera de norma; etiquetas fuera del vocabulario; adjuntos rotos; duplicados |
| `cruce` | lo que difiere entre un libro y su ítem: título, año, editorial, idioma, ISBN, DOI, tipo; lo que está en un solo lado |

Toda cifra es «cuanto menos, mejor». `calibre.libros` y `zotero.items` son el tamaño, no un defecto.

## Uso

```bash
python3 auditoria/main.py                                   # la tabla
python3 auditoria/main.py --json                            # con hasta cinco calibre_id de ejemplo por cifra
python3 auditoria/main.py --linea-base auditoria/linea-base.json   # sale 1 si alguna cifra empeoró
```

`linea-base.json` es la foto versionada con la que se compara; se rehace al cerrar cada campaña
(`python3 auditoria/main.py --json > auditoria/linea-base.json`), nunca para tapar una cifra que empeoró.

## Límites

No abre ningún archivo de libro ni consulta la red. Las palabras sin tilde salen de una lista corta: es una cota
inferior. Los «grupos de variantes» de autor juntan nombres con las mismas palabras; dos grafías del mismo autor
con una inicial de diferencia no caen ahí y se revisan en la campaña de autores.
