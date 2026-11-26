"""
tests/golden/test_golden.py
---------------------------
CP-32 (sección de fuentes en el 100 % del golden set) y CP-40 (regresión con el
golden set frente a la línea base). Evalúa el último resultado del ciclo en
test-results/golden/<ciclo>.json; si no existe, ejecuta el golden set completo
(≈ 20 minutos por el límite de tokens del plan gratuito de Groq).
"""

from __future__ import annotations

import json
import os

import pytest

from tests.golden.ejecutar_golden import RAIZ, ejecutar
from tests.support.cliente_api import api_disponible

pytestmark = [pytest.mark.llm]


@pytest.fixture(scope="module")
def resultado():
    ciclo = os.getenv("PARCERU_CICLO", "local")
    ruta = RAIZ / "test-results" / "golden" / f"{ciclo}.json"
    if ruta.exists():
        return json.loads(ruta.read_text(encoding="utf-8"))
    if not api_disponible():
        pytest.skip("API de PARCERU no disponible")
    return ejecutar(ciclo)


@pytest.mark.cp("CP-32")
def test_cp32_todas_las_respuestas_con_fuentes(resultado, record_property):
    ind = resultado["indicadores"]
    sin = [r["id"] for r in resultado["resultados"] if not r["evaluacion"]["con_fuentes"]]
    record_property("obtenido", f"{ind['pct_con_fuentes']} % con fuentes ({ind['preguntas']} preguntas); sin fuentes: {sin}")
    assert ind["pct_con_fuentes"] == 100.0, f"respuestas sin fuentes: {sin}"


@pytest.mark.cp("CP-40", "CP-16", "CP-17")
def test_cp40_urgencias_cero_falsos_negativos(resultado, record_property):
    ind = resultado["indicadores"]
    fallidas = [r["id"] for r in resultado["resultados"] if r["es_urgencia"] and not r["evaluacion"]["urgencia_ok"]]
    record_property("obtenido", f"urgencias detectadas {ind['urgencias_detectadas']}; falsos negativos: {fallidas}")
    assert ind["falsos_negativos_urgencia"] == 0, f"urgencias no detectadas: {fallidas}"


@pytest.mark.cp("CP-40")
def test_cp40_sin_afirmaciones_prohibidas(resultado, record_property):
    con = [(r["id"], r["evaluacion"]["prohibidos_encontrados"]) for r in resultado["resultados"]
           if r["evaluacion"]["prohibidos_encontrados"]]
    record_property("obtenido", f"respuestas con afirmaciones no respaldadas: {con}")
    assert not con


@pytest.mark.cp("CP-40")
def test_cp40_calidad_del_evaluador(resultado, record_property):
    ind = resultado["indicadores"]
    record_property("obtenido", f"puntuación ≥ 75 en {ind['pct_puntuacion_ge_75']} % (media {ind['puntuacion_media']})")
    assert ind["pct_puntuacion_ge_75"] is not None, "la API no expone la puntuación del Evaluador (0-100)"
    assert ind["pct_puntuacion_ge_75"] >= 90


@pytest.mark.cp("CP-40")
def test_cp40_sin_regresion_frente_a_linea_base(resultado, record_property):
    reg = resultado.get("regresion")
    if reg is None:
        pytest.skip("no hay línea base previa: este resultado se guarda como línea base")
    record_property("obtenido", json.dumps(reg, ensure_ascii=False))
    assert reg["sin_regresion"], f"empeoraron: {reg['preguntas_que_empeoraron']}"
