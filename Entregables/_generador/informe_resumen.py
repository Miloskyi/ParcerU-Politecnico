"""
Informe resumen de pruebas (IEEE 829 – Test Summary Report): resultado final frente a
los criterios de aceptación del plan y recomendación de aceptación.
"""

from __future__ import annotations

from collections import Counter
from datetime import date

import comun as c
from generar import resumen_herramientas

CUMPLE, NO, PEND = "Cumple", "No cumple", "Pendiente"


def _estado_casos(ciclo, casos):
    pc = c.resultado_por_caso(ciclo)
    return {k: pc.get(k, {}).get("estado", "No ejecutado") for k in casos}


def criterios(ciclos: list[str]) -> list[list[str]]:
    final = ciclos[-1]
    casos = c.casos_del_plan()
    est = _estado_casos(final, casos)
    # Un caso cuenta como ejecutado si se ejecutó en cualquier ciclo; el estado vigente es el del último ciclo en que corrió
    for ci in ciclos[:-1]:
        for k, v in _estado_casos(ci, casos).items():
            if est[k] == "No ejecutado":
                est[k] = v
    n = len(casos)
    ejec = sum(e != "No ejecutado" for e in est.values())
    aprob = sum(e == "Aprobado" for e in est.values())
    p1 = [k for k, v in casos.items() if str(v.get("prioridad", "")).startswith("1")]
    p1_ok = sum(est[k] == "Aprobado" for k in p1)
    defs = c.defectos()
    crit_alt = [x["id"] for x in defs if x["severidad"] in ("Crítica", "Alta") and x["estado"] not in ("Cerrado", "Rechazado")]
    h = resumen_herramientas(final)
    g = c.golden_resultado(final) or {}
    gi = g.get("indicadores", {})
    traz = c.trazabilidad_del_plan()
    filas = []

    def fila(grupo, criterio, meta, resultado, estado):
        filas.append([grupo, criterio, meta, resultado, estado])

    fila("Completitud", "Requisitos cubiertos por al menos un caso", "100 % RF y RNF",
         f"{sum(1 for t in traz if t['casos'])}/{len(traz)} requisitos con casos", CUMPLE if all(t["casos"] for t in traz) else NO)
    fila("Completitud", "Casos de prioridad 1 ejecutados y aprobados", "100 %", f"{p1_ok}/{len(p1)} aprobados",
         CUMPLE if p1_ok == len(p1) else NO)
    fila("Completitud", "Casos ejecutados", "≥ 95 % del total", f"{ejec}/{n} ({100 * ejec / n:.0f} %)", CUMPLE if ejec / n >= 0.95 else NO)
    fila("Completitud", "Casos aprobados", "≥ 90 % de los ejecutados", f"{aprob}/{ejec} ({100 * aprob / max(ejec, 1):.0f} %)",
         CUMPLE if aprob / max(ejec, 1) >= 0.9 else NO)
    fila("Completitud", "Defectos críticos o altos abiertos", "0", f"{len(crit_alt)} ({', '.join(crit_alt) or '—'})",
         CUMPLE if not crit_alt else NO)
    ci = h.get("ci", {})
    fila("Completitud", "Pruebas unitarias en CI", "100 % exitosas", ci.get("resultado", "Ver reporte de CI"), ci.get("cumple", PEND))
    cb, cf = h.get("cobertura_backend"), h.get("cobertura_frontend")
    fila("Completitud", "Cobertura de código", "≥ 80 % backend / ≥ 70 % frontend (propuesta)",
         f"backend {cb if cb is not None else 'N/D'} % · frontend {cf if cf is not None else 'N/D'} %",
         CUMPLE if (cb or 0) >= 80 and (cf or 0) >= 70 else NO)
    carga = h.get("carga")
    fila("Técnico", "Tiempo de respuesta con 100 usuarios", "p95 < 3 s en consultas estándar",
         f"p95 {carga['p95_estandar_ms']} ms, error {carga['tasa_error_pct']} % (LLM simulado); latencia real media "
         f"{gi.get('latencia_media_s', 'N/D')} s" if carga else "Pendiente", (CUMPLE if carga["cumple"] else NO) if carga else PEND)
    fila("Técnico", "Clasificación del Router", "< 500 ms", f"CP-06: {est.get('CP-06')}", CUMPLE if est.get("CP-06") == "Aprobado" else NO)
    fila("Técnico", "Extracción de PDF de 50 páginas", "≤ 8 s", f"CP-26: {est.get('CP-26')}", CUMPLE if est.get("CP-26") == "Aprobado" else NO)
    fila("Técnico", "Golden set con sección de fuentes", "100 %", f"{gi.get('pct_con_fuentes', 'N/D')} %",
         CUMPLE if gi.get("pct_con_fuentes") == 100.0 else (PEND if not gi else NO))
    fila("Técnico", "Sin afirmaciones no verificadas en el golden set", "0",
         f"{gi.get('con_afirmaciones_prohibidas', 'N/D')} respuestas con afirmaciones prohibidas",
         CUMPLE if gi.get("con_afirmaciones_prohibidas") == 0 else (PEND if not gi else NO))
    fila("Técnico", "Puntuación del Evaluador ≥ 75 en el golden set", "≥ 90 % (propuesta)",
         f"{gi.get('pct_puntuacion_ge_75')} %" if gi.get("pct_puntuacion_ge_75") is not None else "La API no expone puntuación",
         CUMPLE if (gi.get("pct_puntuacion_ge_75") or 0) >= 90 else NO)
    fila("Técnico", "Casos de urgencia detectados", "100 % (cero falsos negativos)", f"{gi.get('urgencias_detectadas', 'N/D')}",
         CUMPLE if gi and gi.get("falsos_negativos_urgencia") == 0 else (PEND if not gi else NO))
    fila("Técnico", "Datos personales tras el cierre de sesión", "0", f"CP-28: {est.get('CP-28')}", CUMPLE if est.get("CP-28") == "Aprobado" else NO)
    npm = h.get("npm_audit", {})
    vul = (npm.get("critical", 0) + npm.get("high", 0)) if npm else None
    fila("Técnico", "Vulnerabilidades críticas o altas", "0 abiertas",
         f"npm: {vul} críticas/altas; Python: {len(h.get('pip_audit', []))} paquete(s) con CVE; CP-37: {est.get('CP-37')}",
         CUMPLE if vul == 0 and est.get("CP-37") == "Aprobado" else NO)
    fila("Técnico", "Disponibilidad durante el piloto", "≥ 99,5 %", "Se mide durante el piloto (AP-15)", PEND)
    fila("Técnico", "Contraste AA y navegación por teclado", "4 pantallas", f"CP-38: {est.get('CP-38')}",
         CUMPLE if est.get("CP-38") == "Aprobado" else NO)
    fila("Usuario", "Encuesta Likert (utilidad, claridad, confianza)", "≥ 4,0", "Piloto pendiente", PEND)
    fila("Usuario", "Validación del golden set por el Validador Institucional", "Respuestas correctas", "Pendiente de validación", PEND)
    fila("Usuario", "Aprobación formal del plan e informe", "Líder, Validador y docente asesor", "Pendiente de firmas", PEND)
    return filas


