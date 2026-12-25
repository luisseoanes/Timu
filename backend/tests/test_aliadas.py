"""6.22 Convenios, remision con validaciones, acceso minimo de la aliada y
liquidacion."""

from datetime import datetime, time, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select, text, update

from app.core.enums import EstadoServicio, Rol
from app.core.tiempo import ZONA_NEGOCIO, ahora, fecha_cercana_en_palabras, hoy, mes_en_palabras
from app.modules.aliadas.models import ClinicaAliada, ConvenioAliada, RemisionAliada
from app.modules.cartera.models import AfiliacionMascota, Contrato, PeriodoSinCobertura
from app.modules.catalogos.models import TipoServicioCatalogo
from app.modules.familias.models import Familia
from app.modules.planes import service as planes
from app.modules.planes.models import Plan
from app.modules.servicios.models import Servicio
from app.modules.tareas.models import Tarea
from tests import fabricas
from tests.conftest import crear_usuario, login

pytestmark = pytest.mark.integration

HOY = hoy()


@pytest.fixture
async def escenario(client: AsyncClient, db, headers):
    """Clinica con convenio para el plan de una familia afiliada (cupo 1 al ano)."""
    plan = await db.run_sync(
        fabricas.plan,
        "con_aliada",
        60_000,
        1,
        None,
        [{"beneficio_codigo": "atencion_aliada", "cupo": 1, "periodo_cupo": "anual"}],
    )
    familia, contrato = await fabricas.afiliada(db, HOY, plan)
    datos = {
        "familia_id": familia.id,
        "mascota_id": familia.mascotas[0].id,
        "plan_id": plan.id,
        "contrato_id": contrato.id,
        "titular": familia.titular_nombre,
        "telefono": familia.telefono,
        "documento": familia.documento,
    }
    await db.commit()
    clinica = (
        await client.post(
            "/api/v1/aliadas",
            json={"nombre": "Clinica Norte", "nit": "900123456", "ciudad": "Cali"},
            headers=headers,
        )
    ).json()
    convenio = await client.post(
        f"/api/v1/aliadas/{clinica['id']}/convenios",
        json={
            "plan_id": str(plan.id),
            "beneficio": "Consulta especializada",
            "cobertura_pct": 80,
            "tarifa": "120000",
            "tope_cubierto": "100000",
            "vigente_desde": str(HOY - timedelta(days=30)),
        },
        headers=headers,
    )
    assert convenio.status_code == 201, convenio.text
    return {**datos, "clinica_id": clinica["id"]}


async def _remitir(client, headers, escenario, **extra):
    return await client.post(
        "/api/v1/aliadas/remisiones",
        json={
            "clinica_id": escenario["clinica_id"],
            "mascota_id": str(escenario["mascota_id"]),
            "tipo_codigo": "atencion_aliada",
            "motivo": "Ecografia abdominal",
            **extra,
        },
        headers=headers,
    )


@pytest.fixture
async def aliada(client: AsyncClient, db, escenario):
    from uuid import UUID

    await crear_usuario(
        db, "recepcion@norte.co", Rol.ALIADA, clinica_aliada_id=UUID(escenario["clinica_id"])
    )
    return await login(client, "recepcion@norte.co")


# --- 6.22 Remision -----------------------------------------------------------------------


@pytest.mark.obligacion("6.22-09")
async def test_remision_valida_y_consume_el_cupo(client, db, headers, escenario):
    resp = await _remitir(client, headers, escenario)
    assert resp.status_code == 201, resp.text
    remision = resp.json()
    assert remision["beneficio_aplicado"] == "Consulta especializada"
    assert len(remision["codigo"]) == 8
    assert remision["familia_en_portal"] is False
    servicio = await db.get(Servicio, remision["servicio_id"])
    assert (servicio.estado, servicio.autorizado, servicio.tipo) == ("agendado", True, "aliada")

    # Emitirla tomo el turno del peludo: otra a la vez espera a ver este uso (unidad 13).
    turnos = "SELECT count(*) FROM pg_locks WHERE locktype = 'advisory' AND pid = pg_backend_pid()"
    assert await db.scalar(text(turnos)) == 1

    # El cupo anual del beneficio ya se uso.
    otra = await _remitir(client, headers, escenario)
    assert otra.status_code == 422 and "cupo" in otra.json()["detail"]

    # Anular libera el cupo.
    anulada = await client.post(
        f"/api/v1/aliadas/remisiones/{remision['id']}/anulacion",
        json={"motivo": "La familia no asistio"},
        headers=headers,
    )
    assert anulada.json()["estado"] == "anulada"
    assert (await _remitir(client, headers, escenario)).status_code == 201


async def _con_consulta(db, escenario) -> None:
    """El plan da ademas una consulta medica al mes, con otra cobertura que la del convenio."""
    plan = await db.get(Plan, escenario["plan_id"])
    await db.run_sync(
        planes.reemplazar_beneficios,
        plan,
        [
            {"beneficio_codigo": "atencion_aliada", "cupo": 1, "cobertura_pct": 40},
            {
                "beneficio_codigo": "consulta_medica",
                "cupo": 1,
                "periodo_cupo": "mensual",
                "cobertura_pct": 90,
                "tope_episodio": Decimal("150000"),
            },
        ],
    )
    await db.commit()


@pytest.mark.obligacion("6.22-08", parte="la remisión de una consulta")
@pytest.mark.obligacion("6.22-10", parte="la consulta, con la cobertura del plan")
async def test_la_consulta_en_una_aliada_gasta_la_consulta_medica_y_la_cubre_el_plan(
    client, db, headers, escenario, aliada
):
    """Respuesta 68 de TIMU (unidad 72b, parte 3): «aplica como consulta medica dentro del plan».
    Gastaba la atencion en clinica aliada y cubria lo del convenio (80 %, hasta $100.000)."""
    await _con_consulta(db, escenario)
    resp = await _remitir(
        client, headers, escenario, tipo_codigo="consulta_aliada", motivo="Consulta por tos"
    )
    assert resp.status_code == 201, resp.text
    remision = resp.json()
    assert (remision["beneficio_aplicado"], remision["cobertura_pct"]) == ("Consulta médica", 90)
    assert Decimal(remision["tope_cubierto"]) == Decimal("150000")
    servicio = await db.get(Servicio, UUID(remision["servicio_id"]))
    assert (servicio.tipo_codigo, servicio.tipo) == ("consulta_aliada", "aliada")

    # La consulta del mes ya no esta, por ningun canal; lo demas de la aliada, si, con su convenio.
    otra = await _remitir(client, headers, escenario, tipo_codigo="consulta_aliada")
    assert otra.status_code == 422
    gastado = f"ya gastó el cupo de Consulta médica de {mes_en_palabras(hoy())} (1 por mes)"
    assert gastado in otra.json()["detail"]
    en_casa = await client.get(
        "/api/v1/servicios/elegibilidad",
        params={
            "familia_id": str(escenario["familia_id"]),
            "mascota_id": str(escenario["mascota_id"]),
            "tipo_codigo": "consulta_domiciliaria",
        },
        headers=headers,
    )
    [motivo] = en_casa.json()["motivos"]
    assert motivo.endswith(gastado)
    ecografia = await _remitir(client, headers, escenario)
    assert ecografia.status_code == 201, ecografia.text
    assert (ecografia.json()["beneficio_aplicado"], ecografia.json()["cobertura_pct"]) == (
        "Consulta especializada",
        80,
    )

    # Lo que ve y lo que reporta la clinica es lo del plan: el 90 % de $120.000.
    vista = await client.get(
        f"/api/v1/aliadas/mi-clinica/remisiones/{remision['codigo']}", headers=aliada
    )
    assert (vista.json()["beneficio"], vista.json()["cobertura_pct"]) == ("Consulta médica", 90)
    reporte = await client.post(
        f"/api/v1/aliadas/mi-clinica/remisiones/{remision['codigo']}/atencion",
        json={"fecha": str(HOY), "valor_atencion": "120000", "resumen": "Tos leve, control."},
        headers=aliada,
    )
    assert reporte.status_code == 200, reporte.text
    assert Decimal(reporte.json()["valor_cubierto"]) == Decimal("108000")


