"""
agentes/runtime_extractor.py
-----------------------------
Extractor de documentos en tiempo real desde el portal oficial del
Politécnico Colombiano Jaime Isaza Cadavid (politecnicojic.edu.co).

En lugar de depender solo de documentos pre-indexados, este módulo:
  1. Recorre las páginas normativas del portal (reglamento estudiantil,
     tarifas, calendario, acuerdos académicos/directivos) y extrae los
     enlaces de descarga publicados (jDownloads: ?task=download.send&id=N).
  2. Selecciona los documentos más relacionados con la consulta.
  3. Descarga los PDFs en memoria (con caché) y extrae su texto.
  4. Rankea los fragmentos por coincidencia con la consulta y retorna
     los más relevantes, listos para el Answerer.

Uso:
    from agentes.runtime_extractor import extraer_documentos_runtime
    docs = extraer_documentos_runtime("cancelación de asignaturas")
"""

from __future__ import annotations

import io
import re
import time
import unicodedata
from html import unescape
from urllib.parse import urljoin

import httpx

from utils import institucion as inst
from utils.logger import get_logger

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

_BASE_PORTAL = inst.URL_PORTAL

# Páginas del portal donde se publican documentos normativos descargables.
_PAGINAS_NORMATIVAS: list[str] = [
    inst.URL_REGLAMENTO,
    inst.URL_TARIFAS,
    inst.URL_CALENDARIO,
    inst.URL_ACUERDOS_ACADEMICOS,
    inst.URL_ACUERDOS_DIRECTIVOS,
]

_TIMEOUT_BUSQUEDA = 10   # segundos por página HTML
_TIMEOUT_PDF = 25        # segundos para descarga de PDF
_MAX_PDFS_POR_QUERY = 3  # máximo de PDFs legibles que se procesan por consulta
_MAX_CANDIDATOS = 6      # candidatos a intentar (algunos acuerdos son escaneados, sin texto)
_MAX_CHUNKS_RETORNO = 6  # fragmentos más relevantes que se entregan al Answerer
_TTL_CACHE_SEG = 6 * 3600

_HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; CopilotoPoliJIC/1.0)",
    "Accept": "text/html,application/xhtml+xml,application/pdf",
}

# Enlaces de descarga de jDownloads en el portal del Poli, p. ej.:
# <a href="/reglamento-estudiantil?task=download.send&amp;id=6371&amp;catid=318&amp;m=0"
#    class="jd_download_url">Acuerdo Consejo Directivo 06 del 12 de marzo de 2025</a>
_RE_ENLACE_DOC = re.compile(
    r'<a[^>]+href="([^"]*task=download\.send[^"]*)"[^>]*>\s*([^<]+?)\s*</a>',
    re.IGNORECASE,
)
# Enlaces directos a PDF
_RE_ENLACE_PDF = re.compile(
    r'<a[^>]+href="([^"]+\.pdf)"[^>]*>\s*([^<]+?)\s*</a>',
    re.IGNORECASE,
)

# Fechas tipo "12 de marzo de 2025", "2025-04-01" o "01/04/2025"
_RE_FECHA_DOC = re.compile(
    r"(\d{1,2} de [a-záéíóú]+ de \d{4}|\d{4}-\d{2}-\d{2}|\d{1,2}[/-]\d{1,2}[/-]\d{2,4})",
    re.IGNORECASE,
)

_TITULOS_IGNORADOS = {"descargar", "ver", "leer más", "leer mas", "abrir", "aquí", "aqui"}

_STOPWORDS = {
    "de", "la", "el", "los", "las", "y", "o", "en", "a", "un", "una", "que", "por",
    "para", "con", "del", "al", "se", "es", "su", "sus", "como", "cual", "cuales",
    "cuando", "donde", "mi", "me", "puedo", "debo", "hay", "son", "sobre", "lo",
    "le", "ya", "si", "no", "politecnico", "poli", "colombiano", "jaime", "isaza",
    "cadavid", "estudiante", "universidad", "institucion",
}

_CHUNK_SIZE = 700
_CHUNK_OVERLAP = 120

# Cachés en memoria: listado de documentos y texto extraído por URL
_cache_listado: dict = {"ts": 0.0, "docs": []}
_cache_textos: dict[str, tuple[float, str]] = {}


