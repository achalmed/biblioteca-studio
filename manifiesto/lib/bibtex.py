"""bibtex.py — el `references.bib` de un proyecto a partir de su `fuentes.yml` (2026-09-16).

Objetivo : que ninguna entrada bibliográfica se teclee a mano cuando la obra ya
           está en Calibre. El manifiesto dice QUÉ obra usa el proyecto
           (`calibre_id`); Calibre es la autoridad de sus metadatos; este
           módulo los traduce a BibLaTeX (APA 7 vía biblatex-apa) y deja la
           `clave_bibtex` escrita en el manifiesto, que es el vínculo que las
           fichas (`fuentes/fichas/`) y el texto (`\\textcite{clave}`) usan.
Método   : una entrada por fuente con `calibre_id`. La entrada la escribe
           `core/py-common/biblatex.py`, el generador único del ecosistema
           (decisiones §2.34): aquí solo se decide QUÉ obras van, con qué clave
           (la del manifiesto; si no tiene, la de Zotero; si no, una derivada)
           y dónde. El bloque generado vive entre los marcadores
           `% manifiesto:inicio` / `% manifiesto:fin` del `.bib`: lo escrito a
           mano fuera de ellos se conserva (mismo patrón que `suite:inicio`
           en los README).
Fundamento: normas_apa7.md §1 (correspondencia total), §7 (corporativos),
           §14 (equivalencias del framework); docs/16 §2 (fuentes por
           `calibre_id`); prueba de composición con `\\documentclass{informe}`
           (2026-09-16): @legislation con `shorttitle` cita por número.
Alternativa: exportar desde Zotero con Better BibTeX. Se descarta como paso
           obligatorio: no todas las obras tienen `zotero_key`, y el sync
           Calibre → Zotero es nocturno; Calibre siempre está.
Límite   : no inventa lo que Calibre no tiene (sin año → `date` vacío y aviso);
           un título mal catalogado sale mal catalogado: se corrige en Calibre,
           no aquí (regla 0b).
"""
import re
import unicodedata
from datetime import date
from pathlib import Path

from . import manifiesto as M

bib = M.bib

import biblatex as X  # noqa: E402  core/py-common, en sys.path desde que `manifiesto` cargó `biblioteca`

INICIO = "% manifiesto:inicio"
FIN = "% manifiesto:fin"

_ABREV = {"ley": "ley", "decreto legislativo": "dleg", "decreto ley": "dl", "decreto supremo": "ds", "decreto de urgencia": "du",
          "resolución ministerial": "rm", "resolucion ministerial": "rm", "resolución directoral": "rd",
          "resolucion directoral": "rd", "resolución suprema": "rs", "resolucion suprema": "rs",
          "ordenanza regional": "or", "directiva": "directiva", "oficio": "oficio",
          "texto único ordenado de la ley": "tuoley", "texto unico ordenado de la ley": "tuoley", "convenio": "convenio"}

_VACIAS = {"de", "del", "la", "las", "los", "el", "y", "e", "o", "u", "en", "a", "al", "por", "para", "con",
           "sin", "sobre", "un", "una", "unos", "unas", "que", "su", "sus", "n", "ley", "decreto", "informe",
           "the", "of", "and", "an"}


def _ascii(s):
    return unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode()


def _palabra(titulo):
    """Primera palabra significativa del título, para la clave `apellidoAAAApalabra`."""
    for w in re.findall(r"[A-Za-zÁÉÍÓÚÑáéíóúñ]+", titulo or ""):
        w2 = _ascii(w).lower()
        if len(w2) > 2 and w2 not in _VACIAS:
            return w2
    return "obra"


def _norma(titulo):
    """('ley', '30057') si el título es el de una norma; None si no."""
    m = X.RE_NORMA.match(titulo or "")
    if not m:
        return None
    return _ABREV.get(m.group(1).lower(), _ascii(m.group(1)).lower().replace(" ", "")), m.group(2).rstrip(".")


