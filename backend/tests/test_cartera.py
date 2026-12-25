"""6.2 Cartera."""

import hashlib
from contextlib import nullcontext
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from uuid import UUID

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select

from app.core.config import settings
from app.core.outbox import EventoSaliente
from app.core.tiempo import ZONA_NEGOCIO, hoy
from app.integrations.payments import ErrorPasarela, TokensAceptacion
from app.modules.cartera import contratos, pasarela, service
from app.modules.cartera.models import (
    AfiliacionMascota,
    AvisoCartera,
    Cuota,
    EventoPasarela,
    IntentoCobro,
    Pago,
    PeriodoSinCobertura,
)
from app.modules.cartera.periodos import dinero, sumar_meses
from app.modules.comunicaciones import service as comunicaciones
from app.modules.comunicaciones.models import Mensaje
from app.modules.familias.models import Familia
from app.modules.tareas import service as tareas
from app.modules.tareas.models import Tarea
from app.workers.tasks import cartera as tareas_cartera
from tests import fabricas


async def _cuotas(db, contrato) -> list[Cuota]:
    return list(
        await db.scalars(
            select(Cuota).where(Cuota.contrato_id == contrato.id).order_by(Cuota.fecha_vencimiento)
        )
    )


# --- 6.2 ---------------------------------------------------------------------------


@pytest.mark.obligacion("6.2-14")
async def test_contrato_con_corte_renovacion_y_primera_cuota(db):
    inicio = date(2026, 1, 30)
    familia, contrato = await fabricas.afiliada(db, inicio)
    assert contrato.numero == "C2026-00001"
    assert contrato.dia_corte == 28  # un 30 no existe en febrero
    assert contrato.fecha_renovacion == date(2027, 1, 30)
    (primera,) = await _cuotas(db, contrato)
    # Vence el dia del inicio: el 28 caeria antes de empezar el contrato.
    assert (primera.periodo, primera.fecha_vencimiento) == ("2026-01", date(2026, 1, 30))
    assert familia.estado == "activa"


@pytest.mark.obligacion("6.2-14")
@pytest.mark.parametrize("dia", [29, 30, 31])
async def test_la_primera_cuota_no_vence_antes_de_empezar(db, dia):
    """6.2-14 El corte va hasta el 28: un contrato que empezaba el 29, el 30 o el 31 tenia su
    primera cuota vencida desde el primer dia, y la familia pasaba a mora el dia que empezaba
    (las pruebas de la bandeja de cartera fallaban esos dias del mes)."""
    inicio = date(2026, 10, dia)
    _, contrato = await fabricas.afiliada(db, inicio)
    await db.run_sync(service.generar_cuotas, date(2026, 11, 25))
    primera, segunda = await _cuotas(db, contrato)
    assert primera.fecha_vencimiento == inicio
    assert segunda.fecha_vencimiento == date(2026, 11, 28)
    assert await db.run_sync(service.reevaluar_estado, contrato, inicio) == "sin_cambio"


async def test_no_hay_dos_contratos_vigentes(db):
    familia, _ = await fabricas.afiliada(db, hoy())
    p = await db.run_sync(fabricas.plan, "otro")
    from app.core.errores import Conflicto

    with pytest.raises(Conflicto):
        await db.run_sync(service.crear_contrato, familia, p)


async def test_una_familia_que_cancelo_puede_volver(client, db, headers):
    """Documento 03 de TIMU, I.1.10: «Si el usuario desea regresar posteriormente, puede hacerlo
    como usuario nuevo». Sus peludos seguian vigentes en el contrato cancelado, y la base rechazaba
    el nuevo con un «ya existe»."""
    familia, anterior = await fabricas.afiliada(db, hoy() - timedelta(days=200), mascotas=2)
    plan = await db.run_sync(fabricas.plan, "de_vuelta")
    await db.run_sync(service.cancelar, anterior, "Se fue de la ciudad")
    cuerpo = {
        "familia_id": str(familia.id),
        "peludos": [{"mascota_id": str(m.id), "plan_id": str(plan.id)} for m in familia.mascotas],
    }
    anterior_id = anterior.id
    await db.commit()
    resp = await client.post("/api/v1/cartera/contratos", json=cuerpo, headers=headers)
    assert resp.status_code == 201, resp.text
    lineas = await db.execute(
        select(AfiliacionMascota.contrato_id, AfiliacionMascota.activa, func.count()).group_by(
            AfiliacionMascota.contrato_id, AfiliacionMascota.activa
        )
    )
    assert set(lineas.tuples()) == {(anterior_id, False, 2), (UUID(resp.json()["id"]), True, 2)}


@pytest.mark.obligacion("6.2-14", "6.2-15")
async def test_generacion_de_cuotas_es_idempotente(db):
    _, contrato = await fabricas.afiliada(db, date(2026, 1, 10))
    dia = date(2026, 4, 7)
    # Emite febrero, marzo y abril (abril vence el 10, dentro de la ventana de 5 dias).
    assert await db.run_sync(service.generar_cuotas, dia) == 3
    assert await db.run_sync(service.generar_cuotas, dia) == 0
    assert [c.periodo for c in await _cuotas(db, contrato)] == [
        "2026-01",
        "2026-02",
        "2026-03",
        "2026-04",
    ]


@pytest.mark.obligacion("6.23-03")
async def test_congelada_sigue_generando_cuotas(db):
    """Respuesta 49 de TIMU (2026-12-02): congelado se siguen generando y venciendo las
    cuotas."""
    _, contrato = await fabricas.afiliada(db, date(2026, 1, 10))
    contrato.estado = "congelada"
    # La de enero sale al crear el contrato; de febrero a mayo, congelada.
    assert await db.run_sync(service.generar_cuotas, date(2026, 6, 1)) == 4


@pytest.mark.obligacion("6.2-06")
@pytest.mark.obligacion("6.2-14")
async def test_al_reactivarse_no_aparecen_cuotas_vencidas_de_golpe(db):
    """6.2-06 Antes, congelada no se emitia nada y al reactivarse salian de golpe los meses
    congelados, ya vencidos: la familia volvia a congelarse a la manana siguiente con el
    doble de deuda. Ahora lo que se le pide al pagar es todo lo que debe (respuesta 49), y el
    proximo cobro es el corte siguiente, no una fecha pasada (6.2-14)."""
    familia, contrato = await fabricas.afiliada(db, hoy() - timedelta(days=50))
    contrato.estado = "congelada"
    await db.run_sync(service.generar_cuotas, hoy())
    cuenta = await db.run_sync(service.estado_cuenta, familia.id)
    assert cuenta["proximo_cobro"]["fecha"] >= hoy()

    await db.run_sync(
        service.registrar_pago_manual,
        familia_id=familia.id,
        valor=cuenta["saldo_vencido"],
        medio="efectivo",
        referencia="REC-049",
        fecha_pago=None,
        cuota_id=None,
        notas=None,
        usuario_id=None,
    )
    assert contrato.estado == "activa"
    manana = hoy() + timedelta(days=1)
    await db.run_sync(service.generar_cuotas, manana)
    vencidas = [c for c in await _cuotas(db, contrato) if c.fecha_vencimiento < manana]
    assert all(c.estado == "pagada" for c in vencidas)
    assert await db.run_sync(service.reevaluar_estado, contrato, manana) == "sin_cambio"


async def test_saldo_a_favor_se_descuenta_de_la_cuota(db):
    _, contrato = await fabricas.afiliada(db, date(2026, 1, 10))
    contrato.saldo_a_favor = Decimal("10000")
    await db.run_sync(service.generar_cuotas, date(2026, 2, 6))
    febrero = (await _cuotas(db, contrato))[1]
    assert (dinero(febrero.valor_pagado), febrero.estado) == (Decimal("10000.00"), "parcial")
    assert dinero(contrato.saldo_a_favor) == 0


