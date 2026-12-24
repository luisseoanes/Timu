"""El editor de los aliados, parte 2 (docs/portada-publica.md, «El editor de aliados, lo decidido»):
eliminar un aliado, quien puede entrar y a quien se remite."""

from datetime import timedelta
from uuid import UUID

import pytest
from httpx import AsyncClient
from sqlalchemy import select, text, update

from app.core.config import settings
from app.core.database import CLAVE_CONTEXTO, SISTEMA, fijar_contexto
from app.core.enums import Rol
from app.core.tiempo import ahora, hoy
from app.modules.aliadas import service
from app.modules.aliadas.models import ClinicaAliada, ConvenioAliada, RemisionAliada
from app.modules.auth.models import Sesion, Usuario
from tests import fabricas
from tests.conftest import PASSWORD, crear_usuario, login

pytestmark = pytest.mark.integration

HOY = hoy()


async def _aliado(client: AsyncClient, headers, nombre="Vida Animal", *, convenio=True, **extra):
    """Un aliado de Cali, la ciudad de la familia de las fabricas, con un convenio para todos."""
    resp = await client.post(
        "/api/v1/aliadas", json={"nombre": nombre, "ciudad": "Cali", **extra}, headers=headers
    )
    assert resp.status_code == 201, resp.text
    aliado = resp.json()
    if convenio:
        datos = {"beneficio": "Lo convenido", "tarifa": "50000", "vigente_desde": str(HOY)}
        url = f"/api/v1/aliadas/{aliado['id']}/convenios"
        assert (await client.post(url, json=datos, headers=headers)).status_code == 201
    return aliado


@pytest.fixture
async def peludo(db) -> dict:
    """De una familia afiliada, con la consulta medica y la atencion en aliada en su plan."""
    plan = await db.run_sync(
        fabricas.plan,
        "con_aliada",
        60_000,
        1,
        None,
        [
            {"beneficio_codigo": "atencion_aliada", "cupo": 9, "periodo_cupo": "anual"},
            {"beneficio_codigo": "consulta_medica", "cupo": 9, "periodo_cupo": "anual"},
        ],
    )
    familia, _ = await fabricas.afiliada(db, HOY, plan)
    datos = {"mascota_id": str(familia.mascotas[0].id), "plan_id": plan.id}
    await db.commit()
    return datos


async def _remitir(client, headers, aliado, peludo, tipo="atencion_aliada"):
    return await client.post(
        "/api/v1/aliadas/remisiones",
        json={
            "clinica_id": aliado["id"],
            "mascota_id": peludo["mascota_id"],
            "tipo_codigo": tipo,
            "motivo": "Ecografia abdominal",
        },
        headers=headers,
    )


async def _eliminar(client, headers, aliado):
    return await client.post(f"/api/v1/aliadas/{aliado['id']}/eliminacion", headers=headers)


# --- Eliminar ------------------------------------------------------------------------------------


async def test_un_aliado_eliminado_sale_de_todas_las_listas(client, db, headers, peludo):
    aliado = await _aliado(client, headers, nit="900123456", en_portada=True)
    resp = await _eliminar(client, headers, aliado)
    assert resp.status_code == 200, resp.text

    async def lista(ruta: str, **params):
        r = await client.get(f"/api/v1/aliadas{ruta}", params=params, headers=headers)
        assert r.status_code == 200, r.text
        return r.json()

    assert await lista("") == await lista("", incluir_inactivas=True) == []
    assert await lista("/publicas") == await lista("/nombres") == []
    assert await lista("/para-remitir", ciudad="Cali", tipo_codigo="atencion_aliada") == []
    # Ni se edita ni vuelve: no hay forma de traerlo de nuevo desde el panel.
    url = f"/api/v1/aliadas/{aliado['id']}"
    assert (await client.patch(url, json={"activa": True}, headers=headers)).status_code == 404
    assert (await _eliminar(client, headers, aliado)).status_code == 404
    assert (await _remitir(client, headers, aliado, peludo)).status_code == 404
    # Su NIT queda libre: si TIMU lo vuelve a registrar, es otro.
    await _aliado(client, headers, "Vida Animal", nit="900123456")