# ---------------------------------------------------------------------------
# Utilidades de texto
# ---------------------------------------------------------------------------


def _normalizar(texto: str) -> str:
    """Minúsculas y sin tildes, para comparar términos de forma robusta."""
    texto = unicodedata.normalize("NFD", texto.lower())
    return "".join(c for c in texto if unicodedata.category(c) != "Mn")


def _terminos(query: str) -> set[str]:
    """Términos significativos de la consulta (sin stopwords)."""
    return {
        t for t in re.findall(r"[a-z0-9]+", _normalizar(query))
        if len(t) > 2 and t not in _STOPWORDS
    }


def _puntaje(texto: str, terminos: set[str]) -> int:
    """Número de apariciones de los términos de la consulta en el texto."""
    if not terminos:
        return 0
    norm = _normalizar(texto)
    return sum(norm.count(t) for t in terminos)


# ---------------------------------------------------------------------------
# Listado y selección de documentos del portal
# ---------------------------------------------------------------------------


def _listar_documentos_portal() -> list[dict]:
    """
    Recorre las páginas normativas del portal y extrae los documentos
    descargables publicados. El resultado se cachea en memoria.

    Returns:
        Lista de dicts: {titulo, url_descarga, fecha_publicacion, pagina}
    """
    ahora = time.time()
    if _cache_listado["docs"] and ahora - _cache_listado["ts"] < _TTL_CACHE_SEG:
        return _cache_listado["docs"]

    vistos: set[str] = set()
    documentos: list[dict] = []
    for pagina in _PAGINAS_NORMATIVAS:
        try:
            resp = httpx.get(
                pagina, headers=_HEADERS, timeout=_TIMEOUT_BUSQUEDA, follow_redirects=True
            )
            if resp.status_code != 200:
                logger.warning("RuntimeExtractor: %s respondió %d", pagina, resp.status_code)
                continue
            html = resp.text
            for regex in (_RE_ENLACE_DOC, _RE_ENLACE_PDF):
                for match in regex.finditer(html):
                    ruta = unescape(match.group(1))
                    titulo = unescape(match.group(2)).strip()
                    if len(titulo) < 4 or titulo.lower() in _TITULOS_IGNORADOS:
                        continue
                    url = urljoin(_BASE_PORTAL + "/", ruta)
                    if url in vistos:
                        continue
                    vistos.add(url)
                    contexto = html[max(0, match.start() - 300): match.end() + 300]
                    fechas = _RE_FECHA_DOC.findall(titulo) or _RE_FECHA_DOC.findall(contexto)
                    documentos.append({
                        "titulo": titulo,
                        "url_descarga": url,
                        "fecha_publicacion": fechas[0] if fechas else "No disponible",
                        "pagina": pagina,
                    })
        except httpx.TimeoutException:
            logger.warning("RuntimeExtractor: timeout consultando %s", pagina)
        except Exception as exc:  # noqa: BLE001
            logger.warning("RuntimeExtractor: error consultando %s — %s", pagina, exc)

    logger.info("RuntimeExtractor: %d documentos listados en el portal", len(documentos))
    if documentos:
        _cache_listado.update(ts=ahora, docs=documentos)
    return documentos


# Pistas para relacionar la consulta con la página donde se publica el documento
_PISTAS_PAGINA: dict[str, tuple[str, ...]] = {
    inst.URL_TARIFAS: ("tarifa", "valor", "costo", "precio", "cuanto", "pago", "derechos"),
    inst.URL_CALENDARIO: ("fecha", "calendario", "plazo", "periodo", "clases", "cuando"),
    inst.URL_REGLAMENTO: (
        "reglamento", "norma", "articulo", "sancion", "cancel", "reintegro",
        "transferencia", "homolog", "grado", "nota", "academic", "disciplin",
        "matricula", "validacion", "prueba", "promedio", "titulo",
    ),
}