# --- 6.2 Estados, congelamiento y reactivacion -------------------------------------


@pytest.mark.obligacion("6.2-04", "6.2-11", "6.2-13", "6.23-01")
@pytest.mark.obligacion("6.23-02", parte="el estado existe y lo pone una regla")
async def test_estados_por_dias_de_mora_y_reactivacion(db, tareas):
    await db.run_sync(fabricas.plantillas_aprobadas)
    inicio = hoy() - timedelta(days=40)
    familia, contrato = await fabricas.afiliada(db, inicio)
    vence = (await _cuotas(db, contrato))[0].fecha_vencimiento

    # Respuesta 47 de TIMU (2026-12-02): en mora desde el dia siguiente al corte, cinco dias
    # de gracia, y congelada al empezar el dia 6.
    assert await db.run_sync(service.reevaluar_estado, contrato, vence) == "sin_cambio"
    assert (
        await db.run_sync(service.reevaluar_estado, contrato, vence + timedelta(days=1))
        == "en_mora"
    )
    assert familia.estado == "en_mora"
    assert (
        await db.run_sync(service.reevaluar_estado, contrato, vence + timedelta(days=5))
        == "sin_cambio"
    )
    assert (
        await db.run_sync(service.reevaluar_estado, contrato, vence + timedelta(days=6))
        == "congelada"
    )
    assert familia.estado == "congelada"

    await db.run_sync(
        service.registrar_pago_manual,
        familia_id=familia.id,
        valor=Decimal(45000),
        medio="efectivo",
        referencia="REC-001",
        fecha_pago=None,
        cuota_id=None,
        notas=None,
        usuario_id=None,
    )
    assert contrato.estado == "activa"
    assert familia.estado == "activa"
    plantillas = set(
        await db.scalars(select(Mensaje.plantilla).where(Mensaje.familia_id == familia.id))
    )
    assert {"afiliacion_congelada", "afiliacion_reactivada"} <= plantillas


async def _congelar(db):
    await db.run_sync(fabricas.plantillas_aprobadas)
    familia, contrato = await fabricas.afiliada(db, hoy() - timedelta(days=40))
    vence = (await _cuotas(db, contrato))[0].fecha_vencimiento
    congela = vence + timedelta(days=6)
    assert await db.run_sync(service.reevaluar_estado, contrato, congela) == "congelada"
    return familia, contrato, congela


async def _pagar(db, familia, referencia="REC-001", valor=45000):
    await db.run_sync(
        service.registrar_pago_manual,
        familia_id=familia.id,
        valor=Decimal(valor),
        medio="efectivo",
        referencia=referencia,
        fecha_pago=None,
        cuota_id=None,
        notas=None,
        usuario_id=None,
    )


@pytest.mark.obligacion("6.2-06", "P-08")
async def test_la_cobertura_vuelve_24_horas_habiles_despues_de_pagar(db, monkeypatch):
    """Respuestas 48 y 59 de TIMU: confirmado el pago, la cobertura vuelve 24 horas habiles
    despues; un pago del viernes a las 3 p. m. vuelve el lunes a las 3 p. m."""
    familia, contrato, congela = await _congelar(db)
    periodo = await db.scalar(select(PeriodoSinCobertura))
    # Congelada al empezar el dia 6 (respuesta 47).
    assert periodo.desde == datetime.combine(congela, time(), ZONA_NEGOCIO)
    assert periodo.hasta is None
    assert await db.run_sync(contratos.sin_cobertura, contrato) == contratos.SinCobertura(None)

    viernes = datetime(2026, 12, 11, 15, 0, 20, tzinfo=ZONA_NEGOCIO)
    monkeypatch.setattr(service, "ahora", lambda: viernes.astimezone(UTC))
    await _pagar(db, familia)

    lunes = datetime(2026, 12, 14, 15, 1, tzinfo=ZONA_NEGOCIO)  # redondeado al minuto
    assert contrato.estado == "activa"
    assert periodo.hasta == lunes
    # La ficha del panel lo dice: la familia ya figura activa.
    assert familia.cobertura_vuelve == lunes
    espera = await db.run_sync(contratos.sin_cobertura, contrato, lunes - timedelta(seconds=1))
    assert espera == contratos.SinCobertura(lunes)
    assert await db.run_sync(contratos.sin_cobertura, contrato, lunes) is None
    aviso = await db.scalar(select(Mensaje).where(Mensaje.plantilla == "afiliacion_reactivada"))
    assert aviso.variables[1] == "el lunes 14 de diciembre a las 3:01 p. m."


@pytest.mark.obligacion("6.2-06")
async def test_en_los_dias_de_gracia_pagar_no_hace_esperar(db):
    """Solo espera quien estaba congelado (decidido con el usuario el 2026-12-04): en mora la
    familia nunca perdio la cobertura."""
    await db.run_sync(fabricas.plantillas_aprobadas)
    familia, contrato = await fabricas.afiliada(db, hoy() - timedelta(days=40))
    vence = (await _cuotas(db, contrato))[0].fecha_vencimiento
    assert await db.run_sync(service.reevaluar_estado, contrato, vence + timedelta(days=1)) == (
        "en_mora"
    )
    await _pagar(db, familia)
    assert contrato.estado == "activa"
    assert await db.scalar(select(func.count()).select_from(PeriodoSinCobertura)) == 0
    assert await db.run_sync(contratos.sin_cobertura, contrato) is None


@pytest.mark.obligacion("6.23-08", parte="congelada, sin orientacion ni remisiones")
async def test_cancelar_una_congelada_cierra_su_periodo_sin_cobertura(db):
    """La cancelada no cubre por su estado; un periodo abierto dejaria sin cobertura, al mirar
    por familia (la clinica aliada), el contrato que la familia firme despues."""
    familia, contrato, _ = await _congelar(db)
    await db.run_sync(service.cancelar, contrato, "Se muda de ciudad")
    periodo = await db.scalar(select(PeriodoSinCobertura))
    assert periodo.hasta is not None
    assert await db.run_sync(contratos.periodo_sin_cobertura, familia.id) is None


@pytest.mark.obligacion("6.2-06")
async def test_la_ficha_dice_cuando_vuelve_la_cobertura(client, db, headers):
    """En la espera la familia figura activa: la ficha del panel da cuando vuelve la cobertura."""
    familia, _, _ = await _congelar(db)
    await _pagar(db, familia)
    familia_id, vuelve = familia.id, familia.cobertura_vuelve
    await db.commit()
    ficha = (await client.get(f"/api/v1/familias/{familia_id}", headers=headers)).json()
    assert ficha["estado"] == "activa"
    assert datetime.fromisoformat(ficha["cobertura_vuelve"]) == vuelve


@pytest.mark.obligacion("6.2-06")
async def test_cancelar_en_la_espera_borra_cuando_vuelve_la_cobertura(db):
    """La ficha no dice que la cobertura vuelve a una familia cancelada."""
    familia, contrato, _ = await _congelar(db)
    await _pagar(db, familia)
    assert familia.cobertura_vuelve is not None
    await db.run_sync(service.cancelar, contrato, "Se muda de ciudad")
    assert familia.cobertura_vuelve is None


# --- 6.2 Avisos -------------------------------------------------------------------------


