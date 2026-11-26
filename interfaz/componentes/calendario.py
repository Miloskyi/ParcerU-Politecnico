"""
interfaz/componentes/calendario.py
------------------------------------
Tab de Calendario Académico para el Copiloto Administrativo Poli JIC.

Lee el calendario oficial desde data/calendario/calendario.json (Acuerdo del
Consejo Académico 09 de 2026) y lo muestra como tabla, junto a un disclaimer.

Expone:
    crear_tab_calendario() → tab_bloque
"""

from __future__ import annotations

import json
from pathlib import Path

import gradio as gr

from utils import institucion as inst
from utils.logger import get_logger

logger = get_logger(__name__)

_RUTA_CALENDARIO = Path(__file__).resolve().parents[2] / "data" / "calendario" / "calendario.json"
ENCABEZADOS = ["Evento", "Fechas", "Periodo", "Notas"]


def _cargar_filas() -> tuple[list[list[str]], str, str]:
    """Convierte el JSON del calendario en filas para gr.Dataframe."""
    try:
        datos = json.loads(_RUTA_CALENDARIO.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        logger.warning("Tab Calendario: no se pudo leer %s — %s", _RUTA_CALENDARIO, exc)
        return [], "", ""

    semestres = datos.get("semestres", [])
    activo = next((s for s in semestres if s.get("estado") == "activo"), semestres[0] if semestres else {})
    filas = []
    for sem in semestres:
        if sem.get("estado") == "historico":
            continue
        for ev in sem.get("eventos", []):
            inicio, fin = ev.get("inicio", ""), ev.get("fin", "")
            if inicio and fin:
                fechas = f"{inicio} – {fin}"
            elif fin:
                fechas = f"Hasta {fin}"
            else:
                fechas = inicio
            filas.append([ev.get("evento", ""), fechas, sem.get("semestre", ""), ev.get("notas", "")])
    return filas, activo.get("semestre", ""), datos.get("fuente", "")


def crear_tab_calendario():
    """
    Crea y retorna el bloque del Tab de Calendario Académico.

    Returns:
        tab_bloque: El bloque gr.Tab listo para usar.
    """
    filas, semestre_activo, fuente = _cargar_filas()
    logger.info("Tab Calendario: construyendo con %d eventos", len(filas))

    with gr.Tab("📅 Calendario") as tab_bloque:
        gr.Markdown(f"## Calendario Académico {semestre_activo}")
        gr.Markdown(
            f"Fechas oficiales del **{inst.NOMBRE_COMPLETO}**. "
            "Haz clic en los encabezados para ordenar la tabla."
        )

        gr.Dataframe(
            value=filas,
            headers=ENCABEZADOS,
            datatype=["str", "str", "str", "str"],
            interactive=False,
            wrap=True,
            label=f"Fechas del semestre {semestre_activo} y siguientes",
        )

        gr.Markdown(
            "---\n"
            f"> ⚠️ **Fuente:** {fuente}. Las fechas pueden ser modificadas por el Consejo "
            f"Académico; consulta siempre el calendario vigente en [{inst.URL_CALENDARIO}]"
            f"({inst.URL_CALENDARIO})."
        )

        gr.Markdown(
            "📞 Para información actualizada: "
            f"**{inst.OFICINAS['admisiones']['nombre']}** — {inst.CORREO_ADMISIONES} | {inst.PBX} ext. 4435"
        )

    return tab_bloque
