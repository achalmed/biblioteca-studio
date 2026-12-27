"""migraciones/higiene.py — las reglas de higiene de M1, puras y comunes a Calibre y a Zotero.

Con la política vigente («Zotero manda», `docs/decisiones.md` §1.7) el sincronizador no lleva a Zotero un valor que
Zotero ya tiene: una grafía corregida solo en Calibre queda como conflicto para siempre. Por eso `pasos/m1.py` (Calibre)
y `zotero_higiene.py` (Zotero) aplican estas mismas reglas, cada uno a su base. Nada aquí lee ni escribe."""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
import vocabulario  # noqa: E402

DOI_URL = re.compile(r"^https?://(?:dx\.)?doi\.org/", re.I)
DOI = re.compile(r"^10\.\d{4,9}/\S+$")
ISO_ZOTERO = re.compile(r"[a-z]{2}(-[A-Za-z]{2})?")   # lo que el sincronizador da por bueno en Zotero


def etiquetas() -> dict[str, str]:
    """{etiqueta obsoleta: etiqueta vigente}. Las que pasan a una columna («#sub_tipo:…») son de M2 y no están."""
    voc = vocabulario.cargar()["etiquetas"]
    return {k: v["destino"] for k, v in voc.items()
            if v.get("estado") == "obsoleta" and v.get("destino") and not v["destino"].startswith("#")}


def editoriales() -> dict[str, str]:
    """{grafía variante: forma única}."""
    return {var: forma for forma, d in vocabulario.cargar()["editoriales"].items() for var in d.get("variantes") or []}


def idiomas() -> tuple[dict[str, str], dict[str, str]]:
    """({cualquier forma escrita, en minúsculas: clave ISO 639-2}, {clave ISO 639-2: ISO 639-1})."""
    formas, cortos = {}, {}
    for clave, d in vocabulario.cargar()["idiomas"].items():
        cortos[clave] = d["iso639_1"]
        for f in (clave, d["iso639_1"], d.get("rotulo", ""), *(d.get("variantes") or [])):
            if f:
                formas[str(f).lower()] = clave
    return formas, cortos


def _digitos(v: str) -> str:
    return re.sub(r"[^0-9Xx]", "", v or "").upper()


def isbn_valido(v: str) -> bool:
    d = _digitos(v)
    if len(d) == 10 and re.fullmatch(r"\d{9}[\dX]", d):
        return sum((10 - i) * (10 if ch == "X" else int(ch)) for i, ch in enumerate(d)) % 11 == 0
    if len(d) == 13 and d.isdigit():
        return sum(int(ch) * (1 if i % 2 == 0 else 3) for i, ch in enumerate(d)) % 10 == 0
    return False


def isbn13(v: str) -> str | None:
    """El ISBN-13 sin guiones de un ISBN válido; None si no es válido (no se adivina)."""
    if not isbn_valido(v):
        return None
    d = _digitos(v)
    if len(d) == 13:
        return d
    base = "978" + d[:9]
    control = (10 - sum(int(ch) * (1 if i % 2 == 0 else 3) for i, ch in enumerate(base)) % 10) % 10
    return base + str(control)


def doi_limpio(v: str) -> str:
    """El DOI sin el prefijo de URL. Las mayúsculas no se tocan."""
    return DOI_URL.sub("", (v or "").strip())
