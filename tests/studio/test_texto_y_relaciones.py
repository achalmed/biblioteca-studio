"""tests/studio/test_texto_y_relaciones.py — buscar en el texto completo de los libros, los relacionados a mano y el catálogo
en EPUB (decisiones §9.33), sobre la muestra: su índice y sus relaciones viven en el temporal (`TEXTO_DB`, `RELACIONES_JSON`)."""
from __future__ import annotations

import json
import os
import re
import sqlite3
import subprocess
import sys
import time
import zipfile
from pathlib import Path
from xml.etree import ElementTree

import pytest
from conftest import HAY_BINDING, REPO, requiere_binding

for _p in (REPO, REPO / "lib"):
    sys.path.insert(0, str(_p))

import relaciones  # noqa: E402
import texto  # noqa: E402

if HAY_BINDING:
    from test_controladores import piezas  # noqa: F401  (las mismas piezas de la ventana)


@pytest.fixture
def libro(entorno):
    """El primer libro de la muestra, con texto en sus tres hojas."""
    b = next((i for i, (f, a) in texto.libros().items() if "ciudades" in a.name.lower() and a.is_file()), None)
    if b is None:
        pytest.skip("la muestra mínima (sin calibredb) no trae archivos")
    return b


def esperar(app, listo, plazo=20.0):  # noqa: F811
    fin = time.monotonic() + plazo
    while not listo() and time.monotonic() < fin:
        app.processEvents()
        time.sleep(0.01)
    assert listo()


# ------------------------------------------------------------------------------------------------ la consulta y el texto
@pytest.mark.parametrize("escrito, fts", [
    ("empleo local", '(("empleo" AND "local"))'),
    ('"empleo local" -crédito', '(("empleo local") NOT "crédito")'),
    ("econom* | crisis", '(("econom"*)) OR (("crisis"))'),
    ("NEAR( AND ) \"", '(("NEAR" AND "AND"))'),
    ("-solo", ""), ("  ", ""), ("Ley N° 30057", '(("Ley" AND "N" AND "30057"))'),
])
def test_lo_escrito_nunca_es_sintaxis_de_sqlite(escrito, fts):
    assert texto.consulta_fts(escrito) == fts
    if fts:
        c = sqlite3.connect(":memory:")
        c.executescript(texto.ESQUEMA)
        c.execute("select rowid from pagina where pagina match ?", (fts,)).fetchall()


def test_el_contexto_marca_lo_hallado_aunque_falte_la_tilde_y_escapa_lo_demas():
    x = texto._contexto("Antes <b>de</b> la DESCOMPOSICIÓN de la línea de pobreza", texto._grupos('descomposicion "linea de pobreza"'))
    assert x["hallado"] == "DESCOMPOSICIÓN"
    assert "<b>DESCOMPOSICIÓN</b> de la <b>línea de pobreza</b>" in x["html"] and "&lt;b&gt;de" in x["html"]


def test_la_palabra_partida_al_final_del_renglon_y_la_ligadura():
    assert texto._limpio("la descompo-\nsición de\nla ﬁnanza") == "la descomposición de\nla finanza"
    assert texto._limpio("2019-\n2021") == "2019-\n2021"


# ------------------------------------------------------------------------------------------------------------ el índice
def test_indexar_buscar_y_ponerse_al_dia(libro):
    assert texto.estado()["faltan"] == texto.estado()["total"] and not texto.ruta_texto().exists()      # mirar no crea nada
    r = texto.indexar()
    assert r["leidos"] >= 1 and r["error"] == 0
    e = texto.estado()
    assert e["faltan"] == 0 and e["libros"] == e["total"] and e["sin_texto"] == r["sin_texto"]
    assert oct(texto.ruta_texto().stat().st_mode & 0o777) == "0o600"
    # todas las palabras en la MISMA página, sin tildes; en qué hoja
    h = texto.buscar("credito empleo")
    assert [(x["id"], x["paginas"]) for x in h["libros"]] == [(libro, [3])]
    assert texto.buscar("escala crédito")["libros"] == [] and texto.buscar('"crecen cuando se integran"')["libros"][0]["paginas"] == [2]
    assert texto.buscar("ciudades -crecen")["libros"][0]["paginas"] == [1]
    f = texto.fragmentos(libro, "credito")
    assert f[0]["pagina"] == 3 and "<b>crédito</b>" in f[0]["html"]
    # nada cambió: no se relee nada; cambió el archivo: solo ese
    assert texto.pendientes()["leer"] == []
    archivo = texto.libros()[libro][1]
    os.utime(archivo, ns=(1, 1))
    assert texto.pendientes()["leer"] == [libro]
    texto.indexar()
    assert texto.buscar("credito")["total_paginas"] == 1               # reemplazado, no repetido


