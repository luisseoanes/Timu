"""El editor de los aliados, parte 5 (docs/portada-publica.md, «El editor de aliados, lo decidido»):
corregir y terminar un convenio, y con cual se remite."""

from datetime import timedelta
from uuid import UUID

import pytest
from sqlalchemy import select, text

from app.core.enums import Rol
from app.core.tiempo import hoy
from app.modules.aliadas.models import ConvenioAliada, RemisionAliada
from tests import fabricas
from tests.conftest import crear_usuario, login
from tests.test_aliadas_eliminar import _aliado, _remitir, peludo  # noqa: F401

pytestmark = pytest.mark.integration

HOY = hoy()
AYER, MANANA = HOY - timedelta(days=1), HOY + timedelta(days=1)


async def _convenio(client, headers, aliado, beneficio="Radiografía", *, estado=201, **extra):
    resp = await client.post(
        f"/api/v1/aliadas/{aliado['id']}/convenios",
        json={"beneficio": beneficio, "vigente_desde": str(HOY), **extra},
        headers=headers,
    )
    assert resp.status_code == estado, resp.text
    return resp.json()


async def _corregir(client, headers, convenio, **datos):
    url = f"/api/v1/aliadas/{convenio['clinica_id']}/convenios/{convenio['id']}"
    return await client.patch(url, json=datos, headers=headers)


async def _terminar(client, headers, convenio):
    url = f"/api/v1/aliadas/{convenio['clinica_id']}/convenios/{convenio['id']}/terminacion"
    return await client.post(url, headers=headers)


async def _lista(client, headers, aliado) -> dict[str, dict]:
    resp = await client.get(f"/api/v1/aliadas/{aliado['id']}/convenios", headers=headers)
    return {c["beneficio"]: c for c in resp.json()}


# --- Corregir ------------------------------------------------------------------------------------


async def test_se_corrige_todo_y_lo_ya_remitido_conserva_su_cobertura(
    client,
    db,
    headers,
    peludo,  # noqa: F811
):
    aliado = await _aliado(client, headers, convenio=False)
    convenio = await _convenio(
        client, headers, aliado, cobertura_pct=80, tarifa="120000", tope_cubierto="200000"
    )
    assert convenio["con_remisiones"] is False
    remision = (await _remitir(client, headers, aliado, peludo)).json()
    resp = await _corregir(
        client,
        headers,
        convenio,
        beneficio=" Imágenes ",
        plan_id=str(peludo["plan_id"]),
        cobertura_pct=50,
        tarifa=None,
        tope_cubierto=None,
        vigente_desde=str(AYER),
        vigente_hasta=str(MANANA),
    )
    assert resp.status_code == 200, resp.text
    esperado = {
        **{"beneficio": "Imágenes", "plan_id": str(peludo["plan_id"]), "cobertura_pct": 50},
        **{"tarifa": None, "tope_cubierto": None, "estado": "vigente", "con_remisiones": True},
        **{"vigente_desde": str(AYER), "vigente_hasta": str(MANANA)},
    }
    assert resp.json() | esperado == resp.json()
    fila = await db.get(RemisionAliada, UUID(remision["id"]))
    assert (fila.beneficio_aplicado, fila.cobertura_pct, fila.tope_cubierto) == (
        "Radiografía",
        80,
        200000,
    )
    # La siguiente sale ya con lo corregido.
    otra = (await _remitir(client, headers, aliado, peludo)).json()
    assert (otra["cobertura_pct"], otra["tope_cubierto"]) == (50, None)


@pytest.mark.parametrize(
    ("datos", "dice"),
    [
        ({"beneficio": None}, "No puede quedar vacío"),
        ({"cobertura_pct": None}, "No puede quedar vacío"),
        ({"vigente_desde": None}, "No puede quedar vacío"),
        ({"beneficio": "  a "}, "3"),
        ({"vigente_hasta": str(AYER)}, "La vigencia termina antes de empezar"),
        ({"plan_id": "01a2904b-6c0b-756b-ad1a-3238c7d4865f"}, "Plan no encontrado"),
    ],
)
async def test_no_se_corrige_a_algo_que_no_vale(client, headers, datos, dice):
    aliado = await _aliado(client, headers, convenio=False)
    convenio = await _convenio(client, headers, aliado)
    resp = await _corregir(client, headers, convenio, **datos)
    assert resp.status_code in (404, 422) and dice in resp.text, resp.text


