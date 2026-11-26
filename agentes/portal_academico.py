"""
agentes/portal_academico.py
---------------------------
Orientación sobre el Portal Académico del Politécnico Colombiano
Jaime Isaza Cadavid (plataforma Universitas XXI).

A diferencia de otros sistemas universitarios, la oferta de asignaturas,
horarios, cupos y notas del Poli solo se consulta con sesión iniciada en el
Portal Académico (usuario @elpoli.edu.co). No existe un catálogo público
que se pueda consultar sin credenciales, por lo que este módulo NO inventa
cursos ni cupos: retorna una guía verificable con los enlaces oficiales para
que el Answerer oriente al estudiante.

Uso:
    from agentes.portal_academico import consultar_portal, formatear_respuesta_portal
"""

from __future__ import annotations

from datetime import datetime, timezone

from utils import institucion as inst
from utils.logger import get_logger

logger = get_logger(__name__)

# Palabras clave que indican una consulta sobre oferta académica / horarios / cupos
KEYWORDS_PORTAL: set[str] = {
    "cupos", "cupo", "horario", "horarios", "materia", "materias", "curso", "cursos",
    "asignatura", "asignaturas", "oferta", "grupo", "grupos", "docente", "profesor",
    "inscripción", "inscripcion", "registro", "créditos", "creditos", "prerrequisito",
    "código", "codigo", "notas", "factura", "liquidación", "liquidacion",
}


def es_consulta_portal(query: str) -> bool:
    """Detecta si la consulta probablemente requiere datos del Portal Académico."""
    return bool(set(query.lower().split()) & KEYWORDS_PORTAL)


def consultar_portal(query: str, forzar_actualizacion: bool = False) -> list[dict]:
    """
    Retorna la orientación oficial para consultar oferta, horarios, cupos,
    notas o facturas en el Portal Académico del Poli.

    Args:
        query: Consulta del usuario (se conserva para trazabilidad).
        forzar_actualizacion: Se mantiene por compatibilidad con la API anterior.

    Returns:
        Lista con un único dict de orientación.
    """
    logger.info("PortalAcademico: orientación para '%s'", query[:60])
    return [{
        "query": query,
        "portal": inst.URL_PORTAL_ACADEMICO,
        "plataforma": "Universitas XXI",
        "requiere_login": True,
        "usuario": f"Cuenta institucional @{inst.DOMINIO_CORREO}",
        "pasos": [
            f"Ingresa al Portal Académico: {inst.URL_PORTAL_ACADEMICO}",
            f"Inicia sesión con tu usuario institucional @{inst.DOMINIO_CORREO}.",
            "Consulta la oferta, horarios y cupos en el módulo de registro/matrícula "
            "(se recomienda usar computador, no celular).",
            "El registro de asignaturas se hace en las fechas del calendario académico: "
            f"{inst.URL_CALENDARIO}",
        ],
        "soporte": f"{inst.OFICINAS['admisiones']['nombre']} — {inst.CORREO_ADMISIONES}, "
                   f"{inst.PBX} ext. 4435",
        "fuente": "Portal Académico Poli JIC (Universitas XXI)",
        "consultado": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M"),
    }]


def formatear_respuesta_portal(resultados: list[dict]) -> str:
    """Convierte la orientación del Portal Académico en texto para el Answerer."""
    if not resultados:
        return ""
    r = resultados[0]
    lineas = [
        "📚 **Oferta académica, horarios y cupos — Portal Académico del Poli**",
        "La información de oferta, horarios, cupos y notas solo está disponible con "
        "sesión iniciada en el Portal Académico (Universitas XXI); no es pública.",
        "",
    ]
    lineas += [f"{i}. {paso}" for i, paso in enumerate(r["pasos"], start=1)]
    lineas += ["", f"Soporte: {r['soporte']}", f"*Fuente: {r['fuente']}*"]
    return "\n".join(lineas)


# ── Compatibilidad con los endpoints de caché anteriores ─────────────────────

def obtener_stats_cache() -> dict:
    """Este módulo no usa caché (no hay scraping); se conserva por compatibilidad."""
    return {"entradas": 0, "ttl_segundos": 0, "nota": "Sin caché: el Portal Académico requiere login."}


def limpiar_cache() -> int:
    """Este módulo no usa caché; retorna 0 entradas eliminadas."""
    return 0
