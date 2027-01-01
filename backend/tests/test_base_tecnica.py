"""Pruebas de la base tecnica transversal (Seccion 11, 6.16)."""

from pathlib import Path

import pytest
from fastapi import APIRouter
from httpx import AsyncClient
from pydantic import ValidationError

from app.core.config import ConfiguracionInvalida, Settings
from app.main import app
from tests.conftest import PASSWORD

# --- Formato de errores e identificador de peticion --------------------------------------

_router_prueba = APIRouter()


@_router_prueba.get("/__explota")
async def _explota() -> None:
    raise RuntimeError("fallo inesperado")


app.include_router(_router_prueba)


async def test_toda_respuesta_lleva_request_id(client: AsyncClient):
    resp = await client.get("/health/live")
    assert len(resp.headers["X-Request-ID"]) == 32


async def test_request_id_entrante_se_propaga(client: AsyncClient):
    resp = await client.get("/api/v1/familias", headers={"X-Request-ID": "traza-externa-123"})
    assert resp.headers["X-Request-ID"] == "traza-externa-123"
    assert resp.json()["request_id"] == "traza-externa-123"


async def test_request_id_entrante_invalido_se_reemplaza(client: AsyncClient):
    resp = await client.get("/health/live", headers={"X-Request-ID": "<script>"})
    assert resp.headers["X-Request-ID"] != "<script>"


async def test_error_de_validacion_detalla_campos(client: AsyncClient, headers):
    resp = await client.post(
        "/api/v1/familias", json={"barrio": "Centro", "titular_nombre": "A"}, headers=headers
    )
    assert resp.status_code == 422
    cuerpo = resp.json()
    assert cuerpo["codigo"] == "validacion"
    campos = {e["campo"] for e in cuerpo["errores"]}
    assert {"body.titular_nombre", "body.documento", "body.telefono"} <= campos


async def test_error_no_controlado_no_filtra_detalles(client: AsyncClient):
    resp = await client.get("/__explota")
    assert resp.status_code == 500
    assert resp.json()["codigo"] == "error_interno"
    assert "fallo inesperado" not in resp.text
    assert resp.json()["request_id"] == resp.headers["X-Request-ID"]


# --- Seccion 11 Configuracion por ambiente --------------------------------------------------------

PRODUCCION_VALIDA = {
    "ENVIRONMENT": "production",
    "DEBUG": False,
    "SECRET_KEY": "x" * 40,
    "POSTGRES_PASSWORD": "clave-real",
    "APP_DB_PASSWORD": "otra-clave-real",
    "REDIS_URL": "redis://redis:6379/0",
    "BACKEND_CORS_ORIGINS": ["https://panel.timu.co"],
    "WHATSAPP_API_KEY_ATENCION": "clave-360",
    "WHATSAPP_WEBHOOK_SECRETO": "w" * 40,
    "WHATSAPP_WEBHOOK_URL": "https://api.timu.co/api/v1/webhooks/whatsapp",
    "WOMPI_PUBLIC_KEY": "p",
    "WOMPI_PRIVATE_KEY": "k",
    "WOMPI_EVENTS_SECRET": "s",
    "WOMPI_INTEGRITY_SECRET": "i",
    "GOOGLE_MAPS_API_KEY": "g",
    "COOKIE_SECURE": True,
    "STORAGE_ENDPOINT_URL": None,
    "STORAGE_BUCKET": "timu",
    "STORAGE_ACCESS_KEY": "k",
    "STORAGE_SECRET_KEY": "s",
    # Unidad 8d-3: sin correo, los enlaces del portal y los reportes quedaban «Enviado» sin salir.
    "SMTP_HOST": "smtp.gmail.com",
    "SMTP_USER": "notificaciones@timu.com.co",
    "SMTP_PASSWORD": "clave-de-aplicacion",
    "SMTP_FROM": "TIMU <notificaciones@timu.com.co>",
}


def test_produccion_completa_arranca():
    assert Settings(_env_file=None, **PRODUCCION_VALIDA).es_desplegado


def test_produccion_sin_ningun_numero_de_whatsapp_no_arranca():
    """Basta con uno de los dos numeros de TIMU (respuesta 54); sin ninguno no sale nada."""
    sin_numeros = {**PRODUCCION_VALIDA, "WHATSAPP_API_KEY_ATENCION": ""}
    with pytest.raises(ConfiguracionInvalida, match="WHATSAPP_API_KEY_ATENCION"):
        Settings(_env_file=None, **sin_numeros)
    assert Settings(_env_file=None, **{**sin_numeros, "WHATSAPP_API_KEY_COMERCIAL": "c"})