async def test_el_convenio_de_otro_aliado_no_se_toca_desde_este(client, headers):
    aliado, otro = [await _aliado(client, headers, n, convenio=False) for n in ("Uno", "Dos")]
    ajeno = {**await _convenio(client, headers, otro), "clinica_id": aliado["id"]}
    assert (await _corregir(client, headers, ajeno, cobertura_pct=1)).status_code == 404
    assert (await _terminar(client, headers, ajeno)).status_code == 404


# --- Terminar ------------------------------------------------------------------------------------


async def test_terminado_deja_de_servir_ya_y_no_se_deshace(
    client,
    db,
    headers,
    peludo,  # noqa: F811
):
    aliado = await _aliado(client, headers, convenio=False)
    convenio = await _convenio(client, headers, aliado)
    remision = (await _remitir(client, headers, aliado, peludo)).json()
    resp = await _terminar(client, headers, convenio)
    assert (resp.status_code, resp.json()["estado"]) == (200, "terminado")
    assert resp.json()["vigente_hasta"] == str(HOY)
    # Hoy mismo ya no se ofrece ni se remite.
    ofrece = await client.get(
        "/api/v1/aliadas/para-remitir",
        params={"ciudad": "Cali", "tipo_codigo": "atencion_aliada"},
        headers=headers,
    )
    assert ofrece.json() == []
    assert (await _remitir(client, headers, aliado, peludo)).status_code == 422
    # Lo ya emitido sigue valiendo: la clinica lo valida y lo reporta.
    await crear_usuario(db, "clinica@termina.co", Rol.ALIADA, clinica_aliada_id=UUID(aliado["id"]))
    clinica = await login(client, "clinica@termina.co")
    url = f"/api/v1/aliadas/mi-clinica/remisiones/{remision['codigo']}"
    assert (await client.get(url, headers=clinica)).json()["vigente"] is True
    reporte = {"fecha": str(HOY), "valor_atencion": "1000", "resumen": "Radiografia"}
    assert (await client.post(f"{url}/atencion", json=reporte, headers=clinica)).status_code == 200
    # No se deshace, ni corrigiendolo ni terminandolo otra vez.
    for resp in (
        await _corregir(client, headers, convenio, vigente_hasta=None),
        await _terminar(client, headers, convenio),
    ):
        assert (resp.status_code, resp.json()["detail"]) == (422, "Ese convenio ya terminó")
    # Si vuelve, se registra otro igual, y con el ya se remite.
    await _convenio(client, headers, aliado)
    assert (await _remitir(client, headers, aliado, peludo)).status_code == 201


async def test_uno_futuro_empieza_a_servir_solo(client, headers, monkeypatch):
    aliado = await _aliado(client, headers, convenio=False)
    await _convenio(client, headers, aliado, vigente_desde=str(MANANA))

    async def ofrece() -> list[str]:
        resp = await client.get(
            "/api/v1/aliadas/para-remitir",
            params={"ciudad": "Cali", "tipo_codigo": "atencion_aliada"},
            headers=headers,
        )
        return [a["nombre"] for a in resp.json()]

    assert await ofrece() == []
    monkeypatch.setattr("app.modules.aliadas.service.hoy", lambda: MANANA)
    assert await ofrece() == ["Vida Animal"]


