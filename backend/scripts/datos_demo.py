"""Datos de demostracion para ver el panel con vida en desarrollo.

Recorre la API como lo haria el panel (no escribe en la base por debajo): asi los datos
pasan por las mismas reglas de negocio, auditoria y eventos que los reales. Es
repetible: lo que ya existe (por documento, codigo o nombre) no se duplica.

Uso, con el stack arriba y despues de cargar_catalogos y seed:
    docker compose exec api python -m scripts.datos_demo

Corre en local y en el entorno de pruebas desplegado (staging, ver
docs/despliegue-staging.md); nunca contra produccion: se niega con cualquier otro ENVIRONMENT.
"""

import os
import re
import time
from datetime import date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import httpx
from sqlalchemy import select

# app.workers.tasks.comunicaciones conecta los mensajes entrantes con quien los contesta (el bot
# comercial), como en el worker.
import app.workers.tasks.comunicaciones  # noqa: F401
from app.api import perfiles
from app.core.config import Settings, settings
from app.core.database import sesion_worker
from app.core.enums import Rol
from app.main import app as api_app
from app.modules.catalogos.datos import CIUDADES
from app.modules.comunicaciones import service as comunicaciones
from app.modules.comunicaciones.models import Mensaje
from app.workers.tasks import cartera as tareas_cartera
from scripts.datos_portada import ADICIONALES, ALIADAS, DATOS_TIMU
from scripts.seed import MUNICIPIOS, PLANES_TIMU, beneficios_de, clave_inicial

API = os.environ.get("DEMO_API", "http://localhost:8000/api/v1")
# Donde se siembran datos de demostracion: nunca en produccion, que tiene datos reales.
AMBIENTES_DE_DEMOSTRACION = ("local", "staging")
BOGOTA = ZoneInfo("America/Bogota")

FAMILIAS: list[dict[str, Any]] = [
    {
        "titular_nombre": "Ana Ruiz",
        "documento": "1020304050",
        "telefono": "3001112233",
        "email": "ana@example.com",
        "ciudad": "Bogotá",
        "barrio": "Chapinero",
        "direccion": "Calle 80 # 15-20",
        "mascotas": [
            {
                "nombre": "Luna",
                "especie": "canino",
                "sexo": "hembra",
                "raza": "Criolla",
                "fecha_nacimiento": "2020-05-10",
                "peso_kg": 18.0,
            },
            {
                "nombre": "Michi",
                "especie": "felino",
                "sexo": "macho",
                "fecha_nacimiento": "2022-01-15",
                "peso_kg": 4.2,
            },
        ],
        "plan": "mi_amigo_fiel",
    },
    {
        "titular_nombre": "Carlos Pérez",
        "documento": "79123456",
        "telefono": "3104445566",
        "ciudad": "Bogotá",
        "barrio": "Usaquén",
        "direccion": "Carrera 7 # 120-45",
        "mascotas": [
            {
                "nombre": "Toby",
                "especie": "canino",
                "sexo": "macho",
                "raza": "Beagle",
                "fecha_nacimiento": "2019-08-01",
                "peso_kg": 11.5,
            }
        ],
        "plan": "colita_feliz",
    },
    {
        "titular_nombre": "Laura Gómez",
        "documento": "52987654",
        "telefono": "3157778899",
        "ciudad": "Bogotá",
        "barrio": "Teusaquillo",
        "direccion": "Avenida 19 # 100-12",
        "mascotas": [
            {
                "nombre": "Nala",
                "especie": "felino",
                "sexo": "hembra",
                "fecha_nacimiento": "2021-11-20",
                "peso_kg": 3.8,
            }
        ],
        "plan": "colita_feliz",
    },
    {
        "titular_nombre": "Jorge Ramírez",
        "documento": "80456123",
        "telefono": "3209990011",
        "email": "jorge@example.com",
        "ciudad": "Bogotá",
        "barrio": "Suba",
        "direccion": "Calle 140 # 9-30",
        "mascotas": [
            {
                "nombre": "Rocky",
                "especie": "canino",
                "sexo": "macho",
                "raza": "Labrador",
                "fecha_nacimiento": "2018-02-14",
                "peso_kg": 32.0,
            },
            {
                "nombre": "Kira",
                "especie": "canino",
                "sexo": "hembra",
                "raza": "Golden",
                "fecha_nacimiento": "2023-06-30",
                "peso_kg": 24.5,
            },
        ],
        "plan": "mi_amigo_fiel",
    },
    {
        "titular_nombre": "Marcela Torres",
        "documento": "1032456789",
        "telefono": "3015556677",
        "ciudad": "Medellín",
        "barrio": "El Poblado",
        "mascotas": [
            {
                "nombre": "Simba",
                "especie": "felino",
                "sexo": "macho",
                "fecha_nacimiento": "2020-09-09",
                "peso_kg": 5.1,
            }
        ],
        "plan": None,
    },
    # De Envigado, uno de los municipios de la respuesta 53, y afiliada por Comercial como en la
    # operacion real: es la unica de la siembra con su contrato en PDF.
    {
        "titular_nombre": "Beatriz Osorio",
        "documento": "43567890",
        "telefono": "3045551122",
        "email": "beatriz@example.com",
        "ciudad": "Envigado",
        "barrio": "Zúñiga",
        "direccion": "Calle 20 sur # 27-55",
        "mascotas": [
            {
                "nombre": "Bruno",
                "especie": "canino",
                "sexo": "macho",
                "raza": "Cocker",
                "fecha_nacimiento": "2021-04-12",
                "peso_kg": 13.2,
            }
        ],
        "plan": "amigos_por_siempre",
        "por_comercial": True,
    },
]

# Paula llega por WhatsApp: escribe al asistente (ESCRIBE_PAULA), que la crea con su conversación.
ESCRIBE_PAULA = ("Hola", "1")

INTERESADOS = [
    ("Paula Díaz", "3005551234", "whatsapp"),
    ("Andrés Mejía", "3112223344", "referido"),
    ("Sofía Herrera", "3206667788", "evento"),
    ("Camilo Rojas", "3013334455", "formulario"),
]

# Barrios del norte de Bogota, para que el optimizador de rutas tenga donde trabajar.
UBICACIONES = [
    (4.6683, -74.0548),
    (4.7016, -74.0306),
    (4.6858, -74.0567),
    (4.7239, -74.0402),
]

EN_CASA = ("domiciliario", "preventivo")
# Sin personal a domicilio: lo del plan se atiende por reembolso o en la clinica (respuesta 63).
SIN_DOMICILIO = {c["nombre"] for c in CIUDADES if c.get("modo_atencion") == "sin_domicilio"}

