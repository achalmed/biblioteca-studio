"""tests/lectura_base/test_valoracion.py — las estrellas desde cualquier ventana (decisiones §9.39): mandan las de Calibre,
lo pedido se ve al momento y se lleva cuando se puede, y quitar una no la resucita desde Zotero."""
from __future__ import annotations

import json
import os
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from juguete_lectura import REPO
from lectura_base import main
from lectura_base.lib import base, valoracion


def _tablas(m):
    c = sqlite3.connect(m.calibre_db)
    c.executescript("create table if not exists ratings(id integer primary key, rating int);"
                    "create table if not exists books_ratings_link(id integer primary key, book int, rating int);")
    return c


def poner(m, libro: int, puntos: int) -> None:
    """Lo que haría una persona en Calibre."""
    with _tablas(m) as c:
        c.execute("delete from books_ratings_link where book = ?", (libro,))
        if puntos:
            i = c.execute("insert into ratings(rating) values (?)", (puntos,)).lastrowid
            c.execute("insert into books_ratings_link(book, rating) values (?, ?)", (libro, i))


@pytest.fixture
def puerta(mundo, monkeypatch):
    """Una puerta de juguete: escribe en la metadata.db de muestra; `cerrada` simula Calibre abierto."""
    class P:
        cerrada, veces, durante = False, 0, None

    def escribir(plan):
        P.veces += 1
        if P.cerrada:
            raise RuntimeError("Calibre está abierto: ciérralo antes de escribir en la biblioteca")
        for libro, puntos in plan.items():
            poner(mundo, libro, puntos)
        if P.durante:
            P.durante()
    monkeypatch.setattr(valoracion, "_escribir_en_calibre", escribir)
    return P


def test_las_estrellas_de_los_puntos():
    assert [valoracion.estrellas(p) for p in (None, 0, 2, 6, 7, 8, 9, 10)] == [0, 0, 1, 3, 4, 4, 5, 5]


def test_sin_tablas_ni_base_no_falla_y_no_crea_nada(mundo):
    assert valoracion.leer() == {} and valoracion.pendientes() == {} and valoracion.quitadas() == set()
    assert valoracion.pedir(1, 5)["pendiente"] and not mundo.lectura_db.exists()      # simular no escribe


def test_lo_pedido_se_ve_y_se_lleva(mundo, puerta):
    poner(mundo, 2, 8)
    valoracion.pedir(1, 5, origen="yachay", aplicar=True)
    assert valoracion.leer() == {1: {"estrellas": 5, "puntos": 10, "pendiente": True}, 2: {"estrellas": 4, "puntos": 8, "pendiente": False}}
    assert valoracion.llevar()["pendientes"] == {1: 10} and puerta.veces == 0          # sin aplicar, nada
    assert valoracion.llevar(aplicar=True) == {"llevadas": {1: 10}, "pendientes": {}, "motivo": ""}
    assert valoracion.leer()[1] == {"estrellas": 5, "puntos": 10, "pendiente": False}
    valoracion.llevar(aplicar=True)
    assert puerta.veces == 1                                                         # sin nada pedido, la puerta no se abre


def test_con_calibre_abierto_queda_pendiente_y_entra_despues(mundo, puerta):
    puerta.cerrada = True
    valoracion.pedir(1, 3, aplicar=True)
    r = valoracion.llevar(aplicar=True)
    assert r["pendientes"] == {1: 6} and "abierto" in r["motivo"]
    valoracion.observar()
    assert valoracion.leer()[1]["estrellas"] == 3                                     # mirar Calibre no borra lo pedido
    puerta.cerrada = False
    assert valoracion.llevar(aplicar=True)["llevadas"] == {1: 6}


def test_sin_el_ssd_queda_pendiente(mundo, monkeypatch):
    def sin_ssd(plan):
        raise SystemExit(75)
    monkeypatch.setattr(valoracion, "_escribir_en_calibre", sin_ssd)
    valoracion.pedir(1, 3, aplicar=True)
    assert "SSD" in valoracion.llevar(aplicar=True)["motivo"] and valoracion.pendientes() == {1: 6}


def test_si_calibre_cambia_despues_manda_calibre(mundo, puerta):
    valoracion.pedir(1, 5, aplicar=True)
    poner(mundo, 1, 4)
    assert valoracion.leer()[1] == {"estrellas": 2, "puntos": 4, "pendiente": False} and valoracion.pendientes() == {}
    valoracion.observar()
    assert base.valoraciones()[1]["pedida"] is None
    poner(mundo, 1, 0)                     # y volver al valor de antes no revive lo pedido
    assert valoracion.leer() == {}


def test_otra_estrella_mientras_se_lleva_no_se_pierde(mundo, puerta):
    valoracion.pedir(1, 5, aplicar=True)
    puerta.durante = lambda: valoracion.pedir(1, 2, aplicar=True)
    valoracion.llevar(aplicar=True)
    assert valoracion.leer()[1] == {"estrellas": 2, "puntos": 4, "pendiente": False} and puerta.veces == 2     # y se lleva en la misma orden


