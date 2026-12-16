"""Seccion 11 sesion y cierre, Seccion 11 recuperacion, Seccion 14 usuario de portal."""

import re
from datetime import datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import select, update

from app.core.config import settings
from app.core.enums import Rol
from app.core.security import hash_password, hash_token
from app.core.tiempo import ahora
from app.modules.auth.models import TokenUsoUnico, Usuario
from app.modules.comunicaciones.models import Mensaje
from tests import fabricas
from tests.conftest import PASSWORD, crear_usuario, login

LOGIN = "/api/v1/auth/login"


async def _login(client: AsyncClient, usuario: str, password: str = PASSWORD) -> dict:
    """Inicia sesion y devuelve el cuerpo mas las dos cookies de ESA sesion. Se vacia el
    tarro del cliente para poder manejar varias sesiones a la vez."""
    resp = await client.post(LOGIN, data={"username": usuario, "password": password})
    assert resp.status_code == 200, resp.text
    datos = resp.json()
    datos["acceso"] = resp.cookies[settings.COOKIE_NAME]
    datos["renovacion"] = resp.cookies[settings.COOKIE_REFRESH_NAME]
    client.cookies.clear()
    return datos


def _con(acceso: str) -> dict[str, str]:
    return {"Cookie": f"{settings.COOKIE_NAME}={acceso}"}


async def _renovar(client: AsyncClient, renovacion: str):
    resp = await client.post(
        "/api/v1/auth/refresh",
        headers={"Cookie": f"{settings.COOKIE_REFRESH_NAME}={renovacion}"},
    )
    client.cookies.clear()
    return resp


# --- Seccion 11 --------------------------------------------------------------------------------


async def test_la_cookie_de_renovacion_solo_viaja_a_auth(client: AsyncClient, admin):
    resp = await client.post(LOGIN, data={"username": admin.email, "password": PASSWORD})
    galletas = resp.headers.get_list("set-cookie")
    renovacion = next(c for c in galletas if c.startswith(settings.COOKIE_REFRESH_NAME))
    assert "Path=/api/v1/auth" in renovacion
    assert "HttpOnly" in renovacion


async def test_renovar_rota_el_refresh_token(client: AsyncClient, admin):
    sesion = await _login(client, admin.email)
    renovada = await _renovar(client, sesion["renovacion"])
    assert renovada.status_code == 200
    nuevo_acceso = renovada.cookies[settings.COOKIE_NAME]
    assert renovada.cookies[settings.COOKIE_REFRESH_NAME] != sesion["renovacion"]
    assert (await client.get("/api/v1/auth/me", headers=_con(nuevo_acceso))).status_code == 200


async def test_reusar_refresh_rotado_revoca_todas_las_sesiones(client: AsyncClient, admin):
    sesion = await _login(client, admin.email)
    renovada = await _renovar(client, sesion["renovacion"])
    nuevo_acceso = renovada.cookies[settings.COOKIE_NAME]
    robo = await _renovar(client, sesion["renovacion"])
    assert robo.status_code == 401
    # La sesion legitima tambien cae: no se sabe cual de las dos copias es la del usuario.
    me = await client.get("/api/v1/auth/me", headers=_con(nuevo_acceso))
    assert me.status_code == 401


async def test_logout_invalida_el_token_de_inmediato(client: AsyncClient, admin):
    sesion = await _login(client, admin.email)
    headers = _con(sesion["acceso"])
    assert (await client.post("/api/v1/auth/logout", headers=headers)).status_code == 200
    assert (await client.get("/api/v1/auth/me", headers=headers)).status_code == 401
    assert (await _renovar(client, sesion["renovacion"])).status_code == 401


async def test_logout_no_afecta_otras_sesiones(client: AsyncClient, admin):
    movil = await _login(client, admin.email)
    escritorio = await _login(client, admin.email)
    await client.post("/api/v1/auth/logout", headers=_con(movil["acceso"]))
    me = await client.get("/api/v1/auth/me", headers=_con(escritorio["acceso"]))
    assert me.status_code == 200