@pytest.mark.obligacion("6.22-10", parte="la consulta, con la cobertura del plan")
async def test_sin_la_consulta_en_el_plan_no_la_cubre_el_convenio(client, db, headers, escenario):
    """La consulta la cubre el plan y no el convenio: sin ella en el plan no se remite, aunque el
    convenio de la clinica tenga su porcentaje."""
    plan = await db.get(Plan, escenario["plan_id"])
    nombre = plan.nombre
    hospitalizacion = [{"beneficio_codigo": "atencion_aliada"}]
    await db.run_sync(planes.reemplazar_beneficios, plan, hospitalizacion)
    await db.commit()
    resp = await _remitir(client, headers, escenario, tipo_codigo="consulta_aliada")
    assert resp.status_code == 422, resp.text
    assert f"El plan {nombre} no incluye Consulta en clínica aliada" in resp.json()["detail"]
    assert await db.scalar(text("SELECT count(*) FROM remisiones_aliadas")) == 0


@pytest.mark.obligacion("6.22-08", parte="un plan sin beneficios no cubre nada")
@pytest.mark.parametrize("tipo", ["atencion_aliada", "consulta_aliada"])
async def test_con_un_plan_sin_beneficios_no_se_remite_nada(client, db, headers, escenario, tipo):
    plan = await db.get(Plan, escenario["plan_id"])
    plan.activo = False
    await db.run_sync(planes.reemplazar_beneficios, plan, [])
    await db.commit()
    resp = await _remitir(client, headers, escenario, tipo_codigo=tipo)
    assert resp.status_code == 422, resp.text
    assert "no incluye" in resp.json()["detail"]
    assert await db.scalar(text("SELECT count(*) FROM remisiones_aliadas")) == 0


@pytest.mark.obligacion("6.22-08", parte="la carencia del beneficio")
async def test_en_carencia_no_se_remite(client, db, headers, escenario):
    """Con 60 dias de carencia se remitia el dia de la afiliacion (auditoria, 2026-11-29)."""
    plan = await db.get(Plan, escenario["plan_id"])
    atencion = {"beneficio_codigo": "atencion_aliada", "cupo": 1, "carencia_dias": 60}
    await db.run_sync(planes.reemplazar_beneficios, plan, [atencion])
    await db.commit()
    resp = await _remitir(client, headers, escenario)
    assert resp.status_code == 422, resp.text
    empieza = fecha_cercana_en_palabras(HOY + timedelta(days=60))
    assert (
        f"No se puede remitir: Mascota0 está en carencia. Su plan cubre Atención en clínica"
        f" aliada desde el {empieza}, 60 días después de afiliarse"
    ) in resp.json()["detail"]
    linea = await db.scalar(select(AfiliacionMascota))
    linea.afiliado_desde = HOY - timedelta(days=60)
    await db.commit()
    assert (await _remitir(client, headers, escenario)).status_code == 201


async def test_la_remision_dice_que_se_remite_y_solo_lo_de_una_aliada(
    client, db, headers, escenario
):
    """Sin decirlo no se emite: por omision gastaria el beneficio equivocado."""
    sin_tipo = await _remitir(client, headers, escenario, tipo_codigo=None)
    assert sin_tipo.status_code == 422
    en_casa = await _remitir(client, headers, escenario, tipo_codigo="consulta_domiciliaria")
    assert en_casa.status_code == 422
    assert "no se remite a una clinica aliada" in en_casa.json()["detail"]
    assert await db.scalar(text("SELECT count(*) FROM remisiones_aliadas")) == 0


@pytest.mark.obligacion("6.22-03")
async def test_la_bandeja_dice_de_quien_es_cada_remision_y_cuantas_hay(
    client, db, headers, escenario
):
    remision = (await _remitir(client, headers, escenario)).json()
    bandeja = await client.get(
        "/api/v1/aliadas/remisiones", params={"estado": "emitida"}, headers=headers
    )
    [fila] = bandeja.json()
    assert (fila["titular"], fila["clinica"]) == (escenario["titular"], "Clinica Norte")
    assert fila["mascota"] and fila["vencida"] is False

    # Pasada su fecha sigue emitida, pero la clinica ya no la acepta: la API lo dice.
    await db.execute(
        update(RemisionAliada)
        .where(RemisionAliada.id == remision["id"])
        .values(vence_en=HOY - timedelta(days=1))
    )
    await db.commit()
    [fila] = (
        await client.get(
            "/api/v1/aliadas/remisiones", params={"estado": "emitida"}, headers=headers
        )
    ).json()
    assert fila["vencida"] is True

    recuentos = await client.get("/api/v1/aliadas/remisiones/recuentos", headers=headers)
    assert recuentos.json() == {
        "emitida": 1,
        "utilizada": 0,
        "anulada": 0,
        "vencida": 0,
        "todas": 1,
    }
    de_otra = await client.get(
        "/api/v1/aliadas/remisiones/recuentos",
        params={"clinica_id": str(uuid4())},
        headers=headers,
    )
    assert de_otra.json()["todas"] == 0


@pytest.mark.obligacion("6.23-02")
async def test_en_mora_se_remite_y_congelada_no(client, db, headers, escenario):
    """Respuesta 47 de TIMU: en los dias de gracia la familia conserva todo el plan, tambien la
    clinica aliada; congelada, no."""
    from app.modules.cartera.models import Contrato

    contrato = await db.get(Contrato, escenario["contrato_id"])
    contrato.estado = "en_mora"
    await db.commit()
    resp = await _remitir(client, headers, escenario)
    assert resp.status_code == 201, resp.text

    contrato = await db.get(Contrato, escenario["contrato_id"])
    contrato.estado = "congelada"
    await db.commit()
    resp = await _remitir(client, headers, escenario, motivo="Radiografia de control")
    assert resp.status_code == 422 and "congelada" in resp.json()["detail"]


