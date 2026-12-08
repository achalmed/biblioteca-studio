#!/usr/bin/env python3
# archivar.py — retira el original de la zona de entrada una vez que su copia está en Calibre (idéntica por cmp y
# 'catalogado' en el ledger). Modo «manifiesto» (FD4, por defecto): se borra y queda registrado en el fuentes.yml de su
# proyecto; «enlace»: se sustituye por un enlace simbólico (anterior a FD4); «mover»: solo se borra (zona de aterrizaje).
# Uso: archivar.py <cfg_json> [--aplicar] [--mover] [--solo REGEX]   (REGEX sobre la ruta de origen)
import csv, filecmp, importlib.util, json, os, re, sys
from pathlib import Path
cfg = json.loads(sys.argv[1]); aplicar = "--aplicar" in sys.argv; modo = "mover" if "--mover" in sys.argv else cfg.get("ARCHIVAR_MODO", "manifiesto")
solo_txt = sys.argv[sys.argv.index("--solo") + 1] if "--solo" in sys.argv else ""
solo = re.compile(solo_txt) if solo_txt else None
LED = Path(cfg["LEDGER"]); CIL = Path(cfg["CIL_DIR"]); n = 0
if cfg.get("MANIFIESTO_DIR"):
    sys.path.insert(0, cfg["MANIFIESTO_DIR"]); from lib import manifiesto as MAN   # noqa: E402
else:
    MAN = None
raices_tocadas = set()
_R = Path(__file__).resolve().parents[2] / "lib" / "rutas.py"   # rutas del ledger relativas a DOCS_ROOT (F5)
_s = importlib.util.spec_from_file_location("rutas", _R); R = importlib.util.module_from_spec(_s); _s.loader.exec_module(R)
_E = Path(__file__).resolve().parents[2] / "lib" / "escribir.py"   # la puerta de escritura en Calibre (F2)
_s = importlib.util.spec_from_file_location("escribir", _E); E = importlib.util.module_from_spec(_s); _s.loader.exec_module(E)
rows = list(csv.reader(open(LED, encoding="utf-8"), delimiter="\t"))

# `--solo REGEX` acota la corrida a las filas cuyo origen case, como en `catalogar.py` y, desde §9.29, en
# `identificar`: con 1200 filas en el ledger, archivar «el lote» es retirar también los originales de otras
# sesiones. Si el regex no casa con nada se sale con error en vez de archivar todo, que es el accidente que la
# opción viene a evitar (2026-12-03).
elegidas = [r for r in rows[1:] if len(r) >= 14 and (solo is None or solo.search(r[2]))]
if solo is not None:
    if not elegidas:
        print(f"  [ERROR] ninguna fila del ledger casa con --solo «{solo_txt}»"); sys.exit(1)
    print(f"  {len(elegidas)} fila(s) de {len(rows) - 1} por --solo «{solo_txt}»")

# Calibre renombra la carpeta del libro cuando cambian título o autor: la ruta del ledger (y los enlaces
# que apuntan a ella) caducan. Antes de archivar se refrescan las rutas por id y se reparan los enlaces rotos.
# El refresco se pide POR LOTES de 100 ids: el analizador de búsquedas de Calibre es recursivo y un `id:N or …`
# con los 1220 ids del ledger lo revienta (rc=1 y salida vacía). Como `json.loads(out.stdout or "[]")` convertía
# esa salida vacía en una lista vacía sin lanzar, el fallo pasaba en silencio y NINGUNA ruta se refrescaba desde
# que el ledger pasó de unos 970 ids: así quedaron tres leyes apuntando a la carpeta de autor anterior a su
# canonización («Congreso de la Republica» → «… del Peru»), que `archivar` daba por copia ausente (2026-12-03).
ids = sorted({r[10] for r in elegidas if r[10].isdigit()})
actual = {}
for _i in range(0, len(ids), 100):
    lote = ids[_i:_i + 100]
    out = E.calibredb(cfg["BIBLIOTECA"], "list", "-s", " or ".join(f"id:{i}" for i in lote), "-f", "formats", "--for-machine")
    if out.returncode != 0 or not (out.stdout or "").strip():
        ultima = ((out.stderr or "").strip().splitlines() or [""])[-1]
        print(f"  [WARN] no se refrescaron las rutas de {len(lote)} id(s) desde Calibre (rc={out.returncode}): {ultima}"); continue
    try:
        for b in json.loads(out.stdout):
            fm = [f for f in (b.get("formats") or []) if f.lower().endswith(".pdf")] or (b.get("formats") or [])
            if fm: actual[str(b["id"])] = R.a_texto(fm[0])   # relativa a DOCS_ROOT (F5)
    except Exception as e:
        print(f"  [WARN] no se pudieron refrescar las rutas desde Calibre: {e}")
rep = ref = 0
for r in elegidas:
    if r[10] not in actual: continue
    if r[11] != actual[r[10]]: r[11] = actual[r[10]]; ref += 1
    src = R.resolver(r[2], CIL)
    if src.is_symlink() and not src.exists():          # enlace roto → se vuelve a apuntar a la copia actual
        if aplicar: src.unlink(); os.symlink(R.resolver(r[11], CIL), src)
        rep += 1; print(f"  [↻] enlace {'reparado' if aplicar else 'a reparar'}: {r[2][-70:]}")
if ref: print(f"  {ref} ruta(s) de Calibre {'refrescada(s)' if aplicar else 'por refrescar'} en el ledger")
if rep: print(f"  rutas refrescadas; {rep} enlace(s) roto(s) {'reparado(s)' if aplicar else 'por reparar'}")

