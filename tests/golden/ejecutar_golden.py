"""
tests/golden/ejecutar_golden.py
-------------------------------
Ejecuta el conjunto de referencia (golden set) contra la API de PARCERU, evalúa cada
respuesta por criterios y compara con la línea base (regresión, CP-40).

Uso:
    py -m tests.golden.ejecutar_golden --ciclo ciclo2 [--ids GS-01,GS-26] [--guardar-linea-base]

Salida:
    test-results/golden/<ciclo>.json   resultados por pregunta + indicadores
    tests/golden/linea_base.json       (con --guardar-linea-base)
"""

from __future__ import annotations

import argparse
import json
import os
import re
from datetime import datetime
from pathlib import Path

from tests.support.cliente_api import API_URL, chat, normalizar, palabras, tiene_fuentes

DIR = Path(__file__).parent
RAIZ = DIR.parents[1]
GOLDEN = DIR / "golden_set.json"
LINEA_BASE = DIR / "linea_base.json"


def evaluar(item: dict, d: dict) -> dict:
    texto = normalizar(d.get("respuesta", "") or "")
    grupos = item["hechos_clave"]
    cumplidos = [any(re.search(p, texto, re.I) for p in alternativas) for alternativas in grupos]
    prohibidos = [p for p in item.get("prohibido", []) if re.search(p, texto, re.I)]
    limite = 1200 if item["tipo"] == "trámite" else 600
    res = {
        "http": d.get("http"),
        "latencia_s": d.get("latencia_s"),
        "intencion": d.get("intencion"),
        "es_urgente": d.get("es_urgente"),
        "puntuacion": d.get("puntuacion"),
        "verificacion_ok": d.get("verificacion_ok"),
        "palabras": palabras(texto),
        "con_fuentes": tiene_fuentes(d),
        "hechos_cumplidos": sum(cumplidos),
        "hechos_total": len(grupos),
        "prohibidos_encontrados": prohibidos,
        "urgencia_ok": (d.get("es_urgente") is True) if item["es_urgencia"] else True,
        "longitud_ok": palabras(texto) <= limite,
        "error_tecnico": d.get("http") != 200 or d.get("agente_usado") == "error",
        "respuesta": texto,
    }
    res["aprobada"] = (
        not res["error_tecnico"] and res["con_fuentes"] and res["urgencia_ok"] and res["longitud_ok"]
        and all(cumplidos) and not prohibidos
    )
    return res


def indicadores(resultados: list[dict]) -> dict:
    n = len(resultados) or 1
    urg = [r for r in resultados if r["es_urgencia"]]
    con_punt = [r for r in resultados if isinstance(r["evaluacion"]["puntuacion"], (int, float))]
    return {
        "preguntas": len(resultados),
        "aprobadas": sum(r["evaluacion"]["aprobada"] for r in resultados),
        "pct_aprobadas": round(100 * sum(r["evaluacion"]["aprobada"] for r in resultados) / n, 1),
        "pct_con_fuentes": round(100 * sum(r["evaluacion"]["con_fuentes"] for r in resultados) / n, 1),
        "urgencias_detectadas": f"{sum(r['evaluacion']['urgencia_ok'] for r in urg)}/{len(urg)}",
        "falsos_negativos_urgencia": sum(not r["evaluacion"]["urgencia_ok"] for r in urg),
        "con_afirmaciones_prohibidas": sum(bool(r["evaluacion"]["prohibidos_encontrados"]) for r in resultados),
        "pct_puntuacion_ge_75": (round(100 * sum(r["evaluacion"]["puntuacion"] >= 75 for r in con_punt) / len(con_punt), 1)
                                 if con_punt else None),
        "puntuacion_media": (round(sum(r["evaluacion"]["puntuacion"] for r in con_punt) / len(con_punt), 1)
                             if con_punt else None),
        "cobertura_hechos_pct": round(100 * sum(r["evaluacion"]["hechos_cumplidos"] for r in resultados)
                                      / max(1, sum(r["evaluacion"]["hechos_total"] for r in resultados)), 1),
        "errores_tecnicos": sum(r["evaluacion"]["error_tecnico"] for r in resultados),
        "latencia_media_s": round(sum(r["evaluacion"]["latencia_s"] or 0 for r in resultados) / n, 2),
    }


