"""tests/fuentes/test_mesas.py — las mesas de trabajo propias (`lib/mesas.py`, decisiones §9.25).

El nivel A de §9.24 dio la mesa que un escrito ya declara; estas son las que el autor arma a mano cuando lo que estudia
todavía no es el `.bib` de ningún escrito. Se prueban las cuatro entradas (el catálogo, un `.bib`, un manifiesto de
normas, el `fuentes.yml` de un escrito), que simular no escriba, que una mesa no guarde ninguna ruta física y que la
guarda no deje poner las mesas dentro del repo, de Calibre ni de Zotero.

Todo en un mundo de juguete bajo `tmp_path`, con un índice y unos ledgers de juguete: ninguna base real se abre, ni para
leer, y `MESAS_DIR` apunta al temporal, así que el almacén real del autor no se toca.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
CARPETA = "Congreso de la República/Constitucion politica del Peru (10118)"
# las claves del contrato que consumen Ñawinchay y LaTeX Studio (docs/consumidores.md)
CLAVES_CONTRATO = {"orden", "calibre_id", "clave", "clave_zotero", "discrepa_clave", "titulo", "autores", "anio",
                   "archivo", "portada", "uso", "nota", "anexo", "heredado", "fichas", "insertar", "falta"}


def _cargar(nombre, ruta):
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    m = importlib.util.module_from_spec(spec)
    sys.modules[nombre] = m
    spec.loader.exec_module(m)
    return m


@pytest.fixture()
def mundo(tmp_path, monkeypatch):
    """`lib/mesas.py` con `MESAS_DIR` en el temporal, un índice de cuatro libros (dos con el mismo título) y los dos
    ledgers del manifiesto de normas en versión de juguete."""
    biblioteca = tmp_path / "biblioteca"
    (biblioteca / CARPETA).mkdir(parents=True)
    (biblioteca / CARPETA / "Constitucion.pdf").write_bytes(b"%PDF-1.4\n")
    (biblioteca / CARPETA / "cover.jpg").write_bytes(b"\xff\xd8\xff")
    monkeypatch.setenv("MESAS_DIR", str(tmp_path / "mesas"))
    monkeypatch.delenv("XDG_DATA_HOME", raising=False)

    mesas = _cargar("t_mesas", REPO / "lib" / "mesas.py")
    indice = {"biblioteca": str(biblioteca), "libros": {
        "10118": {"titulo": "Constitución política del Perú", "autores": ["Congreso de la República"],
                  "clave": "congresoConstitucionPeru2025", "carpeta": CARPETA,
                  "formatos": [f"{CARPETA}/Constitucion.pdf"], "fichas": []},
        "10131": {"titulo": "Código civil", "autores": ["Congreso de la República"], "clave": "congresoCodigoCivil2015",
                  "carpeta": "Congreso de la República/Codigo civil (10131)", "formatos": [], "fichas": []},
        "9001": {"titulo": "Economía regional", "autores": ["Quispe, Ana"], "clave": "quispeEconomiaRegional2020",
                 "carpeta": "Quispe, Ana/Economia regional (9001)", "formatos": [], "fichas": []},
        "9002": {"titulo": "Economía regional", "autores": ["Mamani, Luis"], "clave": "mamaniEconomiaRegional2021",
                 "carpeta": "Mamani, Luis/Economia regional (9002)", "formatos": [], "fichas": []}}}
    monkeypatch.setattr(mesas, "_indice", lambda: indice)

    ingesta = tmp_path / "ingesta.tsv"
    ingesta.write_text(
        "fecha\tsha256\torigen\ttitulo\tcalibre_id\tzotero_key\testado\n"
        "2026-09-02\taaa\tmarco_legal/01/constitucion_2025.pdf\tConstitución (del ledger)\t10118\tKEY1\tarchivado\n"
        "2026-09-02\tbbb\tmarco_legal/02/codigo_civil.pdf\tCódigo civil (del ledger)\t10131\tKEY2\tcatalogado\n"
        "2026-09-02\tccc\tmarco_legal/03/ley_retirada.pdf\tLey retirada\t7777\tKEY3\tretirado\n"
        "2026-09-02\tddd\tmarco_legal/04/ley_fantasma.pdf\tLey que ya no está\t6666\tKEY4\tcatalogado\n",
        encoding="utf-8")
    descargas = tmp_path / "descargas.tsv"
    descargas.write_text("fecha\tsha256\tarchivo\n2026-09-02\tbbb\tcodigo_civil.pdf\n", encoding="utf-8")
    monkeypatch.setattr(mesas, "_rutas_ledgers", lambda: (ingesta, descargas))
    return mesas, tmp_path, indice


def _manifiesto(tmp_path) -> Path:
    """Un manifiesto de normas como los de `manifiestos/marco_legal/`: dato de descarga, sin `calibre_id`."""
    p = tmp_path / "manifiesto.tsv"
    p.write_text(
        "carpeta\tarchivo\turl\tfuente\tnota\n"
        "01\tconstitucion_2025.pdf\thttps://x/1\tSPIJ-MINJUS\t21a edición oficial\n"
        "02\tcodigo_civil.pdf\thttps://x/2\tSPIJ-MINJUS\t16a edición oficial\n"
        "03\tley_retirada.pdf\thttps://x/3\tCongreso\tretirada del acervo\n"
        "04\tley_fantasma.pdf\thttps://x/4\tCongreso\tcatalogada y ya no está\n"
        "05\tsin_descargar.pdf\thttps://x/5\tCongreso\ttodavía no se baja\n", encoding="utf-8")
    return p


# ------------------------------------------------------------------------------------------- las cuatro entradas
def test_del_catalogo_entra_lo_elegido_y_lo_demas_se_informa(mundo):
    """La primera entrada: lo que el autor seleccionó en el catálogo de Biblioteca Studio."""
    mesas, _tmp, _ind = mundo
    dentro, fuera = mesas.desde_ids(["10118", "10131", "404", "no-es-un-numero"])
    assert [o["calibre_id"] for o in dentro] == [10118, 10131]
    assert dentro[0]["clave_bibtex"] == "congresoConstitucionPeru2025", "la clave la da el índice (Zotero manda, §1.6)"
    assert [f["referencia"] for f in fuera] == ["404", "no-es-un-numero"]


def test_del_bib_resuelve_por_la_clave_de_better_bibtex(mundo):
    """Un `.bib` exportado de Zotero: la clave es la de Better BibTeX y la resolución es una búsqueda de diccionario."""
    mesas, tmp, _ind = mundo
    bib = tmp / "zotero.bib"
    bib.write_text("@book{congresoConstitucionPeru2025,\n  title = {Constitución política del Perú},\n}\n", encoding="utf-8")
    dentro, fuera = mesas.desde_bib(bib)
    assert fuera == [] and [o["calibre_id"] for o in dentro] == [10118]
    assert dentro[0]["nota"] == "", "la clave era la de Zotero: no hay nada que anotar"


def test_del_bib_resuelve_por_el_titulo_cuando_la_clave_es_la_del_manifiesto(mundo):
    """El `.bib` que genera el manifiesto de un escrito trae sus propias claves y ninguna resuelve (las 6 fuentes del
    informe del Senado, 2026-12-01). Entonces manda el título exacto, y la obra entra diciendo por dónde entró."""
    mesas, tmp, _ind = mundo
    bib = tmp / "escrito.bib"
    bib.write_text("@book{congreso2025constitucion,\n  title = {Constitución política del Perú},\n}\n", encoding="utf-8")
    dentro, fuera = mesas.desde_bib(bib)
    assert fuera == [] and [o["calibre_id"] for o in dentro] == [10118]
    assert dentro[0]["clave_bibtex"] == "congresoConstitucionPeru2025", "se guarda la de Zotero, no la del .bib"
    assert "por el título" in dentro[0]["nota"] and "congreso2025constitucion" in dentro[0]["nota"]


def test_del_bib_no_elige_entre_dos_obras_con_el_mismo_titulo(mundo):
    """Emparejar un título exacto no es adivinar; adivinar sería elegir una de dos. Con dos candidatas, se informa."""
    mesas, tmp, _ind = mundo
    bib = tmp / "ambiguo.bib"
    bib.write_text("@book{alguien2020,\n  title = {Economía regional},\n}\n"
                   "@book{otro2021,\n  title = {Una obra que no existe},\n}\n", encoding="utf-8")
    dentro, fuera = mesas.desde_bib(bib)
    assert dentro == []
    assert "2 obras llevan ese mismo título" in fuera[0]["porque"]
    assert "ningún título coincide" in fuera[1]["porque"]


def test_del_manifiesto_el_puente_es_el_nombre_del_archivo(mundo):
    """Un manifiesto de normas no lleva `calibre_id`: el puente al libro es el nombre del archivo en `ingesta.tsv` (o
    su sha256 por el ledger de descargas). El título y la clave los manda la biblioteca, no el ledger."""
    mesas, tmp, _ind = mundo
    dentro, _fuera = mesas.desde_manifiesto(_manifiesto(tmp))
    assert [o["calibre_id"] for o in dentro] == [10118, 10131]
    assert dentro[0]["titulo"] == "Constitución política del Perú", "el título de la biblioteca, no el del ledger"
    assert dentro[0]["clave_bibtex"] == "congresoConstitucionPeru2025"
    assert "SPIJ-MINJUS" in dentro[0]["nota"] and "21a edición oficial" in dentro[0]["nota"]


def test_del_manifiesto_lo_que_no_esta_catalogado_se_informa_y_no_entra(mundo):
    """Una norma que el manifiesto declara y la biblioteca no tiene es trabajo del Método Documental, no una cita. Y una
    retirada no entra en una mesa aunque el ledger le recuerde su número."""
    mesas, tmp, _ind = mundo
    dentro, fuera = mesas.desde_manifiesto(_manifiesto(tmp))
    assert 7777 not in [o["calibre_id"] for o in dentro], "una norma retirada no vuelve por la puerta de atrás"
    porques = {f["referencia"]: f["porque"] for f in fuera}
    assert "Método Documental" in porques["sin_descargar.pdf"]
    assert "Método Documental" in porques["ley_retirada.pdf"]
    assert "ya no está en la biblioteca" in porques["ley_fantasma.pdf"], "catalogada en 6666, pero el índice no la tiene"


def test_del_escrito_llegan_el_uso_y_la_nota(mundo):
    """La cuarta entrada: el `fuentes.yml` de un escrito, con el porqué que guardó quien escribe."""
    mesas, tmp, _ind = mundo
    d = tmp / "escritura" / "reports" / "2026-12-01-muestra"
    (d / "fuentes").mkdir(parents=True)
    (d / "fuentes" / "fuentes.yml").write_text(
        "fuentes:\n- calibre_id: 10118\n  clave_bibtex: congreso2025constitucion\n  uso: 'base del análisis'\n"
        "  nota: edición cotejada\n- origen: entrada/suelto.pdf\n  calibre_id: ''\n  titulo: Sin catalogar\n",
        encoding="utf-8")
    dentro, fuera = mesas.desde_escrito(d)
    assert [o["calibre_id"] for o in dentro] == [10118]
    assert dentro[0]["uso"] == "base del análisis" and dentro[0]["nota"] == "edición cotejada"
    assert dentro[0]["clave_bibtex"] == "congreso2025constitucion", "la del escrito: aquí no se corrige su .bib"
    assert "sin calibre_id" in fuera[0]["porque"]


def test_del_escrito_lo_que_no_esta_en_calibre_no_entra(mundo):
    """Pedido del autor (2026-12-01): una mesa es para abrir y leer, así que lo que no se puede abrir no entra —ni lo
    declarado sin `calibre_id` ni lo que lleva número y el índice ya no tiene—. `fuentes` sigue publicándolo con
    `falta: true`, porque su trabajo es decir la verdad sobre el manifiesto; la mesa, no."""
    mesas, tmp, _ind = mundo
    d = tmp / "escritura" / "reports" / "2026-12-01-omitir"
    (d / "fuentes").mkdir(parents=True)
    (d / "fuentes" / "fuentes.yml").write_text(
        "fuentes:\n- calibre_id: 10118\n  titulo: La que sí está\n"
        "- calibre_id: 404\n  titulo: La que se fue de la biblioteca\n"
        "- calibre_id: ''\n  titulo: La que no se ha catalogado\n", encoding="utf-8")
    dentro, fuera = mesas.desde_escrito(d)
    assert [o["calibre_id"] for o in dentro] == [10118]
    porques = [f["porque"] for f in fuera]
    assert "ya no está en la biblioteca" in porques[0] and "sin calibre_id" in porques[1]


def test_el_tipo_de_una_mesa_sale_de_su_entrada(mundo, tmp_path):
    """El tipo agrupa la columna de quien lee (§9.26) y se deduce de por dónde entró la mesa: un manifiesto de normas da
    `normas`, el `fuentes.yml` de un escrito da el que declara su `proyecto.yaml`, y el catálogo o un `.bib`, `lectura`.
    Se deduce, no se pregunta: el autor no debería tener que etiquetar lo que la entrada ya dice."""
    mesas, tmp, _ind = mundo
    d = tmp / "escritura" / "monographs" / "2026-12-02-muestra"
    (d / "fuentes").mkdir(parents=True)
    (d / "proyecto.yaml").write_text("titulo: Muestra\ntipo: monografia\n", encoding="utf-8")
    (d / "fuentes" / "fuentes.yml").write_text("fuentes:\n- calibre_id: 10118\n", encoding="utf-8")
    assert mesas.tipo_de_escrito(d) == "monografia"

    sin_declarar = tmp / "escritura" / "theses" / "2026-12-02-otra"
    (sin_declarar / "fuentes").mkdir(parents=True)
    (sin_declarar / "proyecto.yaml").write_text("titulo: Sin tipo\n", encoding="utf-8")
    assert mesas.tipo_de_escrito(sin_declarar) == "tesis", "sin declararlo, lo da su familia de carpetas"

    class Orden:                 # lo que arma la CLI, sin pasar por argparse
        ids = bib = manifiesto = escrito = tipo = ""
    o = Orden(); o.manifiesto = str(_manifiesto(tmp))
    assert mesas._entrada(o)["tipo"] == "normas"
    o = Orden(); o.ids = "10118"
    assert mesas._entrada(o)["tipo"] == "lectura"
    o = Orden(); o.ids = "10118"; o.tipo = "informe"
    assert mesas._entrada(o)["tipo"] == "informe", "--tipo manda sobre lo deducido"


def test_el_tipo_se_guarda_y_se_lista(mundo):
    """Lo que lee la columna: `mesas` publica el tipo de cada mesa, y un tipo fuera del vocabulario no se guarda."""
    mesas, tmp, _ind = mundo
    obras, _f = mesas.desde_ids(["10118"])
    mesas.crear("normas-del-proyecto", "Normas", obras, origen="manifiesto", tipo="normas", aplicar=True)
    mesas.crear("inventado", "Inventado", obras, tipo="loquesea", aplicar=True)
    por_mesa = {m["mesa"]: m["tipo"] for m in mesas.listar()}
    assert por_mesa["normas-del-proyecto"] == "normas"
    assert por_mesa["inventado"] == "", "un tipo que no está en TIPOS no entra"
    assert "tipo: normas" in (tmp / "mesas" / "normas-del-proyecto.yml").read_text(encoding="utf-8")


def test_un_manifiesto_sin_cabecera_se_lee_igual(mundo, tmp_path):
    """`manifiestos/marco_legal/manifiesto.tsv` lleva cabecera y sus parciales no: su primera línea ya es dato, con las
    mismas cinco columnas. Si se leyera como cabecera se perdería esa norma sin decir nada."""
    mesas, tmp, _ind = mundo
    sin_cabecera = tmp / "parcial.tsv"
    sin_cabecera.write_text("01\tconstitucion_2025.pdf\thttps://x/1\tSPIJ-MINJUS\t21a edición oficial\n"
                            "02\tcodigo_civil.pdf\thttps://x/2\tSPIJ-MINJUS\t16a edición\n", encoding="utf-8")
    dentro, _fuera = mesas.desde_manifiesto(sin_cabecera)
    assert [o["calibre_id"] for o in dentro] == [10118, 10131], "las dos filas, incluida la primera"


def _escrito_que_declara(tmp, familia, nombre, entradas):
    """Un escrito con su `fuentes.yml`, para que haya un porqué que heredar."""
    d = tmp / "escritura" / familia / nombre
    (d / "fuentes").mkdir(parents=True)
    (d / "proyecto.yaml").write_text(f"titulo: {nombre}\n", encoding="utf-8")
    cuerpo = "fuentes:\n" + "".join(f"- calibre_id: {cid}\n  uso: '{uso}'\n" for cid, uso in entradas)
    (d / "fuentes" / "fuentes.yml").write_text(cuerpo, encoding="utf-8")
    return d


def test_una_mesa_del_catalogo_hereda_el_porque_ya_escrito(mundo, monkeypatch):
    """Pedido del autor por Ñawinchay (2026-12-02): `--ids` era la única entrada que perdía el porqué, y para muchas obras
    ya está escrito en el `fuentes.yml` de algún escrito. Entra con él y con `heredado`, que dice de dónde salió: así no
    parece escrito a mano para esta mesa."""
    mesas, tmp, _ind = mundo
    monkeypatch.setenv("WRITING_DIR", str(tmp / "escritura"))
    _escrito_que_declara(tmp, "reports", "2026-11-03-pae", [(10118, "Norma analizada: arts. 1 a 14")])
    dentro, _fuera = mesas.desde_ids(["10118", "10131"])
    assert dentro[0]["uso"] == "Norma analizada: arts. 1 a 14"
    assert dentro[0]["heredado"] == "reports/2026-11-03-pae"
    assert dentro[1]["uso"] == "" and dentro[1]["heredado"] == "", "lo que nadie declaró no se inventa"


def test_el_porque_en_disputa_no_se_elige_por_el_autor(mundo, monkeypatch):
    """Dos escritos que declaran la misma obra con porqués distintos: la obra entra SIN porqué y la disputa sale en el
    plan. Elegir uno sería ponerle al autor, en esta mesa, una razón que escribió para otro trabajo."""
    mesas, tmp, _ind = mundo
    monkeypatch.setenv("WRITING_DIR", str(tmp / "escritura"))
    _escrito_que_declara(tmp, "reports", "2026-11-03-pae", [(10118, "Norma analizada: arts. 1 a 14")])
    _escrito_que_declara(tmp, "monographs", "2026-09-29-parrafo", [(10118, "Fuente de contraste")])
    dentro, _f = mesas.desde_ids(["10118"])
    assert dentro[0]["uso"] == "" and dentro[0]["heredado"] == ""
    assert sorted(dentro[0]["_disputa"]) == ["Fuente de contraste", "Norma analizada: arts. 1 a 14"]
    plan = mesas.crear("en-disputa", "En disputa", dentro, aplicar=True)
    assert plan["heredadas"] == 0 and plan["en_disputa"][0]["calibre_id"] == 10118
    guardada = (tmp / "mesas" / "en-disputa.yml").read_text(encoding="utf-8")
    assert "_disputa" not in guardada, "la disputa es del plan, no del YAML"


def test_el_porque_del_escrito_al_que_sirve_la_mesa_manda(mundo, monkeypatch):
    """Si la mesa sirve a un escrito y ese escrito declara la obra, su porqué gana aunque otro declare otra cosa: no hay
    disputa cuando hay contexto."""
    mesas, tmp, _ind = mundo
    monkeypatch.setenv("WRITING_DIR", str(tmp / "escritura"))
    _escrito_que_declara(tmp, "reports", "2026-11-03-pae", [(10118, "Norma analizada: arts. 1 a 14")])
    _escrito_que_declara(tmp, "monographs", "2026-09-29-parrafo", [(10118, "Fuente de contraste")])
    dentro, _f = mesas.desde_ids(["10118"], escrito="escritura/monographs/2026-09-29-parrafo")
    assert dentro[0]["uso"] == "Fuente de contraste"
    assert dentro[0]["heredado"] == "monographs/2026-09-29-parrafo"


def test_heredar_rellena_lo_vacio_y_no_pisa_lo_escrito_a_mano(mundo, monkeypatch):
    """La orden para una mesa que ya existe (las armadas con `--ids` antes de que esto existiera, y las de un manifiesto
    de normas). Solo rellena lo vacío, y simula sin `--aplicar`."""
    mesas, tmp, _ind = mundo
    monkeypatch.setenv("WRITING_DIR", str(tmp / "escritura"))
    _escrito_que_declara(tmp, "reports", "2026-11-03-pae", [(10118, "Norma analizada: arts. 1 a 14"),
                                                            (10131, "Supletorio")])
    mesas.crear("normas", "Normas", [mesas._obra(10118), mesas._obra(10131, uso="lo escribí yo")],
                origen="manifiesto", tipo="normas", aplicar=True)
    plan = mesas.heredar("normas")
    assert plan["heredadas"] == 1 and plan["aplicado"] is False
    assert not (o := mesas.leer("normas")["obras"])[0].get("uso"), "simular no escribió"
    mesas.heredar("normas", aplicar=True)
    o = mesas.leer("normas")["obras"]
    assert o[0]["uso"] == "Norma analizada: arts. 1 a 14" and o[0]["heredado"] == "reports/2026-11-03-pae"
    assert o[1]["uso"] == "lo escribí yo" and not o[1].get("heredado"), "lo escrito a mano no se pisa"


def test_decir_de_que_escrito_se_quiere_el_porque_deshace_la_disputa(mundo, monkeypatch):
    """`--de` hace más falta de lo que parecía: medido sobre las mesas del autor, 36 obras tenían porqués distintos en dos
    o más escritos —12 de las 19 de la mesa de derechos de los estudiantes—, así que sin decir de cuál la herencia casi no
    daba nada. Diciéndolo, esas 12 pasaron a 0 en disputa y 13 heredadas."""
    mesas, tmp, _ind = mundo
    monkeypatch.setenv("WRITING_DIR", str(tmp / "escritura"))
    _escrito_que_declara(tmp, "reports", "2026-11-03-pae", [(10118, "Norma analizada: arts. 1 a 14")])
    _escrito_que_declara(tmp, "monographs", "2026-09-29-parrafo", [(10118, "Fuente de contraste")])
    mesas.crear("normas", "Normas", [mesas._obra(10118)], origen="manifiesto", tipo="normas", aplicar=True)
    assert mesas.heredar("normas")["heredadas"] == 0, "sin decir de cuál, no se elige"
    plan = mesas.heredar("normas", de="reports/2026-11-03-pae", aplicar=True)
    assert plan["heredadas"] == 1 and plan["en_disputa"] == []
    o = mesas.leer("normas")["obras"][0]
    assert o["uso"] == "Norma analizada: arts. 1 a 14" and o["heredado"] == "reports/2026-11-03-pae"


def test_sin_heredar_deja_la_mesa_como_antes(mundo, monkeypatch):
    """La herencia se puede apagar: una lista de lectura nueva no siempre quiere el porqué que otro trabajo le puso."""
    mesas, tmp, _ind = mundo
    monkeypatch.setenv("WRITING_DIR", str(tmp / "escritura"))
    _escrito_que_declara(tmp, "reports", "2026-11-03-pae", [(10118, "Norma analizada")])
    dentro, _f = mesas.desde_ids(["10118"], heredar=False)
    assert dentro[0]["uso"] == "" and dentro[0]["heredado"] == ""


def test_una_mesa_ilegible_sale_en_la_lista_con_su_error(mundo):
    """Lo halló Ñawinchay escribiendo un YAML a mano: la mesa simplemente no existía, sin aviso en ninguna parte. Un
    archivo editable a mano se rompe a mano, así que la lista lo dice en vez de saltárselo."""
    mesas, tmp, _ind = mundo
    obras, _f = mesas.desde_ids(["10118"], heredar=False)
    mesas.crear("buena", "La buena", obras, aplicar=True)
    (tmp / "mesas" / "rota.yml").write_text("obras: [\n  - calibre_id: 1\n", encoding="utf-8")
    por_mesa = {m["mesa"]: m for m in mesas.listar()}
    assert por_mesa["buena"]["error"] == ""
    assert "rota" in por_mesa, "una mesa rota no desaparece"
    assert por_mesa["rota"]["error"] and por_mesa["rota"]["obras"] == 0


# --------------------------------------------------------------------------------------- simular, no pisar, guardar
def test_simular_no_escribe_nada(mundo):
    """Simular es la regla (normativa 5.10): sin `--aplicar` la mesa no existe en el disco."""
    mesas, tmp, _ind = mundo
    obras, _f = mesas.desde_ids(["10118"])
    plan = mesas.crear("normas", "Normas", obras)
    assert plan["aplicado"] is False and plan["obras"] == 1
    assert not (tmp / "mesas").exists(), "ni la carpeta se crea al simular"


def test_una_mesa_que_existe_no_se_pisa(mundo):
    """`crear` sobre una mesa que ya existe falla y manda a `anadir`; `--rehacer` la reemplaza y le conserva la fecha
    de creación (no hay respaldo junto a la mesa: la red es simular, y que toda mesa se rehaga con su orden)."""
    mesas, _tmp, _ind = mundo
    obras, _f = mesas.desde_ids(["10118"])
    mesas.crear("normas", "Normas", obras, aplicar=True)
    with pytest.raises(ValueError, match="ya existe"):
        mesas.crear("normas", "Otra cosa", obras)
    otras, _f = mesas.desde_ids(["10131"])
    plan = mesas.crear("normas", "Normas", otras, rehacer=True, aplicar=True)
    assert plan["accion"] == "rehacer"
    guardada = mesas.leer("normas")
    assert [o["calibre_id"] for o in guardada["obras"]] == [10131]
    assert guardada["creada"] == mesas.date.today().isoformat()


def test_anadir_no_duplica_ni_pierde_el_uso(mundo):
    """Lo nuevo va al final, en su orden; lo que ya estaba no se duplica ni pierde el porqué que el autor le puso."""
    mesas, _tmp, _ind = mundo
    mesas.crear("normas", "Normas", [mesas._obra(10118, "k", "Constitución", uso="base del análisis")], aplicar=True)
    nuevas, _f = mesas.desde_ids(["10118", "10131"])
    plan = mesas.anadir("normas", nuevas, aplicar=True)
    assert (plan["anadidas"], plan["ya_estaban"], plan["obras"]) == (1, 1, 2)
    obras = mesas.leer("normas")["obras"]
    assert [o["calibre_id"] for o in obras] == [10118, 10131]
    assert obras[0]["uso"] == "base del análisis", "añadir no pisa lo que ya había"


def test_editar_pone_el_porque_a_mano_y_deja_de_ser_prestado(mundo, monkeypatch):
    """La última puerta que faltaba (§9.28): `anadir` no pisa una obra que ya está y `crear --rehacer` se lleva todos los
    porqués por delante. Un porqué escrito a mano borra `heredado`, o la ventana seguiría diciendo que es de otro escrito."""
    mesas, tmp, _ind = mundo
    monkeypatch.setenv("WRITING_DIR", str(tmp / "escritura"))
    _escrito_que_declara(tmp, "reports", "2026-11-03-pae", [(10118, "Art. 79")])
    obras, _f = mesas.desde_ids(["10118", "10131"])
    mesas.crear("normas", "Normas", obras, origen="catalogo", tipo="normas", aplicar=True)
    assert mesas.leer("normas")["obras"][0].get("heredado") == "reports/2026-11-03-pae"

    plan = mesas.editar("normas", 10118, uso="Arts. 13 a 17", aplicar=True)
    assert plan["cambios"] == {"uso": "Arts. 13 a 17"} and plan["calibre_id"] == 10118
    o = mesas.leer("normas")["obras"]      # un campo vacío no se guarda (YAML terso): se lee con `.get`
    assert o[0]["uso"] == "Arts. 13 a 17" and not o[0].get("heredado"), "escrito a mano: ya no es prestado"
    assert o[1]["calibre_id"] == 10131 and len(o) == 2, "lo demás de la mesa no se toca"


def test_editar_simula_y_no_escribe_cuando_nada_cambia(mundo):
    """Simula como todas; y si el porqué que se pide es el que ya está, no hay nada que escribir."""
    mesas, tmp, _ind = mundo
    obras, _f = mesas.desde_ids(["10118"], heredar=False)
    mesas.crear("normas", "Normas", obras, aplicar=True)
    assert mesas.editar("normas", 10118, uso="algo")["aplicado"] is False
    assert not mesas.leer("normas")["obras"][0].get("uso"), "simular no escribió"
    mesas.editar("normas", 10118, uso="algo", aplicar=True)
    plan = mesas.editar("normas", 10118, uso="algo", aplicar=True)
    assert plan["cambios"] == {} and plan["aplicado"] is False, "pedir lo que ya está no es un cambio"
    assert mesas.editar("normas", 10118, uso="", aplicar=True)["cambios"] == {"uso": ""}, "«» vacía el porqué"


def test_editar_se_niega_con_una_obra_que_no_esta_en_la_mesa(mundo):
    """No añade por la puerta de atrás: para poner una obra está `anadir`."""
    mesas, _tmp, _ind = mundo
    obras, _f = mesas.desde_ids(["10118"], heredar=False)
    mesas.crear("normas", "Normas", obras, aplicar=True)
    with pytest.raises(ValueError, match="no está en la mesa"):
        mesas.editar("normas", 10131, uso="algo")
    with pytest.raises(ValueError, match="no es un número"):
        mesas.editar("normas", "diez mil", uso="algo")


def test_el_porque_escrito_a_mano_sobrevive_a_heredar(mundo, monkeypatch):
    """Lo que el autor escribe manda sobre lo que declaró cualquier escrito, también después."""
    mesas, tmp, _ind = mundo
    monkeypatch.setenv("WRITING_DIR", str(tmp / "escritura"))
    _escrito_que_declara(tmp, "reports", "2026-11-03-pae", [(10118, "Art. 79")])
    obras, _f = mesas.desde_ids(["10118"], heredar=False)
    mesas.crear("normas", "Normas", obras, aplicar=True)
    mesas.editar("normas", 10118, uso="lo que de verdad me importa", aplicar=True)
    mesas.heredar("normas", aplicar=True)
    o = mesas.leer("normas")["obras"][0]
    assert o["uso"] == "lo que de verdad me importa" and not o.get("heredado")


def test_quitar_y_borrar_simulan(mundo):
    """Las dos órdenes que destruyen también simulan por omisión."""
    mesas, _tmp, _ind = mundo
    obras, _f = mesas.desde_ids(["10118", "10131"])
    mesas.crear("normas", "Normas", obras, aplicar=True)
    assert mesas.quitar("normas", ["10118"])["quitadas"] == 1
    assert len(mesas.leer("normas")["obras"]) == 2, "simular no quitó nada"
    mesas.quitar("normas", ["10118"], aplicar=True)
    assert [o["calibre_id"] for o in mesas.leer("normas")["obras"]] == [10131]
    mesas.borrar("normas")
    assert mesas.leer("normas") is not None, "simular no borró la mesa"
    mesas.borrar("normas", aplicar=True)
    assert mesas.leer("normas") is None


def test_la_mesa_no_guarda_ninguna_ruta_fisica(mundo):
    """Una mesa guarda referencias, no archivos: las rutas las da el índice al leer (como en `fuentes`). Así una mesa
    sigue valiendo cuando un libro cambia de carpeta, y no filtra la máquina de nadie."""
    mesas, tmp, _ind = mundo
    obras, _f = mesas.desde_manifiesto(_manifiesto(tmp))
    mesas.crear("normas", "Normas", obras, aplicar=True)
    texto = (tmp / "mesas" / "normas.yml").read_text(encoding="utf-8")
    assert str(tmp) not in texto and "/biblioteca/" not in texto
    assert ".pdf" not in texto and ".epub" not in texto
    assert "cover.jpg" not in texto


def test_la_carpeta_de_mesas_no_puede_estar_en_el_repo_ni_en_calibre_ni_en_zotero(mundo, monkeypatch):
    """La guarda de la base de lectura (`comprobar_ruta`) más la regla propia: una mesa puede nombrar obras del despacho
    y este repo es público, así que tampoco dentro del repo."""
    mesas, tmp, ind = mundo
    monkeypatch.setenv("BIBLIOTECA_DIR", ind["biblioteca"])
    monkeypatch.setenv("CALIBRE_DB", str(Path(ind["biblioteca"]) / "metadata.db"))
    monkeypatch.setenv("ZOTERO_DIR", str(tmp / "Zotero"))
    monkeypatch.setenv("ZOTERO_DB", str(tmp / "Zotero" / "zotero.sqlite"))
    for prohibida in (REPO / "mesas", Path(ind["biblioteca"]) / "mesas", tmp / "Zotero" / "mesas"):
        monkeypatch.setenv("MESAS_DIR", str(prohibida))
        with pytest.raises(mesas.RutaProhibida):
            mesas.comprobar_carpeta()
    monkeypatch.setenv("MESAS_DIR", str(tmp / "mesas"))
    assert mesas.comprobar_carpeta() == Path(tmp / "mesas").resolve()


# ------------------------------------------------------------------------------------------------------ el contrato
def test_consulta_da_la_mesa_con_la_misma_forma_que_las_fuentes_de_un_escrito(mundo, monkeypatch):
    """Lo que ve Ñawinchay: `consulta.py mesa <slug>` y `consulta.py fuentes <escrito>` devuelven las mismas claves, así
    que quien las pinta no distingue una mesa propia de la mesa de un escrito (decisiones §9.25)."""
    mesas, tmp, ind = mundo
    obras, _f = mesas.desde_ids(["10118", "10131"])
    mesas.crear("normas", "Normas del proyecto", obras, origen="catalogo", aplicar=True)

    consulta = _cargar("t_consulta_mesas", REPO / "lib" / "consulta.py")
    monkeypatch.setattr(consulta, "_indice", lambda: ind)
    monkeypatch.setattr(consulta, "_env", lambda: type("E", (), {"CALIBRE_DB": str(tmp / "no-existe.db")})())

    guardadas = consulta.mesas()
    assert [m["mesa"] for m in guardadas] == ["normas"] and guardadas[0]["obras"] == 2

    mesa = consulta.mesa("normas")
    assert [o["calibre_id"] for o in mesa] == [10118, 10131], "el orden es el que armó el autor"
    assert set(mesa[0]) == CLAVES_CONTRATO
    assert mesa[0]["archivo"].endswith("/Constitucion.pdf") and Path(mesa[0]["archivo"]).is_file()
    assert mesa[0]["portada"].endswith("/cover.jpg")
    assert mesa[1]["archivo"] == "", "en la biblioteca pero sin archivo: se dice, no se esconde"
    assert mesa[0]["insertar"] == "\\parencite{congresoConstitucionPeru2025}"
    assert mesa[0]["fichas"] == 0, "una mesa que no sirve a un escrito no tiene fichas que contar"
    with pytest.raises(LookupError):
        consulta.mesa("no-existe")
