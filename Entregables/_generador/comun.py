"""
Entregables/_generador/comun.py
-------------------------------
Lectura de insumos (plan IEEE 829, resultados por ciclo, defectos, golden set) y
utilidades de formato para generar los entregables del Plan de Pruebas de PARCERU.
"""

from __future__ import annotations

import copy
import json
import re
from collections import defaultdict
from pathlib import Path

import docx
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor

RAIZ = Path(__file__).resolve().parents[2]
ENT = RAIZ / "Entregables"
PLAN_DOCX = RAIZ / "PARCERU_IEEE829_Plan_de_Pruebas_v1.1.docx"
RES = RAIZ / "test-results"
FUENTES = ENT / "fuentes"

ESTADOS = ("Aprobado", "Fallido", "Bloqueado", "No ejecutado")
GRIS = "D9D9D9"
COLOR_ESTADO = {"Aprobado": "C6EFCE", "Fallido": "FFC7CE", "Bloqueado": "FFEB9C", "No ejecutado": "EDEDED",
                "Cerrado": "C6EFCE", "Abierto": "FFC7CE", "Asignado": "FFEB9C", "Rechazado": "EDEDED"}


# ---------------------------------------------------------------------------
# Plan IEEE 829
# ---------------------------------------------------------------------------

def _txt(celda) -> str:
    return re.sub(r"\s+", " ", celda.text).strip()


def casos_del_plan() -> dict[str, dict]:
    """CP-xx → campos del detalle de casos (tablas 'CP-xx – título') + datos del resumen."""
    d = docx.Document(str(PLAN_DOCX))
    casos: dict[str, dict] = {}
    for t in d.tables:
        cab = _txt(t.rows[0].cells[0])
        m = re.match(r"(CP-\d\d) – (.+)", cab)
        if m and len(t.rows) >= 12:
            campos = {"id": m.group(1), "titulo": m.group(2)}
            for fila in t.rows[1:]:
                campos[_txt(fila.cells[0])] = _txt(fila.cells[1])
            casos[m.group(1)] = campos
    for t in d.tables:
        if _txt(t.rows[0].cells[0]) == "ID" and _txt(t.rows[0].cells[1]) == "Caso de prueba":
            for fila in t.rows[1:]:
                c = [_txt(x) for x in fila.cells]
                if c[0] in casos:
                    casos[c[0]].update({"requisito_resumen": c[2], "prioridad": c[3], "tipo": c[4], "ciclo": c[5]})
    return dict(sorted(casos.items()))


def elementos_del_plan() -> list[dict]:
    """EP-01..EP-26: módulo, qué se prueba y requisito."""
    d = docx.Document(str(PLAN_DOCX))
    out = []
    for t in d.tables:
        if _txt(t.rows[0].cells[0]) == "ID" and _txt(t.rows[0].cells[1]) in ("Módulo / Componente", "Atributo"):
            for fila in t.rows[1:]:
                c = [_txt(x) for x in fila.cells]
                out.append({"id": c[0], "modulo": c[1], "que": c[2], "requisito": c[3]})
    return out


def trazabilidad_del_plan() -> list[dict]:
    d = docx.Document(str(PLAN_DOCX))
    for t in d.tables:
        if _txt(t.rows[0].cells[0]).startswith("Requisito (SRS)"):
            return [{"requisito": _txt(f.cells[0]), "hu_cu": _txt(f.cells[1]),
                     "casos": re.findall(r"CP-\d\d", _txt(f.cells[2]))} for f in t.rows[1:]]
    return []


# ---------------------------------------------------------------------------
# Resultados por ciclo
# ---------------------------------------------------------------------------

def _cargar_pytest(ciclo: str) -> list[dict]:
    ruta = RES / "cp" / f"{ciclo}.json"
    if not ruta.exists():
        return []
    filas = []
    for ej in json.loads(ruta.read_text(encoding="utf-8"))["ejecuciones"]:
        for r in ej["resultados"]:
            filas.append({**r, "version": ej["version"], "ejecutor": ej["ejecutor"], "entorno": ej["entorno"],
                          "herramienta": "pytest"})
    return filas