def test_un_archivo_roto_no_detiene_a_los_demas_y_un_libro_quitado_sale(libro, monkeypatch, tmp_path):
    todos = texto.libros()
    roto = tmp_path / "roto.pdf"
    roto.write_bytes(b"no es un PDF")
    monkeypatch.setattr(texto, "libros", lambda: {**todos, 9001: ("PDF", roto)})
    r = texto.indexar()
    assert r["error"] == 1 and r["leidos"] >= 1 and texto.estado()["con_error"] == 1
    assert texto.pendientes()["leer"] == []                            # el roto no se reintenta hasta que cambie
    monkeypatch.setattr(texto, "libros", lambda: {i: x for i, x in todos.items() if i != libro})
    assert texto.pendientes()["quitar"] == [libro, 9001]
    texto.indexar()
    assert texto.buscar("credito")["libros"] == []


def test_un_solo_indexador_a_la_vez(libro):
    import fcntl
    texto._escribir(texto.ruta_texto()).close()
    with open(texto.ruta_texto().with_name("texto.sqlite.candado"), "w") as candado:
        fcntl.flock(candado, fcntl.LOCK_EX)
        with pytest.raises(BlockingIOError):
            texto.indexar()


def test_el_indice_nunca_dentro_de_calibre(entorno, monkeypatch):
    monkeypatch.setenv("TEXTO_DB", str(entorno.biblioteca / "full-text-search.db"))
    with pytest.raises(texto.RutaProhibida):
        texto.indexar()
    assert not (entorno.biblioteca / "full-text-search.db").exists()


def test_la_orden_simula_si_no_se_aplica(libro):
    def correr(*a):
        return subprocess.run([sys.executable, str(REPO / "lib" / "texto.py"), *a], capture_output=True, text=True)
    r = correr("indexar")
    assert r.returncode == 0 and "Nada se escribió" in r.stdout and not texto.ruta_texto().exists()
    lineas = [json.loads(x) for x in correr("indexar", "--aplicar", "--json").stdout.splitlines()]
    assert lineas[-1]["fin"]["quedan"] == 0 and lineas[0]["n"] == 1
    assert "Nada se borró" in correr("borrar").stdout and texto.ruta_texto().exists()


def test_un_epub_se_lee_por_capitulos_en_el_orden_del_lomo(tmp_path):
    ruta = tmp_path / "l.epub"
    with zipfile.ZipFile(ruta, "w") as z:
        z.writestr("META-INF/container.xml", '<container><rootfiles><rootfile full-path="OPS/p.opf"/></rootfiles></container>')
        z.writestr("OPS/p.opf", '<package><manifest><item id="b" href="t/dos%20a.xhtml"/><item href="t/uno.xhtml" id="a"/></manifest>'
                                '<spine><itemref idref="a"/><itemref linear="no" idref="b"/></spine></package>')
        z.writestr("OPS/t/uno.xhtml", "<html><head><title>x</title></head><body><p>Primero</p></body></html>")
        z.writestr("OPS/t/dos a.xhtml", "<body><p>Segundo &amp; &uacute;ltimo</p></body>")
    assert [p.strip() for p in texto.paginas("EPUB", ruta)] == ["Primero", "Segundo & último"]


@requiere_binding
def test_el_dialogo_busca_y_abre_en_su_hoja(libro, piezas, app, monkeypatch):  # noqa: F811
    from biblioteca_app.controladores.texto import Texto
    t = Texto(piezas["libros"], piezas["consola"])
    t.preparar()
    esperar(app, lambda: t.estado["listo"])
    assert not t.estado["hay"] and not t.indexando                       # la primera vez no empieza sola: la pide quien usa
    t.indexar()
    assert t.indexando
    esperar(app, lambda: not t.indexando and t.estado["hay"])
    t.buscar("crédito")
    esperar(app, lambda: t.fragmentos)
    assert t.resumen == "1 página de 1 libro" and t.resultados[0]["titulo"] == "Economía de las ciudades pequeñas"
    assert t.abierto == str(libro) and t.fragmentos[0]["lugar"] == "hoja 3"
    monkeypatch.setenv("NAWINCHAY_MAIN", __file__)
    orden = t.orden_abrir(str(libro), 3, "crédito")
    assert orden[1] == __file__ and orden[-4:] == ["--hoja", "3", "--pasaje", "crédito"]
    monkeypatch.setenv("NAWINCHAY_MAIN", "/no/hay")
    assert t.orden_abrir(str(libro), 3, "crédito")[:3] == ["okular", "-p", "3"]
    t.buscar("xilófono")
    esperar(app, lambda: not t.buscando)
    assert t.resumen == "Ninguna página dice «xilófono»" and t.resultados == []


