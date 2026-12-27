"""migraciones/pasos/m2b.py — M2B: segunda pasada de M2 con la decisión del autor sobre `documento_oficial` (§2.23).

Es el mismo plan de `m2.py`, que ya lleva la regla nueva: la etiqueta `documento_oficial` sale también del libro que
tiene otro subtipo. Tiene nombre propio solo para que su registro no pise el de la campaña M2 ya aplicada."""
import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location("m2", Path(__file__).with_name("m2.py"))
_m2 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_m2)

MUEVE_CARPETAS = False
plan = _m2.plan