@pytest.mark.obligacion("6.2-03")
async def test_avisos_escalonados_sin_repetir(db):
    await db.run_sync(fabricas.plantillas_aprobadas)
    _, contrato = await fabricas.afiliada(db, date(2026, 1, 10))
    vence = date(2026, 1, 10)

    assert await db.run_sync(service.avisar_mora, contrato, vence + timedelta(days=1)) == "mora_1"
    assert await db.run_sync(service.avisar_mora, contrato, vence + timedelta(days=1)) is None
    # El proceso no corrio del dia 2 al 5: se envia solo el aviso mas avanzado.
    assert await db.run_sync(service.avisar_mora, contrato, vence + timedelta(days=5)) == "mora_5"
    avisos = {a.clave: a.omitido for a in await db.scalars(select(AvisoCartera))}
    assert avisos == {"mora_1": False, "mora_3": True, "mora_5": False}


@pytest.mark.obligacion("6.2-04")
@pytest.mark.obligacion("6.2-05", parte="el aviso antes de congelar y antes de cancelar")
async def test_los_avisos_llegan_antes_de_congelar_y_de_cancelar(db):
    """Respuesta 47: congelada el dia 6 y cancelada el 30. Los avisos provisionales (TIMU no dio
    sus dias) van antes de cada uno: el de congelamiento el dia 5, en mora, y el de cancelacion
    el 25, ya congelada, que antes no recibia ninguno."""
    await db.run_sync(fabricas.plantillas_aprobadas)
    familia, contrato = await fabricas.afiliada(db, hoy() - timedelta(days=40))
    vence = (await _cuotas(db, contrato))[0].fecha_vencimiento

    await db.run_sync(service.revisar_cartera, vence + timedelta(days=5))
    assert contrato.estado == "en_mora"
    await db.run_sync(service.revisar_cartera, vence + timedelta(days=25))
    assert contrato.estado == "congelada"
    enviados = list(
        await db.scalars(
            select(Mensaje.plantilla).where(Mensaje.familia_id == familia.id).order_by(Mensaje.id)
        )
    )
    assert enviados == [
        "aviso_congelamiento",
        "afiliacion_congelada",
        "aviso_cancelacion",
    ]


@pytest.mark.obligacion("6.23-04")
@pytest.mark.obligacion("6.2-05", parte="la cancelacion a los 30 dias por regla")
async def test_a_los_30_dias_sin_pago_se_cancela_sola(db, tareas):
    """Respuesta 47 de TIMU (2026-12-02): si pasan 30 dias calendario sin registrar el pago, la
    plataforma cancela el plan sola, sin intervencion de Administracion. Pasa por
    `cartera.cancelar`, con toda su propagacion (unidad 4), y se le avisa a la familia."""
    await db.run_sync(fabricas.plantillas_aprobadas)
    familia, contrato = await fabricas.afiliada(db, hoy() - timedelta(days=40))
    vence = (await _cuotas(db, contrato))[0].fecha_vencimiento
    await db.run_sync(service.generar_cuotas, vence + timedelta(days=29))

    resumen = await db.run_sync(service.revisar_cartera, vence + timedelta(days=29))
    assert contrato.estado == "congelada"
    resumen = await db.run_sync(service.revisar_cartera, vence + timedelta(days=30))
    assert resumen.transiciones == {"cancelada": 1}
    assert (contrato.estado, familia.estado) == ("cancelada", "cancelada")
    assert service.MOTIVO_CANCELADA_POR_MORA in familia.notas
    # Lo vencido se sigue cobrando (6.2-12); lo que aun no vencia se anula.
    cuotas = await _cuotas(db, contrato)
    assert {c.estado for c in cuotas if c.fecha_vencimiento <= hoy()} == {"pendiente"}
    plantillas = set(
        await db.scalars(select(Mensaje.plantilla).where(Mensaje.familia_id == familia.id))
    )
    assert "afiliacion_cancelada" in plantillas
    # Un contrato cancelado no se revisa ni recibe mas avisos.
    resumen = await db.run_sync(service.revisar_cartera, vence + timedelta(days=31))
    assert (resumen.revisados, resumen.avisos) == (0, 0)


@pytest.mark.obligacion("6.23-04")
async def test_un_pago_no_cancela_aunque_quede_deuda_de_30_dias(db):
    """Quien paga una cuota antigua y aun debe otra de mas de 30 dias no se cancela al pagar: lo
    decide la revision diaria. Pasaba al pagar las vencidas una a una (operacion_demo, el
    2026-12-03): tras la primera, la siguiente seguia vencida y el contrato se cancelaba en medio
    de los pagos."""
    familia, contrato = await fabricas.afiliada(db, hoy() - timedelta(days=70))
    await db.run_sync(service.generar_cuotas, hoy())
    contrato.estado = "congelada"
    primera = (await _cuotas(db, contrato))[0]
    await db.run_sync(
        service.registrar_pago_manual,
        familia_id=familia.id,
        valor=dinero(primera.valor),
        medio="efectivo",
        referencia="REC-070",
        fecha_pago=None,
        cuota_id=primera.id,
        notas=None,
        usuario_id=None,
    )
    assert contrato.estado == "congelada"
    resumen = await db.run_sync(service.revisar_cartera, hoy())
    assert resumen.transiciones == {"cancelada": 1}


async def test_el_aviso_de_mora_que_no_sale_se_vuelve_a_intentar_hasta_el_tope(
    db, tareas, en_worker, monkeypatch
):
    """IB-40 (unidad 8d-3, parte 4, decidido con el usuario el 2026-12-18): el aviso de mora quedaba
    registrado al encolar su mensaje y, si no salia, no se volvia a enviar. Ahora el anuncio de
    que no salio lo deja pendiente y la revision diaria lo intenta otra vez, hasta
    `TOPE_AVISOS` veces. Un anuncio repetido no cuenta dos veces."""
    monkeypatch.setattr(settings, "WHATSAPP_API_KEY_ATENCION", "")
    monkeypatch.setattr(settings, "WHATSAPP_API_KEY_COMERCIAL", "")
    await db.run_sync(fabricas.plantillas_aprobadas)
    _, contrato = await fabricas.afiliada(db, date(2026, 1, 10))
    dia = date(2026, 1, 11)
    for intento in range(1, comunicaciones.TOPE_AVISOS + 1):
        assert await db.run_sync(service.avisar_mora, contrato, dia) == "mora_1"
        aviso = await db.scalar(select(AvisoCartera).where(AvisoCartera.clave == "mora_1"))
        mensaje_id = aviso.mensaje_id
        assert await db.run_sync(comunicaciones.procesar_envio, mensaje_id) == "sin_configurar"
        anunciados = await tareas.de(tareas_cartera.TAREA_AVISO_NO_SALIO)
        assert anunciados[-1] == (str(mensaje_id),)
        assert await en_worker(tareas_cartera.aviso_no_salio, str(mensaje_id)) == 1
        assert await en_worker(tareas_cartera.aviso_no_salio, str(mensaje_id)) == 0
        assert (aviso.no_salio, aviso.sin_salir) == (True, intento)
    # Agotado el tope, no se vuelve a intentar.
    assert await db.run_sync(service.avisar_mora, contrato, dia) is None


async def test_el_aviso_que_no_salio_y_ya_no_toca_queda_omitido(db):
    """Si para cuando se reintenta ya toca un aviso mas avanzado, sale ese, y el que no salio
    queda omitido como los demas que el proceso no alcanzo, sin repetirse."""
    await db.run_sync(fabricas.plantillas_aprobadas)
    _, contrato = await fabricas.afiliada(db, date(2026, 1, 10))
    assert await db.run_sync(service.avisar_mora, contrato, date(2026, 1, 11)) == "mora_1"
    aviso = await db.scalar(select(AvisoCartera).where(AvisoCartera.clave == "mora_1"))
    assert await db.run_sync(service.aviso_no_salio, aviso.mensaje_id) == 1
    assert await db.run_sync(service.avisar_mora, contrato, date(2026, 1, 15)) == "mora_5"
    avisos = {a.clave: (a.omitido, a.no_salio) for a in await db.scalars(select(AvisoCartera))}
    assert avisos == {
        "mora_1": (True, False),
        "mora_3": (True, False),
        "mora_5": (False, False),
    }
    assert await db.run_sync(service.avisar_mora, contrato, date(2026, 1, 15)) is None


