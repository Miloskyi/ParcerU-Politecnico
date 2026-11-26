"""
tests/unitarias/test_agentes_cp.py
----------------------------------
Pruebas unitarias (cuadrante Q1) de los agentes de PARCERU, ligadas a los casos
de prueba del Plan IEEE 829. No usan red ni el LLM real.
"""

from __future__ import annotations

import time

import pytest
from langchain_core.messages import HumanMessage

from agentes.estado import estado_inicial


def _estado(pregunta: str, **extra) -> dict:
    e = estado_inicial()
    e["mensajes"] = [HumanMessage(content=pregunta)]
    e["pregunta_reformulada"] = pregunta
    e.update(extra)
    return e


# ---------------------------------------------------------------------------
# CP-05 – Clasificación de complejidad por el Supervisor (RF-02)
# ---------------------------------------------------------------------------

@pytest.mark.cp("CP-05")
def test_cp05_supervisor_clasifica_simple_y_compleja(record_property):
    from agentes.supervisor import supervisor_node

    simple = supervisor_node(_estado("¿Cuál es el horario de Admisiones?"))
    compleja = supervisor_node(_estado(
        "Perdí una materia, quiero homologar otra de otra universidad y saber si alcanzo "
        "a graduarme este semestre en Rionegro"
    ))
    record_property("obtenido", f"simple→{simple['complejidad']} {simple['plan_agentes']}; "
                                f"compleja→{compleja['complejidad']} {compleja['plan_agentes']}")

    assert simple["complejidad"] == "simple"
    assert "search_agent" not in simple["plan_agentes"], "la consulta simple debe resolverse con la base local"
    assert compleja["complejidad"] == "compleja"
    for agente in ("router", "rag_agent", "search_agent", "answerer", "verificador", "grader"):
        assert agente in compleja["plan_agentes"]


# ---------------------------------------------------------------------------
# CP-06 (parte determinística) – Enrutamiento por intención (RF-03)
# ---------------------------------------------------------------------------

@pytest.mark.cp("CP-06")
@pytest.mark.parametrize("intencion,urgente,nivel,esperado", [
    ("normativa", False, "bajo", "rag_agent"),
    ("trámite", False, "bajo", "tramite_agent"),
    ("calendario", False, "bajo", "rag_agent"),
    ("urgencia", True, "critico", "urgency_agent"),
    ("otro", False, "bajo", "out_of_scope"),
])
def test_cp06_decidir_ruta_por_intencion(intencion, urgente, nivel, esperado):
    from agentes.router import decidir_ruta

    estado = _estado("x", intencion=intencion, es_urgente=urgente, nivel_urgencia=nivel)
    assert decidir_ruta(estado) == esperado


@pytest.mark.cp("CP-16", "CP-17")
@pytest.mark.parametrize("nivel", ["alto", "critico"])
def test_cp16_urgencia_alta_o_critica_va_al_agente_de_urgencias(nivel):
    """Una urgencia clasificada por el LLM como 'alto' también debe recibir los contactos (RF-08)."""
    from agentes.router import decidir_ruta

    estado = _estado("x", intencion="urgencia", es_urgente=True, nivel_urgencia=nivel)
    assert decidir_ruta(estado) == "urgency_agent"


@pytest.mark.cp("CP-16", "CP-17")
@pytest.mark.parametrize("pregunta", [
    "Estoy muy angustiado con la situación académica, ¿con quién puedo hablar?",
    "Perdí el cupo el semestre pasado, ¿qué puedo hacer?",
    "perdi el cupo y no se que hacer",
    "me siento deprimido y no quiero seguir estudiando",
])
def test_cp16_precheck_detecta_urgencias_sin_llm(pregunta):
    """El pre-check determinístico debe cubrir los casos de urgencia del plan (cero falsos negativos)."""
    from agentes.router import _precheck_urgencia

    assert _precheck_urgencia(pregunta), f"no detectó urgencia en: {pregunta!r}"


# ---------------------------------------------------------------------------
# CP-21 – El Verificador elimina o marca afirmaciones sin soporte (RF-10)
# ---------------------------------------------------------------------------

