"""tests/fuentes/test_traer.py — `main.py traer`: los pasos 00 a 03 de una norma, sobre la caja de arena.

Objetivo: que traer una norma simule sin escribir, que con `--aplicar` la catalogue en la COPIA de la biblioteca como
  norma (Statute, Normativa, `norma:`, serie, fecha completa) por la puerta y deje su RIS de tipo statute, y que con la
  puerta ocupada salga 75 sin descargar nada.
Método: un guion corre `lib/traer.py` dentro de la caja con las fuentes reemplazadas (sin red): la ficha de gob.pe es
  la del 2026-11-15 de la Ley 28077 con un número que no existe (99977: la 28077 entró a la biblioteca real el
  2026-12-23 y, como la caja copia esa base, la prueba la daba por ya traída) y el PDF, uno mínimo. La prueba con red de las tres normas del canon está en
  `test_traer_red.py` (se salta sin `TRAER_RED=1`).
Límite: no importa el RIS en Zotero (eso lo hace Zotero, a mano).
"""
import json
import sqlite3

from conftest import CandadoOcupado, pdf_minimo, saltar_si_calibre

FICHA = {"cita": "Ley 99977", "tipo": "ley", "numero": "99977", "norma": "ley_99977",
         "url": "https://www.leyes.congreso.gob.pe/Documentos/Leyes/99977.pdf", "fuente": "gob.pe", "rotulo": "Ley N.° 99977",
         "titulo": "Ley N.° 99977. Ley que modifica diversos Artículos de la Ley N.° 27506, Ley de Canon",
         "sumilla": "Ley que modifica diversos Artículos de la Ley N.° 27506, Ley de Canon", "fecha": "2003-09-04",
         "emisor": "Congreso de la República", "pagina": "https://www.gob.pe/institucion/mef/normas-legales/229450-99977"}

GUION = r"""
import hashlib, json, shutil, sys
sys.path.insert(0, ".")
import config
from lib import comun, traer
import fuentes.gobpe.localizar as g, fuentes.congreso.localizar as c
ficha, pdf, modo = json.loads(sys.argv[1]), sys.argv[2], sys.argv[3]
g.localizar = lambda cita, cfg: ficha
c.localizar = lambda cita, cfg: {"url": ficha["url"], "fuente": "Congreso-Leyes"}
def descargar(url, destino, base, ext="pdf"):
    p = destino / f"{base}.{ext}"; shutil.copy(pdf, p)
    return p, hashlib.sha256(p.read_bytes()).hexdigest(), p.stat().st_size
comun.descargar = descargar
if modo == "plan":
    r = traer.plan(ficha["cita"]); codigo = 0
else:
    codigo, r = traer.aplicar(ficha["cita"])
print(json.dumps(r, ensure_ascii=False, default=str)); sys.exit(codigo)
"""


def _traer(caja, modo, ficha=FICHA):
    pdf = caja.base / "norma.pdf"
    pdf.write_bytes(pdf_minimo("Ley 99977 que modifica la Ley de Canon"))
    r = caja.correr("python3", "-c", GUION, json.dumps(ficha), pdf, modo)
    return r, (json.loads(r.stdout.strip().splitlines()[-1]) if r.stdout.strip() else {})


def _libro(caja, bid):
    c = sqlite3.connect(f"file:{caja.db}?mode=ro", uri=True)
    cols = dict(c.execute("select label, id from custom_columns"))
    enum = lambda lab: c.execute(f"select v.value from books_custom_column_{cols[lab]}_link l join custom_column_{cols[lab]} v "  # noqa: E731
                                 f"on v.id = l.value where l.book = ?", (bid,)).fetchone()
    d = {"titulo": c.execute("select title from books where id=?", (bid,)).fetchone()[0],
         "pubdate": c.execute("select pubdate from books where id=?", (bid,)).fetchone()[0],
         "ids": dict(c.execute("select type, val from identifiers where book=?", (bid,))),
         "serie": (c.execute("select s.name from books_series_link l join series s on s.id=l.series where l.book=?", (bid,)).fetchone() or [""])[0],
         "item_type": (enum("item_type") or [""])[0], "clasificador": (enum("clasificador") or [""])[0]}
    c.close()
    return d