# Condiciones provisionales del plan (R3-PUB-02), PENDIENTES como las coberturas: las
# exclusiones son la nota legal del manual de marca de TIMU. De la carencia no se dice nada hasta
# que TIMU responda la 12 (decidido con el usuario el 2026-12-25). Lo de antes, «Sin periodo de
# carencia.», salia encima de siete beneficios con la suya, y se manda vacia para quitarlo donde ya
# estaba. Sin enlace de terminos: TIMU no tiene ese documento.
CONDICIONES: dict[str, str | None] = {
    "carencia": None,
    "exclusiones": (
        "Excluye preexistencias. Los beneficios no se acumulan y los topes aplican por episodio."
    ),
}

# Plantillas de consulta de prueba (DEU-15): el recorrido de e2e-stack elige «Otitis externa» al
# abrir una consulta y `operacion_demo` parte de ellas en parte de sus consultas. Son textos de
# demostracion, no protocolos de TIMU: los del equipo medico se escriben en Clinica.
PLANTILLAS_CONSULTA: list[dict[str, Any]] = [
    {
        "nombre": "Control general",
        "campos": {
            "motivo": "Control de salud de rutina.",
            "anamnesis": (
                "Come y bebe con normalidad. Sin vómito ni diarrea. Deposiciones normales."
            ),
            "examen_fisico": (
                "Alerta y responsivo. Mucosas rosadas, llenado capilar menor de 2 segundos. "
                "Hidratación normal. Auscultación cardiopulmonar sin hallazgos. Abdomen blando."
            ),
            "diagnostico": "Paciente sano.",
            "tratamiento": "Continuar con el plan preventivo. Próximo control en seis meses.",
        },
    },
    {
        "nombre": "Otitis externa",
        "tipo_servicio_codigo": "consulta_domiciliaria",
        "campos": {
            "motivo": "Se rasca las orejas y sacude la cabeza.",
            "examen_fisico": (
                "Conducto auditivo eritematoso, con cerumen oscuro y mal olor. Molestia al palpar "
                "la base de la oreja."
            ),
            "diagnostico": "Otitis externa.",
            "tratamiento": (
                "Limpieza ótica y gotas óticas cada 12 horas por 7 días. Control en 10 días."
            ),
        },
    },
    {
        "nombre": "Gastroenteritis leve",
        "campos": {
            "motivo": "Vómito y diarrea.",
            "anamnesis": "Empezó hace menos de 48 horas. Sigue tomando agua. Sin sangre en heces.",
            "examen_fisico": (
                "Alerta. Hidratación levemente disminuida. Leve molestia a la palpación "
                "abdominal, sin masas."
            ),
            "diagnostico": "Gastroenteritis aguda leve.",
            "tratamiento": (
                "Ayuno de sólidos por 12 horas y luego dieta blanda en porciones pequeñas por 3 "
                "días. Agua a voluntad. Volver a consultar si hay sangre, decaimiento o vómito "
                "que no cede."
            ),
        },
    },
]


def _clave_beneficio(b: dict[str, Any]) -> tuple[Any, ...]:
    return (
        b["beneficio_codigo"],
        b["cupo"],
        b["periodo_cupo"],
        b["cobertura_pct"],
        b.get("detalle"),
    )


# Un usuario por perfil del equipo (Seccion 12, docs/perfiles-y-permisos.md); el administrador,
# admin@timu.co, lo crea `inicializar`.
# (email, nombre, perfil principal, otros perfiles). Como las personas de TIMU (respuesta 51): tres
# llevan Administracion, y dos de ellas ademas Comercial y Atencion al Afiliado (12-09).
EQUIPO = [
    ("gerencia@timu.co", "Laura Gómez", "gerencia", ()),
    ("comercial@timu.co", "Valentina Ríos", "comercial", ("administracion",)),
    ("atencion@timu.co", "Mariana Ortiz", "atencion_cliente", ("administracion",)),
    ("administracion@timu.co", "Carlos Peña", "administracion", ()),
    ("medico@timu.co", "Dra. Sara Martínez", "medico", ()),
    ("auxiliar@timu.co", "Tomás Pardo", "auxiliar", ()),
]
CLAVE_EQUIPO = "demo12345"


# La API limita las peticiones por minuto y por usuario, y datos_demo las hace casi todas como el
# administrador: en un stack recien levantado, como el del CI, llega a superar el cupo.
REINTENTOS_LIMITE = 3


class _EsperaAlLimite(httpx.HTTPTransport):
    """Ante un 429 espera lo que diga Retry-After y repite la peticion, en vez de abortar."""

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        for _ in range(REINTENTOS_LIMITE):
            resp = super().handle_request(request)
            if resp.status_code != 429:
                return resp
            resp.read()
            resp.close()
            time.sleep(min(float(resp.headers.get("Retry-After", 5)), 60) + 0.5)
        return super().handle_request(request)


def sin_sesion() -> httpx.Client:
    """Un cliente sin cookies (la familia, un enlace de un solo uso) que tambien espera al limite.

    Ingreso y restablecimiento comparten 10 por minuto y por IP: sobre una base vacia, el equipo
    de prueba y las cuentas de las familias pasan de 10 en el mismo minuto."""
    return httpx.Client(base_url=API, timeout=30, transport=_EsperaAlLimite())


def comprobar_ambiente(ajustes: Settings, script: str) -> None:
    """Se niega a sembrar fuera de local y staging."""
    if ajustes.ENVIRONMENT not in AMBIENTES_DE_DEMOSTRACION:
        raise SystemExit(f"{script} solo corre en local o en staging, no en {ajustes.ENVIRONMENT}")


class Cliente:
    def __init__(self, email: str = "admin@timu.co", clave: str | None = None) -> None:
        """Sin clave, la del administrador que creo el seed (en staging, ADMIN_PASSWORD_INICIAL)."""
        self.http = httpx.Client(base_url=API, timeout=30, transport=_EsperaAlLimite())
        clave = clave or clave_inicial(settings)
        resp = self.http.post("/auth/login", data={"username": email, "password": clave})
        resp.raise_for_status()

    def get(self, ruta: str, **params: Any) -> Any:
        resp = self.http.get(ruta, params=params)
        resp.raise_for_status()
        return resp.json()

    def post(self, ruta: str, cuerpo: Any = None, *, permitir: tuple[int, ...] = ()) -> Any:
        resp = self.http.post(ruta, json=cuerpo)
        if resp.status_code in permitir:
            return None
        if resp.is_error:
            print(f"  ! {ruta}: {resp.status_code} {resp.text[:200]}")
            return None
        return resp.json() if resp.content else None

    def put(self, ruta: str, cuerpo: Any) -> Any:
        resp = self.http.put(ruta, json=cuerpo)
        resp.raise_for_status()
        return resp.json()

    def patch(self, ruta: str, cuerpo: Any) -> Any:
        resp = self.http.patch(ruta, json=cuerpo)
        resp.raise_for_status()
        return resp.json()


