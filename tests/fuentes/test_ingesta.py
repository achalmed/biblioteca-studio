"""Caracterización de `ingesta/main.sh` (ola 2, F1): lo que hace hoy, en seco y contra la copia de la base.

Fija el recorrido entrada → identificar → catalogar (simulado y aplicado en la copia) y las salidas de los
comandos que no escriben. Ninguna prueba toca la biblioteca real: la caja de arena (conftest.py) lo garantiza.
"""
import csv
import sqlite3

from conftest import pdf_minimo, pdf_paginas, saltar_si_calibre


def _filas(ruta):
    with open(ruta, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def test_ayuda_y_comando_desconocido(caja):
    r = caja.ingesta("estado", "-h")
    assert r.returncode == 0
    assert "catalogar" in r.stdout
    r = caja.ingesta("no-existe")
    assert r.returncode == 1
    assert "comando desconocido" in r.stdout + r.stderr


def test_estado_cuenta_el_ledger(caja):
    total = len(_filas(caja.repo / "ingesta" / "ingesta.tsv"))
    r = caja.ingesta("estado")
    assert r.returncode == 0, r.stderr
    assert f"ledger: {total} documento(s)" in r.stdout + r.stderr
    assert "en zona de entrada sin catalogar: 0" in r.stdout + r.stderr


def _documento_en_entrada(caja, nombre="informe_prueba_ingesta.pdf", texto="Informe de prueba de la ingesta",
                          datos=None, carpeta="programa-prueba"):
    """`carpeta` relativa a `entrada/`; las raíces solo barren PDF, las de INBOX_DIRS también docx (config.sh)."""
    destino = caja.repo / "entrada" / carpeta / nombre
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(datos if datos is not None else pdf_minimo(texto))
    return destino


def _pendiente(caja, doc):
    """La fila de pendientes.tsv de ese documento y el texto de su ficha provisional."""
    filas = [f for f in _filas(caja.repo / "ingesta" / "pendientes.tsv") if doc.name in f["origen"]]
    assert len(filas) == 1, filas
    ficha = (caja.repo / "ingesta" / "fichas" / filas[0]["ficha"]).read_text(encoding="utf-8")
    return filas[0], ficha


def test_conftest_pdf_paginas(caja):
    """El PDF de una página sigue siendo el de siempre: ninguna huella de las pruebas cambia."""
    assert pdf_paginas(["Documento de prueba"]) == pdf_minimo("Documento de prueba")


def test_portada_sin_texto_no_pide_ocr(caja):
    """El 11284 (Manual de Calidad Legislativa) entró con «OCR pendiente» y 260 390 caracteres de texto.

    Su portada y sus créditos son imágenes, y el detector miraba solo las dos primeras páginas. Pasarlo
    por `ocrmypdf` habría degradado un texto nativo (2026-11-30).
    """
    doc = _documento_en_entrada(caja, "manual_con_portada_escaneada.pdf",
                                datos=pdf_paginas(["", "", "Cuerpo del manual con texto de verdad. " * 30,
                                                   "Sigue el cuerpo del manual. " * 30]))
    assert caja.ingesta("identificar").returncode == 0
    fila, ficha = _pendiente(caja, doc)
    assert "OCR pendiente" not in fila["nota"], fila["nota"]
    assert "con texto" in ficha and "SIN TEXTO" not in ficha


def test_escaneado_sin_texto_sigue_pidiendo_ocr(caja):
    """Lo que de verdad no trae capa de texto tiene que seguir señalándose."""
    doc = _documento_en_entrada(caja, "escaneado_sin_texto.pdf", datos=pdf_paginas(["", "", "", ""]))
    assert caja.ingesta("identificar").returncode == 0
    fila, ficha = _pendiente(caja, doc)
    assert "OCR pendiente" in fila["nota"]
    assert "SIN TEXTO" in ficha


def test_escaneado_con_una_hoja_digital_pide_ocr(caja):
    """Una sola página con texto no hace legible un escaneado: lo que decide es la densidad.

    Es el 10352 de la biblioteca (Proyecto de Ley 00098/2026-CD): 411 caracteres en la página 20 y
    nada en las 19 anteriores. Dándolo por bueno, nadie lo manda a OCR y su texto nunca se busca.
    """
    doc = _documento_en_entrada(caja, "escaneado_con_hoja_digital.pdf",
                                datos=pdf_paginas(["", "", "", "", "", "", "",
                                                   "Sello de mesa de partes y cargo de recepción. " * 6]))
    assert caja.ingesta("identificar").returncode == 0
    fila, ficha = _pendiente(caja, doc)
    assert "OCR pendiente" in fila["nota"]
    assert "SIN TEXTO" in ficha


def test_migajas_de_sellos_en_cada_hoja_piden_ocr(caja):
    """Un membrete en cada hoja suma caracteres, pero no es texto: la densidad por página sigue siendo baja."""
    doc = _documento_en_entrada(caja, "escaneado_con_sellos.pdf",
                                datos=pdf_paginas(["Expediente 123-2026", "Folio 2", "Folio 3",
                                                   "Sello de mesa de partes", "Folio 5", "Folio 6"]))
    assert caja.ingesta("identificar").returncode == 0
    fila, _ = _pendiente(caja, doc)
    assert "OCR pendiente" in fila["nota"]


def test_un_docx_no_pide_ocr(caja):
    """OCR es cosa de PDF: un .docx no se escanea."""
    doc = _documento_en_entrada(caja, "oficio_prueba.docx", datos=b"PK\x03\x04 docx de prueba",
                                carpeta="02_investigacion/informes")
    assert caja.ingesta("identificar").returncode == 0
    fila, _ = _pendiente(caja, doc)
    assert "OCR pendiente" not in fila["nota"], fila["nota"]


def test_identificar_escribe_pendientes_y_ficha_provisional(caja):
    doc = _documento_en_entrada(caja)
    r = caja.ingesta("recibir")
    assert r.returncode == 0
    assert "1 documento(s) en la zona de entrada sin catalogar" in r.stdout + r.stderr
    r = caja.ingesta("identificar")
    assert r.returncode == 0, r.stderr
    filas = [f for f in _filas(caja.repo / "ingesta" / "pendientes.tsv") if doc.name in f["origen"]]
    assert len(filas) == 1
    assert filas[0]["sha256"]
    assert (caja.repo / "ingesta" / "fichas" / filas[0]["ficha"]).is_file()


def test_catalogar_simula_sin_escribir(caja):
    _documento_en_entrada(caja)
    assert caja.ingesta("identificar").returncode == 0
    antes_db, antes_led = caja.huella_db(), (caja.repo / "ingesta" / "ingesta.tsv").read_bytes()
    r = caja.ingesta("catalogar", "--solo", "informe_prueba_ingesta")
    assert r.returncode == 0, r.stderr
    assert "SIM  add" in r.stdout
    assert "[catalogar] 1 procesado(s) · 0 omitido(s) por confianza · simulación" in r.stdout
    assert caja.huella_db() == antes_db
    assert (caja.repo / "ingesta" / "ingesta.tsv").read_bytes() == antes_led


def test_catalogar_aplicado_en_la_copia(caja, sin_calibre_abierto):
    _documento_en_entrada(caja)
    assert caja.ingesta("identificar").returncode == 0
    pend = [f for f in _filas(caja.repo / "ingesta" / "pendientes.tsv") if "informe_prueba_ingesta" in f["origen"]][0]
    n_led = len(_filas(caja.repo / "ingesta" / "ingesta.tsv"))
    ultimo = caja.max_id()
    r = caja.ingesta("catalogar", "--aplicar", "--solo", "informe_prueba_ingesta")
    saltar_si_calibre(r)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "APLICADO" in r.stdout
    # la copia tiene el libro nuevo; el ledger y el registro canónico lo anotan con su id
    assert caja.max_id() == ultimo + 1
    filas = _filas(caja.repo / "ingesta" / "ingesta.tsv")
    assert len(filas) == n_led + 1
    assert filas[-1]["sha256"] == pend["sha256"] and filas[-1]["calibre_id"] == str(ultimo + 1)
    cat = caja.repo / "catalogacion"
    assert _filas(cat / "resumen_catalogacion.tsv")[-1]["id"] == str(ultimo + 1)
    # la ficha provisional pasa a la canónica con su id
    assert not (caja.repo / "ingesta" / "fichas" / pend["ficha"]).exists()
    assert list((cat / "fichas").glob(f"{ultimo + 1}_*.md"))
    c = sqlite3.connect(f"file:{caja.db}?mode=ro", uri=True)
    assert c.execute("select count(*) from books where id=?", (ultimo + 1,)).fetchone()[0] == 1
    c.close()


def test_ocr_y_paquetes_simulan(caja):
    r = caja.ingesta("ocr")
    assert r.returncode == 0, r.stderr
    assert "[ocr] 0 formato(s) · 0 sin libro · simulación" in r.stdout
    r = caja.ingesta("paquetes")
    assert r.returncode == 0, r.stderr


def test_fecha_calibre_es_la_medianoche_de_lima():
    """La fecha completa no se corre un día (antes «2026-04-29» quedaba a la 01:00 UTC, el 28 en Lima)."""
    from pathlib import Path
    ruta = Path(__file__).resolve().parents[2] / "ingesta" / "lib" / "catalogar.py"
    texto = ruta.read_text(encoding="utf-8")
    codigo = texto[texto.index("def fecha_calibre"):texto.index("def run(")]
    ns = {}
    exec(codigo, ns)
    f = ns["fecha_calibre"]
    assert f("2026-04-29") == "2026-04-29 05:00:00+00:00"
    assert f("2025") == "2025-01-01 05:00:00+00:00"
    assert f("2024-7") == "2024-07-01 05:00:00+00:00"
