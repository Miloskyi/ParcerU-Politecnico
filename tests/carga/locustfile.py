"""
tests/carga/locustfile.py
-------------------------
Prueba de carga CP-36 (RNF-REN-01): 100 usuarios concurrentes durante 10 minutos con
consultas estándar del golden set. Meta: percentil 95 < 3 s y tasa de error < 1 %.

Las consultas de calendario y trámites (estándar) se registran por separado de las
normativas que pueden activar extracción documental ("documental").

Ejecutar (servidor con LLM simulado en :8001):
    locust -f tests/carga/locustfile.py --host http://127.0.0.1:8001 --headless \
           -u 100 -r 10 -t 10m --csv test-results/carga/cp36 --html test-results/reportes/cp36_carga.html
"""

from __future__ import annotations

import json
import random
from pathlib import Path

from locust import HttpUser, between, task

_GOLDEN = json.loads((Path(__file__).parents[1] / "golden" / "golden_set.json").read_text(encoding="utf-8"))
ESTANDAR = [p for p in _GOLDEN["preguntas"] if p["tipo"] in ("trámite", "calendario", "urgencia")]
DOCUMENTAL = [p for p in _GOLDEN["preguntas"] if p["tipo"] in ("normativa", "sin_respaldo")]


class UsuarioParceru(HttpUser):
    wait_time = between(1, 3)

    def _consultar(self, pregunta: dict, nombre: str):
        cuerpo = {"mensaje": pregunta["pregunta"], "perfil": pregunta["perfil"]}
        with self.client.post("/api/chat", json=cuerpo, name=nombre, catch_response=True, timeout=60) as r:
            if r.status_code != 200:
                r.failure(f"HTTP {r.status_code}")
            elif not r.json().get("respuesta"):
                r.failure("respuesta vacía")
            else:
                r.success()

    @task(3)
    def consulta_estandar(self):
        self._consultar(random.choice(ESTANDAR), "POST /api/chat [estándar]")

    @task(1)
    def consulta_documental(self):
        self._consultar(random.choice(DOCUMENTAL), "POST /api/chat [documental]")

    @task(1)
    def catalogos(self):
        self.client.get("/api/tramites", name="GET /api/tramites")
        self.client.get("/api/calendario", name="GET /api/calendario")