# Seccion 12 Cada perfil hace lo suyo (docs/perfiles-y-permisos.md): el script habla con la API
# como el perfil al que le toca cada ruta, leido de las guardas de la propia API. Si varios la
# admiten, el primero de esta lista.
PREFERENCIA = (
    Rol.ATENCION_CLIENTE,
    Rol.ADMINISTRACION,
    Rol.COMERCIAL,
    Rol.MEDICO,
    Rol.ADMIN,
    Rol.GERENCIA,
    Rol.AUXILIAR,
)


def _rutas_por_perfil() -> list[tuple[str, re.Pattern[str], frozenset[Rol]]]:
    salida = []
    for clave, roles in perfiles.matriz(api_app).items():
        if isinstance(roles, str):  # publico: vale con cualquier sesion
            roles = frozenset(Rol)
        metodos, ruta = clave.split(" ", 1)
        camino = ruta.removeprefix(settings.API_V1_PREFIX)
        patron = re.compile("^" + re.sub(r"\{[^}]+\}", "[^/]+", camino) + "$")
        salida += [(m, patron, roles) for m in metodos.split(",")]
    # Una ruta literal antes que una con parametros: /familias/supresion antes que /familias/{id}.
    return sorted(salida, key=lambda r: r[1].pattern.count("[^/]+"))


class _Despacho(httpx.Client):
    """Cada peticion sale con la sesion del perfil que la ruta admite."""

    def __init__(self, clientes: dict[Rol, Cliente]) -> None:
        super().__init__(base_url=API)
        self.clientes = clientes
        self.rutas = _rutas_por_perfil()

    def request(self, method: str, url: Any, **kwargs: Any) -> httpx.Response:  # type: ignore[override]
        camino = str(url).split("?")[0]
        for metodo, patron, roles in self.rutas:
            if metodo == method.upper() and patron.match(camino):
                rol = next((r for r in PREFERENCIA if r in roles and r in self.clientes), None)
                if rol is None:
                    raise RuntimeError(f"Ningun perfil del script puede {method} {camino}")
                return self.clientes[rol].http.request(method, url, **kwargs)
        raise RuntimeError(f"Ruta desconocida: {method} {camino}")


class Equipo(Cliente):
    """Un cliente por perfil del equipo; se usa como un `Cliente` cualquiera."""

    def __init__(self, clientes: dict[Rol, Cliente]) -> None:
        self.http = _Despacho(clientes)
        self.clientes = clientes

    def como(self, rol: Rol) -> Cliente:
        """El cliente de un perfil concreto: para lo que la API filtra por quien pregunta (las
        tareas de su area, los servicios del medico), no basta con un perfil que admita la ruta."""
        return self.clientes[rol]


def equipo() -> Equipo:
    """El administrador y los perfiles del equipo de prueba (crea los que falten)."""
    admin = Cliente()
    existentes = {u["email"]: u for u in admin.get("/auth/usuarios", limit=200)["items"]}
    for email, nombre, rol, otros in EQUIPO:
        perfiles = [rol, *otros]
        if email not in existentes:
            admin.post(
                "/auth/usuarios",
                {
                    "email": email,
                    "nombre": nombre,
                    "rol": rol,
                    "perfiles": perfiles,
                    "password": CLAVE_EQUIPO,
                },
            )
        elif (existentes[email]["rol"], set(existentes[email]["perfiles"])) != (rol, set(perfiles)):
            # Una base sembrada antes de los perfiles por funcion o de que una persona llevara
            # varios (unidad 59): el usuario pasa a los suyos.
            admin.patch(
                f"/auth/usuarios/{existentes[email]['id']}", {"rol": rol, "perfiles": perfiles}
            )
    clientes = {Rol.ADMIN: admin}
    for email, _, rol, _otros in EQUIPO:
        if Rol(rol) not in clientes:
            clientes[Rol(rol)] = Cliente(email, CLAVE_EQUIPO)
    return Equipo(clientes)