@pytest.mark.obligacion("6.2-03")
async def test_sin_plantilla_el_aviso_se_reintenta(db):
    _, contrato = await fabricas.afiliada(db, date(2026, 1, 10))
    assert await db.run_sync(service.avisar_mora, contrato, date(2026, 1, 12)) is None
    assert await db.scalar(select(func.count()).select_from(AvisoCartera)) == 0


@pytest.mark.obligacion("6.2-13")
async def test_revision_diaria(db):
    await db.run_sync(fabricas.plantillas_aprobadas)
    await fabricas.afiliada(db, date(2026, 1, 10))
    await fabricas.afiliada(db, date(2026, 1, 10), telefono="+573109998877")
    resumen = await db.run_sync(service.revisar_cartera, date(2026, 1, 13))
    assert resumen.revisados == 2
    assert resumen.transiciones == {"en_mora": 2}
    assert resumen.avisos == 2


# --- 6.2 Pagos manuales -----------------------------------------------------------------


@pytest.mark.obligacion("6.2-12")
async def test_pago_se_aplica_de_la_cuota_mas_antigua_y_sobra_saldo(
    client: AsyncClient, db, headers
):
    familia, contrato = await fabricas.afiliada(db, date(2026, 1, 10))
    await db.run_sync(service.generar_cuotas, date(2026, 2, 6))
    await db.commit()
    resp = await client.post(
        "/api/v1/cartera/pagos",
        json={
            "familia_id": str(familia.id),
            "valor": "100000",
            "medio": "transferencia",
            "referencia": "TRF-778",
        },
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    enero, febrero = await _cuotas(db, contrato)
    await db.refresh(enero)
    await db.refresh(febrero)
    await db.refresh(contrato)
    assert (enero.estado, febrero.estado) == ("pagada", "pagada")
    assert dinero(contrato.saldo_a_favor) == Decimal("10000.00")

    duplicado = await client.post(
        "/api/v1/cartera/pagos",
        json={
            "familia_id": str(familia.id),
            "valor": "1",
            "medio": "efectivo",
            "referencia": "TRF-778",
        },
        headers=headers,
    )
    assert duplicado.status_code == 409


async def test_pago_a_cuota_de_otra_familia(client: AsyncClient, db, headers):
    _, contrato = await fabricas.afiliada(db, date(2026, 1, 10))
    otra = await db.run_sync(fabricas.familia, telefono="+573157778899")
    cuota = (await _cuotas(db, contrato))[0]
    await db.commit()
    resp = await client.post(
        "/api/v1/cartera/pagos",
        json={
            "familia_id": str(otra.id),
            "valor": "1000",
            "medio": "efectivo",
            "referencia": "X-1",
            "cuota_id": str(cuota.id),
        },
        headers=headers,
    )
    assert resp.status_code == 422


# --- 6.2 Estado de cuenta ---------------------------------------------------------------


@pytest.mark.obligacion("6.1-09", "6.2-14")
async def test_estado_de_cuenta(client: AsyncClient, db, headers):
    inicio = hoy() - timedelta(days=15)
    familia, contrato = await fabricas.afiliada(db, inicio)
    await db.commit()
    resp = await client.get(f"/api/v1/cartera/familias/{familia.id}/estado-cuenta", headers=headers)
    cuenta = resp.json()
    assert cuenta["saldo_vencido"] == "45000.00"
    assert cuenta["dias_mora"] == (hoy() - (await _cuotas(db, contrato))[0].fecha_vencimiento).days
    assert cuenta["proximo_cobro"]["fecha"] == str(
        sumar_meses(inicio, 1).replace(day=contrato.dia_corte)
    )
    assert len(cuenta["cuotas"]) == 1


# --- 6.4 Renovacion ---------------------------------------------------------------------


@pytest.mark.obligacion("6.4-01", "6.4-05")
async def test_renovacion_genera_una_tarea(db):
    _, contrato = await fabricas.afiliada(db, hoy() - timedelta(days=340))
    assert await db.run_sync(service.detectar_renovaciones) == 1
    assert await db.run_sync(service.detectar_renovaciones) == 0
    tarea = await db.scalar(select(Tarea))
    assert (tarea.area, tarea.contrato_id) == ("comercial", contrato.id)

    anterior = contrato.fecha_renovacion
    await db.run_sync(service.renovar, contrato)
    assert contrato.fecha_renovacion == sumar_meses(anterior, 12)


# --- 6.2 Webhook de la pasarela ---------------------------------------------------------


def _evento(referencia: str, centavos: int, estado: str = "APPROVED", tx_id: str = "tx-1") -> dict:
    tx = {
        "id": tx_id,
        "reference": referencia,
        "status": estado,
        "amount_in_cents": centavos,
        "payment_method_type": "CARD",
    }
    props = ["transaction.id", "transaction.status", "transaction.amount_in_cents"]
    timestamp = 1790000000
    cadena = f"{tx_id}{estado}{centavos}{timestamp}{settings.WOMPI_EVENTS_SECRET}"
    return {
        "event": "transaction.updated",
        "data": {"transaction": tx},
        "signature": {"properties": props, "checksum": hashlib.sha256(cadena.encode()).hexdigest()},
        "timestamp": timestamp,
    }


@pytest.fixture
def secreto_wompi(monkeypatch):
    monkeypatch.setattr(settings, "WOMPI_EVENTS_SECRET", "secreto-eventos")


async def _pago_pendiente(db, familia, contrato, referencia="WEB-1", valor=45000) -> Pago:
    pago = Pago(
        familia_id=familia.id,
        contrato_id=contrato.id,
        referencia_externa=referencia,
        proveedor="wompi",
        valor=valor,
        estado="pendiente",
    )
    db.add(pago)
    await db.flush()
    return pago


@pytest.mark.obligacion("6.2-12")
async def test_webhook_idempotente_y_conciliacion(client: AsyncClient, db, secreto_wompi, tareas):
    familia, contrato = await fabricas.afiliada(db, date(2026, 1, 10))
    pago = await _pago_pendiente(db, familia, contrato)
    await db.commit()
    evento = _evento("WEB-1", 4_500_000)

    primero = await client.post("/api/v1/webhooks/pagos", json=evento)
    segundo = await client.post("/api/v1/webhooks/pagos", json=evento)
    assert (primero.json()["status"], segundo.json()["status"]) == ("encolado", "duplicado")
    assert await db.scalar(select(func.count()).select_from(EventoPasarela)) == 1
    (evento_id,) = await tareas.de(pasarela.TAREA_PROCESAR_EVENTO)

    from uuid import UUID

    assert await db.run_sync(pasarela.procesar_evento, UUID(evento_id[0])) == "procesado"
    await db.refresh(pago)
    assert (pago.estado, pago.aplicado) == ("aprobado", True)
    # Reprocesar no aplica el pago dos veces.
    await db.run_sync(pasarela.procesar_evento, UUID(evento_id[0]), forzar=True)
    cuota = (await _cuotas(db, contrato))[0]
    assert dinero(cuota.valor_pagado) == Decimal("45000.00")


async def test_webhook_con_firma_invalida(client: AsyncClient, secreto_wompi):
    evento = _evento("WEB-1", 100)
    evento["signature"]["checksum"] = "0" * 64
    assert (await client.post("/api/v1/webhooks/pagos", json=evento)).status_code == 401


async def test_monto_distinto_queda_en_error(db, secreto_wompi):
    familia, contrato = await fabricas.afiliada(db, date(2026, 1, 10))
    await _pago_pendiente(db, familia, contrato)
    registro, _ = await db.run_sync(pasarela.registrar_evento, _evento("WEB-1", 100))
    assert await db.run_sync(pasarela.procesar_evento, registro.id) == "error"
    assert "no coincide" in registro.error


# --- Lo que se debe de un contrato cancelado (unidad 61) ------------------------------------


async def _cancelado_que_debe(db):
    """Contrato de hace cuarenta dias, con sus cuotas vencidas sin pagar, cancelado hoy."""
    familia, contrato = await fabricas.afiliada(db, hoy() - timedelta(days=40))
    await db.run_sync(service.generar_cuotas, hoy())
    await db.run_sync(service.cancelar, contrato, "No volvio a pagar")
    return familia, contrato


@pytest.mark.obligacion("6.2-12")
async def test_lo_que_se_debe_de_un_contrato_cancelado_se_registra_desde_el_panel(
    client: AsyncClient, db, headers
):
    """Reproducido el 2026-12-01: el panel rechazaba el pago («no tiene un contrato vigente»)
    aunque la familia debiera cuotas vencidas. Se aplica a lo que debe y el contrato sigue
    cancelado (decidido con el usuario el 2026-12-02)."""
    familia, contrato = await _cancelado_que_debe(db)
    abiertas = await db.run_sync(service.cuotas_abiertas, contrato.id)
    assert abiertas, "la prueba necesita cuotas vencidas sin pagar"
    deuda = sum(dinero(c.valor) - dinero(c.valor_pagado) for c in abiertas)
    familia_id, contrato_id = familia.id, contrato.id
    await db.commit()
    resp = await client.post(
        "/api/v1/cartera/pagos",
        json={
            "familia_id": str(familia_id),
            "valor": str(deuda),
            "medio": "transferencia",
            "referencia": "TRF-DEUDA",
        },
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    await db.refresh(contrato)
    assert contrato.estado == "cancelada"
    assert await db.run_sync(service.cuotas_abiertas, contrato_id) == []
    # Lo registro alguien del equipo: no hay a quien avisar.
    abiertas_tareas = select(func.count()).where(
        Tarea.familia_id == familia_id, Tarea.estado != "cerrada"
    )
    assert await db.scalar(abiertas_tareas) == 0


@pytest.mark.obligacion("6.2-12")
@pytest.mark.parametrize("debia", [True, False])
async def test_un_pago_que_llega_despues_de_cancelar_deja_tarea_a_cartera(db, secreto_wompi, debia):
    """Reproducido el 2026-12-01: iniciado antes de cancelar y aprobado despues, el pago se
    aplicaba y nadie se enteraba. Que se hace con quien paga despues de cancelado espera la
    respuesta 47 de TIMU: Cartera se entera y lo decide con la familia."""
    familia, contrato = await fabricas.afiliada(db, hoy() - timedelta(days=40))
    await db.run_sync(service.generar_cuotas, hoy())
    if not debia:
        abiertas = await db.run_sync(service.cuotas_abiertas, contrato.id)
        await db.run_sync(
            lambda s: service.registrar_pago_manual(
                s,
                familia_id=familia.id,
                valor=sum(dinero(c.valor) for c in abiertas),
                medio="transferencia",
                referencia="T-AL-DIA",
                fecha_pago=None,
                cuota_id=None,
                notas=None,
                usuario_id=None,
            )
        )
    pago = await _pago_pendiente(db, familia, contrato, valor=500000)
    await db.run_sync(service.cancelar, contrato, "No volvio a pagar")
    registro, _ = await db.run_sync(pasarela.registrar_evento, _evento("WEB-1", 50_000_000))
    assert await db.run_sync(pasarela.procesar_evento, registro.id) == "procesado"
    assert (pago.estado, pago.aplicado, contrato.estado) == ("aprobado", True, "cancelada")
    assert await db.run_sync(service.cuotas_abiertas, contrato.id) == []
    [tarea] = (
        await db.scalars(
            select(Tarea).where(Tarea.familia_id == familia.id, Tarea.estado != "cerrada")
        )
    ).all()
    assert (tarea.area, tarea.prioridad, tarea.contrato_id) == ("cartera", "alta", contrato.id)
    assert "WEB-1" in tarea.descripcion and "saldo a favor" in tarea.descripcion
    assert ("Se aplicó a lo que debía" in tarea.descripcion) is debia


class WompiFalso:
    def __init__(self, respuestas: list) -> None:
        self.respuestas = list(respuestas)
        self.cobros: list[dict] = []

    def cobrar_fuente(self, **kwargs):
        self.cobros.append(kwargs)
        r = self.respuestas.pop(0)
        if isinstance(r, Exception):
            raise r
        return {"id": f"tx-{len(self.cobros)}", "status": r}

    def consultar_transaccion(self, tx_id):
        return {
            "id": tx_id,
            "reference": "WEB-1",
            "status": "APPROVED",
            "amount_in_cents": 4_500_000,
        }

    def tokens_aceptacion(self):
        return TokensAceptacion(politica="acc", datos_personales="datos")

    def crear_fuente_pago(self, token, email, tokens):
        assert tokens == self.tokens_aceptacion()
        return "3891"


async def test_evento_perdido_se_recupera(db):
    familia, contrato = await fabricas.afiliada(db, date(2026, 1, 10))
    pago = await _pago_pendiente(db, familia, contrato)
    evento = await db.run_sync(pasarela.recuperar_transaccion, "tx-99", WompiFalso([]))
    assert evento.estado == "procesado"
    assert pago.estado == "aprobado"


# --- 6.2 Cobro recurrente ---------------------------------------------------------------


async def _cobrar(db, dia, wompi) -> dict:
    """En el worker cada paso abre su transaccion (sesion_worker); en la prueba todos
    comparten la de la prueba, que se revierte al final."""
    return await db.run_sync(
        lambda s: pasarela.cobrar_recurrentes(lambda: nullcontext(s), dia, wompi)
    )


async def _con_tarjeta(db, familia) -> None:
    await db.run_sync(
        pasarela.registrar_medio,
        familia,
        token_tarjeta="tok",
        email="a@b.co",
        marca=None,
        ultimos4=None,
        cliente=WompiFalso([]),
    )


@pytest.mark.obligacion("6.2-03")
async def test_cobro_recurrente_con_reintentos(db):
    familia, contrato = await fabricas.afiliada(db, date(2026, 1, 10))
    await db.run_sync(
        pasarela.registrar_medio,
        familia,
        token_tarjeta="tok_test",
        email="a@b.co",
        marca="VISA",
        ultimos4="4242",
        cliente=WompiFalso([]),
    )
    wompi = WompiFalso(["DECLINED", ErrorPasarela("fondos", temporal=False), "APPROVED"])
    vence = date(2026, 1, 10)

    assert (await _cobrar(db, vence, wompi))["rechazados"] == 1
    # Dia 2: aun no toca el segundo intento (calendario 0, 3, 7).
    assert (await _cobrar(db, vence + timedelta(days=2), wompi))["intentados"] == 0
    assert (await _cobrar(db, vence + timedelta(days=3), wompi))["rechazados"] == 1
    assert (await _cobrar(db, vence + timedelta(days=7), wompi))["aprobados"] == 1
    assert wompi.cobros[0]["valor_centavos"] == 4_500_000
    cuota = (await _cuotas(db, contrato))[0]
    assert cuota.estado == "pagada"
    assert [
        i.estado for i in await db.scalars(select(IntentoCobro).order_by(IntentoCobro.numero))
    ] == ["rechazado", "rechazado", "aprobado"]


async def test_cobro_recurrente_agotado_crea_tarea(db):
    familia, _ = await fabricas.afiliada(db, date(2026, 1, 10))
    await db.run_sync(
        pasarela.registrar_medio,
        familia,
        token_tarjeta="tok",
        email="a@b.co",
        marca=None,
        ultimos4=None,
        cliente=WompiFalso([]),
    )
    wompi = WompiFalso(["DECLINED"] * 3)
    for dias in (0, 3, 7, 8):
        await _cobrar(db, date(2026, 1, 10) + timedelta(days=dias), wompi)
    tarea = await db.scalar(select(Tarea).where(Tarea.origen == "cobro_recurrente"))
    assert (tarea.area, tarea.prioridad) == ("cartera", "alta")


async def test_nueva_tarjeta_desactiva_la_anterior(db):
    from app.modules.cartera.models import MedioPagoRecurrente

    familia = await db.run_sync(fabricas.familia)
    for token in ("tok1", "tok2"):
        await db.run_sync(
            pasarela.registrar_medio,
            familia,
            token_tarjeta=token,
            email="a@b.co",
            marca=None,
            ultimos4=None,
            cliente=WompiFalso([]),
        )
    activos = await db.scalar(
        select(func.count())
        .select_from(MedioPagoRecurrente)
        .where(MedioPagoRecurrente.activo.is_(True))
    )
    assert activos == 1


async def test_familia_sin_contrato_no_recibe_pago(db):
    familia = await db.run_sync(fabricas.familia)
    from app.core.errores import ReglaNegocio

    with pytest.raises(ReglaNegocio):
        await db.run_sync(
            service.registrar_pago_manual,
            familia_id=familia.id,
            valor=Decimal(1),
            medio="efectivo",
            referencia="R",
            fecha_pago=None,
            cuota_id=None,
            notas=None,
            usuario_id=None,
        )
    assert isinstance(familia, Familia)


async def test_cobro_pendiente_lo_confirma_el_webhook(db):
    """Lo normal en Wompi: la transaccion nace PENDING y se aprueba por webhook. El pago
    ya esta registrado cuando el evento llega, asi que se concilia."""
    familia, contrato = await fabricas.afiliada(db, date(2026, 1, 10))
    await _con_tarjeta(db, familia)
    wompi = WompiFalso(["PENDING"])
    assert (await _cobrar(db, date(2026, 1, 10), wompi))["intentados"] == 1
    pago = await db.scalar(select(Pago).where(Pago.referencia_externa.like("REC-%")))
    assert (pago.estado, pago.id_transaccion) == ("pendiente", "tx-1")

    registro, _ = await db.run_sync(
        pasarela.registrar_evento, _evento(pago.referencia_externa, 4_500_000)
    )
    assert await db.run_sync(pasarela.procesar_evento, registro.id) == "procesado"
    assert pago.estado == "aprobado"
    assert (await _cuotas(db, contrato))[0].estado == "pagada"
    # Mientras habia un intento pendiente no se intento cobrar de nuevo.
    assert len(wompi.cobros) == 1


async def test_un_cobro_que_falla_no_detiene_a_los_demas(db):
    primera, _ = await fabricas.afiliada(db, date(2026, 1, 10))
    segunda, contrato2 = await fabricas.afiliada(db, date(2026, 1, 10), telefono="+573002223344")
    await _con_tarjeta(db, primera)
    await _con_tarjeta(db, segunda)
    wompi = WompiFalso([RuntimeError("se cayo la red a mitad"), "APPROVED"])
    resumen = await _cobrar(db, date(2026, 1, 10), wompi)
    assert (resumen["errores"], resumen["aprobados"]) == (1, 1)
    # El intento que fallo quedo registrado: no se vuelve a cobrar como si fuera nuevo.
    assert await db.scalar(select(func.count()).select_from(IntentoCobro)) == 2


async def test_conciliar_pendientes_consulta_la_pasarela(db, monkeypatch):
    familia, contrato = await fabricas.afiliada(db, date(2026, 1, 10))
    await _con_tarjeta(db, familia)
    await _cobrar(db, date(2026, 1, 10), WompiFalso(["PENDING"]))
    pago = await db.scalar(select(Pago).where(Pago.referencia_externa.like("REC-%")))

    class Consulta(WompiFalso):
        def consultar_transaccion(self, tx_id):
            return {
                "id": tx_id,
                "reference": pago.referencia_externa,
                "status": "APPROVED",
                "amount_in_cents": 4_500_000,
            }

    from datetime import timedelta as td

    resumen = await db.run_sync(pasarela.conciliar_pendientes, Consulta([]), td(seconds=-1))
    assert resumen["conciliados"] == 1
    assert pago.estado == "aprobado"


@pytest.mark.obligacion("6.23-04", parte="cancelar a mano y lo que arrastra")
async def test_baja_de_familia_cancela_contrato_y_tarjeta(db):
    """Revision F1: dar de baja dejaba el contrato vigente y se seguia facturando."""
    from app.modules.afiliaciones import ciclo
    from app.modules.cartera.models import MedioPagoRecurrente

    familia, contrato = await fabricas.afiliada(db, date(2026, 1, 10))
    await _con_tarjeta(db, familia)
    await db.run_sync(ciclo.dar_de_baja, familia, "se fue del pais")
    assert contrato.estado == "cancelada"
    assert await db.run_sync(service.generar_cuotas, date(2026, 4, 8)) == 0
    medio = await db.scalar(select(MedioPagoRecurrente))
    assert medio.activo is False


@pytest.mark.obligacion("6.23-07")
@pytest.mark.parametrize("al_dia", [False, True])
async def test_cancelar_cierra_las_tareas_salvo_las_de_cartera_con_deuda(db, al_dia):
    """Problema de diseno 1: lo que se debe se sigue cobrando, y su tarea con ello."""
    familia, contrato = await fabricas.afiliada(db, hoy())
    if al_dia:
        [cuota] = await _cuotas(db, contrato)
        await db.run_sync(
            lambda s: service.registrar_pago_manual(
                s,
                familia_id=familia.id,
                valor=dinero(cuota.valor),
                medio="transferencia",
                referencia="T-1",
                fecha_pago=None,
                cuota_id=None,
                notas=None,
                usuario_id=None,
            )
        )
    for area in ("cartera", "comercial"):
        await db.run_sync(
            lambda s, a=area: tareas.crear(s, titulo=f"De {a}", area=a, familia_id=familia.id)
        )
    await db.run_sync(service.cancelar, contrato, "No volvio a pagar")
    abiertas = await db.scalars(
        select(Tarea.area).where(Tarea.familia_id == familia.id, Tarea.estado != "cerrada")
    )
    assert set(abiertas) == (set() if al_dia else {"cartera"})


@pytest.mark.obligacion("6.23-06", parte="el evento contrato.estado_cambiado")
async def test_cada_cambio_de_estado_del_contrato_se_publica(db):
    """Problema de diseno 1: el motor (problemas 4 y 10) se colgara de este evento."""
    familia, contrato = await fabricas.afiliada(db, hoy() - timedelta(days=3))
    assert await db.run_sync(service.reevaluar_estado, contrato) == "en_mora"
    await db.run_sync(service.cancelar, contrato, "Sin pago")
    eventos = await db.scalars(
        select(EventoSaliente.datos)
        .where(EventoSaliente.nombre == service.EVENTO_ESTADO)
        .order_by(EventoSaliente.id)
    )
    ids = {"contrato_id": str(contrato.id), "familia_id": str(familia.id)}
    assert list(eventos) == [
        {**ids, "estado_anterior": "activa", "estado_nuevo": "en_mora"},
        {**ids, "estado_anterior": "en_mora", "estado_nuevo": "cancelada"},
    ]


async def test_un_contrato_con_error_no_frena_la_generacion(db, monkeypatch):
    _, roto = await fabricas.afiliada(db, date(2026, 1, 10))
    _, sano = await fabricas.afiliada(db, date(2026, 1, 10), telefono="+573002223344")
    real = service.contratos.aplicar_cambios_programados

    def falla_para_uno(sesion, contrato, hasta):
        if contrato.id == roto.id:
            raise RuntimeError("dato corrupto")
        return real(sesion, contrato, hasta)

    monkeypatch.setattr(service.contratos, "aplicar_cambios_programados", falla_para_uno)
    assert await db.run_sync(service.generar_cuotas, date(2026, 2, 8)) == 1
    assert len(await _cuotas(db, sano)) == 2


async def test_listado_de_cartera_los_mas_atrasados_primero(client: AsyncClient, db, headers):
    al_dia, _ = await fabricas.afiliada(db, hoy(), telefono="+573001000001")
    moroso, _ = await fabricas.afiliada(db, hoy() - timedelta(days=40), telefono="+573001000002")
    await db.run_sync(service.generar_cuotas, hoy())
    await db.commit()
    todos = (await client.get("/api/v1/cartera/contratos", headers=headers)).json()
    assert todos["total"] == 2
    primero = todos["items"][0]
    assert primero["familia_id"] == str(moroso.id) and primero["dias_mora"] >= 30
    assert float(primero["saldo_vencido"]) > 0
    solo = (
        await client.get("/api/v1/cartera/contratos", params={"solo_mora": True}, headers=headers)
    ).json()
    assert [c["familia_id"] for c in solo["items"]] == [str(moroso.id)]


async def test_la_bandeja_cambia_de_orden(client: AsyncClient, db, headers):
    """DEU-79: la bandeja solo iba de los mas atrasados a los menos. Ahora tambien por mayor
    saldo vencido y por nombre del titular."""
    zoe, _ = await fabricas.afiliada(db, hoy() - timedelta(days=40), telefono="+573001000001")
    abel, _ = await fabricas.afiliada(db, hoy() - timedelta(days=100), telefono="+573001000002")
    zoe.titular_nombre, abel.titular_nombre = "Zoe Zuluaga", "Abel Arango"
    await db.run_sync(service.generar_cuotas, hoy())
    await db.commit()

    async def ids(**params) -> list[str]:
        resp = await client.get("/api/v1/cartera/contratos", params=params, headers=headers)
        assert resp.status_code == 200, resp.text
        return [c["familia_id"] for c in resp.json()["items"]]

    # Abel debe mas cuotas: es el mas atrasado y el de mayor saldo; por nombre tambien va primero.
    assert await ids() == [str(abel.id), str(zoe.id)]
    assert await ids(orden="saldo") == [str(abel.id), str(zoe.id)]
    assert await ids(orden="titular") == [str(abel.id), str(zoe.id)]
    zoe.titular_nombre = "Aaron Zuluaga"
    await db.commit()
    assert await ids(orden="titular") == [str(zoe.id), str(abel.id)]
    resp = await client.get("/api/v1/cartera/contratos", params={"orden": "x"}, headers=headers)
    assert resp.status_code == 422


@pytest.mark.obligacion("6.2-08", "6.4-01")
async def test_la_bandeja_separa_la_mora_de_lo_que_esta_por_renovar(
    client: AsyncClient, db, headers
):
    await fabricas.afiliada(db, hoy(), telefono="+573001000001")
    moroso, _ = await fabricas.afiliada(db, hoy() - timedelta(days=40), telefono="+573001000002")
    pronto, contrato = await fabricas.afiliada(db, hoy(), telefono="+573001000003")
    despues, otro = await fabricas.afiliada(db, hoy(), telefono="+573001000004")
    await db.run_sync(service.generar_cuotas, hoy())
    # Dentro de la ventana de 90 dias se puede renovar ya; los demas renuevan en un ano.
    contrato.fecha_renovacion = hoy() + timedelta(days=30)
    otro.fecha_renovacion = hoy() + timedelta(days=60)
    await db.commit()

    recuentos = (await client.get("/api/v1/cartera/contratos/recuentos", headers=headers)).json()
    assert recuentos == {"en_mora": 1, "por_renovar": 2, "todos": 4}

    por_renovar = (
        await client.get("/api/v1/cartera/contratos", params={"por_renovar": True}, headers=headers)
    ).json()["items"]
    # Los que vencen antes, primero; todos se pueden renovar ya.
    assert [c["familia_id"] for c in por_renovar] == [str(pronto.id), str(despues.id)]
    assert all(c["renovable"] for c in por_renovar)

    todos = (await client.get("/api/v1/cartera/contratos", headers=headers)).json()["items"]
    fila = next(c for c in todos if c["familia_id"] == str(moroso.id))
    assert fila["renovable"] is False
    # El plan con el color del catalogo, para pintar su marcador sin deducirlo del nombre.
    assert fila["planes"] == [{"nombre": fila["plan"], "color": "verde"}]


# --- Endpoints de contratos, medios de pago y eventos de la pasarela ---------------------------


@pytest.mark.obligacion("6.23-04", parte="cancelar a mano y lo que arrastra")
async def test_contrato_por_api_se_crea_renueva_y_cancela(client: AsyncClient, db, headers):
    from uuid import uuid4

    from app.core.enums import Rol
    from tests.conftest import crear_usuario, login

    familia = await db.run_sync(fabricas.familia)
    plan = await db.run_sync(fabricas.plan, codigo="api")
    await db.commit()
    inicio = hoy() - timedelta(days=320)  # la renovacion cae dentro de la ventana de 90 dias
    creado = await client.post(
        "/api/v1/cartera/contratos",
        json={
            "familia_id": str(familia.id),
            "peludos": [{"mascota_id": str(familia.mascotas[0].id), "plan_id": str(plan.id)}],
            "fecha_inicio": str(inicio),
        },
        headers=headers,
    )
    assert creado.status_code == 201
    contrato = creado.json()
    url = f"/api/v1/cartera/contratos/{contrato['id']}"
    assert (await client.get(url, headers=headers)).json()["numero"] == contrato["numero"]

    renovado = (await client.post(f"{url}/renovar", headers=headers)).json()
    anterior = date.fromisoformat(contrato["fecha_renovacion"])
    assert date.fromisoformat(renovado["fecha_renovacion"]) == sumar_meses(anterior, 12)
    fuera_de_ventana = await client.post(f"{url}/renovar", headers=headers)
    assert fuera_de_ventana.status_code == 422 and "ventana" in fuera_de_ventana.json()["detail"]

    sin_motivo = await client.post(f"{url}/cancelar", json={"motivo": ""}, headers=headers)
    assert sin_motivo.status_code == 422
    cancelado = (
        await client.post(f"{url}/cancelar", json={"motivo": "Se muda"}, headers=headers)
    ).json()
    assert (cancelado["estado"], cancelado["fecha_fin"]) == ("cancelada", str(hoy()))
    assert (await client.post(f"{url}/renovar", headers=headers)).status_code == 422
    assert (
        await client.get(f"/api/v1/cartera/contratos/{uuid4()}", headers=headers)
    ).status_code == 404

    # Seccion 12: Administracion lleva la cartera (unidad 59) y atencion la ve; ninguna de las dos
    # renueva (es de comercial).
    await crear_usuario(db, "ops@timu.co", Rol.ADMINISTRACION)
    ops = await login(client, "ops@timu.co")
    assert (await client.get(url, headers=ops)).status_code == 200
    assert (await client.post(f"{url}/renovar", headers=ops)).status_code == 403
    await crear_usuario(db, "mostrador@timu.co", Rol.ATENCION_CLIENTE)
    atencion = await login(client, "mostrador@timu.co")
    assert (await client.get(url, headers=atencion)).status_code == 200
    assert (await client.post(f"{url}/renovar", headers=atencion)).status_code == 403


@pytest.mark.obligacion(
    "12-09", parte="Administración lleva la cartera, el cobro y los estados, no Atención"
)
async def test_administracion_cobra_cancela_y_da_de_baja_y_atencion_ya_no(client: AsyncClient, db):
    """Unidad 59. En TIMU, Administracion lleva el cobro de las cuotas, los estados de los
    afiliados y los retiros y fallecidos (respuesta 51; documento 03, I.1.10 y I.1.11).
    Atencion al Afiliado sigue viendo el contrato, para informar a la familia, pero no cobra."""
    from app.core.enums import Rol
    from tests.conftest import crear_usuario, login

    familia, contrato = await fabricas.afiliada(db, hoy() - timedelta(days=40))
    mascota_id, familia_id = familia.mascotas[0].id, familia.id
    await crear_usuario(db, "cobros@timu.co", Rol.ADMINISTRACION)
    await crear_usuario(db, "afiliado@timu.co", Rol.ATENCION_CLIENTE)
    await db.commit()
    administracion = await login(client, "cobros@timu.co")
    atencion = await login(client, "afiliado@timu.co")
    contrato_url = f"/api/v1/cartera/contratos/{contrato.id}"
    pago = {"familia_id": str(familia_id), "valor": "1000", "medio": "efectivo"}

    assert (await client.get(contrato_url, headers=atencion)).status_code == 200
    for metodo, url, cuerpo in (
        ("POST", "/api/v1/cartera/pagos", {**pago, "referencia": "AT-1"}),
        ("POST", f"{contrato_url}/cancelar", {"motivo": "Se muda"}),
        ("POST", f"/api/v1/familias/{familia_id}/estado", {"estado": "congelada"}),
        ("POST", f"/api/v1/mascotas/{mascota_id}/baja", {"motivo": "Falleció"}),
        ("POST", f"/api/v1/familias/{familia_id}/baja", {"motivo": "Se retira"}),
    ):
        negado = await client.request(metodo, url, json=cuerpo, headers=atencion)
        assert negado.status_code == 403, url

    cobrado = await client.post(
        "/api/v1/cartera/pagos", json={**pago, "referencia": "AD-1"}, headers=administracion
    )
    assert cobrado.status_code == 201, cobrado.text
    cuenta = await client.get(
        f"/api/v1/cartera/familias/{familia_id}/estado-cuenta", headers=administracion
    )
    assert cuenta.status_code == 200
    cancelado = await client.post(
        f"{contrato_url}/cancelar", json={"motivo": "Se muda"}, headers=administracion
    )
    assert cancelado.json()["estado"] == "cancelada", cancelado.text
    retirada = await client.post(
        f"/api/v1/familias/{familia_id}/baja", json={"motivo": "Se retira"}, headers=administracion
    )
    assert retirada.status_code == 200, retirada.text


async def test_medio_de_pago_por_api_se_registra_y_se_revoca(
    client: AsyncClient, db, headers, monkeypatch
):
    from uuid import uuid4

    from app.modules.cartera.models import MedioPagoRecurrente

    monkeypatch.setattr(pasarela, "ClienteWompi", lambda: WompiFalso([]))
    familia = await db.run_sync(fabricas.familia)
    await db.commit()
    registrado = await client.post(
        "/api/v1/cartera/medios-pago",
        json={
            "familia_id": str(familia.id),
            "token_tarjeta": "tok_test_1",
            "email": "a@b.co",
            "marca": "VISA",
            "ultimos4": "4242",
        },
        headers=headers,
    )
    assert registrado.status_code == 201
    medio = registrado.json()
    assert (medio["activo"], medio["marca"], medio["ultimos4"]) == (True, "VISA", "4242")
    con_tarjeta_completa = await client.post(
        "/api/v1/cartera/medios-pago",
        json={
            "familia_id": str(familia.id),
            "token_tarjeta": "tok_test_1",
            "email": "a@b.co",
            "ultimos4": "4242424242424242",
        },
        headers=headers,
    )
    assert con_tarjeta_completa.status_code == 422, "nunca se aceptan mas de los ultimos 4 digitos"

    revocado = await client.delete(f"/api/v1/cartera/medios-pago/{medio['id']}", headers=headers)
    assert revocado.status_code == 204
    from uuid import UUID

    assert (await db.get(MedioPagoRecurrente, UUID(medio["id"]))).activo is False
    assert (
        await client.delete(f"/api/v1/cartera/medios-pago/{uuid4()}", headers=headers)
    ).status_code == 404


async def test_eventos_de_la_pasarela_se_listan_reprocesan_y_recuperan(
    client: AsyncClient, db, headers, secreto_wompi, monkeypatch
):
    familia, contrato = await fabricas.afiliada(db, date(2026, 1, 10))
    pago = await _pago_pendiente(db, familia, contrato, valor=100)
    registro, _ = await db.run_sync(pasarela.registrar_evento, _evento("WEB-1", 4_500_000))
    assert await db.run_sync(pasarela.procesar_evento, registro.id) == "error"
    await db.commit()

    errores = (
        await client.get(
            "/api/v1/cartera/eventos-pasarela", params={"estado": "error"}, headers=headers
        )
    ).json()
    assert [e["id"] for e in errores["items"]] == [str(registro.id)]
    assert (
        await client.get(
            "/api/v1/cartera/eventos-pasarela", params={"estado": "procesado"}, headers=headers
        )
    ).json()["total"] == 0
    assert (await client.get("/api/v1/cartera/eventos-pasarela", headers=headers)).json()[
        "total"
    ] == 1
    # Cada vista de la bandeja dice cuantos tiene, sin entrar (DEU-26).
    recuentos = "/api/v1/cartera/eventos-pasarela/recuentos"
    antes = (await client.get(recuentos, headers=headers)).json()
    assert antes == {"error": 1, "procesado": 0, "todos": 1}

    # Corregido el dato que lo hizo fallar, el reproceso lo concilia.
    pago.valor = 45_000
    await db.commit()
    reprocesado = (
        await client.post(
            f"/api/v1/cartera/eventos-pasarela/{registro.id}/reprocesar", headers=headers
        )
    ).json()
    assert (reprocesado["estado"], reprocesado["error"]) == ("procesado", None)
    despues = (await client.get(recuentos, headers=headers)).json()
    assert despues == {"error": 0, "procesado": 1, "todos": 1}


async def test_un_evento_perdido_se_recupera_por_api(client: AsyncClient, db, headers, monkeypatch):
    familia, contrato = await fabricas.afiliada(db, date(2026, 1, 10))
    pago = await _pago_pendiente(db, familia, contrato)
    await db.commit()
    monkeypatch.setattr(pasarela, "ClienteWompi", lambda: WompiFalso([]))
    recuperado = await client.post("/api/v1/cartera/transacciones/tx-77/recuperar", headers=headers)
    assert recuperado.status_code == 200
    assert (recuperado.json()["referencia"], recuperado.json()["estado"]) == ("WEB-1", "procesado")
    await db.refresh(pago)
    assert pago.estado == "aprobado"


async def test_solo_la_administracion_ve_y_reprocesa_eventos(client: AsyncClient, db):
    from uuid import uuid4

    from app.core.enums import Rol
    from tests.conftest import crear_usuario, login

    await crear_usuario(db, "comercial@timu.co", Rol.COMERCIAL)
    comercial = await login(client, "comercial@timu.co")
    assert (
        await client.get("/api/v1/cartera/eventos-pasarela", headers=comercial)
    ).status_code == 403
    reproceso = await client.post(
        f"/api/v1/cartera/eventos-pasarela/{uuid4()}/reprocesar", headers=comercial
    )
    assert reproceso.status_code == 403
    assert (
        await client.post("/api/v1/cartera/transacciones/tx-1/recuperar", headers=comercial)
    ).status_code == 403
