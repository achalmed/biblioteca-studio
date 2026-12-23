"""biblioteca_app/servicios/catalogo_epub.py — el catálogo como un libro electrónico (§9.33): lo elegido o lo visible en un
EPUB 3 para llevarlo en el lector, con un índice por colección, autor, tipo o década, y de cada libro su portada, sus datos,
su descripción y su clave para citar. Sin Qt y sin dependencias (`zipfile`); las portadas, achicadas por quien llama."""
from __future__ import annotations

import os
import uuid
import zipfile
from datetime import datetime, timezone
from html import escape
from pathlib import Path

from biblioteca_app.servicios import catalogo as cat

CSS = """body { margin: 5%; line-height: 1.4 } h1, h2 { line-height: 1.2 } .portada { float: left; width: 28%; margin: 0 1em 0.5em 0 }
.dato { margin: 0.15em 0 } .clave { font-family: monospace } .libro { clear: both; page-break-before: always } nav ol { list-style: none }"""
_XHTML = ('<?xml version="1.0" encoding="utf-8"?>\n<!DOCTYPE html>\n<html xmlns="http://www.w3.org/1999/xhtml" '
          'xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="es" lang="es"><head><meta charset="utf-8"/><title>{titulo}</title>'
          '<link rel="stylesheet" type="text/css" href="estilo.css"/></head><body>{cuerpo}</body></html>')


def _ficha(l: dict, con_portada: bool) -> str:
    serie = f"{l['serie']} [{l['serie_indice']:g}]" if l["serie"] and l["serie_indice"] is not None else l["serie"]
    datos = [("", " · ".join(l["autores"])), ("", " · ".join(x for x in (l["editorial"], str(l["año"] or ""), f"{l['paginas']} págs." if l["paginas"] else "") if x)),
             ("Colección: ", serie), ("Etiquetas: ", ", ".join(l["etiquetas"])),
             ("ISBN: ", l["identificadores"].get("isbn", "")), ("DOI: ", l["identificadores"].get("doi", ""))]
    t = f'<section class="libro" id="l{l["id"]}"><h2>{escape(l["titulo"])}</h2>'
    if con_portada:
        t += f'<img class="portada" src="p{l["id"]}.jpg" alt="Portada"/>'
    t += "".join(f'<p class="dato">{r}{escape(v)}</p>' for r, v in datos if v)
    if l["clave"]:
        t += f'<p class="dato clave">{escape(l["clave"])}</p>'
    return t + "".join(f"<p>{escape(p.strip())}</p>" for p in (l["descripcion"] or "").split("\n") if p.strip()) + "</section>"


def grupos(libros: list[dict], agrupar: str) -> list[tuple[str, list[dict]]]:
    """[(título, libros)] en el orden de cada agrupación; sin agrupar, uno solo por título."""
    if not agrupar:
        return [("Los libros", sorted(libros, key=lambda l: cat.natural(l["orden_titulo"])))]
    clave = cat.clave_grupo(agrupar)
    por: dict[str, list] = {}
    for l in sorted(libros, key=lambda l: (clave(l), cat.natural(l["orden_titulo"]))):
        por.setdefault(cat.grupo_de(l, agrupar), []).append(l)
    return list(por.items())


def escribir(libros: list[dict], destino: Path, agrupar: str = "coleccion", titulo: str = "Mi biblioteca", miniatura=None) -> int:
    """Escribe el EPUB (en un temporal que reemplaza al destino al terminar) y devuelve cuántos libros lleva.
    `miniatura(ruta) -> bytes JPEG | None`: la portada, achicada."""
    destino = Path(destino)
    tmp = destino.with_name(destino.name + ".parte")
    ahora = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    piezas, lomo, indice = [], [], []
    try:
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("mimetype", "application/epub+zip", zipfile.ZIP_STORED)       # el primero y sin comprimir: lo pide la norma
            z.writestr("META-INF/container.xml", '<?xml version="1.0"?><container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
                       '<rootfiles><rootfile full-path="EPUB/paquete.opf" media-type="application/oebps-package+xml"/></rootfiles></container>')
            z.writestr("EPUB/estilo.css", CSS)
            for n, (nombre, suyos) in enumerate(grupos(libros, agrupar), 1):
                cuerpo = f"<h1>{escape(nombre)}</h1>"
                for l in suyos:
                    foto = miniatura(l["ruta_portada"]) if miniatura and l["portada"] else None
                    if foto:
                        z.writestr(f"EPUB/p{l['id']}.jpg", foto, zipfile.ZIP_STORED)
                        piezas.append(f'<item id="p{l["id"]}" href="p{l["id"]}.jpg" media-type="image/jpeg"/>')
                    cuerpo += _ficha(l, bool(foto))
                z.writestr(f"EPUB/g{n}.xhtml", _XHTML.format(titulo=escape(nombre), cuerpo=cuerpo))
                piezas.append(f'<item id="g{n}" href="g{n}.xhtml" media-type="application/xhtml+xml"/>')
                lomo.append(f'<itemref idref="g{n}"/>')
                hijos = "".join(f'<li><a href="g{n}.xhtml#l{l["id"]}">{escape(l["titulo"])}</a></li>' for l in suyos)
                indice.append(f'<li><a href="g{n}.xhtml">{escape(nombre)} ({len(suyos)})</a><ol>{hijos}</ol></li>')
            z.writestr("EPUB/indice.xhtml", _XHTML.format(titulo=escape(titulo), cuerpo=f'<h1>{escape(titulo)}</h1><p>{len(libros)} libros · {ahora[:10]}</p>'
                                                          f'<nav epub:type="toc"><ol>{"".join(indice)}</ol></nav>'))
            z.writestr("EPUB/paquete.opf", '<?xml version="1.0" encoding="utf-8"?><package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="id">'
                       f'<metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:identifier id="id">urn:uuid:{uuid.uuid4()}</dc:identifier>'
                       f'<dc:title>{escape(titulo)}</dc:title><dc:language>es</dc:language><meta property="dcterms:modified">{ahora}</meta></metadata>'
                       '<manifest><item id="indice" href="indice.xhtml" media-type="application/xhtml+xml" properties="nav"/>'
                       f'<item id="css" href="estilo.css" media-type="text/css"/>{"".join(piezas)}</manifest>'
                       f'<spine><itemref idref="indice"/>{"".join(lomo)}</spine></package>')
        os.replace(tmp, destino)
    finally:
        tmp.unlink(missing_ok=True)
    return len(libros)