# -------------------------------------------------------------------------------------------------- los relacionados
def test_unir_separar_y_el_porque(tmp_path):
    r = tmp_path / "relaciones.json"
    assert relaciones.unir(2, [1, 3], "responde a", ruta=r, aplicar=False) == 2 and not r.exists()
    assert relaciones.unir(2, [1, 3], "responde a", ruta=r) == 2 and relaciones.unir(1, [2], ruta=r) == 0       # vale en los dos sentidos
    assert relaciones.de_libro(1, relaciones.leer(r)) == [{"id": 2, "nota": "responde a"}]
    with pytest.raises(ValueError):
        relaciones.unir(1, [1], ruta=r)
    assert relaciones.separar(3, 2, ruta=r) and not relaciones.separar(3, 2, ruta=r) and len(relaciones.leer(r)) == 1
    r.write_text("{roto", encoding="utf-8")
    with pytest.raises(ValueError):
        relaciones.unir(5, [6], ruta=r)
    assert r.read_text(encoding="utf-8") == "{roto"                      # lo que no se entiende no se pisa
    with pytest.raises(relaciones.RutaProhibida):
        relaciones.unir(1, [2], ruta=REPO / "relaciones.json")


def test_lo_relacionado_en_zotero_se_lee_en_los_dos_sentidos(tmp_path):
    db = tmp_path / "zotero.sqlite"
    c = sqlite3.connect(db)
    c.executescript("create table items(itemID integer, key text); create table relationPredicates(predicateID integer, predicate text);"
                    "create table itemRelations(itemID integer, predicateID integer, object text);"
                    "insert into items values (1,'AAAA'),(2,'BBBB'); insert into relationPredicates values (1,'owl:sameAs'),(2,'dc:relation');"
                    "insert into itemRelations values (1,2,'http://zotero.org/users/9/items/BBBB'),(1,1,'http://zotero.org/users/9/items/CCCC');")
    c.commit()
    c.close()
    assert relaciones.de_zotero(db) == {"AAAA": {"BBBB"}, "BBBB": {"AAAA"}}
    assert relaciones.de_zotero(tmp_path / "no.sqlite") == {}


@requiere_binding
def test_relacionar_desde_la_ficha(piezas, entorno):  # noqa: F811
    l = piezas["libros"]
    ids = [x["id"] for x in l.libros]
    l.fijarId(ids[0])
    assert l.relacionados == [] and ids[0] not in [c["id"] for c in l.candidatos("autor:quispe")]
    l.relacionar([ids[1]], "el método que usa")
    assert [(r["id"], r["propia"]) for r in l.relacionados] == [(ids[1], True)] and "el método que usa" in l.relacionados[0]["motivo"]
    assert ids[1] not in [c["id"] for c in l.candidatos("métodos")]      # ya relacionado: no se ofrece otra vez
    # y lo unido en Zotero, sin botón para quitarlo aquí
    a, b = [x for x in l.libros if x["zotero_key"] and x["id"] not in ids[:2]][:2]
    l._de_zotero = {a["zotero_key"]: {b["zotero_key"]}}
    l.fijarId(a["id"])
    assert [(r["id"], r["propia"]) for r in l.relacionados] == [(b["id"], False)]
    l.fijarId(ids[1])
    assert [r["id"] for r in l.relacionados] == [ids[0]]                 # visto desde el otro libro
    l.separar(ids[0])
    assert l.relacionados == [] and json.loads(Path(entorno.entorno["RELACIONES_JSON"]).read_text())["relaciones"] == []


# ---------------------------------------------------------------------------------------------------- el catálogo en EPUB
@requiere_binding
def test_el_catalogo_en_epub(piezas, app, tmp_path):  # noqa: F811
    l = piezas["libros"]
    r = l.bibliografia("epub", "visibles")
    # cada libro en una sola colección; con la muestra mínima (sin calibredb), todas las obras van en «Sin colección»
    assert r["n"] == 8 and sum(map(int, re.findall(r"\((\d+)\)", r["muestra"]))) == 8, r["muestra"]
    destino = tmp_path / "catalogo.epub"
    l.guardarBibliografia("epub", "visibles", str(destino))
    esperar(app, lambda: not l._haciendo_catalogo)
    with zipfile.ZipFile(destino) as z:
        assert z.namelist()[0] == "mimetype" and z.getinfo("mimetype").compress_type == zipfile.ZIP_STORED
        for n in z.namelist():
            if n.endswith((".xhtml", ".opf", ".xml")):
                ElementTree.fromstring(z.read(n))                         # todo es XML válido
        indice = z.read("EPUB/indice.xhtml").decode()
        assert indice.count("#l") == 8
        declarados = {i.get("href") for i in ElementTree.fromstring(z.read("EPUB/paquete.opf")).iter("{http://www.idpf.org/2007/opf}item")}
        assert declarados == {n.removeprefix("EPUB/") for n in z.namelist() if n.startswith("EPUB/") and not n.endswith(".opf")}
    assert not list(tmp_path.glob("*.parte"))
