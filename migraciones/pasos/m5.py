"""migraciones/pasos/m5.py — M5, la parte mecánica: los títulos (`docs/decisiones.md` §2.28).

Aplica `migraciones/titulos.normalizar` a cada título: numerales romanos a mayúscula, la tilde de una lista cerrada de
palabras (en libros en español) y el punto final. **Mueve carpetas**: Calibre nombra la carpeta del libro con su título
y la renombra al cambiarlo; el adjunto enlazado de Zotero lo repara el sincronizador («reparar ruta»). Por eso el
deshacer de este paso no es restaurar `metadata.db`: es aplicar `plan-inverso.json`, que devuelve cada título por la
API y con él su carpeta. El lado de Zotero (`zotero_m5.py`) se aplica con el mismo plan, antes o después."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import titulos  # noqa: E402

MUEVE_CARPETAS = True


def cambios(c) -> dict[int, tuple[str, str]]:
    """{libro: (antes, después)} de la base dada (solo lectura)."""
    idioma = dict(c.execute("select l.book, g.lang_code from books_languages_link l join languages g on g.id = l.lang_code"))
    return {b: (t, n) for b, t in c.execute("select id, title from books order by id")
            if (n := titulos.normalizar(t, idioma.get(b, "spa") == "spa")) != t}


def plan(c):
    cam = cambios(c)
    propuesta = [("libro", "antes", "después")] + [(b, a, d) for b, (a, d) in cam.items()]
    inverso = {"_": "plan inverso de M5: devuelve cada título (y su carpeta) por la API", "campos": {"title": {str(b): a for b, (a, _) in cam.items()}}}
    registro = Path(__file__).resolve().parents[1] / "m5-plan-inverso.json"
    if cam:
        registro.write_text(json.dumps(inverso, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return ({"campos": {"title": {str(b): d for b, (_, d) in cam.items()}}},
            f"{len(cam)} títulos: numerales romanos a mayúscula, tildes de la lista cerrada y punto final; cada uno mueve la carpeta de su libro",
            propuesta)