# Una persona escribe por WhatsApp, el bot la atiende y pide un asesor (6.11/04): la ficha de
# un interesado enseña su conversación (R2-PAN-09). Cada mensaje recorre el mismo camino que uno
# de Meta en el worker (`procesar_evento_whatsapp`), en orden y en su propia transacción: por el
# webhook esperaría al drenado en orden del outbox, de minuto en minuto, mensaje tras mensaje.
NUMERO_CONVERSACION = "573004445588"
# Las plantillas de WhatsApp que envia la plataforma, con texto provisional y dadas por aprobadas
# (decidido con el usuario el 2026-11-20): asi salen en la demo los avisos de mora, los
# recordatorios, la bienvenida y el seguimiento (6.2, 6.8, 6.19, 6.21), y quedan en el historial de
# cada familia. El texto y la aprobacion en Meta los pone TIMU (docs/pendientes-externos.md).
# «Medico en camino» queda sin registrar a proposito: Administracion la ve en «Lo que falta
# configurar». (nombre, titulo, categoria, cuerpo, variables)
PLANTILLAS_DEMO = [
    (
        "aviso_mora",
        "Aviso de mora",
        "utility",
        "Hola {{1}}, tu plan TIMU tiene un saldo de {{2}} desde el {{3}}. Ponte al día para que "
        "tu peludo siga protegido.",
        ["titular", "saldo", "vencimiento"],
    ),
    (
        "cuota_vencida",
        "Cuota vencida",
        "utility",
        "Hola {{1}}, tu cuota de {{2}} venció el {{3}}. Puedes pagarla por los medios de siempre.",
        ["titular", "saldo", "vencimiento"],
    ),
    (
        "aviso_congelamiento",
        "Aviso de congelamiento",
        "utility",
        "Hola {{1}}, tu saldo de {{2}} sigue pendiente desde el {{3}}. Si no se paga, el plan se "
        "congela y se pausan los servicios.",
        ["titular", "saldo", "vencimiento"],
    ),
    (
        "afiliacion_congelada",
        "Afiliación congelada",
        "utility",
        "Hola {{1}}, tu plan TIMU quedó congelado por el saldo pendiente. Al pagar, la "
        "cobertura vuelve 24 horas hábiles después.",
        ["titular"],
    ),
    (
        "afiliacion_reactivada",
        "Afiliación reactivada",
        "utility",
        "Hola {{1}}, recibimos tu pago: la cobertura de tu plan TIMU vuelve {{2}}. ¡Gracias!",
        ["titular", "desde"],
    ),
    (
        "aviso_cancelacion",
        "Aviso de cancelación",
        "utility",
        "Hola {{1}}, tu plan TIMU sigue en pausa con un saldo de {{2}} desde el {{3}}. Si no se "
        "paga, el plan se cancela a los 30 días.",
        ["titular", "saldo", "vencimiento"],
    ),
    (
        "afiliacion_cancelada",
        "Afiliación cancelada",
        "utility",
        "Hola {{1}}, tu plan TIMU se canceló porque pasaron 30 días sin registrar el pago. "
        "Escríbenos si quieres volver.",
        ["titular"],
    ),
    (
        "bienvenida",
        "Bienvenida",
        "utility",
        "¡Bienvenidos a TIMU, {{1}}! Ya están afiliados: {{2}}. Te escribimos para agendar la "
        "primera visita.",
        ["titular", "peludos"],
    ),
    (
        "completar_afiliacion",
        "Completar la afiliación",
        "utility",
        "Hola {{1}}, completa la afiliación de tu peludo en este enlace: {{2}}",
        ["nombre", "enlace"],
    ),
    (
        # IB-31 (unidad 9d): texto decidido con el usuario el 2026-12-19, provisional hasta que TIMU
        # lo apruebe. No promete la devolucion: la hace Cartera a mano, con su tarea.
        "afiliacion_rechazada",
        "Afiliación rechazada",
        "utility",
        "Hola {{1}}, revisamos tu afiliación a TIMU y no pudimos aprobarla. El motivo es {{2}}."
        " Si tienes dudas sobre tu pago, responde a este mensaje.",
        ["titular", "motivo"],
    ),
    (
        "recordatorio_preventivo",
        "Recordatorio de preventivo",
        "utility",
        "Hola {{1}}, se acercan los preventivos de {{2}}: {{3}}. El primero es el {{4}}."
        " Responde a este mensaje para agendarlos.",
        ["titular", "peludos", "preventivos", "primera fecha"],
    ),
    # Unidad 9c: las de la confirmacion. Textos decididos con el usuario el 2026-12-19,
    # provisionales hasta que TIMU los apruebe y Meta los revise. Los botones los pone el codigo al
    # registrarlas.
    (
        "confirmacion_visita",
        "Confirmar la visita a casa",
        "utility",
        "Hola {{1}}, TIMU visita a {{2}} el {{3}}, entre {{4}} y {{5}}, para {{6}}. Va {{7}}."
        " Indicaciones, {{8}}. Confírmala con los botones o en el portal.",
        ["titular", "peludo", "día", "desde", "hasta", "servicio", "quién va", "indicaciones"],
    ),
    (
        "confirmacion_clinica",
        "Confirmar la cita en la clínica",
        "utility",
        "Hola {{1}}, la cita de {{2}} ({{3}}) quedó para el {{4}} en la clínica de TIMU, {{5}}."
        " Indicaciones, {{6}}. Confírmala con los botones o en el portal.",
        ["titular", "peludo", "servicio", "fecha", "dirección", "indicaciones"],
    ),
    (
        "franja_cambiada",
        "Cambio en la hora de la visita",
        "utility",
        "Hola {{1}}, cambió la hora de la visita a {{2}} del {{3}}. Ahora llegamos entre {{4}} y"
        " {{5}}.",
        ["titular", "peludo", "día", "desde", "hasta"],
    ),
    (
        "seguimiento_post",
        "Seguimiento después del servicio",
        "utility",
        "Hola {{1}}, ¿cómo sigue {{2}} después de la atención? ¿Tienen alguna duda con la "
        "medicación o las recomendaciones? Cuéntanos aquí: {{3}}",
        ["titular", "mascota", "enlace"],
    ),
    (
        "respuesta_virtual",
        "Respuesta de la atención virtual",
        "utility",
        "Hola {{1}}, el médico de TIMU ya respondió tu consulta virtual. Mírala en el portal.",
        ["titular"],
    ),
    (
        # Unidad 8b-2: el aviso cuando el equipo cancela un servicio con fecha. Texto decidido con
        # el usuario el 2026-12-15, provisional hasta que TIMU lo apruebe y Meta lo revise.
        "servicio_cancelado",
        "Servicio cancelado",
        "utility",
        "Hola {{1}}, cancelamos la cita de {{2}} ({{3}}) del {{4}}. Si quieres agendarla de nuevo"
        " o tienes alguna duda, responde a este mensaje.",
        ["titular", "peludo", "servicio", "fecha"],
    ),
    (
        "activar_cuenta",
        "Activar la cuenta",
        "utility",
        "Hola {{1}}, activa tu cuenta del portal de TIMU en este enlace: {{2}}",
        ["nombre", "enlace"],
    ),
    (
        "recuperar_clave",
        "Recuperar la contraseña",
        "utility",
        "Hola {{1}}, para crear una contraseña nueva entra a: {{2}}",
        ["nombre", "enlace"],
    ),
    (
        "codigo_ingreso",
        "Código de ingreso",
        "authentication",
        # El texto fijo de Meta para la autenticacion (unidad 8d-3, IB-30).
        "Tu código de verificación es *{{1}}*. Por tu seguridad, no lo compartas.",
        ["codigo"],
    ),
]


def plantillas_whatsapp(c: Cliente) -> None:
    """Registra las que falten y las da por aprobadas; al aprobarse, se activan solas."""
    existentes = {p["nombre"] for p in c.get("/comunicaciones/plantillas")}
    for nombre, titulo, categoria, cuerpo, variables in PLANTILLAS_DEMO:
        if nombre in existentes:
            continue
        nueva = c.post(
            "/comunicaciones/plantillas",
            {
                "nombre": nombre,
                "titulo": titulo,
                "categoria": categoria,
                "cuerpo": cuerpo,
                "variables": variables,
            },
        )
        if nueva:
            c.http.patch(
                f"/comunicaciones/plantillas/{nueva['id']}/estado",
                json={"estado_aprobacion": "aprobada", "activa": True},
            )


CONVERSACION = ("Hola", "1", "Bogotá", "quiero hablar con un asesor")


def escribir_al_asistente(numero: str, mensajes: tuple[str, ...]) -> None:
    """Una persona escribe al WhatsApp de TIMU: cada mensaje recorre el camino de uno de Meta
    (`procesar_evento_whatsapp`), y el asistente crea al interesado y le contesta."""
    for n, texto in enumerate(mensajes):
        evento = {"from": numero, "id": f"wamid.demo.{numero}.{n}", "type": "text"}
        with sesion_worker() as db:
            comunicaciones.procesar_evento_whatsapp(
                db,
                {
                    "entry": [
                        {
                            "changes": [
                                {"value": {"messages": [{**evento, "text": {"body": texto}}]}}
                            ]
                        }
                    ]
                },
            )