@pytest.mark.obligacion("9-03")
def test_produccion_sin_correo_no_arranca():
    """Unidad 8d-3 (IB-38): sin servidor de correo, el enlace de activar o recuperar la cuenta, el
    de la afiliacion y los reportes programados no salen. Staging no lo exige: alli el correo no
    sale con la cuenta de TIMU (decidido con el usuario el 2026-12-16)."""
    with pytest.raises(ConfiguracionInvalida, match="SMTP_HOST"):
        Settings(_env_file=None, **{**PRODUCCION_VALIDA, "SMTP_HOST": ""})
    staging = {**PRODUCCION_VALIDA, "ENVIRONMENT": "staging", "SMTP_HOST": ""}
    assert Settings(_env_file=None, **staging).es_desplegado


@pytest.mark.obligacion("9-03")
def test_produccion_admite_la_retransmision_sin_usuario_ni_clave():
    """La retransmision SMTP de Google autentica por la IP del servidor: sin usuario ni clave."""
    retransmision = {**PRODUCCION_VALIDA, "SMTP_USER": "", "SMTP_PASSWORD": ""}
    assert Settings(_env_file=None, **retransmision).es_desplegado


def test_produccion_sin_variable_obligatoria_no_arranca():
    with pytest.raises(ConfiguracionInvalida, match="WOMPI_EVENTS_SECRET"):
        Settings(_env_file=None, **{**PRODUCCION_VALIDA, "WOMPI_EVENTS_SECRET": ""})


@pytest.mark.obligacion("4-02")
@pytest.mark.parametrize(
    "cambio",
    [
        {"SECRET_KEY": "cambiar-en-produccion"},
        {"SECRET_KEY": "corta"},
        {"DEBUG": True},
        {"BACKEND_CORS_ORIGINS": ["*"]},
        {"POSTGRES_PASSWORD": "timu"},
        {"APP_DB_PASSWORD": "timu_app"},
        {"COOKIE_SECURE": False},
        {"STORAGE_ACCESS_KEY": "timu-local"},
        {"STORAGE_SECRET_KEY": "timu-local-secreto"},
        {"STORAGE_PUBLIC_ENDPOINT_URL": "http://localhost:9000"},
        # El webhook de WhatsApp se valida con esta cabecera: corta, se adivina.
        {"WHATSAPP_WEBHOOK_SECRETO": "corto"},
        {"WHATSAPP_WEBHOOK_URL": "http://api.timu.co/api/v1/webhooks/whatsapp"},
        {"SECRET_KEY": "cambiar-en-produccion-solo-para-desarrollo-local"},
        # El remitente de desarrollo es de un dominio que no es el de TIMU (timu.co).
        {"SMTP_FROM": "TIMU <no-responder@timu.co>"},
        # Usuario y clave van juntos, o ninguno (la retransmision).
        {"SMTP_PASSWORD": ""},
        {"SMTP_USER": ""},
    ],
)
def test_produccion_con_valores_inseguros_no_arranca(cambio):
    with pytest.raises(ConfiguracionInvalida):
        Settings(_env_file=None, **{**PRODUCCION_VALIDA, **cambio})


def test_la_aplicacion_puede_pasar_por_un_pool_y_las_migraciones_no():
    """APP_DB_HOST vacio (como en .env.example) es "directo a POSTGRES_*", no un host vacio."""
    directo = Settings(_env_file=None, APP_DB_HOST="", APP_DB_PORT="")
    assert "@localhost:5432/" in directo.DATABASE_URL
    pool = Settings(_env_file=None, APP_DB_HOST="pgbouncer", APP_DB_PORT="6432")
    assert "timu_app" in pool.DATABASE_URL and "@pgbouncer:6432/" in pool.DATABASE_URL
    assert "@localhost:5432/" in pool.DATABASE_URL_PROPIETARIO


def test_cookie_domain_vacio_es_la_cookie_del_host():
    """COOKIE_DOMAIN vacio (como en .env.example) no manda un `Domain=` vacio en la cookie."""
    assert Settings(_env_file=None, COOKIE_DOMAIN="").COOKIE_DOMAIN is None
    assert Settings(_env_file=None, COOKIE_DOMAIN="timu.com.co").COOKIE_DOMAIN == "timu.com.co"


