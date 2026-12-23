"""biblioteca_app/servicios/bibliografia.py — la bibliografía de unos libros en los formatos que leen los demás programas,
sin Qt y sin tocar ninguna base (§9.32): BibTeX, RIS, CSL-JSON, CSV y las referencias APA 7. Cómo se parte un
autor, qué es una institución y la forma APA son de `core/py-common/biblioteca.py`: aquí no se repiten.

Zotero manda en metadatos y citas (N 9.6): la clave es la de Better BibTeX y no se inventa ninguna. En BibTeX, un libro
sin clave no se puede citar y queda fuera: `exportar` lo dice en `sin_clave`. Esto es una copia para compartir o para otro
programa; el `references.bib` de un escrito sigue saliendo de Zotero y de su marco.
"""
from __future__ import annotations

import csv
import io
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, os.environ.get("PY_COMMON") or str(Path(os.environ.get("CORE_DIR") or Path(__file__).resolve().parents[4] / "core") / "py-common"))
import biblioteca as bib  # noqa: E402

FORMATOS = (("bibtex", "BibTeX", "bib"), ("ris", "RIS (Zotero, Mendeley, EndNote)", "ris"), ("csl", "CSL-JSON (Pandoc, Quarto)", "json"),
            ("csv", "Tabla CSV (Excel, Calc)", "csv"), ("apa", "Referencias APA 7 (Markdown)", "md"),
            ("epub", "Catálogo ilustrado (EPUB)", "epub"))        # lo arma `catalogo_epub`, no `exportar`
# el código RIS de `bib.RIS_TY` (la correspondencia única del ecosistema) en BibTeX y en CSL; lo que falta, misc y document
TIPOS = {"BOOK": ("book", "book"), "CHAP": ("incollection", "chapter"), "JOUR": ("article", "article-journal"),
         "MGZN": ("article", "article-magazine"), "NEWS": ("article", "article-newspaper"), "THES": ("phdthesis", "thesis"),
         "RPRT": ("techreport", "report"), "CPAPER": ("inproceedings", "paper-conference"), "STAT": ("misc", "legislation"),
         "BILL": ("misc", "bill"), "CASE": ("misc", "legal_case"), "ELEC": ("misc", "webpage"), "BLOG": ("misc", "post-weblog"),
         "DATA": ("misc", "dataset"), "MANSCPT": ("unpublished", "manuscript")}
_RIS = {re.sub(r"[^a-z]", "", k.lower()): v for k, v in bib.RIS_TY.items()}
_LATEX = {"\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#", "_": r"\_", "{": r"\{", "}": r"\}",
          "~": r"\textasciitilde{}", "^": r"\textasciicircum{}"}


def _tipo(l: dict) -> tuple[str, str, str]:
    """(RIS, BibTeX, CSL) del tipo del catálogo; sin tipo, libro (como la ingesta)."""
    ris = _RIS.get(re.sub(r"[^a-z]", "", (l.get("tipo") or "Book").lower()), "GEN")
    return (ris, *TIPOS.get(ris, ("misc", "document")))


def _autor_tex(autor: str) -> str:
    """«Quispe, Rosa»; una institución va entre llaves, para que Biber no la parta en nombre y apellido."""
    p = bib.partir_autor(autor)
    return "{" + _tex(autor) + "}" if p is None else _tex(f"{p[0]}, {p[1]}")


def _tex(texto) -> str:
    return "".join(_LATEX.get(c, c) for c in str(texto or ""))


def bibtex(l: dict) -> str:
    campos = [("title", "{" + _tex(l["titulo"]) + "}"), ("author", " and ".join(map(_autor_tex, l["autores"]))),
              ("year", str(l["año"] or "")), ({"techreport": "institution", "phdthesis": "school"}.get(_tipo(l)[1], "publisher"), _tex(l["editorial"])), ("series", _tex(l["serie"])),
              ("isbn", l["identificadores"].get("isbn", "")), ("doi", l["identificadores"].get("doi", "")),
              ("keywords", ", ".join(_tex(e) for e in l["etiquetas"]))]
    cuerpo = "".join(f"  {k} = {{{v}}},\n" for k, v in campos if v and v != "{}")
    return f"% calibre_id: {l['id']}\n@{_tipo(l)[1]}{{{l['clave']},\n{cuerpo}}}\n"