def conversacion_de_prueba(c: Cliente) -> None:
    if c.get("/comercial/interesados", q=NUMERO_CONVERSACION[-7:])["total"]:
        return
    escribir_al_asistente(NUMERO_CONVERSACION, CONVERSACION)
    [interesado] = c.get("/comercial/interesados", q=NUMERO_CONVERSACION[-7:])["items"]
    # El bot no pregunta el nombre: lo anota quien la atiende.
    c.http.patch(f"/comercial/interesados/{interesado['id']}", json={"nombre": "Natalia Gómez"})


def proximo_habil(desde: date, dias: int) -> date:
    d = desde + timedelta(days=dias)
    while d.weekday() == 6:  # domingo sin franjas
        d += timedelta(days=1)
    return d


# Las visitas de la ruta de prueba: (familia, mascota, observaciones). Todas son consultas a
# domicilio: vacunar y desparasitar piden la autorizacion de la familia antes de programarse
# (unidad 7), y lo que espera no se rutea. Ana Ruiz,
# la primera familia, queda fuera: es la que se ve con cuotas vencidas en Familias y en Cartera
# (`corte_de_ana`).
# De Jorge va Kira (Colita Feliz): Rocky esta en Mi Amigo Fiel, con una consulta al mes, y al
# repetir datos_demo en el mismo mes se quedaria sin cupo.
VISITAS = [
    (1, 0, "Revisar oído izquierdo. Portería: anunciarse como TIMU."),
    (2, 0, "Control de peso"),
    (3, 1, "Vómito desde ayer; llevar suero"),
]
DIAS_DE_RUTA = 7
# El outbox se drena una vez por minuto y la optimizacion busca un par de segundos: se pregunta
# cada INTERVALO_PLANIFICACION segundos, hasta dos minutos, sin gastar el cupo de la API.
ESPERA_PLANIFICACION = 40
INTERVALO_PLANIFICACION = 3


def corte_de_ana(hoy: date) -> date:
    """Ana debe su primera cuota desde hace una semana: la respuesta 47 de TIMU la congela el dia 6
    y la cancela el 30, asi que tiene que deber entre esos dos. El contrato empieza ese dia, que
    es su corte (va hasta el 28). En un stack de varias semanas la mora la acaba cancelando, y la
    siguiente pasada le da un contrato nuevo."""
    return next(
        hoy - timedelta(days=d) for d in (7, 8, 9, 10, 11) if (hoy - timedelta(days=d)).day <= 28
    )


def afiliar(c: Cliente, familia: dict[str, Any], planes: list[str]) -> None:
    """La afiliacion asistida con su pago, que genera el contrato en PDF y abre el portal. Las demas
    familias tienen el contrato directo, porque empieza en el pasado para que haya cuotas."""
    inicio = c.post(
        "/afiliaciones/asistida",
        {
            "familia_id": familia["id"],
            "peludos": [
                {"mascota_id": m["id"], "plan_id": plan}
                for m, plan in zip(familia["mascotas"], planes, strict=True)
            ],
            "medio_aceptacion": "whatsapp",
        },
    )
    if inicio:
        c.post(
            f"/afiliaciones/{inicio['solicitud_id']}/pago-manual",
            {"medio": "transferencia", "comprobante": f"DEMO-{familia['documento']}"},
        )


def pagar_lo_vencido(c: Cliente, familia: dict[str, Any]) -> None:
    """Registra el pago de todo lo vencido, como lo haria cartera: la familia queda al dia."""
    resp = c.http.get(f"/cartera/familias/{familia['id']}/estado-cuenta")
    if resp.status_code != 200 or float(resp.json()["saldo_vencido"]) <= 0:
        return
    c.post(
        "/cartera/pagos",
        {
            "familia_id": familia["id"],
            "valor": resp.json()["saldo_vencido"],
            "medio": "transferencia",
            "referencia": f"DEMO-{familia['documento']}-{datetime.now(BOGOTA):%Y%m%d%H%M%S}",
        },
    )


def acceso_portal(c: Cliente, familia_id: str) -> None:
    """Deja entrar a la familia al portal con la clave de prueba."""
    familia = c.get(f"/familias/{familia_id}")
    with sin_sesion() as http:
        puede_entrar = http.post(
            "/auth/login", data={"username": familia["email"], "password": CLAVE_EQUIPO}
        ).is_success
    if puede_entrar:
        return
    if not familia.get("usuario_portal_id"):
        c.post(f"/familias/{familia['id']}/acceso-portal")
    # Sin WhatsApp ni correo configurados el enlace queda en el mensaje: se toma de ahi, de la
    # base, porque la traza de la API tapa los tokens de un solo uso.
    with sesion_worker() as db:
        contenido = db.scalar(
            select(Mensaje.contenido)
            .where(
                Mensaje.destino == familia["email"], Mensaje.contenido.contains("activar?token=")
            )
            .order_by(Mensaje.created_at.desc())
            .limit(1)
        )
    token = re.search(r"activar\?token=([\w-]+)", contenido or "")
    if token:
        # Fuera del cliente del administrador: activar la cuenta abre la sesion de la familia, y
        # sus cookies sustituirian las del administrador en las peticiones siguientes.
        with sin_sesion() as http:
            http.post(
                "/auth/restablecer", json={"token": token.group(1), "password": CLAVE_EQUIPO}
            ).raise_for_status()


def _inicio(cupo: dict[str, Any]) -> datetime:
    return datetime.fromisoformat(cupo["inicio"])


