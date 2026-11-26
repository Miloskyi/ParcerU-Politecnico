"""
tests/api/test_api_cp.py
------------------------
Pruebas de API / servicio (FastAPI TestClient) con el grafo real y dobles de prueba
para el LLM, ChromaDB y el portal. Contratos, códigos de estado, autenticación,
validación de entrada, sesión y manejo de errores.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

ADMIN_KEY = "clave-admin-de-prueba"


@pytest.fixture
def cliente(llm_falso, rag_falso, sin_red, monkeypatch):
    monkeypatch.setenv("ADMIN_API_KEY", ADMIN_KEY)
    import agentes.doc_watcher as dw
    import backend.main as main

    # El monitor de documentos no debe descargar nada durante las pruebas de API
    monkeypatch.setattr(dw, "iniciar_scheduler", lambda: None)

    with TestClient(main.app, raise_server_exceptions=False) as c:
        c.llm = llm_falso
        yield c


def _chat(cliente, mensaje, **extra):
    return cliente.post("/api/chat", json={"mensaje": mensaje, "perfil": "pregrado", **extra})


# ---------------------------------------------------------------------------
# CP-01 (contrato) – consulta válida devuelve respuesta con fuentes
# ---------------------------------------------------------------------------

@pytest.mark.cp("CP-01", "CP-33")
def test_cp33_peticion_valida_200_con_fuentes(cliente, record_property):
    r = _chat(cliente, "¿Hasta cuándo puedo cancelar una asignatura este semestre?", sede="medellin")
    record_property("obtenido", f"HTTP {r.status_code}; claves={sorted(r.json()) if r.status_code == 200 else r.text[:200]}")
    assert r.status_code == 200
    cuerpo = r.json()
    assert cuerpo["respuesta"]
    assert "Fuentes" in cuerpo["respuesta"] or cuerpo["fuentes"] or cuerpo["documentos_info"]


# ---------------------------------------------------------------------------
# CP-02 / CP-03 – Validación de la longitud de la consulta
# ---------------------------------------------------------------------------

@pytest.mark.cp("CP-02")
@pytest.mark.parametrize("longitud,aceptada", [(1, False), (2, True), (1000, True), (1001, False)])
def test_cp02_valores_limite_longitud(cliente, longitud, aceptada, record_property):
    r = _chat(cliente, "a" * longitud)
    record_property("obtenido", f"{longitud} caracteres → HTTP {r.status_code}")
    if aceptada:
        assert r.status_code == 200
    else:
        assert r.status_code == 422, f"{longitud} caracteres debería rechazarse con 422 y se obtuvo {r.status_code}"
        assert "Traceback" not in r.text


@pytest.mark.cp("CP-03")
@pytest.mark.parametrize("mensaje", ["", "     "])
def test_cp03_rechaza_vacio_o_espacios(cliente, mensaje, record_property):
    r = _chat(cliente, mensaje)
    record_property("obtenido", f"{mensaje!r} → HTTP {r.status_code}")
    assert r.status_code == 422
    assert cliente.llm.llamadas == [], "la consulta vacía llegó al LLM"


# ---------------------------------------------------------------------------
# CP-33 – Peticiones inválidas
# ---------------------------------------------------------------------------

@pytest.mark.cp("CP-33")
def test_cp33_sin_mensaje_422_descriptivo(cliente):
    r = cliente.post("/api/chat", json={"perfil": "pregrado"})
    assert r.status_code == 422
    assert "mensaje" in r.text


@pytest.mark.cp("CP-33")
def test_cp33_perfil_inexistente_4xx(cliente, record_property):
    r = cliente.post("/api/chat", json={"mensaje": "¿Cuántas faltas puedo tener?", "perfil": "astronauta"})
    record_property("obtenido", f"perfil inexistente → HTTP {r.status_code}")
    assert 400 <= r.status_code < 500


@pytest.mark.cp("CP-33")
def test_cp33_error_interno_sin_traza(cliente, monkeypatch, record_property):
    import backend.main as main

    class GrafoRoto:
        def invoke(self, *_a, **_k):
            raise RuntimeError("detalle interno: ruta C:/secreta/config.py línea 42")

    monkeypatch.setattr(main, "get_grafo", lambda: GrafoRoto())
    r = _chat(cliente, "¿Cuántas faltas puedo tener?")
    record_property("obtenido", f"HTTP {r.status_code}: {r.text[:200]}")
    assert r.status_code >= 500 or "admisiones" in r.text.lower()
    assert "secreta" not in r.text and "línea 42" not in r.text, "la respuesta expone detalles internos"


# ---------------------------------------------------------------------------
# CP-34 – Autenticación de endpoints administrativos
# ---------------------------------------------------------------------------

@pytest.mark.cp("CP-34")
def test_cp34_metricas_requiere_token(cliente, record_property):
    sin = cliente.get("/api/admin/metricas")
    malo = cliente.get("/api/admin/metricas", headers={"X-API-Key": "invalida"})
    bueno = cliente.get("/api/admin/metricas", headers={"X-API-Key": ADMIN_KEY})
    record_property("obtenido", f"sin token {sin.status_code}, inválido {malo.status_code}, válido {bueno.status_code}")
    assert sin.status_code in (401, 403)
    assert malo.status_code in (401, 403)
    assert bueno.status_code == 200 and "total" in bueno.json()


@pytest.mark.cp("CP-34")
@pytest.mark.parametrize("metodo,ruta,cuerpo", [
    ("post", "/api/documentos/actualizar", {"url": "https://ejemplo.org/x.pdf"}),
    ("post", "/api/documentos/registrar", {"url": "https://ejemplo.org/x.pdf"}),
])
def test_cp34_endpoints_de_documentos_protegidos(cliente, metodo, ruta, cuerpo):
    r = getattr(cliente, metodo)(ruta, json=cuerpo)
    assert r.status_code in (401, 403), f"{ruta} se puede invocar sin autenticación (HTTP {r.status_code})"


@pytest.mark.cp("CP-34")
def test_cp34_chat_sigue_publico(cliente):
    assert _chat(cliente, "¿Cuántas faltas puedo tener?").status_code == 200


# ---------------------------------------------------------------------------
# CP-04 / CP-31 / CP-30 / CP-28 – Sesión conversacional
# ---------------------------------------------------------------------------

@pytest.mark.cp("CP-04")
def test_cp04_seguimiento_conserva_contexto(cliente, record_property):
    r1 = _chat(cliente, "¿Hasta cuándo puedo cancelar una asignatura este semestre?")
    sesion = r1.json().get("sesion_id")
    _chat(cliente, "¿Y qué pasa si me paso de esa fecha?", sesion_id=sesion)
    prompts = [c["humano"] for c in cliente.llm.llamadas if c["tipo"] == "answerer"]
    previa = "hasta cuándo puedo cancelar una asignatura este semestre"
    record_property("obtenido", f"sesion_id={sesion!r}; pregunta previa en el 2.º prompt={previa in prompts[-1].lower()}")
    assert sesion, "la API no devuelve un identificador de sesión"
    assert previa in prompts[-1].lower(), "la pregunta de seguimiento no recibe el contexto previo"


@pytest.mark.cp("CP-31")
def test_cp31_cambio_de_perfil_sin_reiniciar(cliente, record_property):
    r1 = cliente.post("/api/chat", json={"mensaje": "¿Qué opciones de grado existen?", "perfil": "aspirante"})
    sesion = r1.json().get("sesion_id")
    cliente.post("/api/chat", json={"mensaje": "¿Cuándo debo entregar el informe de seguimiento académico?",
                                    "perfil": "docente", "sesion_id": sesion})
    prompts = [c["humano"] for c in cliente.llm.llamadas if c["tipo"] == "answerer"]
    record_property("obtenido", f"HTTP aspirante={r1.status_code}; perfil docente en prompt={'PERFIL DEL USUARIO: docente' in prompts[-1]}")
    assert r1.status_code == 200, "el perfil 'aspirante' no es aceptado"
    assert "PERFIL DEL USUARIO: docente" in prompts[-1]
    assert "qué opciones de grado existen" in prompts[-1].lower(), "el cambio de perfil reinició la conversación"


@pytest.mark.cp("CP-30")
def test_cp30_infiere_y_conserva_sede(cliente, record_property):
    r1 = _chat(cliente, "Estudio en Apartadó, ¿dónde queda Bienestar?")
    sesion, sede = r1.json().get("sesion_id"), r1.json().get("sede")
    _chat(cliente, "¿Y cuál es el horario de atención?", sesion_id=sesion)
    prompts = [c["humano"] for c in cliente.llm.llamadas if c["tipo"] == "answerer"]
    record_property("obtenido", f"sede inferida={sede!r}")
    assert sede == "apartado"
    assert "uraba@elpoli.edu.co" in prompts[-1], "la segunda respuesta no usa la sede inferida"


@pytest.mark.cp("CP-28")
def test_cp28_cierre_de_sesion_elimina_contenido(cliente, record_property):
    import backend.main as main

    r = _chat(cliente, "Soy Ana Prueba, cédula 000000, ¿cómo pido un certificado?")
    sesion = r.json().get("sesion_id")
    assert sesion, "no hay manejo de sesión"
    cierre = cliente.delete(f"/api/sesion/{sesion}")
    almacen = getattr(main, "SESIONES", None)
    residuo = repr(getattr(almacen, "_datos", almacen))
    metricas = cliente.get("/api/admin/metricas", headers={"X-API-Key": ADMIN_KEY}).text
    record_property("obtenido", f"DELETE → {cierre.status_code}; dato ficticio tras cierre={'Ana Prueba' in residuo}")
    assert cierre.status_code in (200, 204)
    assert "Ana Prueba" not in residuo and "000000" not in residuo
    assert "Ana Prueba" not in metricas


@pytest.mark.cp("CP-28")
def test_cp28_sesion_expira_por_inactividad(cliente, monkeypatch):
    import backend.main as main

    r = _chat(cliente, "Soy Ana Prueba, ¿cómo pido un certificado?")
    sesion = r.json().get("sesion_id")
    assert sesion and hasattr(main, "SESIONES"), "no hay manejo de sesión"
    main.SESIONES.expirar_inactivas(ahora=main.SESIONES.ahora() + main.SESIONES.ttl_s + 1)
    assert not main.SESIONES.existe(sesion)


# ---------------------------------------------------------------------------
# CP-35 – Falla del LLM a través de la API
# ---------------------------------------------------------------------------

@pytest.mark.cp("CP-35")
def test_cp35_api_responde_con_mensaje_claro_si_falla_el_llm(cliente, record_property):
    cliente.llm.error = TimeoutError("timeout simulado")
    r = _chat(cliente, "¿Cuántas faltas puedo tener según el reglamento?")
    record_property("obtenido", f"HTTP {r.status_code}: {r.json().get('respuesta', '')[:160]!r}")
    assert r.status_code == 200
    assert "admisiones@elpoli.edu.co" in r.json()["respuesta"] or "PBX" in r.json()["respuesta"]
