"""migraciones/pasos/series.py — las series «datafw …» dejan de nombrarse por su procedencia (2026-12-24, Edison).

Una serie de Calibre es un conjunto ordenado con sustento (un curso, un marco legal, un proyecto, una publicación
periódica). «datafw <institución>» decía de dónde vino el archivo, no a qué conjunto pertenece: la institución ya está
en la editorial de cada libro y la carpeta de origen, en el registro de la ingesta. Este paso (1) renombra las series
que sí son conjuntos, sin «datafw»; (2) quita la serie a los documentos sueltos; y (3) ordena por fecha la única
periódica (los informes del INPE). No mueve carpetas ni toca ningún otro campo."""
import re

MUEVE_CARPETAS = False

RENOMBRAR = {
    **{f"datafw congreso - Presupuesto {a}": f"Presupuesto {a} - Debate en el Congreso" for a in range(2022, 2028)},
    "datafw mef - Presupuesto aprobado": "Presupuesto público - Leyes aprobadas",
    "datafw mef - Presupuesto proyecto": "Presupuesto público - Proyectos del Ejecutivo",
    "datafw inei - ENAPRES cuestionarios": "ENAPRES - Cuestionarios",
    "datafw inei - ENAPRES fichas técnicas": "ENAPRES - Fichas técnicas",
    "datafw inei - ENDES fichas técnicas": "ENDES - Fichas técnicas",
    "datafw inei - ENDES programas presupuestales": "ENDES - Programas presupuestales",
    "datafw dhs - Guide to DHS Statistics": "Guide to DHS Statistics",
    "datafw inpe": "INPE - Informe estadístico",
}
MESES = {m: i for i, m in enumerate("enero febrero marzo abril mayo junio julio agosto setiembre octubre noviembre diciembre".split(), 1)}
MESES["septiembre"] = 9


def _datafw(c):
    return c.execute("select s.id, s.name from series s where s.name like 'datafw%' and exists"
                     "(select 1 from books_series_link l where l.series = s.id) order by s.name").fetchall()


def plan(c):
    series = _datafw(c)
    libros = lambda sid: c.execute("select b.id, b.title, b.series_index from books b join books_series_link l on l.book = b.id "
                                   "where l.series = ? order by b.series_index, b.id", (sid,)).fetchall()
    ocupados = {n for (n,) in c.execute("select name from series")}
    renombres, sin_serie, indices = {}, {}, {}
    propuesta = [("serie actual", "libros", "qué pasa", "serie nueva", "libro", "título", "índice")]
    for sid, nombre in series:
        ls = libros(sid)
        nuevo = RENOMBRAR.get(nombre)
        if nuevo:
            if nuevo in ocupados:
                raise SystemExit(f"la serie «{nuevo}» ya existe: se fundirían dos series; revisar antes")
            renombres[nombre] = nuevo
            for b, t, i in ls:
                orden = i
                if nombre == "datafw inpe":   # la periódica: año.mes en vez del orden de llegada
                    m = re.search(r"(20\d{2})\s+(\w+)", t)
                    if m and m.group(2).lower() in MESES:
                        orden = float(f"{m.group(1)}.{MESES[m.group(2).lower()]:02d}")
                        indices[str(b)] = orden
                propuesta.append((nombre, len(ls), "se renombra", nuevo, b, t, orden))
        else:
            for b, t, i in ls:
                sin_serie[str(b)] = ""
                propuesta.append((nombre, len(ls), "deja de ser serie", "", b, t, ""))
    campos = {k: v for k, v in (("series", sin_serie), ("series_index", indices)) if v}
    return ({"campos": campos, "items_renombrar": {"series": renombres}},
            f"{len(series)} series «datafw»: {len(renombres)} se renombran ({sum(1 for f in propuesta[1:] if f[2] == 'se renombra')} libros) "
            f"y {len(series) - len(renombres)} dejan de ser serie ({len(sin_serie)} libros); {len(indices)} índices se ordenan por fecha",
            propuesta)


def verificar(db):
    import sqlite3
    c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    quedan = _datafw(c)
    faltan = [n for n in RENOMBRAR.values() if not c.execute("select 1 from series where name = ?", (n,)).fetchone()]
    c.close()
    return ([f"siguen {len(quedan)} series «datafw» con libros: {[n for _, n in quedan][:5]}"] if quedan else []) + \
           ([f"no quedaron las series nuevas: {faltan[:5]}"] if faltan else [])