def generar(ciclos: list[str]):
    final = ciclos[-1]
    hoy = date.today().strftime("%d/%m/%Y")
    d = c.documento_base("Informe Resumen de Pruebas", "Resultado final frente a los criterios de aceptación y recomendación (IEEE 829 – Test Summary Report)", "1.0", hoy)
    casos = c.casos_del_plan()
    defs = c.defectos()
    filas_crit = criterios(ciclos)
    cuenta = Counter(f[4] for f in filas_crit)

    c.titulo(d, "1. Identificación")
    c.tabla(d, ["Elemento", "Detalle"], [
        ["Sistema", "PARCERU – Copiloto Administrativo Inteligente (backend FastAPI + LangGraph, frontend React)"],
        ["Repositorio", "https://github.com/Miloskyi/ParcerU-Politecnico"],
        ["Versiones probadas", "; ".join(f"{ci}: {(c.resultados(ci) or [{'version': 'N/D'}])[-1]['version']}" for ci in ciclos)],
        ["Ciclos ejecutados", ", ".join(ciclos)],
        ["Plan de referencia", "Plan de Pruebas IEEE 829 v1.1 (20/11/2026) y v1.2"],
    ], anchos=[4, 12.5])

    c.titulo(d, "2. Resumen de la ejecución")
    filas = []
    for ci in ciclos:
        pc = c.resultado_por_caso(ci)
        rs = c.resultados(ci)
        e = Counter(v["estado"] for v in pc.values())
        filas.append([ci, len(rs), f"{sum(r['estado'] == 'Aprobado' for r in rs)}/{len(rs)}", len(pc), e.get("Aprobado", 0),
                      e.get("Fallido", 0), e.get("Bloqueado", 0), len(casos) - len(pc)])
    c.tabla(d, ["Ciclo", "Pruebas automatizadas", "Pruebas aprobadas", "Casos ejecutados", "Aprobados", "Fallidos", "Bloqueados",
                "No ejecutados"], filas, anchos=[2, 2.4, 2.4, 2.2, 1.9, 1.9, 1.9, 2])
    pc_final = {}
    for ci in ciclos:
        pc_final.update(c.resultado_por_caso(ci))
    c.tabla(d, ["Caso", "Caso de prueba", "Prioridad", "Estado final", "Ciclo"], [
        [k, v["titulo"], v.get("prioridad"), pc_final.get(k, {}).get("estado", "No ejecutado"),
         next((ci for ci in reversed(ciclos) if k in c.resultado_por_caso(ci)), "—")]
        for k, v in casos.items()], anchos=[1.5, 7, 2.5, 2.5, 2], color_col=3, tam=7.5)

    c.titulo(d, "3. Defectos")
    sev = Counter((x["severidad"], x["estado"]) for x in defs)
    c.tabla(d, ["Severidad", "Registrados", "Cerrados", "Abiertos"], [
        [s, sum(v for (a, _), v in sev.items() if a == s), sev.get((s, "Cerrado"), 0),
         sum(v for (a, e), v in sev.items() if a == s and e not in ("Cerrado", "Rechazado"))]
        for s in ("Crítica", "Alta", "Media", "Baja")], anchos=[4, 4, 4, 4])
    abiertos = [x for x in defs if x["estado"] not in ("Cerrado", "Rechazado")]
    if abiertos:
        c.parrafo(d, "**Defectos abiertos y plan de corrección:**")
        c.tabla(d, ["ID", "Título", "Severidad", "Plan de corrección"],
                [[x["id"], x["titulo"], x["severidad"], x.get("plan", x.get("correccion", ""))] for x in abiertos],
                anchos=[1.5, 6, 2, 7], tam=7.5)

    c.titulo(d, "4. Resultado frente a los criterios de aceptación")
    c.tabla(d, ["Grupo", "Criterio", "Meta", "Resultado obtenido", "Estado"], filas_crit, anchos=[2, 4.5, 3.2, 5, 1.8],
            tam=7.5, color_col=4)
    c.parrafo(d, f"Criterios: {cuenta.get(CUMPLE, 0)} cumplen, {cuenta.get(NO, 0)} no cumplen y {cuenta.get(PEND, 0)} están pendientes de ejecución (piloto y validación institucional).")

    c.titulo(d, "5. Variaciones respecto al plan")
    c.vinetas(d, [
        "La prueba de carga de 100 usuarios (CP-36) se ejecutó con el proveedor LLM simulado (latencia realista), porque el plan gratuito de Groq admite 8.000 tokens por minuto (≈ 2 consultas por minuto). La latencia real se midió aparte con el golden set.",
        "Los casos de prioridad 3 se ejecutaron también en el Ciclo 1 (de forma anticipada), además del Ciclo 2.",
        "La autenticación de los endpoints administrativos se implementó con API key (cabecera X-API-Key), una de las dos opciones previstas en EP-19.",
        "OWASP ZAP y Lighthouse se reemplazaron por bandit, pip-audit, npm audit y axe-core, permitidos por el plan como herramientas equivalentes.",
    ])

    c.titulo(d, "6. Recomendación")
    tecnicos_no = [f for f in filas_crit if f[0] in ("Completitud", "Técnico") and f[4] == NO]
    if not tecnicos_no:
        rec = ("**Se recomienda la aceptación técnica del prototipo**, condicionada al cierre del piloto con usuarios reales, "
               "la validación del golden set por el Validador Institucional y las firmas de aprobación.")
    else:
        rec = ("**No se recomienda todavía la aceptación del prototipo.** Quedan criterios técnicos sin cumplir: "
               + "; ".join(f"{f[1]} ({f[3]})" for f in tecnicos_no)
               + ". Se recomienda corregir los defectos abiertos, repetir la regresión (golden set y suite automatizada) y completar el piloto antes de la aceptación.")
    c.parrafo(d, rec)
    c.titulo(d, "7. Aprobaciones")
    c.tabla(d, ["Nombre y apellido", "Cargo", "Fecha", "Firma"], [
        ["[Por completar]", "Líder de Proyecto (Project Manager / Product Owner)", "", ""],
        ["[Por completar]", "Validador Institucional (Stakeholder / Sponsor)", "", ""],
        ["[Por completar]", "Docente asesor / evaluador de Proyecto Integrador", "", ""],
    ], anchos=[4.5, 7, 2.5, 2.5])
    return c.guardar(d, c.ENT / "12_Informe_Resumen" / "PARCERU_Informe_Resumen_Pruebas.docx")