async def test_desactivar_usuario_cierra_sus_sesiones(client: AsyncClient, db, headers):
    operador = await crear_usuario(db, "op@timu.co", Rol.ADMINISTRACION)
    sesion = await _login(client, operador.email)
    resp = await client.patch(
        f"/api/v1/auth/usuarios/{operador.id}", json={"activo": False}, headers=headers
    )
    assert resp.status_code == 200
    me = await client.get("/api/v1/auth/me", headers=_con(sesion["acceso"]))
    assert me.status_code == 401


async def test_admin_no_puede_quitarse_su_propio_perfil(client: AsyncClient, admin, headers):
    resp = await client.patch(
        f"/api/v1/auth/usuarios/{admin.id}", json={"rol": "administracion"}, headers=headers
    )
    assert resp.status_code == 422


async def test_login_por_telefono(client: AsyncClient, db):
    await crear_usuario(db, "tel@timu.co", Rol.COMERCIAL, telefono="+573001112233")
    sesion = await _login(client, "300 111 2233")
    assert sesion["usuario"]["email"] == "tel@timu.co"


async def test_un_email_que_ya_no_pasa_la_validacion_no_tumba_el_ingreso_ni_el_listado(
    client: AsyncClient, db, headers
):
    """Al leer no se revalida (como FamiliaRead): un email guardado por SQL o por una
    migracion, o uno que una version nueva de email-validator pase a rechazar (dominio
    reservado), no puede dejar a esa cuenta sin ingresar ni romper la lista entera."""
    await crear_usuario(db, "vieja@cuenta.test", Rol.COMERCIAL)
    sesion = await _login(client, "vieja@cuenta.test")
    assert sesion["usuario"]["email"] == "vieja@cuenta.test"
    resp = await client.get("/api/v1/auth/usuarios", headers=headers)
    assert resp.status_code == 200, resp.text
    assert "vieja@cuenta.test" in {u["email"] for u in resp.json()["items"]}
    # Al escribir si se valida: por la API no entra uno nuevo con ese dominio.
    resp = await client.post(
        "/api/v1/auth/usuarios",
        json={"email": "nueva@cuenta.test", "nombre": "Nueva", "rol": "comercial"},
        headers=headers,
    )
    assert resp.status_code == 422


# --- Seccion 11 --------------------------------------------------------------------------------


def _token_del_correo(contenido: str) -> str:
    return re.search(r"token=([\w-]+)", contenido).group(1)


async def _correo_para(db, email: str) -> Mensaje:
    return await db.scalar(
        select(Mensaje).where(Mensaje.destino == email).order_by(Mensaje.created_at.desc())
    )


@pytest.mark.obligacion("9-03", "I-18")
async def test_recuperacion_con_enlace_de_un_solo_uso(client: AsyncClient, db, admin, tareas):
    resp = await client.post("/api/v1/auth/recuperar", json={"identificador": admin.email})
    assert resp.status_code == 202
    correo = await _correo_para(db, admin.email)
    assert correo.canal == "email"
    assert await tareas.de("comunicaciones.enviar_mensaje") == [(str(correo.id),)]

    token = _token_del_correo(correo.contenido)
    nueva = {"token": token, "password": "nueva-clave-segura"}
    assert (await client.post("/api/v1/auth/restablecer", json=nueva)).status_code == 200
    await _login(client, admin.email, "nueva-clave-segura")

    reuso = await client.post("/api/v1/auth/restablecer", json=nueva)
    assert reuso.status_code == 400
    assert reuso.json()["codigo"] == "enlace_invalido"


@pytest.mark.obligacion("9-03")
async def test_sin_servidor_de_correo_el_enlace_de_una_cuenta_con_correo_no_sale(
    client: AsyncClient, db, monkeypatch
):
    """Unidad 8d-3 (lo que dice el Inicio del administrador): quien tiene correo recibe el enlace
    para activar o recuperar su cuenta solo por correo, y sin servidor no le llega por ningun
    canal (vale para cualquier cuenta, tambien del equipo)."""
    from app.modules.comunicaciones import service as comunicaciones

    monkeypatch.setattr(settings, "SMTP_HOST", "")
    # Con correo y celular, y con la plantilla de recuperacion aprobada: si el enlace saliera
    # tambien por WhatsApp, aqui se veria.
    await db.run_sync(fabricas.plantillas_aprobadas)
    otro = await crear_usuario(db, "vet@timu.co", Rol.MEDICO, telefono="+573001112299")
    await client.post("/api/v1/auth/recuperar", json={"identificador": otro.email})
    correo = await _correo_para(db, otro.email)
    assert await db.run_sync(comunicaciones.procesar_envio, correo.id) == "sin_configurar"
    assert await db.scalar(select(Mensaje).where(Mensaje.canal == "whatsapp")) is None


