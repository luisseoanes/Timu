"""Datos iniciales de los catalogos.

Son valores de arranque, editables luego desde el panel. Los esquemas preventivos siguen
pautas veterinarias generales y deben ser validados por el equipo medico de TIMU antes de
produccion: cambiar aqui y volver a correr la carga actualiza sin duplicar.
"""

from typing import Any

# Activas (decidido con el usuario el 2026-11-20, valor provisional hasta que TIMU lo confirme):
# donde TIMU tiene operacion, Bogota y Medellin con su area metropolitana (el Valle de Aburra, donde
# estan sus aliadas). `activa` solo se usa al crear la ciudad: despues la decide el administrador en
# Catalogos, y volver a cargar no la pisa (`SOLO_AL_CREAR`).
CIUDADES: list[dict[str, Any]] = [
    {
        "codigo": "11001",
        "nombre": "Bogotá",
        "activa": True,
        "departamento": "Bogotá D.C.",
        "latitud": 4.7110,
        "longitud": -74.0721,
    },
    {
        "codigo": "05001",
        "nombre": "Medellín",
        "activa": True,
        "departamento": "Antioquia",
        "latitud": 6.2442,
        "longitud": -75.5812,
        "a_la_clinica": True,  # Valle de Aburra: la clinica de Laureles
    },
    {
        "codigo": "76001",
        "nombre": "Cali",
        "activa": False,
        "departamento": "Valle del Cauca",
        "latitud": 3.4516,
        "longitud": -76.5320,
    },
    {
        "codigo": "08001",
        "nombre": "Barranquilla",
        "activa": False,
        "departamento": "Atlántico",
        "latitud": 10.9685,
        "longitud": -74.7813,
    },
    {
        "codigo": "13001",
        "nombre": "Cartagena",
        "activa": False,
        "departamento": "Bolívar",
        "latitud": 10.3910,
        "longitud": -75.4794,
    },
    {
        "codigo": "68001",
        "nombre": "Bucaramanga",
        "activa": False,
        "departamento": "Santander",
        "latitud": 7.1193,
        "longitud": -73.1227,
    },
    {
        "codigo": "66001",
        "nombre": "Pereira",
        "activa": False,
        "departamento": "Risaralda",
        "latitud": 4.8133,
        "longitud": -75.6961,
    },
    {
        "codigo": "17001",
        "nombre": "Manizales",
        "activa": False,
        "departamento": "Caldas",
        "latitud": 5.0703,
        "longitud": -75.5138,
    },
    {
        "codigo": "63001",
        "nombre": "Armenia",
        "activa": False,
        "departamento": "Quindío",
        "latitud": 4.5339,
        "longitud": -75.6811,
    },
    {
        "codigo": "54001",
        "nombre": "Cúcuta",
        "activa": False,
        "departamento": "Norte de Santander",
        "latitud": 7.8939,
        "longitud": -72.5078,
    },
    {
        "codigo": "73001",
        "nombre": "Ibagué",
        "activa": False,
        "departamento": "Tolima",
        "latitud": 4.4389,
        "longitud": -75.2322,
    },
    {
        "codigo": "47001",
        "nombre": "Santa Marta",
        "activa": False,
        "departamento": "Magdalena",
        "latitud": 11.2408,
        "longitud": -74.1990,
    },
    {
        "codigo": "50001",
        "nombre": "Villavicencio",
        "activa": False,
        "departamento": "Meta",
        "latitud": 4.1420,
        "longitud": -73.6266,
    },
    {
        "codigo": "52001",
        "nombre": "Pasto",
        "activa": False,
        "departamento": "Nariño",
        "latitud": 1.2136,
        "longitud": -77.2811,
    },
    {
        "codigo": "41001",
        "nombre": "Neiva",
        "activa": False,
        "departamento": "Huila",
        "latitud": 2.9273,
        "longitud": -75.2819,
    },
    {
        "codigo": "05088",
        "nombre": "Bello",
        "activa": True,
        "departamento": "Antioquia",
        "latitud": 6.3373,
        "longitud": -75.5580,
        "a_la_clinica": True,  # Valle de Aburra: la clinica de Laureles
    },
    {
        "codigo": "05266",
        "nombre": "Envigado",
        "activa": True,
        "departamento": "Antioquia",
        "latitud": 6.1759,
        "longitud": -75.5917,
        "a_la_clinica": True,  # Valle de Aburra: la clinica de Laureles
    },
    {
        "codigo": "05360",
        "nombre": "Itagüí",
        "activa": True,
        "departamento": "Antioquia",
        "latitud": 6.1846,
        "longitud": -75.5991,
        "a_la_clinica": True,  # Valle de Aburra: la clinica de Laureles
    },
    # R3-PUB-04 El resto del Valle de Aburrá, donde hay aliadas de TIMU (la red de la portada).
    {
        "codigo": "05631",
        "nombre": "Sabaneta",
        "activa": True,
        "departamento": "Antioquia",
        "latitud": 6.1515,
        "longitud": -75.6166,
        "a_la_clinica": True,  # Valle de Aburra: la clinica de Laureles
    },
    {
        "codigo": "05380",
        "nombre": "La Estrella",
        "activa": True,
        "departamento": "Antioquia",
        "latitud": 6.1576,
        "longitud": -75.643,
        "a_la_clinica": True,  # Valle de Aburra: la clinica de Laureles
    },
    {
        "codigo": "05129",
        "nombre": "Caldas",
        "activa": True,
        "departamento": "Antioquia",
        "latitud": 6.0911,
        "longitud": -75.6357,
        "a_la_clinica": True,  # Valle de Aburra: la clinica de Laureles
    },
    {
        "codigo": "05212",
        "nombre": "Copacabana",
        "activa": True,
        "departamento": "Antioquia",
        "latitud": 6.3487,
        "longitud": -75.5089,
        "a_la_clinica": True,  # Valle de Aburra: la clinica de Laureles
        "modo_atencion": "zona_centrica",  # respuesta 63
    },
    {
        "codigo": "05308",
        "nombre": "Girardota",
        "activa": True,
        "departamento": "Antioquia",
        "latitud": 6.3772,
        "longitud": -75.4446,
        "a_la_clinica": True,  # Valle de Aburra: la clinica de Laureles
        "modo_atencion": "sin_domicilio",  # respuesta 63
    },
    {
        "codigo": "05079",
        "nombre": "Barbosa",
        "activa": True,
        "departamento": "Antioquia",
        "latitud": 6.4386,
        "longitud": -75.333,
        "a_la_clinica": True,  # Valle de Aburra: la clinica de Laureles
        "modo_atencion": "sin_domicilio",  # respuesta 63
    },
    {
        "codigo": "25175",
        "nombre": "Chía",
        "activa": False,
        "departamento": "Cundinamarca",
        "latitud": 4.8617,
        "longitud": -74.0325,
    },
    {
        "codigo": "25754",
        "nombre": "Soacha",
        "activa": False,
        "departamento": "Cundinamarca",
        "latitud": 4.5793,
        "longitud": -74.2168,
    },
]

