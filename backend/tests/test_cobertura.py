"""6.5-06 y 6.5-07 La cobertura del plan (problema de diseno 12, unidad 13): una sola respuesta por
peludo, beneficio y fecha. El cupo se cuenta en el mes o en el ano de la cita, no en el de hoy, y lo
dicen igual el agendamiento, la reprogramacion, el portal y la ficha de la familia."""

from datetime import date, datetime, time, timedelta
from uuid import UUID

import pytest
from httpx import AsyncClient
from sqlalchemy import create_engine, select, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import nuevo_id
from app.core.enums import EstadoServicio, Rol
from app.core.tiempo import ZONA_NEGOCIO, ahora, fecha_cercana_en_palabras, hoy
from app.modules.afiliaciones import ciclo
from app.modules.cartera import contratos
from app.modules.cartera import service as cartera
from app.modules.cartera.models import AfiliacionMascota, PeriodoSinCobertura
from app.modules.cartera.periodos import sumar_meses
from app.modules.familias.models import Mascota
from app.modules.familias.schemas import MascotaCreate
from app.modules.portal import service as portal
from app.modules.servicios import cobertura
from app.modules.servicios import service as servicios
from app.modules.servicios.models import Franja, Servicio
from tests import fabricas
from tests.conftest import URL_APP_SYNC, crear_usuario

CONSULTA = "consulta_domiciliaria"
_MESES = (
    "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre"
).split()