# --- Unidad 8d-3: la persona elige el canal (decidido con el usuario el 2026-12-16) -------------


@pytest.mark.obligacion("9-03", "I-18")
async def test_la_recuperacion_sale_solo_por_el_canal_elegido(client: AsyncClient, db, monkeypatch):
    """Con correo y celular, quien elige WhatsApp recibe el enlace solo por WhatsApp, y quien elige
    el correo, solo por correo. Un canal que la cuenta no tiene no envia nada, con la misma
    respuesta."""
    monkeypatch.setattr(settings, "SMTP_HOST", "smtp.gmail.com")
    monkeypatch.setattr(settings, "WHATSAPP_API_KEY_ATENCION", "clave")
    await db.run_sync(fabricas.plantillas_aprobadas)
    await crear_usuario(db, "vet@timu.co", Rol.MEDICO, telefono="+573001112299")
    await crear_usuario(db, "solo@correo.co", Rol.MEDICO)
    db.add(
        Usuario(
            nombre="Solo celular",
            rol=Rol.MEDICO,
            telefono="+573001112288",
            hashed_password=hash_password(PASSWORD),
        )
    )
    await db.commit()
    respuestas = []

    async def pedir(identificador: str, canal: str) -> list[tuple[str, str | None]]:
        resp = await client.post(
            "/api/v1/auth/recuperar", json={"identificador": identificador, "canal": canal}
        )
        respuestas.append((resp.status_code, resp.json()))
        mensajes = await db.scalars(select(Mensaje).order_by(Mensaje.created_at))
        return [(m.canal, m.plantilla) for m in mensajes]

    assert await pedir("vet@timu.co", "whatsapp") == [("whatsapp", "recuperar_clave")]
    assert await pedir("vet@timu.co", "correo") == [
        ("whatsapp", "recuperar_clave"),
        ("email", None),
    ]
    # Un canal que la cuenta no tiene no envia nada: sin celular, WhatsApp, y sin correo, correo.
    assert len(await pedir("solo@correo.co", "whatsapp")) == 2
    assert len(await pedir("+573001112288", "correo")) == 2
    # Ni eso ni una cuenta que no existe cambian la respuesta: no revela nada.
    assert len(await pedir("nadie@timu.co", "correo")) == 2
    assert len({(estado, str(cuerpo)) for estado, cuerpo in respuestas}) == 1
    assert respuestas[0][0] == 202


@pytest.mark.obligacion("9-03")
async def test_un_canal_que_hoy_no_sale_se_dice_igual_a_todos(
    client: AsyncClient, db, admin, monkeypatch
):
    monkeypatch.setattr(settings, "SMTP_HOST", "")
    monkeypatch.setattr(settings, "WHATSAPP_API_KEY_ATENCION", "")
    monkeypatch.setattr(settings, "WHATSAPP_API_KEY_COMERCIAL", "")
    for identificador in (admin.email, "nadie@timu.co"):
        for canal, texto in (
            ("correo", "Hoy no podemos enviar el enlace por correo."),
            ("whatsapp", "Hoy no podemos enviar el enlace por WhatsApp."),
        ):
            resp = await client.post(
                "/api/v1/auth/recuperar", json={"identificador": identificador, "canal": canal}
            )
            assert (resp.status_code, resp.json()["detail"]) == (422, texto)
    assert await db.scalar(select(Mensaje)) is None


async def test_recuperacion_no_revela_si_la_cuenta_existe(client: AsyncClient, db):
    resp = await client.post("/api/v1/auth/recuperar", json={"identificador": "nadie@timu.co"})
    assert resp.status_code == 202
    assert await _correo_para(db, "nadie@timu.co") is None