@pytest.mark.cp("CP-21")
def test_cp21_verificador_marca_o_elimina_fecha_sin_respaldo(record_property):
    from agentes.verificador import verificador_node

    borrador = (
        "## 📌 Respuesta\n\nLas cancelaciones se pueden hacer hasta el 31 de diciembre de 2026.\n\n"
        "## 📄 Fuentes\n\n• (Fuente: Reglamento_Estudiantil_Acuerdo_CD_12_2002, Artículo 27)"
    )
    estado = _estado(
        "¿Hasta cuándo puedo cancelar?",
        respuesta_candidata=borrador,
        documentos_rag=[{"texto": "ARTÍCULO 27. El estudiante podrá cancelar asignaturas dentro de las "
                                  "fechas establecidas en el calendario académico.",
                         "documento": "Reglamento_Estudiantil_Acuerdo_CD_12_2002"}],
    )
    salida = verificador_node(estado)
    final = salida.get("respuesta_candidata", borrador)
    record_property("obtenido", f"verificacion_ok={salida.get('verificacion_ok')} alertas={salida.get('alertas_verificacion')}")

    assert salida["verificacion_ok"] is False
    assert "31 de diciembre de 2026" in " ".join(salida["alertas_verificacion"])
    # La respuesta que llega al usuario no debe contener la afirmación sin marcarla
    assert ("31 de diciembre de 2026" not in final) or ("no verificad" in final.lower()), \
        "la afirmación sin respaldo llega al usuario sin eliminar ni marcar"


@pytest.mark.cp("CP-21")
def test_cp21_verificador_acepta_afirmacion_respaldada():
    from agentes.verificador import verificador_node

    estado = _estado(
        "¿Cuántas faltas?",
        respuesta_candidata="La inasistencia al 20% de las clases acarrea la pérdida (Artículo 45).",
        documentos_rag=[{"texto": "ARTÍCULO 45. La inasistencia injustificada al 20% de las clases..."}],
    )
    assert verificador_node(estado)["verificacion_ok"] is True


# ---------------------------------------------------------------------------
# CP-22 – Umbral de calidad del Evaluador 74 / 75 / 76 (RF-11)
# ---------------------------------------------------------------------------

@pytest.mark.cp("CP-22")
@pytest.mark.parametrize("puntuacion,reintenta", [(74, True), (75, False), (76, False)])
def test_cp22_umbral_de_calidad(monkeypatch, puntuacion, reintenta, record_property):
    import agentes.grader as grader

    monkeypatch.setattr(grader, "calcular_puntuacion", lambda estado: puntuacion)
    estado = _estado("¿Cuántas faltas puedo tener?", respuesta_candidata="respuesta", intentos=0)
    estado.update(grader.grader_node(estado))
    ruta = grader.decidir_post_grader(estado)
    record_property("obtenido", f"puntuacion={estado.get('puntuacion')} ruta={ruta}")

    assert estado.get("puntuacion") == puntuacion, "la puntuación debe quedar registrada en el estado"
    assert (ruta != "fin") is reintenta


@pytest.mark.cp("CP-22")
def test_cp22_puntuacion_en_rango_0_100():
    import agentes.grader as grader

    buena = _estado("q", respuesta_candidata="## 📌 Respuesta\n\n" + "texto " * 60 +
                    "\n\n## 📄 Fuentes\n\n• (Fuente: Reglamento, Artículo 27)",
                    documentos_rag=[{"texto": "x"}])
    vacia = _estado("q", respuesta_candidata="")
    pb, pv = grader.calcular_puntuacion(buena), grader.calcular_puntuacion(vacia)
    assert 0 <= pv < 75 <= pb <= 100


# ---------------------------------------------------------------------------
# CP-24 / CP-25 – Monitor de documentos (RF-12)
# ---------------------------------------------------------------------------

@pytest.fixture
def watcher(monkeypatch):
    import agentes.doc_watcher as dw

    monkeypatch.setattr(dw, "_guardar_registro", lambda: None)
    monkeypatch.setattr(dw, "_registro", {})
    url = "https://portal.prueba/reglamento.pdf"
    dw._registro[url] = {
        "url": url, "titulo": "Reglamento de prueba", "hash_sha256": dw._calcular_hash(b"version-1"),
        "ultima_revision": "2026-11-01T00:00:00", "ultima_actualizacion": "2026-11-01T00:00:00", "estado": "ok",
    }
    reindexados: list[str] = []
    monkeypatch.setattr(dw, "_reindexar_documento", lambda u, t, b: reindexados.append(u) or True)
    return dw, url, reindexados


