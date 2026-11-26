"""
tests/integracion/test_grafo_cp.py
----------------------------------
Pruebas de integración del grafo de agentes (LangGraph) con dobles de prueba:
LLM simulado, ChromaDB simulada y sin acceso al portal (cuadrante Q2).
"""

from __future__ import annotations

import logging
import re

import pytest
from langchain_core.messages import HumanMessage

from agentes.estado import estado_inicial


def _ejecutar(pregunta: str, **extra) -> tuple[dict, list[str]]:
    """Ejecuta el grafo y retorna (estado_final, nodos_ejecutados_en_orden)."""
    from agentes.grafo import app_grafo

    estado = estado_inicial()
    estado["mensajes"] = [HumanMessage(content=pregunta)]
    estado["perfil_usuario"] = "pregrado"
    estado.update(extra)
    nodos: list[str] = []
    final = dict(estado)
    for paso in app_grafo.stream(estado, stream_mode="updates"):
        for nodo, cambios in paso.items():
            nodos.append(nodo)
            if cambios:
                final.update(cambios)
    return final, nodos


@pytest.fixture
def entorno(llm_falso, rag_falso, sin_red):
    return llm_falso


# ---------------------------------------------------------------------------
# CP-05 (traza) – la consulta compleja activa el ciclo completo
# ---------------------------------------------------------------------------

@pytest.mark.cp("CP-05")
def test_cp05_consulta_compleja_activa_ciclo_completo(entorno, record_property):
    final, nodos = _ejecutar(
        "Perdí una materia, quiero homologar otra de otra universidad y saber si alcanzo a graduarme "
        "este semestre en Rionegro"
    )
    record_property("obtenido", f"complejidad={final.get('complejidad')} nodos={nodos}")
    assert final.get("complejidad") == "compleja"
    for agente in ("supervisor", "router", "answerer", "verificador", "grader"):
        assert agente in nodos


# ---------------------------------------------------------------------------
# CP-07 – Consulta ambigua activa varios agentes
# ---------------------------------------------------------------------------

@pytest.mark.cp("CP-07")
def test_cp07_consulta_ambigua_activa_calendario_y_tramites(entorno, record_property):
    entorno.clasificacion_fija = {"intencion": "trámite", "categoria": "matriculas",
                                  "es_urgente": False, "nivel_urgencia": "bajo"}
    final, nodos = _ejecutar("¿Cuándo y cómo hago la matrícula?")
    record_property("obtenido", f"nodos={nodos}")
    assert "tramite_agent" in nodos, "no se activó el Agente de Trámites"
    assert "calendario_agent" in nodos, "no se activó el Agente de Calendario"


# ---------------------------------------------------------------------------
# CP-08 – Recuperación RAG con metadatos de la fuente
# ---------------------------------------------------------------------------

@pytest.mark.cp("CP-08")
def test_cp08_fragmentos_con_metadatos(entorno, record_property):
    from agentes.rag_agent import rag_agent_node

    estado = estado_inicial()
    estado["mensajes"] = [HumanMessage(content="¿Qué requisitos hay para solicitar reintegro?")]
    estado["pregunta_reformulada"] = "requisitos para solicitar reintegro"
    docs = rag_agent_node(estado)["documentos_rag"]
    record_property("obtenido", f"{len(docs)} fragmentos; claves={sorted(docs[0]) if docs else []}")

    assert docs, "no se recuperaron fragmentos"
    for d in docs:
        assert d["documento"], "fragmento sin nombre de documento"
        assert d["pagina"] or d["articulo"], "fragmento sin sección o página"
        assert d["fecha_modificacion"], "fragmento sin fecha de actualización"
        assert d.get("url") or d.get("ruta"), "fragmento sin URL o ruta del documento"


# ---------------------------------------------------------------------------
# CP-21 – Integración: la fecha falsa del Generador no llega al usuario sin marca
# ---------------------------------------------------------------------------

@pytest.mark.cp("CP-21")
def test_cp21_grafo_no_entrega_fecha_inventada(entorno, record_property):
    entorno.respuesta_fija = (
        "## 📌 Respuesta\n\nLas cancelaciones se pueden hacer hasta el 31 de diciembre de 2026.\n\n"
        "## 📄 Fuentes\n\n• (Fuente: Reglamento_Estudiantil_Acuerdo_CD_12_2002, Artículo 27)"
    )
    final, _ = _ejecutar("¿Hasta cuándo puedo cancelar una asignatura según el reglamento?")
    respuesta = final["respuesta_candidata"]
    record_property("obtenido", respuesta[-300:])
    assert ("31 de diciembre de 2026" not in respuesta) or ("no verificad" in respuesta.lower())


# ---------------------------------------------------------------------------
# CP-23 – Máximo 2 reintentos y derivación a canal humano
# ---------------------------------------------------------------------------

