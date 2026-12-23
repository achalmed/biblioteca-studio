---
tipo: readme
estado: activo
---
# fuentes/tc — sentencias del Tribunal Constitucional

Del expediente de una sentencia a su PDF en la sede del Tribunal (`tc.gob.pe/jurisprudencia`). La usa `main.py traer`
cuando la cita es un expediente; también responde a `main.py localizar tc "STC 0008-2003-AI/TC"`.

- La sede guarda cada resolución en la carpeta del año en que se publicó, no en la del expediente: se prueban el año del
  expediente y los seis siguientes, con la sigla dada y con su par (`PI` y `AI`, `PA` y `AA`…).
- No busca por tema ni por el nombre del caso, y no trae casaciones, resoluciones del Tribunal Fiscal ni laudos: esos
  entran con `main.py traer "<cita>" --emisor "<órgano>" --url <PDF de la sede>` o por una lista de `lib/ingresar.py`.
- Lo que hace con ella `traer` y por qué: `../../docs/decisiones.md` §9.34.