def clave_para(d, usadas):
    """`apellidoAAAApalabra`; normas `ley30057`; corporativos `inei2026pobreza`. Única en `usadas`."""
    titulo = d.get("titulo") or ""
    anio = (d.get("pubdate") or "")[:4]
    anio = anio if anio.isdigit() and anio not in ("0101", "0000", "1970") else ""
    n = _norma(titulo)
    if n:
        base = f"{n[0]}{_ascii(n[1]).lower().replace('/', '').replace('.', '')}"
    else:
        autores = d.get("autores") or []
        primero = autores[0] if autores else ""
        s = X.sigla(primero)
        if s:
            ap = _ascii(s.split()[0]).lower()          # «GORE Ayacucho» → gore
        elif primero and bib.es_corporativo(primero):
            ap = _palabra(primero)                    # «Congreso de la República» → congreso
        elif primero:
            ap = _ascii(X.autor(primero)[1]).lower().replace(" ", "")
        else:
            ap = "anon"
        base = f"{ap}{anio}{_palabra(titulo)}"
    base = re.sub(r"[^a-z0-9-]", "", base) or "obra"
    k, i = base, 2
    while k in usadas:
        k = f"{base}{i}"; i += 1
    return k


def generar(raiz, bib_path=None, aplicar=False):
    """Escribe el bloque generado del `.bib` y las `clave_bibtex` del manifiesto. Devuelve (texto, resumen)."""
    raiz = Path(raiz).absolute()
    data = M.cargar(raiz)
    proyecto = raiz.parent if raiz.name == "fuentes" else raiz
    bib_path = Path(bib_path) if bib_path else proyecto / "references.bib"
    usadas = {e["clave_bibtex"] for e in data["fuentes"] if e.get("clave_bibtex")}
    entradas, sin_libro, sin_anio, por_id = [], [], [], {}
    for e in data["fuentes"]:
        bid = e.get("calibre_id")
        d = bib.datos(bid) if bid else None
        if not d:
            sin_libro.append(e.get("origen", "?")); continue
        if bid in por_id:                      # dos orígenes, un libro: una sola entrada
            e["clave_bibtex"] = por_id[bid]; continue
        if not e.get("clave_bibtex"):
            # Zotero manda en las claves de cita: la del registro bibliográfico; la derivada, solo si no hay
            de_zotero = ((bib.obra(bid) or {}).get("ecosistema") or {}).get("clave")
            e["clave_bibtex"] = de_zotero if de_zotero and de_zotero not in usadas else clave_para(d, usadas)
            usadas.add(e["clave_bibtex"])
        por_id[bid] = e["clave_bibtex"]
        if not (d.get("pubdate") or "")[:4].isdigit() or (d.get("pubdate") or "")[:4] in ("0101", "0000", "1970"):
            sin_anio.append(e["clave_bibtex"])
        entradas.append(X.entrada(d, e["clave_bibtex"], bib.obra(bid)))
    bloque = (f"{INICIO} — generado por `biblioteca-studio/manifiesto/main.py bib` desde fuentes.yml y Calibre "
              f"({date.today().isoformat()}); no se edita a mano: se corrige en Calibre y se regenera.\n\n"
              + "\n".join(entradas) + f"\n{FIN}\n")
    previo = bib_path.read_text(encoding="utf-8") if bib_path.exists() else ""
    if INICIO in previo and FIN in previo:
        texto = previo[: previo.index(INICIO)] + bloque + previo[previo.index(FIN) + len(FIN) + 1:]
    else:
        texto = (previo.rstrip("\n") + "\n\n" if previo.strip() else "") + bloque
    res = {"entradas": len(entradas), "sin_libro": sin_libro, "sin_anio": sin_anio, "bib": bib_path}
    if aplicar:
        bib_path.write_text(texto, encoding="utf-8")
        M.guardar(raiz, data)
    return texto, res