async def test_con_remisiones_abiertas_no_se_elimina_y_dice_cuantas(client, db, headers, peludo):
    aliado = await _aliado(client, headers)
    for _ in range(3):
        assert (await _remitir(client, headers, aliado, peludo)).status_code == 201
    # Una ya vencio, pero la clinica aun puede reportar lo que atendio: eliminarla le quitaria ese
    # cobro (6.22).
    una = await db.scalar(select(RemisionAliada.id).limit(1))
    await db.execute(
        update(RemisionAliada)
        .where(RemisionAliada.id == una)
        .values(vence_en=HOY - timedelta(days=1))
    )
    await db.commit()
    url = f"/api/v1/aliadas/{aliado['id']}/eliminacion"
    antes = await client.get(url, headers=headers)
    assert antes.json() == {
        **{"por_usar": 2, "por_reportar": 1, "usuarios": 0},
        # Lo que tarda en cerrarse sola una vencida, para decirlo.
        "dias_para_reportar": settings.REMISION_GRACIA_REPORTE_DIAS,
    }
    resp = await client.post(url, headers=headers)
    assert (resp.status_code, resp.json()["detail"]) == (
        409,
        "Vida Animal tiene 2 remisiones por usar y 1 por reportar. Se puede eliminar cuando no "
        "le quede ninguna abierta.",
    )
    assert (await db.get(ClinicaAliada, UUID(aliado["id"]))).activa is True


async def test_atencion_anula_las_abiertas_y_ya_se_puede_eliminar(client, db, headers, peludo):
    """Lo que dice la ventana a quien no las ve: Atencion las anula, tambien la vencida que la
    clinica aun podia reportar."""
    aliado = await _aliado(client, headers)
    remisiones = [(await _remitir(client, headers, aliado, peludo)).json() for _ in range(2)]
    await db.execute(
        update(RemisionAliada)
        .where(RemisionAliada.id == UUID(remisiones[0]["id"]))
        .values(vence_en=HOY - timedelta(days=1))
    )
    await db.commit()
    assert (await _eliminar(client, headers, aliado)).status_code == 409
    await crear_usuario(db, "atencion@anula.co", Rol.ATENCION_CLIENTE)
    atencion = await login(client, "atencion@anula.co")
    for remision in remisiones:
        url = f"/api/v1/aliadas/remisiones/{remision['id']}/anulacion"
        resp = await client.post(url, json={"motivo": "Se elimina"}, headers=atencion)
        assert resp.status_code == 200, resp.text
    await crear_usuario(db, "administracion@anula.co", Rol.ADMINISTRACION)
    administracion = await login(client, "administracion@anula.co")
    assert (await _eliminar(client, administracion, aliado)).status_code == 200


async def test_lo_ya_atendido_se_conserva_y_se_liquida(client, db, headers, peludo):
    aliado = await _aliado(client, headers)
    remision = (await _remitir(client, headers, aliado, peludo)).json()
    await crear_usuario(db, "recepcion@vida.co", Rol.ALIADA, clinica_aliada_id=UUID(aliado["id"]))
    clinica = await login(client, "recepcion@vida.co")
    reporte = {"fecha": str(HOY), "valor_atencion": "80000", "resumen": "Ecografia normal"}
    url = f"/api/v1/aliadas/mi-clinica/remisiones/{remision['codigo']}/atencion"
    assert (await client.post(url, json=reporte, headers=clinica)).status_code == 200

    assert (await _eliminar(client, headers, aliado)).status_code == 200
    bandeja = (await client.get("/api/v1/aliadas/remisiones", headers=headers)).json()
    assert [(r["clinica"], r["estado"]) for r in bandeja] == [("Vida Animal", "utilizada")]
    liquidacion = await client.get(
        "/api/v1/aliadas/liquidacion",
        params={"desde": str(HOY), "hasta": str(HOY)},
        headers=headers,
    )
    assert [(f["clinica"], f["atenciones"]) for f in liquidacion.json()] == [("Vida Animal", 1)]


