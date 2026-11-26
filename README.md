# 🎓 ParcerU — Copiloto administrativo independiente para la comunidad del Politécnico Colombiano Jaime Isaza Cadavid

Sistema multi-agente (LangGraph + FastAPI + React) que orienta a estudiantes, docentes y
personal administrativo del **Politécnico Colombiano Jaime Isaza Cadavid (Poli JIC)** sobre
reglamento estudiantil, trámites, calendario académico, tarifas, grados y bienestar.

> Adaptación del proyecto original del Hackathon UdeA–SoftServe. Toda la información
> institucional proviene de documentos y páginas oficiales de
> [politecnicojic.edu.co](https://www.politecnicojic.edu.co) (consultados en noviembre de 2026).

---

## ⚡ Arranque rápido

```bash
pip install -r requirements.txt
cp .env.example .env              # agrega GROQ_API_KEY (gratis en console.groq.com)

python run_ingesta.py             # indexa los PDFs de data/raw/ en ChromaDB

py -m uvicorn backend.main:app --reload --port 8000     # backend
cd frontend && npm install && npm run dev                # frontend → http://localhost:5173
```

En Windows también puedes usar `start_app.bat`.

---

## 🏛️ ¿Qué cambió respecto a la versión UdeA?

| Componente | Versión Poli JIC |
|---|---|
| **Datos institucionales** | Centralizados en `utils/institucion.py` (nombre, PBX, correos, sedes, facultades, URLs, tarifas 2026). Cambiar de institución = editar un archivo. |
| **Base de conocimiento (RAG)** | `data/raw/`: Reglamento Estudiantil (Acuerdo CD 12/2002, 58 págs.), Acuerdos CD 22/2005, 26/2007 y 36/2007, guía de cancelación vía web, guía de grados, tarifas 2026 de servicios conexos, tarifas de posgrado y cartilla de Gratuidad. |
| **PDFs escaneados** | `data/raw/escaneados_requieren_ocr/`: acuerdos sin capa de texto (calendario, tarifas de matrícula, modificaciones 2019–2025). Necesitan OCR antes de indexarlos. |
| **Calendario** | `data/calendario/calendario.json` con las fechas oficiales 2026-1, 2026-2 y 2027-1 (Acuerdo Consejo Académico 09 de 2026). El backend lo sirve en `/api/calendario` y el chat lo usa como contexto en preguntas de fechas. |
| **Trámites** | `data/tramites/tramites.json`: 22 trámites del Poli (certificados, cancelación vía Portal Académico, grado en Polidinámico, transferencia interna, reingreso, validaciones, homologación, segundo calificador, recursos, silla vacía, becas/gratuidad…) con costos 2026 y artículos del reglamento. |
| **Búsqueda en vivo** | `agentes/runtime_extractor.py` recorre las páginas normativas del portal del Poli (reglamento, tarifas, calendario, acuerdos), descarga los PDFs publicados y rankea fragmentos. Omite los escaneados y guarda en caché. |
| **Portal Académico** | El antiguo scraper del SIA se reemplazó por `agentes/portal_academico.py`: el Portal Académico (Universitas XXI) del Poli exige inicio de sesión, así que el asistente orienta con pasos y enlaces oficiales en vez de inventar cupos u horarios. |
| **Router** | Vocabulario del Poli (Polidinámico, Polivirtual, Universitas XXI, sedes de Rionegro, Apartadó, Bello…, facultades y programas técnicos y tecnológicos) y "bajo rendimiento académico" como señal de urgencia. |
| **Urgencias** | Contactos del Poli: Admisiones (ext. 4435), Bienestar (ext. 4155), PBX, Línea 106, 123 y 155, y el sistema PQRSD "Te Oigo". |
| **Interfaz** | Paleta oficial del Manual de Identidad Visual 2025 (verde `#009240`, amarillo `#FFD400`), con tonos oscuros derivados para que el texto blanco cumpla el contraste AA. Textos, ejemplos y enlaces del Poli. |

---

## 📞 Datos institucionales usados

- **Sede principal:** Carrera 48 No. 7-151, El Poblado, Medellín · PBX (604) 444 7654 / (604) 319 7900
- **Coordinación de Admisiones y Programación Académica:** admisiones@elpoli.edu.co · ext. 4435 · Bloque P31
- **Bienestar Institucional:** bienestar@elpoli.edu.co · ext. 4155 · Bloque P40, of. 504
- **Matrículas:** matriculas@elpoli.edu.co · **Grados:** solicitudgrados@elpoli.edu.co
- **Sistemas:** Portal Académico (Universitas XXI), Polidinámico, Polivirtual, correo @elpoli.edu.co
- **Sedes:** Medellín, Centro Regional Oriente (Rionegro), Centro Regional Urabá (Apartadó), Bello, Niquía, Marinilla, San Jerónimo

---

## 🗂️ Estructura

```
agentes/            Grafo LangGraph: router, supervisor, rag, trámites, búsqueda, urgencias, grader…
backend/main.py     API FastAPI (/api/chat, /api/tramites, /api/calendario, /api/portal-academico/oferta…)
data/raw/           PDFs oficiales del Poli que se indexan
data/calendario/    Calendario académico oficial (JSON)
data/tramites/      Catálogo de trámites (JSON)
frontend/           React + Vite + Tailwind
utils/institucion.py  Fuente única de datos institucionales
```

---

## ✅ Pruebas

```bash
py -m pytest tests -q          # 47 pruebas del backend
cd frontend && npx vitest --run # 25 pruebas del frontend
```

---

## ⚠️ Pendientes recomendados

1. **OCR** de `data/raw/escaneados_requieren_ocr/` (p. ej., con `ocrmypdf`) para que el RAG tenga las tarifas de matrícula y las modificaciones recientes del reglamento.
2. **Validar con la institución** los trámites cuyo procedimiento detallado no está publicado (trabajo de grado, homologación, transferencia), que hoy se describen según el reglamento.
3. **Actualizar cada semestre** `data/calendario/calendario.json` y `TARIFAS_2026` en `utils/institucion.py`.
4. Si se va a desplegar, crear proyectos nuevos en Railway y Vercel y definir `VITE_API_URL` en el frontend. La carpeta `.vercel` que vinculaba el proyecto UdeA no se copió.

> Herramienta orientativa e independiente: no es un servicio oficial del Poli, no cuenta con su aval
> y no reemplaza la información oficial de sus dependencias. Licencias, marcas y contenidos de terceros: ver [NOTICE.md](NOTICE.md).
