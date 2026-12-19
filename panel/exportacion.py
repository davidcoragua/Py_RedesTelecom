# Propiedad: Asociación Civil Castillo de Chancay
# Ruc: 20601172420
# Desarrollado por: David Coragua
# Versión: V1.0

"""Exportación a Excel con el formato estándar de los sistemas del castillo (el mismo del Inventario TI).

Pestañas: «Resumen» (indicadores, tablas y gráficos que cambian con los filtros de la misma hoja), «Base consolidada»
(una visita por fila), «Clientes» y «Antenas» con títulos agrupados en dos filas, y «Listas» (oculta, para los filtros).
Los totales del Resumen son fórmulas sobre la base consolidada: al cambiar un filtro, tablas y gráficos se actualizan solos.

EST-DAT-001 A05 (inyección): toda celda de texto que empiece con = + - @ se antepone con ' para que Excel no la ejecute.
"""
from __future__ import annotations

import io
from datetime import date, datetime, timedelta

from nucleo.bd import filas, tabla, vista

from . import metricas
from .metricas import LIMA, sistema_operativo

# Paleta corporativa (la misma del Inventario TI y del ERP)
AZUL_OSC, GRIS, VERDE, AZUL1, AZUL2, AZUL3, TURQ, TEAL, TEAL_OSC = (
    "2D3F54", "52647A", "73CC80", "004C94", "006ECF", "3C93FA", "00D4C6", "0FA69D", "028183")
TODOS = "(Todos)"
DIAS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
PROCEDENCIA = {"local": "Local", "region": "Otra región", "pais": "Extranjero"}
ESTADO = {"autorizado": "Autorizado", "demo": "Demo", "error": "Error", "pendiente": "Pendiente"}

# Base consolidada: (título, ancho)
BASE_COLS = [("Fecha", 12), ("Hora", 8), ("Día", 11), ("Franja horaria", 9), ("Cliente", 28), ("Documento", 16),
             ("Correo", 30), ("Celular", 15), ("Procedencia", 13), ("Lugar", 18), ("Antena", 20), ("Zona", 16),
             ("Sistema", 14), ("Promociones", 12), ("Cliente nuevo", 13), ("Estado", 12)]

# Pestañas de detalle: (grupo, [(campo, título)]); un grupo sin subtítulos es una columna con título en dos filas
COLUMNAS_CLIENTES = [
    ("N°", [("_n", None)]),
    ("DATOS DEL CLIENTE", [("nombre", "NOMBRE"), ("apellido", "APELLIDO"), ("tipo_documento", "TIPO DOC."),
                           ("numero_documento", "N° DOCUMENTO")]),
    ("CONTACTO", [("correo", "CORREO"), ("celular", "CELULAR")]),
    ("PROCEDENCIA", [("procedencia_tipo", "TIPO"), ("procedencia", "LUGAR")]),
    ("VISITAS", [("visitas", "EN EL PERIODO"), ("total_visitas", "TOTAL HISTÓRICO"), ("primera", "PRIMERA"), ("ultima", "ÚLTIMA")]),
    ("CLIENTE DESDE", [("creado", None)]),
    ("PROMOCIONES", [("acepta_promociones", None)]),
    ("DISPOSITIVO", [("sistema", None)]),
]
FECHAS_CLIENTES = {"primera", "ultima", "creado"}
COLUMNAS_ANTENAS = [
    ("N°", [("_n", None)]),
    ("ANTENA", [("nombre", "NOMBRE"), ("zona", "ZONA"), ("mac", "MAC")]),
    ("USO EN EL PERIODO", [("visitas", "CONEXIONES"), ("clientes", "CLIENTES"), ("participacion", "% PARTICIPACIÓN"),
                           ("extranjeros", "EXTRANJEROS"), ("horaPico", "HORA PICO"), ("diaPico", "DÍA PICO")]),
    ("ÚLTIMA CONEXIÓN", [("ultima", None)]),
]