async def test_eliminar_cierra_el_acceso_de_su_usuario_y_no_se_puede_devolver(client, db, headers):
    aliado, otro = await _aliado(client, headers), await _aliado(client, headers, "Catper")
    for correo, clinica in (("vida@vida.co", aliado), ("catper@catper.co", otro)):
        await crear_usuario(db, correo, Rol.ALIADA, clinica_aliada_id=UUID(clinica["id"]))
    sesion, ajena = await login(client, "vida@vida.co"), await login(client, "catper@catper.co")
    mia = "/api/v1/aliadas/mi-clinica"
    url = f"/api/v1/aliadas/{aliado['id']}/eliminacion"
    assert (await client.get(url, headers=headers)).json()["usuarios"] == 1
    assert (await client.get(mia, headers=sesion)).status_code == 200

    resp = await client.post(url, headers=headers)
    assert (resp.status_code, resp.json()) == (200, {"usuarios_cerrados": 1})
    assert (await client.get(mia, headers=sesion)).status_code == 401
    ingreso = {"username": "vida@vida.co", "password": PASSWORD}
    assert (await client.post("/api/v1/auth/login", data=ingreso)).status_code == 401
    assert (await client.get(mia, headers=ajena)).status_code == 200

    db.expire_all()
    usuario = await db.scalar(select(Usuario).where(Usuario.email == "vida@vida.co"))
    abiertas = select(Sesion).where(Sesion.usuario_id == usuario.id, Sesion.revocada_en.is_(None))
    assert usuario.activo is False and (await db.scalars(abiertas)).all() == []
    uid = usuario.id
    # Ni el Administrador de la plataforma lo reactiva, ni le crea otro.
    devuelto = await client.patch(
        f"/api/v1/auth/usuarios/{uid}", json={"activo": True}, headers=headers
    )
    assert (devuelto.status_code, devuelto.json()["detail"]) == (
        422,
        "Su aliado se eliminó: ese usuario no puede volver a entrar",
    )
    nuevo = await client.post(
        "/api/v1/auth/usuarios",
        json={
            "email": "otro@vida.co",
            "nombre": "Otra persona",
            "rol": "aliada",
            "password": "clave-segura-1",
            "clinica_aliada_id": aliado["id"],
        },
        headers=headers,
    )
    assert nuevo.status_code == 422, nuevo.text


async def test_desactivar_no_cierra_el_acceso(client, db, headers):
    """Aun puede tener atenciones por reportar."""
    aliado = await _aliado(client, headers)
    await crear_usuario(db, "vida@vida.co", Rol.ALIADA, clinica_aliada_id=UUID(aliado["id"]))
    sesion = await login(client, "vida@vida.co")
    url = f"/api/v1/aliadas/{aliado['id']}"
    assert (await client.patch(url, json={"activa": False}, headers=headers)).status_code == 200
    assert (await client.get("/api/v1/aliadas/mi-clinica", headers=sesion)).status_code == 200


async def test_un_inactivo_ni_recibe_remisiones_ni_sale_en_la_portada(client, headers, peludo):
    aliado = await _aliado(client, headers, en_portada=True)
    assert len((await client.get("/api/v1/aliadas/publicas")).json()) == 1
    url = f"/api/v1/aliadas/{aliado['id']}"
    await client.patch(url, json={"activa": False}, headers=headers)
    assert (await client.get("/api/v1/aliadas/publicas")).json() == []
    assert (await _remitir(client, headers, aliado, peludo)).status_code == 422
    # Lo que se eligio para la portada se conserva: vuelve al activarlo.
    assert (await client.patch(url, json={"activa": True}, headers=headers)).json()["en_portada"]
    assert len((await client.get("/api/v1/aliadas/publicas")).json()) == 1


async def test_solo_administracion_elimina(client, db, headers):
    aliado = await _aliado(client, headers)
    for rol in (Rol.ATENCION_CLIENTE, Rol.ADMIN, Rol.GERENCIA):
        await crear_usuario(db, f"{rol}@eliminar.co", rol)
        sesion = await login(client, f"{rol}@eliminar.co")
        assert (await _eliminar(client, sesion, aliado)).status_code == 403, rol


async def test_la_base_solo_cierra_el_acceso_de_un_aliado_eliminado(client, db, headers):
    """La funcion corre con mas permisos que quien la llama: sola no sirve para echar a nadie."""
    aliado = await _aliado(client, headers)
    await crear_usuario(db, "vida@vida.co", Rol.ALIADA, clinica_aliada_id=UUID(aliado["id"]))
    cerrar = text("SELECT cerrar_acceso_aliada(CAST(:id AS uuid))")
    assert await db.scalar(cerrar, {"id": aliado["id"]}) == 0
    db.expire_all()
    assert (await db.scalar(select(Usuario).where(Usuario.email == "vida@vida.co"))).activo
    with pytest.raises(Exception, match="ck_clinicas_aliadas_eliminada_inactiva"):
        async with db.begin_nested():
            await db.execute(update(ClinicaAliada).values(eliminada_en=ahora()))


