"""6.5 La agenda de la clinica de TIMU (2026-12-08): la consulta en la clinica se agenda con las
franjas de la ciudad de la clinica (Datos de TIMU), no con las de la familia, y la usan las
familias de los municipios que van a ella. Antes, una familia de Envigado no veia sus cupos, y
crearlos en cada municipio repartia la capacidad de una sola clinica en varios contadores."""

from datetime import datetime, time, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.core.tiempo import hoy
from app.modules.institucional.models import DatosTimu
from app.modules.servicios.models import Franja
from tests import fabricas

DIA = hoy() + timedelta(days=7)


def _hora(h: int) -> str:
    return datetime.combine(DIA, time(h)).isoformat()


async def _clinica(db, ciudad: str | None = "Medellín", capacidad: int = 1) -> None:
    """La clinica de TIMU en `ciudad`, con una franja de 8 a 12 el dia de la prueba."""
    datos = await db.scalar(select(DatosTimu))
    datos.clinica_ciudad = ciudad
    db.add(
        Franja(
            ciudad="Medellín",
            modalidad="clinico",
            dia_semana=DIA.weekday(),
            hora_inicio=time(8),
            hora_fin=time(12),
            capacidad=capacidad,
        )
    )
    await db.flush()


async def _familia(db, ciudad: str, telefono: str) -> tuple[str, str]:
    familia, _ = await fabricas.afiliada(db, hoy(), ciudad=ciudad, telefono=telefono)
    await db.commit()
    return str(familia.id), str(familia.mascotas[0].id)


async def _agendar(client, headers, familia: tuple[str, str], hora: int = 9):
    return await client.post(
        "/api/v1/servicios",
        json={
            "familia_id": familia[0],
            "mascota_id": familia[1],
            "tipo_codigo": "consulta_clinica",
            "inicio": _hora(hora),
        },
        headers=headers,
    )


async def _elegibilidad(client, headers, familia: tuple[str, str]) -> dict:
    resp = await client.get(
        "/api/v1/servicios/elegibilidad",
        params={"familia_id": familia[0], "tipo_codigo": "consulta_clinica", "para": _hora(9)},
        headers=headers,
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


@pytest.mark.obligacion("6.5-12")
@pytest.mark.obligacion("6.5-10", parte="los huecos de la agenda de TIMU")
async def test_una_familia_de_envigado_agenda_en_la_clinica_de_medellin(
    client: AsyncClient, db, headers
):
    """La agenda es la de la clinica: Envigado ve sus cupos, y una sola capacidad para todos."""
    await _clinica(db, capacidad=1)
    envigado = await _familia(db, "Envigado", "+573001000201")
    medellin = await _familia(db, "Medellín", "+573001000202")
    cupos = (
        await client.get(
            "/api/v1/agenda/disponibilidad",
            params={"fecha": str(DIA), "ciudad": "Envigado", "tipo_codigo": "consulta_clinica"},
            headers=headers,
        )
    ).json()
    assert len(cupos) == 8  # 08:00-12:00 en bloques de 30 minutos
    resp = await _agendar(client, headers, envigado)
    assert resp.status_code == 201, resp.text
    assert resp.json()["ciudad"] == "Envigado"  # el servicio sigue siendo de su municipio
    # El mismo horario ya no tiene cupo para nadie: la clinica es una sola.
    otra = await _agendar(client, headers, medellin)
    assert otra.status_code == 422
    assert "cupo" in otra.json()["detail"]


@pytest.mark.obligacion("6.5-12")
@pytest.mark.obligacion("6.5-10", parte="los huecos de la agenda de TIMU")
async def test_quien_no_va_a_la_clinica_no_la_ve_y_sabe_por_que(client: AsyncClient, db, headers):
    """Un municipio que no va a la clinica de TIMU no ve sus horarios y el motivo lo dice. Bogota
    lo era de forma provisional; TIMU respondio el 2026-12-10 (67) que alli se atiende en una
    clinica aliada, y lo que se le propone entonces es la unidad 72."""
    await _clinica(db)
    bogota = await _familia(db, "Bogotá", "+573001000203")
    respuesta = await _elegibilidad(client, headers, bogota)
    assert respuesta["elegible"] is False
    assert (
        "Las familias de Bogotá no tienen consulta en la clínica de TIMU" in (respuesta["motivos"])
    )
    cupos = (
        await client.get(
            "/api/v1/agenda/disponibilidad",
            params={"fecha": str(DIA), "ciudad": "Bogotá", "tipo_codigo": "consulta_clinica"},
            headers=headers,
        )
    ).json()
    assert cupos == []
    assert (await _agendar(client, headers, bogota)).status_code == 422


async def test_sin_la_ciudad_de_la_clinica_no_se_agenda_en_ella(client: AsyncClient, db, headers):
    """Si Administracion no ha escrito donde esta la clinica, no se adivina."""
    await _clinica(db, ciudad=None)
    envigado = await _familia(db, "Envigado", "+573001000204")
    respuesta = await _elegibilidad(client, headers, envigado)
    assert respuesta["elegible"] is False
    assert any("no tiene ciudad en los Datos de TIMU" in m for m in respuesta["motivos"]), respuesta