async def test_restablecer_cierra_las_sesiones_abiertas(client: AsyncClient, db, admin):
    sesion = await _login(client, admin.email)
    await client.post("/api/v1/auth/recuperar", json={"identificador": admin.email})
    token = _token_del_correo((await _correo_para(db, admin.email)).contenido)
    await client.post("/api/v1/auth/restablecer", json={"token": token, "password": "otra-clave-1"})
    me = await client.get("/api/v1/auth/me", headers=_con(sesion["acceso"]))
    assert me.status_code == 401


async def test_nuevo_enlace_invalida_el_anterior(client: AsyncClient, db, admin):
    await client.post("/api/v1/auth/recuperar", json={"identificador": admin.email})
    viejo = _token_del_correo((await _correo_para(db, admin.email)).contenido)
    await client.post("/api/v1/auth/recuperar", json={"identificador": admin.email})
    resp = await client.post(
        "/api/v1/auth/restablecer", json={"token": viejo, "password": "x" * 10}
    )
    assert resp.status_code == 400


ENLACE = "/api/v1/auth/enlace"


async def test_el_enlace_dice_si_sirve_sin_gastarse(client: AsyncClient, db, admin):
    """R3-PUB-01 La pantalla del enlace dice de entrada si sirve: consultarlo no lo gasta."""
    await client.post("/api/v1/auth/recuperar", json={"identificador": admin.email})
    token = _token_del_correo((await _correo_para(db, admin.email)).contenido)

    for _ in range(2):
        resp = await client.post(ENLACE, json={"token": token})
        assert resp.status_code == 200
        vigente = resp.json()
        expira = datetime.fromisoformat(vigente.pop("expira_en"))
        assert vigente == {
            "estado": "vigente",
            "proposito": "recuperacion",
            "nombre": admin.nombre.split()[0],
        }
        # La recuperacion dura TOKEN_RECUPERACION_MINUTOS: la pantalla dice hasta cuando.
        restante = expira - ahora()
        assert timedelta(minutes=29) < restante <= timedelta(minutes=30)

    clave = {"token": token, "password": "nueva-clave-segura"}
    assert (await client.post("/api/v1/auth/restablecer", json=clave)).status_code == 200
    usado = (await client.post(ENLACE, json={"token": token})).json()
    assert usado == {
        "estado": "usado",
        "proposito": "recuperacion",
        "nombre": None,
        "expira_en": None,
    }

    ajeno = (await client.post(ENLACE, json={"token": "no-existe"})).json()
    assert ajeno == {
        "estado": "invalido",
        "proposito": None,
        "nombre": None,
        "expira_en": None,
    }


async def test_un_enlace_vencido_o_de_una_cuenta_inactiva_no_sirve(
    client: AsyncClient, db, headers
):
    otro = await crear_usuario(db, "vet@timu.co", Rol.MEDICO)
    otro_id = otro.id
    await client.post("/api/v1/auth/recuperar", json={"identificador": "vet@timu.co"})
    token = _token_del_correo((await _correo_para(db, "vet@timu.co")).contenido)

    await client.patch(f"/api/v1/auth/usuarios/{otro_id}", json={"activo": False}, headers=headers)
    assert (await client.post(ENLACE, json={"token": token})).json()["estado"] == "invalido"

    await db.execute(
        update(TokenUsoUnico)
        .where(TokenUsoUnico.token_hash == hash_token(token))
        .values(expira_en=ahora() - timedelta(minutes=1))
    )
    vencido = (await client.post(ENLACE, json={"token": token})).json()
    assert vencido == {
        "estado": "vencido",
        "proposito": "recuperacion",
        "nombre": None,
        "expira_en": None,
    }


async def test_consultar_enlaces_cuenta_en_el_limite_de_las_credenciales(
    client: AsyncClient, monkeypatch
):
    """Un token se podria adivinar a fuerza de consultas: comparte el limite estricto."""
    from app.core import rate_limit

    monkeypatch.setattr(rate_limit.time, "time", lambda: 1_790_000_010.0)
    for _ in range(10):
        assert (await client.post(ENLACE, json={"token": "x"})).status_code == 200
    assert (await client.post(ENLACE, json={"token": "x"})).status_code == 429


