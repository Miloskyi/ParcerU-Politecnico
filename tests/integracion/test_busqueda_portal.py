"""
tests/integracion/test_busqueda_portal.py
-----------------------------------------
CP-09 (límite de 10 solicitudes por minuto) y CP-10 (respeto de robots.txt) del
Agente de Búsqueda. El portal del Poli se reemplaza por una copia simulada con
respx (riesgo RP-07: no se generan solicitudes reales al portal institucional).
"""

from __future__ import annotations

import httpx
import pytest
import respx

from agentes.estado import estado_inicial

PORTAL = "https://www.politecnicojic.edu.co"

HTML_SIN_DOCS = "<html><body><h1>Normativa</h1><p>Sin documentos.</p></body></html>"


@pytest.fixture
def portal_simulado(monkeypatch):
    import agentes.runtime_extractor as rex

    monkeypatch.setattr(rex, "_cache_listado", {"ts": 0.0, "docs": []})
    monkeypatch.setattr(rex, "_cache_textos", {})
    try:
        import agentes.limitador_portal as lim  # disponible tras la corrección de BUG de CP-09
        lim.reiniciar()
    except ImportError:
        pass
    with respx.mock(assert_all_called=False) as mock:
        yield mock


def _consulta(texto: str) -> dict:
    e = estado_inicial()
    e["pregunta_reformulada"] = texto
    e["documentos_rag"] = []  # sin información local → se activa la búsqueda
    return e


@pytest.mark.cp("CP-09")
def test_cp09_no_supera_10_solicitudes_por_minuto(portal_simulado, record_property):
    from agentes.search_agent import search_agent_node

    portal_simulado.get(f"{PORTAL}/robots.txt").mock(return_value=httpx.Response(200, text="User-agent: *\nAllow: /\n"))
    ruta = portal_simulado.route(host="www.politecnicojic.edu.co").mock(
        return_value=httpx.Response(200, text=HTML_SIN_DOCS)
    )

    respuestas = [search_agent_node(_consulta(f"reglamento consulta de prueba número {i}")) for i in range(11)]
    solicitudes = [c.request for c in ruta.calls if not c.request.url.path.endswith("robots.txt")]
    record_property("obtenido", f"{len(solicitudes)} solicitudes al portal para 11 consultas en menos de 1 minuto")

    assert all("documentos_web" in r for r in respuestas), "alguna consulta terminó en error"
    assert len(solicitudes) <= 10, f"se hicieron {len(solicitudes)} solicitudes en el mismo minuto (máx. 10)"


@pytest.mark.cp("CP-10")
def test_cp10_respeta_robots_txt(portal_simulado, record_property):
    from agentes.search_agent import search_agent_node

    portal_simulado.get(f"{PORTAL}/robots.txt").mock(
        return_value=httpx.Response(200, text="User-agent: *\nDisallow: /reglamento-estudiantil\n")
    )
    ruta = portal_simulado.route(host="www.politecnicojic.edu.co").mock(
        return_value=httpx.Response(200, text=HTML_SIN_DOCS)
    )

    salida = search_agent_node(_consulta("¿Qué dice el reglamento estudiantil sobre reintegro?"))
    prohibidas = [str(c.request.url) for c in ruta.calls if c.request.url.path.startswith("/reglamento-estudiantil")]
    record_property("obtenido", f"accesos a ruta prohibida: {len(prohibidas)}")

    assert prohibidas == [], f"el agente accedió a rutas prohibidas por robots.txt: {prohibidas}"
    assert "documentos_web" in salida
