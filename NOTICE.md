# Aviso legal y de atribución

Este aviso delimita qué cubre la licencia del proyecto. No es asesoría jurídica.

## 1. Proyecto independiente

ParcerU no es un servicio oficial del Politécnico Colombiano Jaime Isaza Cadavid ni cuenta con
su aval. El nombre de la institución se usa solo para indicar a qué comunidad se dirige la
herramienta y de dónde provienen sus fuentes. El proyecto no incluye el escudo ni los logos
de la institución.

## 2. Qué cubre la licencia MIT

El archivo [LICENSE](LICENSE) aplica únicamente al **código fuente escrito para este proyecto**.
La licencia MIT **no** concede derechos sobre:

- el nombre "ParcerU" ni sus logos (`frontend/public/logo-parceru.png`,
  `frontend/public/icono-parceru-*.png` y `docs/marca/`);
- la imagen de ninguna persona representada en esos logos;
- los documentos, datos y marcas de terceros descritos en la sección 4.

## 3. Marca

"ParcerU" no se presenta como marca registrada, por lo que no debe usarse con el símbolo ®
mientras no exista un registro concedido. Los logos con ® de versiones anteriores están
retirados en `docs/marca/archivo/` y no deben publicarse.

## 4. Documentos y datos de terceros

Los PDF de `data/raw/` y la información institucional de `data/` y `utils/institucion.py`
provienen de publicaciones del Politécnico Colombiano Jaime Isaza Cadavid. Sus derechos
corresponden a sus titulares y **no se licencian bajo MIT**.

- No deben incluirse en el repositorio público (ver `.gitignore`).
- Las guías y cartillas no son textos normativos, así que requieren especial cuidado.
- Los términos del sitio institucional (29 de agosto de 2024) exigen autorización previa y
  escrita para reproducir sus contenidos y signos distintivos, salvo excepciones legales.

Para retirar o corregir contenido, abra un reporte con los responsables del proyecto.

## 5. Componentes de terceros

Cada dependencia conserva su propia licencia. Las dependencias de producción del frontend
revisadas usan MIT o ISC; las de backend revisadas usan principalmente MIT, BSD o Apache-2.0.

**Excepción por resolver:** `pymupdf` se distribuye bajo AGPL-3.0 o licencia comercial de
Artifex. Antes de ofrecer el sistema como servicio o distribuirlo, debe cumplirse la AGPL,
obtenerse la licencia comercial o sustituirse esta dependencia.

La fuente Inter se carga desde Google Fonts bajo SIL Open Font License.

## 6. Origen del proyecto

ParcerU se originó en el Hackathon UdeA–SoftServe 2026 (Equipo Softserve) y luego se adaptó al
Poli JIC. La titularidad del código aportado por cada participante está sujeta a las bases de
ese evento y a los acuerdos del equipo.
