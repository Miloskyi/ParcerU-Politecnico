"""
interfaz/estilos.py
-------------------
Constantes de estilos visuales para la interfaz del Copiloto Administrativo Poli JIC.

Proporciona el CSS personalizado con la paleta institucional del Politécnico
Colombiano Jaime Isaza Cadavid (Manual de Identidad Visual 2025) y el HTML del encabezado de la aplicación.

Uso:
    from interfaz.estilos import CSS_POLI, CABECERA_HTML

    with gr.Blocks(css=CSS_POLI) as demo:
        gr.HTML(CABECERA_HTML)
        ...
"""

# ---------------------------------------------------------------------------
# CSS — Paleta institucional Poli JIC
# ---------------------------------------------------------------------------

CSS_POLI = """
:root {
    --azul: #00662E;      /* verde institucional oscuro (derivado de #009240) */
    --verde: #009240;     /* verde institucional */
    --amarillo: #FFD400;  /* amarillo institucional */
    --rojo: #F97E00;      /* naranja complementario */
    --gris: #F3FAF5;
    --texto: #1A1A1A;
}
.gradio-container { font-family: 'Segoe UI', sans-serif !important; }
.header-poli {
    background: var(--azul);
    color: white;
    padding: 18px 32px;
    border-radius: 10px;
    margin-bottom: 12px;
    border-left: 6px solid var(--amarillo);
}
.alerta-urgente {
    background: #FFF3CD;
    border-left: 4px solid #E8401C;
    padding: 10px 16px;
    border-radius: 0 8px 8px 0;
    margin: 8px 0;
}
.fuentes-box {
    background: #EAF6EE;
    border-left: 3px solid var(--azul);
    padding: 10px 14px;
    border-radius: 0 6px 6px 0;
    font-size: 13px;
}
"""

# ---------------------------------------------------------------------------
# HTML — Cabecera de la aplicación
# ---------------------------------------------------------------------------

CABECERA_HTML = """
<div class="header-poli">
  <h1 style="margin:0; font-size:20px; font-weight:700;">
    🎓 ParcerU — Copiloto administrativo no oficial para la comunidad Poli JIC
  </h1>
  <p style="margin:4px 0 0; font-size:13px; opacity:0.85;">
    Politécnico Colombiano Jaime Isaza Cadavid · Información basada en normativa oficial ·
    <strong>Solo orientativo</strong> — consulta oficinas para decisiones definitivas
  </p>
</div>
"""