def test_cada_ajuste_de_la_configuracion_esta_en_el_env_de_ejemplo():
    """Todo lo que la aplicacion lee de su entorno se ve en .env.example, con su valor de
    desarrollo: es la base del compose y la lista de lo que se puede ajustar. Fuera, las
    `*_OVERRIDE`, que solo sustituyen una URL calculada en casos puntuales."""
    ejemplo = Path(__file__).resolve().parents[1] / ".env.example"
    claves = {
        linea.split("=", 1)[0].strip()
        for linea in ejemplo.read_text().splitlines()
        if "=" in linea and not linea.lstrip().startswith("#")
    }
    faltan = sorted(
        c for c in Settings.model_fields if not c.endswith("_OVERRIDE") and c not in claves
    )
    assert faltan == [], f"Anade a backend/.env.example: {faltan}"
    # Y se lee sin errores.
    assert Settings(_env_file=ejemplo).MAPS_TOPE_DIARIO == 2000


def test_una_pasarela_sin_implementar_no_arranca():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, PAYMENTS_PROVIDER="payu")


def test_local_no_exige_secretos():
    assert not Settings(_env_file=None, ENVIRONMENT="local").es_desplegado


def test_el_seed_no_crea_el_admin_con_la_clave_de_desarrollo_fuera_de_local():
    from scripts import seed

    assert seed.clave_inicial(Settings(_env_file=None)) == seed.ADMIN_PASSWORD
    with pytest.raises(SystemExit, match="ADMIN_PASSWORD_INICIAL"):
        seed.clave_inicial(Settings(_env_file=None, **PRODUCCION_VALIDA))
    with pytest.raises(SystemExit):
        seed.clave_inicial(
            Settings(_env_file=None, **PRODUCCION_VALIDA, ADMIN_PASSWORD_INICIAL="corta")
        )
    propia = Settings(_env_file=None, **PRODUCCION_VALIDA, ADMIN_PASSWORD_INICIAL="x" * 16)
    assert seed.clave_inicial(propia) == "x" * 16


def test_los_datos_de_demostracion_se_siembran_en_local_y_staging_pero_no_en_produccion():
    from scripts import datos_demo

    staging = {**PRODUCCION_VALIDA, "ENVIRONMENT": "staging"}
    datos_demo.comprobar_ambiente(Settings(_env_file=None, ENVIRONMENT="local"), "datos_demo")
    datos_demo.comprobar_ambiente(Settings(_env_file=None, **staging), "datos_demo")
    for ambiente in (PRODUCCION_VALIDA, {"ENVIRONMENT": "test"}):
        with pytest.raises(SystemExit, match="solo corre en local o en staging"):
            datos_demo.comprobar_ambiente(Settings(_env_file=None, **ambiente), "datos_demo")


class _PlanesDeLaApi:
    """`/planes` en memoria, para ver que pide `datos_demo` segun lo que ya haya."""

    def __init__(self, *planes: dict):
        self.planes = [{"id": p["codigo"], "activo": True, "beneficios": [], **p} for p in planes]
        self.pedido: list[tuple[str, str]] = []
        self.cuerpos: list = []

    def get(self, ruta, incluir_inactivos=False):
        return [p for p in self.planes if incluir_inactivos or p["activo"]]

    def post(self, ruta, cuerpo):
        self.pedido.append(("post", cuerpo["codigo"]))
        self.planes.append({"id": cuerpo["codigo"], "activo": True, **cuerpo})
        return self.planes[-1]

    def put(self, ruta, cuerpo):
        self.pedido.append(("put", ruta))
        self.cuerpos.append(cuerpo)

    def patch(self, ruta, cuerpo):
        self.pedido.append(("patch", ruta))
        self.cuerpos.append(cuerpo)


def test_datos_demo_solo_crea_los_planes_de_timu_que_faltan():
    """Desplegado no hay ninguno y nacen con sus beneficios. Uno de Administracion no se toca, ni
    uno de TIMU que alguien apago: antes, a un plan suyo le ponia los beneficios de prueba."""
    from scripts import datos_demo

    apagado = {"codigo": "mi_amigo_fiel", "activo": False, "beneficios": [{}]}
    c = _PlanesDeLaApi({"codigo": "familiar"}, apagado)
    planes = datos_demo.planes_de_timu(c)
    assert c.pedido == [("post", "colita_feliz"), ("post", "amigos_por_siempre")]
    assert planes["colita_feliz"]["beneficios"] == datos_demo.beneficios_de("colita_feliz")
    # Repetido no pide nada.
    c.pedido.clear()
    datos_demo.planes_de_timu(c)
    assert c.pedido == []