def _buscar_en_portal(query: str) -> list[dict]:
    """
    Selecciona los documentos del portal más relacionados con la consulta.

    Los títulos de los acuerdos suelen ser poco descriptivos ("Acuerdo
    Consejo Directivo 12 del..."), por eso se combina el título con la
    página donde está publicado (reglamento, tarifas, calendario) y, si
    nada coincide, se usa el reglamento estudiantil base.

    Args:
        query: Término de búsqueda (ej. "cancelación de asignaturas").

    Returns:
        Lista de dicts: {titulo, url_descarga, fecha_publicacion, pagina}
    """
    try:
        documentos = _listar_documentos_portal()
        if not documentos:
            return []

        terminos = _terminos(query)
        q = _normalizar(query)

        def score(doc: dict) -> int:
            s = _puntaje(doc["titulo"], terminos) * 3
            pistas = _PISTAS_PAGINA.get(doc["pagina"], ())
            if any(p in q for p in pistas):
                s += 2
            return s

        # Se descartan documentos que ya se sabe que no tienen texto (escaneados)
        legibles = [d for d in documentos if _cache_textos.get(d["url_descarga"], (0, "x"))[1]]
        ordenados = sorted(legibles, key=score, reverse=True)
        seleccion = [d for d in ordenados if score(d) > 0][:_MAX_CANDIDATOS]

        # El reglamento base (Acuerdo 12 de 2002, el último publicado en la página)
        # concentra casi toda la norma: se incluye primero si la consulta es normativa
        # o si nada coincidió.
        reglamento = [d for d in legibles if d["pagina"] == inst.URL_REGLAMENTO]
        base = reglamento[-1] if reglamento else None
        es_normativa = any(p in q for p in _PISTAS_PAGINA[inst.URL_REGLAMENTO])
        if base and (es_normativa or not seleccion) and base not in seleccion:
            seleccion.insert(0, base)

        logger.info(
            "RuntimeExtractor: %d documentos seleccionados para '%s'",
            len(seleccion), query[:60],
        )
        return seleccion

    except Exception as exc:  # noqa: BLE001
        logger.error("RuntimeExtractor: error en búsqueda — %s", exc)
        return []


# ---------------------------------------------------------------------------
# Descarga y extracción de PDF en memoria
# ---------------------------------------------------------------------------


def _descargar_pdf_en_memoria(url: str) -> bytes | None:
    """
    Descarga un PDF en memoria sin guardarlo en disco.

    Args:
        url: URL de descarga del PDF.

    Returns:
        Bytes del PDF, o None si falló.
    """
    try:
        logger.info("RuntimeExtractor: descargando PDF desde %s", url)
        resp = httpx.get(url, headers=_HEADERS, timeout=_TIMEOUT_PDF, follow_redirects=True)
        if resp.status_code != 200:
            logger.warning("RuntimeExtractor: PDF respondió %d — %s", resp.status_code, url)
            return None

        content_type = resp.headers.get("content-type", "")
        if not resp.content.startswith(b"%PDF") and "pdf" not in content_type.lower():
            # jDownloads puede servir .doc/.xlsx o una página de error HTML
            logger.warning("RuntimeExtractor: contenido no es PDF (%s) — %s", content_type, url)
            return None

        logger.info("RuntimeExtractor: PDF descargado %.1f KB", len(resp.content) / 1024)
        return resp.content

    except httpx.TimeoutException:
        logger.warning("RuntimeExtractor: timeout descargando %s", url)
        return None
    except Exception as exc:  # noqa: BLE001
        logger.error("RuntimeExtractor: error descargando PDF — %s", exc)
        return None


def _extraer_texto_pdf(pdf_bytes: bytes) -> str:
    """
    Extrae texto de un PDF en memoria usando PyMuPDF (fitz).

    Args:
        pdf_bytes: Contenido del PDF como bytes.

    Returns:
        Texto extraído del PDF.
    """
    try:
        import fitz  # PyMuPDF

        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        partes = []
        for num_pag, pagina in enumerate(doc, start=1):
            texto = pagina.get_text("text")
            if texto.strip():
                partes.append(f"[Página {num_pag}]\n{texto}")
        doc.close()
        return "\n\n".join(partes)

    except ImportError:
        logger.warning("RuntimeExtractor: PyMuPDF no disponible, usando fallback pypdf")
        return _extraer_texto_pdf_fallback(pdf_bytes)
    except Exception as exc:  # noqa: BLE001
        logger.error("RuntimeExtractor: error extrayendo texto del PDF — %s", exc)
        return ""