# Enlaces rotos hacia la biblioteca en CUALQUIER raíz de entrada (también los de adjuntos en data/): se reapuntan por el id de la carpeta «(NNNN)»
import sqlite3
BIB = Path(cfg["BIBLIOTECA"]); raices = [CIL] + [Path(r) for r in (cfg.get("INBOX_RAICES") or "").split("\n") if r.strip()]
try:
    con = sqlite3.connect(f"file:{BIB / 'metadata.db'}?mode=ro", uri=True); paths = {r[0]: r[1] for r in con.execute("select id, path from books")}; con.close()
except Exception: paths = {}
gen = 0
if solo is not None: print("  barrido de enlaces rotos omitido: la corrida está acotada por --solo")
for root in (() if solo is not None else raices):
    if not root.is_dir(): continue
    for p in root.rglob("*"):
        if not p.is_symlink() or p.exists(): continue
        m = re.search(r"/biblioteca/[^/]+/[^/]+ \((\d+)\)/(.*)$", os.readlink(p))
        if not m or int(m.group(1)) not in paths: continue
        real = BIB / paths[int(m.group(1))]; resto = m.group(2)
        if resto.startswith("data/"): nuevo = real / resto
        else:
            fm = sorted(real.glob("*.pdf")) or sorted(f for f in real.iterdir() if f.is_file() and f.suffix not in (".opf", ".jpg"))
            nuevo = fm[0] if fm else None
        if nuevo and nuevo.exists():
            if aplicar: p.unlink(); os.symlink(nuevo, p)
            gen += 1
if gen: print(f"  {gen} enlace(s) roto(s) hacia la biblioteca {'reapuntado(s)' if aplicar else 'por reapuntar'} por id de libro")
for r in elegidas:
    if r[13] != "catalogado": continue
    # El origen es relativo al CIL, o absoluto si vino de una raíz externa
    # (datafw). En ambos casos el enlace queda EN SU SITIO: nada se mueve.
    src, dst = R.resolver(r[2], CIL), R.resolver(r[11], CIL)
    # Una fila catalogada puede no haber registrado su ruta en Calibre (64 del ledger, de los ensayos del flujo de
    # conocimiento de noviembre): `resolver` devuelve None y el `dst.is_file()` de abajo reventaba con AttributeError,
    # de modo que UNA fila mal registrada impedía archivar todas las demás (2026-12-03).
    if src is None or dst is None:
        print(f"  [WARN] fila del ledger sin ruta de origen o de Calibre: {r[2]}"); continue
    if src.is_symlink() or not src.is_file(): continue
    if not dst.is_file(): print(f"  [WARN] copia de Calibre ausente: {dst}"); continue
    if not filecmp.cmp(src, dst, shallow=False): print(f"  [WARN] difiere del original (¿convertido?): {r[2]}"); continue
    # Zona de aterrizaje: se borra sin manifiesto (el proyecto hace el suyo con --bib). Se compara contra `CIL`, que
    # es la zona de entrada de la configuración, y no contra el nombre del repo: desde que `scripts_for_fuentes` pasó
    # a llamarse `biblioteca-studio` esta comprobación no casaba nunca y un documento de la zona de aterrizaje se
    # registraba en un manifiesto (2026-12-03). Lo que eso rompe no es la publicación —`.gitignore` lleva
    # `entrada/*`, así que nada de ahí llega a git— sino la regla de un manifiesto por PROYECTO: `raiz_de` no tiene
    # regla para `entrada/` y devuelve la carpeta del archivo, y las filas pendientes están repartidas en nueve
    # subcarpetas de lote, así que archivarlas habría dejado un `fuentes.yml` suelto por lote, ninguno de un
    # proyecto. Y no se pierde nada por no registrarlos: el ledger ya guarda origen, sha256 y calibre_id de cada uno,
    # y es la verdad de la procedencia.
    en_entrada = src.is_relative_to(CIL)
    # La simulación dice lo que de verdad va a pasar: en la zona de aterrizaje no se escribe manifiesto.
    efectivo = "borrar (zona de aterrizaje)" if en_entrada and modo == "manifiesto" else modo
    if not aplicar: print(f"  SIM  {r[2]} → {efectivo} → {dst.relative_to(cfg['BIBLIOTECA']) if str(dst).startswith(cfg['BIBLIOTECA']) else dst}"); n += 1; continue
    # PRIMERO el manifiesto, DESPUES el borrado: si registrar falla, el original
    # sigue en su sitio (el 2026-09-11 dos PDF de una tesis se borraron sin quedar
    # registrados porque el orden era el inverso).
    if modo == "manifiesto" and MAN is not None and not en_entrada:
        raiz = MAN.raiz_de(src); MAN.agregar(raiz, MAN.origen_de(raiz, src), int(r[10]), sha=r[1]); raices_tocadas.add(raiz)
    src.unlink()
    if modo == "enlace": os.symlink(dst, src)
    r[13] = "archivado"; n += 1; print(f"  [✓] {efectivo}: {r[2]}")
if aplicar: csv.writer(open(LED, "w", encoding="utf-8", newline=""), delimiter="\t", lineterminator="\n").writerows(rows)
for raiz in sorted(raices_tocadas): print(f"  manifiesto actualizado: {raiz / MAN.config.NOMBRE}")
print(f"[archivar] {n} documento(s) · {'APLICADO' if aplicar else 'simulación'}")
