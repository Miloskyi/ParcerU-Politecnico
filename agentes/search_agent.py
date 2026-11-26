"""
agentes/search_agent.py
-----------------------
Nodo Search_Agent del Copiloto Administrativo del Poli JIC.

Realiza búsqueda en el portal oficial del Politécnico Colombiano Jaime
Isaza Cadavid cuando el RAG no tiene suficiente información (score < 0.6).

Estrategia en tres niveles:
  1. Extracción en runtime: recorre las páginas normativas del portal,
     descarga los PDFs pertinentes en memoria y los procesa en la misma
     consulta (via runtime_extractor).
  2. Fallback HTML: lista de documentos publicados en el reglamento
     estudiantil y los acuerdos directivos.
  3. Orientación del Portal Académico (Universitas XXI) si la pregunta es
     sobre oferta, horarios, cupos o notas (via portal_academico).

Uso:
    from agentes.search_agent import search_agent_node
"""

import re
from html import unescape
from urllib.parse import urljoin

import httpx

from agentes.estado import EstadoCopiloto
from utils import institucion as inst
from utils.logger import get_logger

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

_URL_PRINCIPAL = inst.URL_REGLAMENTO
_URL_FALLBACK = inst.URL_ACUERDOS_DIRECTIVOS
_HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; CopilotoPoliJIC/1.0)",
    "Accept": "text/html",
}
_TIMEOUT = 10  # segundos
_SCORE_UMBRAL = 0.6

# Enlaces de descarga jDownloads: href="/reglamento-estudiantil?task=download.send&amp;id=N...">Título</a>
_REGEX_DOCS = re.compile(
    r'href="([^"]*task=download\.send[^"]*)"[^>]*class="jd_download_url"[^>]*>([^<]+)</a>'
)
_BASE_NORMATIVA = inst.URL_PORTAL


# ---------------------------------------------------------------------------
# Helpers privados
# ---------------------------------------------------------------------------


def _es_consulta_portal(query: str) -> bool:
    """Detecta si la query probablemente necesita el Portal Académico."""
    from agentes.portal_academico import es_consulta_portal
    return es_consulta_portal(query)


def _extraer_documentos(html: str) -> list[dict]:
    """
    Extrae lista de documentos desde el HTML del portal normativo.

    Args:
        html: Contenido HTML de la respuesta.

    Returns:
        Lista de dicts con {titulo, url, texto}.
    """
    resultados = []
    for match in _REGEX_DOCS.finditer(html):
        ruta, titulo = unescape(match.group(1)), unescape(match.group(2)).strip()
        resultados.append(
            {
                "titulo": titulo,
                "url": urljoin(_BASE_NORMATIVA + "/", ruta),
                "contenido": f"Documento oficial publicado por el Poli JIC: {titulo}",
            }
        )
    logger.info("Search_Agent: extraídos %d documentos del HTML", len(resultados))
    return resultados


def _buscar_en_portal_html(query: str) -> list[dict]:
    """
    Realiza la petición HTTP al portal normativo (búsqueda HTML clásica).

    Args:
        query: Texto de búsqueda.

    Returns:
        Lista de documentos encontrados o [] si ambas URLs fallan.
    """
    for url in (_URL_PRINCIPAL, _URL_FALLBACK):
        try:
            logger.info("Search_Agent: consultando %s con query='%s'", url, query[:80])
            response = httpx.get(
                url,
                headers=_HEADERS,
                timeout=_TIMEOUT,
                follow_redirects=True,
            )
            if response.status_code == 200:
                documentos = _extraer_documentos(response.text)
                logger.info(
                    "Search_Agent: respuesta 200 desde %s — %d documentos",
                    url,
                    len(documentos),
                )
                return documentos
            else:
                logger.warning(
                    "Search_Agent: status %d desde %s — intentando siguiente URL",
                    response.status_code,
                    url,
                )
        except httpx.TimeoutException:
            logger.warning("Search_Agent: timeout al consultar %s", url)
        except httpx.RequestError as exc:
            logger.warning("Search_Agent: error de red en %s — %s", url, exc)
        except Exception as exc:  # noqa: BLE001
            logger.error("Search_Agent: error inesperado en %s — %s", url, exc)

    logger.warning("Search_Agent: ambas URLs fallaron; retornando []")
    return []


