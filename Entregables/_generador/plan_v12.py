"""
Genera el Plan de Pruebas v1.2: copia del plan v1.1 con las tablas de ejecución
diligenciadas a partir de los resultados reales (casos, registro de ejecución,
resumen por ciclo, registro consolidado de defectos y estado de actividades).
"""

from __future__ import annotations

import json
import re

import docx

import comun as c

ESTADO_ACT = "fuentes/estado_actividades.json"


def _marcar_estado(estado: str) -> str:
    return "   ".join(("☒ " if e == estado else "☐ ") + e for e in c.ESTADOS)


def _fila_por_texto(t, texto):
    for f in t.rows:
        if c._txt(f.cells[0]) == texto:
            return f
    return None


def _ultimo_resultado(caso, por_ciclo, ciclos):
    for ci in reversed(ciclos):
        if caso in por_ciclo[ci]:
            return ci, por_ciclo[ci][caso]
    return None, None


def generar(ciclos: list[str]):
    d = docx.Document(str(c.PLAN_DOCX))
    por_ciclo = {ci: c.resultado_por_caso(ci) for ci in ciclos}
    defs = c.defectos()
    bugs_caso = c.defectos_por_caso()
    estado_bug = {x["id"]: x["estado"] for x in defs}
    casos_plan = c.casos_del_plan()

    for t in d.tables:
        cab = c._txt(t.rows[0].cells[0])

        # Historial de versiones
        if cab == "Fecha" and c._txt(t.rows[0].cells[1]) == "Versión":
            f = t.add_row().cells
            for i, v in enumerate([c.HOY if hasattr(c, "HOY") else "", "1.2", "Equipo Proyecto PARCERU",
                                   "Se diligencian los resultados de ejecución de los ciclos ("
                                   + ", ".join(ciclos) + "), el registro de ejecución, el estado de las actividades y el "
                                   "registro consolidado de defectos, con base en la ejecución automatizada de la suite de pruebas."]):
                c.escribir_celda(f[i], v, tam=8)
            from datetime import date
            c.escribir_celda(f[0], date.today().strftime("%d/%m/%Y"), tam=8)

        # Detalle de cada caso
        m = re.match(r"(CP-\d\d) – ", cab)
        if m and len(t.rows) >= 12:
            caso = m.group(1)
            ci, r = _ultimo_resultado(caso, por_ciclo, ciclos)
            if r:
                obtenido = "; ".join(r["obtenido"]) or ("Todas las verificaciones automatizadas se cumplieron." if r["estado"] == "Aprobado" else "")
                if r["fallos"] and r["estado"] == "Fallido":
                    obtenido += ("\n" if obtenido else "") + "Fallo: " + " | ".join(f[:220] for f in r["fallos"][:2])
                c.escribir_celda(_fila_por_texto(t, "Resultado obtenido").cells[1], f"[{ci}] {obtenido}"[:1500], tam=8)
                c.escribir_celda(_fila_por_texto(t, "Estado").cells[1], _marcar_estado(r["estado"]), tam=8,
                                 color=c.COLOR_ESTADO.get(r["estado"]))
                c.escribir_celda(_fila_por_texto(t, "Fecha / ejecutor").cells[1],
                                 f"{c.fecha_corta(r['fecha'])} / {r['ejecutor']} · versión {r['version']}", tam=8)
                bs = bugs_caso.get(caso, [])
                c.escribir_celda(_fila_por_texto(t, "Defecto asociado").cells[1],
                                 ", ".join(f"{b} ({estado_bug[b]})" for b in bs) if bs else "Ninguno", tam=8)
            else:
                c.escribir_celda(_fila_por_texto(t, "Estado").cells[1], _marcar_estado("No ejecutado"), tam=8)

        # Resumen de ejecución por ciclo
        if cab == "Indicador" and len(t.columns) == 4:
            for col, ci in ((1, "ciclo1"), (2, "ciclo2")):
                if ci not in por_ciclo:
                    continue
                plan_ci = [k for k, v in casos_plan.items() if v.get("ciclo", "").replace(" ", "").lower() == ci]
                pc = por_ciclo[ci]
                ejec = [k for k in (plan_ci if ci == "ciclo1" else pc) if k in pc]
                est = [pc[k]["estado"] for k in ejec]
                abiertos = sum(1 for x in defs if x["severidad"] in ("Crítica", "Alta") and x["estado"] not in ("Cerrado", "Rechazado")
                               and (ci == "ciclo2" or True))
                registrados = sum(1 for x in defs if x.get("ciclo_deteccion", "ciclo1") == ci)
                valores = {"Casos ejecutados": f"{len(ejec)}", "Casos aprobados": f"{est.count('Aprobado')}",
                           "Casos fallidos": f"{est.count('Fallido')}", "Casos bloqueados": f"{est.count('Bloqueado')}",
                           "Defectos registrados (total)": f"{registrados}",
                           "Defectos críticos / altos abiertos": f"{abiertos if ci == ciclos[-1] else sum(1 for x in defs if x['severidad'] in ('Crítica', 'Alta') and x.get('ciclo_deteccion', 'ciclo1') == ci)}"}
                for fila in t.rows[1:]:
                    k = c._txt(fila.cells[0])
                    if k in valores:
                        c.escribir_celda(fila.cells[col], valores[k], tam=8)

        # Registro detallado por ciclo
        if cab == "Caso" and c._txt(t.rows[0].cells[1]) == "Fecha" and len(t.columns) == 6:
            ciclo_tabla = "ciclo1" if c._txt(t.rows[1].cells[0]) == "CP-01" else "ciclo2"
            if ciclo_tabla not in por_ciclo:
                continue
            pc = por_ciclo[ciclo_tabla]
            usados = set()
            for fila in t.rows[1:]:
                k = c._txt(fila.cells[0])
                if k in pc:
                    r = pc[k]
                    usados.add(k)
                    vals = [k, c.fecha_corta(r["fecha"]), r["ejecutor"].split(" (")[0], r["version"], r["estado"],
                            ", ".join(bugs_caso.get(k, [])) if r["estado"] == "Fallido" else ""]
                    for i, v in enumerate(vals):
                        c.escribir_celda(fila.cells[i], v, tam=8, color=c.COLOR_ESTADO.get(v) if i == 4 else None)
            if ciclo_tabla == "ciclo2":
                retest = [k for k in pc if k not in usados]
                filas_libres = [f for f in t.rows[1:] if c._txt(f.cells[0]) in ("Re-test", "Regresión") and not c._txt(f.cells[1])]
                for fila in filas_libres:
                    t._tbl.remove(fila._tr)
                for k in sorted(retest):
                    r = pc[k]
                    f = t.add_row().cells
                    vals = [f"{k} (re-test / regresión)", c.fecha_corta(r["fecha"]), r["ejecutor"].split(" (")[0], r["version"],
                            r["estado"], ", ".join(b for b in bugs_caso.get(k, []))]
                    for i, v in enumerate(vals):
                        c.escribir_celda(f[i], v, tam=8, color=c.COLOR_ESTADO.get(v) if i == 4 else None)

        # Registro consolidado de defectos
        if cab == "ID" and c._txt(t.rows[0].cells[1]) == "Título" and len(t.columns) == 9:
            for fila in list(t.rows[1:]):
                t._tbl.remove(fila._tr)
            for x in defs:
                f = t.add_row().cells
                vals = [x["id"], x["titulo"], ", ".join(x["casos"]), x["severidad"], x["prioridad"], x["estado"],
                        x["responsable"], x["apertura"], x.get("cierre", "")]
                for i, v in enumerate(vals):
                    c.escribir_celda(f[i], v, tam=7.5, color=c.COLOR_ESTADO.get(v) if i == 5 else None)

        # Estado de actividades (corte)
        if cab == "ID" and c._txt(t.rows[0].cells[1]) == "Actividad" and "Estado" in c._txt(t.rows[0].cells[3]):
            ruta = c.ENT / ESTADO_ACT
            if ruta.exists():
                estados = json.loads(ruta.read_text(encoding="utf-8"))
                for fila in t.rows[1:]:
                    k = c._txt(fila.cells[0])
                    if k in estados:
                        c.escribir_celda(fila.cells[3], estados[k], tam=8)

    for p in d.paragraphs:
        if p.text.strip().startswith("Fecha: 20/11/2026"):
            from datetime import date
            for r in p.runs:
                r.text = ""
            p.runs[0].text = f"Fecha: {date.today().strftime('%d/%m/%Y')} (versión 1.2)" if p.runs else ""
    destino = c.ENT / "01_Plan_de_Pruebas" / "PARCERU_IEEE829_Plan_de_Pruebas_v1.2.docx"
    return c.guardar(d, destino)