def test_pedir_lo_que_ya_tiene_deshace_lo_pendiente(mundo, puerta):
    poner(mundo, 1, 9)                     # 4,5 en Calibre se ven como 5
    assert not valoracion.pedir(1, 5, aplicar=True)["pendiente"] and base.valoraciones() == {}
    valoracion.pedir(1, 1, aplicar=True)
    valoracion.pedir(1, 5, aplicar=True)
    assert valoracion.pendientes() == {} and valoracion.leer()[1]["puntos"] == 9


def test_lo_que_no_vale_se_dice(mundo):
    for libro, n, origen in ((1, 6, "base"), (1, -1, "base"), (1, 3, "otra"), (99, 3, "base")):
        with pytest.raises((ValueError, LookupError)):
            valoracion.pedir(libro, n, origen=origen, aplicar=True)
    assert not mundo.lectura_db.exists()


def _claves_zotero(m, etiquetas: dict[str, list[str]]) -> None:
    with sqlite3.connect(m.calibre_db) as c:
        c.executescript("insert into custom_columns values (8, 'zotero_key');"
                        "create table custom_column_8(id integer primary key, book int, value text);"
                        "insert into custom_column_8(book, value) values (1, 'LIBRO000'), (2, 'LIBRO001');")
    with sqlite3.connect(m.zotero_db) as c:
        c.executescript("create table if not exists tags(tagID integer primary key, name text unique);"
                        "create table if not exists itemTags(itemID int, tagID int, type int);")
        for clave, nombres in etiquetas.items():
            for n in nombres:
                c.execute("insert or ignore into tags(name) values (?)", (n,))
                c.execute("insert into itemTags select i.itemID, t.tagID, 0 from items i, tags t where i.key = ? and t.name = ?", (clave, n))


def test_quitada_se_recuerda_hasta_que_zotero_la_quita(mundo, puerta):
    _claves_zotero(mundo, {"LIBRO000": ["⭐⭐⭐⭐", "economía"]})
    poner(mundo, 1, 8)
    valoracion.observar()
    valoracion.pedir(1, 0, aplicar=True)
    valoracion.llevar(aplicar=True)
    assert valoracion.leer() == {} and valoracion.quitadas() == {1}
    valoracion.observar()
    assert valoracion.quitadas() == {1}
    with sqlite3.connect(mundo.zotero_db) as c:
        c.execute("delete from itemTags where tagID = (select tagID from tags where name like '⭐%')")
    valoracion.observar()
    assert valoracion.quitadas() == set()
    assert valoracion.observar() == 0                                                 # al día: no escribe


def test_quitarla_en_calibre_tambien_cuenta_y_ponerla_la_olvida(mundo, puerta):
    _claves_zotero(mundo, {"LIBRO000": ["⭐⭐"]})
    poner(mundo, 1, 4)
    valoracion.observar()
    poner(mundo, 1, 0)
    valoracion.observar()
    assert valoracion.quitadas() == {1}
    poner(mundo, 1, 6)
    valoracion.observar()
    assert valoracion.quitadas() == set()


def test_cada_cambio_entra_en_la_cola_una_vez(mundo, puerta):
    valoracion.pedir(1, 5, origen="nawinchay", aplicar=True)
    valoracion.llevar(aplicar=True)
    c = [x for x in base.cambios_desde(0)["cambios"] if x["tabla"] == "valoraciones"]
    assert [(x["calibre_id"], x["origen"], x["operacion"]) for x in c] == [(1, "nawinchay", "alta")] and c[0]["datos"]["vista"] == 10


def test_una_base_del_esquema_3_gana_la_tabla(mundo):
    base.conectar(escribir=True).close()
    with sqlite3.connect(mundo.lectura_db) as c:
        c.executescript("drop table valoraciones; pragma user_version = 3;")
    assert valoracion.leer() == {}                                                    # leer una base anterior no falla
    valoracion.pedir(1, 2, aplicar=True)
    assert base.valoraciones()[1]["pedida"] == 4


def test_la_orden_de_terminal(mundo, puerta, capsys):
    def correr(*args):
        r = main.main(["estrellas", *args, "--json"])
        return r, json.loads(capsys.readouterr().out)
    assert correr("1", "4")[1]["pendiente"] and not mundo.lectura_db.exists()
    r, d = correr("1", "4", "--origen", "yachay", "--sin-llevar", "--aplicar")
    assert (r, d["antes"], d["estrellas"], d["pendiente"]) == (0, 0, 4, True) and puerta.veces == 0
    puerta.cerrada = True
    r, d = correr("--llevar", "--aplicar")
    assert r == 75 and "abierto" in d["motivo"]
    puerta.cerrada = False
    assert correr("--llevar", "--aplicar")[0] == 0
    assert correr()[1] == {"1": {"estrellas": 4, "puntos": 8, "pendiente": False}}
    assert main.main(["estrellas", "99", "3", "--aplicar"]) == 2 and main.main(["estrellas", "1"]) == 2


