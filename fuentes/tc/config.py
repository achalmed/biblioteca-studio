# tc/config.py — sentencias del Tribunal Constitucional: del EXPEDIENTE a su PDF en la sede del Tribunal.
#
# Cuarta fuente del sistema documental (2026-12-23, decisiones §9.34). Una sentencia entraba solo por la ingesta, con
# el PDF ya bajado a mano; aquí `main.py traer "STC 0008-2003-AI/TC"` la localiza. La sede publica cada resolución en
# `jurisprudencia/<año en que se publicó>/<expediente>.pdf`: el año de la carpeta NO es el del expediente (el
# 014-2002-AI está en 2003), así que se prueban el del expediente y los siguientes.

NOMBRE = "tc"
DESCRIPCION = "Sentencias del Tribunal Constitucional del Perú (tc.gob.pe/jurisprudencia), por su expediente"
TIPOS = ["sentencia del Tribunal Constitucional"]

BASE = "https://www.tc.gob.pe/jurisprudencia/"
# Cuántos años después del expediente puede haberse publicado la resolución.
ANIOS_DESPUES = 6
# El Tribunal renombró sus procesos y la sede guarda el archivo con una u otra sigla (el 00001-2022-PI está como
# 00001-2022-AI.pdf): se prueban las dos.
SIGLAS = {"PI": "AI", "PA": "AA", "PHC": "HC", "PHD": "HD", "PC": "AC", "PCC": "CC"}

# Un agente de navegador genérico, sin datos de nadie (la regla de las fuentes externas).
USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64; rv:128.0) Gecko/20100101 Firefox/128.0"
TIMEOUT = 30
PAUSA = 0.8
LIMITE_MB = 80