def test_datos_demo_completa_y_activa_un_plan_de_timu_vacio():
    """Uno activo y vacio lo apaga la migracion 0111: sin esto, la siembra seguia sin el."""
    from scripts import datos_demo

    c = _PlanesDeLaApi(
        {
            "codigo": "colita_feliz",
            "activo": False,
            "ciudades": datos_demo.MUNICIPIOS,
            **datos_demo.CONDICIONES,
        },
        {"codigo": "mi_amigo_fiel", "activo": False, "beneficios": [{}]},
        {"codigo": "amigos_por_siempre", "activo": False, "beneficios": [{}]},
    )
    datos_demo.planes_de_timu(c)
    assert c.pedido == [
        ("put", "/planes/colita_feliz/beneficios"),
        ("patch", "/planes/colita_feliz"),
    ]
    assert c.cuerpos[-1] == {**datos_demo.CONDICIONES, "activo": True}


def test_datos_demo_quita_la_carencia_que_se_negaba():
    """Los planes ya sembrados decian «Sin periodo de carencia.» encima de beneficios que si la
    tienen. TIMU aun no la ha dicho (pregunta 12)."""
    from scripts import datos_demo

    codigos = ("colita_feliz", "mi_amigo_fiel", "amigos_por_siempre")
    c = _PlanesDeLaApi(
        *(
            {
                **datos_demo.CONDICIONES,
                "codigo": codigo,
                "beneficios": datos_demo.beneficios_de(codigo),
                "ciudades": ciudades,
                "carencia": "Sin periodo de carencia.",
            }
            for codigo, _, _, ciudades, _, _ in datos_demo.PLANES_TIMU
        )
    )
    datos_demo.planes_de_timu(c)
    assert c.pedido == [("patch", f"/planes/{codigo}") for codigo in codigos]
    assert {cuerpo["carencia"] for cuerpo in c.cuerpos} == {None}


def test_datos_demo_vende_en_los_once_municipios_un_plan_ya_creado():
    """En staging los tres ya existian y solo se vendian en Bogota y Medellin (respuesta 53)."""
    from scripts import datos_demo

    c = _PlanesDeLaApi(
        {
            **datos_demo.CONDICIONES,
            "codigo": "colita_feliz",
            "activo": True,
            "beneficios": datos_demo.beneficios_de("colita_feliz"),
            "ciudades": ["Bogotá", "Medellín"],
        },
        {"codigo": "mi_amigo_fiel", "activo": False, "beneficios": [{}]},
        {"codigo": "amigos_por_siempre", "activo": False, "beneficios": [{}]},
    )
    datos_demo.planes_de_timu(c)
    assert c.pedido == [("put", "/planes/colita_feliz/ciudades")]
    assert c.cuerpos[-1] == datos_demo.MUNICIPIOS and len(datos_demo.MUNICIPIOS) == 11


def test_los_scripts_de_demostracion_esperan_al_limite_de_la_api(monkeypatch):
    # Ingreso y restablecimiento comparten 10 por minuto: sobre una base vacia, datos_demo pasa de
    # 10 en el mismo minuto (el CI paso por caer en el minuto siguiente). Toda peticion a la API
    # sale por un cliente que espera a Retry-After, nunca por httpx.post suelto.
    import httpx

    from scripts import datos_demo

    for script in ("datos_demo", "operacion_demo", "vaciar_staging"):
        codigo = (Path(datos_demo.__file__).parent / f"{script}.py").read_text()
        for suelto in ("httpx.post(", "httpx.get(", "httpx.put(", "httpx.patch("):
            assert suelto not in codigo, (script, suelto)

    respuestas = [httpx.Response(429, headers={"Retry-After": "1"}), httpx.Response(200)]
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", lambda _, __: respuestas.pop(0))
    esperas: list[float] = []
    monkeypatch.setattr(datos_demo.time, "sleep", esperas.append)
    with datos_demo.sin_sesion() as http:
        assert http.post("/auth/restablecer", json={}).status_code == 200
    assert esperas == [1.5]