async def test_restablecer_abre_la_sesion(client: AsyncClient, db, admin):
    """Tras definir la clave con el enlace se entra directo: pedirla otra vez no anade nada."""
    await client.post("/api/v1/auth/recuperar", json={"identificador": admin.email})
    token = _token_del_correo((await _correo_para(db, admin.email)).contenido)
    resp = await client.post(
        "/api/v1/auth/restablecer", json={"token": token, "password": "otra-clave-1"}
    )
    assert resp.status_code == 200
    assert resp.json()["usuario"]["email"] == admin.email
    acceso = resp.cookies[settings.COOKIE_NAME]
    client.cookies.clear()
    me = await client.get("/api/v1/auth/me", headers=_con(acceso))
    assert me.status_code == 200


# --- Seccion 14 --------------------------------------------------------------------------------

FAMILIA = {
    "barrio": "Centro",
    "titular_nombre": "Ana Ruiz",
    "documento": "1020304050",
    "email": "ana@correo.com",
    "telefono": "3001112233",
    "ciudad": "Cali",
}


async def _familia_con_portal(client: AsyncClient, db, headers, datos=FAMILIA) -> tuple[str, dict]:
    familia = (await client.post("/api/v1/familias", json=datos, headers=headers)).json()
    resp = await client.post(f"/api/v1/familias/{familia['id']}/acceso-portal", headers=headers)
    assert resp.status_code == 200, resp.text
    correo = await _correo_para(db, datos["email"])
    token = _token_del_correo(correo.contenido)
    await client.post(
        "/api/v1/auth/restablecer", json={"token": token, "password": "clave-familia"}
    )
    sesion = await _login(client, datos["email"], "clave-familia")
    return familia["id"], _con(sesion["acceso"])


async def test_el_enlace_de_activacion_saluda_a_la_familia(client: AsyncClient, db, headers):
    familia = (await client.post("/api/v1/familias", json=FAMILIA, headers=headers)).json()
    await client.post(f"/api/v1/familias/{familia['id']}/acceso-portal", headers=headers)
    token = _token_del_correo((await _correo_para(db, FAMILIA["email"])).contenido)
    resp = await client.post(ENLACE, json={"token": token})
    activacion = resp.json()
    assert activacion.pop("expira_en") is not None
    assert activacion == {"estado": "vigente", "proposito": "activacion", "nombre": "Ana"}


async def test_familia_activa_su_cuenta_y_ve_solo_lo_suyo(client: AsyncClient, db, headers):
    familia_id, portal = await _familia_con_portal(client, db, headers)
    otra = {
        **FAMILIA,
        "documento": "999888777",
        "email": "otra@correo.com",
        "telefono": "3109998877",
    }
    await client.post("/api/v1/familias", json=otra, headers=headers)

    mia = await client.get("/api/v1/portal/mi-familia", headers=portal)
    assert mia.status_code == 200
    assert mia.json()["id"] == familia_id

    # /familias le sirve acotado por alcance: solo se ve a si misma.
    listado = (await client.get("/api/v1/familias", headers=portal)).json()
    assert [f["id"] for f in listado["items"]] == [familia_id]
    # Lo que no es de lectura sigue cerrado al portal.
    cambio = await client.patch(
        f"/api/v1/familias/{familia_id}", json={"notas": "x"}, headers=portal
    )
    assert cambio.status_code == 403


async def test_acceso_portal_es_idempotente(client: AsyncClient, db, headers):
    familia = (await client.post("/api/v1/familias", json=FAMILIA, headers=headers)).json()
    url = f"/api/v1/familias/{familia['id']}/acceso-portal"
    primero = (await client.post(url, headers=headers)).json()["usuario_portal_id"]
    segundo = (await client.post(url, headers=headers)).json()["usuario_portal_id"]
    assert primero == segundo


async def test_portal_no_reutiliza_cuenta_interna(client: AsyncClient, db, headers):
    await crear_usuario(db, "ana@correo.com", Rol.COMERCIAL)
    familia = (await client.post("/api/v1/familias", json=FAMILIA, headers=headers)).json()
    resp = await client.post(f"/api/v1/familias/{familia['id']}/acceso-portal", headers=headers)
    assert resp.status_code == 409


