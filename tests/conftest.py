"""
tests/conftest.py
-----------------
Configuración común de la suite de pruebas de PARCERU (Plan de Pruebas IEEE 829 v1.1).

- Agrega la raíz del proyecto al sys.path.
- Registra los marcadores del plan:
    @pytest.mark.cp("CP-01", ...)  caso(s) de prueba que verifica la prueba
    @pytest.mark.llm               usa el proveedor LLM real (Groq); no corre en CI
    @pytest.mark.e2e               requiere backend + frontend levantados (Playwright)
    @pytest.mark.chroma            requiere la base vectorial indexada (data/chroma_db)
- Recolecta el resultado de cada prueba marcada con `cp` y lo guarda en
  test-results/cp/<ciclo>.json (fecha, versión/commit, resultado, evidencia).
  Ese archivo es la fuente del Registro de Ejecución (logs de ejecución).

Variables de entorno:
    PARCERU_CICLO     etiqueta del ciclo (ciclo1, ciclo2, regresion, ci...). Por defecto "local".
    PARCERU_EJECUTOR  responsable de la ejecución. Por defecto "Equipo PARCERU".
"""

from __future__ import annotations

import json
import os
import platform
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Las pruebas nunca deben escribir datos en la base vectorial real ni depender del .env
os.environ.setdefault("TRAMITES_PATH", str(ROOT / "data" / "tramites" / "tramites.json"))

RESULTADOS_DIR = ROOT / "test-results" / "cp"
_RESULTADOS: list[dict] = []


def pytest_configure(config):
    config.addinivalue_line("markers", "cp(*ids): casos de prueba del plan IEEE 829 que verifica la prueba")
    config.addinivalue_line("markers", "llm: usa el proveedor LLM real (requiere GROQ_API_KEY)")
    config.addinivalue_line("markers", "e2e: requiere backend y frontend en ejecución")
    config.addinivalue_line("markers", "chroma: requiere la base vectorial indexada")


def _git(*args: str) -> str:
    try:
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, timeout=10).stdout.strip()
    except Exception:  # noqa: BLE001
        return ""


def _version_software() -> str:
    commit = _git("rev-parse", "--short", "HEAD") or "sin-git"
    sucio = _git("status", "--porcelain", "--untracked-files=no", "--", "agentes", "backend", "utils", "frontend/src")
    return f"{commit}{'+cambios-locales' if sucio else ''}"


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    rep = outcome.get_result()
    marcador = item.get_closest_marker("cp")
    if marcador is None:
        return
    # Se registra la fase "call"; si falla el setup (p. ej. servicio no disponible) se registra como bloqueado
    if rep.when == "call" or (rep.when == "setup" and (rep.failed or rep.skipped)):
        if rep.when == "setup" and rep.skipped:
            estado = "Bloqueado"
        elif rep.passed:
            estado = "Aprobado"
        elif rep.skipped:
            estado = "Bloqueado"
        else:
            estado = "Fallido"
        detalle = ""
        if rep.failed:
            detalle = str(rep.longrepr.reprcrash.message if hasattr(rep.longrepr, "reprcrash") else rep.longrepr)[:600]
        elif rep.skipped and isinstance(rep.longrepr, tuple):
            detalle = str(rep.longrepr[2])[:300]
        _RESULTADOS.append({
            "casos": list(marcador.args),
            "prueba": item.nodeid,
            "estado": estado,
            "duracion_s": round(rep.duration, 3),
            "fecha": datetime.now().isoformat(timespec="seconds"),
            "detalle_fallo": detalle,
            "evidencia": {k: v for k, v in item.user_properties},
        })


def pytest_sessionfinish(session, exitstatus):
    if not _RESULTADOS:
        return
    ciclo = os.getenv("PARCERU_CICLO", "local")
    RESULTADOS_DIR.mkdir(parents=True, exist_ok=True)
    destino = RESULTADOS_DIR / f"{ciclo}.json"
    previo = {"ejecuciones": []}
    if destino.exists():
        try:
            previo = json.loads(destino.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            pass
    previo["ejecuciones"].append({
        "ciclo": ciclo,
        "ejecutor": os.getenv("PARCERU_EJECUTOR", "Equipo PARCERU"),
        "version": _version_software(),
        "inicio": _RESULTADOS[0]["fecha"],
        "fin": datetime.now().isoformat(timespec="seconds"),
        "entorno": f"{platform.system()} {platform.release()} · Python {platform.python_version()}",
        "resultados": list(_RESULTADOS),
    })
    destino.write_text(json.dumps(previo, ensure_ascii=False, indent=2), encoding="utf-8")


# ---------------------------------------------------------------------------
# Fixtures comunes
# ---------------------------------------------------------------------------

@pytest.fixture
def llm_falso(monkeypatch):
    """
    Reemplaza el LLM de Groq por un doble de prueba determinístico en el Router
    y el Answerer (riesgos RP-02, RP-03 y RP-04 del plan).
    """
    from tests.support.llm_falso import LLMFalso

    falso = LLMFalso()
    import agentes.answerer as answerer
    import agentes.router as router

    monkeypatch.setattr(router, "_get_llm", lambda: falso)
    monkeypatch.setattr(answerer, "_get_llm", lambda: falso)
    return falso


@pytest.fixture
def sin_red(monkeypatch):
    """Desactiva las consultas al portal del Poli (Search_Agent y Runtime Extractor)."""
    import agentes.runtime_extractor as rex
    import agentes.search_agent as sa

    monkeypatch.setattr(rex, "extraer_documentos_runtime", lambda query: [])
    monkeypatch.setattr(sa, "_buscar_en_portal_html", lambda query: [])


@pytest.fixture
def rag_falso(monkeypatch):
    """
    Sustituye la colección de ChromaDB por fragmentos fijos del Reglamento Estudiantil,
    para que las pruebas de integración no dependan de la base vectorial.
    """
    from tests.support.chroma_falsa import ColeccionFalsa

    import agentes.rag_agent as rag

    coleccion = ColeccionFalsa()
    monkeypatch.setattr(rag, "_obtener_coleccion", lambda: coleccion)
    return coleccion
