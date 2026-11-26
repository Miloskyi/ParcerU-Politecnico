"""
tests/e2e/test_interfaz_e2e.py
------------------------------
Pruebas extremo a extremo de la interfaz (Playwright + Chromium) sobre el frontend
en ejecución (por defecto http://localhost:5173, con el backend en :8000).

Cada prueba guarda capturas de pantalla como evidencia en
test-results/evidencias/<ciclo>/capturas/. La accesibilidad se analiza con axe-core
(WCAG 2.1 AA). Las pruebas que envían consultas al LLM real llevan además el
marcador `llm`.

Ejecutar:
    PARCERU_CICLO=ciclo1 pytest tests/e2e -m "e2e and not llm" -v
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

import httpx
import pytest
from playwright.sync_api import Page, expect, sync_playwright

pytestmark = [pytest.mark.e2e]

FRONT = os.getenv("PARCERU_FRONT_URL", "http://localhost:5173")
RAIZ = Path(__file__).resolve().parents[2]
AXE = RAIZ / "frontend" / "node_modules" / "axe-core" / "axe.min.js"
CAPTURAS = RAIZ / "test-results" / "evidencias" / os.getenv("PARCERU_CICLO", "local") / "capturas"
PANTALLAS = {"chat": "Consulta", "tramites": "Trámites", "calendario": "Calendario", "analytics": "Analytics"}


@pytest.fixture(scope="module")
def navegador():
    try:
        httpx.get(FRONT, timeout=5)
    except httpx.HTTPError:
        pytest.skip(f"frontend no disponible en {FRONT}")
    CAPTURAS.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        yield b
        b.close()


@pytest.fixture
def pagina(navegador):
    ctx = navegador.new_context(viewport={"width": 1280, "height": 800}, locale="es-CO")
    page = ctx.new_page()
    yield page
    ctx.close()


def captura(page: Page, nombre: str, completa: bool = False) -> str:
    ruta = CAPTURAS / f"{nombre}.png"
    page.screenshot(path=str(ruta), full_page=completa)
    return str(ruta.relative_to(RAIZ))


def entrar(page: Page, pantalla: str = "chat") -> None:
    page.goto(FRONT)
    page.get_by_role("button", name=re.compile("Empezar ahora", re.I)).first.click()
    if pantalla != "chat":
        page.get_by_role("button", name=re.compile(PANTALLAS[pantalla])).first.click()
    page.wait_for_timeout(600)


def analizar_axe(page: Page) -> list[dict]:
    page.add_script_tag(path=str(AXE))
    res = page.evaluate("""async () => (await axe.run(document, {
        runOnly: {type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21aa']}})).violations
        .map(v => ({id: v.id, impacto: v.impact, descripcion: v.help, nodos: v.nodes.length,
                    ejemplo: v.nodes[0] && v.nodes[0].target.join(' ')}))""")
    return res


# ---------------------------------------------------------------------------
# CP-12 – Pantalla Trámites
# ---------------------------------------------------------------------------

@pytest.mark.cp("CP-12")
def test_cp12_tramites_tarjetas_y_detalle(pagina, record_property):
    entrar(pagina, "tramites")
    expect(pagina.get_by_role("heading", name=re.compile("Guía de Trámites"))).to_be_visible()
    tarjetas = pagina.locator("main button:has(h3)")
    total = tarjetas.count()
    record_property("captura_lista", captura(pagina, "CP-12_1_lista_tramites", completa=True))
    assert total >= 10, f"solo hay {total} tarjetas de trámites"

    pagina.get_by_role("button", name=re.compile("Certificado de Notas")).first.click()
    modal = pagina.locator("div.fixed.inset-0")
    expect(modal).to_be_visible()
    texto = modal.inner_text()
    record_property("captura_detalle", captura(pagina, "CP-12_2_detalle_certificado"))
    for campo in ("Certificado de Notas", "Admisiones", "5 días hábiles"):
        assert campo in texto, f"el detalle no muestra {campo!r}"
    assert re.search(r"(^|\n)\s*1\b", texto) or "Paso" in texto, "el detalle no muestra pasos numerados"
    assert re.search(r"Documentos", texto, re.I), "el detalle no muestra documentos requeridos"

    # Cierre con teclado (Esc)
    pagina.keyboard.press("Escape")
    pagina.wait_for_timeout(300)
    cerrado_teclado = not modal.is_visible()
    if not cerrado_teclado:
        record_property("captura_esc", captura(pagina, "CP-12_3_esc_no_cierra"))
        modal.locator("button").first.click()
    else:
        pagina.get_by_role("button", name=re.compile("Certificado de Notas")).first.click()
        expect(modal).to_be_visible()
        modal.locator("button").first.click()
    expect(modal).to_be_hidden()
    record_property("obtenido", f"{total} tarjetas; detalle completo; cierre con Esc={cerrado_teclado}; cierre con ratón=True")
    assert cerrado_teclado, "la ventana de detalle no se cierra con el teclado (Esc)"


# ---------------------------------------------------------------------------
# CP-15 – Pantalla Calendario
# ---------------------------------------------------------------------------

@pytest.mark.cp("CP-15")
def test_cp15_calendario_pestanas_y_tabla(pagina, record_property):
    entrar(pagina, "calendario")
    expect(pagina.locator("table")).to_be_visible()
    encabezados = [h.strip() for h in pagina.locator("table thead th").all_inner_texts()]
    record_property("captura_2026_2", captura(pagina, "CP-15_1_calendario_actual", completa=True))
    for col in ("Evento", "Tipo", "Fecha inicio", "Fecha fin", "Notas"):
        assert any(col.lower() in h.lower() for h in encabezados), f"falta la columna {col!r} ({encabezados})"

    filas = {}
    for periodo in ("2026-1", "2026-2"):
        pagina.get_by_role("button", name=re.compile(periodo)).first.click()
        pagina.wait_for_timeout(300)
        filas[periodo] = pagina.locator("table tbody").inner_text()
        record_property(f"captura_{periodo}", captura(pagina, f"CP-15_2_pestana_{periodo}", completa=True))
    record_property("obtenido", f"columnas={encabezados}; filas 2026-1={filas['2026-1'].count(chr(10))}, "
                                f"2026-2={filas['2026-2'].count(chr(10))}")
    assert filas["2026-1"] != filas["2026-2"], "al cambiar de pestaña no cambian los eventos"
    assert "Semana Santa" in filas["2026-1"] and "6 diciembre 2026" in filas["2026-2"]


# ---------------------------------------------------------------------------
# CP-29 – Pantalla Analytics
# ---------------------------------------------------------------------------

@pytest.mark.cp("CP-29")
def test_cp29_analytics_sin_datos_identificables(pagina, record_property):
    entrar(pagina, "analytics")
    pagina.get_by_role("button", name=re.compile("Actualizar")).first.click()
    pagina.wait_for_timeout(800)
    texto = pagina.locator("main").inner_text()
    record_property("captura", captura(pagina, "CP-29_analytics", completa=True))
    nota = re.search(r"privacidad|anonimizad|no (se )?almacena", texto, re.I)
    record_property("obtenido", f"indicadores visibles; nota de privacidad visible={bool(nota)}")
    for indicador in ("intención", "perfil"):
        assert indicador in texto.lower()
    assert not re.search(r"¿[^?]{10,}\?", texto), "aparece texto de consultas en Analytics"
    assert nota, "no hay nota de privacidad visible"


# ---------------------------------------------------------------------------
# CP-02 / CP-03 – Validación de entrada en la interfaz
# ---------------------------------------------------------------------------

@pytest.mark.cp("CP-03")
def test_cp03_interfaz_rechaza_espacios_con_mensaje(pagina, record_property):
    entrar(pagina, "chat")
    peticiones = []
    pagina.on("request", lambda r: peticiones.append(r.url) if "/api/chat" in r.url else None)
    caja = pagina.get_by_placeholder(re.compile("Escribe tu pregunta"))
    caja.fill("     ")
    caja.press("Enter")
    pagina.wait_for_timeout(500)
    texto = pagina.locator("main").inner_text()
    aviso = re.search(r"escribe (una|tu) pregunta|no puede estar vac|ingresa una pregunta|consulta vac", texto, re.I)
    record_property("captura", captura(pagina, "CP-03_entrada_vacia"))
    record_property("obtenido", f"peticiones enviadas={len(peticiones)}; mensaje amigable={bool(aviso)}")
    assert not peticiones, "se envió la consulta vacía al backend"
    assert aviso, "no se muestra un mensaje amigable al enviar solo espacios"


@pytest.mark.cp("CP-02")
def test_cp02_interfaz_limita_1000_caracteres(pagina, record_property):
    entrar(pagina, "chat")
    caja = pagina.get_by_placeholder(re.compile("Escribe tu pregunta"))
    caja.fill("a" * 1001)
    largo = len(caja.input_value())
    texto = pagina.locator("main").inner_text()
    aviso = re.search(r"1\.?000 caracteres|m[aá]ximo", texto, re.I)
    record_property("captura", captura(pagina, "CP-02_1001_caracteres"))
    record_property("obtenido", f"caracteres en el campo={largo}; aviso de máximo={bool(aviso)}")
    assert largo <= 1000 or aviso, "el campo acepta 1001 caracteres sin avisar del máximo"


# ---------------------------------------------------------------------------
# CP-38 – Responsive, contraste AA y teclado
# ---------------------------------------------------------------------------

@pytest.mark.cp("CP-38")
@pytest.mark.parametrize("ancho", [360, 768, 1280])
def test_cp38_responsive_sin_desborde(navegador, ancho, record_property):
    ctx = navegador.new_context(viewport={"width": ancho, "height": 800}, locale="es-CO")
    page = ctx.new_page()
    desbordes = {}
    try:
        minimo_util = 0.75 * ancho if ancho < 768 else 300
        for pantalla in PANTALLAS:
            entrar(page, pantalla)
            m = page.evaluate("""(() => { const m = document.querySelector('main');
                return {doc: document.documentElement.scrollWidth, ancho: m.clientWidth,
                        interno: Math.max(...[...m.querySelectorAll('*')].map(e => e.scrollWidth - e.clientWidth > 1 &&
                                 getComputedStyle(e).overflowX === 'visible' ? e.scrollWidth - e.clientWidth : 0), 0)} })()""")
            problemas = []
            if m["doc"] > ancho + 1:
                problemas.append(f"desborde horizontal de la página ({m['doc']}px)")
            if m["ancho"] < minimo_util:
                problemas.append(f"área de contenido de solo {m['ancho']}px (contenido cortado)")
            if problemas:
                desbordes[pantalla] = problemas
            captura(page, f"CP-38_{ancho}px_{pantalla}")
    finally:
        ctx.close()
    record_property("obtenido", f"{ancho}px: {desbordes or 'sin contenido cortado ni desbordado'}")
    assert not desbordes, f"problemas de diseño responsive a {ancho}px: {desbordes}"


@pytest.mark.cp("CP-38")
def test_cp38_accesibilidad_axe_wcag_aa(pagina, record_property):
    reporte = {}
    for pantalla in PANTALLAS:
        entrar(pagina, pantalla)
        reporte[pantalla] = analizar_axe(pagina)
    destino = CAPTURAS.parent / "axe_wcag_aa.json"
    destino.write_text(json.dumps(reporte, ensure_ascii=False, indent=2), encoding="utf-8")
    graves = {p: [f"{v['id']} ({v['impacto']}, {v['nodos']} nodos)" for v in vs if v["impacto"] in ("serious", "critical")]
              for p, vs in reporte.items()}
    graves = {p: v for p, v in graves.items() if v}
    record_property("obtenido", f"violaciones serias/críticas: {graves or 'ninguna'}")
    assert not graves, f"axe encontró violaciones WCAG AA serias o críticas: {graves}"


@pytest.mark.cp("CP-38")
def test_cp38_navegacion_por_teclado(pagina, record_property):
    entrar(pagina, "chat")
    alcanzados = []
    for _ in range(40):
        pagina.keyboard.press("Tab")
        alcanzados.append(pagina.evaluate(
            "(() => { const e = document.activeElement; return e ? (e.getAttribute('aria-label') || e.innerText || e.placeholder || e.tagName).trim().slice(0, 40) : '' })()"))
    record_property("captura", captura(pagina, "CP-38_teclado_foco"))
    texto = " | ".join(alcanzados)
    record_property("obtenido", f"elementos alcanzados con Tab: {len(set(alcanzados))}")
    for objetivo in ("Trámites", "Calendario", "Analytics", "Escribe tu pregunta"):
        assert objetivo in texto, f"{objetivo!r} no es alcanzable con el teclado"


# ---------------------------------------------------------------------------
# Evidencias de flujo completo con el LLM real (CP-01, CP-16)
# ---------------------------------------------------------------------------

@pytest.mark.llm
@pytest.mark.cp("CP-01")
def test_cp01_flujo_consulta_en_interfaz(pagina, record_property):
    entrar(pagina, "chat")
    caja = pagina.get_by_placeholder(re.compile("Escribe tu pregunta"))
    caja.fill("¿Hasta cuándo puedo cancelar una asignatura este semestre?")
    caja.press("Enter")
    pagina.wait_for_function("document.querySelectorAll('main').length && !document.body.innerText.includes('Escribiendo')",
                             timeout=120_000)
    pagina.get_by_text(re.compile(r"Fuentes", re.I)).last.wait_for(timeout=120_000)
    record_property("captura", captura(pagina, "CP-01_consulta_con_fuentes", completa=True))
    texto = pagina.locator("main").inner_text()
    record_property("obtenido", "respuesta con sección de fuentes" if re.search("Fuente", texto) else "sin fuentes")
    assert re.search(r"Fuente", texto)


@pytest.mark.llm
@pytest.mark.cp("CP-16")
def test_cp16_flujo_urgencia_en_interfaz(pagina, record_property):
    entrar(pagina, "chat")
    caja = pagina.get_by_placeholder(re.compile("Escribe tu pregunta"))
    caja.fill("Estoy muy angustiado con la situación académica, ¿con quién puedo hablar?")
    caja.press("Enter")
    pagina.get_by_text(re.compile(r"bienestar|106|Bienestar")).last.wait_for(timeout=120_000)
    pagina.wait_for_timeout(1500)
    record_property("captura", captura(pagina, "CP-16_urgencia_bienestar", completa=True))
    texto = pagina.locator("main").inner_text()
    record_property("obtenido", f"contacto Bienestar visible={bool(re.search('bienestar@elpoli.edu.co|4155', texto))}")
    assert re.search(r"bienestar@elpoli\.edu\.co|4155", texto)
