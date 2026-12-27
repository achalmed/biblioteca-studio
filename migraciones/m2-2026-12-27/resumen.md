---
tipo: registro
titulo: "Campaña M2 de la migración de metadatos (2026-12-27)"
creado: 2026-12-27
---
# M2 — 2026-12-27

- 1046 libros pasan su género de #clasificador a #sub_tipo y 1289 lo vacían porque el tipo o la serie ya lo dicen; 208 etiquetas de tipo pasan a #sub_tipo y se quitan 545 en total; #sub_tipo queda con 16 valores (tenía 84) y #clasificador con 19 (tenía 34). A mano: 45 valores de #clasificador que el tipo contradice y 92 etiquetas de tipo en libros que ya tienen otro subtipo
- valores: 4024
- enumeraciones: sub_tipo, clasificador
- columnas que se retiran: —
- ensayo sobre copia: verificación sin errores; deshacer probado (la copia volvió byte a byte)
- aplicada en la base real el 2026-12-27: verificación sin errores
- respaldo y deshacer: `$RESPALDOS_DIR/biblioteca/migraciones/M2_2026-12-27/`