def _cargar_vitest(ciclo: str, version: str) -> list[dict]:
    ruta = RES / "cp" / f"{ciclo}_vitest.json"
    if not ruta.exists():
        return []
    d = json.loads(ruta.read_text(encoding="utf-8"))
    filas = []
    from datetime import datetime
    fecha = datetime.fromtimestamp(d["startTime"] / 1000).isoformat(timespec="seconds")
    for archivo in d["testResults"]:
        for a in archivo["assertionResults"]:
            casos = re.findall(r"CP-\d\d", a["title"])
            if not casos:
                continue
            filas.append({"casos": casos, "prueba": f"frontend/{Path(archivo['name']).name}::{a['title']}",
                          "estado": "Aprobado" if a["status"] == "passed" else "Fallido",
                          "duracion_s": round((a.get("duration") or 0) / 1000, 3), "fecha": fecha,
                          "detalle_fallo": " ".join(a.get("failureMessages") or [])[:300], "evidencia": {},
                          "version": version, "ejecutor": "Frontend Developer (ejecución automatizada asistida por Claude Code)",
                          "entorno": "Vitest + jsdom", "herramienta": "vitest"})
    return filas


def _cargar_manuales(ciclo: str) -> list[dict]:
    ruta = FUENTES / "ejecuciones_manuales.json"
    if not ruta.exists():
        return []
    return [{**r, "herramienta": r.get("herramienta", "manual")}
            for r in json.loads(ruta.read_text(encoding="utf-8")) if r["ciclo"] == ciclo]


def resultados(ciclo: str) -> list[dict]:
    """Todas las ejecuciones del ciclo; si una prueba se ejecutó varias veces, queda la última."""
    filas = _cargar_pytest(ciclo)
    version = filas[-1]["version"] if filas else ""
    filas += _cargar_vitest(ciclo, version) + _cargar_manuales(ciclo)
    ultima: dict[str, dict] = {}
    for f in sorted(filas, key=lambda x: x["fecha"]):
        ultima[f["prueba"]] = f
    return list(ultima.values())


def resultado_por_caso(ciclo: str) -> dict[str, dict]:
    por_caso: dict[str, list] = defaultdict(list)
    for r in resultados(ciclo):
        for c in r["casos"]:
            por_caso[c].append(r)
    salida = {}
    for caso, rs in por_caso.items():
        estados = {r["estado"] for r in rs}
        if "Fallido" in estados:
            estado = "Fallido"
        elif estados == {"Bloqueado"}:
            estado = "Bloqueado"
        elif "Aprobado" in estados:
            estado = "Aprobado"
        else:
            estado = "No ejecutado"
        obtenidos = [r["evidencia"].get("obtenido") for r in rs if r["evidencia"].get("obtenido")]
        fallos = [f"{r['prueba'].split('::')[-1]}: {r['detalle_fallo']}" for r in rs if r["estado"] == "Fallido"]
        salida[caso] = {
            "estado": estado, "pruebas": rs, "n_pruebas": len(rs),
            "n_aprobadas": sum(r["estado"] == "Aprobado" for r in rs),
            "fecha": max(r["fecha"] for r in rs), "version": rs[-1]["version"],
            "ejecutor": rs[-1]["ejecutor"], "obtenido": obtenidos, "fallos": fallos,
        }
    return salida


def defectos() -> list[dict]:
    ruta = FUENTES / "defectos.json"
    return json.loads(ruta.read_text(encoding="utf-8"))["defectos"] if ruta.exists() else []


def defectos_por_caso() -> dict[str, list[str]]:
    m: dict[str, list[str]] = defaultdict(list)
    for d in defectos():
        for c in d["casos"]:
            m[c].append(d["id"])
    return m


def golden() -> dict:
    return json.loads((RAIZ / "tests" / "golden" / "golden_set.json").read_text(encoding="utf-8"))


def golden_resultado(ciclo: str) -> dict | None:
    ruta = RES / "golden" / f"{ciclo}.json"
    return json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else None


# ---------------------------------------------------------------------------
# Formato Word
# ---------------------------------------------------------------------------

def documento_base(titulo: str, subtitulo: str, version: str, fecha: str) -> docx.Document:
    """Documento vacío con los estilos del plan (Arial, encabezados) y una portada simple."""
    d = docx.Document(str(PLAN_DOCX))
    cuerpo = d.element.body
    for el in list(cuerpo):
        if el.tag != qn("w:sectPr"):
            cuerpo.remove(el)
    for s in d.sections:
        for parte in (s.header, s.footer):
            for p in parte.paragraphs:
                for r in p.runs:
                    if "Plan de Pruebas" in r.text:
                        r.text = r.text.replace("Plan de Pruebas de Software", titulo)
    p = d.add_paragraph()
    r = p.add_run(titulo)
    r.bold, r.font.size, r.font.name = True, Pt(22), "Arial"
    r.font.color.rgb = RGBColor(0x1F, 0x4E, 0x79)
    p = d.add_paragraph()
    r = p.add_run(subtitulo)
    r.font.size, r.font.name = Pt(13), "Arial"
    tabla(d, ["Proyecto", "Documento", "Versión", "Fecha"],
          [["PARCERU – Copiloto Administrativo Inteligente (Politécnico Colombiano Jaime Isaza Cadavid)",
            titulo, version, fecha]], anchos=[6, 5, 2, 2.5])
    parrafo(d, "Referencia: Plan de Pruebas de Software PARCERU (IEEE 829), versión 1.1 del 20/11/2026.", cursiva=True)
    return d


