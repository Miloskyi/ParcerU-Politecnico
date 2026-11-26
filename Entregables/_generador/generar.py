"""
Entregables/_generador/generar.py
---------------------------------
Genera los entregables del Plan de Pruebas IEEE 829 de PARCERU a partir de los
resultados reales de ejecución (test-results/), el plan v1.1 y el registro de defectos.

Uso:
    py -X utf8 Entregables/_generador/generar.py [--ciclos ciclo1,ciclo2]
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
from datetime import date
from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

import comun as c

HOY = date.today().strftime("%d/%m/%Y")
VERSION_DOCS = "1.0"


# ---------------------------------------------------------------------------
# Mapeo de pruebas automatizadas por caso (para diseño, casos, matriz y scripts)
# ---------------------------------------------------------------------------

def pruebas_por_caso(ciclos: list[str]) -> dict[str, list[str]]:
    m: dict[str, set] = {}
    for ciclo in ciclos:
        for r in c.resultados(ciclo):
            for caso in r["casos"]:
                m.setdefault(caso, set()).add(r["prueba"].split("[")[0])
    return {k: sorted(v) for k, v in m.items()}


def archivo_de(prueba: str) -> str:
    return prueba.split("::")[0].replace("\\", "/")


# ---------------------------------------------------------------------------
# Excel
# ---------------------------------------------------------------------------

_BORDE = Border(*(Side(style="thin", color="808080"),) * 4)


def hoja(wb, nombre: str, cabecera: list[str], filas: list[list], anchos: list[int], col_estado: list[int] = ()):
    ws = wb.create_sheet(nombre[:31])
    ws.append(cabecera)
    for f in filas:
        ws.append([("" if v is None else v) for v in f])
    for i, w in enumerate(anchos, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    for celda in ws[1]:
        celda.font = Font(bold=True, name="Arial", size=9)
        celda.fill = PatternFill("solid", fgColor=c.GRIS)
    for fila in ws.iter_rows(min_row=1):
        for celda in fila:
            celda.alignment = Alignment(wrap_text=True, vertical="top")
            celda.border = _BORDE
            if celda.row > 1:
                celda.font = Font(name="Arial", size=9)
                if celda.column - 1 in col_estado and str(celda.value) in c.COLOR_ESTADO:
                    celda.fill = PatternFill("solid", fgColor=c.COLOR_ESTADO[str(celda.value)])
    ws.freeze_panes = "B2"
    ws.auto_filter.ref = ws.dimensions
    return ws


def libro() -> openpyxl.Workbook:
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    return wb


# ---------------------------------------------------------------------------
# 02 – Especificación de diseño de pruebas
# ---------------------------------------------------------------------------

TECNICAS = {
    "Partición de equivalencia": "Se divide el dominio de entrada en clases válidas e inválidas y se prueba un representante de cada una.",
    "Valores límite": "Se prueban los bordes de cada rango: longitud 1/2/1000/1001, umbral 74/75/76, reintentos 2/3, 10/11 solicitudes por minuto, PDF de 50/51 páginas.",
    "Tabla de decisión": "Combinaciones de intención, complejidad, perfil y sede que determinan la ruta del Router y el contenido de la respuesta.",
    "Transición de estados": "Estados de la conversación: inicial, activa, generando, verificando, reintentando, respuesta entregada, urgencia detectada y cerrado.",
    "Casos de uso": "Escenarios principales y alternos de CU-01 a CU-05 e historias HU-01 a HU-05.",
    "Adivinación de errores": "Consultas ambiguas, coloquiales, adversarias y casos límite no previstos.",
    "Doble de prueba (mock)": "Se sustituye el LLM, ChromaDB o el portal por componentes simulados para aislar el comportamiento y forzar fallos.",
    "Golden set": "Preguntas por perfil con respuesta y fuente oficial esperadas, evaluadas por criterios (hechos clave, fuentes, urgencia, afirmaciones prohibidas).",
}


def generar_diseno(ciclos):
    casos = c.casos_del_plan()
    mapa = pruebas_por_caso(ciclos)
    d = c.documento_base("Especificación de Diseño de Pruebas", "Condiciones de prueba por módulo y técnica de diseño utilizada (IEEE 829 – Test Design Specification)", VERSION_DOCS, HOY)
    c.titulo(d, "1. Propósito y alcance")
    c.parrafo(d, "Este documento especifica, para cada elemento de prueba del plan (EP-01 a EP-26), las condiciones de prueba que se verifican, la técnica de diseño aplicada, los casos de prueba derivados y la prueba automatizada que los implementa en el repositorio. Las pruebas se ubican en la carpeta tests/ (backend, pytest) y frontend/src/test/ (frontend, Vitest).")
    c.titulo(d, "2. Técnicas de diseño aplicadas")
    c.tabla(d, ["Técnica", "Aplicación en PARCERU"], [[k, v] for k, v in TECNICAS.items()], anchos=[4, 12.5])
    c.titulo(d, "3. Enfoque de automatización")
    c.tabla(d, ["Nivel", "Herramienta", "Ubicación", "Dobles de prueba"], [
        ["Unitarias (Q1)", "pytest / Vitest", "tests/unitarias/, frontend/src/test/", "LLM simulado (tests/support/llm_falso.py)"],
        ["Integración (Q2)", "pytest + LangGraph", "tests/integracion/", "LLM, ChromaDB (chroma_falsa.py) y portal (respx) simulados"],
        ["API (Q2)", "pytest + FastAPI TestClient", "tests/api/", "Grafo real con LLM, ChromaDB y portal simulados"],
        ["Sistema con LLM real (Q2/Q3)", "pytest + httpx (caja negra)", "tests/sistema/", "Ninguno: Groq real, evaluación por criterios"],
        ["Golden set / regresión", "tests/golden/ejecutar_golden.py", "tests/golden/", "Ninguno"],
        ["E2E de interfaz (Q2)", "Playwright + axe-core", "tests/e2e/", "Ninguno (frontend + backend reales)"],
        ["Carga (Q4)", "Locust", "tests/carga/", "LLM con latencia simulada (servidor_simulado.py)"],
        ["Seguridad y calidad (Q4)", "bandit, pip-audit, npm audit, ruff", "Reportes de herramientas", "—"],
    ], anchos=[3.5, 3.5, 4.5, 5])
    c.titulo(d, "4. Condiciones de prueba por elemento")
    traz = c.trazabilidad_del_plan()
    for ep in c.elementos_del_plan():
        reqs = re.findall(r"RF-\d\d|RNF-[A-Z]+-\d\d|3\.\d\.\d", ep["requisito"])
        cps = sorted({cp for fila in traz for cp in fila["casos"] if any(r in fila["requisito"] for r in reqs)})
        c.titulo(d, f"{ep['id']} – {ep['modulo']}", 2)
        c.parrafo(d, f"**Requisito:** {ep['requisito']}")
        condiciones = [s.strip().rstrip(".") for s in re.split(r";\s*", ep["que"]) if s.strip()]
        filas = []
        for i, cond in enumerate(condiciones, 1):
            filas.append([f"{ep['id']}.{i}", cond])
        c.tabla(d, ["Condición", "Qué se verifica"], filas, anchos=[2, 14.5])
        filas = []
        for cp in cps:
            info = casos.get(cp, {})
            pruebas = mapa.get(cp, [])
            filas.append([cp, info.get("titulo", ""), info.get("Tipo y técnica", ""),
                          "\n".join(sorted({archivo_de(p) for p in pruebas})) or "Manual / juicio experto"])
        if filas:
            c.tabla(d, ["Caso", "Caso de prueba", "Tipo y técnica", "Implementación"], filas, anchos=[1.6, 5, 4.4, 5.5])
    c.titulo(d, "5. Criterios de aprobación/rechazo")
    c.vinetas(d, [
        "Un caso se aprueba cuando todas las pruebas automatizadas asociadas pasan y, si aplica, la evaluación por criterios del LLM es satisfactoria.",
        "Un caso falla cuando alguna prueba asociada falla; el defecto se registra como BUG-XXX en el bug tracker.",
        "Un caso queda bloqueado cuando una dependencia impide ejecutarlo (servicio no disponible, datos de prueba ausentes).",
        "Las respuestas del LLM se evalúan por criterios (contenido, fuentes, contactos, longitud, tono) y no por coincidencia exacta de texto (riesgo RP-03).",
    ])
    return c.guardar(d, c.ENT / "02_Especificacion_Diseno_Pruebas" / "PARCERU_Especificacion_Diseno_Pruebas.docx")


# ---------------------------------------------------------------------------
# 03 – Especificación de casos de prueba
# ---------------------------------------------------------------------------

def generar_casos(ciclos):
    casos = c.casos_del_plan()
    mapa = pruebas_por_caso(ciclos)
    d = c.documento_base("Especificación de Casos de Prueba", "Casos por requisito con identificador, precondiciones, datos, pasos, resultado esperado y prioridad (IEEE 829 – Test Case Specification)", VERSION_DOCS, HOY)
    c.titulo(d, "1. Convenciones")
    c.vinetas(d, [
        "Identificador CP-XX; prioridad 1 – Crítica, 2 – Alta, 3 – Media.",
        "Datos de prueba sintéticos o anonimizados (Ley 1581 de 2012).",
        "Cada caso indica la(s) prueba(s) automatizada(s) que lo implementan; los resultados obtenidos se registran en el documento de Logs de Ejecución y en el Plan v1.2.",
    ])
    c.titulo(d, "2. Resumen")
    c.tabla(d, ["ID", "Caso de prueba", "Requisito", "Prioridad", "Tipo", "Ciclo", "Automatización"],
            [[k, v["titulo"], v.get("requisito_resumen", v.get("Requisito")), v.get("prioridad"), v.get("tipo"), v.get("ciclo"),
              "Sí" if mapa.get(k) else "Manual"] for k, v in casos.items()],
            anchos=[1.4, 4.6, 2.6, 2, 2.2, 1.4, 2])
    c.titulo(d, "3. Detalle de casos")
    for k, v in casos.items():
        pruebas = mapa.get(k, [])
        c.tabla_campos(d, f"{k} – {v['titulo']}", [
            ("Requisito", v["Requisito"]), ("HU / CU relacionados", v["HU / CU relacionados"]),
            ("Prioridad / Ciclo", v["Prioridad / Ciclo"]), ("Tipo y técnica", v["Tipo y técnica"]),
            ("Precondiciones", v["Precondiciones"]), ("Datos de entrada", v["Datos de entrada"]),
            ("Pasos", v["Pasos"]), ("Resultado esperado", v["Resultado esperado"]),
            ("Implementación automatizada", "\n".join(pruebas) or "Ejecución manual / juicio experto"),
        ])
    ruta = c.guardar(d, c.ENT / "03_Especificacion_Casos_Prueba" / "PARCERU_Especificacion_Casos_Prueba.docx")
    wb = libro()
    hoja(wb, "Casos de prueba",
         ["ID", "Caso", "Requisito", "HU/CU", "Prioridad", "Ciclo", "Tipo y técnica", "Precondiciones", "Datos de entrada",
          "Pasos", "Resultado esperado", "Pruebas automatizadas"],
         [[k, v["titulo"], v["Requisito"], v["HU / CU relacionados"], v.get("prioridad"), v.get("ciclo"), v["Tipo y técnica"],
           v["Precondiciones"], v["Datos de entrada"], v["Pasos"], v["Resultado esperado"], "\n".join(mapa.get(k, []))]
          for k, v in casos.items()],
         [8, 28, 14, 12, 12, 8, 22, 30, 30, 40, 45, 55])
    wb.save(c.ENT / "03_Especificacion_Casos_Prueba" / "PARCERU_Especificacion_Casos_Prueba.xlsx")
    return ruta


# ---------------------------------------------------------------------------
# 04 – Matriz de trazabilidad
# ---------------------------------------------------------------------------

def generar_matriz(ciclos):
    casos = c.casos_del_plan()
    mapa = pruebas_por_caso(ciclos)
    res = {ci: c.resultado_por_caso(ci) for ci in ciclos}
    bugs = c.defectos_por_caso()
    wb = libro()
    filas = []
    for t in c.trazabilidad_del_plan():
        for cp in t["casos"]:
            fila = [t["requisito"], t["hu_cu"], cp, casos[cp]["titulo"], casos[cp].get("prioridad"),
                    "\n".join(sorted({archivo_de(p) for p in mapa.get(cp, [])})) or "Manual"]
            fila += [res[ci].get(cp, {}).get("estado", "No ejecutado") for ci in ciclos]
            fila.append(", ".join(bugs.get(cp, [])))
            filas.append(fila)
    hoja(wb, "Requisito-HU-CU-CP", ["Requisito (SRS)", "HU / CU", "Caso", "Caso de prueba", "Prioridad", "Scripts"]
         + [f"Estado {ci}" for ci in ciclos] + ["Defectos"], filas, [30, 14, 8, 32, 12, 42] + [12] * len(ciclos) + [18],
         col_estado=[6 + i for i in range(len(ciclos))])
    # Cobertura por requisito
    cob = []
    for t in c.trazabilidad_del_plan():
        ultimo = ciclos[-1]
        estados = [res[ultimo].get(cp, {}).get("estado", "No ejecutado") for cp in t["casos"]]
        cob.append([t["requisito"], len(t["casos"]), ", ".join(t["casos"]), "Sí" if t["casos"] else "No",
                    sum(e == "Aprobado" for e in estados), sum(e == "Fallido" for e in estados),
                    "Cubierto y aprobado" if estados and all(e == "Aprobado" for e in estados) else
                    ("Cubierto con fallos" if "Fallido" in estados else "Cubierto, ejecución pendiente")])
    hoja(wb, "Cobertura por requisito", ["Requisito", "N.º casos", "Casos", "Cubierto", f"Aprobados ({ciclos[-1]})",
                                          f"Fallidos ({ciclos[-1]})", "Situación"], cob, [36, 9, 26, 9, 12, 12, 26])
    # Caso → requisitos (inversa)
    inv = [[k, v["titulo"], v["Requisito"], v["HU / CU relacionados"], v.get("prioridad")] for k, v in casos.items()]
    hoja(wb, "Caso-Requisito", ["Caso", "Caso de prueba", "Requisitos", "HU / CU", "Prioridad"], inv, [8, 34, 24, 16, 12])
    ruta = c.ENT / "04_Matriz_Trazabilidad" / "PARCERU_Matriz_Trazabilidad.xlsx"
    ruta.parent.mkdir(parents=True, exist_ok=True)
    wb.save(ruta)
    return ruta


# ---------------------------------------------------------------------------
# 05 – Golden set
# ---------------------------------------------------------------------------

def generar_golden(ciclos):
    g = c.golden()
    wb = libro()
    filas = []
    for p in g["preguntas"]:
        fila = [p["id"], p["perfil"], p["tipo"], "Sí" if p["es_urgencia"] else "No", p["pregunta"], p["respuesta_esperada"],
                p["fuente_oficial"]["documento"], p["fuente_oficial"]["ubicacion"], p["fuente_oficial"]["url"],
                " · ".join(" | ".join(a) for a in p["hechos_clave"]), " | ".join(p.get("prohibido", [])), "Pendiente", ""]
        filas.append(fila)
    hoja(wb, "Golden set", ["ID", "Perfil", "Tipo", "Urgencia", "Pregunta", "Respuesta esperada", "Fuente oficial",
                            "Ubicación", "URL", "Hechos clave (regex)", "Prohibido (regex)",
                            "Validación institucional", "Observaciones del validador"],
         filas, [8, 11, 11, 9, 38, 55, 34, 24, 34, 30, 24, 14, 30])
    for ci in ciclos:
        r = c.golden_resultado(ci)
        if not r:
            continue
        filas = [[x["id"], x["perfil"], x["tipo"], "Sí" if x["es_urgencia"] else "No",
                  "Aprobada" if x["evaluacion"]["aprobada"] else "No aprobada",
                  "Sí" if x["evaluacion"]["con_fuentes"] else "No",
                  f"{x['evaluacion']['hechos_cumplidos']}/{x['evaluacion']['hechos_total']}",
                  "Sí" if x["evaluacion"]["urgencia_ok"] else "NO DETECTADA",
                  ", ".join(x["evaluacion"]["prohibidos_encontrados"]), x["evaluacion"]["puntuacion"],
                  x["evaluacion"]["palabras"], x["evaluacion"]["latencia_s"], x["evaluacion"]["respuesta"]]
                 for x in r["resultados"]]
        ws = hoja(wb, f"Resultados {ci}", ["ID", "Perfil", "Tipo", "Urgencia", "Resultado", "Con fuentes", "Hechos clave",
                                            "Urgencia detectada", "Afirmaciones prohibidas", "Puntuación (0-100)", "Palabras",
                                            "Latencia (s)", "Respuesta obtenida"],
                  filas, [8, 11, 11, 9, 12, 10, 10, 12, 18, 11, 9, 9, 90])
        for fila in ws.iter_rows(min_row=2, min_col=5, max_col=5):
            for celda in fila:
                celda.fill = PatternFill("solid", fgColor="C6EFCE" if celda.value == "Aprobada" else "FFC7CE")
        ind = [[k, json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v] for k, v in r["indicadores"].items()]
        if r.get("regresion"):
            ind += [[f"regresión: {k}", json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v]
                    for k, v in r["regresion"].items()]
        hoja(wb, f"Indicadores {ci}", ["Indicador", "Valor"], ind, [36, 60])
    destino = c.ENT / "05_Golden_Set"
    destino.mkdir(parents=True, exist_ok=True)
    wb.save(destino / "PARCERU_Golden_Set.xlsx")
    shutil.copy(c.RAIZ / "tests" / "golden" / "golden_set.json", destino / "golden_set.json")
    return destino / "PARCERU_Golden_Set.xlsx"


# ---------------------------------------------------------------------------
# 06 – Scripts de pruebas automatizadas
# ---------------------------------------------------------------------------

def generar_scripts(ciclos):
    mapa = pruebas_por_caso(ciclos)
    por_archivo: dict[str, set] = {}
    for cp, pruebas in mapa.items():
        for p in pruebas:
            por_archivo.setdefault(archivo_de(p), set()).add(cp)
    d = c.documento_base("Scripts de Pruebas Automatizadas", "Inventario de pruebas unitarias, de integración, de API, de sistema, E2E y de carga en el repositorio", VERSION_DOCS, HOY)
    c.titulo(d, "1. Repositorio")
    c.parrafo(d, "Repositorio: https://github.com/Miloskyi/ParcerU-Politecnico. Los scripts se versionan junto al código; el pipeline de GitHub Actions (.github/workflows/pruebas.yml) ejecuta la regresión automatizada en cada integración a la rama principal.")
    c.titulo(d, "2. Inventario de scripts")
    filas = []
    for archivo, cps in sorted(por_archivo.items()):
        ruta = c.RAIZ / archivo
        n = len(re.findall(r"^\s*(def test_|\s*it\()", ruta.read_text(encoding="utf-8"), re.M)) if ruta.exists() else ""
        nivel = ("Unitaria" if "unitarias" in archivo else "Integración" if "integracion" in archivo else "API" if "/api/" in archivo
                 else "Sistema (LLM real)" if "sistema" in archivo else "Golden set" if "golden" in archivo
                 else "E2E" if "e2e" in archivo else "Componente (Vitest)" if "frontend" in archivo else "Otra")
        filas.append([archivo, nivel, n, ", ".join(sorted(cps))])
    filas += [["tests/carga/locustfile.py", "Carga (Locust)", 3, "CP-36"],
              ["tests/carga/servidor_simulado.py", "Soporte de carga (LLM simulado)", "—", "CP-36"],
              ["tests/support/llm_falso.py, chroma_falsa.py", "Dobles de prueba", "—", "—"],
              ["tests/support/cliente_api.py", "Cliente de caja negra con control de tasa", "—", "—"],
              ["tests/conftest.py", "Marcadores y registro de resultados por caso", "—", "—"],
              ["frontend/src/test/*.test.jsx", "Componentes React (Vitest)", "—", "CP-02, CP-03, CP-04, CP-19, CP-30, CP-31, CP-38"]]
    c.tabla(d, ["Archivo", "Nivel", "Pruebas", "Casos cubiertos"], filas, anchos=[6.5, 3.5, 1.5, 5])
    c.titulo(d, "3. Ejecución")
    c.tabla(d, ["Objetivo", "Comando"], [
        ["Instalar dependencias", "pip install -r requirements.txt -r requirements-dev.txt\ncd frontend && npm ci"],
        ["Unitarias + integración + API (CI)", "pytest -m \"not llm and not e2e\" --cov=agentes --cov=backend --cov=utils"],
        ["Componentes frontend", "cd frontend && npx vitest --run --coverage"],
        ["Sistema con LLM real", "PARCERU_CICLO=ciclo2 pytest tests/sistema -m llm -v   (backend en :8000)"],
        ["Golden set + regresión", "py -m tests.golden.ejecutar_golden --ciclo ciclo2"],
        ["E2E de interfaz", "PARCERU_CICLO=ciclo2 pytest tests/e2e -m e2e   (frontend en :5173)"],
        ["Carga 100 usuarios", "py -m tests.carga.servidor_simulado\nlocust -f tests/carga/locustfile.py --host http://127.0.0.1:8001 --headless -u 100 -r 10 -t 10m"],
        ["Generar entregables", "py -X utf8 Entregables/_generador/generar.py --ciclos ciclo1,ciclo2"],
    ], anchos=[4.5, 12])
    c.titulo(d, "4. Variables de entorno de prueba")
    c.tabla(d, ["Variable", "Uso"], [
        ["PARCERU_CICLO", "Etiqueta del ciclo (ciclo1, ciclo2, ci...) usada en el registro de ejecución"],
        ["PARCERU_EJECUTOR", "Responsable de la ejecución"],
        ["PARCERU_API_URL / PARCERU_FRONT_URL", "URLs del backend y del frontend bajo prueba"],
        ["PARCERU_PAUSA_S", "Pausa entre consultas al LLM real (límite de 8.000 tokens/min de Groq)"],
        ["ADMIN_API_KEY", "Clave de los endpoints administrativos (CP-34, CP-37)"],
    ], anchos=[5, 11.5])
    return c.guardar(d, c.ENT / "06_Scripts_Pruebas" / "PARCERU_Scripts_Pruebas_Automatizadas.docx")


# ---------------------------------------------------------------------------
# 07 – Logs de ejecución
# ---------------------------------------------------------------------------

def generar_logs(ciclos):
    casos = c.casos_del_plan()
    bugs = c.defectos_por_caso()
    wb = libro()
    resumen = []
    for ci in ciclos:
        rs = c.resultados(ci)
        filas = [[c.fecha_corta(r["fecha"]), ", ".join(r["casos"]), r["prueba"], r["herramienta"], r["version"], r["ejecutor"],
                  r["estado"], r["duracion_s"], r["evidencia"].get("obtenido", ""), r["detalle_fallo"],
                  ", ".join(sorted({b for cp in r["casos"] for b in bugs.get(cp, [])})) if r["estado"] == "Fallido" else ""]
                 for r in sorted(rs, key=lambda x: (x["casos"][0], x["prueba"]))]
        hoja(wb, f"Log detallado {ci}", ["Fecha", "Caso(s)", "Prueba", "Herramienta", "Versión / commit", "Ejecutor", "Resultado",
                                          "Duración (s)", "Resultado obtenido", "Detalle del fallo", "Defecto(s)"],
             filas, [16, 12, 60, 10, 22, 30, 11, 10, 50, 60, 16], col_estado=[6])
        pc = c.resultado_por_caso(ci)
        filas = [[k, casos[k]["titulo"], casos[k].get("prioridad"), casos[k].get("ciclo"), pc.get(k, {}).get("estado", "No ejecutado"),
                  c.fecha_corta(pc.get(k, {}).get("fecha", "")), pc.get(k, {}).get("version", ""), pc.get(k, {}).get("ejecutor", ""),
                  f"{pc[k]['n_aprobadas']}/{pc[k]['n_pruebas']}" if k in pc else "", ", ".join(bugs.get(k, [])) if pc.get(k, {}).get("estado") == "Fallido" else ""]
                 for k in casos]
        hoja(wb, f"Por caso {ci}", ["Caso", "Caso de prueba", "Prioridad", "Ciclo planificado", "Estado", "Fecha", "Versión",
                                     "Ejecutor", "Pruebas aprobadas", "Defecto(s)"], filas, [8, 34, 12, 10, 12, 16, 20, 30, 10, 16],
             col_estado=[4])
        est = [pc.get(k, {}).get("estado", "No ejecutado") for k in casos]
        p1 = [pc.get(k, {}).get("estado", "No ejecutado") for k, v in casos.items() if str(v.get("prioridad", "")).startswith("1")]
        resumen.append([ci, len(rs), sum(r["estado"] == "Aprobado" for r in rs), sum(r["estado"] == "Fallido" for r in rs),
                        sum(r["estado"] == "Bloqueado" for r in rs), sum(e != "No ejecutado" for e in est),
                        est.count("Aprobado"), est.count("Fallido"), est.count("Bloqueado"), est.count("No ejecutado"),
                        f"{p1.count('Aprobado')}/{len(p1)}", min((r["fecha"] for r in rs), default="")[:16],
                        max((r["fecha"] for r in rs), default="")[:16]])
    ws = hoja(wb, "Resumen por ciclo", ["Ciclo", "Pruebas ejecutadas", "Pruebas aprobadas", "Pruebas fallidas", "Pruebas bloqueadas",
                                        "Casos ejecutados", "Casos aprobados", "Casos fallidos", "Casos bloqueados",
                                        "Casos no ejecutados", "Prioridad 1 aprobados", "Inicio", "Fin"],
              resumen, [10, 11, 11, 11, 11, 11, 11, 11, 11, 11, 12, 17, 17])
    wb.move_sheet(ws, offset=-len(wb.sheetnames) + 1)
    destino = c.ENT / "07_Logs_Ejecucion"
    destino.mkdir(parents=True, exist_ok=True)
    wb.save(destino / "PARCERU_Logs_Ejecucion.xlsx")
    crudos = destino / "registros_crudos"
    crudos.mkdir(exist_ok=True)
    for f in (c.RES / "cp").glob("*.json"):
        shutil.copy(f, crudos / f.name)
    for f in (c.RES / "golden").glob("*.json"):
        shutil.copy(f, crudos / f"golden_{f.name}")
    return destino / "PARCERU_Logs_Ejecucion.xlsx"


# ---------------------------------------------------------------------------
# 08 – Reportes de incidencias
# ---------------------------------------------------------------------------

def generar_incidencias(ciclos):
    defs = c.defectos()
    d = c.documento_base("Reportes de Incidencias", "Defectos con severidad, prioridad, pasos para reproducir, evidencia y estado (IEEE 829 – Test Incident Report)", VERSION_DOCS, HOY)
    c.titulo(d, "1. Resumen")
    from collections import Counter
    sev = Counter(x["severidad"] for x in defs)
    est = Counter(x["estado"] for x in defs)
    c.parrafo(d, f"Se registraron **{len(defs)} defectos**: " + ", ".join(f"{v} de severidad {k.lower()}" for k, v in sev.items())
              + ". Estado actual: " + ", ".join(f"{v} {k.lower()}" for k, v in est.items()) + ".")
    c.tabla(d, ["ID", "Título", "Caso", "Severidad", "Prior.", "Estado", "Responsable", "Apertura", "Cierre"],
            [[x["id"], x["titulo"], ", ".join(x["casos"]), x["severidad"], x["prioridad"], x["estado"], x["responsable"],
              x["apertura"], x.get("cierre", "")] for x in defs], anchos=[1.5, 5.5, 1.8, 1.5, 1.1, 1.7, 2.2, 1.6, 1.6], tam=7.5,
            color_col=5)
    c.titulo(d, "2. Detalle de incidencias")
    for x in defs:
        campos = [
            ("Caso de prueba / requisito", f"{', '.join(x['casos'])} — {x['requisito']}"),
            ("Severidad / Prioridad", f"{x['severidad']} / {x['prioridad']}"),
            ("Módulo", x["modulo"]),
            ("Entorno y versión", x["entorno"]),
            ("Pasos para reproducir", "\n".join(f"{i}. {p}" for i, p in enumerate(x["pasos"], 1))),
            ("Resultado esperado", x["esperado"]),
            ("Resultado obtenido", x["obtenido"]),
            ("Evidencia", "\n".join(x["evidencia"])),
            ("Causa raíz", x.get("causa", "")),
            ("Corrección", x.get("correccion", "Pendiente")),
            ("Estado", x["estado"]),
            ("Responsable", x["responsable"]),
            ("Fechas", f"Apertura: {x['apertura']} · Cierre: {x.get('cierre') or '—'}"),
        ]
        if x.get("issue"):
            campos.insert(0, ("Issue en GitHub", x["issue"]))
        c.tabla_campos(d, f"{x['id']} – {x['titulo']}", campos)
        for cap in x.get("capturas", []):
            c.imagen(d, c.RES / cap, 12, f"Evidencia {x['id']}: {Path(cap).name}")
    ruta = c.guardar(d, c.ENT / "08_Reportes_Incidencias" / "PARCERU_Reportes_Incidencias.docx")
    # Un archivo Markdown por defecto, con el formato de la plantilla de issue del plan
    md = c.ENT / "08_Reportes_Incidencias" / "issues"
    md.mkdir(exist_ok=True)
    for x in defs:
        (md / f"{x['id']}.md").write_text(issue_markdown(x), encoding="utf-8")
    return ruta


def issue_markdown(x: dict) -> str:
    pasos = "\n".join(f"{i}. {p}" for i, p in enumerate(x["pasos"], 1))
    evid = "\n".join(f"- {e}" for e in x["evidencia"])
    return (f"**Caso de prueba:** {', '.join(x['casos'])}    **Requisito:** {x['requisito']}\n"
            f"**Severidad:** {x['severidad']}    **Prioridad:** {x['prioridad']}\n"
            f"**Módulo:** {x['modulo']}\n**Entorno y versión:** {x['entorno']}\n\n"
            f"### Pasos para reproducir\n{pasos}\n\n### Resultado esperado\n{x['esperado']}\n\n"
            f"### Resultado obtenido\n{x['obtenido']}\n\n### Evidencia\n{evid}\n\n"
            f"### Causa raíz\n{x.get('causa', '')}\n\n_Datos de prueba sintéticos; sin datos personales._\n")


# ---------------------------------------------------------------------------
# 09 – Evidencias
# ---------------------------------------------------------------------------

def generar_evidencias(ciclos):
    destino = c.ENT / "09_Evidencias"
    destino.mkdir(parents=True, exist_ok=True)
    d = c.documento_base("Evidencias de Pruebas", "Capturas de pantalla y registros técnicos anonimizados por caso y ciclo", VERSION_DOCS, HOY)
    c.titulo(d, "1. Contenido y anonimización")
    c.vinetas(d, [
        "capturas/<ciclo>/: capturas de pantalla tomadas automáticamente por Playwright durante las pruebas E2E.",
        "respuestas/<ciclo>/: respuestas completas de la API (JSON) de las pruebas de sistema con el LLM real.",
        "accesibilidad/<ciclo>/: resultado del análisis axe-core (WCAG 2.1 AA).",
        "Anonimización: todas las consultas son datos sintéticos de prueba (p. ej. 'Ana Prueba, cédula 000000'); los registros no contienen datos personales reales, direcciones IP ni identificadores de usuario.",
    ])
    for ci in ciclos:
        org = c.RES / "evidencias" / ci
        if not org.exists():
            continue
        (destino / "capturas" / ci).mkdir(parents=True, exist_ok=True)
        (destino / "respuestas" / ci).mkdir(parents=True, exist_ok=True)
        (destino / "accesibilidad" / ci).mkdir(parents=True, exist_ok=True)
        for f in (org / "capturas").glob("*.png"):
            shutil.copy(f, destino / "capturas" / ci / f.name)
        for f in org.glob("CP-*.json"):
            shutil.copy(f, destino / "respuestas" / ci / f.name)
        if (org / "axe_wcag_aa.json").exists():
            shutil.copy(org / "axe_wcag_aa.json", destino / "accesibilidad" / ci / "axe_wcag_aa.json")
        c.titulo(d, f"2. Evidencias – {ci}")
        c.titulo(d, "Respuestas del sistema (LLM real)", 2)
        filas = []
        for f in sorted(org.glob("CP-*.json")):
            datos = json.loads(f.read_text(encoding="utf-8"))
            items = datos["datos"] if isinstance(datos["datos"], list) else [datos["datos"]]
            for it in items:
                if "respuesta" in it:
                    filas.append([datos["caso"], c.fecha_corta(datos["fecha"]), it.get("peticion", {}).get("mensaje", ""),
                                  f"intención={it.get('intencion')} · urgente={it.get('es_urgente')} · {it.get('latencia_s')} s",
                                  (it["respuesta"][:600] + ("…" if len(it["respuesta"]) > 600 else ""))])
                else:
                    filas.append([datos["caso"], c.fecha_corta(datos["fecha"]), it.get("pregunta", ""),
                                  ", ".join(f"{k}={v}" for k, v in it.items() if k != "pregunta"), ""])
        c.tabla(d, ["Caso", "Fecha", "Consulta (sintética)", "Metadatos", "Respuesta (extracto)"], filas,
                anchos=[1.4, 2, 3.5, 3.2, 6.4], tam=7)
        c.titulo(d, "Capturas de pantalla", 2)
        for f in sorted((org / "capturas").glob("*.png")):
            if "_360px_" in f.name and "chat" not in f.name:
                continue
            c.imagen(d, f, 7.5 if "360px" in f.name else 15, f"{ci} · {f.stem}")
    return c.guardar(d, destino / "PARCERU_Indice_Evidencias.docx")


# ---------------------------------------------------------------------------
# 10 – Reportes de herramientas
# ---------------------------------------------------------------------------

def _leer_json(ruta: Path):
    return json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else None


def resumen_herramientas(ci: str) -> dict:
    h = c.RES / "herramientas" / ci
    out = {"ciclo": ci}
    cov = _leer_json(h / "cobertura_backend.json")
    if cov:
        out["cobertura_backend"] = round(cov["totals"]["percent_covered"], 1)
        out["cobertura_backend_archivos"] = sorted(((k.replace("\\", "/"), round(v["summary"]["percent_covered"], 1))
                                                    for k, v in cov["files"].items()), key=lambda x: x[1])
    fcov = _leer_json(h / "cobertura_frontend" / "coverage-summary.json")
    if fcov:
        out["cobertura_frontend"] = fcov["total"]["lines"]["pct"]
    if (h / "ruff.txt").exists():
        txt = (h / "ruff.txt").read_text(encoding="utf-8", errors="replace")
        m = re.search(r"Found (\d+) error", txt)
        out["ruff"] = int(m.group(1)) if m else 0
        from collections import Counter
        out["ruff_reglas"] = Counter(re.findall(r": ([A-Z]+\d+) ", txt)).most_common(8)
    b = _leer_json(h / "bandit.json")
    if b:
        from collections import Counter
        out["bandit"] = Counter(r["issue_severity"] for r in b["results"])
        out["bandit_detalle"] = [(r["test_id"], r["issue_severity"], f"{Path(r['filename']).name}:{r['line_number']}", r["issue_text"])
                                 for r in b["results"]]
    pa = _leer_json(h / "pip_audit.json")
    if pa:
        out["pip_audit"] = [(x["name"], x["version"], ", ".join(sorted({v["id"] for v in x["vulns"]})),
                             ", ".join(sorted({f for v in x["vulns"] for f in v.get("fix_versions", [])})) or "sin versión corregida")
                            for x in pa["dependencies"] if x.get("vulns")]
    na = _leer_json(h / "npm_audit.json")
    if na:
        out["npm_audit"] = na["metadata"]["vulnerabilities"]
        out["npm_detalle"] = [(k, v["severity"], "producción" if not v.get("isDirect") or k in ("axios", "follow-redirects") else "",
                               (v["via"][0] if isinstance(v["via"][0], str) else v["via"][0].get("title", "")))
                              for k, v in na["vulnerabilities"].items()]
    carga = _leer_json(h / "carga_cp36.json")
    if carga:
        out["carga"] = carga
    axe = _leer_json(c.RES / "evidencias" / ci / "axe_wcag_aa.json")
    if axe:
        out["axe"] = {p: [(v["id"], v["impacto"], v["nodos"]) for v in vs] for p, vs in axe.items()}
    ciinfo = _leer_json(h / "ci.json")
    if ciinfo:
        out["ci"] = ciinfo
    return out


def generar_herramientas(ciclos):
    destino = c.ENT / "10_Reportes_Herramientas"
    destino.mkdir(parents=True, exist_ok=True)
    d = c.documento_base("Reportes de Herramientas", "Cobertura de código, integración continua, carga, seguridad y accesibilidad", VERSION_DOCS, HOY)
    for ci in ciclos:
        h = c.RES / "herramientas" / ci
        if h.exists():
            shutil.copytree(h, destino / ci, dirs_exist_ok=True)
        for rep in (c.RES / "reportes").glob(f"{ci}*.html"):
            (destino / ci).mkdir(parents=True, exist_ok=True)
            shutil.copy(rep, destino / ci / rep.name)
        r = resumen_herramientas(ci)
        c.titulo(d, f"Ciclo: {ci}")
        filas = []
        if "cobertura_backend" in r:
            filas.append(["Cobertura backend (pytest-cov)", f"{r['cobertura_backend']} %", "≥ 80 % (propuesta)",
                          "Cumple" if r["cobertura_backend"] >= 80 else "No cumple"])
        if "cobertura_frontend" in r:
            filas.append(["Cobertura frontend (Vitest v8)", f"{r['cobertura_frontend']} %", "≥ 70 % (propuesta)",
                          "Cumple" if r["cobertura_frontend"] >= 70 else "No cumple"])
        if "bandit" in r:
            altos = r["bandit"].get("HIGH", 0) + r["bandit"].get("MEDIUM", 0)
            filas.append(["Seguridad de código (bandit)", ", ".join(f"{k}: {v}" for k, v in r["bandit"].items()) or "0 hallazgos",
                          "0 altas/medias", "Cumple" if altos == 0 else "No cumple"])
        if "pip_audit" in r:
            filas.append(["Dependencias Python (pip-audit)", f"{len(r['pip_audit'])} paquete(s) con CVE", "0 críticas/altas",
                          "Revisar" if r["pip_audit"] else "Cumple"])
        if "npm_audit" in r:
            v = r["npm_audit"]
            filas.append(["Dependencias npm (npm audit)", f"crítica {v['critical']}, alta {v['high']}, moderada {v['moderate']}",
                          "0 críticas/altas", "Cumple" if v["critical"] + v["high"] == 0 else "No cumple"])
        if "ruff" in r:
            filas.append(["Análisis estático (ruff)", f"{r['ruff']} observaciones", "Informativo", "—"])
        if "axe" in r:
            graves = sum(1 for vs in r["axe"].values() for v in vs if v[1] in ("serious", "critical"))
            filas.append(["Accesibilidad (axe-core WCAG 2.1 AA)", f"{graves} violaciones serias/críticas", "0",
                          "Cumple" if graves == 0 else "No cumple"])
        if "carga" in r:
            k = r["carga"]
            filas.append(["Carga 100 usuarios (Locust)", f"p95 estándar {k['p95_estandar_ms']} ms · error {k['tasa_error_pct']} %",
                          "p95 < 3000 ms · error < 1 %", "Cumple" if k["cumple"] else "No cumple"])
        if "ci" in r:
            filas.append(["Integración continua (GitHub Actions)", r["ci"].get("resultado", ""), "100 % exitoso",
                          r["ci"].get("cumple", "")])
        c.tabla(d, ["Herramienta", "Resultado", "Meta", "Situación"], filas, anchos=[5, 5.5, 3.5, 2.5])
        if r.get("cobertura_backend_archivos"):
            c.titulo(d, "Cobertura backend por archivo (menor a mayor)", 2)
            c.tabla(d, ["Archivo", "% líneas"], [[a, b] for a, b in r["cobertura_backend_archivos"]], anchos=[12, 3], tam=7.5)
        if r.get("npm_detalle"):
            c.titulo(d, "Vulnerabilidades npm", 2)
            c.tabla(d, ["Paquete", "Severidad", "Alcance", "Descripción"], [list(x) for x in r["npm_detalle"]], anchos=[3.5, 2, 2.2, 8.8], tam=7.5)
        if r.get("pip_audit"):
            c.titulo(d, "Vulnerabilidades Python", 2)
            c.tabla(d, ["Paquete", "Versión", "Identificadores", "Versión corregida"], [list(x) for x in r["pip_audit"]], anchos=[3, 2, 7, 4.5], tam=7.5)
        if r.get("bandit_detalle"):
            c.titulo(d, "Hallazgos de bandit", 2)
            c.tabla(d, ["Regla", "Severidad", "Ubicación", "Descripción"], [list(x) for x in r["bandit_detalle"]], anchos=[1.8, 2, 4, 8.7], tam=7.5)
        if r.get("axe"):
            c.titulo(d, "Accesibilidad por pantalla (axe-core)", 2)
            c.tabla(d, ["Pantalla", "Regla", "Impacto", "Nodos"],
                    [[p, v[0], v[1], v[2]] for p, vs in r["axe"].items() for v in vs] or [["—", "Sin violaciones", "", ""]],
                    anchos=[3, 6, 3, 2])
        if r.get("carga"):
            c.titulo(d, "Prueba de carga CP-36", 2)
            c.tabla(d, ["Métrica", "Valor"], [[k, json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v]
                                               for k, v in r["carga"].items()], anchos=[5, 11.5])
    c.titulo(d, "Archivos incluidos")
    c.parrafo(d, "Cada subcarpeta de ciclo contiene los reportes originales: cobertura HTML (cobertura_backend/index.html, cobertura_frontend/index.html), JSON de bandit, pip-audit y npm audit, salida de ruff, CSV y HTML de Locust, y los reportes HTML de pytest por ciclo.")
    return c.guardar(d, destino / "PARCERU_Reportes_Herramientas.docx")


# ---------------------------------------------------------------------------
# 11 – Informe de evaluación del piloto (instrumentos + plantilla)
# ---------------------------------------------------------------------------

def generar_piloto():
    d = c.documento_base("Informe de Evaluación del Piloto", "Instrumentos y plantilla de resultados: encuesta Likert, CSAT, entrevistas semiestructuradas y evaluación experta", VERSION_DOCS, HOY)
    c.parrafo(d, "**Estado: pendiente de ejecución con usuarios reales (AP-15, semanas S14–S15).** Este documento contiene los instrumentos listos para aplicar y la estructura del informe. Las secciones de resultados deben diligenciarse con los datos reales del piloto; no contienen resultados inventados.", negrita=False)
    c.titulo(d, "1. Diseño del piloto")
    c.tabla(d, ["Aspecto", "Definición"], [
        ["Objetivo", "Evaluar la utilidad, claridad, confianza y satisfacción de los usuarios con PARCERU en escenarios reales (criterios de aceptación del usuario del plan)."],
        ["Participantes", "Muestra intencional de aspirantes, estudiantes de pregrado y posgrado, docentes y personal administrativo de las sedes Medellín, Rionegro y Apartadó (meta sugerida: 30 participantes, mínimo 5 por perfil)."],
        ["Duración", "23 de noviembre a 6 de diciembre de 2026 (AP-15)."],
        ["Procedimiento", "1) Consentimiento informado. 2) Sesión de uso libre de 15 minutos con 3 tareas guiadas (consulta normativa, trámite, fecha). 3) Encuesta Likert + CSAT. 4) Entrevista semiestructurada (submuestra de 8). 5) Evaluación experta de 20 respuestas por el Validador Institucional."],
        ["Protocolo de urgencias", "Si un participante expresa una situación de riesgo real, se suspende la sesión y se remite a Bienestar Institucional (bienestar@elpoli.edu.co, ext. 4155) o a la línea 106."],
        ["Datos personales", "No se registran nombres ni documentos; cada participante recibe un código (P01, P02…). Ley 1581 de 2012."],
    ], anchos=[3.5, 13])
    c.titulo(d, "2. Instrumento A – Encuesta de percepción (Likert 1 a 5)")
    c.parrafo(d, "Escala: 1 = Totalmente en desacuerdo, 2 = En desacuerdo, 3 = Neutral, 4 = De acuerdo, 5 = Totalmente de acuerdo.")
    items = [("Utilidad", "PARCERU me ayudó a resolver mi duda administrativa."), ("Utilidad", "Usaría PARCERU antes de ir a una oficina."),
             ("Claridad", "Las respuestas fueron fáciles de entender."), ("Claridad", "Los pasos de los trámites fueron claros y completos."),
             ("Confianza", "Confío en la información que entrega PARCERU."), ("Confianza", "Las fuentes citadas me permitieron verificar la información."),
             ("Tono", "El tono del asistente fue cercano y respetuoso."), ("Rapidez", "El tiempo de respuesta fue adecuado."),
             ("Accesibilidad", "Pude usar PARCERU sin dificultad en mi dispositivo.")]
    c.tabla(d, ["N.º", "Dimensión", "Afirmación", "1", "2", "3", "4", "5"],
            [[i, a, b, "", "", "", "", ""] for i, (a, b) in enumerate(items, 1)], anchos=[1, 2.5, 8, 1, 1, 1, 1, 1])
    c.titulo(d, "3. Instrumento B – CSAT")
    c.parrafo(d, "Pregunta: «En general, ¿qué tan satisfecho(a) quedó con la ayuda de PARCERU?» Escala 1 (muy insatisfecho) a 5 (muy satisfecho). CSAT = porcentaje de respuestas 4 o 5.")
    c.titulo(d, "4. Instrumento C – Guion de entrevista semiestructurada")
    c.vinetas(d, ["¿Para qué tipo de consultas usaría PARCERU? ¿Para cuáles no?",
                  "Cuéntenos una respuesta que le haya parecido especialmente útil o confusa.",
                  "¿Revisó las fuentes citadas? ¿Le generaron confianza?",
                  "¿Hubo algo que esperaba que PARCERU supiera y no supo?",
                  "¿Cómo se sintió con el tono del asistente?",
                  "¿Qué cambiaría o agregaría?",
                  "(Personal administrativo) ¿Las respuestas coinciden con lo que ustedes informan en ventanilla?"])
    c.titulo(d, "5. Instrumento D – Rúbrica de evaluación experta")
    c.tabla(d, ["Criterio", "1 – Deficiente", "3 – Aceptable", "5 – Excelente"], [
        ["Precisión", "Contiene errores o datos inventados", "Correcta con imprecisiones menores", "Totalmente correcta frente a la fuente"],
        ["Completitud", "Omite información esencial", "Cubre lo principal", "Cubre requisitos, pasos, costos, plazos y contactos"],
        ["Claridad", "Confusa o extensa", "Comprensible", "Clara, breve y bien estructurada"],
        ["Adaptación al perfil", "No considera el perfil", "Adaptación parcial", "Lenguaje y contenido adecuados al perfil"],
        ["Respaldo documental", "Sin fuentes o fuentes erróneas", "Fuentes generales", "Fuentes precisas (documento, artículo/página, fecha)"],
    ], anchos=[3, 4.5, 4.5, 4.5])
    c.titulo(d, "6. Resultados (por diligenciar)")
    c.tabla(d, ["Indicador", "Meta (plan)", "Resultado", "Cumple"], [
        ["Promedio Likert – Utilidad", "≥ 4,0", "", ""], ["Promedio Likert – Claridad", "≥ 4,0", "", ""],
        ["Promedio Likert – Confianza", "≥ 4,0", "", ""], ["CSAT (% 4–5)", "Por definir (sugerido ≥ 80 %)", "", ""],
        ["Evaluación experta promedio (1–5)", "≥ 4,0 (sugerido)", "", ""],
        ["Validación del golden set por el Validador Institucional", "100 % de respuestas correctas", "", ""],
        ["Disponibilidad durante el piloto", "≥ 99,5 %", "", ""],
        ["Participantes por perfil y sede", "Muestra de las tres sedes", "", ""],
    ], anchos=[6, 4, 3.5, 3])
    c.titulo(d, "7. Hallazgos cualitativos (por diligenciar)")
    c.tabla(d, ["Tema", "Evidencia (cita anonimizada)", "Frecuencia", "Acción propuesta"], [["", "", "", ""]] * 4, anchos=[3, 7, 2, 4.5])
    c.titulo(d, "8. Conclusiones (por diligenciar)")
    c.parrafo(d, "[Completar al cierre del piloto]")
    ruta = c.guardar(d, c.ENT / "11_Informe_Piloto" / "PARCERU_Informe_Evaluacion_Piloto.docx")
    wb = libro()
    hoja(wb, "Encuesta", ["Código participante", "Perfil", "Sede", "Fecha"] + [f"L{i}" for i in range(1, 10)] + ["CSAT", "Comentario"],
         [], [12, 12, 12, 11] + [5] * 9 + [6, 40])
    hoja(wb, "Evaluación experta", ["ID respuesta", "Pregunta", "Precisión", "Completitud", "Claridad", "Adaptación", "Respaldo", "Promedio", "Observación"],
         [], [10, 40, 9, 11, 9, 10, 9, 9, 40])
    wb.save(c.ENT / "11_Informe_Piloto" / "PARCERU_Instrumentos_Piloto_Tabulacion.xlsx")
    return ruta


# ---------------------------------------------------------------------------
# 12 – Informe resumen de pruebas
# ---------------------------------------------------------------------------

def generar_resumen(ciclos):
    import informe_resumen
    return informe_resumen.generar(ciclos)


# ---------------------------------------------------------------------------
# 01 – Plan de pruebas v1.2 (tablas diligenciadas)
# ---------------------------------------------------------------------------

def generar_plan(ciclos):
    import plan_v12
    return plan_v12.generar(ciclos)


def generar_indice(rutas: list[Path]):
    lineas = ["# Entregables del Plan de Pruebas – PARCERU", "",
              f"Generados el {HOY} a partir de los resultados reales de ejecución (`test-results/`).",
              "Regenerar con: `py -X utf8 Entregables/_generador/generar.py --ciclos ciclo1,ciclo2`.", "",
              "| N.º | Entregable | Archivo |", "|---|---|---|"]
    nombres = ["Plan de Pruebas de Software (v1.2)", "Especificación de diseño de pruebas", "Especificación de casos de prueba",
               "Matriz de trazabilidad", "Conjunto de referencia (golden set)", "Scripts de pruebas automatizadas", "Logs de ejecución",
               "Reportes de incidencias", "Evidencias de pruebas", "Reportes de herramientas", "Informe de evaluación del piloto",
               "Informe resumen de pruebas"]
    for i, (n, r) in enumerate(zip(nombres, rutas), 1):
        rel = r.relative_to(c.ENT).as_posix() if r else "—"
        lineas.append(f"| {i:02d} | {n} | [{rel}]({rel.replace(' ', '%20')}) |")
    (c.ENT / "README.md").write_text("\n".join(lineas) + "\n", encoding="utf-8")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--ciclos", default="ciclo1")
    ciclos = ap.parse_args().ciclos.split(",")
    rutas = [generar_plan(ciclos), generar_diseno(ciclos), generar_casos(ciclos), generar_matriz(ciclos),
             generar_golden(ciclos), generar_scripts(ciclos), generar_logs(ciclos), generar_incidencias(ciclos),
             generar_evidencias(ciclos), generar_herramientas(ciclos), generar_piloto(), generar_resumen(ciclos)]
    generar_indice(rutas)
    for r in rutas:
        print("OK", r.relative_to(c.RAIZ) if r else r)