# --- Equipo para asignar (rutas, tareas) --------------------------------------------------------


async def test_el_equipo_lo_consulta_cualquier_interno_sin_datos_de_contacto(
    client: AsyncClient, db
):
    from tests.conftest import login

    await crear_usuario(db, "administracion@timu.co", Rol.ADMINISTRACION)
    await crear_usuario(db, "sara@timu.co", Rol.MEDICO)
    await crear_usuario(db, "inactivo@timu.co", Rol.MEDICO, activo=False)
    await crear_usuario(db, "familia@timu.co", Rol.FAMILIA)
    cabecera = await login(client, "administracion@timu.co")

    resp = await client.get("/api/v1/auth/equipo", params={"rol": "medico"}, headers=cabecera)
    assert resp.status_code == 200
    assert [m["nombre"] for m in resp.json()] == ["sara"]
    assert set(resp.json()[0]) == {"id", "nombre", "rol", "perfiles"}

    todos = await client.get("/api/v1/auth/equipo", headers=cabecera)
    assert {m["rol"] for m in todos.json()} <= {"admin", "comercial", "administracion", "medico"}


async def test_una_familia_no_ve_el_equipo(client: AsyncClient, db):
    from tests.conftest import login

    await crear_usuario(db, "familia@timu.co", Rol.FAMILIA)
    cabecera = await login(client, "familia@timu.co")
    assert (await client.get("/api/v1/auth/equipo", headers=cabecera)).status_code == 403


# --- Alta de usuarios por la administracion ---------------------------------------------------


@pytest.mark.obligacion("12-01")
async def test_la_administracion_da_de_alta_usuarios_sin_duplicar(client: AsyncClient, db, headers):
    url = "/api/v1/auth/usuarios"
    alta = await client.post(
        url,
        json={
            "email": "Nueva@TIMU.co",
            "telefono": "300 777 8899",
            "nombre": "Nueva",
            "password": "clave-segura",
            "rol": "medico",
        },
        headers=headers,
    )
    assert alta.status_code == 201, alta.text
    assert (alta.json()["email"], alta.json()["telefono"], alta.json()["rol"]) == (
        "nueva@timu.co",
        "+573007778899",
        "medico",
    )
    await _login(client, "nueva@timu.co", "clave-segura")

    mismo_email = {"email": "NUEVA@timu.co", "nombre": "Otra", "password": "clave-segura"}
    assert (await client.post(url, json=mismo_email, headers=headers)).status_code == 409
    mismo_telefono = {"telefono": "3007778899", "nombre": "Otra", "password": "clave-segura"}
    assert (await client.post(url, json=mismo_telefono, headers=headers)).status_code == 409
    sin_identificador = {"nombre": "Nadie", "password": "clave-segura"}
    assert (await client.post(url, json=sin_identificador, headers=headers)).status_code == 422
    aliada_sin_clinica = {
        "email": "a@b.co",
        "nombre": "Aliada",
        "password": "clave-segura",
        "rol": "aliada",
    }
    assert (await client.post(url, json=aliada_sin_clinica, headers=headers)).status_code == 422


async def test_los_usuarios_se_ven_por_grupo_con_su_recuento(client: AsyncClient, db, headers):
    await crear_usuario(db, "medica@timu.co", Rol.MEDICO)
    await crear_usuario(db, "familia@correo.co", Rol.FAMILIA)
    await crear_usuario(db, "baja@timu.co", Rol.COMERCIAL, activo=False)
    await db.commit()

    recuentos = (await client.get("/api/v1/auth/usuarios/recuentos", headers=headers)).json()
    # El equipo de la prueba (un usuario por perfil, con el administrador) tambien cuenta.
    assert recuentos == {"equipo": 8, "aliadas": 0, "familias": 1, "inactivos": 1}

    async def correos(**params) -> set[str]:
        resp = await client.get("/api/v1/auth/usuarios", params=params, headers=headers)
        return {u["email"] for u in resp.json()["items"]}

    assert "medica@timu.co" in await correos(grupo="equipo")
    assert "baja@timu.co" not in await correos(grupo="equipo")
    assert await correos(grupo="familias") == {"familia@correo.co"}
    assert await correos(grupo="inactivos") == {"baja@timu.co"}
    assert await correos(grupo="equipo", q="MEDICA") == {"medica@timu.co"}
    buscados = await client.get(
        "/api/v1/auth/usuarios/recuentos", params={"q": "medica"}, headers=headers
    )
    assert buscados.json()["equipo"] == 1