@pytest.mark.obligacion("6.22-05")
async def test_sin_convenio_vigente_no_se_remite(client, db, headers, escenario):
    otra = (
        await client.post(
            "/api/v1/aliadas", json={"nombre": "Sin convenio", "ciudad": "Cali"}, headers=headers
        )
    ).json()
    resp = await _remitir(client, headers, {**escenario, "clinica_id": otra["id"]})
    assert resp.status_code == 422 and "convenio" in resp.json()["detail"]


# --- 6.22 Acceso de la aliada ------------------------------------------------------------


@pytest.mark.obligacion("6.22-03")
async def test_aliada_ve_lo_minimo_y_reporta(client, db, headers, escenario, aliada):
    remision = (await _remitir(client, headers, escenario)).json()
    url = f"/api/v1/aliadas/mi-clinica/remisiones/{remision['codigo'].lower()}"

    vista = await client.get(url, headers=aliada)
    assert vista.status_code == 200, vista.text
    datos = vista.json()
    assert datos["vigente"] is True and datos["cobertura_pct"] == 80
    assert datos["documento_ultimos"] == escenario["documento"][-4:]
    texto = vista.text
    assert escenario["telefono"] not in texto and escenario["documento"] not in texto
    assert "direccion" not in datos and "estado_cartera" not in datos

    reporte = await client.post(
        f"{url}/atencion",
        json={"fecha": str(HOY), "valor_atencion": "150000", "resumen": "Ecografia normal"},
        headers=aliada,
    )
    assert reporte.status_code == 200, reporte.text
    # 80% de 150.000 = 120.000, pero el tope del convenio es 100.000.
    assert Decimal(reporte.json()["valor_cubierto"]) == Decimal("100000.00")
    servicio = await db.get(Servicio, remision["servicio_id"])
    await db.refresh(servicio)
    assert servicio.estado == "completado"

    otra_vez = await client.post(
        f"{url}/atencion",
        json={"fecha": str(HOY), "valor_atencion": "1", "resumen": "Duplicado"},
        headers=aliada,
    )
    assert otra_vez.status_code == 422


@pytest.mark.obligacion("6.22-04")
async def test_la_vista_dice_si_sirve_entre_que_fechas_y_la_especie_en_palabras(
    client, db, headers, escenario, aliada
):
    remision = (await _remitir(client, headers, escenario)).json()
    url = f"/api/v1/aliadas/mi-clinica/remisiones/{remision['codigo']}"

    datos = (await client.get(url, headers=aliada)).json()
    assert datos["vencida"] is False and datos["emitida_en"] == str(HOY)
    assert datos["atencion_desde"] == str(HOY) and datos["atencion_hasta"] == str(HOY)
    assert datos["mascota"]["especie_nombre"] != datos["mascota"]["especie"]
    assert datos["fecha_atencion"] is None and datos["valor_familia"] is None

    await db.execute(
        update(RemisionAliada)
        .where(RemisionAliada.codigo == remision["codigo"])
        .values(vence_en=HOY - timedelta(days=1))
    )
    await db.commit()
    vencida = (await client.get(url, headers=aliada)).json()
    assert vencida["vigente"] is False and vencida["vencida"] is True
    # Vencio antes de emitirse (la fecha se forzo): no hay ningun dia que reportar.
    assert vencida["atencion_desde"] is None and vencida["atencion_hasta"] is None


async def test_la_cobertura_se_ve_antes_de_reportar_y_es_la_que_se_reporta(
    client, headers, escenario, aliada
):
    remision = (await _remitir(client, headers, escenario)).json()
    url = f"/api/v1/aliadas/mi-clinica/remisiones/{remision['codigo']}"

    # 80 % de 100.000, por debajo del tope de 100.000.
    sin_tope = (
        await client.get(f"{url}/cobertura", params={"valor_atencion": "100000"}, headers=aliada)
    ).json()
    assert Decimal(sin_tope["valor_cubierto"]) == Decimal("80000")
    assert Decimal(sin_tope["valor_familia"]) == Decimal("20000")
    assert sin_tope["con_tope"] is False

    # 80 % de 150.000 serian 120.000: el tope deja 100.000 y la familia asume 50.000.
    con_tope = (
        await client.get(f"{url}/cobertura", params={"valor_atencion": "150000"}, headers=aliada)
    ).json()
    assert Decimal(con_tope["valor_cubierto"]) == Decimal("100000")
    assert Decimal(con_tope["valor_familia"]) == Decimal("50000")
    assert con_tope["con_tope"] is True

    cero = await client.get(f"{url}/cobertura", params={"valor_atencion": "0"}, headers=aliada)
    assert cero.status_code == 422

    reporte = (
        await client.post(
            f"{url}/atencion",
            json={"fecha": str(HOY), "valor_atencion": "150000", "resumen": "Ecografia normal"},
            headers=aliada,
        )
    ).json()
    assert reporte["estado"] == "utilizada" and reporte["fecha_atencion"] == str(HOY)
    assert Decimal(reporte["valor_cubierto"]) == Decimal(con_tope["valor_cubierto"])
    assert Decimal(reporte["valor_familia"]) == Decimal(con_tope["valor_familia"])


async def test_la_aliada_ve_su_clinica_y_lo_que_atendio(client, db, headers, escenario, aliada):
    clinica = (await client.get("/api/v1/aliadas/mi-clinica", headers=aliada)).json()
    assert clinica == {"nombre": "Clinica Norte", "ciudad": "Cali"}

    remision = (await _remitir(client, headers, escenario)).json()
    await client.post(
        f"/api/v1/aliadas/mi-clinica/remisiones/{remision['codigo']}/atencion",
        json={"fecha": str(HOY), "valor_atencion": "100000", "resumen": "Consulta"},
        headers=aliada,
    )
    mes = {"desde": str(HOY.replace(day=1)), "hasta": str(HOY)}
    atendidas = (
        await client.get("/api/v1/aliadas/mi-clinica/atendidas", params=mes, headers=aliada)
    ).json()
    assert atendidas["atenciones"] == 1
    assert Decimal(atendidas["valor_atenciones"]) == Decimal("100000")
    assert Decimal(atendidas["valor_cubierto"]) == Decimal("80000")
    assert Decimal(atendidas["valor_familias"]) == Decimal("20000")
    (fila,) = atendidas["items"]
    assert fila["codigo"] == remision["codigo"] and fila["titular"] == escenario["titular"]
    assert "telefono" not in fila and "documento" not in fila

    # Lo mismo que liquida TIMU para esa clinica en el periodo.
    (liquidada,) = (
        await client.get("/api/v1/aliadas/liquidacion", params=mes, headers=headers)
    ).json()
    assert Decimal(liquidada["valor_cubierto"]) == Decimal(atendidas["valor_cubierto"])

    antes = {"desde": str(HOY - timedelta(days=60)), "hasta": str(HOY - timedelta(days=31))}
    vacio = (
        await client.get("/api/v1/aliadas/mi-clinica/atendidas", params=antes, headers=aliada)
    ).json()
    assert vacio["atenciones"] == 0 and vacio["items"] == []

    al_reves = {"desde": str(HOY), "hasta": str(HOY - timedelta(days=1))}
    malo = await client.get("/api/v1/aliadas/mi-clinica/atendidas", params=al_reves, headers=aliada)
    assert malo.status_code == 422


