"""tests/calibre/test_registro.py — el registro bibliográfico (M7, 2026-12-27; decisiones §2.33).

Objetivo: fijar quién manda en cada campo, que la huella cambia si y solo si cambia un dato, y que construir el
  registro no toca ninguna base.
Método: reglas puras con casos a mano; dos bases de juguete (el mínimo de tablas de Calibre y de Zotero) en un
  temporal; y la corrida contra las bases reales con `mode=ro`, comprobando su suma (sin ellas, se salta).
Límite: no prueba la publicación desde el timer ni a ningún consumidor.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import sqlite3
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
os.environ.setdefault("CORE_DIR", str(Path(os.environ.get("DOCS_ROOT") or Path.home() / "Documents") / "core"))
spec = importlib.util.spec_from_file_location("biblioteca_registro", REPO / "lib" / "registro.py")
R = importlib.util.module_from_spec(spec)
spec.loader.exec_module(R)


def test_fecha():
    assert R.fecha_csl("2019-03-00 marzo de 2019") == {"date-parts": [[2019, 3]]}
    assert R.fecha_csl("1998-12-30T00:00:00+00:00") == {"date-parts": [[1998, 12, 30]]}
    assert R.fecha_csl("2001") == {"date-parts": [[2001]]}
    assert R.fecha_csl("0101-01-01T00:00:00+00:00") is None      # la fecha vacía de Calibre
    assert R.fecha_csl("") is None and R.fecha_csl("s. f.") is None


def test_nombre():
    assert R.nombre_csl("Jean", "Tirole", 0) == {"family": "Tirole", "given": "Jean"}
    assert R.nombre_csl("", "Congreso de la República", 1) == {"literal": "Congreso de la República"}


def test_zotero_manda_y_calibre_rellena():
    libro = {"id": 7, "titulo": "Titulo sin tilde", "autores": ["Otro, Autor"], "editorial": "Alianza",
             "pubdate": "2001-01-01T00:00:00+00:00", "idiomas": ["spa"], "identificadores": {"isbn": "9788420681863"},
             "descripcion": "<p>Un <b>resumen</b>.</p>", "item_type": "Book", "formatos": ["PDF"], "etiquetas": ["b", "a"]}
    item = {"key": "ABCD1234", "tipo": "book", "campos": {"title": "Título con tilde", "date": "1999-00-00 1999",
                                                         "citationKey": "tirole1999"},
            "creadores": {"author": [{"family": "Tirole", "given": "Jean"}]}}
    r = R.componer(libro, item, {"spa": "es"})
    assert r["title"] == "Título con tilde" and r["issued"] == {"date-parts": [[1999]]}
    assert r["author"] == [{"family": "Tirole", "given": "Jean"}]
    assert r["publisher"] == "Alianza" and r["language"] == "es" and r["abstract"] == "Un resumen ."
    assert r["ecosistema"]["de_calibre"] == ["ISBN", "abstract", "language", "publisher"]
    assert r["id"] == "tirole1999" and r["type"] == "book"
    assert r["ecosistema"]["etiquetas"] == ["a", "b"] and r["ecosistema"]["tipo"] == "Book"


def test_una_ley_toma_su_titulo_y_su_fecha_de_los_campos_de_su_tipo():
    item = {"key": "LEY00001", "tipo": "statute", "campos": {"nameOfAct": "Ley N.° 27037", "dateEnacted": "1998-12-30",
                                                             "publicLawNumber": "27037"}}
    r = R.componer(None, item)
    assert (r["title"], r["type"], r["number"]) == ("Ley N.° 27037", "legislation", "27037")
    assert r["issued"] == {"date-parts": [[1998, 12, 30]]}
    assert r["id"] == "zotero-LEY00001" and "calibre_id" not in r["ecosistema"]


def test_un_libro_sin_item_se_publica_con_lo_de_calibre():
    r = R.componer({"id": 3, "titulo": "Suelto", "autores": ["Unknown"]}, None)
    assert r["id"] == "calibre-3" and r["title"] == "Suelto" and "author" not in r
    assert "de_calibre" not in r["ecosistema"]          # sin ítem no hay nada que pasar a Zotero


def test_la_huella_cambia_solo_si_cambia_un_dato():
    libro = {"id": 1, "titulo": "A", "etiquetas": ["x", "y"]}
    a, b = R.componer(libro, None), R.componer({**libro, "etiquetas": ["y", "x"]}, None)
    assert a["huella"] == b["huella"]                    # el orden en que la base devuelve las etiquetas no es un dato
    assert R.componer({**libro, "titulo": "B"}, None)["huella"] != a["huella"]


def test_cambios_compara_huellas():
    antes = {"obras": {"a": {"huella": "1"}, "b": {"huella": "2"}, "c": {"huella": "3"}}}
    despues = {"obras": {"a": {"huella": "1"}, "b": {"huella": "9"}, "d": {"huella": "4"}}}
    assert R.cambios(antes, despues) == {"nuevas": ["d"], "retiradas": ["c"], "cambiadas": ["b"]}
    assert R.cambios({}, despues)["nuevas"] == ["a", "b", "d"]


def _calibre(ruta: Path) -> Path:
    c = sqlite3.connect(ruta)
    c.executescript("""
        create table books(id integer primary key, title text, path text, pubdate text, series_index real);
        create table authors(id integer primary key, name text);
        create table books_authors_link(id integer primary key, book int, author int);
        create table tags(id integer primary key, name text);
        create table books_tags_link(id integer primary key, book int, tag int);
        create table identifiers(book int, type text, val text);
        create table data(book int, format text, name text);
        create table custom_columns(id integer primary key, label text);
        create table custom_column_1(id integer primary key, book int, value text);
        insert into books values (1, 'El libro', 'Autor/El libro (1)', '2010-05-01T00:00:00+00:00', 1.0),
                                 (2, 'Sin ficha', 'Unknown/Sin ficha (2)', '0101-01-01T00:00:00+00:00', 1.0);
        insert into authors values (1, 'Autor| Uno');
        insert into books_authors_link values (1, 1, 1);
        insert into tags values (1, 'economia');
        insert into books_tags_link values (1, 1, 1);
        insert into data values (1, 'PDF', 'El libro - Autor');
        insert into custom_columns values (1, 'zotero_key');
        insert into custom_column_1 values (1, 1, 'AAAA1111');
    """)
    c.commit()
    c.close()
    return ruta


def _zotero(ruta: Path) -> Path:
    c = sqlite3.connect(ruta)
    c.executescript("""
        create table itemTypes(itemTypeID integer primary key, typeName text);
        create table items(itemID integer primary key, itemTypeID int, key text);
        create table deletedItems(itemID int);
        create table fields(fieldID integer primary key, fieldName text);
        create table itemDataValues(valueID integer primary key, value text);
        create table itemData(itemID int, fieldID int, valueID int);
        create table creators(creatorID integer primary key, firstName text, lastName text, fieldMode int);
        create table creatorTypes(creatorTypeID integer primary key, creatorType text);
        create table itemCreators(itemID int, creatorID int, creatorTypeID int, orderIndex int);
        create table tags(tagID integer primary key, name text);
        create table itemTags(itemID int, tagID int);
        insert into itemTypes values (1, 'book'), (2, 'attachment'), (3, 'report');
        insert into items values (10, 1, 'AAAA1111'), (11, 2, 'ADJU0001'), (12, 3, 'SOLO0001'), (13, 1, 'BORR0001');
        insert into deletedItems values (13);
        insert into fields values (1, 'title'), (2, 'citationKey'), (3, 'date');
        insert into itemDataValues values (1, 'El libro, bien escrito'), (2, 'uno2010'), (3, 'Informe suelto'), (4, '2011-00-00 2011');
        insert into itemData values (10, 1, 1), (10, 2, 2), (12, 1, 3), (10, 3, 4);
        insert into creators values (1, 'Autor', 'Uno', 0);
        insert into creatorTypes values (1, 'author');
        insert into itemCreators values (10, 1, 1, 0);
    """)
    c.commit()
    c.close()
    return ruta


def test_construir_con_bases_de_juguete(tmp_path):
    cal, zot = _calibre(tmp_path / "metadata.db"), _zotero(tmp_path / "zotero.sqlite")
    sumas = [hashlib.sha256(p.read_bytes()).hexdigest() for p in (cal, zot)]
    reg = R.construir(cal, zot, {})
    assert sorted(reg["obras"]) == ["calibre-2", "uno2010", "zotero-SOLO0001"]     # ni el adjunto ni el de la papelera
    uno = reg["obras"]["uno2010"]
    assert uno["title"] == "El libro, bien escrito" and uno["issued"] == {"date-parts": [[2011]]}
    assert uno["author"] == [{"family": "Uno", "given": "Autor"}]
    assert uno["ecosistema"]["formatos"] == ["PDF"] and uno["ecosistema"]["etiquetas"] == ["economia"]
    assert "issued" not in reg["obras"]["calibre-2"]
    assert R.buscar(reg, "1") is uno and R.buscar(reg, "AAAA1111") is uno and R.buscar(reg, "nadie") is None
    otra = R.construir(cal, zot, {})
    assert otra["huella"] == reg["huella"] and R.cambios(reg, otra) == {"nuevas": [], "retiradas": [], "cambiadas": []}
    assert [hashlib.sha256(p.read_bytes()).hexdigest() for p in (cal, zot)] == sumas
    json.dumps(reg)                                       # se puede publicar tal cual


def test_dos_obras_con_la_misma_clave_no_se_pisan(tmp_path):
    zot = _zotero(tmp_path / "zotero.sqlite")
    c = sqlite3.connect(zot)
    c.execute("insert into itemData values (12, 2, 2)")   # el informe suelto con la clave del libro
    c.commit()
    c.close()
    reg = R.construir(_calibre(tmp_path / "metadata.db"), zot, {})
    assert reg["claves_repetidas"] == ["uno2010"] and {"uno2010", "zotero-SOLO0001"} <= set(reg["obras"])


def test_simular_no_escribe_y_aplicar_publica(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "estado"))
    cal, zot = _calibre(tmp_path / "metadata.db"), _zotero(tmp_path / "zotero.sqlite")
    monkeypatch.setattr(R, "_env", lambda: type("E", (), {"CALIBRE_DB": cal, "ZOTERO_DB": zot}))
    monkeypatch.setattr(R, "_iso1", lambda: {})
    assert R.main([]) == 0 and not R.ruta_registro().exists()
    assert "[simulación] 3 obras" in capsys.readouterr().out
    assert R.main(["--aplicar"]) == 0
    assert R.publicado()["obras"]["uno2010"]["ecosistema"]["calibre_id"] == 1
    assert R.main([]) == 0 and "0 nuevas, 0 cambiadas, 0 retiradas" in capsys.readouterr().out


def test_corre_contra_las_bases_reales_sin_tocarlas():
    env = R._env()
    cal, zot = Path(env.CALIBRE_DB), Path(env.ZOTERO_DB)
    if not cal.exists() or not zot.exists():
        pytest.skip("sin las bases en esta máquina")
    antes = hashlib.sha256(cal.read_bytes()).hexdigest()
    reg = R.construir(cal, zot)
    assert len(reg["obras"]) > 0 and all(o["title"] for o in reg["obras"].values() if "calibre_id" in o["ecosistema"])
    assert hashlib.sha256(cal.read_bytes()).hexdigest() == antes
