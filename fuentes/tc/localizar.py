# localizar.py — del EXPEDIENTE de una sentencia del Tribunal Constitucional a la URL de su PDF en la sede.
#
# El mismo contrato de las otras fuentes: `localizar(cita, cfg)` → {url, fuente, …} o {error} diciendo qué se intentó.
# No busca por tema ni por nombre del caso: la referencia es el expediente («STC 0008-2003-AI/TC», «Exp. N.°
# 00001-2022-PI/TC»). Solo acepta una URL que sirve un PDF de verdad (`sirve_pdf`, la comprobación de `congreso`).

import re
from datetime import date

from fuentes.congreso.localizar import sirve_pdf

_RE = re.compile(r"(?<![\d-])(\d{1,5})\s*-\s*((?:19|20)\d{2})\s*-\s*(P?[A-Z]{1,3})\b(?:\s*/\s*TC)?", re.I)
_DE_OTRO = re.compile(r"^\s*(casaci[oó]n|laudo|rtf|resoluci[oó]n|acuerdo)\b", re.I)


def partir(cita):
    """«STC 0008-2003-AI/TC» → ('00008', '2003', 'AI'); None si no nombra un expediente del Tribunal Constitucional (una
    casación o un laudo traen otro número y no son de esta sede)."""
    if _DE_OTRO.match(str(cita or "")):
        return None
    m = _RE.search(str(cita or ""))
    if not m:
        return None
    n, anio, sigla = m.groups()
    return f"{int(n):05d}", anio, sigla.upper()


def expediente(cita):
    """La grafía del expediente: «00008-2003-AI/TC»."""
    p = partir(cita)
    return f"{p[0]}-{p[1]}-{p[2]}/TC" if p else ""


def candidatos(numero, anio, sigla, cfg, hoy=None):
    """Las URL a probar, en orden: el año del expediente y los siguientes, con la sigla dada y con su par."""
    tope = min(int(anio) + cfg.ANIOS_DESPUES, (hoy or date.today()).year)
    pares = {**cfg.SIGLAS, **{v: k for k, v in cfg.SIGLAS.items()}}
    siglas = [sigla] + ([pares[sigla]] if sigla in pares else [])
    return [(f"{cfg.BASE}{a}/{numero}-{anio}-{s}.pdf", a) for a in range(int(anio), tope + 1) for s in siglas]


def localizar(cita, cfg):
    p = partir(cita)
    if not p:
        return {"cita": cita, "error": "no reconozco el expediente (STC 0008-2003-AI/TC)"}
    numero, anio, sigla = p
    intentos = 0
    for url, publicada in candidatos(numero, anio, sigla, cfg):
        intentos += 1
        if sirve_pdf(url, cfg):
            return {"cita": cita, "tipo": "sentencia", "numero": f"{numero}-{anio}-{sigla}", "expediente": expediente(cita),
                    "url": url, "fuente": "tc.gob.pe", "publicada": str(publicada), "intentos": intentos}
    return {"cita": cita, "tipo": "sentencia", "numero": f"{numero}-{anio}-{sigla}", "expediente": expediente(cita),
            "error": f"no está en la sede del Tribunal tras {intentos} direcciones: dé la suya con --url"}
