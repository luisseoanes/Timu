"""R3-PUB-04 Lo que la portada publica muestra en local: valores PROVISIONALES sacados de la web
actual de TIMU (https://timu.com.co, revisada el 2026-11-17), pendientes de que TIMU los confirme
(docs/pendientes-externos.md, «Valores provisionales»). Desplegado, los escribe Administracion.
La mision, la vision y los valores no son de la web: los mando TIMU el 2026-12-19.

Lo siembra `datos_demo` por la API.
"""

from typing import Any

# Administracion -> Datos de TIMU. El WhatsApp es el numero ficticio de local, como antes en
# `.env.example`: el de TIMU lo escribe Administracion.
DATOS_TIMU: dict[str, Any] = {
    "razon_social": "TIMU S.A.S.",
    "nit": "901635168-2",
    "presentacion": (
        "Integramos profesionales y entidades de salud física y mental para perros y gatos, y "
        "facilitamos el acceso a esos servicios con nuestros planes de salud. Somos un equipo "
        "capacitado en salud veterinaria y servicio, con entidades aliadas que nos permiten dar "
        "una atención más especializada, oportuna y humana: medicina veterinaria prepagada y "
        "clínica veterinaria."
    ),
    "mision": (
        "Transformar el cuidado de las mascotas, haciendo que la salud veterinaria sea accesible, "
        "oportuna y cercana, para brindar bienestar a quienes amamos y tranquilidad a sus familias."
    ),
    "vision": (
        "Ser una empresa referente en salud veterinaria en Colombia, reconocida por transformar la "
        "manera en que las familias protegen y cuidan a sus mascotas a lo largo de sus vidas."
    ),
    # El ADN de TIMU. La frase de cada uno espera al diseno definitivo de la portada.
    "valores": ["Empatía", "Responsabilidad", "Accesibilidad", "Oportunidad", "Innovación"],
    "clinica_nombre": "TIMU clínica veterinaria",
    "clinica_direccion": "Calle 35 # 66a 51",
    "clinica_barrio": "Los Conquistadores, Laureles",
    "clinica_ciudad": "Medellín",
    "clinica_horario": (
        "Lunes a viernes de 9:00 a. m. a 6:00 p. m.; " "sábados de 9:00 a. m. a 5:00 p. m."
    ),
    "horario_atencion": (
        "Medicina prepagada y clínicas aliadas las 24 horas; nuestra clínica, de lunes a sábado."
    ),
    "telefonos": ["+573016244775", "+573184140551"],
    # El de Comercial, que atiende las urgencias (respuesta 54 de TIMU, 2026-12-04).
    "telefono_urgencias": "+573184140551",
    "whatsapp": "+573000000000",
    "correo": "administracion@timu.com.co",
    # La de la web actual: deja de existir cuando la web nueva sustituya a WordPress.
    "politica_datos_url": "https://timu.com.co/wp-content/uploads/2025/05/Habeas-Data-TIMU.pdf",
    "redes": [
        {"nombre": "Instagram", "url": "https://www.instagram.com/timumedicinaprepagada/"},
        {
            "nombre": "Instagram de la clínica",
            "url": "https://www.instagram.com/timuclinicaveterinaria/",
        },
    ],
}

_24_HORAS = {"siempre": True}


def _tel(numero: str, *, whatsapp: bool = False) -> dict[str, Any]:
    return {"numero": numero, "whatsapp": whatsapp}


def _semana(
    *, lv: str | None = None, ls: str | None = None, s: str | None = None, d: str | None = None
) -> dict[str, Any]:
    """El horario por dias: de lunes a viernes, de lunes a sabado, los sabados y los domingos."""
    laborables = ("lunes", "martes", "miercoles", "jueves", "viernes")
    dias: dict[str, Any] = {}
    for cuales, horas in (
        (laborables, lv),
        ((*laborables, "sabado"), ls),
        (("sabado",), s),
        (("domingo",), d),
    ):
        if horas:
            desde, hasta = horas.split("-")
            franja = {"desde": desde, "hasta": hasta}
            dias |= {dia: {"como": "franjas", "franjas": [franja]} for dia in cuales}
    return {"dias": dias}