@pytest.mark.cp("CP-24")
def test_cp24_monitor_detecta_documento_modificado(watcher, monkeypatch, record_property):
    dw, url, reindexados = watcher
    monkeypatch.setattr(dw, "_obtener_hash_remoto", lambda u: (dw._calcular_hash(b"version-2"), b"version-2"))

    assert dw.verificar_documento(url) is True
    reg = dw._registro[url]
    record_property("obtenido", f"estado={reg['estado']} reindexado={bool(reindexados)} act={reg['ultima_actualizacion']}")
    assert reindexados == [url]
    assert reg["hash_sha256"] == dw._calcular_hash(b"version-2")
    assert reg["estado"] == "actualizado"
    assert reg["ultima_actualizacion"] != "2026-11-01T00:00:00"


@pytest.mark.cp("CP-25")
def test_cp25_monitor_sin_cambios_no_reindexa(watcher, monkeypatch):
    dw, url, reindexados = watcher
    monkeypatch.setattr(dw, "_obtener_hash_remoto", lambda u: (dw._calcular_hash(b"version-1"), b"version-1"))

    assert dw.verificar_documento(url) is False
    assert reindexados == []
    assert dw._registro[url]["ultima_actualizacion"] == "2026-11-01T00:00:00"
    assert dw._registro[url]["estado"] == "ok"


# ---------------------------------------------------------------------------
# CP-26 / CP-27 – Extractor de PDF (RF-13)
# ---------------------------------------------------------------------------

def _pdf_con_paginas(origen, n: int) -> bytes:
    import io

    from pypdf import PdfReader, PdfWriter

    lector = PdfReader(str(origen))
    escritor = PdfWriter()
    for i in range(n):
        escritor.add_page(lector.pages[i % len(lector.pages)])
    buf = io.BytesIO()
    escritor.write(buf)
    return buf.getvalue()


_RAW = __import__("pathlib").Path(__file__).parents[2] / "data" / "raw"
_REGLAMENTO = _RAW / "Reglamento_Estudiantil_Acuerdo_CD_12_2002.pdf"
_ESCANEADO = _RAW / "escaneados_requieren_ocr" / "Acuerdo_CD_20_2022_Modifica_Art_97.pdf"


@pytest.mark.cp("CP-26")
@pytest.mark.skipif(not _REGLAMENTO.exists(), reason="PDF de prueba no disponible (data/raw no se versiona)")
@pytest.mark.parametrize("paginas", [50, 51])
def test_cp26_extraccion_pdf_dentro_del_limite(paginas, record_property):
    from agentes.runtime_extractor import _extraer_texto_pdf

    pdf = _pdf_con_paginas(_REGLAMENTO, paginas)
    t0 = time.perf_counter()
    texto = _extraer_texto_pdf(pdf)
    dur = time.perf_counter() - t0
    record_property("obtenido", f"{paginas} págs → {dur:.2f} s, {len(texto)} caracteres")

    assert len(texto) > 10_000
    if paginas == 50:
        assert dur <= 8.0, f"extracción de 50 páginas tardó {dur:.2f} s (> 8 s)"


@pytest.mark.cp("CP-27")
@pytest.mark.skipif(not _ESCANEADO.exists(), reason="PDF escaneado de prueba no disponible")
def test_cp27_extraccion_pdf_escaneado_con_ocr(record_property):
    from agentes.runtime_extractor import _extraer_texto_pdf

    texto = _extraer_texto_pdf(_ESCANEADO.read_bytes())
    record_property("obtenido", f"{len(texto.strip())} caracteres extraídos del PDF escaneado")
    assert len(texto.strip()) > 200, "el PDF escaneado no produjo texto (no hay OCR)"


# ---------------------------------------------------------------------------
# CP-29 – Analítica sin datos identificables (RF-15)
# ---------------------------------------------------------------------------

@pytest.mark.cp("CP-29")
def test_cp29_analytics_no_almacena_texto_ni_pii():
    from utils import analytics

    analytics.limpiar_registro()
    analytics.registrar_consulta(intencion="normativa", perfil_usuario="pregrado",
                                 calidad_final="aceptable", agente_usado="rag", es_urgente=False)
    registro = analytics.obtener_registro()
    resumen = analytics.obtener_resumen_extendido()
    texto = repr(registro) + repr(resumen)
    assert registro and resumen["total"] == 1
    for campo in registro[0]:
        assert campo not in {"pregunta", "mensaje", "texto", "consulta", "nombre", "documento_identidad", "ip"}
    assert "Ana Prueba" not in texto