def test_simula_sin_escribir_y_propone_la_serie_de_la_ley_que_modifica(caja):
    antes = caja.huella_db()
    r, p = _traer(caja, "plan")
    assert r.returncode == 0, r.stderr
    assert p["estado"] == "por-traer" and [x["paso"] for x in p["pasos"]] == ["00", "01", "02", "03"]
    m = p["metadatos"]
    assert m["item_type"] == "Statute" and m["norma"] == "ley_99977" and m["fecha"] == "2003-09-04"
    assert m["serie"] == "Marco legal 06 - Presupuesto", "la serie de la Ley 27506, que la 99977 modifica"
    assert "documento_oficial" not in m["tags"] and "norma" in m["tags"]
    assert caja.huella_db() == antes and not any((caja.repo / "entrada").iterdir())


def test_una_que_ya_existe_no_se_trae(caja):
    r, p = _traer(caja, "plan", {**FICHA, "cita": "Ley 27506"})
    assert p["estado"] == "existe" and p["calibre_id"] == 10887


def test_aplicada_en_la_copia_queda_como_norma_con_su_ris(caja, sin_calibre_abierto):
    nuevo = caja.max_id() + 1
    r, p = _traer(caja, "aplicar")
    saltar_si_calibre(r)
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
    assert p["estado"] == "catalogada" and p["calibre_id"] == nuevo
    d = _libro(caja, nuevo)
    assert d["titulo"].startswith("Ley N.° 99977. Ley que modifica")
    assert d["ids"].get("norma") == "ley_99977" and d["ids"].get("url", "").endswith("99977.pdf")
    assert (d["item_type"], d["clasificador"]) == ("Statute", "Normativa")
    assert d["serie"] == "Marco legal 06 - Presupuesto" and d["pubdate"].startswith("2003-09-04")
    # el RIS es el único de lo pendiente (ingesta/salida_ris/pendientes.ris): se mira la entrada de este libro
    assert p["ris"].endswith("salida_ris/pendientes.ris")
    ris = next(e for e in open(p["ris"], encoding="utf-8").read().split("ER  - ") if f"calibre:{nuevo}\n" in e + "\n")
    assert "TY  - STAT" in ris and "M1  - 99977" in ris and "DA  - 2003/09/04" in ris and "T2  -" not in ris
    led = (caja.repo / "ingesta" / "ingesta.tsv").read_text(encoding="utf-8")
    assert f"\t{nuevo}\t" in led
    # el pendiente del 2026-12-08: el origen entra relativo a DOCS_ROOT (el repo es público)
    origen = next(l for l in led.splitlines() if f"\t{nuevo}\t" in l).split("\t")[2]
    assert origen.endswith("99977.pdf") and not origen.startswith("/")
    # una segunda vez ya existe: no se duplica
    r2, p2 = _traer(caja, "aplicar")
    assert p2["estado"] == "existe" and p2["calibre_id"] == nuevo and caja.max_id() == nuevo


def test_con_la_biblioteca_ocupada_sale_75_sin_descargar(caja):
    antes = caja.huella_db()
    with CandadoOcupado(caja.lock_calibre):
        r, p = _traer(caja, "aplicar")
    assert r.returncode == 75 and p["estado"] == "puerta-cerrada" and p["mensaje"]
    assert caja.huella_db() == antes and not any((caja.repo / "entrada").iterdir())


# ------------------------------------------------------------------ una sentencia (decisiones §9.34)
GUION_STC = r"""
import json, sys
sys.path.insert(0, ".")
from lib import traer
import fuentes.tc.localizar as tc
cita, modo, extra = sys.argv[1], sys.argv[2], json.loads(sys.argv[3])
tc.localizar = lambda c, cfg: {"url": "https://www.tc.gob.pe/jurisprudencia/2003/" + tc.expediente(c)[:-3] + ".pdf", "fuente": "tc.gob.pe", "publicada": "2003"}
if modo == "plan":
    r = traer.plan(cita, **extra); codigo = 0
else:
    codigo, r = traer.aplicar(cita, **extra)
print(json.dumps(r, ensure_ascii=False, default=str)); sys.exit(codigo)
"""


def _stc(caja, cita, modo="plan", **extra):
    r = caja.correr("python3", "-c", GUION_STC, cita, modo, json.dumps(extra))
    return r, (json.loads(r.stdout.strip().splitlines()[-1]) if r.stdout.strip() else {})


