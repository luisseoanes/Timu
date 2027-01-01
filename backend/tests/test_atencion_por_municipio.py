"""6.5 La atencion segun el municipio (unidad 70, respuesta 63 de TIMU, oficial desde el
2026-12-05): donde no hay domicilio no se agenda en casa, y en la zona centrica se avisa."""

from datetime import date, datetime, time, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.core.tiempo import hoy
from app.modules.afiliaciones import documento
from app.modules.afiliaciones import service as afiliaciones
from app.modules.aliadas.models import ClinicaAliada, ConvenioAliada
from app.modules.cartera import contratos
from app.modules.catalogos import service as catalogos
from app.modules.catalogos.models import Ciudad
from app.modules.institucional import service as institucional
from app.modules.institucional.models import DatosTimu
from app.modules.planes import service as planes
from app.modules.servicios import service as servicios
from app.modules.servicios.models import Franja
from tests import fabricas

DIA = hoy() + timedelta(days=7)
API = "/api/v1/servicios"


def _hora(h: int, dia: date = DIA) -> str:
    return datetime.combine(dia, time(h)).isoformat()


async def _familia_en(db, ciudad: str, telefono: str):
    """Afiliada en `ciudad`, con agenda a domicilio y preventiva ese dia, y la de la clinica de
    TIMU en Medellin: la franja existe, asi que lo unico que puede impedir agendar es el modo
    del municipio."""
    datos = await db.scalar(select(DatosTimu))
    datos.clinica_ciudad = "Medellín"
    for modalidad in ("domiciliario", "preventivo", "clinico"):
        db.add(
            Franja(
                ciudad="Medellín" if modalidad == "clinico" else ciudad,
                modalidad=modalidad,
                dia_semana=DIA.weekday(),
                hora_inicio=time(8),
                hora_fin=time(12),
                capacidad=3,
            )
        )
    familia, _ = await fabricas.afiliada(db, hoy(), ciudad=ciudad, telefono=telefono)
    await db.commit()
    return str(familia.id), str(familia.mascotas[0].id)