async def test_solo_la_administracion_da_de_alta_usuarios(client: AsyncClient, db):
    await crear_usuario(db, "ops@timu.co", Rol.ADMINISTRACION)
    ops = await login(client, "ops@timu.co")
    nuevo = {"email": "x@timu.co", "nombre": "Equis", "password": "clave-segura"}
    assert (await client.post("/api/v1/auth/usuarios", json=nuevo, headers=ops)).status_code == 403


async def test_un_usuario_interno_no_se_convierte_en_aliado(client: AsyncClient, db, headers):
    from uuid import uuid4

    otro = await crear_usuario(db, "ops@timu.co", Rol.ADMINISTRACION)
    url = f"/api/v1/auth/usuarios/{otro.id}"
    convertir = await client.patch(url, json={"rol": "aliada"}, headers=headers)
    assert convertir.status_code == 422 and "clinica" in convertir.json()["detail"]
    assert (
        await client.patch(
            f"/api/v1/auth/usuarios/{uuid4()}", json={"nombre": "Nadie"}, headers=headers
        )
    ).status_code == 404


async def test_un_identificador_que_no_es_email_ni_telefono_no_entra(client: AsyncClient, admin):
    resp = await client.post(
        "/api/v1/auth/login", data={"username": "no-soy-nadie", "password": PASSWORD}
    )
    assert resp.status_code == 401


async def test_un_usuario_desactivado_no_restablece_con_un_enlace_vigente(
    client: AsyncClient, db, admin, headers
):
    otro = await crear_usuario(db, "vet@timu.co", Rol.MEDICO)
    await client.post("/api/v1/auth/recuperar", json={"identificador": otro.email})
    token = _token_del_correo((await _correo_para(db, otro.email)).contenido)
    await client.patch(f"/api/v1/auth/usuarios/{otro.id}", json={"activo": False}, headers=headers)
    resp = await client.post(
        "/api/v1/auth/restablecer", json={"token": token, "password": "nueva-clave-1"}
    )
    assert (resp.status_code, resp.json()["codigo"]) == (400, "enlace_invalido")


async def test_sin_plantilla_de_whatsapp_el_enlace_no_rompe_la_peticion(client: AsyncClient, db):
    """Una cuenta solo con celular recibe el enlace por plantilla; si la plantilla aun no
    esta aprobada se registra el error y la respuesta sigue siendo la misma."""
    db.add(
        Usuario(
            telefono="+573004445566",
            nombre="Solo Celular",
            rol=Rol.ADMINISTRACION,
            hashed_password="x",
        )
    )
    await db.commit()
    resp = await client.post("/api/v1/auth/recuperar", json={"identificador": "300 444 5566"})
    assert resp.status_code == 202
    assert await db.scalar(select(Mensaje).where(Mensaje.destino == "+573004445566")) is None


# --- Acceso al portal ---------------------------------------------------------------------------


async def test_el_acceso_al_portal_reutiliza_la_cuenta_de_la_familia(
    client: AsyncClient, db, headers
):
    existente = Usuario(email="ana@correo.com", nombre="Ana", rol=Rol.FAMILIA, hashed_password="x")
    db.add(existente)
    await db.commit()
    familia = (await client.post("/api/v1/familias", json=FAMILIA, headers=headers)).json()
    resp = await client.post(f"/api/v1/familias/{familia['id']}/acceso-portal", headers=headers)
    assert resp.json()["usuario_portal_id"] == str(existente.id)