def test_vaciar_staging_solo_corre_en_staging_y_con_la_confirmacion_escrita():
    from scripts import vaciar_staging

    staging = Settings(_env_file=None, **{**PRODUCCION_VALIDA, "ENVIRONMENT": "staging"})
    vaciar_staging.comprobar(staging, "staging")
    for confirmar in (None, "si", "production"):
        with pytest.raises(SystemExit, match="--confirmar staging"):
            vaciar_staging.comprobar(staging, confirmar)
    for ambiente in (PRODUCCION_VALIDA, {"ENVIRONMENT": "local"}):
        with pytest.raises(SystemExit, match="solo corre en staging"):
            vaciar_staging.comprobar(Settings(_env_file=None, **ambiente), "staging")


# --- Seccion 11 Endurecimiento HTTP ---------------------------------------------------------------


async def test_encabezados_de_seguridad(client: AsyncClient):
    resp = await client.get("/health/live")
    assert resp.headers["X-Content-Type-Options"] == "nosniff"
    assert resp.headers["X-Frame-Options"] == "DENY"
    assert "default-src 'none'" in resp.headers["Content-Security-Policy"]


async def test_documentacion_no_bloquea_scripts(client: AsyncClient):
    resp = await client.get("/docs")
    assert "Content-Security-Policy" not in resp.headers


async def test_carga_por_encima_del_tope_responde_413(client: AsyncClient, headers):
    grande = b"x" * (11 * 1024 * 1024)
    resp = await client.post(
        "/api/v1/familias",
        content=grande,
        headers={**headers, "Content-Type": "application/json"},
    )
    assert resp.status_code == 413
    assert resp.json()["codigo"] == "carga_demasiado_grande"


async def test_login_limitado_por_ip(client: AsyncClient, admin, monkeypatch):
    # Reloj fijo: la ventana es de un minuto y la prueba no debe depender de no cruzarlo.
    from app.core import rate_limit

    monkeypatch.setattr(rate_limit.time, "time", lambda: 1_790_000_010.0)
    datos = {"username": admin.email, "password": "incorrecta"}
    for _ in range(10):
        assert (await client.post("/api/v1/auth/login", data=datos)).status_code == 401
    resp = await client.post("/api/v1/auth/login", data={**datos, "password": PASSWORD})
    assert resp.status_code == 429
    assert resp.json()["codigo"] == "demasiadas_peticiones"
    assert int(resp.headers["Retry-After"]) > 0


async def test_cors_solo_para_origenes_permitidos(client: AsyncClient):
    permitido = await client.options(
        "/api/v1/familias",
        headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"},
    )
    assert permitido.headers["access-control-allow-origin"] == "http://localhost:5173"
    ajeno = await client.options(
        "/api/v1/familias",
        headers={"Origin": "https://malicioso.com", "Access-Control-Request-Method": "GET"},
    )
    assert "access-control-allow-origin" not in ajeno.headers


# --- 6.16 Contrato de listados ---------------------------------------------------------------


async def _crear_familias(client: AsyncClient, headers, nombres: list[str]) -> None:
    for i, nombre in enumerate(nombres):
        resp = await client.post(
            "/api/v1/familias",
            json={
                "barrio": "Centro",
                "titular_nombre": nombre,
                "documento": f"10{i}00",
                "telefono": "3001112233",
                "ciudad": "Cali",
            },
            headers=headers,
        )
        assert resp.status_code == 201


async def test_listado_ordena_y_pagina(client: AsyncClient, headers):
    await _crear_familias(client, headers, ["Carla", "Andres", "Beatriz"])
    resp = await client.get(
        "/api/v1/familias",
        params={"orden": "titular_nombre", "limit": 2, "offset": 1},
        headers=headers,
    )
    cuerpo = resp.json()
    assert cuerpo["total"] == 3
    assert [f["titular_nombre"] for f in cuerpo["items"]] == ["Beatriz", "Carla"]
    assert (cuerpo["limit"], cuerpo["offset"]) == (2, 1)

    desc = await client.get(
        "/api/v1/familias", params={"orden": "-titular_nombre"}, headers=headers
    )
    assert desc.json()["items"][0]["titular_nombre"] == "Carla"


async def test_listado_rechaza_orden_no_permitido(client: AsyncClient, headers):
    resp = await client.get("/api/v1/familias", params={"orden": "documento"}, headers=headers)
    assert resp.status_code == 422
    assert "Permitidos" in resp.json()["detail"]


