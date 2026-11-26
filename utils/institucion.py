"""
utils/institucion.py
--------------------
Fuente única de verdad con los datos institucionales del
Politécnico Colombiano Jaime Isaza Cadavid (Poli JIC).

Todos los agentes, el backend y la interfaz deben tomar nombres, contactos,
URLs y sedes desde aquí para que adaptar el copiloto a otra institución
(o actualizar un dato) requiera cambiar un solo archivo.

Datos tomados de https://www.politecnicojic.edu.co (consultado: noviembre 2026).
"""

# ── Identidad ────────────────────────────────────────────────────────────────
NOMBRE_COMPLETO = "Politécnico Colombiano Jaime Isaza Cadavid"
NOMBRE_CORTO = "Poli JIC"
NOMBRE_COLOQUIAL = "el Poli"
NOMBRE_ASISTENTE = "Parcerú"
CARACTER = "Institución Universitaria pública del departamento de Antioquia"
NIT = "890980136-6"

# ── Contacto general ─────────────────────────────────────────────────────────
DIRECCION_PRINCIPAL = "Carrera 48 No. 7-151, El Poblado, Medellín"
PBX = "(604) 444 7654"
PBX_ALTERNO = "(604) 319 7900"
CELULAR = "300 712 46 70"
DOMINIO_CORREO = "elpoli.edu.co"

URL_PORTAL = "https://www.politecnicojic.edu.co"
URL_PORTAL_ACADEMICO = "https://politecnicojic.universitasxxi.cloud/portal/login"
URL_POLIVIRTUAL = "https://elpolivirtual.elpoli.edu.co/login/index.php"
URL_POLIDINAMICO = "https://www2.politecnicojic.edu.co/polidinamico/polidinamico.php"
URL_FACTURAS = "http://financieraweb.elpoli.edu.co/facturaswebpag/index.php"
URL_CORREO = "https://mail.google.com/a/elpoli.edu.co"

URL_CALENDARIO = f"{URL_PORTAL}/calendario-academico"
URL_REGLAMENTO = f"{URL_PORTAL}/reglamento-estudiantil"
URL_ACUERDOS_DIRECTIVOS = f"{URL_PORTAL}/acuerdos-directivos"
URL_ACUERDOS_ACADEMICOS = f"{URL_PORTAL}/acuerdos-academicos"
URL_TARIFAS = f"{URL_PORTAL}/tarifas-de-matriculas-y-servicios"
URL_ADMISIONES = f"{URL_PORTAL}/coordinacion-de-admisiones-y-programacion-academica"
URL_ASPIRANTES = f"{URL_PORTAL}/aspirantes"
URL_INSCRIPCION_PREGRADOS = f"{URL_PORTAL}/inscripcion-pregrados"
URL_INSCRIPCION_POSGRADOS = f"{URL_PORTAL}/inscripcion-posgrados"
URL_GRADOS = f"{URL_PORTAL}/proceso-de-solicitud-de-grados"
URL_CERTIFICADOS = f"{URL_PORTAL}/certificados-academicos"
URL_BECAS = f"{URL_PORTAL}/becas-y-beneficios"
URL_BIENESTAR = f"{URL_PORTAL}/presentacion-bienestar-institucional"
URL_ESTUDIANTES = f"{URL_PORTAL}/estudiantes"
URL_PQRSD = f"{URL_PORTAL}/procedimiento-pqrsd"
URL_DIRECTORIO = f"{URL_PORTAL}/institucional/directorio-institucional"

# ── Oficinas clave ───────────────────────────────────────────────────────────
OFICINAS = {
    "admisiones": {
        "nombre": "Coordinación de Admisiones y Programación Académica",
        "funciones": "inscripción, admisión, matrícula, registro académico de notas, "
                     "certificados, grados y programación académica",
        "ubicacion": "Sede Medellín, Bloque P31, primer piso",
        "correo": "admisiones@elpoli.edu.co",
        "telefono": f"{PBX} ext. 4435",
        "horario": "Lunes a viernes 7:30 a.m.–12:00 m. y 1:30–5:35 p.m.",
    },
    "bienestar": {
        "nombre": "Dirección de Bienestar Institucional e Interacción Social",
        "ubicacion": "Sede Medellín, Bloque P40, oficina 504",
        "correo": "bienestar@elpoli.edu.co",
        "telefono": f"{PBX} ext. 4155",
        "horario": "Lunes a viernes 7:30 a.m.–12:00 m. y 1:15–5:35 p.m.",
    },
    "ingenieria": {
        "nombre": "Facultad de Ingeniería",
        "ubicacion": "Bloque P38, oficina 203",
        "correo": "fingenierias@elpoli.edu.co",
        "telefono": f"{PBX} ext. 4106",
    },
    "administracion": {
        "nombre": "Facultad de Administración",
        "ubicacion": "Bloque P36, oficina 203",
        "correo": "fadministracion@elpoli.edu.co",
        "telefono": f"{PBX} ext. 4138",
    },
    "denuncias": {
        "nombre": "Canal anticorrupción",
        "correo": "denuncias@elpoli.edu.co",
    },
}