def celda_segura(v):
    if isinstance(v, str) and v[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + v
    return v


def _lima(momento: datetime | None) -> datetime | None:
    """TIMESTAMPTZ → hora de Lima sin zona (Excel no guarda zonas horarias)."""
    return momento.astimezone(LIMA).replace(tzinfo=None) if momento else None


def _celular(v: str | None) -> str:
    v = v or ""
    return f"+51 {v[3:6]} {v[6:9]} {v[9:]}" if v.startswith("+51") and len(v) == 12 else v


# ---------------------------------------------------------------- datos
def _visitas(d: str, h: str) -> list[dict]:
    """Una fila por visita del periodo (hora de Lima), desde la vista del estándar, con si fue su primera visita."""
    return filas(f"""
        SELECT r.FHR_INICIO AS inicio_en, r.COD_TIPO_PROCEDENCIA AS procedencia_tipo, r.NOM_PROCEDENCIA AS procedencia,
               r.EST_VISITA AS estado, r.DES_USER_AGENT AS user_agent, r.ID_VISITANTE AS cliente_id,
               r.NOM_NOMBRES AS nombre, r.NOM_APELLIDOS AS apellido, r.COD_TIPO_DOCUMENTO AS tipo_documento,
               r.NUM_DOCUMENTO AS numero_documento, r.DES_CORREO AS correo, r.NUM_CELULAR AS celular,
               r.FLG_ACEPTA_PROMOCIONES AS acepta_promociones, r.CANT_VISITAS AS total_visitas,
               r.FHR_CREACION_VISITANTE AS creado_en, r.NOM_PUNTO_ACCESO AS antena, r.NOM_ZONA AS zona,
               r.COD_MAC_PUNTO_ACCESO AS antena_mac,
               (SELECT MIN(v2.FHR_INICIO) FROM {tabla("VISITA")} v2
                WHERE v2.ID_VISITANTE = r.ID_VISITANTE AND v2.FLG_ACTIVO = 1) AS primera
        FROM {vista("REGISTRO_VISITA")} r
        WHERE to_char((r.FHR_INICIO AT TIME ZONE 'America/Lima'), 'YYYY-MM-DD') BETWEEN ? AND ?
        ORDER BY r.FHR_INICIO""", (d, h))


def _base(visitas: list[dict]) -> list[list]:
    base = []
    for v in visitas:
        t = _lima(v["inicio_en"])
        antena = v["antena"] or (f"Sin nombre ({v['antena_mac'][-5:]})" if v["antena_mac"] else "Sin antena")
        base.append([t.date(), t.strftime("%H:%M"), DIAS[t.weekday()], t.hour, f"{v['nombre']} {v['apellido']}",
                     f"{v['tipo_documento']} {v['numero_documento']}", v["correo"], _celular(v["celular"]),
                     PROCEDENCIA.get(v["procedencia_tipo"], "Sin dato"), v["procedencia"] or "Sin dato", antena,
                     v["zona"] or "Sin zona", sistema_operativo(v["user_agent"]), "Sí" if v["acepta_promociones"] else "No",
                     "Sí" if v["inicio_en"] == v["primera"] else "No", ESTADO.get(v["estado"], v["estado"])])
    return base


def _clientes(visitas: list[dict]) -> list[dict]:
    por_cliente: dict[int, dict] = {}
    for v in visitas:   # vienen ordenadas por fecha: la última fila de cada cliente es su última visita
        f = por_cliente.setdefault(v["cliente_id"], {**v, "visitas": 0, "primera_p": v["inicio_en"]})
        f.update(visitas=f["visitas"] + 1, ultima_p=v["inicio_en"], procedencia_tipo=v["procedencia_tipo"],
                 procedencia=v["procedencia"], user_agent=v["user_agent"])
    return sorted(por_cliente.values(), key=lambda f: (-f["visitas"], f["apellido"], f["nombre"]))


def _valor_cliente(k: str, f: dict, n: int):
    if k == "_n":
        return n
    if k == "primera":
        return _lima(f["primera_p"]).date()
    if k == "ultima":
        return _lima(f["ultima_p"]).date()
    if k == "creado":
        return _lima(f["creado_en"]).date()
    if k == "procedencia_tipo":
        return PROCEDENCIA.get(f[k])
    if k == "celular":
        return _celular(f[k])
    if k == "acepta_promociones":
        return "SI" if f[k] else "NO"
    if k == "sistema":
        return sistema_operativo(f["user_agent"])
    return f.get(k)


def _valor_antena(k: str, f: dict, n: int):
    if k == "_n":
        return n
    if k == "nombre":
        return f["nombre"] or "Sin nombre"
    if k == "participacion":
        return (f["participacion"] or 0) / 100
    if k == "horaPico":
        return None if f["horaPico"] is None else f"{f['horaPico']:02d}:00"
    if k == "diaPico":
        return None if f["diaPico"] is None else DIAS[(f["diaPico"] - 1) % 7]   # 0 = domingo
    if k == "ultima":
        return _lima(f["ultima"])
    return f.get(k)


# ---------------------------------------------------------------- hoja con títulos agrupados (estilo del portal)
def escribir_hoja(ws, columnas: list, filas: list[dict], valor, fechas: set, fijar: str, formatos: dict | None = None) -> None:
    """Títulos en dos filas (grupo azul arriba, columna dorada abajo), bordes finos, filtros y columnas fijas."""
    from openpyxl.styles import Alignment, Border, Font, NamedStyle, PatternFill, Side
    from openpyxl.utils import get_column_letter

    azul, dorado = PatternFill("solid", fgColor="0F2547"), PatternFill("solid", fgColor="F5ECD6")
    borde = Border(*(Side(style="thin", color="CBD5E1"),) * 4)
    wb = ws.parent
    if "wifi_dato" not in wb.named_styles:          # estilos con nombre: se crean una vez por libro
        wb.add_named_style(NamedStyle("wifi_dato", font=Font(size=10), border=borde))
        wb.add_named_style(NamedStyle("wifi_fecha", font=Font(size=10), border=borde, number_format="DD/MM/YYYY"))
    col = 1
    for grupo, cols in columnas:
        ws.cell(1, col, grupo)
        if cols[0][1] is None:
            ws.merge_cells(start_row=1, start_column=col, end_row=2, end_column=col)
        else:
            ws.merge_cells(start_row=1, start_column=col, end_row=1, end_column=col + len(cols) - 1)
            for j, (_, titulo) in enumerate(cols):
                ws.cell(2, col + j, titulo)
        col += len(cols)
    for fila in (1, 2):
        for c in ws[fila]:
            c.font, c.fill, c.border = Font(bold=True, color="FFFFFF"), azul, borde
            c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    for c in ws[2]:
        if c.coordinate not in ws.merged_cells:
            c.font, c.fill = Font(bold=True, color="0F2547"), dorado
    campos = [k for _, cols in columnas for k, _ in cols]
    for i, f in enumerate(filas, start=3):
        for j, k in enumerate(campos, start=1):
            celda = ws.cell(i, j, celda_segura(valor(k, f, i - 2)))
            celda.style = "wifi_fecha" if k in fechas else "wifi_dato"
            if formatos and k in formatos:
                celda.number_format = formatos[k]
    for j in range(1, len(campos) + 1):
        ancho = max([len(str(ws.cell(r, j).value or "")) for r in range(2, ws.max_row + 1)] + [8])
        ws.column_dimensions[get_column_letter(j)].width = min(ancho + 2, 34)
    ws.freeze_panes = fijar
    ws.auto_filter.ref = f"A2:{get_column_letter(len(campos))}{max(ws.max_row, 2)}"


# ---------------------------------------------------------------- libro completo
def libro_visitas(d: str, h: str, generado_por: str = "") -> bytes:
    from openpyxl import Workbook
    from openpyxl.chart import BarChart, DoughnutChart, LineChart, Reference
    from openpyxl.chart.label import DataLabelList
    from openpyxl.chart.series import DataPoint
    from openpyxl.chart.title import title_maker
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter
    from openpyxl.workbook.defined_name import DefinedName
    from openpyxl.worksheet.datavalidation import DataValidation
    from openpyxl.worksheet.table import Table, TableStyleInfo

    visitas = _visitas(d, h)
    base = _base(visitas)
    clientes = _clientes(visitas)
    antenas = [a for a in metricas.antenas(d, h)["antenas"] if a["visitas"] or a["nombre"]]
    d0, h0 = date.fromisoformat(d), date.fromisoformat(h)

    wb = Workbook()
    res = wb.active
    res.title = "Resumen"
    fill = lambda c: PatternFill("solid", fgColor=c)  # noqa: E731
    fina = Side(style="thin", color="DCE3EC")
    borde = Border(left=fina, right=fina, top=fina, bottom=fina)

    # ---------------------------------------------------------------- base consolidada (tabla de Excel)
    bs = wb.create_sheet("Base consolidada")
    bs.sheet_properties.tabColor = TEAL
    for j, (t, w) in enumerate(BASE_COLS, start=1):
        bs.cell(1, j, t)
        bs.column_dimensions[get_column_letter(j)].width = w
    for fila in base:
        bs.append([celda_segura(v) for v in fila])
    for (c,) in bs.iter_rows(min_row=2, min_col=1, max_col=1):
        c.number_format = "DD/MM/YYYY"
    ultima = max(len(base) + 1, 2)
    if base:
        tabla = Table(displayName="Visitas", ref=f"A1:{get_column_letter(len(BASE_COLS))}{ultima}")
        tabla.tableStyleInfo = TableStyleInfo(name="TableStyleMedium2", showRowStripes=True)
        bs.add_table(tabla)
    bs.freeze_panes = "F2"
    for c in bs[1]:
        c.font = Font(bold=True, color="FFFFFF", size=10)
        c.fill = fill(AZUL_OSC)
        c.alignment = Alignment(vertical="center")
    bs.row_dimensions[1].height = 20

    # rangos con nombre para las fórmulas del Resumen
    col = {t: get_column_letter(j) for j, (t, _) in enumerate(BASE_COLS, start=1)}
    for nombre, t in (("bFecha", "Fecha"), ("bDia", "Día"), ("bFranja", "Franja horaria"), ("bProc", "Procedencia"),
                      ("bLugar", "Lugar"), ("bAntena", "Antena"), ("bSistema", "Sistema"), ("bPromo", "Promociones"),
                      ("bNuevo", "Cliente nuevo")):
        wb.defined_names[nombre] = DefinedName(nombre, attr_text=f"'Base consolidada'!${col[t]}$2:${col[t]}${ultima}")

    # ---------------------------------------------------------------- listas para los filtros (hoja oculta)
    ls = wb.create_sheet("Listas")
    ls.sheet_state = "hidden"
    unicos = lambda i: sorted({f[i] for f in base}, key=str.lower)  # noqa: E731
    listas = {"Procedencia": [p for p in PROCEDENCIA.values() if any(f[8] == p for f in base)],
              "Antena": unicos(10), "Sistema": unicos(12), "Promociones": ["Sí", "No"]}
    rango_lista = {}
    for j, (k, vals) in enumerate(listas.items(), start=1):
        ls.cell(1, j, k)
        for i, v in enumerate([TODOS] + vals, start=2):
            ls.cell(i, j, v)
        rango_lista[k] = f"Listas!${get_column_letter(j)}$2:${get_column_letter(j)}${len(vals) + 2}"

    # ---------------------------------------------------------------- Resumen ejecutivo
    res.sheet_properties.tabColor = AZUL_OSC
    res.sheet_view.showGridLines = False
    res.sheet_view.zoomScale = 90
    for k, w in {"A": 2, "B": 30, "C": 11, "D": 14, "E": 11, "F": 12, "G": 11, "H": 11, "I": 3}.items():
        res.column_dimensions[k].width = w
    for k in "JKLMNOPQRS":
        res.column_dimensions[k].width = 10.5
    res.merge_cells("B1:S1")
    res["B1"] = "Plataforma de Redes y Telecomunicaciones · Portal WiFi «El Rey Invita»"
    res["B1"].font = Font(bold=True, size=18, color="FFFFFF")
    res["B1"].alignment = Alignment(vertical="center", indent=1)
    res.merge_cells("B2:S2")
    res["B2"] = (f"Resumen ejecutivo · del {d0:%d/%m/%Y} al {h0:%d/%m/%Y} · generado el {datetime.now(LIMA):%d/%m/%Y %H:%M}"
                 f"{' por ' + generado_por if generado_por else ''} · {len(base)} visitas de {len(clientes)} clientes")
    res["B2"].font = Font(size=10, color="FFFFFF")
    res["B2"].alignment = Alignment(vertical="center", indent=1)
    for r in (1, 2):
        for c in range(2, 20):
            res.cell(r, c).fill = fill(AZUL_OSC)
    res.row_dimensions[1].height = 34
    res.row_dimensions[2].height = 18

    # filtros (fila 4 títulos, fila 5 desplegables)
    filtros = [("Procedencia", "B"), ("Antena", "D"), ("Sistema", "G"), ("Promociones", "J")]
    res["B3"] = "FILTROS · elige un valor en las celdas celestes; todo el resumen y los gráficos se actualizan"
    res["B3"].font = Font(size=9, color=GRIS, italic=True)
    ref_filtro = {}
    for k, c0 in filtros:
        c1 = get_column_letter(res[c0 + "4"].column + (2 if k == "Antena" else 1))
        res.merge_cells(f"{c0}4:{c1}4")
        res.merge_cells(f"{c0}5:{c1}5")
        res[c0 + "4"] = k.upper()
        res[c0 + "4"].font = Font(bold=True, size=9, color=GRIS)
        celda = res[c0 + "5"]
        celda.value = TODOS
        celda.font = Font(bold=True, size=11, color=AZUL1)
        celda.alignment = Alignment(horizontal="center", vertical="center")
        lado = Side(style="thin", color=AZUL3)
        for cc in range(res[c0 + "5"].column, res[c1 + "5"].column + 1):
            res.cell(5, cc).border = Border(left=lado, right=lado, top=lado, bottom=lado)
            res.cell(5, cc).fill = fill("E8F2FE")
        dv = DataValidation(type="list", formula1=f"={rango_lista[k]}", allow_blank=False, showDropDown=False)
        dv.error, dv.errorTitle = "Elige un valor de la lista.", "Filtro"
        res.add_data_validation(dv)
        dv.add(celda)
        ref_filtro[k] = f"${c0}$5"
    res.row_dimensions[5].height = 22
    # criterios (ocultos en la columna U): «*» = todos
    crit = {}
    for i, (k, _) in enumerate(filtros):
        r = 4 + i
        res[f"U{r}"] = f'=IF({ref_filtro[k]}="{TODOS}","*",{ref_filtro[k]})'
        crit[k] = f"$U${r}"
    res.column_dimensions["U"].hidden = True
    base_crit = f'bProc,{crit["Procedencia"]},bAntena,{crit["Antena"]},bSistema,{crit["Sistema"]},bPromo,{crit["Promociones"]}'
    cuenta = lambda extra="": f"COUNTIFS({base_crit}{extra})"  # noqa: E731

    # tarjetas (filas 7-9)
    kpis = [("TOTAL VISITAS", f"={cuenta()}", AZUL_OSC, "conexiones al WiFi"),
            ("CLIENTES NUEVOS", f'={cuenta(",bNuevo,\"Sí\"")}', AZUL1, "primera visita"),
            ("LOCALES", f'={cuenta(",bProc,\"Local\"")}', AZUL2, "Chancay, Huaral, Huacho, Lima"),
            ("OTRAS REGIONES", f'={cuenta(",bProc,\"Otra región\"")}', TEAL, "del resto del Perú"),
            ("EXTRANJEROS", f'={cuenta(",bProc,\"Extranjero\"")}', GRIS, "de otros países"),
            ("% PROMOCIONES", f'=IFERROR({cuenta(",bPromo,\"Sí\"")}/B8,0)', VERDE, "aceptan promociones")]
    pos = ["B", "D", "F", "J", "L", "N"]
    ancho_k = {"B": "C", "D": "E", "F": "H", "J": "K", "L": "M", "N": "O"}
    for (t, f, c, nota), c0 in zip(kpis, pos):
        c1 = ancho_k[c0]
        for r in (7, 8, 9):
            res.merge_cells(f"{c0}{r}:{c1}{r}")
            for cc in range(res[f"{c0}{r}"].column, res[f"{c1}{r}"].column + 1):
                res.cell(r, cc).fill = fill("FFFFFF")
                res.cell(r, cc).border = Border(left=fina if cc == res[f"{c0}{r}"].column else None,
                                                right=fina if cc == res[f"{c1}{r}"].column else None,
                                                top=Side(style="medium", color=c) if r == 7 else None,
                                                bottom=fina if r == 9 else None)
        res[f"{c0}7"] = t
        res[f"{c0}7"].font = Font(bold=True, size=9, color=GRIS)
        res[f"{c0}8"] = f
        res[f"{c0}8"].font = Font(bold=True, size=22, color=c if c != VERDE else TEAL_OSC)
        if t.startswith("%"):
            res[f"{c0}8"].number_format = "0%"
        res[f"{c0}9"] = nota
        res[f"{c0}9"].font = Font(size=9, color=GRIS)
        for r in (7, 8, 9):
            res[f"{c0}{r}"].alignment = Alignment(indent=1, vertical="center")
    res.row_dimensions[8].height = 32

    def titulo(fila, texto):
        res.merge_cells(f"B{fila}:H{fila}")
        res[f"B{fila}"] = texto
        res[f"B{fila}"].font = Font(bold=True, size=12, color=AZUL_OSC)
        for cc in range(2, 9):
            res.cell(fila, cc).border = Border(bottom=Side(style="medium", color=AZUL2))

    def cabecera(fila, textos):
        for j, t in enumerate([t for t in textos if t]):
            c = res.cell(fila, 2 + j, t)
            c.font = Font(bold=True, size=9, color="FFFFFF")
            c.fill = fill(AZUL_OSC)
            c.alignment = Alignment(horizontal="left" if j == 0 else "center", vertical="center", wrap_text=True)
        res.row_dimensions[fila].height = 26

    def cuerpo(fila, n, ncol):
        for r in range(fila, fila + n):
            for cc in range(2, 2 + ncol):
                c = res.cell(r, cc)
                c.border = borde
                c.font = Font(size=10, bold=cc == 2, color=AZUL_OSC)
                if cc > 2:
                    c.alignment = Alignment(horizontal="center")
                if (r - fila) % 2:
                    c.fill = fill("F5F8FC")

    def fila_total(r, ncol, desde, hasta, porcentajes=()):
        res.cell(r, 2, "Total")
        for cc in range(3, 2 + ncol):
            L = get_column_letter(cc)
            if cc in porcentajes:
                continue
            res.cell(r, cc, f"=SUM({L}{desde}:{L}{hasta})")
        for cc in range(2, 2 + ncol):
            res.cell(r, cc).font = Font(bold=True, size=10, color="FFFFFF")
            res.cell(r, cc).fill = fill(AZUL1)
            res.cell(r, cc).alignment = Alignment(horizontal="left" if cc == 2 else "center")

    def ejes(chart):
        chart.x_axis.delete = False
        chart.y_axis.delete = False
        chart.x_axis.tickLblPos = "low"
        chart.style = 10
        if getattr(chart, "type", None) == "bar" and chart.x_axis.scaling.orientation == "maxMin":
            chart.y_axis.crosses = "max"
        if isinstance(chart.title, str):
            chart.title = title_maker(chart.title)
        if chart.title is not None:
            chart.title.overlay = False
        if chart.legend is not None:
            chart.legend.overlay = False
        if chart.dataLabels is not None:
            for k in ("showCatName", "showSerName", "showLegendKey", "showLeaderLines"):
                setattr(chart.dataLabels, k, False)

    def color_series(chart, colores):
        for s, c in zip(chart.series, colores):
            s.graphicalProperties.solidFill = c
            s.graphicalProperties.line.solidFill = c

    def etiquetas(chart, valor=True, porcentaje=False):
        chart.dataLabels = DataLabelList()
        chart.dataLabels.showVal, chart.dataLabels.showPercent = valor, porcentaje

    def siguiente(fila_fin, fila_ini, chart):
        return max(fila_fin, fila_ini + int(chart.height * 2)) + 2

    fila = 11
    # ---- 1) visitas por día
    dias = [d0 + timedelta(days=i) for i in range((h0 - d0).days + 1)]
    titulo(fila, "Visitas por día")
    cabecera(fila + 1, ["Fecha", "Visitas", "Clientes nuevos", "Con promociones"])
    r0 = fila + 2
    for i, dia in enumerate(dias):
        r = r0 + i
        res.cell(r, 2, dia).number_format = "DD/MM/YYYY"
        res.cell(r, 3, f"={cuenta(f',bFecha,$B{r}')}")
        res.cell(r, 4, f'={cuenta(f",bFecha,$B{r},bNuevo,\"Sí\"")}')
        res.cell(r, 5, f'={cuenta(f",bFecha,$B{r},bPromo,\"Sí\"")}')
    cuerpo(r0, len(dias), 4)
    rt = r0 + len(dias)
    fila_total(rt, 4, r0, rt - 1)
    lc = LineChart()
    lc.title = "Visitas y clientes nuevos por día"
    lc.add_data(Reference(res, min_col=3, max_col=4, min_row=fila + 1, max_row=rt - 1), titles_from_data=True)
    lc.set_categories(Reference(res, min_col=2, min_row=r0, max_row=rt - 1))
    color_series(lc, [AZUL1, TEAL])
    for s in lc.series:
        s.smooth = False
        s.graphicalProperties.line.width = 22000
    lc.y_axis.majorGridlines = None
    lc.x_axis.number_format = "DD/MM"
    ejes(lc)
    lc.legend.position = "b"
    lc.height, lc.width = 7.5, 18
    res.add_chart(lc, f"J{fila}")
    fila = siguiente(rt, fila, lc)

    # ---- 2) por procedencia + top 10 lugares
    titulo(fila, "Visitas por procedencia")
    cabecera(fila + 1, ["Procedencia", "Visitas", "% del total"])
    r0 = fila + 2
    procs = list(PROCEDENCIA.values())
    for i, p in enumerate(procs):
        r = r0 + i
        res.cell(r, 2, p)
        res.cell(r, 3, f"={cuenta(f',bProc,$B{r}')}")
        res.cell(r, 4, f"=IFERROR(C{r}/SUM($C${r0}:$C${r0 + len(procs) - 1}),0)").number_format = "0%"
    cuerpo(r0, len(procs), 3)
    for r in range(r0, r0 + len(procs)):
        res.cell(r, 4).number_format = "0%"
    dn = DoughnutChart()
    dn.title = "Distribución por procedencia"
    dn.add_data(Reference(res, min_col=3, min_row=fila + 1, max_row=r0 + len(procs) - 1), titles_from_data=True)
    dn.set_categories(Reference(res, min_col=2, min_row=r0, max_row=r0 + len(procs) - 1))
    for i, c in enumerate([AZUL3, TEAL, VERDE]):
        pt = DataPoint(idx=i)
        pt.graphicalProperties.solidFill = c
        dn.series[0].dPt.append(pt)
    etiquetas(dn, valor=False, porcentaje=True)
    for k in ("showCatName", "showSerName", "showLegendKey", "showLeaderLines"):
        setattr(dn.dataLabels, k, False)
    dn.holeSize = 55
    dn.legend.position = "r"
    dn.height, dn.width = 7.5, 11
    res.add_chart(dn, f"J{fila}")

    lugares_tot: dict[str, int] = {}
    for f in base:
        lugares_tot[f[9]] = lugares_tot.get(f[9], 0) + 1
    lugares = sorted(lugares_tot, key=lambda x: (-lugares_tot[x], x))[:10]
    fl = r0 + len(procs) + 2
    titulo(fl, "Top 10 lugares de procedencia")
    cabecera(fl + 1, ["Lugar", "Visitas", "Procedencia"])
    rl0 = fl + 2
    tipo_lugar = {f[9]: f[8] for f in base}
    for i, lg in enumerate(lugares):
        r = rl0 + i
        res.cell(r, 2, celda_segura(lg))
        res.cell(r, 3, f"={cuenta(f',bLugar,$B{r}')}")
        res.cell(r, 4, tipo_lugar.get(lg))
    cuerpo(rl0, max(len(lugares), 1), 3)
    if lugares:
        tc = BarChart()
        tc.type = "bar"
        tc.title = "Top 10 lugares"
        tc.add_data(Reference(res, min_col=3, min_row=fl + 1, max_row=rl0 + len(lugares) - 1), titles_from_data=True)
        tc.set_categories(Reference(res, min_col=2, min_row=rl0, max_row=rl0 + len(lugares) - 1))
        color_series(tc, [AZUL2])
        tc.y_axis.majorGridlines = None
        etiquetas(tc)
        tc.x_axis.scaling.orientation = "maxMin"
        ejes(tc)
        tc.legend = None
        tc.height, tc.width = 7.5, 8.8
        res.add_chart(tc, f"P{fila}")
    fila = max(rl0 + len(lugares), fila + 16) + 2

    # ---- 3) por antena
    nombres_antena = listas["Antena"]
    if nombres_antena:
        titulo(fila, "Visitas por antena")
        cabecera(fila + 1, ["Antena", "Visitas", "Clientes nuevos", "Con promociones", "% del total"])
        r0 = fila + 2
        for i, a in enumerate(nombres_antena):
            r = r0 + i
            res.cell(r, 2, celda_segura(a))
            res.cell(r, 3, f"={cuenta(f',bAntena,$B{r}')}")
            res.cell(r, 4, f'={cuenta(f",bAntena,$B{r},bNuevo,\"Sí\"")}')
            res.cell(r, 5, f'={cuenta(f",bAntena,$B{r},bPromo,\"Sí\"")}')
            res.cell(r, 6, f"=IFERROR(C{r}/SUM($C${r0}:$C${r0 + len(nombres_antena) - 1}),0)")
        cuerpo(r0, len(nombres_antena), 5)
        for r in range(r0, r0 + len(nombres_antena)):
            res.cell(r, 6).number_format = "0%"
        rt = r0 + len(nombres_antena)
        fila_total(rt, 5, r0, rt - 1, porcentajes=(6,))
        ac = BarChart()
        ac.type = "bar"
        ac.title = "Visitas por antena"
        ac.add_data(Reference(res, min_col=3, max_col=4, min_row=fila + 1, max_row=rt - 1), titles_from_data=True)
        ac.set_categories(Reference(res, min_col=2, min_row=r0, max_row=rt - 1))
        color_series(ac, [AZUL1, TEAL])
        ac.y_axis.majorGridlines = None
        etiquetas(ac)
        ac.x_axis.scaling.orientation = "maxMin"
        ejes(ac)
        ac.legend.position = "b"
        ac.height, ac.width = max(7.5, 0.55 * len(nombres_antena) + 3), 18
        res.add_chart(ac, f"J{fila}")
        fila = siguiente(rt, fila, ac)

    # ---- 4) horas de mayor afluencia
    titulo(fila, "Horas de mayor afluencia")
    cabecera(fila + 1, ["Hora", "Visitas", "% del total"])
    r0 = fila + 2
    for hora in range(24):
        r = r0 + hora
        res.cell(r, 2, hora).number_format = '00":00"'
        res.cell(r, 3, f"={cuenta(f',bFranja,$B{r}')}")
        res.cell(r, 4, f"=IFERROR(C{r}/SUM($C${r0}:$C${r0 + 23}),0)")
    cuerpo(r0, 24, 3)
    for r in range(r0, r0 + 24):
        res.cell(r, 2).alignment = Alignment(horizontal="left")
        res.cell(r, 4).number_format = "0%"
    hc = BarChart()
    hc.type = "col"
    hc.title = "Visitas por hora del día"
    hc.add_data(Reference(res, min_col=3, min_row=fila + 1, max_row=r0 + 23), titles_from_data=True)
    hc.set_categories(Reference(res, min_col=2, min_row=r0, max_row=r0 + 23))
    color_series(hc, [AZUL3])
    hc.y_axis.majorGridlines = None
    ejes(hc)
    hc.legend = None
    hc.height, hc.width = 7.5, 18
    res.add_chart(hc, f"J{fila}")

    # ---- 5) días de la semana (debajo del gráfico de horas)
    fd = fila + 17
    res.cell(fd, 10, "Días de la semana").font = Font(bold=True, size=12, color=AZUL_OSC)
    for i, dia in enumerate(DIAS):   # tabla auxiliar del gráfico, a la derecha (columnas Q:R)
        res.cell(fd + 1 + i, 17, dia)
        res.cell(fd + 1 + i, 18, f"={cuenta(f',bDia,$Q{fd + 1 + i}')}")
        for cc in (17, 18):
            res.cell(fd + 1 + i, cc).font = Font(size=9, color=GRIS)
    res.cell(fd, 18, "Visitas").font = Font(size=9, color=GRIS, bold=True)
    sc = BarChart()
    sc.type = "col"
    sc.title = "Visitas por día de la semana"
    sc.add_data(Reference(res, min_col=18, min_row=fd, max_row=fd + 7), titles_from_data=True)
    sc.set_categories(Reference(res, min_col=17, min_row=fd + 1, max_row=fd + 7))
    color_series(sc, [TEAL])
    sc.y_axis.majorGridlines = None
    etiquetas(sc)
    ejes(sc)
    sc.legend = None
    sc.height, sc.width = 7.5, 11
    res.add_chart(sc, f"J{fd + 1}")
    fila = max(r0 + 24, fd + 17) + 2

    # ---- 6) sistema operativo
    sistemas = listas["Sistema"]
    if sistemas:
        titulo(fila, "Dispositivos por sistema operativo")
        cabecera(fila + 1, ["Sistema", "Visitas", "% del total"])
        r0 = fila + 2
        for i, s in enumerate(sistemas):
            r = r0 + i
            res.cell(r, 2, s)
            res.cell(r, 3, f"={cuenta(f',bSistema,$B{r}')}")
            res.cell(r, 4, f"=IFERROR(C{r}/SUM($C${r0}:$C${r0 + len(sistemas) - 1}),0)")
        cuerpo(r0, len(sistemas), 3)
        for r in range(r0, r0 + len(sistemas)):
            res.cell(r, 4).number_format = "0%"
        so = DoughnutChart()
        so.title = "Sistema operativo"
        so.add_data(Reference(res, min_col=3, min_row=fila + 1, max_row=r0 + len(sistemas) - 1), titles_from_data=True)
        so.set_categories(Reference(res, min_col=2, min_row=r0, max_row=r0 + len(sistemas) - 1))
        for i, c in enumerate([AZUL1, AZUL3, TEAL, VERDE, TURQ, GRIS]):
            if i < len(sistemas):
                pt = DataPoint(idx=i)
                pt.graphicalProperties.solidFill = c
                so.series[0].dPt.append(pt)
        etiquetas(so, valor=False, porcentaje=True)
        for k in ("showCatName", "showSerName", "showLegendKey", "showLeaderLines"):
            setattr(so.dataLabels, k, False)
        so.holeSize = 55
        so.legend.position = "r"
        so.height, so.width = 7.5, 11
        res.add_chart(so, f"J{fila}")
        fila = siguiente(r0 + len(sistemas), fila, so)

    # índice de pestañas
    titulo(fila, "Contenido del libro")
    cabecera(fila + 1, ["Pestaña", "Filas", "Contenido"])
    r0 = fila + 2
    indice = [("Base consolidada", len(base), "Una visita por fila"), ("Clientes", len(clientes), "Un cliente por fila"),
              ("Antenas", len(antenas), "Uso de cada antena")]
    for i, (hoja, n, que) in enumerate(indice):
        r = r0 + i
        res.cell(r, 2, hoja).hyperlink = f"#'{hoja}'!A1"
        res.cell(r, 3, n)
        res.cell(r, 4, que)
    cuerpo(r0, len(indice), 3)
    for i in range(len(indice)):
        res.cell(r0 + i, 2).font = Font(size=10, bold=True, color=AZUL2, underline="single")
    res.freeze_panes = "A6"
    res.page_setup.orientation = "landscape"
    res.page_setup.paperSize = res.PAPERSIZE_A4
    res.page_setup.fitToWidth = 1
    res.page_setup.fitToHeight = 0
    res.sheet_properties.pageSetUpPr.fitToPage = True
    res.print_options.horizontalCentered = True
    res.page_margins.left = res.page_margins.right = 0.4
    res.page_margins.top = res.page_margins.bottom = 0.5

    # ---------------------------------------------------------------- pestañas de detalle
    wc = wb.create_sheet("Clientes")
    wc.sheet_properties.tabColor = AZUL1
    escribir_hoja(wc, COLUMNAS_CLIENTES, clientes, _valor_cliente, FECHAS_CLIENTES, "D3")
    wc.sheet_view.zoomScale = 90
    wa = wb.create_sheet("Antenas")
    wa.sheet_properties.tabColor = AZUL2
    escribir_hoja(wa, COLUMNAS_ANTENAS, antenas, _valor_antena, set(), "C3",
                  formatos={"participacion": "0.0%", "ultima": "DD/MM/YYYY HH:MM"})
    wa.sheet_view.zoomScale = 90

    wb.move_sheet("Listas", offset=len(wb.sheetnames))
    wb.calculation.fullCalcOnLoad = True
    wb.active = 0
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
