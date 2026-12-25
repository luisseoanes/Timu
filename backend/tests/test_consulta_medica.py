"""6.5-06 La consulta medica es una sola del plan (respuesta 68 de TIMU, unidad 72b): la gasta cada
consulta, en casa, en la clinica o en una aliada, y lo dicen igual el agendamiento, el portal, la
ficha de la familia y el contrato."""

from datetime import datetime, time

import pytest
from httpx import AsyncClient
from sqlalchemy import select, text, update

from app.core.enums import Rol
from app.core.tiempo import ZONA_NEGOCIO, hoy, mes_en_palabras
from app.modules.catalogos import service as catalogos
from app.modules.catalogos.models import TipoServicioCatalogo
from app.modules.familias.models import Familia
from app.modules.institucional.models import DatosTimu
from app.modules.planes import service as planes
from app.modules.planes.models import Plan
from app.modules.portal import service as portal
from app.modules.servicios import service as servicios
from app.modules.servicios.models import Servicio
from tests import fabricas
from tests.conftest import login

GASTADO = f" ya gastó el cupo de Consulta médica de {mes_en_palabras(hoy())} (1 por mes)"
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
        [motivo] = await _motivos(db, familia, codigo)
        assert motivo.endswith(GASTADO)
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
    """Lo que dice la pagina del plan: «A domicilio, en nuestra clínica o en una clínica aliada,
    según tu municipio.»"""
    familia = await _afiliada(db, ciudad=ciudad)
    assert (await _motivos(db, familia, "consulta_domiciliaria") == []) is a_domicilio
    assert (await _motivos(db, familia, "consulta_clinica") == []) is en_la_clinica
    assert await _motivos(db, familia, "consulta_aliada") == []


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


# --- Parte 2: el administrador elige lo que gasta cada tipo ------------------------------------


@pytest.mark.obligacion("6.5-06", parte="qué beneficio gasta cada tipo")
async def test_el_administrador_cambia_lo_que_gasta_un_tipo_y_queda_en_la_auditoria(
    client: AsyncClient, db, headers, equipo
):
    """Desde que lo guarda, el cupo se cuenta asi, tambien con lo ya agendado."""
    familia = await _afiliada(db)
    await _usa(db, familia, "consulta_domiciliaria")
    assert await _motivos(db, familia, "control_post") == [
        "El plan Plan con_consulta no incluye Control post atención"
    ]
    await db.commit()
    resp = await client.patch(
        "/api/v1/catalogos/tipos-servicio/control_post/beneficio",
        json={"beneficio_codigo": "consulta_medica"},
        headers=headers,
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["beneficio_codigo"] == "consulta_medica"
    [motivo] = await _motivos(db, familia, "control_post")
    assert motivo.endswith(GASTADO)
    cambio = (
        await db.execute(
            text(
                "SELECT a.cambios, u.email FROM auditoria a JOIN usuarios u ON u.id = a.usuario_id"
                " WHERE a.entidad = 'tipos_servicio' AND a.accion = 'editar'"
            )
        )
    ).one()
    assert cambio.cambios == {"beneficio_codigo": ["control_post", "consulta_medica"]}
    assert cambio.email == equipo[Rol.ADMIN].email


async def test_lo_que_gasta_un_tipo_tiene_que_existir(client: AsyncClient, headers):
    url = "/api/v1/catalogos/tipos-servicio/{}/beneficio"
    otro = await client.patch(
        url.format("control_post"), json={"beneficio_codigo": "peluqueria"}, headers=headers
    )
    assert otro.status_code == 404
    assert "peluqueria" in otro.json()["detail"]
    sin_tipo = await client.patch(
        url.format("no_existe"), json={"beneficio_codigo": "consulta_medica"}, headers=headers
    )
    assert sin_tipo.status_code == 404


async def test_solo_el_administrador_de_la_plataforma_cambia_lo_que_gasta(
    client: AsyncClient, equipo
):
    cabeceras = await login(client, equipo[Rol.ADMINISTRACION].email)
    resp = await client.patch(
        "/api/v1/catalogos/tipos-servicio/control_post/beneficio",
        json={"beneficio_codigo": "consulta_medica"},
        headers=cabeceras,
    )
    assert resp.status_code == 403


@pytest.mark.obligacion("6.5-06", parte="qué beneficio gasta cada tipo")
async def test_un_plan_sin_el_beneficio_deja_de_cubrir_el_tipo_y_el_otro_se_sigue_mostrando(
    client: AsyncClient, db, headers
):
    """Lo que avisa la ventana de Configuracion antes de guardar. El plan da la consulta medica y la
    atencion en clinica aliada, y no el control: la atencion en aliada pasa a gastar el control."""
    familia = await _afiliada(db)
    assert await _motivos(db, familia, "atencion_aliada") == []
    await db.commit()
    resp = await client.patch(
        "/api/v1/catalogos/tipos-servicio/atencion_aliada/beneficio",
        json={"beneficio_codigo": "control_post"},
        headers=headers,
    )
    assert resp.status_code == 200, resp.text
    assert await _motivos(db, familia, "atencion_aliada") == [
        "El plan Plan con_consulta no incluye Atención en clínica aliada"
    ]
    # Ningun tipo gasta ya la atencion en clinica aliada, y el plan la sigue diciendo.
    plan = await db.scalar(select(Plan).where(Plan.codigo == "con_consulta"))
    [publico] = await db.run_sync(planes.publicos, [plan])
    aliada = next(b for b in publico["beneficios"] if b["beneficio_codigo"] == "atencion_aliada")
    assert (aliada["texto"], aliada["modalidades"]) == ("2 al año", [])
