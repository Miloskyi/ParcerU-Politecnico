"""
tests/support/cliente_api.py
----------------------------
Cliente de caja negra para la API de PARCERU en ejecución (pruebas de sistema,
golden set y E2E). Respeta el límite del plan gratuito de Groq (8.000 tokens/min)
espaciando las consultas y reintentando cuando el backend responde con error por
límite de tasa (riesgo RP-04).
"""

from __future__ import annotations

import json
import os
import re
import time
from datetime import datetime
from pathlib import Path

import httpx

API_URL = os.getenv("PARCERU_API_URL", "http://localhost:8000")
PAUSA_S = float(os.getenv("PARCERU_PAUSA_S", "30"))
RAIZ = Path(__file__).resolve().parents[2]
_ultima = 0.0


def api_disponible() -> bool:
    try:
        return httpx.get(f"{API_URL}/api/health", timeout=5).status_code == 200
    except httpx.HTTPError:
        return False


def chat(mensaje: str, perfil: str = "pregrado", sede: str | None = None,
         sesion_id: str | None = None, reintentos: int = 2) -> dict:
    """POST /api/chat con pausa entre consultas. Retorna el JSON más 'http', 'latencia_s' y 'peticion'."""
    global _ultima
    cuerpo = {"mensaje": mensaje, "perfil": perfil}
    if sede:
        cuerpo["sede"] = sede
    if sesion_id:
        cuerpo["sesion_id"] = sesion_id
    for intento in range(reintentos + 1):
        espera = PAUSA_S - (time.monotonic() - _ultima)
        if espera > 0:
            time.sleep(espera)
        t0 = time.perf_counter()
        r = httpx.post(f"{API_URL}/api/chat", json=cuerpo, timeout=120)
        _ultima = time.monotonic()
        datos = r.json() if r.headers.get("content-type", "").startswith("application/json") else {"texto": r.text}
        if isinstance(datos.get("respuesta"), str):
            datos["respuesta"] = normalizar(datos["respuesta"])
        datos.update({"http": r.status_code, "latencia_s": round(time.perf_counter() - t0, 2), "peticion": cuerpo})
        # El backend convierte un 429 de Groq en una respuesta de error genérica: se reintenta tras 60 s
        if r.status_code == 200 and datos.get("agente_usado") == "error" and intento < reintentos:
            time.sleep(60)
            continue
        return datos
    return datos


_ESPACIOS = str.maketrans({" ": " ", " ": " ", " ": " ", "‑": "-", "‐": "-", "–": "-"})


def normalizar(texto: str) -> str:
    """Normaliza espacios y guiones tipográficos que el LLM emite (U+202F, U+2011...) para evaluar con regex."""
    return (texto or "").translate(_ESPACIOS)


def palabras(texto: str) -> int:
    return len(re.findall(r"\w+", texto or ""))


def tiene_fuentes(datos: dict) -> bool:
    texto = datos.get("respuesta", "")
    return bool(re.search(r"fuentes?", texto, re.I) and re.search(r"Fuente:|•", texto)) or bool(
        datos.get("fuentes") or datos.get("documentos_info")
    )


def guardar_evidencia(caso: str, nombre: str, datos: dict | list) -> Path:
    """Guarda la evidencia (respuesta completa) en test-results/evidencias/<ciclo>/."""
    ciclo = os.getenv("PARCERU_CICLO", "local")
    destino = RAIZ / "test-results" / "evidencias" / ciclo
    destino.mkdir(parents=True, exist_ok=True)
    ruta = destino / f"{caso}_{nombre}.json"
    ruta.write_text(json.dumps({"caso": caso, "fecha": datetime.now().isoformat(timespec="seconds"),
                                "datos": datos}, ensure_ascii=False, indent=2), encoding="utf-8")
    return ruta