CORREO_ADMISIONES = OFICINAS["admisiones"]["correo"]
CORREO_BIENESTAR = OFICINAS["bienestar"]["correo"]
# Correos de atención por tipo de solicitud (Guía de cancelación GD-GE01 y Guía de grados 2026)
CORREO_MATRICULAS = "matriculas@elpoli.edu.co"
CORREO_GRADOS = "solicitudgrados@elpoli.edu.co"

# Tarifas 2026 de servicios académicos conexos (Resolución VA 0960 del 27/11/2025), en COP
TARIFAS_2026 = {
    "otros_certificados": 12617,
    "calificaciones_por_semestre": 16872,
    "carne": 39762,
    "derechos_grado": 189230,
    "derechos_grado_privado": 264257,
    "copia_acta_grado_desde_2021": 20683,
    "duplicado_diploma_desde_2021": 110312,
    "formulario_inscripcion_pregrado": 49079,
    "formulario_inscripcion_posgrado": 173579,
    "formulario_reingreso_transferencia_externa": 74392,
    "reconocimiento_asignatura_externa_credito": 41304,
    "validacion_credito": 82754,
    "curso_vacaciones_credito": 82754,
    "silla_vacia_matriculados_credito": 195368,
    "silla_vacia_no_matriculados_credito": 208793,
}

# ── Sedes ────────────────────────────────────────────────────────────────────
SEDES = [
    {"nombre": "Sede Medellín (principal)", "direccion": DIRECCION_PRINCIPAL, "telefono": PBX},
    {"nombre": "Centro Regional Oriente", "direccion": "Calle 41 No. 50A-324, Rionegro (Sector San Joaquín)",
     "telefono": f"{PBX} ext. 4680", "correo": "oriente@elpoli.edu.co"},
    {"nombre": "Centro Regional Urabá", "direccion": "Corregimiento El Reposo, Apartadó",
     "telefono": "(604) 829 6856", "correo": "uraba@elpoli.edu.co"},
    {"nombre": "Centro de Laboratorios, Prácticas y Experimentación", "direccion": "Carrera 58 No. 27B-125, Bello",
     "telefono": "(604) 452 0999", "correo": "claboratorios@elpoli.edu.co"},
    {"nombre": "Centro de Laboratorios de Riegos y Maquinaria Agrícola", "direccion": "Diagonal 49A No. 32-121, Niquía (Bello)",
     "telefono": "(604) 482 6007", "correo": "niquia@elpoli.edu.co"},
    {"nombre": "Granja Román Gómez Gómez", "direccion": "Marinilla",
     "telefono": "(604) 548 5843", "correo": "granjamarinilla@elpoli.edu.co"},
    {"nombre": "Centro de Producción y Experimentación Acuícola", "direccion": "San Jerónimo",
     "telefono": "(604) 858 2555", "correo": "granjasanjeronimo@elpoli.edu.co"},
]

# ── Facultades ───────────────────────────────────────────────────────────────
FACULTADES = [
    "Facultad de Ingeniería",
    "Facultad de Administración",
    "Facultad de Ciencias Agrarias",
    "Facultad de Ciencias Básicas y Educación",
    "Facultad de Comunicación Audiovisual",
    "Facultad de Educación Física, Recreación y Deporte",
]

# ── Normativa ────────────────────────────────────────────────────────────────
REGLAMENTO_ESTUDIANTIL = (
    "Reglamento Estudiantil — Acuerdo del Consejo Directivo 12 del 05 de junio de 2002 "
    "(con sus modificaciones posteriores)"
)
ESTATUTO_GENERAL = "Estatuto General — Acuerdo del Consejo Directivo 10 del 21 de abril de 2008"

# ── Textos reutilizables ─────────────────────────────────────────────────────
CONTACTO_GENERAL = (
    f"{OFICINAS['admisiones']['nombre']}: {CORREO_ADMISIONES} | "
    f"PBX {PBX} ext. 4435"
)

LINEAS_EMERGENCIA = [
    f"{OFICINAS['admisiones']['nombre']}: {CORREO_ADMISIONES} — {PBX} ext. 4435",
    f"Bienestar Institucional: {CORREO_BIENESTAR} — {PBX} ext. 4155",
    f"PBX {NOMBRE_CORTO}: {PBX} / {PBX_ALTERNO}",
    "Línea de crisis / salud mental: 106 (línea nacional Colombia)",
    "Línea 123 (emergencias Medellín)",
]