ESPECIES: list[dict[str, Any]] = [
    {"codigo": "canino", "nombre": "Canino"},
    {"codigo": "felino", "nombre": "Felino"},
]


def _paso(
    codigo: str,
    nombre: str,
    *campos: str,
    obligatorio: bool = True,
    opcionales: tuple[dict[str, Any], ...] = (),
) -> dict[str, Any]:
    """`campos` se exigen para guardar el paso; `opcionales`, no: cada uno con su nombre en
    palabras y si es una cifra, para que el panel arme el campo sin adivinarlo."""
    paso = {"codigo": codigo, "nombre": nombre, "obligatorio": obligatorio, "campos": list(campos)}
    if opcionales:
        paso["opcionales"] = list(opcionales)
    return paso


# 6.8 el peso de la mascota el dia de la desparasitacion, que va al carnet.
PESO = {"campo": "peso_kg", "nombre": "Peso de la mascota (kg)", "numerico": True}


_PASOS_CONSULTA = [
    _paso("valoracion", "Valoración clínica", "hallazgos"),
    _paso("plan", "Plan y recomendaciones", "recomendaciones"),
]
_PASOS_PREVENTIVO = [
    _paso("aplicacion", "Aplicación", "producto", "lote"),
    _paso("evidencia", "Evidencia fotográfica", obligatorio=False),
]
_PASOS_DESPARASITACION = [
    _paso("aplicacion", "Aplicación", "producto", "lote", opcionales=(PESO,)),
    _paso("evidencia", "Evidencia fotográfica", obligatorio=False),
]

# 6.5-06 Lo que da un plan. La consulta medica es una sola, por cualquier canal (respuesta 68 de
# TIMU, 2026-12-10): la gastan tres tipos de servicio.
TIPOS_BENEFICIO: list[dict[str, Any]] = [
    {"codigo": "consulta_medica", "nombre": "Consulta médica"},
    {"codigo": "vacunacion", "nombre": "Vacunación"},
    {"codigo": "desparasitacion", "nombre": "Desparasitación"},
    {"codigo": "control_post", "nombre": "Control post atención"},
    {"codigo": "orientacion_virtual", "nombre": "Orientación veterinaria virtual"},
    {"codigo": "atencion_aliada", "nombre": "Atención en clínica aliada"},
]