def parrafo(d, texto: str, negrita: bool = False, cursiva: bool = False, tam: float | None = None):
    p = d.add_paragraph()
    _runs_markdown(p, texto, negrita, cursiva, tam)
    return p


def _runs_markdown(p, texto, negrita=False, cursiva=False, tam=None):
    """Soporta **negrita** simple dentro del texto."""
    for i, trozo in enumerate(re.split(r"\*\*", texto)):
        if not trozo:
            continue
        r = p.add_run(trozo)
        r.bold = negrita or (i % 2 == 1)
        r.italic = cursiva
        r.font.name = "Arial"
        if tam:
            r.font.size = Pt(tam)


def vinetas(d, items: list[str]):
    for it in items:
        p = d.add_paragraph(style="List Bullet") if "List Bullet" in [s.name for s in d.styles] else d.add_paragraph()
        if p.style.name != "List Bullet":
            it = "• " + it
        _runs_markdown(p, it)


def titulo(d, texto: str, nivel: int = 1):
    return d.add_heading(texto, level=nivel)


def _sombrear(celda, color: str):
    tcPr = celda._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), color)
    tcPr.append(shd)


def _bordes(t):
    tblPr = t._tbl.tblPr
    b = OxmlElement("w:tblBorders")
    for lado in ("top", "left", "bottom", "right", "insideH", "insideV"):
        e = OxmlElement(f"w:{lado}")
        e.set(qn("w:val"), "single")
        e.set(qn("w:sz"), "4")
        e.set(qn("w:color"), "808080")
        b.append(e)
    tblPr.append(b)


def escribir_celda(celda, texto, negrita=False, tam=8, color=None):
    celda.text = ""
    p = celda.paragraphs[0]
    lineas = str(texto if texto is not None else "").split("\n")
    for i, linea in enumerate(lineas):
        if i:
            p = celda.add_paragraph()
        _runs_markdown(p, linea, negrita, tam=tam)
    if color:
        _sombrear(celda, color)


def tabla(d, cabecera: list[str], filas: list[list], anchos: list[float] | None = None, tam: float = 8,
          color_col: int | None = None):
    """Tabla con cabecera gris (como el plan). color_col: índice de columna de estado a colorear."""
    from docx.shared import Cm

    t = d.add_table(rows=1, cols=len(cabecera))
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    _bordes(t)
    for i, c in enumerate(cabecera):
        escribir_celda(t.rows[0].cells[i], c, negrita=True, tam=tam, color=GRIS)
    for fila in filas:
        celdas = t.add_row().cells
        for i, v in enumerate(fila):
            color = COLOR_ESTADO.get(str(v)) if color_col is not None and i == color_col else None
            escribir_celda(celdas[i], v, tam=tam, color=color)
    if anchos:
        for fila in t.rows:
            for i, w in enumerate(anchos):
                fila.cells[i].width = Cm(w)
    d.add_paragraph()
    return t


def tabla_campos(d, titulo_tabla: str, campos: list[tuple[str, str]], tam: float = 8.5):
    from docx.shared import Cm

    t = d.add_table(rows=1, cols=2)
    _bordes(t)
    a, b = t.rows[0].cells
    a.merge(b)
    escribir_celda(t.rows[0].cells[0], titulo_tabla, negrita=True, tam=tam + 0.5, color=GRIS)
    for k, v in campos:
        c = t.add_row().cells
        escribir_celda(c[0], k, negrita=True, tam=tam, color="F2F2F2")
        escribir_celda(c[1], v, tam=tam, color=COLOR_ESTADO.get(str(v)) if k == "Estado" else None)
    for fila in t.rows[1:]:
        fila.cells[0].width, fila.cells[1].width = Cm(4), Cm(12.5)
    d.add_paragraph()
    return t


def imagen(d, ruta: Path, ancho_cm: float = 15, pie: str = ""):
    from docx.shared import Cm

    if not ruta.exists():
        parrafo(d, f"[Captura no disponible: {ruta.name}]", cursiva=True)
        return
    d.add_picture(str(ruta), width=Cm(ancho_cm))
    d.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    if pie:
        p = parrafo(d, pie, cursiva=True, tam=8)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER


def guardar(d, ruta: Path):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    d.save(str(ruta))
    return ruta


def fecha_corta(iso: str) -> str:
    return iso.replace("T", " ")[:16] if iso else ""


def clonar(obj):
    return copy.deepcopy(obj)
