"""
tests/carga/servidor_simulado.py
--------------------------------
Levanta el backend real de PARCERU (FastAPI + grafo LangGraph + ChromaDB) con el
proveedor LLM reemplazado por un doble de prueba con latencia realista, y sin
consultas al portal del Poli. Se usa para la prueba de carga CP-36: mide la
capacidad del propio sistema sin el límite de tasa del plan gratuito de Groq.

La latencia simulada se toma de la muestra real del golden set (Router ≈ 0,7 s,
Generador ≈ 2,5 s por defecto); se puede ajustar con variables de entorno.

Uso:
    py -m tests.carga.servidor_simulado        # escucha en http://127.0.0.1:8001
"""

from __future__ import annotations

import os
import random
import time

import uvicorn

import agentes.answerer as answerer
import agentes.doc_watcher as dw
import agentes.router as router
import agentes.runtime_extractor as rex
import agentes.search_agent as sa
from tests.support.llm_falso import LLMFalso

LAT_ROUTER = float(os.getenv("SIM_LAT_ROUTER_S", "0.7"))
LAT_GENERADOR = float(os.getenv("SIM_LAT_GENERADOR_S", "2.5"))


class LLMConLatencia(LLMFalso):
    def __init__(self, latencia_media: float):
        super().__init__()
        self.latencia_media = latencia_media

    def invoke(self, mensajes, *a, **k):
        time.sleep(max(0.05, random.gauss(self.latencia_media, self.latencia_media * 0.2)))
        salida = super().invoke(mensajes, *a, **k)
        self.llamadas.clear()  # evita crecer en memoria durante la carga
        return salida


router._get_llm = lambda _l=LLMConLatencia(LAT_ROUTER): _l
answerer._get_llm = lambda _l=LLMConLatencia(LAT_GENERADOR): _l
rex.extraer_documentos_runtime = lambda query: []
sa._buscar_en_portal_html = lambda query: []
dw.iniciar_scheduler = lambda: None

from backend.main import app  # noqa: E402  (después de instalar los dobles)

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=int(os.getenv("SIM_PUERTO", "8001")), log_level="warning",
                workers=1)
