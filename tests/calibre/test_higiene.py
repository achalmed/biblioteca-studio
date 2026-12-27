"""tests/calibre/test_higiene.py — las reglas de M1 (`migraciones/higiene.py`) y el plan de Zotero, que es puro.

Ninguna base real: el vocabulario es uno de juguete (`VOCABULARIO_DIR`) y los ítems, un diccionario."""
import importlib.util
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]


def _modulo(nombre, ruta):
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    m = importlib.util.module_from_spec(spec)
    sys.modules[nombre] = m
    spec.loader.exec_module(m)
    return m


@pytest.fixture
def reglas(tmp_path, monkeypatch):
    (tmp_path / "etiquetas.yml").write_text(
        'esquema: 1\netiquetas:\n  economia: {rotulo: "Economía", estado: vigente}\n'
        '  "Derecho civil": {rotulo: "Derecho civil", estado: obsoleta, destino: derecho_civil}\n'
        '  derecho_civil: {rotulo: "Derecho civil", estado: vigente}\n'
        '  informe_tecnico: {rotulo: "Informe técnico", estado: obsoleta, destino: "#sub_tipo:informe_tecnico"}\n', encoding="utf-8")
    (tmp_path / "editoriales.yml").write_text('esquema: 1\neditoriales:\n  "Alianza Editorial": {variantes: ["Alianza"]}\n', encoding="utf-8")
    (tmp_path / "idiomas.yml").write_text(
        'esquema: 1\nidiomas:\n  spa: {rotulo: "español", iso639_1: es, variantes: [SPA, Spanish]}\n', encoding="utf-8")
    for n in ("unidad_docente", "subtipos", "niveles", "generos"):
        (tmp_path / f"{n}.yml").write_text(f"esquema: 1\n{n}: {{}}\n", encoding="utf-8")
    monkeypatch.setenv("VOCABULARIO_DIR", str(tmp_path))
    sys.path.insert(0, str(REPO / "lib"))
    import vocabulario
    vocabulario.cargar(fresco=True)
    yield _modulo("higiene", REPO / "migraciones" / "higiene.py")
    vocabulario.cargar(fresco=True)


def test_isbn13_convierte_el_valido_y_no_adivina_el_invalido(reglas):
    assert reglas.isbn13("84-206-8186-5") == "9788420681863"
    assert reglas.isbn13("978-84-206-8186-3") == "9788420681863"
    assert reglas.isbn13("84-206-8186-0") is None        # dígito de control equivocado
    assert reglas.isbn13("080442957X") == "9780804429573"


def test_doi_pierde_solo_el_prefijo(reglas):
    assert reglas.doi_limpio("https://doi.org/10.1257/AER.20181234") == "10.1257/AER.20181234"
    assert reglas.doi_limpio("10.1000/x") == "10.1000/x"


def test_las_etiquetas_que_van_a_una_columna_no_son_de_m1(reglas):
    assert reglas.etiquetas() == {"Derecho civil": "derecho_civil"}


def test_plan_de_zotero_es_puro_y_no_toca_lo_que_ya_esta_bien(reglas):
    zh = _modulo("zotero_higiene", REPO / "migraciones" / "zotero_higiene.py")
    items = {
        1: {"key": "AAAAAAAA", "campos": {"publisher": "Alianza", "ISBN": "84-206-8186-5", "language": "SPA"},
            "etiquetas": ["Derecho civil", "economia", "⭐⭐"]},
        2: {"key": "BBBBBBBB", "campos": {"publisher": "Alianza Editorial", "ISBN": "9788420681863", "language": "es-PE"},
            "etiquetas": ["economia"]},
        3: {"key": "CCCCCCCC", "campos": {"ISBN": "84-206-8186-0", "language": "Klingon", "institution": "Alianza"}, "etiquetas": []},
        4: {"key": "DDDDDDDD", "campos": {"ISBN": "8420681865 9788420681863"}, "etiquetas": ["informe_tecnico"]},
    }
    p = zh.plan(items)
    por_clave = {c["key"]: c for c in p["cambios"]}
    assert set(por_clave) == {"AAAAAAAA", "CCCCCCCC"}
    a = por_clave["AAAAAAAA"]
    assert a["campos"] == {"publisher": ["Alianza", "Alianza Editorial"], "ISBN": ["84-206-8186-5", "9788420681863"], "language": ["SPA", "es"]}
    assert a["etiquetas"] == [["Derecho civil", "economia", "⭐⭐"], ["derecho_civil", "economia", "⭐⭐"]]
    assert por_clave["CCCCCCCC"]["campos"] == {"institution": ["Alianza", "Alianza Editorial"]}
    assert {(r["key"], r["campo"]) for r in p["revisar"]} == {("CCCCCCCC", "ISBN"), ("CCCCCCCC", "language")}


def test_el_lado_de_zotero_de_m2_quita_solo_lo_que_calibre_quita(reglas):
    """`zotero_m2.plan` es puro: al ítem enlazado le quita las etiquetas que M2 quita a su libro, y ninguna más."""
    zm = _modulo("zotero_m2", REPO / "migraciones" / "zotero_m2.py")
    items = {
        1: {"key": "AAAAAAAA", "campos": {}, "etiquetas": ["documento_oficial", "economia", "⭐⭐"]},
        2: {"key": "BBBBBBBB", "campos": {}, "etiquetas": ["documento_oficial"]},      # su libro no pierde nada: se queda
        3: {"key": "CCCCCCCC", "campos": {}, "etiquetas": ["economia"]},               # ya no la tiene: sin cambio
    }
    p = zm.plan(items, {"AAAAAAAA": ["documento_oficial"], "CCCCCCCC": ["tesis"], "ZZZZZZZZ": ["organigrama"]})
    assert [(c["key"], c["etiquetas"]) for c in p["cambios"]] == [("AAAAAAAA", [["documento_oficial", "economia", "⭐⭐"], ["economia", "⭐⭐"]])]
    assert [r["key"] for r in p["revisar"]] == ["ZZZZZZZZ"]


def test_m3_no_toma_la_fecha_vacia_de_calibre_ni_la_ley_que_cita_una_sentencia():
    """M3 solo rellena con lo que una fuente local dice de verdad (§2.24)."""
    spec = importlib.util.spec_from_file_location("m3", Path(__file__).resolve().parents[2] / "migraciones" / "pasos" / "m3.py")
    m3 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m3)
    assert m3._fecha_zotero("0101-01-01 0101-01-01") is None
    assert m3._fecha_zotero("2019-05-00 May 2019") == "2019-05-01T00:00:00+00:00"
    assert m3.ES_NORMA.match("Ley N.° 29973, Ley General de la Persona con Discapacidad")
    assert not m3.ES_NORMA.match("Sentencia del Tribunal Constitucional. Expediente N.° 0001-2005, Ley N.° 27181")
    assert not m3.ES_NORMA.match("Proyecto de Ley 12256/2025-PE, Ley de equilibrio financiero")
    assert m3.ISBN_TEXTO.findall("ISBN: 978-607-15-0308-4") and not m3.ISBN_TEXTO.findall("9786071503084 sin rótulo")