def test_una_sentencia_se_simula_como_decision_y_no_como_norma(caja):
    antes = caja.huella_db()
    r, p = _stc(caja, "STC 9998-2003-AI/TC", partes="Ciudadanos", materia="prueba", etiqueta="derecho")
    assert r.returncode == 0, r.stderr
    assert p["estado"] == "por-traer" and [x["paso"] for x in p["pasos"]] == ["00", "01", "02", "03"]
    m = p["metadatos"]
    assert m["titulo"] == "Sentencia del Tribunal Constitucional. Expediente N.° 09998-2003-AI/TC (Ciudadanos; prueba)"
    assert (m["item_type"], m["clasificador"], m["autores"]) == ("Case", "Normativa", "Tribunal Constitucional")
    assert "norma:stc_09998-2003-ai" in m["identificadores"] and m["url"].endswith("/2003/09998-2003-AI.pdf") and m["fecha"] == "2003"
    assert p["ingreso"]["zotero"]["tipo"] == "case" and p["ingreso"]["zotero"]["campos"]["docketNumber"] == "09998-2003-AI/TC"
    assert caja.huella_db() == antes and not any((caja.repo / "entrada").iterdir())


def test_una_decision_de_otro_organo_pide_su_direccion_y_su_emisor(caja):
    _, p = _stc(caja, "Laudo ARB/99/777")
    assert p["estado"] == "no-reconocida" and "--emisor" in p["mensaje"]
    _, p = _stc(caja, "Laudo ARB/99/777", emisor="CIADI")
    assert p["estado"] == "no-localizada" and "--url" in p["mensaje"]
    _, p = _stc(caja, "Casación 99998-2019-Lima", url="https://www.pj.gob.pe/casacion-1234-2019.pdf")
    assert p["estado"] == "por-traer" and p["metadatos"]["titulo"].startswith("Casación de la Corte Suprema de Justicia de la República. Expediente N.° 99998-2019-Lima")
    assert "norma:" not in p["metadatos"]["identificadores"]


def test_una_sentencia_con_la_biblioteca_ocupada_sale_75(caja):
    antes = caja.huella_db()
    with CandadoOcupado(caja.lock_calibre):
        r, p = _stc(caja, "STC 9998-2003-AI/TC", "aplicar")
    assert r.returncode == 75 and p["estado"] == "puerta-cerrada" and p["mensaje"]
    assert caja.huella_db() == antes and not any((caja.repo / "entrada").iterdir())


def test_la_sede_del_tribunal_se_prueba_por_anio_y_por_sigla():
    import sys as _s
    from pathlib import Path as _P
    _s.path.insert(0, str(_P(__file__).resolve().parents[2]))
    from datetime import date
    import fuentes.tc.config as cfg
    import fuentes.tc.localizar as tc
    assert tc.partir("STC 0008-2003-AI/TC") == ("00008", "2003", "AI") and tc.expediente("Exp. N.° 1-2022-PI/TC") == "00001-2022-PI/TC"
    assert tc.partir("Casación 1234-2019-Lima") is None and tc.partir("Ley 28077") is None
    c = tc.candidatos("00001", "2022", "PI", cfg, hoy=date(2023, 6, 1))
    assert [u for u, _ in c] == [cfg.BASE + x for x in ("2022/00001-2022-PI.pdf", "2022/00001-2022-AI.pdf", "2023/00001-2022-PI.pdf", "2023/00001-2022-AI.pdf")]
    vistos = []
    tc.sirve_pdf = lambda url, _cfg: vistos.append(url) or url.endswith("2022/00001-2022-AI.pdf")
    r = tc.localizar("STC 00001-2022-PI/TC", cfg)
    assert r["url"].endswith("2022/00001-2022-AI.pdf") and r["publicada"] == "2022" and r["intentos"] == 2 and r["fuente"] == "tc.gob.pe"


GUION_STC_APLICAR = r"""
import hashlib, json, shutil, sys
sys.path.insert(0, ".")
from lib import ingresar, traer
import fuentes.tc.localizar as tc
cita, pdf, extra = sys.argv[1], sys.argv[2], json.loads(sys.argv[3])
tc.localizar = lambda c, cfg: {"url": "https://www.tc.gob.pe/jurisprudencia/2003/" + tc.expediente(c)[:-3] + ".pdf", "fuente": "tc.gob.pe", "publicada": "2003"}
def bajar(url, destino):
    destino.parent.mkdir(parents=True, exist_ok=True); shutil.copy(pdf, destino)
    return {"sha256": hashlib.sha256(destino.read_bytes()).hexdigest(), "bytes": destino.stat().st_size}
ingresar.bajar = bajar
codigo, r = traer.aplicar(cita, **extra)
print(json.dumps(r, ensure_ascii=False, default=str)); sys.exit(codigo)
"""