async def _elegibilidad(client, headers, familia: str, tipo: str) -> dict:
    resp = await client.get(
        f"{API}/elegibilidad",
        params={"familia_id": familia, "tipo_codigo": tipo, "para": _hora(9)},
        headers=headers,
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


def _aviso(s, ciudad: str) -> str | None:
    """El aviso a la familia, como lo arman el portal, el bot, el registro y el contrato."""
    return catalogos.atencion_en_casa_de(s, ciudad, institucional.ciudad_de_la_clinica(s))


# Respuesta 67 de TIMU (unidad 72a, textos decididos con el usuario el 2026-12-10).
CON_LA_CLINICA = (
    "En Girardota no tenemos atención a domicilio, lo que tu plan da en casa se atiende en una"
    " veterinaria cerca de ti, por reembolso (antes de ir, escríbenos para autorizarlo). Si"
    " prefieres, puedes agendar la consulta en nuestra clínica de Medellín."
)
MOTIVO_CON_LA_CLINICA = (
    "En Girardota no hay atención a domicilio, lo que el plan da en casa se atiende por"
    " reembolso, que el equipo autoriza antes de ir a la veterinaria, o con una consulta en la"
    " clínica de TIMU en Medellín"
)
SOLO_REEMBOLSO = (
    "En Barbosa no tenemos atención a domicilio: lo que tu plan da en casa se atiende en una"
    " veterinaria cerca de ti, por reembolso. Antes de ir, escríbenos para autorizarlo."
)
MOTIVO_SOLO_REEMBOLSO = (
    "En Barbosa no hay atención a domicilio: lo que el plan da en casa se atiende por reembolso,"
    " que Atención al Afiliado autoriza antes de ir a la veterinaria"
)


@pytest.mark.obligacion("6.5-06", parte="la atención según el municipio")
async def test_sin_domicilio_el_aviso_ofrece_la_consulta_en_la_clinica(
    client: AsyncClient, db, headers
):
    """Respuesta 67: en Girardota y Barbosa es en general por reembolso, pero quien quiera puede ir
    a consulta a la clinica de TIMU. Lo dicen el aviso a la familia (portal, web, bot y contrato)
    y el motivo que ve el equipo al intentar agendar en casa."""
    familia, _ = await _familia_en(db, "Girardota", "+573001000105")
    assert await db.run_sync(_aviso, "Girardota") == CON_LA_CLINICA
    respuesta = await _elegibilidad(client, headers, familia, "consulta_domiciliaria")
    assert MOTIVO_CON_LA_CLINICA in respuesta["motivos"], respuesta


@pytest.mark.obligacion("6.5-06", parte="la atención según el municipio")
async def test_sin_la_clinica_el_aviso_solo_dice_el_reembolso(client: AsyncClient, db, headers):
    """Problema de diseno 16: la clinica solo se ofrece si su municipio va a ella y se sabe donde
    esta. Si no, el aviso dice solo el reembolso, como antes."""
    familia, _ = await _familia_en(db, "Barbosa", "+573001000106")
    barbosa = await db.scalar(select(Ciudad).where(Ciudad.nombre == "Barbosa"))
    barbosa.a_la_clinica = False
    await db.commit()
    assert await db.run_sync(_aviso, "Barbosa") == SOLO_REEMBOLSO
    respuesta = await _elegibilidad(client, headers, familia, "consulta_domiciliaria")
    assert MOTIVO_SOLO_REEMBOLSO in respuesta["motivos"], respuesta

    # Va a la clinica, pero los Datos de TIMU no dicen en que ciudad esta.
    barbosa.a_la_clinica = True
    (await db.scalar(select(DatosTimu))).clinica_ciudad = None
    await db.commit()
    assert await db.run_sync(_aviso, "Barbosa") == SOLO_REEMBOLSO
    respuesta = await _elegibilidad(client, headers, familia, "consulta_domiciliaria")
    assert MOTIVO_SOLO_REEMBOLSO in respuesta["motivos"], respuesta


@pytest.mark.obligacion("6.5-06", parte="la atención según el municipio")
async def test_sin_domicilio_no_se_agenda_en_casa_aunque_haya_agenda(
    client: AsyncClient, db, headers
):
    """Girardota: con una franja a domicilio creada, hoy se agendaba. Ni la consulta domiciliaria
    ni los preventivos, que tambien van a casa; el motivo dice que es por reembolso."""
    familia, mascota = await _familia_en(db, "Girardota", "+573001000101")
    for tipo in ("consulta_domiciliaria", "vacunacion"):
        respuesta = await _elegibilidad(client, headers, familia, tipo)
        assert respuesta["elegible"] is False
        assert any(
            "En Girardota no hay atención a domicilio" in m and "reembolso" in m
            for m in respuesta["motivos"]
        ), respuesta
    resp = await client.post(
        API,
        json={
            "familia_id": familia,
            "mascota_id": mascota,
            "tipo_codigo": "consulta_domiciliaria",
            "inicio": _hora(9),
        },
        headers=headers,
    )
    assert resp.status_code == 422
    assert "no hay atención a domicilio" in resp.json()["detail"]


@pytest.mark.obligacion("6.5-06", parte="la atención según el municipio")
async def test_sin_domicilio_se_agenda_lo_que_no_va_a_casa(client: AsyncClient, db, headers):
    familia, mascota = await _familia_en(db, "Barbosa", "+573001000102")
    respuesta = await _elegibilidad(client, headers, familia, "consulta_clinica")
    assert (respuesta["elegible"], respuesta["motivos"]) == (True, [])
    assert (respuesta["avisos"], respuesta["en_su_lugar"]) == ([], None)
    resp = await client.post(
        API,
        json={
            "familia_id": familia,
            "mascota_id": mascota,
            "tipo_codigo": "consulta_clinica",
            "inicio": _hora(9),
        },
        headers=headers,
    )
    assert resp.status_code == 201, resp.text


@pytest.mark.obligacion("6.5-06", parte="la atención según el municipio")
async def test_en_la_zona_centrica_se_agenda_con_un_aviso(client: AsyncClient, db, headers):
    """Copacabana: qué es la zona céntrica lo juzga quien agenda (decidido el 2026-12-05), así
    que no bloquea: avisa, en casa sí y en la clínica no."""
    familia, mascota = await _familia_en(db, "Copacabana", "+573001000103")
    respuesta = await _elegibilidad(client, headers, familia, "consulta_domiciliaria")
    assert respuesta["elegible"] is True and respuesta["motivos"] == []
    assert respuesta["avisos"] == [
        "En Copacabana se va a domicilio solo en la zona céntrica y con cita programada: "
        "confirma que la dirección está allí."
    ]
    clinica = await _elegibilidad(client, headers, familia, "consulta_clinica")
    assert clinica["avisos"] == []
    resp = await client.post(
        API,
        json={
            "familia_id": familia,
            "mascota_id": mascota,
            "tipo_codigo": "consulta_domiciliaria",
            "inicio": _hora(9),
        },
        headers=headers,
    )
    assert resp.status_code == 201, resp.text


async def test_a_domicilio_ni_bloquea_ni_avisa(client: AsyncClient, db, headers):
    familia, _ = await _familia_en(db, "Medellín", "+573001000104")
    respuesta = await _elegibilidad(client, headers, familia, "consulta_domiciliaria")
    assert (respuesta["elegible"], respuesta["motivos"]) == (True, [])
    assert (respuesta["avisos"], respuesta["en_su_lugar"]) == ([], None)


_EN_LA_CLINICA = "La consulta médica es a domicilio o en nuestra clínica de Medellín."


@pytest.mark.obligacion("6.5-06", parte="la atención según el municipio")
@pytest.mark.parametrize(
    ("ciudad", "aliada", "dice"),
    [
        ("Medellín", None, _EN_LA_CLINICA),
        ("Envigado", "Envigado", _EN_LA_CLINICA),
        (
            "Bogotá",
            "Bogotá",
            "La consulta médica es a domicilio o en una clínica aliada. La de la clínica aliada se"
            " pide antes a TIMU, que la gestiona.",
        ),
        ("Bogotá", None, "La consulta médica es a domicilio."),
        ("Girardota", None, "En Girardota no tenemos atención a domicilio"),
        ("Copacabana", None, "En Copacabana vamos a domicilio solo en la zona céntrica"),
    ],
)
async def test_el_contrato_dice_donde_se_atiende_en_el_municipio(
    db, monkeypatch, almacenamiento, ciudad, aliada, dice
):
    """Respuestas 63, 67 y 68 de TIMU. Decia «según tu municipio» en un contrato que sabe cual es, y
    en Bogota, nada de la clinica aliada ni de que se pide a TIMU."""
    recibido: dict = {}
    original = documento.generar_contrato
    monkeypatch.setattr(
        documento, "generar_contrato", lambda **kw: (recibido.update(kw), original(**kw))[1]
    )
    datos = await db.scalar(select(DatosTimu))
    datos.clinica_ciudad = "Medellín"
    if aliada:
        clinica = ClinicaAliada(nombre="Clínica Norte", ciudad=aliada, tipos=["clinica"])
        db.add(clinica)
        await db.flush()
        db.add(
            ConvenioAliada(
                clinica_id=clinica.id,
                beneficio="Consulta",
                cobertura_pct=80,
                vigente_desde=hoy() - timedelta(days=1),
            )
        )
    familia, contrato = await fabricas.afiliada(db, hoy(), ciudad=ciudad)
    linea = (await db.run_sync(contratos.lineas, contrato))[0]
    plan = await db.run_sync(planes.obtener, linea.plan_id)
    await db.run_sync(lambda s: afiliaciones._documento(s, contrato, familia, [plan]))
    assert recibido["donde"].startswith(dice)


async def test_sin_consulta_en_el_plan_el_contrato_no_dice_donde_se_presta(db):
    datos = await db.scalar(select(DatosTimu))
    datos.clinica_ciudad = "Medellín"
    plan = await db.run_sync(
        fabricas.plan, "solo_vacunas", beneficios=[{"beneficio_codigo": "vacunacion"}]
    )
    donde = lambda ciudad: db.run_sync(servicios.donde_se_atiende, ciudad, [plan])  # noqa: E731
    assert await donde("Medellín") is None
    # Las vacunas van a casa: donde no hay domicilio hay que decirlo igual.
    assert (await donde("Girardota")).startswith("En Girardota no tenemos atención a domicilio")