def ruta_de_prueba(c: Cliente, familias: list[dict[str, Any]], hoy: date) -> None:
    """La ruta que ve la medica de prueba al abrir Rutas y que recorren las pruebas del panel:
    varias visitas a domicilio en Bogota, planeadas con el optimizador. Va en el primer dia con
    cupo para todas, que no siempre es hoy: no se agenda en el pasado ni en domingo. Si ya hay
    una en la semana que empieza hoy, no hace nada."""
    usuarios = c.get("/auth/usuarios", limit=200)["items"]
    medica = next((u["id"] for u in usuarios if u["email"] == "medico@timu.co"), None)
    if medica is None:
        return
    dias = [hoy + timedelta(days=n) for n in range(DIAS_DE_RUTA)]
    if any(c.get("/rutas", fecha=d.isoformat(), responsable_id=medica) for d in dias):
        return

    def cupos(dia: date) -> list[dict[str, Any]]:
        libres = c.get(
            "/agenda/disponibilidad",
            fecha=dia.isoformat(),
            ciudad="Bogotá",
            tipo_codigo="consulta_domiciliaria",
        )
        return [x for x in libres if x["disponibles"] > 0]

    def por_rutear(dia: date) -> list[dict[str, Any]]:
        """Los domicilios del dia sin ruta que caben en la jornada."""
        pendientes = c.get("/rutas/por-rutear", fecha=dia.isoformat(), ciudad="Bogotá")
        return [
            s
            for s in pendientes
            if 7 <= datetime.fromisoformat(s["programado_para"]).astimezone(BOGOTA).hour < 19
        ]

    for dia in dias:
        # Una visita cada hora y media, para que la ruta quepa en la jornada de una persona.
        horas: list[datetime] = []
        for cupo in cupos(dia):
            if not horas or _inicio(cupo) >= horas[-1] + timedelta(minutes=90):
                horas.append(_inicio(cupo))
        if len(horas) >= len(VISITAS):
            break
    else:
        print("  ! sin cupo para la ruta de prueba en los próximos días")
        return

    # Si una pasada anterior agendo las visitas y no llego a planear, no se agendan otra vez.
    if len(por_rutear(dia)) < 2:
        for (i, m, obs), inicio in zip(VISITAS, horas, strict=False):
            familia = familias[i]
            c.post(
                "/servicios",
                {
                    "familia_id": familia["id"],
                    "mascota_id": familia["mascotas"][m]["id"],
                    "tipo_codigo": "consulta_domiciliaria",
                    "inicio": inicio.isoformat(),
                    "observaciones": obs,
                },
            )
    if not por_rutear(dia):
        print("  ! ningun servicio a domicilio quedo agendado: no hay ruta que planear")
        return
    plan = c.post(
        "/rutas/planificaciones",
        {"fecha": dia.isoformat(), "ciudad": "Bogotá", "responsables": [medica]},
    )
    # La optimizacion corre en el worker: se espera a que termine para que quien venga
    # despues (las pruebas del panel) encuentre la ruta ya creada.
    for _ in range(ESPERA_PLANIFICACION):
        if plan is None or plan["estado"] != "pendiente":
            break
        time.sleep(INTERVALO_PLANIFICACION)
        plan = c.get(f"/rutas/planificaciones/{plan['id']}")
    if plan is None or plan["estado"] != "lista":
        print(f"  ! la planificación no terminó: {plan and plan.get('error')}")


def portada(c: Cliente) -> None:
    """R3-PUB-04 Lo que dice la portada en local: los datos de TIMU, la red de aliadas y los
    beneficios adicionales de cada plan, tal como los dice hoy la web de TIMU (provisionales)."""
    actuales = c.get("/institucional")
    if any(actuales.get(campo) != valor for campo, valor in DATOS_TIMU.items()):
        c.put("/institucional", DATOS_TIMU)
    # Solo si no hay ninguna: desde que se editan y se eliminan en el panel, buscarlas por su nombre
    # duplicaria la que se renombro y devolveria la que se elimino.
    if not any(a["en_portada"] for a in c.get("/aliadas", incluir_inactivas=True)):
        for orden, aliada in enumerate(ALIADAS, start=1):
            c.post("/aliadas", {**aliada, "en_portada": True, "orden_portada": orden})
    for plan in c.get("/planes"):
        deseados = ADICIONALES.get(plan["codigo"])
        # Todos los campos, con lo que la API pone si falta: un detalle corregido tambien llega.
        campos = {
            "nombre": None,
            "cubre": None,
            "detalle": None,
            "carencia_dias": None,
            "tercero": False,
        }
        actuales = [tuple(a.get(k, d) for k, d in campos.items()) for a in plan["adicionales"]]
        if deseados and actuales != [
            tuple(a.get(k, d) for k, d in campos.items()) for a in deseados
        ]:
            c.put(f"/planes/{plan['id']}/adicionales", deseados)


def planes_de_timu(c: Cliente) -> dict[str, dict[str, Any]]:
    """Los tres planes de TIMU con sus beneficios y condiciones provisionales, por su codigo. Crea
    el que falta (desplegado, el seed no los crea), completa y activa el que este vacio, y deja
    como esten los demas y el que alguien apago."""
    print("Planes y beneficios")
    existentes = {p["codigo"]: p for p in c.get("/planes", incluir_inactivos=True)}
    for codigo, nombre, color, ciudades, por_peludos, largos in PLANES_TIMU:
        deseados = beneficios_de(codigo)
        plan = existentes.get(codigo)
        if plan is None:
            plan = c.post(
                "/planes",
                {
                    "codigo": codigo,
                    "nombre": nombre,
                    "color": color,
                    "especies": ["canino", "felino"],
                    "ciudades": ciudades,
                    "tarifas": {"por_peludos": por_peludos, **largos},
                    "beneficios": deseados,
                    **CONDICIONES,
                },
            )
            existentes[codigo] = plan
            continue
        if not plan["activo"] and plan["beneficios"]:
            continue
        if {_clave_beneficio(b) for b in plan["beneficios"]} != {
            _clave_beneficio(b) for b in deseados
        }:
            c.put(f"/planes/{plan['id']}/beneficios", deseados)
        if set(plan["ciudades"]) != set(ciudades):
            c.put(f"/planes/{plan['id']}/ciudades", ciudades)
        condiciones = {**CONDICIONES, "activo": True}
        if any(plan[campo] != valor for campo, valor in condiciones.items()):
            c.patch(f"/planes/{plan['id']}", condiciones)
    return existentes