def ris(l: dict) -> str:
    lineas = [("TY", _tipo(l)[0]), ("ID", l["clave"]), ("TI", l["titulo"])]
    lineas += [("AU", bib.autor_ris(a)) for a in l["autores"]]
    lineas += [("PY", l["año"]), ("PB", l["editorial"]), ("T3", l["serie"]), ("SN", l["identificadores"].get("isbn")),
               ("DO", l["identificadores"].get("doi"))]
    lineas += [("KW", e) for e in l["etiquetas"]] + [("AB", " ".join((l["descripcion"] or "").split()))]
    return "".join(f"{k}  - {v}\n" for k, v in lineas if v) + "ER  - \n"


def csl(l: dict) -> dict:
    d = {"id": l["clave"] or f"calibre-{l['id']}", "type": _tipo(l)[2], "title": l["titulo"],
         "author": [{"family": p[0], "given": p[1]} if (p := bib.partir_autor(a)) else {"literal": a} for a in l["autores"]],
         "issued": {"date-parts": [[l["año"]]]} if l["año"] else None, "publisher": l["editorial"], "collection-title": l["serie"],
         "ISBN": l["identificadores"].get("isbn"), "DOI": l["identificadores"].get("doi"), "abstract": l["descripcion"]}
    return {k: v for k, v in d.items() if v}


def apa(l: dict) -> str:
    """La referencia APA 7 de `biblioteca.apa` (la única del ecosistema), con el DOI si el libro lo tiene."""
    doi = l["identificadores"].get("doi")
    return bib.apa({"pubdate": str(l["año"] or ""), "autores": l["autores"], "titulo": l["titulo"], "editorial": l["editorial"]}) + (
        f" https://doi.org/{doi}" if doi else "")


def tabla(libros: list[dict]) -> str:
    salida = io.StringIO()
    w = csv.writer(salida, lineterminator="\n")
    w.writerow(["calibre_id", "titulo", "autores", "año", "editorial", "serie", "numero", "tipo", "idiomas", "etiquetas", "isbn", "doi",
                "paginas", "clave", "zotero_key", "añadido", "leido_%", "formatos"])
    for l in libros:
        w.writerow([l["id"], l["titulo"], "; ".join(l["autores"]), l["año"] or "", l["editorial"], l["serie"],
                    f"{l['serie_indice']:g}" if l["serie_indice"] is not None else "", l["tipo"], ", ".join(l["idiomas"]), "; ".join(l["etiquetas"]),
                    l["identificadores"].get("isbn", ""), l["identificadores"].get("doi", ""), l["paginas"] or "", l["clave"], l["zotero_key"],
                    l["añadido"], round(l["ko_progreso"] * 100) if l["ko_progreso"] is not None else "", ", ".join(f["formato"] for f in l["formatos"])])
    return salida.getvalue()


def exportar(libros: list[dict], formato: str) -> dict:
    """{texto, n, sin_clave: [títulos]}: la bibliografía de esos libros. `sin_clave`: los que BibTeX deja fuera."""
    sin = [l["titulo"] for l in libros if not l["clave"]] if formato == "bibtex" else []
    if formato == "bibtex":
        libros = [l for l in libros if l["clave"]]
        texto = "\n".join(map(bibtex, libros))
    elif formato == "ris":
        texto = "\n".join(map(ris, libros))
    elif formato == "csl":
        texto = json.dumps([csl(l) for l in libros], ensure_ascii=False, indent=2) + "\n"
    elif formato == "csv":
        texto = tabla(libros)
    elif formato == "apa":
        texto = "".join(r + "\n\n" for r in sorted(map(apa, libros), key=str.casefold))
    else:
        raise ValueError(f"formato de bibliografía desconocido: {formato}")
    return {"texto": texto, "n": len(libros), "sin_clave": sin}
