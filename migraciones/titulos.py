"""migraciones/titulos.py — las reglas mecánicas de M5 sobre un título (`docs/decisiones.md` §2.28). Puras: las usan
`pasos/m5.py` (Calibre) y `zotero_m5.py` (Zotero) para que los dos lados queden con el mismo título.

Solo lo que no pide juicio: el numeral romano en minúscula pasa a mayúscula, la palabra de una lista cerrada recibe su
tilde (en títulos en español) y el punto final se quita. Las mayúsculas de los títulos en inglés, la edición, el tomo y
el año dentro del título piden leer cada caso y no están aquí."""
import re

ROMANO = re.compile(r"\b(ii|iii|iv|vi|vii|viii|ix|xi|xii|xiii|xiv|xv)\b")
TILDES = {"economia": "economía", "introduccion": "introducción", "analisis": "análisis", "teoria": "teoría",
          "estadistica": "estadística", "estadisticas": "estadísticas", "metodologia": "metodología",
          "econometria": "econometría", "administracion": "administración", "gestion": "gestión", "publica": "pública",
          "investigacion": "investigación", "evaluacion": "evaluación", "educacion": "educación",
          "microeconomia": "microeconomía", "macroeconomia": "macroeconomía", "ecuacion": "ecuación", "funcion": "función",
          "optimizacion": "optimización", "practica": "práctica", "filosofia": "filosofía", "sociologia": "sociología",
          "constitucion": "constitución", "informacion": "información", "tributacion": "tributación",
          "inversion": "inversión", "produccion": "producción", "poblacion": "población", "ejecucion": "ejecución",
          "resolucion": "resolución", "organizacion": "organización", "seleccion": "selección"}
_PALABRA = re.compile(r"\b(" + "|".join(TILDES) + r")\b", re.I)


def _con_tilde(m):
    p = m.group(0)
    nueva = TILDES[p.lower()]
    return nueva.capitalize() if p[0].isupper() and not p.isupper() else nueva.upper() if p.isupper() else nueva


def normalizar(titulo: str, espanol: bool = True) -> str:
    """El título con las tres reglas aplicadas; el mismo si no hay nada que cambiar."""
    t = ROMANO.sub(lambda m: m.group(0).upper(), titulo or "")
    t = re.sub(r"\bi(?=,? (II|III)\b)", "I", t)          # «i ii y iii»: el uno solo se reconoce junto a otro numeral
    if espanol:
        t = _PALABRA.sub(_con_tilde, t)
    if t.endswith(".") and not t.endswith("..") and not re.search(r"\b(N|n|art|vol|ed|etc|[A-Z])\.$", t):
        t = t[:-1].rstrip()
    return t