def main() -> None:
    comprobar_ambiente(settings, "datos_demo")
    print("Equipo de prueba")
    c = equipo()
    hoy = datetime.now(BOGOTA).date()

    planes = planes_de_timu(c)

    print("Franjas de agenda")
    existentes = {(f["ciudad"], f["dia_semana"], f["modalidad"]) for f in c.get("/agenda/franjas")}
    # Donde se afilia una familia se la visita (respuestas 53 y 63), salvo en Girardota y Barbosa,
    # sin personal a domicilio. En la clinica, solo Medellin: la unica sede de TIMU es la de
    # Laureles (DEU-14), y a ella van las familias de los diez municipios del valle.
    modalidades = {
        municipio: EN_CASA for municipio in MUNICIPIOS if municipio not in SIN_DOMICILIO
    } | {"Medellín": (*EN_CASA, "clinico")}
    for ciudad, de_la_ciudad in modalidades.items():
        for modalidad in de_la_ciudad:
            for dia_semana in range(6):
                if (ciudad, dia_semana, modalidad) not in existentes:
                    c.post(
                        "/agenda/franjas",
                        {
                            "ciudad": ciudad,
                            "modalidad": modalidad,
                            "dia_semana": dia_semana,
                            "hora_inicio": "08:00",
                            "hora_fin": "17:00",
                            "capacidad": 2,
                        },
                    )

    print("Familias y contratos")
    familias: list[dict[str, Any]] = []
    for i, datos in enumerate(FAMILIAS):
        encontrada = c.get("/familias", q=datos["documento"])["items"]
        if encontrada:
            familia = encontrada[0]
        else:
            cuerpo = {k: v for k, v in datos.items() if k not in ("plan", "por_comercial")}
            familia = c.post("/familias", cuerpo)
        familias.append(familia)
        if datos["plan"]:
            estado = c.http.get(f"/cartera/familias/{familia['id']}/estado-cuenta")
            # Un stack de varias semanas deja que la mora cancele a una familia de prueba (a los
            # 30 dias sin pago, respuesta 47 de TIMU): se le da un contrato nuevo.
            if estado.status_code == 404 or estado.json()["estado"] == "cancelada":
                inicio = (corte_de_ana(hoy) if i == 0 else hoy - timedelta(days=75)).isoformat()
                # Cada peludo con su plan; la familia de dos perros los tiene en planes
                # distintos, para ver la tarifa de grupo con planes mezclados.
                elegidos = [planes[datos["plan"]]["id"]] * len(familia["mascotas"])
                if len(elegidos) == 2 and datos["plan"] == "mi_amigo_fiel":
                    elegidos[1] = planes["colita_feliz"]["id"]
                if datos.get("por_comercial"):
                    afiliar(c, familia, elegidos)
                    continue
                c.post(
                    "/cartera/contratos",
                    {
                        "familia_id": familia["id"],
                        "peludos": [
                            {"mascota_id": m["id"], "plan_id": plan_id}
                            for m, plan_id in zip(familia["mascotas"], elegidos, strict=True)
                        ],
                        "fecha_inicio": inicio,
                    },
                )
    # El beat emite a las 5:00 las cuotas que van venciendo: con contratos que empezaron hace
    # semanas, se emiten de una vez (como en operacion_demo), y las familias que no son Ana pagan
    # lo vencido en cada pasada, como lo haria cartera. Si no, la revision de mora de la manana
    # las congelaria, y a los 30 dias las cancelaria con sus visitas de la ruta.
    tareas_cartera.generar_cuotas()
    for familia in familias[1:]:
        pagar_lo_vencido(c, familia)

    print("Ubicaciones (sin Google Maps no se geocodifica: se fijan a mano)")
    for familia, (lat, lng) in zip(familias, UBICACIONES, strict=False):
        if familia.get("latitud") is None and familia["ciudad"] == "Bogotá":
            resp = c.http.patch(
                f"/familias/{familia['id']}", json={"latitud": lat, "longitud": lng}
            )
            if resp.is_success:
                familia.update(resp.json())

    print("Servicios")
    if c.get("/servicios", limit=1)["total"] == 0:
        agenda = [
            (0, "consulta_domiciliaria", "Revisar oído izquierdo"),
            (0, "vacunacion", None),
            (1, "consulta_domiciliaria", "Control de peso"),
            (1, "desparasitacion", None),
            (2, "control_post", "Retiro de puntos"),
            (3, "consulta_domiciliaria", None),
        ]
        for i, (dias, tipo, obs) in enumerate(agenda):
            familia = familias[i % 4]
            dia = proximo_habil(hoy, dias)
            cupos = c.get(
                "/agenda/disponibilidad", fecha=dia.isoformat(), ciudad="Bogotá", tipo_codigo=tipo
            )
            libres = [x for x in cupos if x["disponibles"] > 0]
            if not libres:
                continue
            mascota = (familia.get("mascotas") or [{}])[0].get("id")
            c.post(
                "/servicios",
                {
                    "familia_id": familia["id"],
                    "mascota_id": mascota,
                    "tipo_codigo": tipo,
                    "inicio": libres[min(i, len(libres) - 1)]["inicio"],
                    "observaciones": obs,
                },
            )

    print("Tareas")
    if c.get("/tareas", limit=1)["total"] == 0:
        tareas = [
            ("Confirmar dirección de la visita", "operaciones", "alta", 0),
            ("Llamar por cuota vencida", "cartera", "alta", -2),
            ("Enviar cotización del plan familiar", "comercial", "media", 3),
            ("Revisar resultado de laboratorio", "medico", "media", 1),
        ]
        for i, (titulo, area, prioridad, dias) in enumerate(tareas):
            c.post(
                "/tareas",
                {
                    "titulo": titulo,
                    "area": area,
                    "prioridad": prioridad,
                    "vence_en_dias": max(dias, 0),
                    "familia_id": familias[i % len(familias)]["id"],
                },
            )

    print("Preventivos")
    for familia in familias:
        for mascota in familia.get("mascotas") or []:
            if c.get("/preventivos", mascota_id=mascota["id"], limit=1)["total"] == 0:
                c.post(f"/preventivos/mascotas/{mascota['id']}/calendario", permitir=(422,))

    print("Clínica")
    medico = Cliente("medico@timu.co", CLAVE_EQUIPO)

    # Por su nombre, que es lo que no se repite: el codigo lo saca la API.
    sembradas = {p["nombre"] for p in medico.get("/clinica/plantillas", incluir_inactivas=True)}
    for plantilla in PLANTILLAS_CONSULTA:
        if plantilla["nombre"] not in sembradas:
            medico.post("/clinica/plantillas", plantilla)

    # Una vacuna aplicada a la mascota de Laura Gómez (Nala), para que la verificación pública
    # del carnet (e2e-stack/responsive.spec.ts) se mida con sus tablas. Ningún otro recorrido
    # mira sus preventivos.
    nala = familias[2]["mascotas"][0]
    if c.get("/preventivos", mascota_id=nala["id"], estado="aplicado", limit=1)["total"] == 0:
        vacunas = [
            e
            for e in c.get("/preventivos", mascota_id=nala["id"], estado="programado", limit=50)[
                "items"
            ]
            if e["tipo"] == "vacuna"
        ]
        if vacunas:
            vacuna = vacunas[0]
            if vacuna["requiere_autorizacion"] and not vacuna["autorizado"]:
                c.post(f"/preventivos/{vacuna['id']}/autorizacion", {"medio": "telefono"})
            medico.post(
                f"/preventivos/{vacuna['id']}/aplicacion",
                {
                    "fecha": (hoy - timedelta(days=10)).isoformat(),
                    "producto": "Nobivac Rabia",
                    "lote": "NR2611",
                },
            )
    luna = familias[0]["mascotas"][0]
    if not medico.get(f"/clinica/mascotas/{luna['id']}/historia"):
        entrada = medico.post(
            "/clinica/historias",
            {
                "mascota_id": luna["id"],
                "tipo": "domiciliaria",
                "fecha": (hoy - timedelta(days=20)).isoformat(),
                "motivo": "Se rasca el oído izquierdo desde hace una semana",
                "anamnesis": "Sin cambios en la alimentación. Baño hace 10 días.",
                "examen_fisico": "Conducto auditivo izquierdo eritematoso, cerumen oscuro.",
                "diagnostico": "Otitis externa izquierda",
                "tratamiento": "Limpieza ótica y gotas cada 12 horas por 7 días.",
            },
        )
        if entrada:
            medico.post(f"/clinica/historias/{entrada['id']}/firma")
        medico.post(
            "/clinica/historias",
            {
                "mascota_id": luna["id"],
                "tipo": "domiciliaria",
                "motivo": "Control de otitis",
                "examen_fisico": "Conducto sin eritema.",
            },
        )
    respuestas = {r["codigo"] for r in c.get("/clinica/respuestas-virtuales")}
    if "control_alimentacion" not in respuestas:
        c.post(
            "/clinica/respuestas-virtuales",
            {
                "codigo": "control_alimentacion",
                "titulo": "Cambio de alimento",
                "cuerpo": (
                    "Para {{1}} recomendamos hacer el cambio de alimento en 7 días, mezclando "
                    "cada día un poco más del nuevo. Si hay vómito o diarrea, escríbenos."
                ),
                "variables": ["mascota"],
            },
        )
        c.post("/clinica/respuestas-virtuales/control_alimentacion/aprobacion")
    if not c.get("/clinica/virtual/cola"):
        c.post(
            "/clinica/virtual",
            {
                "mascota_id": familias[1]["mascotas"][0]["id"],
                "motivo": "Queremos cambiarle el concentrado, ¿cómo lo hacemos?",
                "prioridad": "baja",
            },
        )

    print("Ruta de la médica")
    ruta_de_prueba(c, familias, hoy)

    print("Comercial")
    if c.get("/comercial/interesados", limit=1)["total"] == 0:
        for nombre, telefono, origen in INTERESADOS:
            if origen == "whatsapp":
                escribir_al_asistente(f"57{telefono}", ESCRIBE_PAULA)
                [creada] = c.get("/comercial/interesados", q=telefono)["items"]
                c.http.patch(f"/comercial/interesados/{creada['id']}", json={"nombre": nombre})
                continue
            c.post(
                "/comercial/interesados",
                {"nombre": nombre, "telefono": telefono, "ciudad": "Bogotá", "origen": origen},
            )
        for i, interesado in enumerate(c.get("/comercial/interesados", limit=10)["items"]):
            etapa = ("contactado", "cotizado", "en_afiliacion")[i % 3]
            c.http.patch(f"/comercial/interesados/{interesado['id']}", json={"etapa": etapa})

    print("Plantillas de WhatsApp (provisionales)")
    plantillas_whatsapp(c)

    print("Conversación de WhatsApp")
    conversacion_de_prueba(c)

    print("Campañas")
    plantillas = {p["nombre"]: p for p in c.get("/comunicaciones/plantillas")}
    if "recordatorio_renovacion" not in plantillas:
        nueva = c.post(
            "/comunicaciones/plantillas",
            {
                "nombre": "recordatorio_renovacion",
                "categoria": "utility",
                "cuerpo": "Hola {{1}}, tu {{2}} se renueva pronto. Gracias por confiar en TIMU.",
                "variables": ["1", "2"],
            },
        )
        if nueva:
            c.http.patch(
                f"/comunicaciones/plantillas/{nueva['id']}/estado",
                json={"estado_aprobacion": "aprobada", "activa": True},
            )
    if not c.get("/campanas"):
        c.post(
            "/campanas",
            {
                "nombre": "Renovaciones del mes",
                "plantilla": "recordatorio_renovacion",
                "variables": ["titular_nombre", "plan"],
                "segmento": {"estados": ["activa"], "renovacion_en_dias": 400},
            },
        )

    print("Clinicas aliadas")
    if not c.get("/aliadas"):
        clinica = c.post(
            "/aliadas",
            {
                "nombre": "Clínica Veterinaria del Norte",
                "nit": "900123456",
                "ciudad": "Bogotá",
                "direccion": "Calle 127 # 15-30",
                "telefonos": [{"numero": "6017654321"}],
                "servicios": "Rayos X, ecografía, hospitalización y cirugía",
            },
        )
        if clinica:
            c.post(
                f"/aliadas/{clinica['id']}/convenios",
                {
                    "beneficio": "Radiografía",
                    "cobertura_pct": 80,
                    "tarifa": "120000",
                    "tope_cubierto": "200000",
                    "vigente_desde": (hoy - timedelta(days=30)).isoformat(),
                },
            )
            c.post(
                "/auth/usuarios",
                {
                    "email": "aliada@timu.co",
                    "nombre": "Recepción Clínica del Norte",
                    "rol": "aliada",
                    "password": CLAVE_EQUIPO,
                    "clinica_aliada_id": clinica["id"],
                },
            )
    clinicas = c.get("/aliadas")
    if clinicas and not c.get("/aliadas/remisiones"):
        c.post(
            "/aliadas/remisiones",
            {
                "clinica_id": clinicas[0]["id"],
                "mascota_id": familias[3]["mascotas"][0]["id"],
                "tipo_codigo": "atencion_aliada",
                "motivo": "Radiografía de cadera por cojera",
            },
        )

    # Tres familias en el portal: Ana, con el plan en pausa por cuotas vencidas, Jorge, al dia
    # (DEU-14), y Beatriz, recien afiliada y con su contrato en PDF. A Jorge se le paga lo vencido
    # en cada pasada, para que siga al dia aunque el stack lleve semanas arriba.
    print("Portada pública")
    portada(c)

    print("Portal de Ana Ruiz, de Jorge Ramírez y de Beatriz Osorio")
    pagar_lo_vencido(c, familias[3])
    for familia in (familias[0], familias[3], familias[5]):
        acceso_portal(c, familia["id"])

    clave_admin = "ADMIN_PASSWORD_INICIAL" if settings.es_desplegado else clave_inicial(settings)
    print(f"Listo. Ingresa a {settings.FRONTEND_URL} con admin@timu.co / {clave_admin}")
    print(f"Equipo de prueba (clave {CLAVE_EQUIPO}): " + ", ".join(e for e, *_ in EQUIPO))
    print(
        "Clínica aliada: aliada@timu.co · Portal: ana@example.com (en pausa), jorge@example.com "
        f"(al día) y beatriz@example.com (con su contrato en PDF), clave {CLAVE_EQUIPO}"
    )


if __name__ == "__main__":
    main()
