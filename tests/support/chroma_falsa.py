"""
tests/support/chroma_falsa.py
-----------------------------
Colección ChromaDB simulada con fragmentos SINTÉTICOS con la forma del Reglamento
Estudiantil (no son texto oficial: el artículo 45 de asistencia es inventado). Permite probar el flujo RAG
sin la base vectorial ni el modelo de embeddings.
"""

from __future__ import annotations

FRAGMENTOS = [
    (
        "ARTÍCULO 27. Cancelación de asignaturas. El estudiante podrá cancelar asignaturas "
        "dentro de las fechas establecidas en el calendario académico, siempre que no sean correquisito.",
        {"fuente": "Documento_Sintetico_de_Prueba", "documento": "Documento_Sintetico_de_Prueba",
         "pagina": 12, "articulo": "Artículo 27", "categoria": "reglamento_pregrado"},
        0.18,
    ),
    (
        "ARTÍCULO 15. Reingreso. Quien haya interrumpido sus estudios podrá solicitar reingreso "
        "ante la Coordinación de Admisiones dentro de los plazos del calendario académico.",
        {"fuente": "Documento_Sintetico_de_Prueba", "documento": "Documento_Sintetico_de_Prueba",
         "pagina": 7, "articulo": "Artículo 15", "categoria": "reglamento_pregrado"},
        0.22,
    ),
    (
        "ARTÍCULO 45. Asistencia. La inasistencia injustificada al 20% de las clases programadas "
        "de una asignatura acarrea su pérdida por fallas.",
        {"fuente": "Documento_Sintetico_de_Prueba", "documento": "Documento_Sintetico_de_Prueba",
         "pagina": 19, "articulo": "Artículo 45", "categoria": "reglamento_pregrado"},
        0.30,
    ),
]


class ColeccionFalsa:
    def __init__(self, fragmentos=None):
        self.fragmentos = list(FRAGMENTOS if fragmentos is None else fragmentos)
        self.consultas: list[dict] = []

    def query(self, query_texts, n_results=6, include=None, where=None):
        self.consultas.append({"textos": query_texts, "where": where})
        frags = self.fragmentos[:n_results]
        docs = [[f[0] for f in frags] for _ in query_texts]
        metas = [[f[1] for f in frags] for _ in query_texts]
        dists = [[f[2] for f in frags] for _ in query_texts]
        return {"documents": docs, "metadatas": metas, "distances": dists}