def _extraer_texto_pdf_fallback(pdf_bytes: bytes) -> str:
    """Fallback con pypdf si PyMuPDF no está disponible."""
    try:
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(pdf_bytes))
        partes = []
        for num_pag, pagina in enumerate(reader.pages, start=1):
            texto = pagina.extract_text() or ""
            if texto.strip():
                partes.append(f"[Página {num_pag}]\n{texto}")
        return "\n\n".join(partes)
    except Exception as exc:  # noqa: BLE001
        logger.error("RuntimeExtractor: fallback pypdf también falló — %s", exc)
        return ""


# ---------------------------------------------------------------------------
# Chunking del texto extraído
# ---------------------------------------------------------------------------


def _chunkear_texto(texto: str, fuente: str) -> list[dict]:
    """
    Divide el texto en chunks con solapamiento.

    Args:
        texto:  Texto completo del documento.
        fuente: Título o URL del documento (para metadatos).

    Returns:
        Lista de dicts: {contenido, fuente, tipo}
    """
    if not texto.strip():
        return []

    chunks = []
    inicio = 0
    while inicio < len(texto):
        fin = min(inicio + _CHUNK_SIZE, len(texto))
        fragmento = texto[inicio:fin].strip()
        if fragmento:
            chunks.append({
                "contenido": fragmento,
                "fuente": fuente,
                "tipo": "runtime_pdf",
            })
        if fin >= len(texto):
            break
        inicio = fin - _CHUNK_OVERLAP

    logger.info("RuntimeExtractor: generados %d chunks desde '%s'", len(chunks), fuente[:60])
    return chunks


# ---------------------------------------------------------------------------
# Función principal pública
# ---------------------------------------------------------------------------


def extraer_documentos_runtime(query: str) -> list[dict]:
    """
    Pipeline completo: listado del portal → selección → descarga PDF →
    extracción → chunks rankeados por relevancia.

    Args:
        query: Consulta del usuario (ej. "cancelación de asignaturas").

    Returns:
        Lista de chunks: [{contenido, fuente, tipo, fecha_publicacion, url_origen}]
        Retorna [] si no se encontró nada o ocurrió un error.
    """
    if not query or not query.strip():
        return []

    documentos_encontrados = _buscar_en_portal(query)
    if not documentos_encontrados:
        logger.info("RuntimeExtractor: no se encontraron documentos para '%s'", query[:60])
        return []

    terminos = _terminos(query)
    todos_los_chunks: list[dict] = []
    procesados = 0
    for doc_meta in documentos_encontrados:
        if procesados >= _MAX_PDFS_POR_QUERY:
            break
        url = doc_meta["url_descarga"]
        titulo = doc_meta["titulo"]

        cacheado = _cache_textos.get(url)
        if cacheado and time.time() - cacheado[0] < _TTL_CACHE_SEG:
            texto = cacheado[1]
        else:
            pdf_bytes = _descargar_pdf_en_memoria(url)
            if not pdf_bytes:
                continue
            texto = _extraer_texto_pdf(pdf_bytes)
            # Se cachea también el texto vacío para no volver a descargar escaneados
            _cache_textos[url] = (time.time(), texto)

        if not texto.strip():
            logger.info("RuntimeExtractor: PDF escaneado o sin texto, se omite — %s", url)
            continue
        procesados += 1

        chunks = _chunkear_texto(texto, fuente=f"{inst.NOMBRE_CORTO} — {titulo}")
        for chunk in chunks:
            chunk["fecha_publicacion"] = doc_meta["fecha_publicacion"]
            chunk["url_origen"] = url
            chunk["_score"] = _puntaje(chunk["contenido"], terminos)
        todos_los_chunks.extend(chunks)

    todos_los_chunks.sort(key=lambda c: c["_score"], reverse=True)
    mejores = [c for c in todos_los_chunks if c["_score"] > 0][:_MAX_CHUNKS_RETORNO]
    if not mejores:
        mejores = todos_los_chunks[:2]
    for chunk in mejores:
        chunk.pop("_score", None)

    logger.info(
        "RuntimeExtractor: pipeline completo para '%s' — %d chunks relevantes",
        query[:60], len(mejores),
    )
    return mejores
