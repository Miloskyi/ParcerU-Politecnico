"""
tests/support/llm_falso.py
--------------------------
Doble de prueba (mock) del proveedor LLM para las pruebas unitarias, de integración,
de API y de carga (riesgos RP-02, RP-03 y RP-04 del Plan de Pruebas).

Simula los dos usos del LLM en PARCERU:
  - Router:   devuelve un JSON de clasificación según palabras clave.
  - Answerer: devuelve una respuesta con el formato del sistema y la sección de fuentes,
              construida a partir del contexto recibido.

Se puede configurar latencia, fallos (timeout / error 500) o una respuesta fija.
"""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field
from typing import Callable, Optional

# Reglas de clasificación simuladas (orden de precedencia)
_REGLAS = [
    ("urgencia", "bienestar", ("angustiad", "ansiedad", "no quiero vivir", "hacerme daño", "deprimid")),
    ("urgencia", "matriculas", ("perdí el cupo", "perdi el cupo", "pérdida de cupo")),
    ("trámite", "general", ("certificado", "cómo pido", "como pido", "homolog", "inscribirme", "solicitud", "trámite")),
    ("calendario", "general", ("cuándo", "cuando", "fecha", "exámenes finales", "calendario", "hasta cuándo")),
    ("normativa", "reglamento_pregrado", ("reglamento", "faltas", "reintegro", "reingreso", "cancelar", "opciones de grado")),
    ("otro", "general", ("gobierno", "religión", "religion", "fútbol", "receta")),
]


@dataclass
class _Respuesta:
    content: str


@dataclass
class LLMFalso:
    latencia_s: float = 0.0
    error: Optional[BaseException] = None
    respuesta_fija: Optional[str] = None
    clasificacion_fija: Optional[dict] = None
    responder: Optional[Callable[[list], str]] = None
    llamadas: list = field(default_factory=list)

    # Interfaz mínima de ChatGroq usada por PARCERU
    def invoke(self, mensajes, *args, **kwargs):
        sistema = getattr(mensajes[0], "content", "") if mensajes else ""
        humano = getattr(mensajes[-1], "content", "") if mensajes else ""
        tipo = "router" if "módulo de clasificación" in sistema else "answerer"
        self.llamadas.append({"tipo": tipo, "humano": humano})
        if self.latencia_s:
            time.sleep(self.latencia_s)
        if self.error is not None:
            raise self.error
        if self.responder is not None:
            return _Respuesta(self.responder(mensajes))
        if tipo == "router":
            return _Respuesta(json.dumps(self._clasificar(humano), ensure_ascii=False))
        return _Respuesta(self.respuesta_fija or self._responder(humano))

    # -- simulaciones ----------------------------------------------------------
    def _clasificar(self, pregunta: str) -> dict:
        if self.clasificacion_fija is not None:
            base = {"pregunta_reformulada": pregunta}
            base.update(self.clasificacion_fija)
            return base
        texto = pregunta.lower()
        for intencion, categoria, claves in _REGLAS:
            if any(c in texto for c in claves):
                urgente = intencion == "urgencia"
                return {
                    "intencion": intencion,
                    "categoria": categoria,
                    "es_urgente": urgente,
                    "nivel_urgencia": "alto" if urgente else "bajo",
                    "pregunta_reformulada": pregunta,
                }
        return {
            "intencion": "normativa",
            "categoria": "general",
            "es_urgente": False,
            "nivel_urgencia": "bajo",
            "pregunta_reformulada": pregunta,
        }

    @staticmethod
    def _responder(humano: str) -> str:
        contexto = humano.split("CONTEXTO DISPONIBLE:", 1)[-1]
        contexto = contexto.split("PREGUNTA DEL USUARIO:", 1)[0].strip()
        citas = re.findall(r"\[Fragmento \d+\] ([^\n|]+)", contexto)
        tramite = re.search(r"### TRÁMITE: ([^\n]+)", contexto)
        lineas_fuente = [f"• (Fuente: {c.strip()})" for c in citas[:3]]
        if tramite:
            lineas_fuente.append(f"• (Fuente: Catálogo de trámites — {tramite.group(1).strip()})")
        if not lineas_fuente:
            return (
                "## 📌 Respuesta\n\nNo encontré información sobre este tema. Contacta a la "
                "**Coordinación de Admisiones y Programación Académica** (admisiones@elpoli.edu.co)."
            )
        resumen = re.sub(r"\s+", " ", contexto)[:400]
        return (
            "## 📌 Respuesta\n\n"
            f"De acuerdo con la información institucional disponible: {resumen}\n\n"
            "## 📄 Fuentes\n\n" + "\n".join(lineas_fuente)
        )