async def test_la_aliada_no_ve_lo_atendido_por_otra_clinica(client, db, headers, escenario):
    from uuid import UUID

    remision = (await _remitir(client, headers, escenario)).json()
    duena = UUID(escenario["clinica_id"])
    await crear_usuario(db, "recepcion@norte.co", Rol.ALIADA, clinica_aliada_id=duena)
    await client.post(
        f"/api/v1/aliadas/mi-clinica/remisiones/{remision['codigo']}/atencion",
        json={"fecha": str(HOY), "valor_atencion": "100000", "resumen": "Consulta"},
        headers=await login(client, "recepcion@norte.co"),
    )
    otra = (
        await client.post(
            "/api/v1/aliadas", json={"nombre": "Otra clinica", "ciudad": "Cali"}, headers=headers
        )
    ).json()
    await crear_usuario(db, "recepcion@otra.co", Rol.ALIADA, clinica_aliada_id=UUID(otra["id"]))
    ajena = await login(client, "recepcion@otra.co")

    mes = {"desde": str(HOY.replace(day=1)), "hasta": str(HOY)}
    vista = (
        await client.get("/api/v1/aliadas/mi-clinica/atendidas", params=mes, headers=ajena)
    ).json()
    assert vista["atenciones"] == 0
    assert (await client.get("/api/v1/aliadas/mi-clinica", headers=ajena)).json()[
        "nombre"
    ] == "Otra clinica"
    cobertura = await client.get(
        f"/api/v1/aliadas/mi-clinica/remisiones/{remision['codigo']}/cobertura",
        params={"valor_atencion": "1000"},
        headers=ajena,
    )
    assert cobertura.status_code == 404


@pytest.mark.obligacion("6.23-08", parte="congelada, sin orientacion ni remisiones")
async def test_sin_cobertura_la_remision_queda_suspendida_y_vuelve_con_ella(
    client, db, headers, escenario, aliada
):
    """Respuesta de TIMU del 2026-12-04: congelado, una remision ya emitida deja de servir. Queda
    suspendida, no cortada: vuelve a servir con la cobertura, hasta su vencimiento (decidido con el
    usuario el 2026-12-05). Lo atendido un dia sin cobertura no se cubre; el dia en que vuelve,
    si."""
    remision = (await _remitir(client, headers, escenario)).json()
    url = f"/api/v1/aliadas/mi-clinica/remisiones/{remision['codigo']}"
    contrato = await db.get(Contrato, escenario["contrato_id"])
    contrato.estado = "congelada"
    periodo = PeriodoSinCobertura(
        contrato_id=escenario["contrato_id"],
        familia_id=escenario["familia_id"],
        desde=datetime.combine(HOY, time(), ZONA_NEGOCIO),
    )
    db.add(periodo)
    await db.flush()
    periodo_id = periodo.id
    await db.commit()

    pausa = (await client.get(url, headers=aliada)).json()
    assert pausa["vigente"] is False and pausa["vencida"] is False
    assert pausa["sin_cobertura"] == (
        "El plan de la familia está en pausa: TIMU no cubre la atención mientras tanto."
    )
    # Congelada desde hoy, emitida hoy: no hay ningun dia con cobertura que reportar.
    assert pausa["atencion_hasta"] is None
    reporte = {"fecha": str(HOY), "valor_atencion": "100000", "resumen": "Ecografia"}
    rechazo = await client.post(f"{url}/atencion", json=reporte, headers=aliada)
    assert rechazo.status_code == 422
    assert "no tenia cobertura ese dia" in rechazo.json()["detail"]

    # Pagado, en la espera: dice desde cuando.
    (await db.get(Contrato, escenario["contrato_id"])).estado = "activa"
    (await db.get(PeriodoSinCobertura, periodo_id)).hasta = ahora() + timedelta(hours=5)
    await db.commit()
    espera = (await client.get(url, headers=aliada)).json()
    assert espera["vigente"] is False
    assert espera["sin_cobertura"].startswith("El plan de la familia vuelve a tener cobertura el ")
    # No contradice que lo atendido antes de congelarse se reporte (revisor, 2026-12-05).
    assert espera["sin_cobertura"].endswith("TIMU no cubre lo que se atienda hasta entonces.")

    # Vuelve la cobertura: la remision sirve otra vez, y el dia de la vuelta cuenta.
    (await db.get(PeriodoSinCobertura, periodo_id)).hasta = ahora() - timedelta(minutes=1)
    await db.commit()
    vuelta = (await client.get(url, headers=aliada)).json()
    assert vuelta["vigente"] is True and vuelta["sin_cobertura"] is None
    cubierta = await client.post(f"{url}/atencion", json=reporte, headers=aliada)
    assert cubierta.status_code == 200, cubierta.text


# --- Unidad 72b, parte 4: la consulta en una aliada se pide y se remite sobre la solicitud -------