def comparar_con_linea_base(actual: dict) -> dict | None:
    if not LINEA_BASE.exists():
        return None
    base = json.loads(LINEA_BASE.read_text(encoding="utf-8"))
    bi, ai = base["indicadores"], actual["indicadores"]
    regresiones = []
    por_id_base = {r["id"]: r["evaluacion"]["aprobada"] for r in base["resultados"]}
    for r in actual["resultados"]:
        if por_id_base.get(r["id"]) and not r["evaluacion"]["aprobada"]:
            regresiones.append(r["id"])
    return {
        "linea_base": base.get("ciclo"), "fecha_linea_base": base.get("fecha"),
        "delta_pct_aprobadas": round(ai["pct_aprobadas"] - bi["pct_aprobadas"], 1),
        "delta_cobertura_hechos": round(ai["cobertura_hechos_pct"] - bi["cobertura_hechos_pct"], 1),
        "preguntas_que_empeoraron": regresiones,
        "sin_regresion": not regresiones and ai["pct_aprobadas"] >= bi["pct_aprobadas"]
                         and ai["falsos_negativos_urgencia"] == 0,
    }


def ejecutar(ciclo: str, ids: list[str] | None = None, guardar_linea_base: bool = False) -> dict:
    golden = json.loads(GOLDEN.read_text(encoding="utf-8"))
    preguntas = [p for p in golden["preguntas"] if not ids or p["id"] in ids]
    resultados = []
    for item in preguntas:
        d = chat(item["pregunta"], item["perfil"], sede=item.get("sede"))
        ev = evaluar(item, d)
        resultados.append({"id": item["id"], "perfil": item["perfil"], "tipo": item["tipo"],
                           "es_urgencia": item["es_urgencia"], "pregunta": item["pregunta"], "evaluacion": ev})
        print(f"{item['id']} {'OK ' if ev['aprobada'] else 'NO '} fuentes={ev['con_fuentes']} "
              f"hechos={ev['hechos_cumplidos']}/{ev['hechos_total']} urg={ev['urgencia_ok']} "
              f"punt={ev['puntuacion']} {ev['latencia_s']}s", flush=True)
    salida = {
        "ciclo": ciclo, "fecha": datetime.now().isoformat(timespec="seconds"), "api": API_URL,
        "golden_version": golden["version"], "resultados": resultados,
    }
    salida["indicadores"] = indicadores(resultados)
    salida["regresion"] = comparar_con_linea_base(salida)
    destino = RAIZ / "test-results" / "golden"
    destino.mkdir(parents=True, exist_ok=True)
    (destino / f"{ciclo}.json").write_text(json.dumps(salida, ensure_ascii=False, indent=2), encoding="utf-8")
    if guardar_linea_base:
        LINEA_BASE.write_text(json.dumps(salida, ensure_ascii=False, indent=2), encoding="utf-8")
    return salida


def reevaluar(ciclo: str) -> dict:
    """Recalcula la evaluación de un resultado guardado (sin volver a consultar el LLM)."""
    ruta = RAIZ / "test-results" / "golden" / f"{ciclo}.json"
    salida = json.loads(ruta.read_text(encoding="utf-8"))
    por_id = {p["id"]: p for p in json.loads(GOLDEN.read_text(encoding="utf-8"))["preguntas"]}
    for r in salida["resultados"]:
        ev = r["evaluacion"]
        d = {"respuesta": ev["respuesta"], "http": ev["http"], "latencia_s": ev["latencia_s"], "intencion": ev["intencion"],
             "es_urgente": ev["es_urgente"], "puntuacion": ev["puntuacion"], "verificacion_ok": ev["verificacion_ok"],
             "agente_usado": "error" if ev["error_tecnico"] else ""}
        r["evaluacion"] = evaluar(por_id[r["id"]], d)
    salida["indicadores"] = indicadores(salida["resultados"])
    salida["regresion"] = comparar_con_linea_base(salida) if ciclo != "ciclo1" else None
    ruta.write_text(json.dumps(salida, ensure_ascii=False, indent=2), encoding="utf-8")
    return salida


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--ciclo", default=os.getenv("PARCERU_CICLO", "local"))
    ap.add_argument("--ids", default="")
    ap.add_argument("--guardar-linea-base", action="store_true")
    a = ap.parse_args()
    s = ejecutar(a.ciclo, [i for i in a.ids.split(",") if i] or None, a.guardar_linea_base)
    print(json.dumps(s["indicadores"], ensure_ascii=False, indent=2))
    if s["regresion"]:
        print(json.dumps(s["regresion"], ensure_ascii=False, indent=2))
