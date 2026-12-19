"""Catalogos: el modo de atencion de cada municipio (unidad 70, respuesta 63 de TIMU)."""

from datetime import datetime, time, timedelta

import pytest
from httpx import AsyncClient

from app.core.enums import Rol
from app.core.tiempo import ZONA_NEGOCIO, ahora, hoy
from app.modules.servicios.models import Servicio
from app.modules.servicios.service import PENDIENTES
from tests import fabricas
from tests.conftest import login

API = "/api/v1/catalogos"


@pytest.mark.obligacion("6.5-06", parte="la atención según el municipio")
async def test_cada_ciudad_dice_su_modo_de_atencion(client: AsyncClient, headers):
    ciudades = (await client.get(f"{API}/ciudades", headers=headers)).json()
    modos = {c["nombre"]: c["modo_atencion"] for c in ciudades}
    assert modos["Girardota"] == modos["Barbosa"] == "sin_domicilio"
    assert modos["Copacabana"] == "zona_centrica"
    assert modos["Medellín"] == modos["Bogotá"] == "a_domicilio"


@pytest.mark.obligacion("6.5-06", parte="la atención según el municipio")
async def test_administracion_cambia_el_modo_de_un_municipio(client: AsyncClient, headers):
    resp = await client.patch(
        f"{API}/ciudades/05308/modo", json={"modo_atencion": "a_domicilio"}, headers=headers
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["ciudad"]["modo_atencion"] == "a_domicilio"
    ciudades = (await client.get(f"{API}/ciudades", headers=headers)).json()
    assert next(c for c in ciudades if c["nombre"] == "Girardota")["modo_atencion"] == (
        "a_domicilio"
    )


async def test_solo_administracion_cambia_el_modo(client: AsyncClient, equipo):
    cabeceras = await login(client, equipo[Rol.ADMINISTRACION].email)
    resp = await client.patch(
        f"{API}/ciudades/05308/modo", json={"modo_atencion": "a_domicilio"}, headers=cabeceras
    )
    assert resp.status_code == 403


async def test_un_modo_que_no_existe_no_se_guarda(client: AsyncClient, headers):
    resp = await client.patch(
        f"{API}/ciudades/05308/modo", json={"modo_atencion": "a_veces"}, headers=headers
    )
    assert resp.status_code == 422
    resp = await client.patch(
        f"{API}/ciudades/99999/modo", json={"modo_atencion": "a_domicilio"}, headers=headers
    )
    assert resp.status_code == 404


@pytest.mark.obligacion("6.5-06", parte="la atención según el municipio")
async def test_al_cambiar_el_modo_dice_cuantas_visitas_en_casa_quedan_agendadas(
    client: AsyncClient, db, headers
):
    """Decidido con el usuario el 2026-12-06 (D4): cambiar el modo no cancela ni reprograma lo
    agendado; Administracion ve cuantas visitas en casa quedan, para que Operaciones decida.
    Cuentan las que van a casa (consulta domiciliaria y preventivos) y siguen pendientes; no
    las de la clinica, ni las canceladas o completadas, ni las de otro municipio. Administracion
    no lee los servicios (configura y no opera): lo cuenta una funcion de la base."""
    familia, _ = await fabricas.afiliada(db, hoy(), ciudad="Girardota")
    otra, _ = await fabricas.afiliada(db, hoy(), ciudad="Copacabana", telefono="+573001112234")
    manana = datetime.combine(hoy() + timedelta(days=1), time(10), ZONA_NEGOCIO)

    def servicio(f, codigo: str, modalidad: str, estado: str) -> None:
        db.add(
            Servicio(
                familia_id=f.id,
                mascota_id=f.mascotas[0].id,
                tipo_codigo=codigo,
                tipo=modalidad,
                estado=estado,
                ciudad=f.ciudad,
                programado_para=manana,
                termina_en=manana + timedelta(minutes=45),
                motivo_estado="Prueba" if estado == "cancelado" else None,
                confirmado_en=ahora() if estado == "confirmado" else None,
                confirmado_medio="portal" if estado == "confirmado" else None,
            )
        )

    for estado in PENDIENTES:
        servicio(familia, "consulta_domiciliaria", "domiciliario", estado)
    servicio(familia, "vacunacion", "preventivo", "agendado")
    servicio(familia, "consulta_clinica", "clinico", "agendado")
    servicio(familia, "consulta_domiciliaria", "domiciliario", "cancelado")
    servicio(familia, "consulta_domiciliaria", "domiciliario", "completado")
    servicio(otra, "consulta_domiciliaria", "domiciliario", "agendado")
    await db.commit()

    resp = await client.patch(
        f"{API}/ciudades/05308/modo", json={"modo_atencion": "sin_domicilio"}, headers=headers
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["visitas_en_casa_agendadas"] == len(PENDIENTES) + 1


async def test_cada_ciudad_dice_si_sus_familias_van_a_la_clinica(client: AsyncClient, headers):
    ciudades = (await client.get(f"{API}/ciudades", headers=headers)).json()
    van = {c["nombre"]: c["a_la_clinica"] for c in ciudades}
    assert van["Medellín"] and van["Envigado"] and van["Girardota"]
    assert van["Bogotá"] is False


async def test_administracion_dice_que_municipios_van_a_la_clinica(
    client: AsyncClient, headers, equipo
):
    resp = await client.patch(
        f"{API}/ciudades/11001/clinica", json={"a_la_clinica": True}, headers=headers
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["a_la_clinica"] is True
    administracion = await login(client, equipo[Rol.ADMINISTRACION].email)
    resp = await client.patch(
        f"{API}/ciudades/11001/clinica", json={"a_la_clinica": False}, headers=administracion
    )
    assert resp.status_code == 403
