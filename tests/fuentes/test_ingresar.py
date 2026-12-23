"""tests/fuentes/test_ingresar.py — ingresar obras por su DOI o ISBN (decisiones §9.10): la clave de Better BibTeX, el cotejo
con lo que ya existe y el plan. Sin bases reales: lo existente y el esquema de Zotero son de juguete; `aplicar` se ensaya
sobre copias de las bases (decisiones §9.10), no aquí.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def ing():
    spec = importlib.util.spec_from_file_location("t_ingresar", REPO / "lib" / "ingresar.py")
    m = importlib.util.module_from_spec(spec)
    sys.modules["t_ingresar"] = m
    spec.loader.exec_module(m)
    return m


ESQUEMA = {"validos": {"journalArticle": {"title", "publicationTitle", "volume", "issue", "pages", "date", "DOI", "url", "language",
                                          "citationKey", "accessDate", "libraryCatalog", "extra", "ISSN"},
                       "book": {"title", "publisher", "place", "date", "ISBN", "edition", "url", "language", "citationKey",
                                "accessDate", "libraryCatalog", "extra"},
                       "report": {"title", "institution", "date", "url", "language", "citationKey", "extra", "accessDate", "libraryCatalog"},
                       "document": {"title", "publisher", "date", "url", "language", "citationKey", "extra", "accessDate", "libraryCatalog"}},
           "base": {("report", "publisher"): "institution"},
           "roles": {"journalArticle": {"author", "editor"}, "book": {"author", "editor"}, "report": {"author"}, "document": {"author"}}}

ROEDIGER = {"ref": "Roediger y Karpicke (2006)", "incluir": True, "tipo_zotero": "journalArticle",
            "autores": [{"apellido": "Roediger", "nombre": "Henry L., III"}, {"apellido": "Karpicke", "nombre": "Jeffrey D."}],
            "anio": 2006, "titulo": "Test-enhanced learning: Taking memory tests improves long-term retention",
            "revista": "Psychological Science", "volumen": "17", "numero": "3", "paginas": "249-255",
            "doi": "10.1111/j.1467-9280.2006.01693.x", "doi_cotejado": True, "idioma": "en", "pdf_oa": None,
            "materias": ["aprendizaje"]}
LUMLEY = {"ref": "Lumley (2010)", "tipo_zotero": "book", "autores": [{"apellido": "Lumley", "nombre": "Thomas"}], "anio": 2010,
          "titulo": "Complex surveys: A guide to analysis using R", "editorial": "Wiley", "isbn": "9780470284308",
          "doi": "10.1002/9780470580066", "idioma": "en", "pdf_oa": None}
ICMJE = {"ref": "ICMJE (2025)", "tipo_zotero": "report", "autores": [{"corporativo": "International Committee of Medical Journal Editors"}],
         "anio": 2025, "titulo": "Recommendations for the conduct, reporting, editing, and publication of scholarly work in medical journals",
         "editorial": "ICMJE", "url": "https://www.icmje.org/recommendations/", "idioma": "en",
         "pdf_oa": {"url": "https://www.icmje.org/icmje-recommendations.pdf", "sede": "ICMJE"}}


def test_la_clave_sigue_la_formula_del_ecosistema(ing):
    assert ing.clave_bbt(ROEDIGER["autores"], ROEDIGER["titulo"], 2006) == "roedigerTestenhancedLearningTaking2006"
    assert ing.clave_bbt(LUMLEY["autores"], LUMLEY["titulo"], 2010) == "lumleyComplexSurveysGuide2010"
    assert ing.clave_bbt(ICMJE["autores"], ICMJE["titulo"], 2025) == "internationalcommitteeofmedicaljournaleditorsRecommendationsConductReporting2025"
    # las de Zotero (contrastadas): «y», «de», «la» se saltan; «N.°» da «Ndeg»; la grafía de la institución, sin espacios
    assert ing.clave_bbt([{"apellido": "Ruiz"}], "Historia y Filosofía de las Matemáticas", 2017) == "ruizHistoriaFilosofiaMatematicas2017"
    assert ing.clave_bbt([{"corporativo": "Congreso de la República"}], "Ley N.° 31170. Algo", 2021) == "congresodelarepublicaLeyNdeg311702021"
    assert ing.unica("a2020", {"a2020", "a2020a"}) == "a2020b"


def _ex(ing):
    return {"cal": {7: {"titulo": "Complex surveys", "doi": "", "isbn": "9780470284308"}},
            "zot": {"lumleyComplexSurveysGuide2010": {"zotero_key": "LUML0001", "titulo": "Complex surveys", "doi": "", "isbn": ""}},
            "autor_cal": {7: "Thomas, Lumley"}, "rutas": {}, "claves": {"lumleyComplexSurveysGuide2010", "roedigerTestenhancedLearningTaking2006"}}


def test_el_plan_no_duplica_y_arma_cada_registro(ing):
    planes = ing.plan([ROEDIGER, LUMLEY, ICMJE, {"ref": "una web", "incluir": False, "motivo": "sin documento"}], _ex(ing), ESQUEMA,
                      "flujo-de-conocimiento", "Flujo de conocimiento", hoy="2026-11-18")
    r, l, i, w = planes
    assert r["accion"] == "nueva" and r["clave"] == "roedigerTestenhancedLearningTaking2006a", "la clave ya usada lleva su letra"
    assert r["calibre"]["authors"] == "Henry L. III, Roediger & Jeffrey D., Karpicke"
    assert r["calibre"]["identifiers"] == "doi:10.1111/j.1467-9280.2006.01693.x" and r["calibre"]["#item_type"] == "Journal Article"
    assert r["calibre"]["tags"] == "aprendizaje, flujo-de-conocimiento" and r["calibre"]["languages"] == "eng"
    z = r["zotero"]["campos"]
    assert z["publicationTitle"] == "Psychological Science" and z["citationKey"] == r["clave"] and z["libraryCatalog"] == "Crossref"
    assert [c["rol"] for c in r["zotero"]["creadores"]] == ["author", "author"]
    assert l["accion"] == "enlazar" and l["calibre_existente"] == 7 and l["clave"] == "lumleyComplexSurveysGuide2010", "ya existe: solo etiqueta y colección"
    assert i["accion"] == "nueva" and i["pdf"] and i["zotero"]["campos"]["institution"] == "ICMJE", "publisher → institution en un informe"
    assert i["zotero"]["creadores"][0]["modo"] == 1 and i["calibre"]["#clasificador"] == "Informe técnico"
    assert w["accion"] == "omitir"
    assert ing.resumen(planes) == {"nueva": 2, "enlazar": 1, "omitir": 1, "con_pdf": 1}


def test_lo_que_el_tipo_no_admite_va_a_extra(ing):
    campos = ing.campos_zotero({**LUMLEY, "url": ""}, "book", ESQUEMA, "k", "2026-11-18")
    assert campos["ISBN"] == "9780470284308" and campos["extra"] == "DOI: 10.1002/9780470580066"


def test_bajar_solo_acepta_un_pdf(ing, tmp_path, monkeypatch):
    class R:
        def __init__(self, datos): self.datos = datos
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self, n): return self.datos[:n]
    monkeypatch.setattr(ing.urllib.request, "urlopen", lambda req, timeout=90: R(b"<html>desafio</html>"))
    assert "no es un PDF" in ing.bajar("https://x/y.pdf", tmp_path / "a.pdf")["error"] and not (tmp_path / "a.pdf").exists()
    monkeypatch.setattr(ing.urllib.request, "urlopen", lambda req, timeout=90: R(b"%PDF-1.4 hola"))
    r = ing.bajar("https://x/y.pdf", tmp_path / "b.pdf")
    assert r["bytes"] == 13 and (tmp_path / "b.pdf").read_bytes().startswith(b"%PDF")


def test_el_pdf_tiene_que_ser_la_obra_citada(ing, tmp_path):
    from conftest import pdf_minimo
    def pdf(nombre, texto):
        p = tmp_path / nombre
        p.write_bytes(pdf_minimo(texto))
        return p
    titulo = "When should you adjust standard errors for clustering?"
    assert ing.es_la_obra(pdf("a.pdf", "When Should You Adjust Standard Errors for Clustering 2023"), titulo, "2023") == ""
    assert "otra version" in ing._normal(ing.es_la_obra(pdf("b.pdf", "arXiv 20 Sep 2022 When Should You Adjust Standard Errors for Clustering"), titulo, "2023"))
    assert ing.es_la_obra(pdf("c.pdf", "Data and Code Availability Standard About Journals"), "Data and code availability standard", "2022") == ""
    assert "titulo" in ing._normal(ing.es_la_obra(pdf("d.pdf", "Una obra cualquiera sobre otra cosa"), titulo, "2023"))


def test_los_editores_no_son_autores_del_registro(ing):
    # Heckman, Lochner y Todd (2006), un capítulo: los editores del manual van a Zotero con su rol, no a Calibre
    autores = [{"apellido": "Heckman", "nombre": "James J."}, {"apellido": "Hanushek", "nombre": "E. A.", "rol": "editor"}]
    assert ing._autores_calibre(autores) == "James J., Heckman"
    assert ing._autores_calibre([{"apellido": "Hanushek", "nombre": "E. A.", "rol": "editor"}]) == "E. A., Hanushek", \
        "una obra editada sin autores conserva a sus editores"


def test_la_ficha_dice_quien_cita_la_obra(ing):
    p = ing.plan([ROEDIGER], {"cal": {}, "zot": {}, "autor_cal": {}, "rutas": {}, "claves": set()}, ESQUEMA,
                 "datafw-metodos", "Métodos de datafw", hoy="2026-11-18")[0]
    nombre, texto = ing._ficha_catalogacion("9", p, "", "", "K", "2026-11-18", "lote", "datafw", "Obra que cita datafw ({hoy})")
    assert nombre.startswith("9_datafw-roediger_2006_") and "proyecto: datafw" in texto
    assert "Obra que cita datafw (2026-11-18), ingresada por" in texto and "flujo" not in texto
    nombre, texto = ing._ficha_catalogacion("9", p, "", "", "K", "2026-11-18", "lote")
    assert nombre.startswith("9_flujo-") and "proyecto: prompts" in texto and "FLUJO_DE_CONOCIMIENTO" in texto


def _mundo_adjuntar(tmp_path):
    """Un Calibre y un Zotero de juguete: 1 sin PDF con ítem, 2 con PDF, 3 sin clave, 4 con ítem que ya tiene PDF."""
    import sqlite3
    from types import SimpleNamespace
    cal, zot = tmp_path / "metadata.db", tmp_path / "zotero.sqlite"
    c = sqlite3.connect(cal)
    c.executescript("""create table books(id integer primary key, title text, pubdate text, path text);
        create table data(book integer, format text, name text);
        create table custom_columns(id integer primary key, label text);
        create table custom_column_7(book integer, value text);
        insert into custom_columns values (7, 'zotero_key');
        insert into books values (1, 'Uno', '2015-01-01', 'A/Uno (1)'), (2, 'Dos', '2016-01-01', 'A/Dos (2)'),
                                 (3, 'Tres', '2017-01-01', 'A/Tres (3)'), (4, 'Cuatro', '2018-01-01', 'A/Cuatro (4)');
        insert into data values (2, 'PDF', 'Dos - A');
        insert into custom_column_7 values (1, 'KUNO0001'), (2, 'KDOS0002'), (4, 'KCUA0004');""")
    c.commit(); c.close()
    z = sqlite3.connect(zot)
    z.executescript("""create table items(itemID integer primary key, key text);
        create table itemAttachments(itemID integer, parentItemID integer, contentType text);
        insert into items values (10, 'KUNO0001'), (20, 'KDOS0002'), (40, 'KCUA0004'), (41, 'ADJ00041');
        insert into itemAttachments values (41, 40, 'application/pdf');""")
    z.commit(); z.close()
    return SimpleNamespace(CALIBRE_DB=str(cal), ZOTERO_DB=str(zot))


def test_adjuntar_solo_donde_falta_el_pdf(ing, tmp_path):
    env = _mundo_adjuntar(tmp_path)
    lista = [{"calibre_id": i, "url": "https://sede/x.pdf"} for i in (1, 2, 3, 4, 99)] + [{"calibre_id": 1}]
    acciones = [(p["calibre_id"], p["accion"]) for p in ing.plan_adjuntar(lista, env)]
    assert acciones == [(1, "adjuntar"), (2, "omitir"), (3, "calibre"), (4, "calibre"), (99, "omitir"), (1, "omitir")]
    (tmp_path / "bajado.pdf").write_bytes(b"%PDF-1.4 x")
    bajado = ing.plan_adjuntar([{"calibre_id": 1, "archivo": str(tmp_path / "bajado.pdf")}, {"calibre_id": 1, "archivo": str(tmp_path / "no.pdf")}], env)
    assert [b["accion"] for b in bajado] == ["adjuntar", "omitir"], "el PDF bajado con el navegador, si existe"
    assert ing._copiar_pdf(tmp_path / "bajado.pdf", tmp_path / "e" / "1.pdf")["bytes"] == 10
    (tmp_path / "pagina.pdf").write_bytes(b"<html>desafio</html>")
    assert "no es un PDF" in ing._copiar_pdf(tmp_path / "pagina.pdf", tmp_path / "e" / "2.pdf")["error"]
    uno = ing.plan_adjuntar([{"calibre_id": 1, "url": "u", "ocr": "spa"}], env)[0]
    assert uno["titulo"] == "Uno" and uno["anio"] == "2015" and uno["zotero_key"] == "KUNO0001" and uno["ocr"] == "spa"


def test_adjuntar_anota_el_origen_en_la_ficha(ing, tmp_path):
    f = tmp_path / "11145_flujo-x.md"
    f.write_text("---\ntipo: ficha_catalogacion\n---\n\n## Origen\n\nSin archivo: la obra no tiene un PDF.\n\n## Zotero\n", encoding="utf-8")
    assert ing._anotar_ficha(tmp_path, 11145, "`entrada/l/11145.pdf` · SHA-256 `ab…`") == f.name
    texto = f.read_text(encoding="utf-8")
    assert "Sin archivo" not in texto and "`entrada/l/11145.pdf` · SHA-256 `ab…`" in texto and "## Zotero" in texto
    assert ing._anotar_ficha(tmp_path, 1, "x") == ""


def test_el_punto_de_la_abreviatura_de_numero_no_corta_el_titulo(ing):
    """Dos informes numerados del mismo autor no son la misma obra (2026-12-23: los informes anuales de la Sunat salían
    todos como «informe n» y el plan los daba por ya catalogados)."""
    a = ing._titulo_corto("Informe N.° 000045-2025-SUNAT/1V3000. Estimación de los principales gastos tributarios proyectados al 2026")
    b = ing._titulo_corto("Informe N.° 000049-2026-SUNAT/1V3000. Gastos tributarios potenciales estimados para el año 2027")
    assert a != b and "000045" in a and "estimacion" not in a
    assert "27037" in ing._titulo_corto("Ley N.º 27037. Ley de Promoción de la Inversión en la Amazonía")
    assert ing._titulo_corto("Complex surveys: a guide to analysis using R") == "complex surveys"


LIBROS = {1: {"titulo": "Informe A", "sha256": "aa", "zotero_key": ""}, 2: {"titulo": "Informe A (bis)", "sha256": "aa", "zotero_key": "ZRET"},
          3: {"titulo": "Otro", "sha256": "bb", "zotero_key": "ZOTR"}}
ZOT = {"ZCON": {"adjuntos": 1, "notas": 0, "anotaciones": 0}, "ZRET": {"adjuntos": 1, "notas": 0, "anotaciones": 0},
       "ZOTR": {"adjuntos": 1, "notas": 2, "anotaciones": 0}}


def test_fundir_un_duplicado_conserva_su_item_y_retira_el_otro(ing):
    p = ing.decidir_fusion({"conservar": 1, "retirar": 2, "zotero_key": "ZCON"}, LIBROS, ZOT, [])
    assert (p["accion"], p["zotero_conservar"], p["zotero_retirar"], p["hereda_zotero"]) == ("fundir", "ZCON", "ZRET", False)
    # sin ítem propio, el que queda hereda el del que sale: en Zotero no se borra nada
    h = ing.decidir_fusion({"conservar": 1, "retirar": 2}, LIBROS, ZOT, [])
    assert (h["accion"], h["zotero_conservar"], h["hereda_zotero"]) == ("fundir", "ZRET", True)


def test_fundir_no_retira_lo_citado_ni_otro_archivo_ni_un_item_con_notas(ing):
    assert "lo cita" in ing.decidir_fusion({"conservar": 1, "retirar": 2, "zotero_key": "ZCON"}, LIBROS, ZOT, ["escritura/x/fuentes.yml"])["motivo"]
    assert "SHA-256" in ing.decidir_fusion({"conservar": 1, "retirar": 3, "zotero_key": "ZCON"}, LIBROS, ZOT, [])["motivo"]
    con_motivo = ing.decidir_fusion({"conservar": 1, "retirar": 3, "zotero_key": "ZCON", "archivo_distinto": "otra impresión"}, LIBROS, ZOT, [])
    assert con_motivo["accion"] == "omitir" and "notas" in con_motivo["motivo"]
    assert ing.decidir_fusion({"conservar": 1, "retirar": 9}, LIBROS, ZOT, [])["accion"] == "omitir"
    assert ing.decidir_fusion({"conservar": 1, "retirar": 1}, LIBROS, ZOT, [])["accion"] == "omitir"
    assert "no hay ítem" in ing.decidir_fusion({"conservar": 1, "retirar": 2, "zotero_key": "ZNO"}, LIBROS, ZOT, [])["motivo"]


def test_los_registros_del_duplicado_pasan_al_que_queda(ing, tmp_path):
    (tmp_path / "catalogacion" / "fichas").mkdir(parents=True)
    (tmp_path / "ingesta").mkdir()
    (tmp_path / "catalogacion" / "fichas" / "2_informe-a.md").write_text("# Ficha 2\n\nzotero: ZRET · id 2 · 2026\n", encoding="utf-8")
    (tmp_path / "catalogacion" / "resumen_catalogacion.tsv").write_text("id\tautor\tnota\n2\tSunat\talta\n7\tOtro\talta\n", encoding="utf-8")
    (tmp_path / "ingesta" / "ingesta.tsv").write_text("\t".join("f s o t a ti c p e ta id x z est".split()) + "\n"
                                                      + "\t".join(["h", "aa", "o", "t", "a", "r", "c", "p", "e", "ta", "2", "", "ZRET", "catalogado"]) + "\n", encoding="utf-8")
    plan = {"conservar": 1, "retirar": 2, "zotero_conservar": "ZCON", "zotero_retirar": "ZRET"}
    r = ing._registros_fundidos(tmp_path, plan, "2026-12-23")
    ficha = tmp_path / "catalogacion" / "fichas" / "1_informe-a.md"
    assert ficha.is_file() and not (tmp_path / "catalogacion" / "fichas" / "2_informe-a.md").exists()
    assert "ZCON" in ficha.read_text(encoding="utf-8") and "id 1 · 2026" in ficha.read_text(encoding="utf-8")
    filas = (tmp_path / "catalogacion" / "resumen_catalogacion.tsv").read_text(encoding="utf-8").splitlines()
    assert filas[1].startswith("1\tSunat") and "fundido con 2" in filas[1] and filas[2].startswith("7\t")
    led = (tmp_path / "ingesta" / "ingesta.tsv").read_text(encoding="utf-8").splitlines()[1].split("\t")
    assert (led[10], led[12]) == ("1", "ZCON") and (r["resumen"], r["ingesta"]) == (1, 1)


# ------------------------------------------------------------------ sentencias y otras decisiones (decisiones §9.34)
ESQUEMA_CASE = {"validos": {**ESQUEMA["validos"], "case": {"caseName", "court", "dateDecided", "docketNumber", "shortTitle", "url",
                                                            "language", "citationKey", "extra", "accessDate"}},
                "base": {**ESQUEMA["base"], ("case", "title"): "caseName", ("case", "date"): "dateDecided", ("case", "number"): "docketNumber"},
                "roles": {**ESQUEMA["roles"], "case": {"author", "contributor", "counsel"}}}
STC = {"ref": "STC 0008-2003-AI/TC", "tipo": "sentencia", "expediente": "Exp. N.° 0008-2003-AI/TC", "fecha": "2003-11-11",
       "partes": "Roberto Nesta Brero y más de cinco mil ciudadanos", "materia": "economía social de mercado",
       "materias": ["derecho"], "pdf_oa": {"url": "https://www.tc.gob.pe/jurisprudencia/2003/00008-2003-AI.pdf", "sede": "tc.gob.pe"}}


def _ex_tc():
    return {"cal": {11024: {"titulo": "Sentencia del Tribunal Constitucional. Expediente N.° 014-2002-AI/TC (Colegio de Abogados del Cusco; "
                                      "reforma total de la Constitución)", "doi": "", "isbn": ""},
                    11490: {"titulo": "Sentencia del Tribunal Constitucional 374/2022. Expediente N.° 00001-2022-PI/TC (caso de la regulación "
                                      "del referéndum; Ley 31399)", "doi": "", "isbn": ""}},
            "zot": {"tribunalconstitucionalSentenciaTribunalConstitucional2003": {
                "zotero_key": "STC00014", "titulo": "Sentencia del Tribunal Constitucional. Expediente N.° 014-2002-AI/TC", "doi": "", "isbn": ""}},
            "autor_cal": {11024: "Tribunal Constitucional", 11490: "Tribunal Constitucional"}, "rutas": {},
            "claves": {"tribunalconstitucionalSentenciaTribunalConstitucional2003"}}


def test_una_sentencia_entra_con_la_grafia_de_las_que_ya_estan(ing):
    p = ing.plan([STC], _ex_tc(), ESQUEMA_CASE, "regimen-economico-constitucional", "Régimen económico constitucional", hoy="2026-12-23")[0]
    assert p["accion"] == "nueva", "otro expediente del mismo tribunal no es la misma obra"
    c = p["calibre"]
    assert c["title"] == ("Sentencia del Tribunal Constitucional. Expediente N.° 0008-2003-AI/TC (Roberto Nesta Brero y más de cinco mil "
                          "ciudadanos; economía social de mercado)")
    assert (c["authors"], c["publisher"], c["#item_type"], c["#clasificador"]) == ("Tribunal Constitucional", "Tribunal Constitucional", "Case", "Normativa")
    assert c["pubdate"] == "2003-11-11" and c["languages"] == "spa" and c["tags"] == "derecho, regimen-economico-constitucional"
    assert c["identifiers"] == "norma:stc_00008-2003-ai,url:https://www.tc.gob.pe/jurisprudencia/2003/00008-2003-AI.pdf", "como la 11024"
    z = p["zotero"]
    assert z["campos"]["url"].endswith("00008-2003-AI.pdf") and z["campos"]["accessDate"] == "2026-12-23 00:00:00"
    assert z["tipo"] == "case" and z["campos"]["caseName"] == c["title"] and z["campos"]["court"] == "Tribunal Constitucional"
    assert z["campos"]["docketNumber"] == "0008-2003-AI/TC" and z["campos"]["dateDecided"] == "2003-11-11 2003-11-11"
    assert z["campos"]["shortTitle"] == "STC 0008-2003-AI/TC" and z["creadores"] == [{"apellido": "Tribunal Constitucional", "nombre": "", "modo": 1, "rol": "author"}]
    assert p["clave"] == "tribunalconstitucionalSentenciaTribunalConstitucional2003a", "la fórmula de siempre, con su letra si se repite"
    assert p["pdf"].endswith("00008-2003-AI.pdf") and p["expediente"] == "0008-2003-AI/TC"
    assert ing._fecha_calibre(c["pubdate"]).startswith("2003-11-11") and ing._fecha_calibre("2003").startswith("2003-01-01")


def test_la_misma_sentencia_se_reconoce_por_su_expediente(ing):
    ex = _ex_tc()
    # ceros a la izquierda y la sigla de antes o la de hoy: el mismo expediente
    p = ing.plan([{"tipo": "sentencia", "expediente": "00014-2002-PI/TC", "fecha": "2003"}], ex, ESQUEMA_CASE, "e", "c")[0]
    assert p["accion"] == "enlazar" and p["calibre_existente"] == 11024 and p["zotero_existente"] == "STC00014"
    assert p["clave"] == "tribunalconstitucionalSentenciaTribunalConstitucional2003", "la clave que Zotero ya le dio"
    p = ing.plan([{"tipo": "sentencia", "expediente": "0001-2022-AI/TC"}], ex, ESQUEMA_CASE, "e", "c")[0]
    assert p["accion"] == "zotero" and p["calibre_existente"] == 11490
    assert ing.plan([{"tipo": "sentencia", "expediente": "014-2002-AA/TC"}], ex, ESQUEMA_CASE, "e", "c")[0]["accion"] == "nueva", "otro proceso"
    sin = ing.plan([{"tipo": "sentencia", "ref": "sin número"}], ex, ESQUEMA_CASE, "e", "c")[0]
    assert sin["accion"] == "omitir" and "expediente" in sin["motivo"]


def test_un_laudo_y_una_casacion_llevan_su_organo_y_su_rotulo(ing):
    laudo = {"tipo": "sentencia", "clase": "laudo", "tribunal": "CIADI", "expediente": "ARB/20/14", "fecha": "2024-05-17",
             "partes": "SMM Cerro Verde Netherlands B.V. c. República del Perú"}
    o = ing.de_sentencia(laudo)
    assert o["titulo"] == "Laudo del CIADI. Caso N.° ARB/20/14 (SMM Cerro Verde Netherlands B.V. c. República del Perú)"
    assert o["identificadores"] == [] and o["titulo_corto"] == "Laudo ARB/20/14" and o["tipo_zotero"] == "case"
    cas = ing.de_sentencia({"clase": "casacion", "tribunal": "Corte Suprema de Justicia de la República", "expediente": "1234-2019-Lima"})
    assert cas["titulo"] == "Casación de la Corte Suprema de Justicia de la República. Expediente N.° 1234-2019-Lima"
    ex = {**_ex_tc(), "cal": {5: {"titulo": o["titulo"], "doi": "", "isbn": ""}, 6: {"titulo": "Laudo del CIADI. Caso N.° ARB/20/140", "doi": "", "isbn": ""}}, "zot": {}}
    assert ing.cotejar(o, ex)["calibre"] == [5], "el caso ARB/20/14 no es el ARB/20/140"
    assert ing.de_sentencia({**laudo, "titulo": "Un título propio"})["titulo"] == "Un título propio"


def test_el_pdf_de_una_sentencia_se_reconoce_por_su_expediente(ing, tmp_path):
    sys.path.insert(0, str(REPO / "tests" / "fuentes"))
    from conftest import pdf_minimo
    pdf = tmp_path / "s.pdf"
    pdf.write_bytes(pdf_minimo("TRIBUNAL CONSTITUCIONAL EXP. N.° 0008-2003-AI/TC LIMA sentencia de 2004"))
    titulo = ing.de_sentencia(STC)["titulo"]
    assert ing.es_la_obra(pdf, titulo, "2003-11-11", "0008-2003-AI/TC") == "", "el título lo arma la biblioteca: basta el expediente"
    assert "expediente" in ing.es_la_obra(pdf, titulo, "2003", "0009-2003-AI/TC")
