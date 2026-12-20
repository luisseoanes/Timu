"""6.5-06 La consulta medica es una sola del plan (respuesta 68 de TIMU, unidad 72b): la gasta cada
consulta, en casa, en la clinica o en una aliada, y lo dicen igual el agendamiento, el portal, la
ficha de la familia y el contrato."""

from datetime import datetime, time

import pytest
from httpx import AsyncClient
from sqlalchemy import select, update

from app.core.tiempo import ZONA_NEGOCIO, hoy
from app.modules.catalogos import service as catalogos
from app.modules.catalogos.models import TipoServicioCatalogo
from app.modules.familias.models import Familia
from app.modules.institucional.models import DatosTimu
from app.modules.portal import service as portal
from app.modules.servicios import service as servicios
from app.modules.servicios.models import Servicio
from tests import fabricas

CONSULTAS = {
    "consulta_domiciliaria": "domiciliario",
    "consulta_clinica": "clinico",
    "consulta_aliada": "aliada",
}


async def _afiliada(db, cupo: int = 1, ciudad: str = "Medellín") -> Familia:
    """Sin decir otra cosa, de Medellin, donde hay de las tres consultas, con `cupo`
    consultas medicas al mes."""
    datos = await db.scalar(select(DatosTimu))
    datos.clinica_ciudad = "Medellín"
    plan = await db.run_sync(
        fabricas.plan,
        "con_consulta",
        beneficios=[
            {"beneficio_codigo": "consulta_medica", "cupo": cupo, "periodo_cupo": "mensual"},
            {"beneficio_codigo": "atencion_aliada", "cupo": 2},
        ],
    )
    familia, _ = await fabricas.afiliada(db, hoy(), plan, ciudad=ciudad)
    return familia


async def _usa(db, familia: Familia, tipo: str, estado: str = "agendado") -> None:
    db.add(
        Servicio(
            familia_id=familia.id,
            mascota_id=familia.mascotas[0].id,
            tipo_codigo=tipo,
            tipo=CONSULTAS.get(tipo, "aliada"),
            estado=estado,
            motivo_estado="Prueba" if estado == "cancelado" else None,
            ciudad=familia.ciudad,
            programado_para=datetime.combine(hoy(), time(10), ZONA_NEGOCIO),
        )
    )
    await db.flush()


async def _motivos(db, familia: Familia, codigo: str) -> list[str]:
    tipo = await db.run_sync(servicios.tipo_servicio, codigo)
    resultado = await db.run_sync(servicios.elegibilidad, familia, familia.mascotas[0], tipo)
    return resultado.motivos


@pytest.mark.obligacion("6.5-06", parte="un solo cupo de consultas médicas")
@pytest.mark.parametrize("usada", CONSULTAS)
async def test_cada_consulta_gasta_el_cupo_de_todas(db, usada: str):
    """Usada una por cualquier canal, la del mes ya no esta por ninguno."""
    familia = await _afiliada(db)
    for codigo in CONSULTAS:
        assert await _motivos(db, familia, codigo) == []
    await _usa(db, familia, usada)
    for codigo in CONSULTAS:
        assert await _motivos(db, familia, codigo) == [
            "Se agoto el cupo de Consulta médica (1 por mes)"
        ]
    # Lo demas de una aliada (la hospitalizacion) es otro beneficio.
    assert await _motivos(db, familia, "atencion_aliada") == []


@pytest.mark.obligacion("6.5-06", parte="un solo cupo de consultas médicas")
async def test_la_consulta_cancelada_devuelve_el_cupo_y_la_hospitalizacion_no_lo_gasta(db):
    familia = await _afiliada(db)
    await _usa(db, familia, "consulta_clinica", "cancelado")
    await _usa(db, familia, "atencion_aliada")
    assert await _motivos(db, familia, "consulta_domiciliaria") == []


@pytest.mark.obligacion("6.5-06", parte="un solo cupo de consultas médicas")
async def test_el_portal_y_la_ficha_dicen_una_sola_consulta_medica(db):
    familia = await _afiliada(db, cupo=2)
    await _usa(db, familia, "consulta_domiciliaria")
    await _usa(db, familia, "consulta_clinica")
    plan = await db.run_sync(portal.plan, familia)
    [consulta] = [
        b for b in plan["mascotas"][0]["beneficios"] if b["beneficio_codigo"] == "consulta_medica"
    ]
    assert (consulta["nombre"], consulta["usados"], consulta["disponibles"]) == (
        "Consulta médica",
        2,
        0,
    )
    resumen = await db.run_sync(servicios.resumen, familia, hoy(), hoy())
    assert {(c.nombre, c.usados) for c in resumen.cupos} == {
        ("Consulta médica", 2),
        ("Atención en clínica aliada", 0),
    }


@pytest.mark.obligacion("6.5-06", parte="la atención según el municipio")
@pytest.mark.parametrize(
    ("ciudad", "a_domicilio", "en_la_clinica"),
    [("Medellín", True, True), ("Bogotá", True, False), ("Girardota", False, True)],
)
async def test_la_consulta_es_a_domicilio_o_en_la_clinica_segun_el_municipio(
    db, ciudad: str, a_domicilio: bool, en_la_clinica: bool
):
    """Lo que dice la pagina del plan: «A domicilio o en nuestra clínica, según tu municipio.»"""
    familia = await _afiliada(db, ciudad=ciudad)
    assert (await _motivos(db, familia, "consulta_domiciliaria") == []) is a_domicilio
    assert (await _motivos(db, familia, "consulta_clinica") == []) is en_la_clinica


async def test_el_catalogo_dice_que_gasta_cada_tipo(client: AsyncClient, headers):
    tipos = (await client.get("/api/v1/catalogos/tipos-servicio", headers=headers)).json()
    gasta = {t["codigo"]: t["beneficio_codigo"] for t in tipos}
    assert {c for c, b in gasta.items() if b == "consulta_medica"} == set(CONSULTAS)
    assert gasta["atencion_aliada"] == "atencion_aliada"
    beneficios = (await client.get("/api/v1/catalogos/beneficios", headers=headers)).json()
    assert {b["codigo"] for b in beneficios} == set(gasta.values())


async def test_recargar_el_catalogo_no_cambia_lo_que_gasta_un_tipo(db):
    """El catalogo se recarga en cada despliegue: lo que decidio el administrador se queda."""
    await db.execute(
        update(TipoServicioCatalogo)
        .where(TipoServicioCatalogo.codigo == "control_post")
        .values(beneficio_codigo="consulta_medica")
    )
    await db.run_sync(catalogos.cargar)
    assert (
        await db.scalar(
            select(TipoServicioCatalogo.beneficio_codigo).where(
                TipoServicioCatalogo.codigo == "control_post"
            )
        )
        == "consulta_medica"
    )
