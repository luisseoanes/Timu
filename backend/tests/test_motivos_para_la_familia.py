"""6.5-03 y problema de diseno 14 (unidad 8c): cada motivo de `servicios.elegibilidad` se dice al
equipo y a la familia. El portal le explica a la familia por que no puede agendar con sus
palabras, no con las del equipo. Textos aprobados por el usuario el 2026-12-15, uno por causa;
uno nuevo se escribe con los dos (`backend/CLAUDE.md`)."""

from datetime import datetime, time, timedelta

import pytest
from sqlalchemy import select

from app.core.errores import ReglaNegocio
from app.core.tiempo import ZONA_NEGOCIO, ahora, hoy
from app.modules.cartera.models import PeriodoSinCobertura
from app.modules.catalogos import service as catalogos
from app.modules.familias.models import Mascota
from app.modules.institucional.models import DatosTimu
from app.modules.reglas.models import Regla
from app.modules.servicios import service as servicios
from app.modules.servicios.models import BloqueoAgenda, Franja, Servicio
from tests import fabricas


async def _para_la_familia(db, familia, mascota, tipo_codigo="consulta_domiciliaria", para=None):
    tipo = await db.run_sync(servicios.tipo_servicio, tipo_codigo)
    resultado = await db.run_sync(servicios.elegibilidad, familia, mascota, tipo, para)
    assert len(resultado.para_la_familia) == len(resultado.motivos)
    return resultado.para_la_familia


@pytest.mark.obligacion("6.5-03", parte="el porqué dicho a la familia")
async def test_lo_del_plan_se_dice_como_lo_dice_ya_el_portal(db):
    sin_plan = await db.run_sync(fabricas.familia)
    assert await _para_la_familia(db, sin_plan, sin_plan.mascotas[0]) == [
        "Necesitas un plan activo para agendar."
    ]
    # Dada de baja ya no tiene contrato vigente (la base lo exige).
    de_baja = await db.run_sync(fabricas.familia, telefono="+573109990001")
    de_baja.estado = "cancelada"
    de_baja.dada_de_baja_en = ahora()
    assert await _para_la_familia(db, de_baja, de_baja.mascotas[0]) == [
        "Tu plan está cancelado. Escríbenos por WhatsApp si quieres volver."
    ]
    vencida, contrato = await fabricas.afiliada(
        db, hoy() - timedelta(days=60), telefono="+573109990002"
    )
    contrato.fecha_renovacion = hoy() - timedelta(days=1)
    assert "Tu plan venció y no se ha renovado: escríbenos por WhatsApp para renovarlo." in (
        await _para_la_familia(db, vencida, vencida.mascotas[0])
    )
    congelada, contrato = await fabricas.afiliada(db, hoy(), telefono="+573109990003")
    contrato.estado = "congelada"
    await db.flush()
    assert await _para_la_familia(db, congelada, congelada.mascotas[0]) == [
        "Tu plan está en pausa por cuotas vencidas: al pagarlas, la cobertura vuelve 24 horas "
        "hábiles después y podrás agendar."
    ]


@pytest.mark.obligacion("6.5-03", parte="el porqué dicho a la familia")
async def test_la_espera_para_reactivar_depende_de_la_fecha(db):
    familia, contrato = await fabricas.afiliada(db, hoy(), telefono="+573109990004")
    vuelve = datetime.combine(hoy() + timedelta(days=7), time(10), ZONA_NEGOCIO)
    db.add(
        PeriodoSinCobertura(
            contrato_id=contrato.id,
            familia_id=familia.id,
            desde=ahora() - timedelta(days=3),
            hasta=vuelve,
        )
    )
    await db.flush()
    tipo = await db.run_sync(servicios.tipo_servicio, "consulta_domiciliaria")
    resultado = await db.run_sync(servicios.elegibilidad, familia, familia.mascotas[0], tipo)
    [motivo] = resultado.causas
    # La comprobacion previa del portal no lo cuenta: se puede agendar para despues (respuesta 48).
    assert motivo.por_fecha
    assert motivo.familia.startswith("Tu cobertura vuelve el ")
    assert motivo.familia.endswith(" a las 10:00 a. m. Elige una fecha desde entonces.")
    assert resultado.sin_las_de_fecha("cobertura").elegible