async def test_email_y_celular_de_cuentas_distintas_no_se_mezclan(client: AsyncClient, db, headers):
    db.add_all(
        [
            Usuario(email="ana@correo.com", nombre="Ana", rol=Rol.FAMILIA, hashed_password="x"),
            Usuario(telefono="+573001112233", nombre="Otra", rol=Rol.FAMILIA, hashed_password="x"),
        ]
    )
    await db.commit()
    familia = (await client.post("/api/v1/familias", json=FAMILIA, headers=headers)).json()
    resp = await client.post(f"/api/v1/familias/{familia['id']}/acceso-portal", headers=headers)
    assert resp.status_code == 409 and "distintas" in resp.json()["detail"]


# --- Varios perfiles por persona (12-09, unidad 59) ---------------------------------------------

_ALTA_DOBLE = {
    "email": "laura@timu.co",
    "nombre": "Laura",
    "password": "clave-segura",
    "rol": "administracion",
    "perfiles": ["administracion", "comercial"],
}


@pytest.mark.obligacion("12-09", "P-09")
async def test_una_persona_con_dos_perfiles_usa_las_rutas_de_los_dos_y_no_otras(
    client: AsyncClient, headers
):
    """Respuesta 51: una de las personas de Administracion lleva ademas Comercial."""
    alta = await client.post("/api/v1/auth/usuarios", json=_ALTA_DOBLE, headers=headers)
    assert alta.status_code == 201, alta.text
    assert alta.json()["rol"] == "administracion"
    assert set(alta.json()["perfiles"]) == {"administracion", "comercial"}

    laura = await login(client, "laura@timu.co", "clave-segura")
    yo = (await client.get("/api/v1/auth/me", headers=laura)).json()
    assert set(yo["perfiles"]) == {"administracion", "comercial"}
    for ruta in ("/comercial/interesados", "/cartera/eventos-pasarela"):
        resp = await client.get(f"/api/v1{ruta}", headers=laura)
        assert resp.status_code == 200, (ruta, resp.text)
    for ajena in ("/dashboard/reportes", "/clinica/borradores", "/aliadas/remisiones"):
        assert (await client.get(f"/api/v1{ajena}", headers=laura)).status_code == 403, ajena
    equipo = await client.get("/api/v1/auth/equipo", params={"rol": "comercial"}, headers=laura)
    assert "Laura" in {m["nombre"] for m in equipo.json()}


@pytest.mark.obligacion("12-09")
@pytest.mark.parametrize(
    "rol, perfiles",
    [
        ("admin", ["admin", "comercial"]),
        ("comercial", ["comercial", "familia"]),
        ("comercial", ["administracion", "gerencia"]),
        ("comercial", ["comercial", "comercial"]),
    ],
)
async def test_los_perfiles_que_no_se_combinan_o_sin_su_principal_no_entran(
    client: AsyncClient, headers, rol: str, perfiles: list[str]
):
    datos = {**_ALTA_DOBLE, "rol": rol, "perfiles": perfiles}
    resp = await client.post("/api/v1/auth/usuarios", json=datos, headers=headers)
    assert resp.status_code == 422, resp.text


@pytest.mark.obligacion("12-09")
async def test_cambiar_los_perfiles_cierra_las_sesiones_y_da_los_nuevos(
    client: AsyncClient, db, headers
):
    atencion = await crear_usuario(db, "aten@timu.co", Rol.ATENCION_CLIENTE)
    sesion = await _login(client, "aten@timu.co")
    url = f"/api/v1/auth/usuarios/{atencion.id}"
    resp = await client.patch(
        url, json={"perfiles": ["atencion_cliente", "administracion"]}, headers=headers
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["rol"] == "atencion_cliente"
    assert (await client.get("/api/v1/auth/me", headers=_con(sesion["acceso"]))).status_code == 401
    nueva = await login(client, "aten@timu.co")
    assert (await client.get("/api/v1/cartera/eventos-pasarela", headers=nueva)).status_code == 200
    # El principal tiene que ser uno de sus perfiles.
    sin_principal = await client.patch(
        url, json={"rol": "comercial", "perfiles": ["administracion"]}, headers=headers
    )
    assert sin_principal.status_code == 422


async def test_admin_no_puede_cambiarse_sus_propios_perfiles(client: AsyncClient, admin, headers):
    resp = await client.patch(
        f"/api/v1/auth/usuarios/{admin.id}", json={"perfiles": ["admin"]}, headers=headers
    )
    assert resp.status_code == 422