# Administracion -> Aliadas: los 18 aliados vigentes que confirmo TIMU (mensajes del 2026-12-16 al
# 2026-12-21), con lo que no dijeron tomado de su web, en el orden de la red del valle (de norte a
# sur) y despues los que no tienen sede. Sin logos: son marcas de terceros que la administracion
# sube. La ficha de cada uno, con su segundo telefono, en docs/portada-publica.md.
ALIADAS: list[dict[str, Any]] = [
    {
        "nombre": "The Dog's Club",
        "tipos": ["hospedaje"],
        "ciudad": "Girardota",
        "telefonos": [_tel("3013365229")],
        "presentacion": "Hotel canino, con ruta de transporte.",
    },
    {
        "nombre": "Clínica veterinaria Catper",
        "tipos": ["clinica"],
        "ciudad": "Bello",
        "barrio": "Ciudad Niquía",
        "direccion": "Diagonal 53 # 43-54",
        "telefonos": [_tel("3232813374")],
        "horario_semanal": _semana(ls="10:00-20:00"),
    },
    {
        "nombre": "Hospital Veterinario Universidad de Antioquia",
        "tipos": ["clinica"],
        "ciudad": "Medellín",
        "barrio": "Robledo",
        "direccion": "Carrera 75 # 65-87",
        "como_llegar": "Bloque 41, sede Robledo",
        "telefonos": [_tel("3015531096")],
        "horario_semanal": _semana(lv="08:00-17:00", s="08:00-16:00"),
    },
    {
        "nombre": "CVA Centro Veterinario La América",
        "tipos": ["clinica"],
        "ciudad": "Medellín",
        "barrio": "La América",
        "direccion": "Carrera 84 # 44c-40",
        "telefonos": [_tel("3134672337")],
        "horario_semanal": _semana(lv="09:00-20:00", s="09:00-18:00", d="09:00-15:00"),
    },
    {
        "nombre": "Clínica Veterinaria Mira Bosques",
        "tipos": ["clinica"],
        "ciudad": "Medellín",
        "barrio": "Laureles",
        "direccion": "Carrera 86 # 34-4",
        "como_llegar": "Detrás de la Universidad Adventista",
        "telefonos": [_tel("6042536999"), _tel("3004305499")],
        "horario_semanal": _24_HORAS,
        "presentacion": "Con el Dr. Juan David Patiño, especialista en dermatología veterinaria.",
    },
    {
        "nombre": "Clínica veterinaria Integral Vet",
        "tipos": ["clinica"],
        "ciudad": "Medellín",
        "barrio": "Aguacatala",
        "direccion": "Calle 15 sur # 48-144",
        "como_llegar": "Cerca de la estación del metro",
        "telefonos": [_tel("6045060790"), _tel("3052276909")],
        "horario_semanal": _24_HORAS,
    },
    {
        "nombre": "Clínica veterinaria La Vete",
        "tipos": ["clinica"],
        "ciudad": "Itagüí",
        "barrio": "Samaria",
        "direccion": "Carrera 56 # 34-47",
        "telefonos": [_tel("6042812058")],
        "horario_semanal": _24_HORAS,
    },
    {
        "nombre": "Centro Veterinario Agrosanti",
        "tipos": ["clinica"],
        "ciudad": "Itagüí",
        "barrio": "Santa María",
        "direccion": "Calle 77 # 50-30",
        "como_llegar": "Cerca de la entrada peatonal de la Mayorista",
        "telefonos": [_tel("6044334974")],
        "horario_semanal": _semana(ls="10:00-19:00"),
    },
    {
        "nombre": "Clínica Veterinaria Vida Animal",
        "tipos": ["clinica"],
        "ciudad": "Envigado",
        "barrio": "Alcalá",
        "direccion": "Calle 39 sur # 43a 26",
        "telefonos": [_tel("3147234881")],
        "horario_semanal": _24_HORAS,
    },
    {
        "nombre": "Amascotas",
        "tipos": ["peluqueria", "tienda"],
        "ciudad": "Envigado",
        "barrio": "Alcalá",
        "direccion": "Calle 39a sur # 46-24",
        "telefonos": [_tel("3506276400")],
        "horario_semanal": _semana(ls="10:00-19:00"),
    },
    {
        "nombre": "Clínica Veterinaria Elemental",
        "tipos": ["clinica"],
        "ciudad": "Envigado",
        "barrio": "La Sebastiana",
        "direccion": "Transversal 36 sur # 29-92",
        "telefonos": [_tel("3137981817")],
        "horario_semanal": _24_HORAS,
    },
    {
        "nombre": "Clínica veterinaria LIVET",
        "tipos": ["clinica"],
        "ciudad": "Sabaneta",
        "direccion": "Calle 75 sur # 38a-17",
        "como_llegar": "Vía a la doctora, primer piso del edificio Jordania Real",
        "telefonos": [_tel("6044949277"), _tel("3004074393", whatsapp=True)],
        "horario_semanal": _semana(ls="09:00-18:00"),
    },
    {
        "nombre": "Clínica veterinaria Kahuana",
        "tipos": ["clinica"],
        "ciudad": "La Estrella",
        "direccion": "Carrera 57 # 76b sur 12",
        "telefonos": [_tel("3003889231")],
        "horario_semanal": _semana(lv="10:00-19:00", s="10:00-17:00"),
    },
    {
        "nombre": "Safari campamento de mascotas",
        "tipos": ["hospedaje"],
        "ciudad": "Medellín",
        "barrio": "Santa Elena",
        "telefonos": [_tel("3022611480")],
        "presentacion": "Guardería canina, con ruta de transporte.",
    },
    {
        "nombre": "Dr. Henry González",
        "tipos": ["especialista"],
        "tiene_sede": False,
        "ciudad": "Medellín",
        "horario_semanal": _semana(lv="08:00-18:00"),
        "presentacion": "Oftalmología de perros y gatos.",
    },
    {
        "nombre": "AnesVet",
        "tipos": ["especialista"],
        "tiene_sede": False,
        "ciudad": "Medellín",
        "horario_semanal": _semana(ls="09:00-19:00"),
        "presentacion": "Especialistas en anestesia segura.",
    },
    {
        "nombre": "Berny",
        "tipos": ["farmacia"],
        "tiene_sede": False,
        "ciudad": "Medellín",
        "telefonos": [_tel("3044605955")],
    },
    {
        "nombre": "Trafunpet",
        "tipos": ["funeraria"],
        "tiene_sede": False,
        "ciudad": "Medellín",
        "telefonos": [_tel("3053564555")],
        "horario_semanal": _24_HORAS,
        "presentacion": "Transporte y funeraria para mascotas.",
    },
]