@pytest.mark.obligacion("6.5-03", parte="el porqué dicho a la familia")
async def test_lo_del_peludo(db):
    familia, _ = await fabricas.afiliada(db, hoy(), mascotas=2, telefono="+573109990005")
    luna, max_ = familia.mascotas
    assert await _para_la_familia(db, familia, None) == [
        "Elige para cuál de tus peludos es la cita."
    ]
    otra = await db.run_sync(fabricas.familia, telefono="+573109990006")
    assert await _para_la_familia(db, familia, otra.mascotas[0]) == [
        "Ese peludo no está en tu familia."
    ]
    max_.activa = False
    max_.dada_de_baja_en = ahora()
    await db.flush()
    assert await _para_la_familia(db, familia, max_) == [f"{max_.nombre} ya no está en tu plan."]
    nueva = Mascota(familia_id=familia.id, nombre="Kira", especie="felino")
    db.add(nueva)
    await db.flush()
    assert await _para_la_familia(db, familia, nueva) == ["Kira todavía no está en tu plan."]


@pytest.mark.obligacion("6.5-03", parte="el porqué dicho a la familia")
async def test_lo_que_incluye_el_plan_y_su_cupo(db):
    consulta = {
        "beneficio_codigo": "consulta_medica",
        "cupo": 1,
        "periodo_cupo": "mensual",
    }
    plan = await db.run_sync(fabricas.plan, "con_una_consulta", beneficios=[consulta])
    familia, _ = await fabricas.afiliada(db, hoy(), plan, telefono="+573109990007")
    luna = familia.mascotas[0]
    assert await _para_la_familia(db, familia, luna, "vacunacion") == [
        f"El plan {plan.nombre} de {luna.nombre} no incluye Vacunación."
    ]
    db.add(
        Servicio(
            familia_id=familia.id,
            mascota_id=luna.id,
            tipo_codigo="consulta_domiciliaria",
            tipo="domiciliario",
            estado="agendado",
            ciudad=familia.ciudad,
            programado_para=datetime.combine(hoy(), time(10), ZONA_NEGOCIO),
        )
    )
    await db.flush()
    assert await _para_la_familia(db, familia, luna) == [
        f"{luna.nombre} ya usó lo que su plan incluye de Consulta médica este mes" " (1 por mes)."
    ]


@pytest.mark.obligacion("6.5-03", parte="el porqué dicho a la familia")
async def test_lo_del_municipio_y_la_clinica(db):
    datos = await db.scalar(select(DatosTimu))
    datos.clinica_ciudad = "Medellín"
    girardota, _ = await fabricas.afiliada(db, hoy(), ciudad="Girardota", telefono="+573109990008")
    # Donde no hay domicilio, el mismo texto que el portal ya le muestra (`backend/CLAUDE.md`).
    texto = await db.run_sync(catalogos.atencion_en_casa_de, "Girardota", "Medellín")
    assert texto and await _para_la_familia(db, girardota, girardota.mascotas[0]) == [texto]

    bogota, _ = await fabricas.afiliada(db, hoy(), ciudad="Bogotá", telefono="+573109990009")
    assert await _para_la_familia(db, bogota, bogota.mascotas[0], "consulta_clinica") == [
        "La consulta en la clínica de TIMU no está disponible en Bogotá."
    ]
    datos.clinica_ciudad = None
    medellin, _ = await fabricas.afiliada(db, hoy(), ciudad="Medellín", telefono="+573109990010")
    assert await _para_la_familia(db, medellin, medellin.mascotas[0], "consulta_clinica") == [
        "Por ahora no podemos agendar consultas en la clínica. Escríbenos por WhatsApp."
    ]