async def test_listado_rechaza_limite_excesivo(client: AsyncClient, headers):
    resp = await client.get("/api/v1/familias", params={"limit": 500}, headers=headers)
    assert resp.status_code == 422


async def test_volver_a_cargar_los_catalogos_no_pisa_las_ciudades_que_activa_el_administrador(db):
    """`activa` de los datos de arranque solo vale al crear la ciudad: si el administrador activa
    otra en Catalogos, el siguiente despliegue (que vuelve a cargar) la deja como esta."""
    from sqlalchemy import select

    from app.modules.catalogos import service as catalogos
    from app.modules.catalogos.models import Ciudad

    pasto = await db.scalar(select(Ciudad).where(Ciudad.nombre == "Pasto"))
    assert pasto.activa is False  # fuera de donde opera TIMU
    pasto.activa = True
    await db.flush()
    await db.run_sync(catalogos.cargar)
    await db.refresh(pasto)
    assert pasto.activa is True
    medellin = await db.scalar(select(Ciudad).where(Ciudad.nombre == "Medellín"))
    assert medellin.activa is True


@pytest.mark.obligacion("6.5-06", parte="la atención según el municipio")
async def test_volver_a_cargar_los_catalogos_no_pisa_el_modo_de_atencion(db):
    """El modo de cada municipio lo edita Administracion: el siguiente despliegue, que vuelve a
    cargar los catalogos, no lo devuelve al de los datos de arranque."""
    from sqlalchemy import select

    from app.core.enums import ModoAtencion
    from app.modules.catalogos import service as catalogos
    from app.modules.catalogos.models import Ciudad

    girardota = await db.scalar(select(Ciudad).where(Ciudad.nombre == "Girardota"))
    assert girardota.modo_atencion == ModoAtencion.SIN_DOMICILIO
    girardota.modo_atencion = ModoAtencion.A_DOMICILIO
    assert girardota.a_la_clinica is True
    girardota.a_la_clinica = False
    await db.flush()
    await db.run_sync(catalogos.cargar)
    await db.refresh(girardota)
    assert girardota.modo_atencion == ModoAtencion.A_DOMICILIO
    assert girardota.a_la_clinica is False


def test_los_tipos_y_el_contrato_del_panel_estan_al_dia():
    """Guarda: `frontend/src/types/api.ts` y `frontend/src/test/contrato-api.json` salen del
    OpenAPI con `scripts/generar_tipos_frontend.py`. Un schema, un parametro o un valor que cambia
    sin regenerarlos deja al panel con tipos viejos, y a sus pruebas validando cada peticion
    contra lo que la API ya no admite (`frontend/src/test/contrato.ts`). Se compara en un proceso
    aparte: dentro de la suite, la app lleva rutas que anaden las propias pruebas."""
    import subprocess
    import sys

    backend = Path(__file__).resolve().parents[1]
    comparar = (
        "import runpy, sys\n"
        "g = runpy.run_path('scripts/generar_tipos_frontend.py', run_name='generador')\n"
        "pares = ((g['DESTINO'], g['generar']), (g['CONTRATO'], g['contrato_json']))\n"
        "viejos = [str(f) for f, hacer in pares if f.read_text(encoding='utf-8') != hacer()]\n"
        "print(*viejos)\n"
        "sys.exit(1 if viejos else 0)\n"
    )
    r = subprocess.run(  # noqa: S603 - el interprete de la suite con un programa fijo
        [sys.executable, "-c", comparar], cwd=backend, capture_output=True, text=True
    )
    regenerar = "cd backend && python scripts/generar_tipos_frontend.py"
    assert r.returncode == 0, f"desfasados: {r.stdout.strip()} {r.stderr[-300:]}. {regenerar}"


def test_el_generador_pone_entre_parentesis_la_union_de_una_lista():
    """Una lista de valores literales salia `'a' | 'b'[]`, que TypeScript lee como «'a' o una
    lista de 'b'» (lo vio la unidad 7c, con `falta_autorizacion` del portal)."""
    import runpy

    backend = Path(__file__).resolve().parents[1]
    tipo = runpy.run_path(str(backend / "scripts/generar_tipos_frontend.py"), run_name="g")["tipo"]
    lista_de_valores = {"type": "array", "items": {"enum": ["profesional", "familia"]}}
    assert tipo(lista_de_valores) == "('profesional' | 'familia')[]"
    assert tipo({"type": "array", "items": {"type": "string"}}) == "string[]"