def test_el_ciclo_lleva_lo_pendiente(mundo, puerta, capsys):
    valoracion.pedir(1, 5, aplicar=True)
    main.main(["ciclo", "--json"])
    assert json.loads(capsys.readouterr().out)["estrellas"] == 1 and valoracion.pendientes() == {}


# ----------------------------------------------------------------------------------------------- la sincronía con Zotero
GUION = """
import sqlite3, sys
sys.path.insert(0, sys.argv[1])
import sincronizador as s
c = sqlite3.connect(':memory:')
c.executescript('''create table tags(tagID integer primary key, name text unique);
create table itemTags(itemID int, tagID int, type int);
create table items(itemID integer primary key, dateModified, clientDateModified, synced int);
insert into items values (1, '', '', 1);''')
def caso(puntos, etiquetas, quitada):
    c.execute('delete from itemTags')
    for t in etiquetas:
        c.execute('insert or ignore into tags(name) values (?)', (t,))
        c.execute('insert into itemTags select 1, tagID, 0 from tags where name = ?', (t,))
    s.QUITADAS.clear()
    if quitada: s.QUITADAS.add(7)
    p = s.Plan()
    s.plan_pair(p, 7, {'zkey': 'K', 'rating': puntos, 'title': '', 'tags': {'economía'}}, {'itemID': 1, 'typeName': 'book', 'tags_manual': set(etiquetas)})
    for w in p.zot_writes: w(c)
    return sorted(t for (t,) in c.execute('select name from itemTags join tags using (tagID)')), p.cal_writes
print(caso(0, ['⭐⭐⭐', 'mía'], True))
print(caso(0, ['⭐⭐⭐', 'mía'], False))
print(caso(6, ['⭐⭐⭐⭐⭐', 'mía'], False))
print(caso(6, ['mía'], False))
"""


def test_zotero_sigue_a_calibre_y_no_devuelve_lo_quitado(mundo, tmp_path):
    guion = tmp_path / "guion.py"
    guion.write_text(GUION, encoding="utf-8")
    entorno = {**os.environ, "REPORT_TSV": "x", "REPORT_MD": "x", "STATE_JSON": "x", "POLITICA": "zotero"}
    r = subprocess.run([sys.executable, str(guion), str(REPO / "sincronizar-zotero" / "lib")], capture_output=True, text=True, env=entorno)
    assert r.returncode == 0, r.stderr
    assert r.stdout.splitlines() == [
        "(['mía'], [])",                                       # quitada en Calibre: se quita en Zotero y no vuelve
        "(['mía', '⭐⭐⭐'], [('rating', 7, 6)])",                # puesta solo en Zotero: rellena Calibre, como siempre
        "(['mía', '⭐⭐⭐'], [])",                               # manda Calibre, sin tocar las demás etiquetas
        "(['mía', '⭐⭐⭐'], [])"]


# ------------------------------------------------------------------------------------------- con Calibre de verdad, en una muestra
@pytest.mark.skipif(not (shutil.which("calibredb") and shutil.which("calibre-debug")), reason="sin Calibre")
def test_de_punta_a_punta_con_calibre(mundo, tmp_path, monkeypatch):
    biblioteca = tmp_path / "de-verdad"
    biblioteca.mkdir()
    monkeypatch.setenv("CALIBRE_CONFIG_DIRECTORY", str(tmp_path / "config-calibre"))
    subprocess.run(["calibredb", "add", "--empty", "--title", "Muestra", "--with-library", str(biblioteca)], check=True, capture_output=True)
    monkeypatch.setenv("BIBLIOTECA_DIR", str(biblioteca))
    monkeypatch.setenv("CALIBRE_DB", str(biblioteca / "metadata.db"))
    sys.path.insert(0, str(REPO / "lib"))
    import escribir
    monkeypatch.setattr(escribir, "_app_abierta", lambda patron: False)
    for n in (5, 2, 0):
        valoracion.pedir(1, n, aplicar=True)
        r = valoracion.llevar(aplicar=True)
        assert r["motivo"] == "" and valoracion.de_calibre() == {1: n * 2}, r
    assert list((Path(os.environ["PUERTA_RESPALDOS"]) / "estrellas" / "calibre").iterdir())


def test_lo_que_pide_una_ventana_pasa_por_la_orden(mundo, monkeypatch):
    """Biblioteca Studio y Ñawinchay corren la misma orden de terminal que Qillqa, en otro proceso y con su origen."""
    orden = {}

    def correr(args, **_):
        orden["args"] = args[2:]
        return subprocess.CompletedProcess(args, orden["codigo"], '{"estrellas": 4, "pendiente": true, "motivo": "abierto"}', "x\nno existe")
    monkeypatch.setattr(valoracion.subprocess, "run", correr)
    orden["codigo"] = 0
    assert valoracion.desde_ventana(7, 4, "nawinchay")["pendiente"] is True
    assert orden["args"] == ["estrellas", "7", "4", "--origen", "nawinchay", "--aplicar", "--json"]
    orden["codigo"] = 2
    with pytest.raises(RuntimeError, match="no existe"):
        valoracion.desde_ventana(7, 4, "base")