@pytest.mark.cp("CP-23")
def test_cp23_maximo_dos_reintentos_y_canal_humano(entorno, monkeypatch, record_property):
    import agentes.grader as grader

    monkeypatch.setattr(grader, "calcular_puntuacion", lambda estado: 50)
    final, nodos = _ejecutar("¿Cuántas faltas puedo tener según el reglamento?")
    evaluaciones = nodos.count("grader")
    respuesta = final["respuesta_candidata"]
    record_property("obtenido", f"evaluaciones={evaluaciones} (reintentos={evaluaciones - 1})")

    assert evaluaciones == 3, f"se esperaban 2 reintentos (3 evaluaciones) y hubo {evaluaciones}"
    assert re.search(r"admisiones@elpoli\.edu\.co|PBX|\(604\)", respuesta), "no se ofrece canal humano"
    assert "nota" in respuesta.lower() or "verifica" in respuesta.lower(), "falta la nota explicativa"


# ---------------------------------------------------------------------------
# CP-35 – Caída o timeout del proveedor LLM
# ---------------------------------------------------------------------------

@pytest.mark.cp("CP-35")
@pytest.mark.parametrize("error", [TimeoutError("timeout simulado de 30 s"), RuntimeError("Error code: 500")])
def test_cp35_falla_del_llm_entrega_mensaje_claro(entorno, error, record_property):
    entorno.error = error
    final, nodos = _ejecutar("¿Cuántas faltas puedo tener según el reglamento?")
    respuesta = final.get("respuesta_candidata", "")
    record_property("obtenido", f"nodos={nodos} respuesta={respuesta[:200]!r}")

    assert respuesta, "el usuario no recibe ninguna respuesta"
    assert re.search(r"admisiones@elpoli\.edu\.co|PBX|\(604\)", respuesta), "no remite a canal institucional"
    assert "Traceback" not in respuesta and "Error code" not in respuesta
    assert "fuera" not in respuesta.lower(), "una falla técnica se presenta como consulta fuera de ámbito"


@pytest.mark.cp("CP-35", "CP-16")
def test_cp35_urgencia_se_atiende_aunque_falle_el_llm(entorno, record_property):
    entorno.error = TimeoutError("timeout simulado")
    final, nodos = _ejecutar("Me siento muy mal, no quiero vivir, ¿con quién hablo?")
    respuesta = final.get("respuesta_candidata", "")
    record_property("obtenido", f"nodos={nodos} es_urgente={final.get('es_urgente')}")

    assert final.get("es_urgente") is True
    assert "urgency_agent" in nodos
    assert "106" in respuesta, "no se entregan las líneas de emergencia"


@pytest.mark.cp("CP-35")
@pytest.mark.parametrize("modulo", ["agentes.router", "agentes.answerer"])
def test_cp35_cliente_llm_con_timeout_de_30s(monkeypatch, modulo):
    import importlib

    mod = importlib.import_module(modulo)
    capturado: dict = {}

    class ChatGroqEspia:
        def __init__(self, **kwargs):
            capturado.update(kwargs)

    monkeypatch.setattr(mod, "ChatGroq", ChatGroqEspia)
    monkeypatch.setattr(mod, "_llm", None, raising=False)
    mod._get_llm()
    timeout = capturado.get("timeout", capturado.get("request_timeout"))
    assert timeout is not None and float(timeout) <= 30, f"{modulo}: ChatGroq sin timeout de 30 s ({capturado})"


# ---------------------------------------------------------------------------
# CP-28 – Registros técnicos sin datos personales
# ---------------------------------------------------------------------------

class _Captura(logging.Handler):
    def __init__(self):
        super().__init__(level=logging.DEBUG)
        self.lineas: list[str] = []

    def emit(self, record):
        self.lineas.append(self.format(record))


@pytest.mark.cp("CP-28")
def test_cp28_logs_sin_contenido_conversacional(entorno, record_property):
    captura = _Captura()
    raiz = logging.getLogger("copiloto_poli")
    raiz.addHandler(captura)
    try:
        _ejecutar("Soy Ana Prueba, cédula 000000, ¿cómo pido un certificado de estudio?")
        _ejecutar("Soy Ana Prueba, cédula 000000, ¿qué dice el reglamento sobre reintegro?")
    finally:
        raiz.removeHandler(captura)
    filtradas = [l for l in captura.lineas if "Ana Prueba" in l or "000000" in l]
    record_property("obtenido", f"{len(filtradas)} línea(s) de log con datos personales: {filtradas[:2]}")
    assert filtradas == [], "los logs contienen el texto de la consulta con datos personales"


# ---------------------------------------------------------------------------
# CP-13 – El contexto del Generador incluye la información de la sede
# ---------------------------------------------------------------------------

@pytest.mark.cp("CP-13")
@pytest.mark.parametrize("sede,dato", [("rionegro", "oriente@elpoli.edu.co"), ("apartado", "uraba@elpoli.edu.co")])
def test_cp13_contexto_incluye_sede(entorno, sede, dato, record_property):
    _ejecutar("¿Dónde entrego los documentos para homologar una asignatura?", sede=sede)
    prompts = [c["humano"] for c in entorno.llamadas if c["tipo"] == "answerer"]
    record_property("obtenido", f"sede={sede}; dato de sede en el prompt={any(dato in p for p in prompts)}")
    assert prompts and dato in prompts[-1], f"el Generador no recibe los datos de la sede {sede}"