# Administracion -> Planes -> Beneficios adicionales: lo que la web dice de cada plan y no es un
# tipo de servicio que se agenda. Donde la web se contradice consigo misma o con el plegable
# 2026 (la hospitalizacion de Mi Amigo Fiel), manda el plegable, que ya siembra `datos_demo`.
_FUNEBRE = {
    "nombre": "Servicio fúnebre",
    "cubre": "100 %",
    "carencia_dias": 30,
    "detalle": (
        "Traslado las 24 horas, biocremación individual, cofre de cenizas, dos recordatorios, un "
        "portarretrato, una planta para sembrar y certificado del procedimiento. Para peludos de "
        "9 años o más, desde los 90 días."
    ),
}
_DESPARASITANTE_EXTERNO = {
    "nombre": "Desparasitante externo para perros",
    "cubre": "Cada 3 meses",
    "carencia_dias": 1,
    "detalle": "De una marca que elige TIMU, con entrega a domicilio.",
}
_ESPECIALISTA = {
    "nombre": "Consulta con especialista",
    "cubre": "30 %",
    "carencia_dias": 90,
    "detalle": (
        "Dermatología, oftalmología, neurología, etología, cardiología, ortopedia y nefrología."
    ),
}


def _coberturas(
    pct: int,
    cirugia: str | None = None,
    examenes: str | None = None,
    pct_cirugia: int | None = None,
) -> list[dict[str, Any]]:
    cubre = f"{pct_cirugia or pct} %"
    return [
        {"nombre": "Cirugía", "cubre": cubre, "carencia_dias": 30, "detalle": cirugia},
        {"nombre": "Exámenes", "cubre": f"{pct} %", "carencia_dias": 30, "detalle": examenes},
        {"nombre": "Procedimientos no quirúrgicos", "cubre": f"{pct} %", "carencia_dias": 30},
        {"nombre": "Profilaxis", "cubre": f"{pct} %", "carencia_dias": 30},
    ]


ADICIONALES: dict[str, list[dict[str, Any]]] = {
    # El plegable pone todo esto al 30 %, y la cirugia no la nombra: sigue el 10 % de la web.
    "colita_feliz": [
        _FUNEBRE,
        {**_DESPARASITANTE_EXTERNO, "cubre": "30 %, cada 3 meses"},
        {
            **_ESPECIALISTA,
            "detalle": "Una al año, en neurología, dermatología u oftalmología.",
        },
        *_coberturas(30, pct_cirugia=10),
        {
            "nombre": "Certificados de salud",
            "cubre": "20 % de descuento",
            "detalle": "En nuestra clínica.",
        },
    ],
    "mi_amigo_fiel": [
        _FUNEBRE,
        _DESPARASITANTE_EXTERNO,
        _ESPECIALISTA,
        *_coberturas(
            40,
            cirugia="Hasta $850.000 por episodio.",
            examenes="Hasta $350.000 por episodio.",
        ),
        {
            "nombre": "Certificados de salud",
            "cubre": "40 % de descuento",
            "detalle": "En nuestra clínica.",
        },
        {
            "nombre": "Baño y peluquería",
            "cubre": "30 %",
            "tercero": True,
            "detalle": "TIMU no garantiza siempre su disponibilidad.",
        },
        {
            "nombre": "Precios preferenciales",
            "cubre": "Desde el 5 %",
            "tercero": True,
            "detalle": (
                "Microchip, hospedaje, guardería, transporte, dieta BARF, medicamentos de fórmula "
                "y accesorios, con los terceros que tengan convenio."
            ),
        },
    ],
    "amigos_por_siempre": [
        _FUNEBRE,
        _DESPARASITANTE_EXTERNO,
        _ESPECIALISTA,
        *_coberturas(80),
        {
            "nombre": "Certificados de salud",
            "cubre": "60 % de descuento",
            "detalle": "En nuestra clínica.",
        },
    ],
}