async def test_no_queda_una_remision_a_un_aliado_que_se_elimina_mientras_se_emite(
    client, db, headers, peludo, monkeypatch
):
    aliado = await _aliado(client, headers)
    de_verdad = service._codigo

    def mientras(sesion):
        # Otra persona la elimina: Atencion, que emite, no puede.
        quien = sesion.info[CLAVE_CONTEXTO]
        fijar_contexto(sesion, SISTEMA)
        sesion.execute(
            text("UPDATE clinicas_aliadas SET activa = false, eliminada_en = now() WHERE id = :id"),
            {"id": aliado["id"]},
        )
        fijar_contexto(sesion, quien)
        return de_verdad(sesion)

    monkeypatch.setattr(service, "_codigo", mientras)
    resp = await _remitir(client, headers, aliado, peludo)
    assert (resp.status_code, resp.json()["detail"]) == (
        422,
        "La clinica aliada no esta activa",
    )


# --- A quien se remite (6.22-08) -----------------------------------------------------------------


@pytest.mark.obligacion("6.22-08", parte="a quién se remite")
@pytest.mark.parametrize(
    ("tipos", "consulta", "atencion"),
    [
        (["clinica"], True, True),
        (["especialista"], False, True),
        (["peluqueria", "tienda"], False, False),
        (["farmacia", "clinica"], True, True),
    ],
)
async def test_solo_se_remite_a_quien_lo_atiende(
    client, headers, peludo, tipos, consulta, atencion
):
    aliado = await _aliado(client, headers, tipos=tipos)
    # La ficha no le pide un convenio a quien no se le remite nunca.
    assert aliado["recibe_remisiones"] is atencion
    for tipo, vale in (("consulta_aliada", consulta), ("atencion_aliada", atencion)):
        lista = await client.get(
            "/api/v1/aliadas/para-remitir",
            params={"ciudad": "Cali", "tipo_codigo": tipo},
            headers=headers,
        )
        assert [a["nombre"] for a in lista.json()] == (["Vida Animal"] if vale else []), tipo
        # La API tambien lo exige: la lista es una ayuda.
        resp = await _remitir(client, headers, aliado, peludo, tipo)
        assert resp.status_code == (201 if vale else 422), resp.text
    if tipos == ["peluqueria", "tienda"]:
        assert resp.json()["detail"] == (
            "Vida Animal no atiende lo que se remite: es peluquería y spa, tienda veterinaria"
        )


@pytest.mark.obligacion("6.22-08", parte="a quién se remite")
async def test_solo_se_ofrece_quien_tiene_convenio_vigente_para_el_plan(
    client, db, headers, peludo
):
    await _aliado(client, headers, "Sin convenio", convenio=False)
    vencido = await _aliado(client, headers, "Vencido")
    await db.execute(
        update(ConvenioAliada)
        .where(ConvenioAliada.clinica_id == UUID(vencido["id"]))
        .values(vigente_desde=HOY - timedelta(days=9), vigente_hasta=HOY - timedelta(days=1))
    )
    inactivo = await _aliado(client, headers, "Inactivo")
    await db.execute(
        update(ClinicaAliada).where(ClinicaAliada.id == UUID(inactivo["id"])).values(activa=False)
    )
    ajeno = await _aliado(client, headers, "De otro plan")
    otro_plan = await db.run_sync(fabricas.plan, "otro", 60_000, 1, None, [])
    await db.execute(
        update(ConvenioAliada)
        .where(ConvenioAliada.clinica_id == UUID(ajeno["id"]))
        .values(plan_id=otro_plan.id)
    )
    await _aliado(client, headers, "Vigente", barrio="Alcalá")
    await _aliado(client, headers, "Lejano", ciudad="Bogotá")
    await db.commit()

    async def ofrece(**extra) -> list[str]:
        r = await client.get(
            "/api/v1/aliadas/para-remitir",
            params={"ciudad": "Cali", "tipo_codigo": "atencion_aliada", **extra},
            headers=headers,
        )
        assert r.status_code == 200, r.text
        return [a["nombre"] for a in r.json()]

    # Sin elegir el peludo aun no se sabe su plan; con el, solo quien lo cubre.
    assert await ofrece() == ["De otro plan", "Vigente"]
    assert await ofrece(mascota_id=peludo["mascota_id"]) == ["Vigente"]