@pytest.mark.obligacion("6.5-03", parte="el porqué dicho a la familia")
async def test_la_regla_de_administracion_dice_lo_que_ve_la_familia(db):
    """Decidido con el usuario el 2026-12-15: la regla lleva «Lo que ve la familia»; una guardada
    antes, sin ese campo, dice un texto generico."""
    familia, _ = await fabricas.afiliada(db, hoy(), telefono="+573109990011")
    for nombre, accion in (
        (
            "con_texto",
            {
                "tipo": "rechazar",
                "motivo": "Cali sin medico los lunes",
                "motivo_familia": "Esta semana no hay médicos disponibles en Cali.",
            },
        ),
        ("sin_texto", {"tipo": "rechazar", "motivo": "Restriccion vieja"}),
    ):
        db.add(
            Regla(
                codigo=f"prueba_{nombre}",
                nombre=nombre,
                evento="servicio.elegibilidad",
                condicion={"campo": "familia.ciudad", "op": "eq", "valor": "Cali"},
                accion=accion,
                prioridad=10,
            )
        )
    await db.flush()
    resultado = await _para_la_familia(db, familia, familia.mascotas[0])
    assert sorted(resultado) == sorted(
        [
            "Esta semana no hay médicos disponibles en Cali.",
            "Esta cita necesita que TIMU la revise.",
        ]
    )


@pytest.mark.obligacion("6.5-03", parte="el porqué dicho a la familia")
def test_un_motivo_no_se_da_sin_su_texto_para_la_familia():
    with pytest.raises(ValueError):
        servicios.Motivo("ya gastó el cupo", "")
    with pytest.raises(ValueError):
        servicios.Motivo("", "Ya usó su cupo.")


async def test_lo_que_lee_el_equipo_al_agendar_lleva_sus_tildes(db):
    """El panel ensena estos motivos tal cual, y al reprogramar y al programar tambien los del
    horario, que la familia lee en el portal (2026-12-25)."""
    familia, contrato = await fabricas.afiliada(
        db, hoy() - timedelta(days=60), telefono="+573109990021"
    )
    mascota = familia.mascotas[0]
    tipo = await db.run_sync(servicios.tipo_servicio, "consulta_domiciliaria")

    async def motivos() -> list[str]:
        return (await db.run_sync(servicios.elegibilidad, familia, mascota, tipo)).motivos

    contrato.fecha_renovacion = hoy() - timedelta(days=1)
    contrato.estado = "congelada"
    await db.flush()
    assert await motivos() == [
        f"El plan venció el {contrato.fecha_renovacion:%d/%m/%Y} y no se renovó",
        "La afiliación está congelada por mora, y la cobertura vuelve 24 horas hábiles después de "
        "ponerse al día",
    ]
    contrato.fecha_renovacion, contrato.estado = hoy() + timedelta(days=300), "activa"
    mascota.activa, mascota.dada_de_baja_en = False, ahora()
    await db.flush()
    assert f"{mascota.nombre} está dada de baja" in await motivos()


async def test_el_horario_que_ya_no_se_puede_lo_dice_con_sus_tildes(db):
    familia, _ = await fabricas.afiliada(db, hoy(), telefono="+573109990022")
    dia = hoy() + timedelta(days=7)
    db.add(
        Franja(
            ciudad=familia.ciudad,
            modalidad="domiciliario",
            dia_semana=dia.weekday(),
            hora_inicio=time(8),
            hora_fin=time(12),
            capacidad=1,
        )
    )
    await db.flush()
    tipo = await db.run_sync(servicios.tipo_servicio, "consulta_domiciliaria")

    async def agenda() -> Servicio:
        return await db.run_sync(
            lambda s: servicios.agendar(
                s,
                familia=familia,
                mascota=familia.mascotas[0],
                tipo=tipo,
                inicio=datetime.combine(dia, time(9), ZONA_NEGOCIO),
            )
        )

    await agenda()
    with pytest.raises(ReglaNegocio) as lleno:
        await agenda()
    assert str(lleno.value) == "Ese horario ya no tiene cupo. Elige otro."
    db.add(
        BloqueoAgenda(
            fecha=dia, ciudad=familia.ciudad, modalidad="domiciliario", motivo="Capacitación"
        )
    )
    await db.flush()
    with pytest.raises(ReglaNegocio) as bloqueado:
        await agenda()
    assert str(bloqueado.value) == "No hay atención ese día: Capacitación"