async def test_uno_terminado_antes_de_empezar_nunca_llega_a_servir(client, headers, monkeypatch):
    aliado = await _aliado(client, headers, convenio=False)
    convenio = await _convenio(
        client,
        headers,
        aliado,
        vigente_desde=str(MANANA),
        vigente_hasta=str(HOY + timedelta(days=90)),
    )
    # Sin fin: no hubo un ultimo dia, y el que tenia escrito no lo seria.
    assert (await _terminar(client, headers, convenio)).json()["vigente_hasta"] is None
    monkeypatch.setattr("app.modules.aliadas.service.hoy", lambda: MANANA)
    ofrece = await client.get(
        "/api/v1/aliadas/para-remitir",
        params={"ciudad": "Cali", "tipo_codigo": "atencion_aliada"},
        headers=headers,
    )
    assert ofrece.json() == []
    assert (await _lista(client, headers, aliado))["Radiografía"]["estado"] == "terminado"
    for resp in (
        await _corregir(client, headers, convenio, cobertura_pct=1),
        await _terminar(client, headers, convenio),
    ):
        assert resp.status_code == 422


async def test_cada_convenio_dice_como_esta(client, headers):
    aliado = await _aliado(client, headers, convenio=False)
    await _convenio(client, headers, aliado, "Hoy")
    await _convenio(client, headers, aliado, "Ultimo dia", vigente_hasta=str(HOY))
    await _convenio(client, headers, aliado, "Futuro", vigente_desde=str(MANANA))
    await _convenio(
        client, headers, aliado, "Vencido", vigente_desde=str(AYER), vigente_hasta=str(AYER)
    )
    sin_empezar = await _convenio(client, headers, aliado, "Nunca", vigente_desde=str(MANANA))
    assert (await _terminar(client, headers, sin_empezar)).status_code == 200
    estados = {b: c["estado"] for b, c in (await _lista(client, headers, aliado)).items()}
    assert estados == {
        **{"Hoy": "vigente", "Ultimo dia": "vigente", "Futuro": "futuro"},
        **{"Vencido": "vencido", "Nunca": "terminado"},
    }


async def test_solo_administracion_corrige_y_termina(client, db, headers):
    aliado = await _aliado(client, headers, convenio=False)
    convenio = await _convenio(client, headers, aliado)
    for rol, espera in ((Rol.ATENCION_CLIENTE, 403), (Rol.ADMIN, 403), (Rol.ADMINISTRACION, 200)):
        await crear_usuario(db, f"{rol}@convenio.co", rol)
        sesion = await login(client, f"{rol}@convenio.co")
        resp = await _corregir(client, sesion, convenio, cobertura_pct=70)
        assert resp.status_code == espera, (rol, resp.text)
        assert (await _terminar(client, sesion, convenio)).status_code == espera, rol


async def test_la_tarifa_no_limita_lo_que_se_cubre(client, db, headers, peludo):  # noqa: F811
    """Es informativa, y la ventana lo dice, hasta que TIMU responda si hay una maxima (6.22-10)."""
    aliado = await _aliado(client, headers, convenio=False)
    await _convenio(client, headers, aliado, cobertura_pct=50, tarifa="1000")
    remision = (await _remitir(client, headers, aliado, peludo)).json()
    await crear_usuario(db, "clinica@tarifa.co", Rol.ALIADA, clinica_aliada_id=UUID(aliado["id"]))
    clinica = await login(client, "clinica@tarifa.co")
    resp = await client.post(
        f"/api/v1/aliadas/mi-clinica/remisiones/{remision['codigo']}/atencion",
        json={"fecha": str(HOY), "valor_atencion": "80000", "resumen": "Radiografia"},
        headers=clinica,
    )
    assert (resp.status_code, resp.json()["valor_cubierto"]) == (200, "40000.00")


# --- Repetidos -----------------------------------------------------------------------------------