async def _solicitar(client, headers, escenario, **extra):
    resp = await client.post(
        "/api/v1/servicios/solicitudes",
        json={
            "familia_id": str(escenario["familia_id"]),
            "mascota_id": str(escenario["mascota_id"]),
            "tipo_codigo": "consulta_aliada",
            "canal": "whatsapp",
            "observaciones": "Tose por las noches",
            **extra,
        },
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


async def _tareas_de(db, servicio_id: str) -> list[tuple[str, str | None]]:
    filas = await db.execute(
        select(Tarea.estado, Tarea.resolucion).where(Tarea.servicio_id == UUID(servicio_id))
    )
    return list(filas.tuples())


@pytest.mark.obligacion("6.5-03", parte="la consulta en una aliada")
@pytest.mark.obligacion("6.22-08", parte="la remisión de una consulta")
async def test_la_remision_se_emite_sobre_la_solicitud(client, db, headers, escenario, aliada):
    """Lo que pidio la familia es lo que se remite: el mismo servicio, con lo que ella escribio, y
    la tarea cerrada. Emitir aparte dejaba la solicitud abierta y un segundo servicio."""
    await _con_consulta(db, escenario)
    s = await _solicitar(client, headers, escenario)
    assert [estado for estado, _ in await _tareas_de(db, s["id"])] == ["abierta"]

    resp = await _remitir(
        client,
        headers,
        escenario,
        tipo_codigo="consulta_aliada",
        motivo="Tose por las noches",
        servicio_id=s["id"],
        indicaciones="Tu cita es el jueves a las 3:00 p. m.",
    )
    assert resp.status_code == 201, resp.text
    assert resp.json()["servicio_id"] == s["id"]
    servicio = await db.get(Servicio, UUID(s["id"]), populate_existing=True)
    assert (servicio.estado, servicio.autorizado, servicio.canal, servicio.ciudad) == (
        "agendado",
        True,
        "whatsapp",
        "Cali",
    )
    assert servicio.observaciones == "Tose por las noches"
    assert servicio.indicaciones == "Tu cita es el jueves a las 3:00 p. m."
    assert await _tareas_de(db, s["id"]) == [
        ("cerrada", "Se cerró sola: la solicitud se remitió a una clínica aliada")
    ]
    cuantos = select(func.count()).select_from(Servicio)
    assert await db.scalar(cuantos.where(Servicio.mascota_id == escenario["mascota_id"])) == 1

    # La clinica la valida y la reporta como cualquier otra.
    reporte = await client.post(
        f"/api/v1/aliadas/mi-clinica/remisiones/{resp.json()['codigo']}/atencion",
        json={"fecha": str(HOY), "valor_atencion": "100000", "resumen": "Tos leve, control."},
        headers=aliada,
    )
    assert reporte.status_code == 200, reporte.text
    await db.refresh(servicio)
    assert servicio.estado == "completado"


async def test_la_familia_lee_en_su_cita_las_indicaciones_de_la_remision(
    client, db, headers, escenario
):
    """Si TIMU ya le consiguio dia y hora con la clinica, la familia lo lee en su cita."""
    familia = await crear_usuario(db, "ana.remitida@example.com", Rol.FAMILIA)
    await db.execute(update(Familia).values(usuario_portal_id=familia.id))
    await db.commit()
    resp = await _remitir(client, headers, escenario, indicaciones=" El jueves a las 3 ")
    assert resp.status_code == 201, resp.text
    # Quien emite sabe si la familia vera el codigo en el portal o se lo tiene que dar.
    assert resp.json()["familia_en_portal"] is True
    portal = await login(client, "ana.remitida@example.com")
    citas = await client.get(
        "/api/v1/portal/servicios", params={"incluir_pasados": True}, headers=portal
    )
    assert [c["indicaciones"] for c in citas.json()] == ["El jueves a las 3"]


@pytest.mark.obligacion("6.5-03", parte="la consulta en una aliada")
async def test_solo_se_remite_una_solicitud_abierta_y_la_que_es(client, db, headers, escenario):
    """Dos personas de Atencion con la misma solicitud delante no emiten dos remisiones, ni sale
    para otro peludo u otra cosa que lo que se pidio."""
    await _con_consulta(db, escenario)
    s = await _solicitar(client, headers, escenario)
    de_la_solicitud = {"tipo_codigo": "consulta_aliada", "servicio_id": s["id"]}

    otro_tipo = await _remitir(
        client, headers, escenario, **{**de_la_solicitud, "tipo_codigo": "atencion_aliada"}
    )
    assert otro_tipo.status_code == 422 and "no es la de la solicitud" in otro_tipo.json()["detail"]
    otra = await db.run_sync(fabricas.familia, telefono="+573007778899")
    ajeno = {**escenario, "mascota_id": otra.mascotas[0].id}
    await db.commit()
    otro_peludo = await _remitir(client, headers, ajeno, **de_la_solicitud)
    assert otro_peludo.status_code == 422, otro_peludo.text
    inexistente = await _remitir(
        client, headers, escenario, **{**de_la_solicitud, "servicio_id": str(uuid4())}
    )
    assert inexistente.status_code == 404

    assert (await _remitir(client, headers, escenario, **de_la_solicitud)).status_code == 201
    repetida = await _remitir(client, headers, escenario, **de_la_solicitud)
    assert repetida.status_code == 409, repetida.text
    assert "La solicitud cambió" in repetida.json()["detail"]
    assert await db.scalar(text("SELECT count(*) FROM remisiones_aliadas")) == 1


@pytest.mark.obligacion("6.5-03", parte="la consulta en una aliada")
async def test_lo_de_una_aliada_no_se_programa_en_una_franja(client, db, headers, escenario):
    """La cita la da la aliada: ni la solicitud ni un servicio nuevo toman una franja de TIMU."""
    await _con_consulta(db, escenario)
    s = await _solicitar(client, headers, escenario)
    inicio = datetime.combine(HOY + timedelta(days=3), time(9)).isoformat()
    programar = await client.post(
        f"/api/v1/servicios/{s['id']}/programar", json={"inicio": inicio}, headers=headers
    )
    assert programar.status_code == 422
    assert "se emite su remisión" in programar.json()["detail"]
    nuevo = await client.post(
        "/api/v1/servicios",
        json={
            "familia_id": str(escenario["familia_id"]),
            "mascota_id": str(escenario["mascota_id"]),
            "tipo_codigo": "consulta_aliada",
            "inicio": inicio,
        },
        headers=headers,
    )
    assert nuevo.status_code == 422 and "se emite su remisión" in nuevo.json()["detail"]


async def test_lo_remitido_se_anula_y_no_se_cancela_desde_su_servicio(
    client, db, headers, escenario, aliada
):
    """Cancelado desde Servicios, la clinica seguia viendo vigente la remision y al reportar la
    atencion fallaba. Lo mismo al iniciarlo o reprogramarlo: lo sigue su remision."""
    remision = (await _remitir(client, headers, escenario)).json()
    url = f"/api/v1/servicios/{remision['servicio_id']}"
    for estado in ("cancelado", "en_atencion", "reprogramado"):
        resp = await client.post(
            f"{url}/estado", json={"estado": estado, "motivo": "Ya no va"}, headers=headers
        )
        assert resp.status_code == 422, (estado, resp.text)
        assert "la anula Atención al Afiliado" in resp.json()["detail"]
    vista = await client.get(
        f"/api/v1/aliadas/mi-clinica/remisiones/{remision['codigo']}", headers=aliada
    )
    assert vista.json()["vigente"] is True
    anulada = await client.post(
        f"/api/v1/aliadas/remisiones/{remision['id']}/anulacion",
        json={"motivo": "Ya no va"},
        headers=headers,
    )
    assert anulada.status_code == 200, anulada.text
    servicio = await db.get(Servicio, UUID(remision["servicio_id"]), populate_existing=True)
    assert servicio.estado == "cancelado"

    # La solicitud aun sin remision si se cancela: no hay nada que anular.
    await _con_consulta(db, escenario)
    s = await _solicitar(client, headers, escenario)
    cancelada = await client.post(
        f"/api/v1/servicios/{s['id']}/estado",
        json={"estado": "cancelado", "motivo": "La familia la retiró"},
        headers=headers,
    )
    assert cancelada.status_code == 200, cancelada.text


async def test_lo_remitido_no_sale_entre_lo_atrasado(client, db, headers, escenario):
    """La fecha del servicio es la de emision: desde el dia siguiente salia en «Atrasados», y en lo
    de hoy sin atender. Lo sigue la clinica; la solicitud, TIMU."""
    await _con_consulta(db, escenario)
    assert (await _remitir(client, headers, escenario)).status_code == 201
    s = await _solicitar(client, headers, escenario)
    abiertos = await client.get("/api/v1/servicios", params={"abiertos": True}, headers=headers)
    assert [x["id"] for x in abiertos.json()["items"]] == [s["id"]]


async def test_la_ficha_de_lo_remitido_dice_adonde_va_y_con_que_codigo(
    client, db, headers, escenario
):
    await _con_consulta(db, escenario)
    remision = (await _remitir(client, headers, escenario)).json()
    s = await _solicitar(client, headers, escenario)
    de_su_ficha = await client.get(
        "/api/v1/aliadas/remisiones",
        params={"servicio_id": remision["servicio_id"]},
        headers=headers,
    )
    assert [(r["codigo"], r["clinica"]) for r in de_su_ficha.json()] == [
        (remision["codigo"], "Clinica Norte")
    ]
    de_la_solicitud = await client.get(
        "/api/v1/aliadas/remisiones", params={"servicio_id": s["id"]}, headers=headers
    )
    assert de_la_solicitud.json() == []


@pytest.mark.obligacion("6.23-07", parte="la solicitud de una aliada")
@pytest.mark.parametrize("como", ["retiro", "contrato"])
async def test_sin_plan_la_solicitud_de_una_aliada_se_cancela(client, db, headers, escenario, como):
    """Lo de una aliada lo sigue su remision, pero una solicitud aun no la tiene: quedaba abierta
    para siempre, con su tarea, al cancelar el contrato o retirar el peludo."""
    await _con_consulta(db, escenario)
    if como == "retiro":
        # El unico peludo de un contrato no se retira: hace falta otro que se quede.
        plan = await db.get(Plan, escenario["plan_id"])
        familia, _ = await fabricas.afiliada(db, HOY, plan, mascotas=2, telefono="+573004445566")
        escenario = {
            **escenario,
            "familia_id": familia.id,
            "mascota_id": familia.mascotas[0].id,
        }
        await db.commit()
    s = await _solicitar(client, headers, escenario)
    if como == "retiro":
        url = f"/api/v1/mascotas/{escenario['mascota_id']}/baja"
    else:
        url = f"/api/v1/cartera/contratos/{escenario['contrato_id']}/cancelar"
    resp = await client.post(url, json={"motivo": "Se muda de ciudad"}, headers=headers)
    assert resp.status_code == 200, resp.text
    await db.commit()
    servicio = await db.get(Servicio, UUID(s["id"]), populate_existing=True)
    assert servicio.estado == "cancelado"
    assert [estado for estado, _ in await _tareas_de(db, s["id"])] == ["cerrada"]


@pytest.mark.obligacion("6.5-10", parte="la consulta en una aliada, en el panel")
@pytest.mark.parametrize("falta", [None, "convenio", "activa", "clinica", "ciudad", "tipo"])
async def test_donde_hay_una_aliada_el_panel_propone_la_consulta_en_ella(
    client, db, headers, escenario, falta
):
    """Respuesta 67 de TIMU: en Bogota la consulta en la clinica es en una aliada, y el panel decia
    que esas familias no la tienen. Solo se propone si hay una clinica activa con convenio vigente
    en su ciudad: si no, no habria a quien remitirla."""
    await db.execute(update(Familia).values(ciudad="Bogotá"))
    clinica = await db.get(ClinicaAliada, UUID(escenario["clinica_id"]))
    clinica.ciudad = "Cali" if falta == "ciudad" else "Bogotá"
    clinica.activa = falta != "activa"
    if falta == "clinica":
        clinica.tipos = ["farmacia"]
    if falta == "convenio":
        await db.execute(update(ConvenioAliada).values(vigente_hasta=HOY - timedelta(days=1)))
    if falta == "tipo":
        await db.execute(
            update(TipoServicioCatalogo)
            .where(TipoServicioCatalogo.codigo == "consulta_aliada")
            .values(activo=False)
        )
    await _con_consulta(db, escenario)
    resp = await client.get(
        "/api/v1/servicios/elegibilidad",
        params={
            "familia_id": str(escenario["familia_id"]),
            "mascota_id": str(escenario["mascota_id"]),
            "tipo_codigo": "consulta_clinica",
        },
        headers=headers,
    )
    esperado = (
        "En Bogotá, la consulta en clínica es en una clínica aliada. "
        "Regístrala como Consulta en clínica aliada"
        if falta is None
        else "Las familias de Bogotá no tienen consulta en la clínica de TIMU"
    )
    assert resp.json()["motivos"] == [esperado]
    # Quien agenda pasa a ese tipo sin registrar una consulta que nadie podria programar.
    assert resp.json()["en_su_lugar"] == (
        {"codigo": "consulta_aliada", "nombre": "Consulta en clínica aliada"}
        if falta is None
        else None
    )


@pytest.mark.obligacion("6.22-06")
@pytest.mark.obligacion("6.23-06", parte="al retirar un peludo")
async def test_retirar_un_peludo_corta_la_vigencia_de_su_remision(
    client, db, headers, escenario, aliada
):
    """Reproducido el 2026-11-29 (c): retirado del contrato, su remision seguia por usar y TIMU
    pagaba lo que la clinica reportara. Deja de servir el dia del retiro, como con la baja de la
    familia (problema de diseno 1, unidad 5; provisional hasta la pregunta 6.22-06), y la del
    peludo que se queda sigue igual."""
    plan = await db.get(Plan, escenario["plan_id"])
    familia, _ = await fabricas.afiliada(db, HOY, plan, mascotas=2, telefono="+573004445566")
    queda, retirado = (m.id for m in familia.mascotas)
    await db.commit()
    codigos = {}
    for mascota_id in (queda, retirado):
        remision = await _remitir(client, headers, {**escenario, "mascota_id": mascota_id})
        assert remision.status_code == 201, remision.text
        codigos[mascota_id] = remision.json()["codigo"]

    resp = await client.post(
        f"/api/v1/mascotas/{retirado}/baja", json={"motivo": "Fallecio"}, headers=headers
    )
    assert resp.status_code == 200, resp.text
    await db.commit()

    url = "/api/v1/aliadas/mi-clinica/remisiones"
    corte = (await client.get(f"{url}/{codigos[retirado]}", headers=aliada)).json()
    assert corte["estado"] == "emitida" and corte["vence_en"] == str(HOY)
    sigue = (await client.get(f"{url}/{codigos[queda]}", headers=aliada)).json()
    assert sigue["estado"] == "emitida" and sigue["vence_en"] > str(HOY)


@pytest.mark.parametrize("como", ["baja", "cancelacion"])
async def test_cancelar_el_contrato_corta_la_vigencia_de_las_remisiones_por_usar(
    client, db, headers, escenario, aliada, monkeypatch, como
):
    """Sin contrato no hay cobertura: la remision deja de servir el dia de la baja, pero una
    atencion hecha hasta ese dia se sigue pudiendo reportar (decidido con el usuario)."""
    remision = (await _remitir(client, headers, escenario)).json()
    url = f"/api/v1/aliadas/mi-clinica/remisiones/{remision['codigo']}"
    if como == "baja":
        resp = await client.post(
            f"/api/v1/familias/{escenario['familia_id']}/baja",
            json={"motivo": "Se muda de ciudad"},
            headers=headers,
        )
    else:
        resp = await client.post(
            f"/api/v1/cartera/contratos/{escenario['contrato_id']}/cancelar",
            json={"motivo": "Se muda de ciudad"},
            headers=headers,
        )
    assert resp.status_code == 200, resp.text
    await db.commit()
    corte = (await client.get(url, headers=aliada)).json()
    assert corte["estado"] == "emitida" and corte["vence_en"] == str(HOY)
    assert corte["atencion_hasta"] == str(HOY)

    # Al dia siguiente ya vencio: lo atendido despues de la baja no se reporta...
    monkeypatch.setattr("app.modules.aliadas.service.hoy", lambda: HOY + timedelta(days=1))
    vencida = (await client.get(url, headers=aliada)).json()
    assert vencida["vencida"] is True and vencida["atencion_hasta"] == str(HOY)
    despues = await client.post(
        f"{url}/atencion",
        json={
            "fecha": str(HOY + timedelta(days=1)),
            "valor_atencion": "100000",
            "resumen": "Radiografia",
        },
        headers=aliada,
    )
    assert despues.status_code == 422
    assert "fuera de la vigencia" in despues.json()["detail"]
    # ...pero lo atendido hasta ese dia, si.
    antes = await client.post(
        f"{url}/atencion",
        json={"fecha": str(HOY), "valor_atencion": "100000", "resumen": "Rx de cadera"},
        headers=aliada,
    )
    assert antes.status_code == 200, antes.text
    assert antes.json()["estado"] == "utilizada"


@pytest.mark.obligacion("6.22-09")
async def test_la_remision_sin_usar_vence_pasado_el_plazo_y_libera_el_cupo(
    client, db, headers, escenario, aliada, en_worker, monkeypatch
):
    """6.22 Antes, una remision que vencia sin usarse dejaba su servicio agendado para siempre y
    el cupo del beneficio ocupado. Pasado el plazo para reportar, vence y libera el cupo."""
    from app.core.config import settings
    from app.workers.tasks.aliadas import vencer_remisiones

    remision = (await _remitir(client, headers, escenario)).json()
    url = f"/api/v1/aliadas/mi-clinica/remisiones/{remision['codigo']}"
    vence = HOY + timedelta(days=settings.REMISION_VIGENCIA_DIAS)
    plazo = vence + timedelta(days=settings.REMISION_GRACIA_REPORTE_DIAS)
    assert (await client.get(url, headers=aliada)).json()["reportar_hasta"] == str(plazo)
    assert (await _remitir(client, headers, escenario)).status_code == 422  # cupo anual usado

    # El ultimo dia del plazo sigue por usar: la clinica aun puede reportar lo atendido.
    monkeypatch.setattr("app.modules.aliadas.service.hoy", lambda: plazo)
    assert await en_worker(vencer_remisiones) == {"vencidas": 0}

    monkeypatch.setattr("app.modules.aliadas.service.hoy", lambda: plazo + timedelta(days=1))
    assert await en_worker(vencer_remisiones) == {"vencidas": 1}
    await db.commit()
    fila = await db.get(RemisionAliada, remision["id"])
    servicio = await db.get(Servicio, remision["servicio_id"])
    await db.refresh(fila)
    await db.refresh(servicio)
    assert (fila.estado, servicio.estado) == ("vencida", "cancelado")
    assert (await en_worker(vencer_remisiones)) == {"vencidas": 0}

    vista = (await client.get(url, headers=aliada)).json()
    assert (vista["estado"], vista["vencida"], vista["reportar_hasta"]) == ("vencida", True, None)
    reporte = await client.post(
        f"{url}/atencion",
        json={"fecha": str(HOY), "valor_atencion": "100000", "resumen": "Consulta"},
        headers=aliada,
    )
    assert reporte.status_code == 422 and "plazo" in reporte.json()["detail"]
    recuentos = await client.get("/api/v1/aliadas/remisiones/recuentos", headers=headers)
    assert recuentos.json()["vencida"] == 1
    # El cupo del beneficio queda libre.
    assert (await _remitir(client, headers, escenario)).status_code == 201


async def test_pasado_el_plazo_no_se_reporta_aunque_aun_no_haya_vencido(
    client, headers, escenario, aliada, monkeypatch
):
    """El plazo vale por si mismo: no depende de la hora a la que corra el proceso diario."""
    from app.core.config import settings

    remision = (await _remitir(client, headers, escenario)).json()
    url = f"/api/v1/aliadas/mi-clinica/remisiones/{remision['codigo']}"
    dias = settings.REMISION_VIGENCIA_DIAS + settings.REMISION_GRACIA_REPORTE_DIAS + 1
    monkeypatch.setattr("app.modules.aliadas.service.hoy", lambda: HOY + timedelta(days=dias))
    vista = (await client.get(url, headers=aliada)).json()
    assert vista["estado"] == "emitida" and vista["reportar_hasta"] is None
    reporte = await client.post(
        f"{url}/atencion",
        json={"fecha": str(HOY), "valor_atencion": "100000", "resumen": "Consulta"},
        headers=aliada,
    )
    assert reporte.status_code == 422 and "plazo" in reporte.json()["detail"]


async def test_vence_aunque_su_servicio_ya_se_haya_cancelado(
    client, db, headers, escenario, en_worker, monkeypatch
):
    """Si alguien cancelo el servicio desde Servicios, no hay cupo que liberar: solo vence."""
    from app.modules.servicios import service as servicios
    from app.workers.tasks.aliadas import vencer_remisiones

    remision = (await _remitir(client, headers, escenario)).json()

    def cancelar(s):
        servicio = s.get(Servicio, UUID(remision["servicio_id"]))
        servicios.cambiar_estado(s, servicio, EstadoServicio.CANCELADO, "La familia desistio")

    await db.run_sync(cancelar)
    await db.commit()
    monkeypatch.setattr("app.modules.aliadas.service.hoy", lambda: HOY + timedelta(days=60))
    assert await en_worker(vencer_remisiones) == {"vencidas": 1}
    fila = await db.get(RemisionAliada, remision["id"])
    await db.refresh(fila)
    assert fila.estado == "vencida"


async def test_la_baja_no_toca_las_remisiones_ya_usadas(client, db, headers, escenario, aliada):
    remision = (await _remitir(client, headers, escenario)).json()
    url = f"/api/v1/aliadas/mi-clinica/remisiones/{remision['codigo']}"
    await client.post(
        f"{url}/atencion",
        json={"fecha": str(HOY), "valor_atencion": "100000", "resumen": "Consulta"},
        headers=aliada,
    )
    await client.post(
        f"/api/v1/familias/{escenario['familia_id']}/baja",
        json={"motivo": "Se muda de ciudad"},
        headers=headers,
    )
    await db.commit()
    usada = (await client.get(url, headers=aliada)).json()
    assert usada["estado"] == "utilizada" and usada["vence_en"] == remision["vence_en"]


async def test_aliada_no_ve_remisiones_de_otra_clinica(client, db, headers, escenario, aliada):
    otra = (
        await client.post(
            "/api/v1/aliadas", json={"nombre": "Otra clinica", "ciudad": "Cali"}, headers=headers
        )
    ).json()
    await client.post(
        f"/api/v1/aliadas/{otra['id']}/convenios",
        json={
            "beneficio": "General",
            "tarifa": "50000",
            "vigente_desde": str(HOY - timedelta(days=1)),
        },
        headers=headers,
    )
    ajena = (await _remitir(client, headers, {**escenario, "clinica_id": otra["id"]})).json()
    resp = await client.get(
        f"/api/v1/aliadas/mi-clinica/remisiones/{ajena['codigo']}", headers=aliada
    )
    assert resp.status_code == 404


async def test_aliada_no_entra_al_resto_del_sistema(client, aliada):
    for ruta in ("/api/v1/familias", "/api/v1/aliadas/remisiones", "/api/v1/servicios"):
        assert (await client.get(ruta, headers=aliada)).status_code == 403, ruta


async def test_usuario_aliado_exige_su_clinica(client, headers):
    resp = await client.post(
        "/api/v1/auth/usuarios",
        json={
            "email": "x@aliada.co",
            "nombre": "Recepcion",
            "password": "secreto123",
            "rol": "aliada",
        },
        headers=headers,
    )
    assert resp.status_code == 422


# --- 6.22 Liquidacion --------------------------------------------------------------------


async def test_liquidacion_por_periodo(client, db, headers, escenario, aliada):
    remision = (await _remitir(client, headers, escenario)).json()
    await client.post(
        f"/api/v1/aliadas/mi-clinica/remisiones/{remision['codigo']}/atencion",
        json={"fecha": str(HOY), "valor_atencion": "100000", "resumen": "Consulta"},
        headers=aliada,
    )
    params = {"desde": str(HOY - timedelta(days=1)), "hasta": str(HOY)}
    (fila,) = (
        await client.get("/api/v1/aliadas/liquidacion", params=params, headers=headers)
    ).json()
    assert fila["atenciones"] == 1
    assert Decimal(fila["valor_atenciones"]) == Decimal("100000")
    assert Decimal(fila["saldo_a_pagar"]) == Decimal("80000")
    assert Decimal(fila["valor_familias"]) == Decimal("20000")

    csv = await client.get(
        "/api/v1/aliadas/liquidacion", params={**params, "formato": "csv"}, headers=headers
    )
    assert csv.headers["content-type"].startswith("text/csv")
    assert remision["codigo"] in csv.text and "TOTAL" in csv.text


async def test_la_aliada_tiene_sesion_reconocible_y_la_cierra(client, aliada):
    """El panel sabe quien inicio sesion por /auth/me; sin el, la aliada quedaba por fuera."""
    me = await client.get("/api/v1/auth/me", headers=aliada)
    assert me.status_code == 200
    assert me.json()["rol"] == "aliada"
    assert (await client.post("/api/v1/auth/logout", headers=aliada)).status_code == 200


# --- R3-PUB-04 La red de aliadas de la portada ----------------------------------------------------

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 32


async def _clinica(client: AsyncClient, headers, **extra) -> dict:
    datos = {"nombre": "Vida Animal", "ciudad": "Envigado", **extra}
    resp = await client.post("/api/v1/aliadas", json=datos, headers=headers)
    assert resp.status_code == 201, resp.text
    return resp.json()


async def test_la_portada_muestra_solo_las_aliadas_que_se_eligen_en_su_orden(
    client: AsyncClient, headers, almacenamiento
):
    await _clinica(client, headers, nombre="Kahuana", en_portada=True, orden_portada=2)
    vida = await _clinica(
        client,
        headers,
        en_portada=True,
        orden_portada=1,
        barrio=" Alcalá ",
        horario_semanal={"siempre": True},
        presentacion="Clínica con atención las 24 horas.",
        nit="900123456",
        email="vida@example.com",
    )
    await _clinica(client, headers, nombre="Interna sin portada")
    oculta = await _clinica(client, headers, nombre="Inactiva", en_portada=True)
    await client.patch(f"/api/v1/aliadas/{oculta['id']}", json={"activa": False}, headers=headers)
    resp = await client.put(
        f"/api/v1/aliadas/{vida['id']}/logo",
        files={"logo": ("vida.png", PNG, "image/png")},
        headers=headers,
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["logo_url"]

    # Sin sesion: lo que lee la portada.
    publicas = (await client.get("/api/v1/aliadas/publicas")).json()
    assert [a["nombre"] for a in publicas] == ["Vida Animal", "Kahuana"]
    primera = publicas[0]
    assert (primera["tipo_nombre"], primera["atiende_24h"], primera["barrio"]) == (
        "Clínica veterinaria",
        True,
        "Alcalá",
    )
    assert primera["logo_url"]
    # Nada interno: ni el NIT, ni el correo, ni los convenios.
    assert "nit" not in primera and "email" not in primera


async def test_quitar_el_logo_lo_deja_sin_borrar_el_archivo(
    client: AsyncClient, db, headers, almacenamiento
):
    vida = await _clinica(client, headers, en_portada=True)
    await client.put(
        f"/api/v1/aliadas/{vida['id']}/logo",
        files={"logo": ("vida.png", PNG, "image/png")},
        headers=headers,
    )
    resp = await client.delete(f"/api/v1/aliadas/{vida['id']}/logo", headers=headers)
    assert resp.status_code == 200 and resp.json()["logo_url"] is None
    assert (
        await db.scalar(text("SELECT count(*) FROM archivos WHERE proposito = 'logo_aliada'")) == 1
    )


async def test_el_logo_solo_admite_una_imagen(client: AsyncClient, headers, almacenamiento):
    vida = await _clinica(client, headers)
    resp = await client.put(
        f"/api/v1/aliadas/{vida['id']}/logo",
        files={"logo": ("x.pdf", b"%PDF-1.4" + b"0" * 32, "application/pdf")},
        headers=headers,
    )
    assert resp.status_code == 422


async def test_solo_el_administrador_cambia_el_logo(
    client: AsyncClient, db, headers, almacenamiento
):
    vida = await _clinica(client, headers)
    await crear_usuario(db, "ventas@timu.co", Rol.COMERCIAL)
    h = await login(client, "ventas@timu.co")
    resp = await client.put(
        f"/api/v1/aliadas/{vida['id']}/logo", files={"logo": ("v.png", PNG, "image/png")}, headers=h
    )
    assert resp.status_code == 403
