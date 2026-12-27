"""tests/calibre/test_vocabulario.py — el vocabulario cerrado y su guarda en la puerta (M0, 2026-12-27).

Objetivo: fijar que un valor fuera de `vocabulario/` no entra a Calibre por ninguna de las tres vías de la puerta
  (`calibredb` de Python, `calibredb_escribe`/`calibredb_escribir` de Bash, `set_campos` y las campañas), que uno
  obsoleto pasa con aviso, y que los archivos de `vocabulario/` son coherentes entre sí.
Método: los archivos reales del repo para la coherencia; para la guarda, un `calibredb` falso que anota lo que
  recibe (el `mundo` de test_escribir.py) y un vocabulario de juguete por `VOCABULARIO_DIR`.
Límite: no ejercita la API real de Calibre; `set_campos` se prueba con una API falsa.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "lib"))
import escribir  # noqa: E402
import vocabulario  # noqa: E402

from test_escribir import _bash, mundo  # noqa: E402,F401  (el mundo de juguete de la puerta)

JUGUETE = {
    "etiquetas": "esquema: 1\netiquetas:\n  economia: {rotulo: Economía, faceta: materia, estado: vigente, fuente: local}\n"
                 "  finance: {rotulo: finance, faceta: materia, estado: obsoleta, destino: finanzas, fuente: local}\n"
                 "  finanzas: {rotulo: Finanzas, faceta: materia, estado: vigente, padre: economia, fuente: local}\n"
                 "  \"programa-2026\": {rotulo: programa, faceta: proyecto, estado: revisar, fuente: local}\n",
    "unidad_docente": "esquema: 1\nunidad_docente:\n  sesion: {rotulo: Sesión, estado: vigente}\n"
                      "  \"Informe técnico\": {estado: obsoleta, destino: \"#sub_tipo:informe_tecnico\"}\n",
    "subtipos": "esquema: 1\nsubtipos:\n  informe_tecnico: {rotulo: Informe técnico, estado: vigente}\n",
    "idiomas": "esquema: 1\nidiomas:\n  spa: {rotulo: español, iso639_1: es, babel: spanish, variantes: [es-ES]}\n",
    "editoriales": "esquema: 1\neditoriales:\n  \"Unión Editorial\":\n    variantes: [\"Unión Editorial, S.A.\"]\n",
    "niveles": "esquema: 1\nniveles:\n  pregrado: {rotulo: Pregrado, estado: propuesta}\n",
    "generos": "esquema: 1\ngeneros:\n  \"Informe técnico\": {sub_tipo: informe_tecnico}\n  \"Normativa\": {}\n",
}


@pytest.fixture
def juguete(tmp_path, monkeypatch):
    carpeta = tmp_path / "vocabulario"
    carpeta.mkdir()
    for nombre, texto in JUGUETE.items():
        (carpeta / f"{nombre}.yml").write_text(texto, encoding="utf-8")
    monkeypatch.setenv("VOCABULARIO_DIR", str(carpeta))
    monkeypatch.delenv("VOCABULARIO_MODO", raising=False)
    vocabulario.cargar(fresco=True)
    if "vocabulario_puerta" in sys.modules:
        sys.modules["vocabulario_puerta"].cargar(fresco=True)
    yield carpeta
    monkeypatch.delenv("VOCABULARIO_DIR")
    vocabulario.cargar(fresco=True)
    if "vocabulario_puerta" in sys.modules:
        sys.modules["vocabulario_puerta"].cargar(fresco=True)


def test_los_archivos_del_repo_son_coherentes():
    vocabulario.cargar(fresco=True)
    fallos, notas = vocabulario.verificar()
    assert fallos == [], fallos
    assert notas


def test_revisar_distingue_vigente_obsoleta_y_desconocida(juguete):
    assert vocabulario.revisar("tags", "economia, finanzas") == ([], [])
    assert vocabulario.revisar("tags", ["programa-2026"]) == ([], [])          # por revisar: se admite callada
    errores, avisos = vocabulario.revisar("tags", "economia, finance, Finanzas públicas")
    assert len(errores) == 1 and "Finanzas públicas" in errores[0]
    assert len(avisos) == 1 and "finanzas" in avisos[0]
    assert vocabulario.revisar("clasificador", "sesion") == ([], [])
    assert vocabulario.revisar("#clasificador", "Informe técnico")[1]            # obsoleta: aviso
    assert vocabulario.revisar("#clasificador", "Sesion")[0]                     # desconocida: error
    errores, _ = vocabulario.revisar("languages", "es-ES")
    assert errores and "«spa»" in errores[0]
    assert vocabulario.revisar("publisher", "Unión Editorial, S.A.")[1]
    assert vocabulario.revisar("publisher", "Una editorial nueva") == ([], [])   # lista abierta
    assert vocabulario.revisar("#ko_status", "lo que sea") == ([], [])           # campo no gobernado


def test_de_args_saca_lo_gobernado_de_cada_orden(juguete):
    assert vocabulario.de_args("add", ["--title", "t", "--tags", "economia, x", "--languages", "spa", "a.pdf"]) \
        == {"tags": ["economia, x"], "languages": ["spa"]}
    assert vocabulario.de_args("set_metadata", ["7", "--field", "#clasificador:sesion", "-f", "tags:economia",
                                                "--field=publisher:Alianza", "--field", "title:Uno: dos"]) \
        == {"#clasificador": ["sesion"], "tags": ["economia"], "publisher": ["Alianza"]}
    assert vocabulario.de_args("set_custom", ["clasificador", "7", "tema"]) == {"#clasificador": ["tema"]}
    assert vocabulario.de_args("set_custom", ["zotero_key", "7", "ABCD1234"]) == {}
    assert vocabulario.de_args("backup_metadata", []) == {}


def test_de_plan_lee_planes_y_campanas(juguete):
    assert vocabulario.de_plan({"tags": {"1": ["economia"], "2": ["x"]}, "#ko_status": {"1": "leyendo"}}) \
        == {"tags": [["economia"], ["x"]]}
    campana = {"campos": {"#clasificador": {"3": "sesion"}}, "items_renombrar": {"tags": {"finance": "finanzas"}},
               "enum_despues": {"#clasificador": ["sesion"]}}
    assert vocabulario.de_plan(campana) == {"#clasificador": ["sesion"], "tags": ["finanzas"]}


def test_calibredb_de_python_niega_lo_desconocido_y_no_llama(juguete, mundo, monkeypatch):
    tmp, bib, _zot, env = mundo
    monkeypatch.setenv("PATH", env["PATH"])
    monkeypatch.setenv("PUERTA_CALIBRE", "abierta")
    with pytest.raises(escribir.PuertaCerrada, match="inventada"):
        escribir.calibredb(bib, "add", "--title", "t", "--tags", "economia, inventada", "--empty")
    assert not (tmp / "calibredb.log").exists()
    r = escribir.calibredb(bib, "add", "--title", "t", "--tags", "economia, finance", "--empty")   # obsoleta: pasa
    assert r.returncode == 0 and "--tags economia, finance" in (tmp / "calibredb.log").read_text()
    escribir.calibredb(bib, "list", "--search", "tags:inventada")                                  # leer no se guarda


def test_calibredb_de_bash_niega_con_65(juguete, mundo):
    tmp, bib, _zot, env = mundo
    env = dict(env, VOCABULARIO_DIR=str(juguete), CORE_PYTHON=sys.executable)
    r = _bash(env, f'puerta_calibre_abrir prueba "{bib}"\ncalibredb_escribe set_custom clasificador 1 Inventado || echo "codigo=$?"')
    assert "codigo=65" in r.stdout and "Inventado" in r.stderr
    assert not (tmp / "calibredb.log").exists()
    r = _bash(env, f'puerta_calibre_abrir prueba "{bib}"\ncalibredb_escribe set_custom clasificador 1 sesion\n'
                   f'calibredb_escribir set_metadata 1 --field "tags:nueva etiqueta"')
    assert r.returncode == 65, r.stderr
    registro = (tmp / "calibredb.log").read_text()
    assert "clasificador 1 sesion" in registro and "nueva etiqueta" not in registro


def test_set_campos_y_el_modo_avisar(juguete, mundo, monkeypatch, capsys):
    _tmp, bib, _zot, _env = mundo

    class Api:
        def __init__(self):
            self.backend = type("B", (), {"library_path": str(bib)})()
            self.escrito = {}

        def set_field(self, campo, valores):
            self.escrito[campo] = valores

    monkeypatch.setenv("PUERTA_CALIBRE", "abierta")
    monkeypatch.setenv("PUERTA_BIBLIOTECA", str(bib))
    api = Api()
    with pytest.raises(escribir.PuertaCerrada, match="rara"):
        escribir.set_campos(api, {"tags": {1: ["economia", "rara"]}, "#ko_status": {1: "x"}})
    assert api.escrito == {}
    assert escribir.set_campos(api, {"tags": {1: ["economia"]}, "#ko_status": {1: "x"}}) == 2
    monkeypatch.setenv("VOCABULARIO_MODO", "avisar")
    assert escribir.set_campos(api, {"tags": {1: ["rara"]}}) == 1
    assert "no se niega" in capsys.readouterr().err


def test_volcar_sirve_a_quien_no_tiene_yaml(juguete):
    r = subprocess.run([sys.executable, str(REPO / "lib" / "vocabulario.py"), "volcar"], capture_output=True, text=True,
                       env=dict(os.environ, VOCABULARIO_DIR=str(juguete)))
    assert r.returncode == 0 and "economia" in json.loads(r.stdout)["etiquetas"]


def test_el_rotulo_de_genero_va_a_su_columna_y_no_a_la_unidad_docente(juguete):
    """§2.21: la ingesta nombra el género con un rótulo; al escribir va a `#sub_tipo`, o a ninguna columna si
    `#item_type` ya lo dice. Solo una unidad docente llega a `#clasificador`."""
    assert vocabulario.tipo_documental("Informe técnico") == {"#sub_tipo": "informe_tecnico"}
    assert vocabulario.tipo_documental("Normativa") == {}
    assert vocabulario.tipo_documental("sesion") == {"#clasificador": "sesion"}
    assert vocabulario.tipo_documental("Cosa rara") is None
    assert vocabulario.rotulos() == ["sesion", "Informe técnico", "Normativa"]
    assert escribir.campos_de_tipo("Informe técnico") == ["--field", "#sub_tipo:informe_tecnico"]
    assert escribir.campos_de_tipo("Normativa") == []
    assert escribir.campos_de_tipo("Cosa rara", "Informe técnico") == ["--field", "#sub_tipo:informe_tecnico"]
    assert escribir.campos_de_tipo("Cosa rara") == []
    assert escribir.rotulo_conocido("sesion") and not escribir.rotulo_conocido("Cosa rara")


def test_ningun_escritor_de_la_ingesta_escribe_el_genero_en_la_unidad_docente():
    """Lo que hizo que P3b se deshiciera: un `#clasificador:` literal en un escritor. Solo la puerta lo arma."""
    culpables = []
    for ruta in [*(REPO / "ingesta").rglob("*.py"), *(REPO / "lib").glob("*.py"), *(REPO / "catalogacion").rglob("*.sh")]:
        if ruta.name in ("vocabulario.py", "escribir.py"):
            continue
        for n, linea in enumerate(ruta.read_text(encoding="utf-8").splitlines(), 1):
            if "#clasificador:" in linea and not linea.lstrip().startswith(("#", "|")):
                culpables.append(f"{ruta.relative_to(REPO)}:{n}")
    assert not culpables, culpables


def test_un_escritor_no_vuelve_a_poner_una_etiqueta_obsoleta():
    """§2.27: la etiqueta que se fue a otra columna se quita; la que tiene otra por destino pasa a ella."""
    voc = escribir._vocabulario().cargar()["etiquetas"]
    obsoletas = {n: str(f.get("destino") or "") for n, f in voc.items() if (f or {}).get("estado") == "obsoleta"}
    vigente = next(n for n, f in voc.items() if (f or {}).get("estado") == "vigente")
    a_columna = [n for n, d in obsoletas.items() if not d or d.startswith("#")]
    assert a_columna and escribir.etiquetas_vigentes(f"{vigente}, " + ", ".join(a_columna) + f", {vigente}") == vigente
    for n, d in obsoletas.items():
        if d and not d.startswith("#"):
            assert escribir.etiquetas_vigentes([n]) == d
    assert escribir.etiquetas_vigentes([]) == ""