# ---------------------------------------------------------------------------
# Nodo del grafo
# ---------------------------------------------------------------------------


def search_agent_node(estado: EstadoCopiloto) -> dict:
    """
    Nodo Search_Agent del grafo LangGraph.

    Estrategia de tres niveles:
      1. Si el RAG ya tiene score suficiente → no busca.
      2. Descarga y procesa PDFs en runtime desde el portal del Poli.
      3. Si la consulta es sobre oferta/horarios/cupos, agrega la guía del Portal Académico.

    Args:
        estado: Estado actual del grafo.

    Returns:
        Dict con:
            - documentos_web (List[dict]): resultados encontrados.
            - agente_usado (str): 'search_runtime' | 'search_portal' | 'rag_suficiente' | 'search'.
    """
    try:
        # --- 1. ¿El RAG ya tiene información suficiente? ---
        docs_rag: list[dict] = estado.get("documentos_rag", [])
        mejor_score = max(
            (d.get("relevancia", 0) for d in docs_rag), default=0
        )

        if mejor_score >= _SCORE_UMBRAL:
            logger.info(
                "Search_Agent: RAG con score=%.2f >= %.1f — búsqueda omitida",
                mejor_score,
                _SCORE_UMBRAL,
            )
            return {"documentos_web": [], "agente_usado": "rag_suficiente"}

        logger.info(
            "Search_Agent: RAG con score=%.2f < %.1f — iniciando búsqueda multi-nivel",
            mejor_score,
            _SCORE_UMBRAL,
        )

        # --- 2. Construir query ---
        query = estado.get("pregunta_reformulada", "").strip()
        if not query:
            logger.warning("Search_Agent: pregunta_reformulada vacía")
            return {"documentos_web": [], "agente_usado": "search"}

        todos_los_docs: list[dict] = []
        agente_usado = "search"

        # --- 3. Extracción en runtime (descarga PDFs al vuelo) ---
        try:
            from agentes.runtime_extractor import extraer_documentos_runtime
            chunks_runtime = extraer_documentos_runtime(query)
            if chunks_runtime:
                # Convertir chunks al formato esperado por el Answerer
                for chunk in chunks_runtime:
                    todos_los_docs.append({
                        "contenido": chunk.get("contenido", ""),
                        "url": chunk.get("url_origen", ""),
                        "fuente": chunk.get("fuente", ""),
                        "fecha_publicacion": chunk.get("fecha_publicacion", ""),
                        "tipo": "runtime_pdf",
                    })
                agente_usado = "search_runtime"
                logger.info(
                    "Search_Agent: runtime extractor retornó %d chunks",
                    len(chunks_runtime),
                )
        except Exception as exc:  # noqa: BLE001
            logger.warning("Search_Agent: runtime extractor falló — %s", exc)

        # Fallback HTML si el runtime extractor no trajo nada
        if not todos_los_docs:
            docs_html = _buscar_en_portal_html(query)
            todos_los_docs.extend(docs_html)

        # --- 4. Orientación del Portal Académico (oferta, horarios, cupos, notas) ---
        if _es_consulta_portal(query):
            try:
                from agentes.portal_academico import consultar_portal, formatear_respuesta_portal
                guia = consultar_portal(query)
                if guia:
                    todos_los_docs.append({
                        "contenido": formatear_respuesta_portal(guia),
                        "url": inst.URL_PORTAL_ACADEMICO,
                        "fuente": "Portal Académico Poli JIC (Universitas XXI)",
                        "tipo": "portal_academico",
                    })
                    if agente_usado == "search":
                        agente_usado = "search_portal"
            except Exception as exc:  # noqa: BLE001
                logger.warning("Search_Agent: guía del Portal Académico falló — %s", exc)

        return {"documentos_web": todos_los_docs, "agente_usado": agente_usado}

    except Exception as exc:  # noqa: BLE001
        logger.error("Search_Agent: excepción no controlada — %s", exc, exc_info=True)
        return {"documentos_web": [], "agente_usado": "search"}
