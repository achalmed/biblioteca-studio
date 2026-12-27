"""tests/auditoria/test_auditoria.py — la auditoría de metadatos (M0, 2026-12-27).

Objetivo: fijar las reglas que cuentan (ISBN, normalización, comparación con la línea base) y que la suite corre
  entera contra las bases reales sin escribir en ellas.
Método: funciones puras con casos a mano; la corrida completa abre las bases reales con `mode=ro` (permitido: solo
  lectura) y comprueba que su suma no cambia. Sin las bases en la máquina, esa prueba se salta.
Límite: no comprueba cada cifra contra una biblioteca de juguete.
"""
from __future__ import annotations

import hashlib
import importlib.util
import os
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
os.environ.setdefault("CORE_DIR", str(Path(os.environ.get("DOCS_ROOT") or Path.home() / "Documents") / "core"))
spec = importlib.util.spec_from_file_location("auditoria_main", REPO / "auditoria" / "main.py")
auditoria = importlib.util.module_from_spec(spec)
spec.loader.exec_module(auditoria)


def test_isbn():
    assert auditoria.isbn_valido("9780262232586") and auditoria.isbn_valido("978-0-262-23258-6")
    assert auditoria.isbn_valido("047155359X")
    assert not auditoria.isbn_valido("9780262232587")
    assert not auditoria.isbn_valido("047155359Xisbn:047118117X")


def test_norm_quita_tildes_mayusculas_y_puntuacion():
    assert auditoria.norm("Microeconomía: Teoría, 2.ª ed.") == "microeconomia teoria 2 ed"


def test_comparar_solo_acusa_lo_que_empeora():
    base = {"cifras": {"calibre.libros": 10, "calibre.vacio.sin_idioma": 3, "calibre.titulo.con_anio": 2}}
    actual = {"cifras": {"calibre.libros": 12, "calibre.vacio.sin_idioma": 4, "calibre.titulo.con_anio": 1,
                         "calibre.cifra_nueva": 9}}
    assert auditoria.comparar(actual, base) == ["calibre.vacio.sin_idioma: 3 → 4"]


def test_corre_contra_las_bases_reales_sin_tocarlas():
    db = Path(auditoria.env.CALIBRE_DB)
    if not db.exists():
        pytest.skip("sin metadata.db en esta máquina")
    antes = hashlib.sha256(db.read_bytes()).hexdigest()
    r = auditoria.correr(db, auditoria.env.ZOTERO_DB, auditoria.env.BIBLIOTECA_DIR)
    assert r["cifras"]["calibre.libros"] > 0
    assert r["cifras"]["calibre.vocabulario.etiqueta_fuera"] == 0, r["ejemplos"].get("calibre.vocabulario.etiqueta_fuera")
    assert r["cifras"]["calibre.vocabulario.unidad_docente_fuera"] == 0
    assert hashlib.sha256(db.read_bytes()).hexdigest() == antes