def _mes(n: int) -> date:
    """El dia 10 de dentro de `n` meses: siempre futuro y nunca del mes en curso."""
    total = hoy().year * 12 + hoy().month - 1 + n
    return date(total // 12, total % 12 + 1, 10)


def _a_las(dia: date, hora: int = 9) -> datetime:
    return datetime.combine(dia, time(hora), ZONA_NEGOCIO)


@pytest.fixture
async def agenda(db):
    """Franjas todos los dias: las citas de estas pruebas caen en meses distintos."""
    for dia_semana in range(7):
        db.add(
            Franja(
                ciudad="Cali",
                modalidad="domiciliario",
                dia_semana=dia_semana,
                hora_inicio=time(8),
                hora_fin=time(18),
                capacidad=5,
            )
        )
    await db.flush()


async def _afiliada(db, cupo: int | None = 1, periodo: str = "mensual", **kwargs):
    plan = await db.run_sync(
        fabricas.plan,
        "con_cupo",
        beneficios=[{"beneficio_codigo": "consulta_medica", "cupo": cupo, "periodo_cupo": periodo}],
    )
    return await fabricas.afiliada(db, hoy(), plan, **kwargs)


async def _afiliada_otra(db):
    """Otra familia con el mismo plan que `_afiliada`, de una consulta al mes."""
    plan = await db.run_sync(
        fabricas.plan,
        "otro_con_cupo",
        beneficios=[{"beneficio_codigo": "consulta_medica", "cupo": 1, "periodo_cupo": "mensual"}],
    )
    return await fabricas.afiliada(db, hoy(), plan, telefono="+573109990031")


async def _usa(db, familia, cuando: datetime, estado: str = "agendado") -> Servicio:
    """Una consulta ya registrada en esa fecha, sin pasar por la agenda."""
    servicio = Servicio(
        familia_id=familia.id,
        mascota_id=familia.mascotas[0].id,
        tipo_codigo=CONSULTA,
        tipo="domiciliario",
        estado=estado,
        ciudad=familia.ciudad,
        programado_para=cuando,
    )
    db.add(servicio)
    await db.flush()
    return servicio


async def _motivos(db, familia, cuando: datetime | None = None) -> list[str]:
    tipo = await db.run_sync(servicios.tipo_servicio, CONSULTA)
    resultado = await db.run_sync(
        servicios.elegibilidad, familia, familia.mascotas[0], tipo, cuando
    )
    return resultado.motivos


def _gastado(familia, periodo: str, por: str) -> str:
    peludo = familia if isinstance(familia, str) else familia.mascotas[0].nombre
    return f"{peludo} ya gastó el cupo de Consulta médica de {periodo} (1 por {por})"


async def _agenda(db, familia, cuando: datetime, mascota="la suya") -> Servicio:
    tipo = await db.run_sync(servicios.tipo_servicio, CONSULTA)
    return await db.run_sync(
        lambda s: servicios.agendar(
            s,
            familia=familia,
            mascota=familia.mascotas[0] if mascota == "la suya" else mascota,
            tipo=tipo,
            inicio=cuando,
        )
    )


# --- Un plan sin beneficios no cubre nada ---------------------------------------------------


@pytest.mark.obligacion("6.5-06")
async def test_un_plan_sin_beneficios_no_cubre_nada(client, db, headers, agenda):
    """Antes lo cubria todo y sin cupo: con el se agendaban las consultas que se quisieran. Una
    familia puede tenerlo si se le quitan los beneficios despues de apagarlo."""
    plan = await db.run_sync(fabricas.plan, "vacio", beneficios=[])
    familia, _ = await fabricas.afiliada(db, hoy(), plan)
    tipo = await db.run_sync(servicios.tipo_servicio, CONSULTA)
    resultado = await db.run_sync(servicios.elegibilidad, familia, familia.mascotas[0], tipo)
    assert not resultado.elegible
    assert resultado.motivos == ["El plan Plan vacio no incluye Consulta domiciliaria"]
    assert resultado.para_la_familia == [
        "El plan Plan vacio de Mascota0 no incluye Consulta domiciliaria."
    ]
    # Con otra fecha tampoco.
    assert resultado.desde is None
    with pytest.raises(servicios.NoElegible, match="no incluye"):
        await _agenda(db, familia, _a_las(_mes(1)))


# --- Desde cuando esta afiliado cada peludo -------------------------------------------------


async def _afiliados_desde(db, familia) -> dict[str, date]:
    filas = await db.execute(
        select(Mascota.nombre, AfiliacionMascota.afiliado_desde)
        .join(Mascota, Mascota.id == AfiliacionMascota.mascota_id)
        .where(AfiliacionMascota.familia_id == familia.id, AfiliacionMascota.activa.is_(True))
    )
    return dict(filas.tuples().all())


@pytest.mark.obligacion("6.5-06", parte="desde cuando esta afiliado cada peludo")
async def test_cada_peludo_guarda_desde_cuando_esta_afiliado(db):
    """El del contrato, desde que empieza, aunque se registre despues (asi llegan las familias de
    Notarius). El que se agrega, desde ese dia. Cambiar de plan no la mueve (decision b de la
    unidad 13)."""
    inicio = hoy() - timedelta(days=75)
    plan = await db.run_sync(fabricas.plan, "de_siempre")
    familia, contrato = await fabricas.afiliada(db, inicio, plan)
    datos = MascotaCreate(
        nombre="Nueva", especie="canino", fecha_nacimiento=hoy() - timedelta(days=900), peso_kg=9
    )
    await db.run_sync(ciclo.agregar_mascota, familia, datos, plan.id)
    assert await _afiliados_desde(db, familia) == {"Mascota0": inicio, "Nueva": hoy()}

    otro = await db.run_sync(fabricas.plan, "mejor", 60_000)
    await db.run_sync(contratos.cambiar_plan, contrato, familia.mascotas[0].id, otro, None)
    assert (await _afiliados_desde(db, familia))["Mascota0"] == inicio


async def test_quien_vuelve_despues_de_cancelar_empieza_de_nuevo(db):
    """Documento 03 de TIMU, I.1.10: vuelve «como usuario nuevo, bajo las condiciones (...) vigentes
    en ese momento». Quien retoma el plan del titular fallecido es la excepcion (respuesta 66), y
    es de la unidad 60."""
    familia, contrato = await fabricas.afiliada(db, hoy() - timedelta(days=200))
    plan_id = (await db.run_sync(contratos.lineas, contrato))[0].plan_id
    await db.run_sync(cartera.cancelar, contrato, "Se fue")
    planes = {familia.mascotas[0].id: plan_id}
    nuevo, _ = await db.run_sync(cartera.crear_contrato, familia, planes)
    [linea] = await db.run_sync(contratos.lineas, nuevo)
    assert linea.afiliado_desde == hoy()


# --- La carencia ---------------------------------------------------------------------------


async def _con_carencia(db, dias: int | None, desde: date | None = None, cupo: int = 1):
    """Una familia afiliada `desde` ese dia (hoy) con `cupo` consultas al mes y esa carencia."""
    consulta = {"beneficio_codigo": "consulta_medica", "cupo": cupo, "periodo_cupo": "mensual"}
    plan = await db.run_sync(
        fabricas.plan, "con_carencia", beneficios=[{**consulta, "carencia_dias": dias}]
    )
    return await fabricas.afiliada(db, desde or hoy(), plan)


def _dia(dia: date) -> str:
    return fecha_cercana_en_palabras(dia)


@pytest.mark.obligacion("6.5-06")
@pytest.mark.parametrize(("dias", "dicho"), [(30, "30 días"), (1, "24 horas")])
async def test_en_carencia_no_se_agenda_y_dice_desde_cuando(
    client, db, headers, agenda, dias, dicho
):
    """El primer dia que se cubre es el de la afiliacion mas los de carencia, y el anterior no."""
    familia, _ = await _con_carencia(db, dias)
    empieza = hoy() + timedelta(days=dias)
    vispera = _a_las(empieza - timedelta(days=1), 17)
    assert await _pregunta(client, headers, familia, vispera) == {
        "elegible": False,
        "motivos": [
            f"Mascota0 está en carencia. Su plan cubre Consulta médica desde el {_dia(empieza)},"
            f" {dicho} después de afiliarse ({_dia(hoy())})"
        ],
        "desde": empieza.isoformat(),
        "aviso": (
            f"Mascota0 está en carencia. Su plan cubre Consulta médica desde el {_dia(empieza)},"
            f" {dicho} después de afiliarse ({_dia(hoy())})."
        ),
        "avisos": [],
        "en_su_lugar": None,
    }
    if vispera > ahora():
        with pytest.raises(servicios.NoElegible, match="está en carencia") as error:
            await _agenda(db, familia, vispera)
        assert error.value.para_la_familia == (
            f"El plan de Mascota0 cubre Consulta médica desde el {_dia(empieza)}, {dicho} después"
            " de afiliarse."
        )
    assert (await _pregunta(client, headers, familia, _a_las(empieza)))["elegible"]
    assert (await _agenda(db, familia, _a_las(empieza))).estado == "agendado"


@pytest.mark.obligacion("6.5-06", parte="la carencia del beneficio")
@pytest.mark.parametrize("dias", [None, 0])
async def test_sin_carencia_cubre_desde_el_primer_dia(db, dias):
    familia, _ = await _con_carencia(db, dias)
    assert await _motivos(db, familia) == []


@pytest.mark.obligacion("6.5-06", parte="la carencia del beneficio")
async def test_la_carencia_es_de_cada_peludo_y_no_vuelve_al_cambiar_de_plan(db):
    """El que se agrega a un plan que ya esta activo empieza la suya ese dia. Cambiar de plan cuenta
    el tiempo que ya lleva afiliado."""
    familia, contrato = await _con_carencia(db, 30, hoy() - timedelta(days=40))
    datos = MascotaCreate(
        nombre="Nueva", especie="canino", fecha_nacimiento=hoy() - timedelta(days=900), peso_kg=9
    )
    plan_id = (await db.run_sync(contratos.lineas, contrato))[0].plan_id
    nueva = await db.run_sync(ciclo.agregar_mascota, familia, datos, plan_id)
    tipo = await db.run_sync(servicios.tipo_servicio, CONSULTA)

    async def motivos(mascota):
        return (await db.run_sync(servicios.elegibilidad, familia, mascota, tipo)).motivos

    vieja = familia.mascotas[0]
    assert await motivos(vieja) == []
    [motivo] = await motivos(nueva)
    assert motivo.startswith("Nueva está en carencia.")
    consulta = {"beneficio_codigo": "consulta_medica", "carencia_dias": 35}
    otro = await db.run_sync(fabricas.plan, "mejor", 60_000, beneficios=[consulta])
    await db.run_sync(contratos.cambiar_plan, contrato, vieja.id, otro, None)
    assert await motivos(vieja) == []
    # Y si el plan nuevo pide mas dias de los que lleva, los que le faltan.
    consulta["carencia_dias"] = 60
    largo = await db.run_sync(fabricas.plan, "largo", 70_000, beneficios=[consulta])
    await db.run_sync(contratos.cambiar_plan, contrato, vieja.id, largo, None)
    [motivo] = await motivos(vieja)
    assert f"desde el {_dia(hoy() + timedelta(days=20))}, 60 días después" in motivo


@pytest.mark.obligacion("6.5-06", parte="la carencia del beneficio")
async def test_antes_de_que_empiece_el_contrato_no_cubre_nada(db):
    """Uno registrado para dentro de dos meses cubria una cita de manana."""
    familia, _ = await _con_carencia(db, None, hoy() + timedelta(days=60))
    tipo = await db.run_sync(servicios.tipo_servicio, CONSULTA)
    resultado = await db.run_sync(servicios.elegibilidad, familia, familia.mascotas[0], tipo)
    empieza = hoy() + timedelta(days=60)
    assert resultado.motivos == [f"El plan de Mascota0 empieza el {_dia(empieza)}"]
    assert resultado.para_la_familia == [f"El plan de Mascota0 empieza el {_dia(empieza)}."]
    assert resultado.desde == empieza
    assert await _motivos(db, familia, _a_las(empieza)) == []


@pytest.mark.obligacion("6.5-06", parte="la carencia del beneficio")
async def test_al_acabar_la_carencia_con_el_mes_gastado_propone_el_siguiente(db):
    """Solo pasa si la carencia se carga con citas ya puestas: el dia en que acaba, el mes de esa
    cita ya no tiene cupo."""
    familia, _ = await _con_carencia(db, (_mes(1) - hoy()).days)
    await _usa(db, familia, _a_las(_mes(1) + timedelta(days=3)))
    tipo = await db.run_sync(servicios.tipo_servicio, CONSULTA)
    resultado = await db.run_sync(servicios.elegibilidad, familia, familia.mascotas[0], tipo)
    assert resultado.desde == _mes(2).replace(day=1)


@pytest.mark.obligacion("6.5-06", parte="la carencia del beneficio")
async def test_en_carencia_no_la_mueve_nadie(client, db, headers, agenda):
    """Ni la familia ni el equipo, que a un mes sin cupo si puede (decision d de la unidad 13).
    Tampoco dentro del mes en que ya esta, que no gasta otro cupo."""
    familia, _ = await _con_carencia(db, (_mes(1) - hoy()).days)
    servicio = await _agenda(db, familia, _a_las(_mes(1) + timedelta(days=5)))
    servicio_id, antes = servicio.id, _a_las(_mes(1) - timedelta(days=2))
    portal_dice = await db.run_sync(
        portal.al_reprogramar, familia, servicio_id, _mes(1) - timedelta(days=2)
    )
    assert (portal_dice["puede"], portal_dice["desde"]) == (False, _mes(1))
    assert portal_dice["motivo"].startswith("El plan de Mascota0 cubre Consulta médica desde el")
    await db.commit()
    aviso = await client.get(
        f"/api/v1/servicios/{servicio_id}/aviso-al-reprogramar",
        params={"para": antes.isoformat()},
        headers=headers,
    )
    assert (aviso.json()["puede"], aviso.json()["sin_cupo"]) == (False, False)
    assert aviso.json()["desde"] == _mes(1).isoformat()
    for extra in ({}, {"aunque_sin_cupo": True}):
        negada = await _mover(client, headers, servicio_id, antes, **extra)
        assert negada.status_code == 422
        assert "No se puede reprogramar: Mascota0 está en carencia." in negada.json()["detail"]
    despues = await _mover(client, headers, servicio_id, _a_las(_mes(1) + timedelta(days=1)))
    assert despues.status_code == 200, despues.text


@pytest.mark.obligacion("6.5-06", parte="la carencia del beneficio")
async def test_el_portal_y_la_ficha_dicen_desde_cuando_empieza(client, db, headers):
    """Con el visto verde y «le queda 1 de 1», la familia creia que ya podia usarlo."""
    familia, _ = await _con_carencia(db, 30)
    empieza = hoy() + timedelta(days=30)
    [peludo] = (await db.run_sync(portal.plan, familia))["mascotas"]
    familia_id = familia.id
    assert peludo["afiliado_desde"] == hoy()
    assert peludo["beneficios"][0]["empieza"] == empieza
    await db.commit()
    resumen = await client.get(
        f"/api/v1/servicios/resumen?familia_id={familia_id}", headers=headers
    )
    assert resumen.json()["cupos"][0]["empieza"] == empieza.isoformat()


async def test_acabada_la_carencia_el_beneficio_ya_no_dice_cuando_empieza(db):
    familia, _ = await _con_carencia(db, 30, hoy() - timedelta(days=30))
    [peludo] = (await db.run_sync(portal.plan, familia))["mascotas"]
    assert peludo["beneficios"][0]["empieza"] is None


# --- El cupo, en el periodo de la cita ------------------------------------------------------


@pytest.mark.obligacion("6.5-07")
@pytest.mark.parametrize("orden", [(1, 2), (2, 1)], ids=["antes_y_despues", "despues_y_antes"])
async def test_una_cita_gasta_el_cupo_de_su_mes_y_no_el_de_otro(db, agenda, orden):
    """Con una consulta al mes, la de un mes no bloquea la de otro, se agende la que se agende
    primero. La segunda del mismo mes si se rechaza, y dice de que mes es."""
    familia, _ = await _afiliada(db)
    for n in orden:
        await _agenda(db, familia, _a_las(_mes(n)))
    for n in orden:
        with pytest.raises(servicios.NoElegible, match="ya gastó el cupo") as error:
            await _agenda(db, familia, _a_las(_mes(n) + timedelta(days=5)))
        mes = _MESES[_mes(n).month - 1]
        assert f"ya gastó el cupo de Consulta médica de {mes} (1 por mes)" in str(error.value)
        assert f"de Consulta médica en {mes}" in error.value.para_la_familia


@pytest.mark.obligacion("6.5-07")
async def test_lo_de_este_mes_no_gasta_el_siguiente_ni_al_reves(db):
    familia, _ = await _afiliada(db)
    gastada = await _usa(db, familia, _a_las(hoy()), "completado")
    assert await _motivos(db, familia) == [_gastado(familia, _MESES[hoy().month - 1], "mes")]
    assert await _motivos(db, familia, _a_las(_mes(1))) == []
    # Al reves: la del mes siguiente deja libre la de este.
    gastada.programado_para = _a_las(_mes(1))
    await db.flush()
    assert await _motivos(db, familia) == []


@pytest.mark.obligacion("6.5-07", parte="lo cancelado no gasta el cupo")
async def test_lo_cancelado_no_gasta_el_cupo(db, agenda):
    """Lo dice el contrato desde el 2027-01-01, «Si se cancela, no lo gasta»."""
    familia, _ = await _afiliada(db, cupo=1)
    cita = await _agenda(db, familia, _a_las(_mes(1)))
    with pytest.raises(servicios.NoElegible):
        await _agenda(db, familia, _a_las(_mes(1), 11))
    await db.run_sync(servicios.cambiar_estado, cita, EstadoServicio.CANCELADO, "La familia viaja")
    assert (await _agenda(db, familia, _a_las(_mes(1), 11))).estado == "agendado"


@pytest.mark.obligacion("6.5-07", parte="lo que no se usa no pasa al periodo siguiente")
async def test_lo_que_no_se_usa_no_pasa_al_mes_siguiente(db, agenda):
    """Respuesta 69 de TIMU (2026-12-29): «no queda guardada ni se traslada al mes siguiente». Con
    el mes 1 sin usar, el 2 sigue teniendo una sola consulta, no dos."""
    familia, _ = await _afiliada(db, cupo=1)
    await _agenda(db, familia, _a_las(_mes(2)))
    with pytest.raises(servicios.NoElegible, match="ya gastó el cupo"):
        await _agenda(db, familia, _a_las(_mes(2), 11))


@pytest.mark.obligacion("6.5-07")
async def test_un_cupo_anual_se_cuenta_en_el_ano_de_la_cita(db):
    """El ano calendario, provisional hasta la respuesta 11 de TIMU."""
    familia, _ = await _afiliada(db, periodo="anual")
    await _usa(db, familia, _a_las(hoy()), "completado")
    siguiente = _a_las(date(hoy().year + 1, 1, 15))
    assert await _motivos(db, familia) == [_gastado(familia, str(hoy().year), "año")]
    assert await _motivos(db, familia, siguiente) == []
    await _usa(db, familia, siguiente)
    assert await _motivos(db, familia, siguiente) == [_gastado(familia, str(siguiente.year), "año")]


@pytest.mark.obligacion("6.5-07")
async def test_el_mes_es_el_de_colombia_hasta_su_ultimo_minuto(db):
    """Las 23:30 del ultimo dia ya son del mes siguiente en UTC."""
    familia, _ = await _afiliada(db)
    primero = _mes(2).replace(day=1)
    ultimo = primero - timedelta(days=1)
    await _usa(db, familia, datetime.combine(ultimo, time(23, 30), ZONA_NEGOCIO))
    assert await _motivos(db, familia, _a_las(ultimo)) != []
    assert await _motivos(db, familia, datetime.combine(primero, time(0, 10), ZONA_NEGOCIO)) == []


@pytest.mark.obligacion("6.5-07")
async def test_el_portal_y_la_ficha_cuentan_solo_el_periodo_en_curso(db):
    familia, _ = await _afiliada(db, cupo=2)
    await _usa(db, familia, _a_las(hoy()))
    await _usa(db, familia, _a_las(_mes(1)))
    [beneficio] = (await db.run_sync(portal.plan, familia))["mascotas"][0]["beneficios"]
    assert (beneficio["usados"], beneficio["disponibles"]) == (1, 1)
    [cupo] = (await db.run_sync(servicios.resumen, familia, hoy(), hoy())).cupos
    assert (cupo.usados, cupo.cupo, cupo.periodo) == (1, 2, "mensual")


@pytest.mark.obligacion("6.5-07")
@pytest.mark.parametrize(
    ("periodo", "dia", "desde", "hasta"),
    [
        ("mensual", date(2027, 2, 14), date(2027, 2, 1), date(2027, 2, 28)),
        ("mensual", date(2026, 12, 31), date(2026, 12, 1), date(2026, 12, 31)),
        ("anual", date(2026, 12, 31), date(2026, 1, 1), date(2026, 12, 31)),
        ("anual", date(2027, 1, 1), date(2027, 1, 1), date(2027, 12, 31)),
    ],
)
def test_el_periodo_de_un_cupo_tiene_principio_y_fin(periodo, dia, desde, hasta):
    assert cobertura.periodo_del_cupo(periodo, dia, date(2026, 11, 20)) == (desde, hasta)


@pytest.mark.obligacion("6.5-07")
@pytest.mark.parametrize(
    ("dia", "afiliacion", "desde", "hasta"),
    [
        (date(2026, 11, 20), date(2026, 11, 20), date(2026, 11, 20), date(2027, 11, 19)),
        (date(2027, 11, 19), date(2026, 11, 20), date(2026, 11, 20), date(2027, 11, 19)),
        (date(2027, 11, 20), date(2026, 11, 20), date(2027, 11, 20), date(2028, 11, 19)),
        (date(2029, 3, 1), date(2028, 2, 29), date(2029, 2, 28), date(2030, 2, 27)),
    ],
)
def test_el_ano_puede_empezar_en_la_afiliacion(monkeypatch, dia, afiliacion, desde, hasta):
    """Un solo valor lo cambia si TIMU lo responde asi (la 11). El mes no cambia."""
    monkeypatch.setattr(settings, "CUPO_ANUAL_EMPIEZA", "afiliacion")
    assert cobertura.periodo_del_cupo("anual", dia, afiliacion) == (desde, hasta)
    assert cobertura.periodo_del_cupo("mensual", dia, afiliacion)[0] == dia.replace(day=1)


@pytest.mark.obligacion("6.5-07")
async def test_con_el_ano_de_la_afiliacion_cambia_lo_que_cuenta_y_lo_que_dice(db, monkeypatch):
    monkeypatch.setattr(settings, "CUPO_ANUAL_EMPIEZA", "afiliacion")
    familia, contrato = await _afiliada(db, periodo="anual")
    dentro = _a_las(_mes(11))  # de este ano de afiliacion, sea o no el calendario
    siguiente = _a_las(_mes(13))
    await _usa(db, familia, dentro)
    este, otro = contrato.fecha_inicio, sumar_meses(contrato.fecha_inicio, 12)
    for cuando, empieza in ((None, este), (siguiente, otro)):
        [motivo] = await _motivos(db, familia, cuando)
        assert (
            f"de Consulta médica del año de su plan que empieza el {empieza.day} de "
            f"{_MESES[empieza.month - 1]} de {empieza.year} (1 por año)"
        ) in motivo
        await _usa(db, familia, siguiente)


# --- Lo que lee quien agenda: lo que queda, o desde cuando vuelve a haber ------------------


async def _pregunta(client, headers, familia, cuando: datetime | None = None) -> dict:
    params = {
        "familia_id": str(familia.id),
        "mascota_id": str(familia.mascotas[0].id),
        "tipo_codigo": CONSULTA,
    }
    if cuando is not None:
        params["para"] = cuando.isoformat()
    resp = await client.get("/api/v1/servicios/elegibilidad", params=params, headers=headers)
    assert resp.status_code == 200, resp.text
    return resp.json()


@pytest.mark.obligacion("6.5-06", parte="lo que queda en la fecha de la cita")
async def test_dice_desde_cuando_vuelve_a_haber_cupo(client, db, headers):
    """El primer mes que no este gastado, aunque no sea el siguiente."""
    familia, _ = await _afiliada(db)
    peludo = familia.mascotas[0].nombre
    libre = await _pregunta(client, headers, familia)
    assert (libre["elegible"], libre["desde"]) == (True, None)
    assert libre["aviso"] == f"El plan de {peludo} lo cubre. Le queda 1 de 1 este mes."
    await _usa(db, familia, _a_las(hoy()), "completado")
    gastado = await _pregunta(client, headers, familia)
    assert (gastado["elegible"], gastado["desde"]) == (
        False,
        _mes(1).replace(day=1).isoformat(),
    )
    assert gastado["aviso"] == (
        f"{_gastado(peludo, _MESES[hoy().month - 1], 'mes')}. "
        f"Vuelve a tener cupo el 1 de {_MESES[_mes(1).month - 1]}."
    )
    await _usa(db, familia, _a_las(_mes(1)))
    assert (await _pregunta(client, headers, familia))["desde"] == (
        _mes(2).replace(day=1).isoformat()
    )
    en_dos_meses = await _pregunta(client, headers, familia, _a_las(_mes(2)))
    assert en_dos_meses["aviso"] == (
        f"El plan de {peludo} lo cubre. Le queda 1 de 1 en {_MESES[_mes(2).month - 1]}."
    )


@pytest.mark.obligacion("6.5-06", parte="lo que queda en la fecha de la cita")
@pytest.mark.parametrize(
    ("cupo", "dice"),
    [
        (3, "El plan de {peludo} lo cubre. Le quedan 3 de 3 este año."),
        (None, "El plan de {peludo} lo cubre, sin tope de usos."),
    ],
)
async def test_lo_que_queda_se_dice_en_palabras(client, db, headers, cupo, dice):
    familia, _ = await _afiliada(db, cupo=cupo, periodo="anual")
    respuesta = await _pregunta(client, headers, familia)
    assert respuesta["aviso"] == dice.format(peludo=familia.mascotas[0].nombre)


@pytest.mark.obligacion("6.5-06", parte="lo que queda en la fecha de la cita")
async def test_si_otra_fecha_no_lo_arregla_no_propone_ninguna(client, db, headers):
    """Un cupo de cero no vuelve, y con otro motivo que no depende de la fecha tampoco."""
    familia, contrato = await _afiliada(db, cupo=0)
    assert (await _pregunta(client, headers, familia))["desde"] is None
    con_cupo, contrato = await _afiliada_otra(db)
    await _usa(db, con_cupo, _a_las(hoy()), "completado")
    contrato.estado = "congelada"
    await db.flush()
    congelada = await _pregunta(client, headers, con_cupo)
    assert len(congelada["motivos"]) == 2 and congelada["desde"] is None
    assert congelada["aviso"] == f"No está cubierto: {'. '.join(congelada['motivos'])}."


@pytest.mark.obligacion("6.5-06", parte="lo que queda en la fecha de la cita")
async def test_en_la_espera_propone_el_dia_en_que_vuelve_la_cobertura(client, db, headers):
    """Respuesta 48 de TIMU."""
    familia, contrato = await _afiliada(db)
    vuelve = _a_las(hoy() + timedelta(days=2), 15)
    db.add(
        PeriodoSinCobertura(
            contrato_id=contrato.id,
            familia_id=familia.id,
            desde=ahora() - timedelta(days=1),
            hasta=vuelve,
        )
    )
    await db.flush()
    respuesta = await _pregunta(client, headers, familia)
    assert respuesta["desde"] == vuelve.date().isoformat()
    # Dice cuando vuelve la cobertura, no un cupo que no se ha gastado.
    assert respuesta["aviso"].startswith("La cobertura vuelve el ")
    assert respuesta["aviso"].endswith("se puede agendar desde entonces.")


# --- Cada uso cuenta, y una sola vez --------------------------------------------------------


@pytest.mark.obligacion("6.5-07")
async def test_sin_decir_el_peludo_la_cita_es_del_unico_y_gasta_su_cupo(
    client: AsyncClient, db, headers, agenda
):
    """«Toda la familia» en el panel: con un solo peludo se validaba su cupo y el servicio quedaba
    sin peludo, asi que no contaba y se agendaban las que fueran (reproducido el 2026-12-25)."""
    familia, _ = await _afiliada(db)
    peludo = familia.mascotas[0].id
    cuerpo = {"familia_id": str(familia.id), "tipo_codigo": CONSULTA}
    await db.commit()
    primera = await client.post(
        "/api/v1/servicios",
        json={**cuerpo, "inicio": _a_las(_mes(1)).isoformat()},
        headers=headers,
    )
    assert primera.status_code == 201, primera.text
    assert UUID(primera.json()["mascota_id"]) == peludo
    segunda = await client.post(
        "/api/v1/servicios",
        json={**cuerpo, "inicio": _a_las(_mes(1) + timedelta(days=1)).isoformat()},
        headers=headers,
    )
    assert segunda.status_code == 422
    assert "ya gastó el cupo" in segunda.json()["detail"]


async def _turnos(db) -> int:
    """Los turnos de peludo que tiene tomados esta transaccion."""
    return await db.scalar(
        text(
            "SELECT count(*) FROM pg_locks WHERE locktype = 'advisory' AND granted"
            " AND pid = pg_backend_pid()"
        )
    )


@pytest.mark.obligacion("6.5-07")
async def test_dos_citas_del_mismo_peludo_a_la_vez_esperan_turno(db, agenda):
    """Dos personas a la vez miraban el cupo antes de que la otra guardara y pasaban las dos
    (reproducido el 2026-12-25). Quien agenda toma el turno del peludo hasta terminar, y la otra
    espera y ya ve su uso. Preguntar no lo toma."""
    familia, _ = await _afiliada(db)
    await _motivos(db, familia, _a_las(_mes(1)))
    assert await _turnos(db) == 0
    servicio = await _agenda(db, familia, _a_las(_mes(1)))
    assert await _turnos(db) == 1
    assert servicio.estado == "agendado"


@pytest.mark.obligacion("6.5-07")
@pytest.mark.parametrize(
    "estado", ["solicitado", "autorizado", "pendiente_autorizacion", "agendado"]
)
async def test_todo_lo_que_gasta_el_cupo_espera_turno(db, agenda, estado):
    """Programar una solicitud o algo autorizado, dar la ultima autorizacion y reprogramar. La
    remision, en `test_aliadas.py`."""
    familia, _ = await _afiliada(db)
    atencion = (await crear_usuario(db, "atiende@timu.co", Rol.ATENCION_CLIENTE)).id
    servicio = await _usa(db, familia, _a_las(_mes(1)), estado)
    servicio.pide_autorizacion_familia = estado == "pendiente_autorizacion"
    await db.flush()
    assert await _turnos(db) == 0
    if estado == "agendado":
        await db.run_sync(servicios.reprogramar, servicio, _a_las(_mes(2)), "La familia viaja")
    elif estado == "pendiente_autorizacion":
        await db.run_sync(
            lambda s: servicios.autorizacion_familia(
                s, servicio, aprobado=True, medio="llamada", usuario_id=atencion
            )
        )
    else:
        await db.run_sync(servicios.programar, servicio, _a_las(_mes(1)), atencion)
    assert servicio.estado == "agendado"
    assert await _turnos(db) == 1


@pytest.mark.obligacion("6.5-07")
async def test_el_turno_es_de_cada_peludo(db):
    """Quien espera es el mismo peludo desde otra sesion: los demas siguen."""
    uno, otro = nuevo_id(), nuevo_id()
    await db.run_sync(cobertura.tomar_turno, uno)
    motor = create_engine(URL_APP_SYNC)
    try:
        with Session(motor) as otra_sesion:
            otra_sesion.execute(text("SET LOCAL lock_timeout = '200ms'"))
            cobertura.tomar_turno(otra_sesion, otro)
            with pytest.raises(OperationalError, match="lock timeout"):
                cobertura.tomar_turno(otra_sesion, uno)
            otra_sesion.rollback()
    finally:
        motor.dispose()


@pytest.mark.obligacion("6.5-03", parte="los motivos, del dia que se pidio")
async def test_la_solicitud_guarda_los_motivos_del_dia_que_se_pidio(client, db, headers):
    """Con el mes siguiente gastado y este libre, los motivos se miraban para hoy y le llegaba al
    equipo sin ninguno (reproducido el 2026-12-25). El dia tampoco quedaba en ningun sitio."""
    familia, _ = await _afiliada(db)
    pedida_para = _mes(1) + timedelta(days=3)
    await _usa(db, familia, _a_las(_mes(1)))
    cuerpo = {
        "familia_id": str(familia.id),
        "mascota_id": str(familia.mascotas[0].id),
        "tipo_codigo": CONSULTA,
        "canal": "llamada",
        "observaciones": "Por la tarde",
    }
    await db.commit()
    sin_dia = await client.post("/api/v1/servicios/solicitudes", json=cuerpo, headers=headers)
    assert sin_dia.status_code == 201, sin_dia.text
    assert (sin_dia.json()["motivos_solicitud"], sin_dia.json()["observaciones"]) == (
        [],
        "Por la tarde",
    )
    con_dia = await client.post(
        "/api/v1/servicios/solicitudes",
        json={**cuerpo, "fecha": pedida_para.isoformat()},
        headers=headers,
    )
    assert con_dia.status_code == 201, con_dia.text
    [motivo] = con_dia.json()["motivos_solicitud"]
    assert f"de {_MESES[pedida_para.month - 1]} " in motivo
    assert con_dia.json()["observaciones"] == (
        f"La pidió para el {pedida_para.day} de {_MESES[pedida_para.month - 1]} de "
        f"{pedida_para.year}. Por la tarde"
    )
    pasada = await client.post(
        "/api/v1/servicios/solicitudes",
        json={**cuerpo, "fecha": (hoy() - timedelta(days=1)).isoformat()},
        headers=headers,
    )
    assert pasada.status_code == 422
    assert pasada.json()["detail"] == "Esa fecha ya pasó"


# --- Reprogramar (decidido con el usuario el 2026-12-25) ------------------------------------


@pytest.fixture
async def llena(db, agenda):
    """Una cita dentro de un mes y el mes siguiente ya gastado, con una consulta al mes."""
    familia, contrato = await _afiliada(db)
    servicio = await _usa(db, familia, _a_las(_mes(1)))
    await _usa(db, familia, _a_las(_mes(2)))
    return familia, contrato, servicio


async def _mover(client, headers, servicio_id, cuando: datetime, **extra):
    return await client.post(
        f"/api/v1/servicios/{servicio_id}/reprogramar",
        json={"inicio": cuando.isoformat(), "motivo": "Llueve en la ruta", **extra},
        headers=headers,
    )


@pytest.mark.obligacion("6.5-06", parte="reprogramar mira el cupo del mes nuevo")
async def test_a_un_mes_gastado_no_se_reprograma_sin_decirlo(client, db, headers, llena):
    """El equipo puede seguir si lo dice: si TIMU mueve la visita del 31 al 1, la familia no
    pierde su consulta."""
    familia, _, servicio = llena
    familia_nombre = familia.mascotas[0].nombre
    servicio_id, otro_dia = servicio.id, _a_las(_mes(2) + timedelta(days=3))
    await db.commit()
    negada = await _mover(client, headers, servicio_id, otro_dia)
    assert negada.status_code == 422
    assert negada.json()["detail"] == (
        "No se puede reprogramar: " + _gastado(familia_nombre, _MESES[_mes(2).month - 1], "mes")
    )
    movida = await _mover(client, headers, servicio_id, otro_dia, aunque_sin_cupo=True)
    assert movida.status_code == 200, movida.text
    assert datetime.fromisoformat(movida.json()["programado_para"]) == otro_dia


@pytest.mark.obligacion("6.5-06", parte="reprogramar mira el cupo del mes nuevo")
async def test_dentro_del_mismo_mes_se_mueve_aunque_este_gastado(db, llena):
    """No gasta otro uso: ya contaba en ese mes. Tampoco si el mes tiene mas de los suyos."""
    familia, _, servicio = llena
    await _usa(db, familia, _a_las(_mes(1), 15))
    nueva = _a_las(_mes(1) + timedelta(days=3))
    await db.run_sync(servicios.reprogramar, servicio, nueva, "La familia viaja")
    assert servicio.programado_para == nueva


@pytest.mark.obligacion("6.5-06", parte="reprogramar mira el cupo del mes nuevo")
async def test_la_familia_no_la_mueve_a_un_mes_gastado(db, llena):
    familia, _, servicio = llena
    with pytest.raises(servicios.NoElegible) as error:
        await db.run_sync(
            portal.reprogramar, familia, servicio.id, _a_las(_mes(2), 11), "Me voy de viaje"
        )
    assert error.value.para_la_familia == (
        f"{familia.mascotas[0].nombre} ya usó lo que su plan incluye de Consulta médica en "
        f"{_MESES[_mes(2).month - 1]} (1 por mes)."
    )


@pytest.mark.obligacion("6.5-06", parte="reprogramar mira la cobertura")
async def test_congelada_no_se_reprograma_ni_diciendolo(client, db, headers, llena):
    """Respuesta 47 y del 2026-12-04 de TIMU: congelada no hay ningun servicio del plan."""
    _, contrato, servicio = llena
    contrato.estado = "congelada"
    servicio_id = servicio.id
    await db.commit()
    resp = await _mover(
        client, headers, servicio_id, _a_las(_mes(1) + timedelta(days=3)), aunque_sin_cupo=True
    )
    assert resp.status_code == 422
    assert "congelada por mora" in resp.json()["detail"]


@pytest.mark.obligacion("6.5-06", parte="reprogramar mira la cobertura")
async def test_en_la_espera_se_reprograma_para_despues_de_que_vuelve(db, llena):
    """Respuesta 48 de TIMU: la familia espera a que se reactive la cobertura y reprograma."""
    familia, contrato, servicio = llena
    vuelve = _a_las(_mes(1), 10)
    db.add(
        PeriodoSinCobertura(
            contrato_id=contrato.id,
            familia_id=familia.id,
            desde=ahora() - timedelta(days=3),
            hasta=vuelve,
        )
    )
    await db.flush()
    with pytest.raises(servicios.NoElegible, match="La cobertura vuelve"):
        await db.run_sync(
            servicios.reprogramar, servicio, vuelve - timedelta(hours=1), "La familia viaja"
        )
    despues = vuelve + timedelta(hours=2)
    await db.run_sync(servicios.reprogramar, servicio, despues, "La familia viaja")
    fila = await db.scalar(select(Servicio.programado_para).where(Servicio.id == servicio.id))
    assert fila == despues


# Lo que lee el equipo antes de mover una cita (textos decididos con el usuario el 2026-12-25).


async def _al_mover(client, headers, servicio_id, para: datetime) -> dict:
    resp = await client.get(
        f"/api/v1/servicios/{servicio_id}/aviso-al-reprogramar",
        params={"para": para.isoformat()},
        headers=headers,
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


@pytest.mark.obligacion("6.5-06", parte="lo que pasa con el cupo al mover una cita")
async def test_antes_de_mover_una_cita_dice_que_cupo_gasta(client, db, headers, agenda):
    """Una cita gasta el mes en que cae: si TIMU pasa a enero la unica de diciembre, la familia ya
    no puede pedir la de enero (reproducido el 2026-12-25). La respuesta 69 dice que no se acumulan
    y no habla de la que mueve TIMU, asi que es lectura nuestra. El equipo lo lee antes."""
    familia, _ = await _afiliada(db)
    servicio_id = (await _usa(db, familia, _a_las(_mes(1)))).id
    await db.commit()
    en_su_mes = await _al_mover(client, headers, servicio_id, _a_las(_mes(1) + timedelta(days=2)))
    assert en_su_mes == {"puede": True, "sin_cupo": False, "aviso": None, "desde": None}
    este, otro = (_MESES[_mes(n).month - 1] for n in (1, 2))
    assert await _al_mover(client, headers, servicio_id, _a_las(_mes(2))) == {
        "puede": True,
        "sin_cupo": False,
        "aviso": f"Gasta un cupo de {otro} y libera uno de {este}.",
        "desde": None,
    }


@pytest.mark.obligacion("6.5-06", parte="lo que pasa con el cupo al mover una cita")
async def test_a_un_mes_gastado_lo_dice_y_deja_seguir_al_equipo(client, db, headers, llena):
    familia, _, servicio = llena
    peludo, servicio_id = familia.mascotas[0].nombre, servicio.id
    await db.commit()
    assert await _al_mover(client, headers, servicio_id, _a_las(_mes(2), 11)) == {
        "puede": False,
        "sin_cupo": True,
        "aviso": (
            f"{_gastado(peludo, _MESES[_mes(2).month - 1], 'mes')}. "
            "Si la mueves aquí, tendrá 2 ese mes."
        ),
        "desde": _mes(3).replace(day=1).isoformat(),
    }


@pytest.mark.obligacion("6.5-06", parte="lo que pasa con el cupo al mover una cita")
async def test_el_mes_de_la_propia_cita_no_se_da_por_gastado(client, db, headers, agenda):
    """Al buscar desde que dia se puede, la cita contaba como un uso de su mes y se proponia el
    siguiente, cuando dentro del suyo se mueve siempre."""
    familia, _ = await _afiliada(db)
    await _usa(db, familia, _a_las(_mes(1)))
    servicio_id = (await _usa(db, familia, _a_las(_mes(2)))).id
    await db.commit()
    respuesta = await _al_mover(client, headers, servicio_id, _a_las(_mes(1), 11))
    assert (respuesta["puede"], respuesta["sin_cupo"]) == (False, True)
    assert respuesta["desde"] == _mes(2).replace(day=1).isoformat()


@pytest.mark.obligacion("6.5-06", parte="lo que pasa con el cupo al mover una cita")
async def test_sin_cobertura_lo_dice_y_no_deja_seguir(client, db, headers, llena):
    _, contrato, servicio = llena
    contrato.estado = "congelada"
    servicio_id = servicio.id
    await db.commit()
    respuesta = await _al_mover(client, headers, servicio_id, _a_las(_mes(2), 11))
    assert (respuesta["puede"], respuesta["sin_cupo"], respuesta["desde"]) == (False, False, None)
    assert respuesta["aviso"].startswith("La afiliación está congelada por mora")
    assert respuesta["aviso"].endswith(".") and not respuesta["aviso"].endswith("..")


@pytest.mark.obligacion("6.5-06", parte="lo que pasa con el cupo al mover una cita")
async def test_sin_tope_de_usos_mover_no_gasta_nada(client, db, headers):
    familia, _ = await _afiliada(db, cupo=None)
    servicio_id = (await _usa(db, familia, _a_las(_mes(1)))).id
    await db.commit()
    respuesta = await _al_mover(client, headers, servicio_id, _a_las(_mes(2)))
    assert (respuesta["puede"], respuesta["aviso"]) == (True, None)


async def _motivos_en_la_auditoria(db, servicio_id) -> list[str]:
    filas = await db.scalars(
        text(
            "SELECT cambios->'motivo_estado'->>1 FROM auditoria WHERE entidad = 'servicios'"
            " AND entidad_id = :id AND cambios->'motivo_estado'->>1 IS NOT NULL ORDER BY id"
        ),
        {"id": str(servicio_id)},
    )
    return list(filas)


@pytest.mark.obligacion("6.5-14", parte="una cita movida sin cupo queda escrita")
async def test_moverla_sin_cupo_queda_en_la_auditoria(client, db, headers, llena):
    """Mover la cita diciendolo no dejaba rastro de que ya no quedaba cupo. Si quedaba, no se
    anota aunque se diga."""
    _, _, servicio = llena
    servicio_id = servicio.id
    await db.commit()
    en_su_mes = _a_las(_mes(1) + timedelta(days=2))
    for cuando in (en_su_mes, _a_las(_mes(2), 11)):
        movida = await _mover(client, headers, servicio_id, cuando, aunque_sin_cupo=True)
        assert movida.status_code == 200, movida.text
    assert await _motivos_en_la_auditoria(db, servicio_id) == [
        "Llueve en la ruta",
        f"Llueve en la ruta (sin cupo de {_MESES[_mes(2).month - 1]})",
    ]


@pytest.mark.obligacion("6.5-14", parte="una cita movida sin cupo queda escrita")
async def test_con_el_motivo_mas_largo_tambien_cabe_la_nota(client, db, headers, llena):
    _, _, servicio = llena
    servicio_id = servicio.id
    await db.commit()
    movida = await client.post(
        f"/api/v1/servicios/{servicio_id}/reprogramar",
        json={"inicio": _a_las(_mes(2), 11).isoformat(), "motivo": "x" * 255}
        | {"aunque_sin_cupo": True},
        headers=headers,
    )
    assert movida.status_code == 200, movida.text
    [motivo] = await _motivos_en_la_auditoria(db, servicio_id)
    assert len(motivo) == 255 and motivo.endswith(f"(sin cupo de {_MESES[_mes(2).month - 1]})")