async def test_no_hay_dos_convenios_iguales_a_la_vez(client, db, headers):
    aliado = await _aliado(client, headers, convenio=False)
    plan = await db.run_sync(fabricas.plan, "uno", 60_000, 1, None, [])
    plan_id = str(plan.id)
    await db.commit()
    await _convenio(client, headers, aliado, vigente_hasta=str(MANANA))
    repetido = await _convenio(client, headers, aliado, " radiografía ", estado=409)
    assert (
        repetido["detail"]
        == "Ya hay un convenio de Radiografía para todos los planes en esas fechas"
    )
    # Otro plan, otras fechas u otro beneficio, si.
    de_plan = await _convenio(client, headers, aliado, plan_id=plan_id)
    await _convenio(client, headers, aliado, vigente_desde=str(MANANA + timedelta(days=1)))
    eco = await _convenio(client, headers, aliado, "Ecografía")
    # Tampoco al corregirlo, y uno no choca consigo mismo.
    resp = await _corregir(client, headers, eco, beneficio="RADIOGRAFÍA", plan_id=plan_id)
    assert (resp.status_code, resp.json()["detail"]) == (
        409,
        "Ya hay un convenio de Radiografía para ese plan en esas fechas",
    )
    assert (await _corregir(client, headers, de_plan, cobertura_pct=10)).status_code == 200


async def test_la_base_tampoco_deja_dos_iguales_a_la_vez(client, db, headers):
    """Dos personas a la vez pasan la comprobacion de Python."""
    aliado = await _aliado(client, headers, convenio=False)
    await _convenio(client, headers, aliado)
    with pytest.raises(Exception, match="ex_convenios_aliadas_sin_repetir"):
        async with db.begin_nested():
            await db.execute(
                text(
                    "INSERT INTO convenios_aliadas (clinica_id, beneficio, cobertura_pct,"
                    " vigente_desde, activo) VALUES (:c, 'RADIOGRAFÍA', 10, :d, true)"
                ),
                {"c": aliado["id"], "d": HOY + timedelta(days=90)},
            )
    assert len((await db.scalars(select(ConvenioAliada))).all()) == 1


# --- Con cual se remite (6.22-08) ----------------------------------------------------------------


@pytest.mark.obligacion("6.22-08", parte="con qué convenio")
async def test_con_varios_convenios_hay_que_elegir(client, headers, peludo):  # noqa: F811
    """Una hospitalizacion salia con la cobertura de la radiografia: se aplicaba el primero."""
    aliado = await _aliado(client, headers, convenio=False)
    await _convenio(client, headers, aliado, cobertura_pct=80)
    hospital = await _convenio(client, headers, aliado, "Hospitalización", cobertura_pct=40)
    resp = await _remitir(client, headers, aliado, peludo)
    assert (resp.status_code, resp.json()["detail"]) == (
        422,
        "Vida Animal tiene 2 convenios que valen para ese plan: elige con cuál se remite",
    )
    # En una consulta el convenio no decide nada, y no se pregunta.
    assert (await _remitir(client, headers, aliado, peludo, "consulta_aliada")).status_code == 201
    resp = await client.post(
        "/api/v1/aliadas/remisiones",
        json={
            **{"clinica_id": aliado["id"], "mascota_id": peludo["mascota_id"]},
            **{"tipo_codigo": "atencion_aliada", "motivo": "Parvovirus"},
            "convenio_id": hospital["id"],
        },
        headers=headers,
    )
    assert (resp.json()["beneficio_aplicado"], resp.json()["cobertura_pct"]) == (
        "Hospitalización",
        40,
    )


@pytest.mark.obligacion("6.22-08", parte="con qué convenio")
async def test_el_de_su_plan_sustituye_al_general_del_mismo_beneficio(
    client,
    headers,
    peludo,  # noqa: F811
):
    aliado = await _aliado(client, headers, convenio=False)
    await _convenio(client, headers, aliado, cobertura_pct=10)
    await _convenio(
        client, headers, aliado, "radiografía", cobertura_pct=90, plan_id=str(peludo["plan_id"])
    )
    resp = await client.get(
        "/api/v1/aliadas/para-remitir",
        params={
            **{"ciudad": "Cali", "tipo_codigo": "atencion_aliada"},
            "mascota_id": peludo["mascota_id"],
        },
        headers=headers,
    )
    assert [c["cobertura_pct"] for c in resp.json()[0]["convenios"]] == [90]
    assert (await _remitir(client, headers, aliado, peludo)).json()["cobertura_pct"] == 90
