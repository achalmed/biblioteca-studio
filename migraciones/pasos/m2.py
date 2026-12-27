"""migraciones/pasos/m2.py — M2: el tipo documental en su columna (cierra P3b; `docs/decisiones.md` §2.20).

`#clasificador` es la unidad docente (12 valores). Lo que no es docente dice el género del documento, que tiene su
sitio: `#item_type` (el tipo) y `#sub_tipo` (el género dentro del tipo). Este paso no juzga de nuevo ningún libro:
reubica el dato según `vocabulario/unidad_docente.yml` y `vocabulario/etiquetas.yml`.
  1. un valor con destino `#sub_tipo:x` pasa a `#sub_tipo` y `#clasificador` se vacía;
  2. un valor sin destino («Libro», «Normativa», «Informe»…) se vacía solo si `#item_type` ya lo dice (COHERENTE);
  3. las etiquetas de tipo (`organigrama`, `informe_tecnico`, `documento_oficial`) pasan a `#sub_tipo` cuando el libro no
     tiene otro; `tesis` se quita si el tipo ya es Thesis; `documento_oficial` se quita también de lo que es oficial por
     su tipo (ley, sentencia, proyecto de ley);
  4. `#sub_tipo` deja su enumeración heredada (un centenar de valores en inglés, dos en uso) por la del vocabulario.
Lo que se contradice (un «Artículo de revista» que es Book, una «Monografía» que es Thesis) o perdería información (una
etiqueta de tipo en un libro que ya tiene otro subtipo) NO se toca y sale en la propuesta como «revisar a mano».
No mueve carpetas ni toca título, autor, serie o editorial. El lado de Zotero (las mismas etiquetas) es otro paso."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib"))
import vocabulario  # noqa: E402

MUEVE_CARPETAS = False
ARTICULO = {"Journal Article", "Magazine Article", "Newspaper Article", "Conference Paper"}
COHERENTE = {"Libro": {"Book"}, "Artículo de revista": ARTICULO, "Capítulo de libro": {"Book Section", "Encyclopedia Article"},
             "Normativa": {"Statute", "Case", "Bill", "Standard"}, "Informe": {"Report"}}
CON_SERIE = {"Serie", "Número", "Estudios economicos"}   # dicen la colección: se vacían si el libro tiene serie
OFICIAL_POR_TIPO = {"Statute", "Case", "Bill"}
# un subtipo que el tipo desmiente: no se escribe
INCOHERENTE = {("monografia", "Thesis"), ("documento_de_trabajo", "Journal Article"), ("documento_oficial", "Statute"),
               ("documento_oficial", "Case")}
DUDOSO = {"Extracto"}   # «extracto» no es un resumen ejecutivo: a mano
ETIQUETAS_TIPO = ("organigrama", "informe_tecnico", "documento_oficial")   # de la más específica a la menos


def _columna(c, etiqueta):
    i = c.execute("select id from custom_columns where label = ?", (etiqueta,)).fetchone()[0]
    t = f"custom_column_{i}"
    return dict(c.execute(f"select l.book, v.value from books_{t}_link l join {t} v on v.id = l.value"))


def plan(c):
    voc = vocabulario.cargar()
    destino = {k: (v.get("destino") or "") for k, v in voc["unidad_docente"].items() if v.get("estado") == "obsoleta"}
    docentes = [k for k, v in voc["unidad_docente"].items() if v.get("estado") == "vigente"]
    subtipos = [k for k, v in voc["subtipos"].items() if v.get("estado") == "vigente"]
    sub_viejo = {k: v["destino"] for k, v in voc["subtipos"].items() if v.get("estado") == "obsoleta"}
    clasif, sub, tipo = _columna(c, "clasificador"), _columna(c, "sub_tipo"), _columna(c, "item_type")
    con_serie = {b for (b,) in c.execute("select book from books_series_link")}
    con_editorial = {b for (b,) in c.execute("select book from books_publishers_link")}
    etiquetas = {}
    for b, t in c.execute("select l.book, t.name from books_tags_link l join tags t on t.id = l.tag"):
        etiquetas.setdefault(b, set()).add(t)

    campos = {"#clasificador": {}, "#sub_tipo": {}, "tags": {}}
    propuesta = [("libro", "campo", "antes", "después")]
    n = dict(a_subtipo=0, vaciados=0, etiqueta_a_subtipo=0, etiqueta_quitada=0, revisar_clasif=0, revisar_etiqueta=0)

    for b in sorted(set(clasif) | set(sub) | {b for b, ts in etiquetas.items() if ts & {*ETIQUETAS_TIPO, "tesis"}}):
        t, v, ts = tipo.get(b, ""), clasif.get(b), etiquetas.get(b, set())
        final = sub_viejo.get(sub.get(b), sub.get(b))     # el subtipo que ya tiene, en el vocabulario nuevo
        # 1 y 2: la unidad docente que no lo es
        if v in destino:
            d = destino[v]
            if d.startswith("#sub_tipo:"):
                x = d.split(":", 1)[1]
                if v in DUDOSO or (x, t) in INCOHERENTE or (final and final != x):
                    n["revisar_clasif"] += 1
                    propuesta.append((b, "#clasificador (revisar a mano)", v, f"no pasa a «{x}»: el tipo es {t or '—'}" + (f" y ya tiene subtipo {final}" if final else "")))
                else:
                    final = x
                    campos["#clasificador"][str(b)] = None
                    n["a_subtipo"] += 1
                    propuesta.append((b, "#clasificador → #sub_tipo", v, x))
            elif t in COHERENTE.get(v, ()) or (v in CON_SERIE and b in con_serie):
                campos["#clasificador"][str(b)] = None
                n["vaciados"] += 1
                propuesta.append((b, "#clasificador", v, f"(vacío: lo dice {'la serie' if v in CON_SERIE else '#item_type ' + t})"))
            else:
                n["revisar_clasif"] += 1
                propuesta.append((b, "#clasificador (revisar a mano)", v, f"no se vacía: el tipo es {t or '—'}"))
        # 3: las etiquetas de tipo
        quitar = set()
        for e in ETIQUETAS_TIPO:
            if e not in ts:
                continue
            mas_especifica = e == "organigrama" and final == "documento_oficial"   # un organigrama es un documento oficial
            if (final in (None, "", e) or mas_especifica) and (e, t) not in INCOHERENTE and not (e == "documento_oficial" and t in OFICIAL_POR_TIPO):
                if final != e:
                    n["etiqueta_a_subtipo"] += 1
                    propuesta.append((b, "etiqueta → #sub_tipo", e, e))
                final = e
                quitar.add(e)
            elif e == "documento_oficial" and (t in OFICIAL_POR_TIPO or final == "organigrama"):
                quitar.add(e)
                propuesta.append((b, "etiqueta", e, f"(se quita: un {'organigrama' if final == 'organigrama' else t} es oficial por lo que es)"))
            elif e == "documento_oficial" and final and b in con_editorial:
                # decisión del autor (§2.23): «oficial» dice quién lo emite, y eso ya lo dice la editorial. Sin
                # editorial la etiqueta es lo único que lo dice: se queda
                quitar.add(e)
                propuesta.append((b, "etiqueta", e, f"(se quita: el libro ya es {final}; quién lo emite lo dice la editorial)"))
            else:
                n["revisar_etiqueta"] += 1
                propuesta.append((b, "etiqueta (revisar a mano)", e, f"se queda: el libro ya es {final or t}"))
        if "tesis" in ts:
            if t == "Thesis":
                quitar.add("tesis")
                propuesta.append((b, "etiqueta", "tesis", "(se quita: #item_type ya es Thesis)"))
            else:
                n["revisar_etiqueta"] += 1
                propuesta.append((b, "etiqueta (revisar a mano)", "tesis", f"se queda: el tipo es {t or '—'}"))
        if quitar:
            campos["tags"][str(b)] = sorted(ts - quitar)
            n["etiqueta_quitada"] += len(quitar)
        if final != sub.get(b):
            campos["#sub_tipo"][str(b)] = final

    quedan = sorted({v for b, v in clasif.items() if str(b) not in campos["#clasificador"] and v not in docentes})
    enum_sub = json.loads(c.execute("select display from custom_columns where label = 'sub_tipo'").fetchone()[0])["enum_values"]
    enum_cl = json.loads(c.execute("select display from custom_columns where label = 'clasificador'").fetchone()[0])["enum_values"]
    plan_ = {"enum_antes": {"sub_tipo": list(dict.fromkeys(enum_sub + subtipos))},
             "campos": {k: v for k, v in campos.items() if v},
             "enum_despues": {"sub_tipo": subtipos, "clasificador": docentes + quedan}}
    resumen = (f"{n['a_subtipo']} libros pasan su género de #clasificador a #sub_tipo y {n['vaciados']} lo vacían porque el tipo "
               f"o la serie ya lo dicen; {n['etiqueta_a_subtipo']} etiquetas de tipo pasan a #sub_tipo y se quitan "
               f"{n['etiqueta_quitada']} en total; #sub_tipo queda con {len(subtipos)} valores (tenía {len(enum_sub)}) y "
               f"#clasificador con {len(docentes) + len(quedan)} (tenía {len(enum_cl)}). A mano: {n['revisar_clasif']} valores de "
               f"#clasificador que el tipo contradice y {n['revisar_etiqueta']} etiquetas de tipo en libros que ya tienen otro subtipo")
    return plan_, resumen, propuesta