def _zotero_de_la_caja(caja):
    """Una copia de la base real de Zotero dentro de la caja (leída en solo lectura); se salta si no hay o está tomada."""
    import os
    import pytest
    real = os.environ.get("ZOTERO_DB") or str(__import__("pathlib").Path.home() / "Zotero" / "zotero.sqlite")
    destino = __import__("pathlib").Path(caja.env["ZOTERO_DB"])
    destino.parent.mkdir(parents=True, exist_ok=True)
    try:
        origen = sqlite3.connect(f"file:{real}?mode=ro", uri=True)
        copia = sqlite3.connect(destino)
        with copia:
            origen.backup(copia)
        origen.close(); copia.close()
    except sqlite3.Error as e:
        pytest.skip(f"no hay base de Zotero que copiar ({e})")
    return destino


def test_una_sentencia_aplicada_en_las_copias_queda_en_calibre_y_en_zotero(caja, sin_calibre_abierto):
    import pytest
    zdb = _zotero_de_la_caja(caja)
    nuevo = caja.max_id() + 1
    pdf = caja.base / "stc.pdf"
    pdf.write_bytes(pdf_minimo("TRIBUNAL CONSTITUCIONAL EXP. N. 09998-2003-AI/TC LIMA sentencia"))
    extra = {"fecha": "2003-11-11", "partes": "Ciudadanos", "materia": "prueba"}
    r = caja.correr("python3", "-c", GUION_STC_APLICAR, "STC 9998-2003-AI/TC", pdf, json.dumps(extra), env={"INGRESAR_DATOS": str(caja.repo)})
    saltar_si_calibre(r)
    if r.returncode == 75:
        pytest.skip("Zotero está abierto en la máquina: la puerta respondió 75, que es lo correcto")
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-3000:]
    p = json.loads(r.stdout.strip().splitlines()[-1])
    assert p["estado"] == "catalogada" and p["calibre_id"] == nuevo and p["zotero_key"] and p["pdf"] is True
    d = _libro(caja, nuevo)
    assert d["titulo"] == "Sentencia del Tribunal Constitucional. Expediente N.° 09998-2003-AI/TC (Ciudadanos; prueba)"
    assert (d["item_type"], d["clasificador"]) == ("Case", "Normativa") and d["pubdate"].startswith("2003-11-11")
    assert d["ids"].get("norma") == "stc_09998-2003-ai" and d["ids"].get("url", "").endswith("09998-2003-AI.pdf")
    z = sqlite3.connect(f"file:{zdb}?mode=ro", uri=True)
    item, tipo = z.execute("select i.itemID, t.typeName from items i join itemTypes t on t.itemTypeID=i.itemTypeID where i.key=?", (p["zotero_key"],)).fetchone()
    campos = dict(z.execute("select f.fieldName, v.value from itemData d join fields f on f.fieldID=d.fieldID join itemDataValues v "
                            "on v.valueID=d.valueID where d.itemID=?", (item,)))
    colecciones = [n for (n,) in z.execute("select c.collectionName from collectionItems ci join collections c on c.collectionID=ci.collectionID where ci.itemID=?", (item,))]
    adjuntos = z.execute("select count(*) from itemAttachments where parentItemID=?", (item,)).fetchone()[0]
    z.close()
    assert tipo == "case" and campos["court"] == "Tribunal Constitucional" and campos["docketNumber"] == "09998-2003-AI/TC"
    assert campos["caseName"] == d["titulo"] and campos["dateDecided"].startswith("2003-11-11") and campos["citationKey"] == p["metadatos"]["clave"]
    assert colecciones == ["Jurisprudencia"] and adjuntos == 1, "el PDF de Calibre, enlazado"
    ficha = next((caja.repo / "catalogacion" / "fichas").glob(f"{nuevo}_*.md")).read_text(encoding="utf-8")
    assert "09998-2003-AI/TC" in ficha
    # una segunda vez ya existe, por su expediente y con otra grafía: no se duplica
    r2 = caja.correr("python3", "-c", GUION_STC_APLICAR, "Exp. N.° 9998-2003-PI/TC", pdf, json.dumps(extra), env={"INGRESAR_DATOS": str(caja.repo)})
    p2 = json.loads(r2.stdout.strip().splitlines()[-1])
    assert p2["estado"] == "existe" and p2["calibre_id"] == nuevo and caja.max_id() == nuevo