TIPOS_SERVICIO: list[dict[str, Any]] = [
    {
        "codigo": "consulta_domiciliaria",
        "beneficio_codigo": "consulta_medica",
        "nombre": "Consulta domiciliaria",
        "modalidad": "domiciliario",
        "duracion_min": 45,
        "pasos": _PASOS_CONSULTA,
    },
    {
        "codigo": "vacunacion",
        "beneficio_codigo": "vacunacion",
        "nombre": "Vacunación",
        "modalidad": "preventivo",
        "duracion_min": 20,
        # Solo la autorizacion de la familia (provisional, decidido con el usuario el 2026-11-30 y
        # mantenido el 2026-12-10): TIMU ofrece el preventivo y agenda a quien acepta (doc. 03,
        # I.1.5). Se escribe la del profesional en falso para que la recarga la cambie donde estaba.
        "requiere_autorizacion": False,
        "autorizacion_familia": True,
        "pasos": _PASOS_PREVENTIVO,
    },
    {
        "codigo": "desparasitacion",
        "beneficio_codigo": "desparasitacion",
        "nombre": "Desparasitación",
        "modalidad": "preventivo",
        "duracion_min": 15,
        # Solo la autorizacion de la familia (provisional, decidido con el usuario el 2026-11-30 y
        # mantenido el 2026-12-10): TIMU ofrece el preventivo y agenda a quien acepta (doc. 03,
        # I.1.5). Se escribe la del profesional en falso para que la recarga la cambie donde estaba.
        "requiere_autorizacion": False,
        "autorizacion_familia": True,
        "pasos": _PASOS_DESPARASITACION,
    },
    {
        "codigo": "consulta_clinica",
        "beneficio_codigo": "consulta_medica",
        "nombre": "Consulta clínica",
        "modalidad": "clinico",
        "duracion_min": 30,
        "pasos": _PASOS_CONSULTA,
    },
    {
        "codigo": "control_post",
        "beneficio_codigo": "control_post",
        "nombre": "Control post atención",
        "modalidad": "clinico",
        "duracion_min": 20,
    },
    {
        "codigo": "orientacion_virtual",
        "beneficio_codigo": "orientacion_virtual",
        "nombre": "Orientación veterinaria virtual",
        "modalidad": "virtual",
        "duracion_min": 20,
    },
    {
        "codigo": "atencion_aliada",
        "beneficio_codigo": "atencion_aliada",
        "nombre": "Atención en clínica aliada",
        "modalidad": "aliada",
        "duracion_min": 60,
        "requiere_autorizacion": True,
    },
    # La consulta que TIMU gestiona con una aliada (respuestas 67 y 68): la pide la familia a TIMU y
    # gasta la consulta medica, no la atencion en clinica aliada (la hospitalizacion).
    {
        "codigo": "consulta_aliada",
        "beneficio_codigo": "consulta_medica",
        "nombre": "Consulta en clínica aliada",
        "modalidad": "aliada",
        "duracion_min": 60,
        "requiere_autorizacion": True,
    },
]

ESQUEMAS_PREVENTIVOS: list[dict[str, Any]] = [
    {
        "codigo": "can_polivalente",
        "especie_codigo": "canino",
        "tipo": "vacuna",
        "nombre": "Polivalente canina (moquillo, parvovirus, hepatitis, parainfluenza)",
        "edad_minima_semanas": 6,
        "dosis_iniciales": 3,
        "intervalo_inicial_dias": 21,
        "intervalo_refuerzo_dias": 365,
    },
    {
        "codigo": "can_rabia",
        "especie_codigo": "canino",
        "tipo": "vacuna",
        "nombre": "Antirrábica canina",
        "edad_minima_semanas": 12,
        "dosis_iniciales": 1,
        "intervalo_refuerzo_dias": 365,
    },
    {
        "codigo": "can_desp_interna",
        "especie_codigo": "canino",
        "tipo": "desparasitacion_interna",
        "nombre": "Desparasitación interna canina",
        "edad_minima_semanas": 2,
        "dosis_iniciales": 3,
        "intervalo_inicial_dias": 15,
        "intervalo_refuerzo_dias": 90,
    },
    {
        "codigo": "can_desp_externa",
        "especie_codigo": "canino",
        "tipo": "desparasitacion_externa",
        "nombre": "Desparasitación externa canina",
        "edad_minima_semanas": 8,
        "dosis_iniciales": 1,
        "intervalo_refuerzo_dias": 30,
    },
    {
        "codigo": "fel_triple",
        "especie_codigo": "felino",
        "tipo": "vacuna",
        "nombre": "Triple felina (panleucopenia, rinotraqueitis, calicivirus)",
        "edad_minima_semanas": 8,
        "dosis_iniciales": 2,
        "intervalo_inicial_dias": 21,
        "intervalo_refuerzo_dias": 365,
    },
    {
        "codigo": "fel_rabia",
        "especie_codigo": "felino",
        "tipo": "vacuna",
        "nombre": "Antirrábica felina",
        "edad_minima_semanas": 12,
        "dosis_iniciales": 1,
        "intervalo_refuerzo_dias": 365,
    },
    {
        "codigo": "fel_desp_interna",
        "especie_codigo": "felino",
        "tipo": "desparasitacion_interna",
        "nombre": "Desparasitación interna felina",
        "edad_minima_semanas": 3,
        "dosis_iniciales": 3,
        "intervalo_inicial_dias": 15,
        "intervalo_refuerzo_dias": 90,
    },
]
