"""tests/fuentes/test_mesa_de_trabajo.py — la mesa de trabajo de un escrito (`lib/consulta.py fuentes`, decisiones §9.24).

Lo que declara el `fuentes/fuentes.yml` de un escrito, resuelto contra el índice, para que Ñawinchay lo abra como un
estante y LaTeX Studio lo muestre junto al documento: en el orden del manifiesto, con el porqué (`uso`), el archivo que
abre un lector y las dos claves (la que compila el escrito y la de Better BibTeX). Todo en un escrito de juguete bajo
`tmp_path`, con un índice de juguete: ninguna base real se abre, ni para leer.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]


def _cargar(nombre, ruta):
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    m = importlib.util.module_from_spec(spec)
    sys.modules[nombre] = m
    spec.loader.exec_module(m)
    return m


@pytest.fixture()
def mesa(tmp_path, monkeypatch):
    """Un escrito con cuatro fuentes declaradas (una con archivo, una sin formato, una que ya no está en la biblioteca y
    una sin `calibre_id`), dos fichas del primer libro y su ficha de fuente."""
    biblioteca = tmp_path / "biblioteca"
    carpeta = "Quispe, Ana/Economia de las ciudades pequenas (1)"
    (biblioteca / carpeta).mkdir(parents=True)
    (biblioteca / carpeta / "Economia.pdf").write_bytes(b"%PDF-1.4\n")
    (biblioteca / carpeta / "cover.jpg").write_bytes(b"\xff\xd8\xff")

    d = tmp_path / "escritura" / "reports" / "2026-12-01-muestra"
    (d / "fuentes" / "fichas").mkdir(parents=True)
    (d / "proyecto.yaml").write_text("titulo: Informe de muestra\ntipo: informe\n", encoding="utf-8")
    (d / "fuentes" / "fuentes.yml").write_text(
        "proyecto: 2026-12-01-muestra\nfuentes:\n"
        "- calibre_id: 1\n  clave_bibtex: quispe2021ciudades\n  titulo: Economía de las ciudades pequeñas\n"
        "  uso: 'base de la comparación'\n  nota: edición cotejada\n"
        "- calibre_id: 2\n  clave_bibtex: minam2019agua\n  titulo: Informe del agua\n  uso: ''\n"
        "- calibre_id: 99\n  clave_bibtex: retirado2020algo\n  titulo: Obra que ya no está en la biblioteca\n  uso: 'por revisar'\n"
        "- origen: entrada/suelto.pdf\n  calibre_id: ''\n  titulo: Documento sin catalogar\n  uso: 'pendiente del paso 02'\n",
        encoding="utf-8")
    for n, pagina in (("quispe2021ciudades-p012-textual-escala.md", 12), ("quispe2021ciudades-p014-parafrasis-credito.md", 14)):
        (d / "fuentes" / "fichas" / n).write_text(
            f"---\ntipo: ficha_textual\ncalibre_id: 1\nclave_bibtex: quispe2021ciudades\npagina: {pagina}\n---\n\n## Cita exacta\n“algo”\n",
            encoding="utf-8")
    (d / "fuentes" / "fichas" / "quispe2021ciudades-fuente.md").write_text(
        "---\ntipo: ficha_fuente\ncalibre_id: 1\nclave_bibtex: quispe2021ciudades\n---\n\n- [p012](quispe2021ciudades-p012-textual-escala.md)\n",
        encoding="utf-8")

    monkeypatch.setenv("WRITING_DIR", str(tmp_path / "escritura"))
    consulta = _cargar("t_consulta_mesa", REPO / "lib" / "consulta.py")
    indice = {"biblioteca": str(biblioteca), "libros": {
        "1": {"titulo": "Economía de las ciudades pequeñas (edición de 2021)", "autores": ["Quispe, Ana"],
              "clave": "quispeEconomiaCiudadesPequenas2021", "carpeta": carpeta,
              "formatos": [f"{carpeta}/Economia.epub", f"{carpeta}/Economia.pdf"], "fichas": []},
        "2": {"titulo": "Informe del agua", "autores": ["MINAM"], "clave": "minamInformeAgua2019",
              "carpeta": "MINAM/Informe del agua (2)", "formatos": [], "fichas": []}}}
    monkeypatch.setattr(consulta, "_indice", lambda: indice)
    monkeypatch.setattr(consulta, "_env", lambda: type("E", (), {"CALIBRE_DB": str(tmp_path / "no-existe.db")})())
    return d, consulta


def test_la_mesa_sale_en_el_orden_del_manifiesto_con_su_porque(mesa):
    """El orden es el del `fuentes.yml` (no alfabético): es la mesa que armó quien escribe, y el `uso` dice por qué."""
    d, consulta = mesa
    m = consulta.fuentes(d)
    assert [o["orden"] for o in m] == [1, 2, 3, 4]
    assert [o["calibre_id"] for o in m] == [1, 2, 99, None]
    assert m[0]["uso"] == "base de la comparación" and m[0]["nota"] == "edición cotejada"
    assert m[3]["uso"] == "pendiente del paso 02"


def test_el_archivo_y_la_portada_salen_del_indice_y_el_pdf_va_primero(mesa):
    """Un lector abre el archivo sin preguntar a Calibre: la ruta la da el índice, y entre los formatos manda el PDF
    (la ficha cita por su página impresa)."""
    d, consulta = mesa
    m = consulta.fuentes(d)
    assert m[0]["archivo"].endswith("/Economia.pdf") and Path(m[0]["archivo"]).is_file()
    assert m[0]["portada"].endswith("/cover.jpg")
    assert m[0]["titulo"] == "Economía de las ciudades pequeñas (edición de 2021)", "el título lo da la biblioteca, no el manifiesto"
    assert m[0]["autores"] == ["Quispe, Ana"]


def test_dos_claves_y_la_discrepancia_se_ve(mesa):
    """`clave` es la que compila este escrito (su `.bib`) y va en `insertar`; `clave_zotero` es la que manda por norma
    (§1.6). Hoy no coinciden (pendiente del 2026-10-06): la mesa lo dice en vez de romper la cita."""
    d, consulta = mesa
    o = consulta.fuentes(d)[0]
    assert o["clave"] == "quispe2021ciudades" and o["clave_zotero"] == "quispeEconomiaCiudadesPequenas2021"
    assert o["discrepa_clave"] is True
    assert o["insertar"] == "\\parencite{quispe2021ciudades}"


def test_lo_que_falta_se_dice_y_no_se_inventa(mesa):
    """Declarado y sin libro en el índice: `falta`. En la biblioteca pero sin formato: está, sin archivo. Sin
    `calibre_id`: ni id ni archivo (es del paso 02 del Método Documental, no de la cita)."""
    d, consulta = mesa
    _uno, dos, tres, cuatro = consulta.fuentes(d)
    assert dos["falta"] is False and dos["archivo"] == "" and dos["titulo"] == "Informe del agua"
    assert tres["falta"] is True and tres["archivo"] == "" and tres["titulo"] == "Obra que ya no está en la biblioteca"
    assert cuatro["falta"] is True and cuatro["calibre_id"] is None and cuatro["titulo"] == "Documento sin catalogar"


def test_cuenta_las_fichas_del_escrito_sin_la_ficha_de_fuente(mesa):
    """«Lo que queda por fichar» de la mesa: las fichas derivadas de cada libro en este escrito; la ficha de fuente es
    su índice, no una ficha más."""
    d, consulta = mesa
    m = consulta.fuentes(d)
    assert [o["fichas"] for o in m] == [2, 0, 0, 0]


def test_un_escrito_sin_manifiesto_da_una_mesa_vacia(mesa, tmp_path):
    """Sin `fuentes.yml` no hay mesa (y no es un error): el escrito todavía no declaró nada."""
    _d, consulta = mesa
    otro = tmp_path / "escritura" / "reports" / "2026-12-01-sin-fuentes"
    (otro / "fuentes").mkdir(parents=True)
    (otro / "proyecto.yaml").write_text("titulo: Sin fuentes\n", encoding="utf-8")
    assert consulta.fuentes(otro) == []


def test_los_escritos_publican_su_tipo(mesa):
    """Lo que necesita quien agrupa una columna por tipo (§9.26): el tipo lo declara el `proyecto.yaml` del escrito, y
    `escritos` lo publica, para que nadie lo deduzca cortando el prefijo de la carpeta."""
    d, consulta = mesa
    todos = consulta.escritos()
    suyo = next(e for e in todos if e["proyecto"].endswith(d.name))
    assert suyo["tipo"] == "informe", "el que declara su proyecto.yaml"
    assert consulta.TIPO_DE_FAMILIA["monographs"] == "monografia"


def test_la_mesa_no_escribe_nada_en_el_escrito(mesa):
    """`fuentes` SOLO LEE: ni toca el manifiesto ni crea nada (la única que escribe en el proyecto es `citar`)."""
    d, consulta = mesa
    antes = {p: p.stat().st_mtime_ns for p in sorted(d.rglob("*")) if p.is_file()}
    consulta.fuentes(d)
    despues = {p: p.stat().st_mtime_ns for p in sorted(d.rglob("*")) if p.is_file()}
    assert antes == despues


# --- lo que está en el Taller de Qillqa (`taller`, 2026-12-21) ----------------------------------------------------------
def test_el_taller_da_cada_trabajo_con_su_mesa(mesa, tmp_path, monkeypatch):
    """La lista que deja Yachay en `YACHAY_DIR/taller.json`: un escrito sale con su carpeta (su mesa es la de `fuentes`)
    y un proyecto de ley, con sus obras resueltas por el mismo resolvedor; una clave de Zotero se lleva a su libro por
    el índice y una repetida no sale dos veces."""
    import json
    _d, consulta = mesa
    monkeypatch.setenv("YACHAY_DIR", str(tmp_path / "yachay"))
    assert consulta.taller() == {}                                  # sin la lista todavía: nada, sin error
    (tmp_path / "yachay").mkdir()
    consulta._indice()["libros"]["2"]["zotero_key"] = "ABCD1234"
    (tmp_path / "yachay" / "taller.json").write_text(json.dumps({"formato": 1, "generado": "2026-12-21T19:00:00-0500",
        "tipos": [{"tipo": "informe", "nombre": "Informe", "n": 1}, {"tipo": "proyecto_de_ley", "nombre": "Proyecto de ley", "n": 1}],
        "trabajos": [
            {"clase": "ley", "tipo": "proyecto_de_ley", "tipo_nombre": "Proyecto de ley", "ref": "7", "titulo": "Ley de ejemplo",
             "obras": [{"calibre_id": 1}, {"zotero_key": "ABCD1234"}, {"calibre_id": 1}, {"zotero_key": "NOESTA"}]},
            {"clase": "escrito", "tipo": "informe", "tipo_nombre": "Informe", "ref": "2026-12-01-muestra",
             "titulo": "Informe de muestra", "proyecto": "reports/2026-12-01-muestra"}]}), encoding="utf-8")
    t = consulta.taller()
    ley, escrito = t["trabajos"]
    assert [f["calibre_id"] for f in ley["fuentes"]] == [1, 2, None]
    assert ley["fuentes"][2]["falta"] and ley["fuentes"][2]["titulo"] == "zotero:NOESTA"
    assert escrito["carpeta"] == str(tmp_path / "escritura" / "reports" / "2026-12-01-muestra")
    assert [x["calibre_id"] for x in consulta.fuentes(escrito["carpeta"])] == [1, 2, 99, None]
    assert t["tipos"][0]["nombre"] == "Informe"
