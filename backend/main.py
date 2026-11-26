"""
backend/main.py
---------------
API REST FastAPI que expone el grafo LangGraph al frontend React.

Ejecutar:
    py -m uvicorn backend.main:app --reload --port 8000
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Optional

# ── PATH setup ──────────────────────────────────────────────────────────────
_RAIZ = Path(__file__).parent.parent
if str(_RAIZ) not in sys.path:
    sys.path.insert(0, str(_RAIZ))

# ── Cargar .env ANTES de importar agentes ───────────────────────────────────
from dotenv import load_dotenv
load_dotenv(_RAIZ / ".env")

# ── FastAPI ──────────────────────────────────────────────────────────────────
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

app = FastAPI(title="Parcerú — Copiloto administrativo no oficial para la comunidad Poli JIC", version="2.0.0")

# CORS: permite todos los orígenes (necesario para Vercel ↔ Railway)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Arrancar DocWatcher scheduler al iniciar la app ──────────────────────────
@app.on_event("startup")
async def startup_event():
    """Inicia el scheduler de monitoreo de documentos en background."""
    try:
        from agentes.doc_watcher import iniciar_scheduler
        iniciar_scheduler()
    except Exception as exc:
        import logging
        logging.getLogger(__name__).warning("No se pudo iniciar DocWatcher: %s", exc)


@app.on_event("shutdown")
async def shutdown_event():
    """Detiene el scheduler de monitoreo."""
    try:
        from agentes.doc_watcher import detener_scheduler
        detener_scheduler()
    except Exception:
        pass

# ── Lazy-load del grafo (evita tiempos de inicio largos) ────────────────────
_grafo = None

def get_grafo():
    global _grafo
    if _grafo is None:
        from agentes.grafo import app_grafo
        _grafo = app_grafo
    return _grafo

# ── Modelos Pydantic ─────────────────────────────────────────────────────────

class ChatRequest(BaseModel):
    mensaje: str
    perfil: str = "pregrado"

class ChatResponse(BaseModel):
    respuesta: str
    fuentes: list[str] = []
    es_urgente: bool = False
    agente_usado: str = ""
    intencion: str = ""
    calidad: str = ""
    documentos_info: list[dict] = []  # {documento, fecha_modificacion, articulo, pagina}

# ── Endpoints ────────────────────────────────────────────────────────────────

@app.get("/api/health")
def health():
    return {"status": "ok", "version": "2.0.0", "institucion": "Politécnico Colombiano Jaime Isaza Cadavid"}


@app.post("/api/chat", response_model=ChatResponse)
def chat(request: ChatRequest):
    """Procesa una consulta del usuario a través del grafo LangGraph."""
    try:
        from langchain_core.messages import HumanMessage

        grafo = get_grafo()
        resultado = grafo.invoke({
            "mensajes": [HumanMessage(content=request.mensaje)],
            "perfil_usuario": request.perfil,
            "intentos": 0,
            "documentos_rag": [],
            "documentos_web": [],
            "es_urgente": False,
            "memoria_resumen": "",
            "turno": 0,
            "verificacion_ok": True,
            "alertas_verificacion": [],
            "plan_agentes": [],
            "complejidad": "simple",
        })

        # Extraer info de documentos con fecha de modificación
        docs_rag = resultado.get("documentos_rag", [])
        documentos_info = []
        vistos = set()
        for doc in docs_rag:
            nombre = doc.get("documento", "")
            fecha = doc.get("fecha_modificacion", "Fecha no disponible")
            clave = f"{nombre}|{fecha}"
            if clave not in vistos:
                vistos.add(clave)
                documentos_info.append({
                    "documento": nombre,
                    "fecha_modificacion": fecha,
                    "articulo": doc.get("articulo", ""),
                    "pagina": str(doc.get("pagina", "")),
                })

        return ChatResponse(
            respuesta=resultado.get("respuesta_candidata", "Sin respuesta disponible."),
            fuentes=resultado.get("fuentes_citadas", []),
            es_urgente=bool(resultado.get("es_urgente", False)),
            agente_usado=resultado.get("agente_usado", ""),
            intencion=resultado.get("intencion", ""),
            calidad=resultado.get("calidad", ""),
            documentos_info=documentos_info,
        )

    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/api/tramites")
def tramites():
    """Retorna el catálogo de trámites desde tramites.json."""
    try:
        ruta = _RAIZ / "data" / "tramites" / "tramites.json"
        with open(ruta, encoding="utf-8") as f:
            datos = json.load(f)
        return datos
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/api/calendario")
def calendario():
    """Retorna el calendario académico oficial del Poli JIC desde data/calendario/calendario.json."""
    try:
        ruta = _RAIZ / "data" / "calendario" / "calendario.json"
        with open(ruta, encoding="utf-8") as f:
            return json.load(f)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/api/analytics")
def analytics():
    """Retorna estadísticas extendidas de uso (desde el módulo de analytics en memoria)."""
    try:
        from utils.analytics import obtener_resumen_extendido
        return obtener_resumen_extendido()
    except Exception:
        return {
            "total": 0,
            "urgentes": 0,
            "tasa_aceptable": 0.0,
            "por_intencion": {},
            "por_perfil": {},
            "por_agente": {},
            "por_calidad": {},
            "tasa_urgentes": 0.0,
            "agente_mas_usado": "",
            "intencion_mas_frecuente": "",
            "consultas_ultimo_minuto": 0,
        }


# ── Endpoints del sistema de monitoreo de documentos ─────────────────────────

@app.get("/api/documentos/estado")
def estado_documentos():
    """
    Retorna el estado de todos los documentos monitoreados por el DocWatcher.

    Cada documento incluye:
      - titulo: Nombre del documento
      - url: URL de descarga
      - estado: 'ok' | 'actualizado' | 'error' | 'pendiente'
      - ultima_revision: Timestamp ISO de la última verificación
      - ultima_actualizacion: Timestamp ISO de la última actualización real
    """
    try:
        from agentes.doc_watcher import obtener_estado_documentos
        docs = obtener_estado_documentos()
        return {
            "total": len(docs),
            "documentos": docs,
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


class ActualizarDocumentoRequest(BaseModel):
    url: str


@app.post("/api/documentos/actualizar")
def actualizar_documento(request: ActualizarDocumentoRequest):
    """
    Fuerza la re-descarga y re-indexación de un documento específico.

    Body: {"url": "https://www.politecnicojic.edu.co/reglamento-estudiantil?task=download.send&id=1601&catid=318&m=0"}

    Útil para el botón 'Forzar actualización' en el frontend.
    """
    try:
        from agentes.doc_watcher import forzar_actualizacion
        resultado = forzar_actualizacion(request.url)
        return resultado
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/api/documentos/registrar")
def registrar_documento(request: ActualizarDocumentoRequest):
    """
    Registra una nueva URL para ser monitoreada por el DocWatcher.

    Body: {"url": "https://www.politecnicojic.edu.co/reglamento-estudiantil?task=download.send&id=1601&catid=318&m=0"}
    """
    try:
        from agentes.doc_watcher import registrar_documento
        titulo = request.url.split("/")[-1] or request.url
        registrar_documento(request.url, titulo)
        return {"mensaje": f"Documento registrado para monitoreo: {request.url}", "exito": True}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


# ── Endpoints del Portal Académico (Universitas XXI) ──────────────────────────

@app.get("/api/portal-academico/oferta")
def portal_academico_oferta(q: str):
    """
    Orientación para consultar oferta, horarios y cupos en el Portal Académico.

    El Portal Académico del Poli requiere sesión institucional, así que este
    endpoint no retorna cursos: retorna los pasos y enlaces oficiales.
    """
    if not q or not q.strip():
        raise HTTPException(status_code=400, detail="El parámetro 'q' es requerido")
    try:
        from agentes.portal_academico import consultar_portal
        guia = consultar_portal(q.strip())
        return {"query": q, "total": len(guia), "resultados": guia}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