@pytest.mark.obligacion("6.22-08", parte="a quién se remite")
async def test_todo_el_valle_de_aburra_ve_los_aliados_del_valle(client, headers):
    """Una familia de Copacabana no veia ninguno, y una de Sabaneta, uno. Primero los de su
    municipio. Bogota es otra red (decidido con el usuario el 2026-12-24)."""
    for nombre, ciudad in (
        ("Agrosanti", "Itagüí"),
        ("Catper", "Bello"),
        ("Del Norte", "Bogotá"),
        ("Livet", "Sabaneta"),
    ):
        await _aliado(client, headers, nombre, ciudad=ciudad)

    async def ofrece(ciudad: str) -> list[tuple[str, str]]:
        r = await client.get(
            "/api/v1/aliadas/para-remitir",
            params={"ciudad": ciudad, "tipo_codigo": "consulta_aliada"},
            headers=headers,
        )
        return [(a["nombre"], a["ciudad"]) for a in r.json()]

    bello, itagui, sabaneta = ("Catper", "Bello"), ("Agrosanti", "Itagüí"), ("Livet", "Sabaneta")
    assert await ofrece("Copacabana") == [bello, itagui, sabaneta]
    assert await ofrece("Sabaneta") == [sabaneta, bello, itagui]
    assert await ofrece("Bogotá") == [("Del Norte", "Bogotá")]


@pytest.mark.obligacion("6.22-08", parte="a quién se remite")
async def test_solo_se_ofrecen_los_convenios_que_valen_para_el_plan(client, db, headers, peludo):
    """La ventana los pedia todos: con uno vencido o de otro plan, emitir lo rechazaba."""
    aliado = await _aliado(client, headers, convenio=False)
    otro_plan = await db.run_sync(fabricas.plan, "otro", 60_000, 1, None, [])
    ayer = HOY - timedelta(days=1)
    for beneficio, extra in (
        ("General", {"tope_cubierto": "200000", "cobertura_pct": 80}),
        ("De su plan", {"plan_id": str(peludo["plan_id"])}),
        ("De otro plan", {"plan_id": str(otro_plan.id)}),
        ("Vencido", {"vigente_desde": str(ayer), "vigente_hasta": str(ayer)}),
        ("Futuro", {"vigente_desde": str(HOY + timedelta(days=1))}),
    ):
        resp = await client.post(
            f"/api/v1/aliadas/{aliado['id']}/convenios",
            json={"beneficio": beneficio, "tarifa": "9", "vigente_desde": str(HOY), **extra},
            headers=headers,
        )
        assert resp.status_code == 201, resp.text
    resp = await client.get(
        "/api/v1/aliadas/para-remitir",
        params={
            "ciudad": "Cali",
            "tipo_codigo": "atencion_aliada",
            "mascota_id": peludo["mascota_id"],
        },
        headers=headers,
    )
    [ofrecido] = resp.json()
    # Primero el de su plan, que es el que se aplica si no se elige.
    assert [c["beneficio"] for c in ofrecido["convenios"]] == ["De su plan", "General"]
    assert ofrecido["convenios"][1] | {"id": ""} == {
        "id": "",
        "beneficio": "General",
        "cobertura_pct": 80,
        "tope_cubierto": "200000.00",
    }
    # Cada uno de los que ofrece se puede usar.
    for convenio in ofrecido["convenios"]:
        resp = await client.post(
            "/api/v1/aliadas/remisiones",
            json={
                "clinica_id": aliado["id"],
                "mascota_id": peludo["mascota_id"],
                "tipo_codigo": "atencion_aliada",
                "motivo": "Ecografia abdominal",
                "convenio_id": convenio["id"],
            },
            headers=headers,
        )
        assert (resp.status_code, resp.json()["beneficio_aplicado"]) == (201, convenio["beneficio"])


# --- El Administrador da el acceso ---------------------------------------------------------------


async def test_el_administrador_ve_los_aliados_al_crear_su_usuario(client, db, headers):
    """Le respondia 403, y la lista de «Nuevo usuario» salia vacia: no podia dar acceso a ninguna
    clinica. Solo ve el nombre y la ciudad: la red la lleva Administracion."""
    aliado = await _aliado(client, headers, nit="900123456")
    inactivo = await _aliado(client, headers, "Inactivo")
    url = f"/api/v1/aliadas/{inactivo['id']}"
    await client.patch(url, json={"activa": False}, headers=headers)
    await crear_usuario(db, "admin2@timu.co", Rol.ADMIN)
    admin = await login(client, "admin2@timu.co")
    resp = await client.get("/api/v1/aliadas/nombres", headers=admin)
    assert (resp.status_code, resp.json()) == (
        200,
        [{"id": aliado["id"], "nombre": "Vida Animal", "ciudad": "Cali"}],
    )
    assert (await client.get("/api/v1/aliadas", headers=admin)).status_code == 403
