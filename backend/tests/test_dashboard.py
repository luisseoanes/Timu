"""Seccion 8 Indicadores con formula documentada, filtros, cache, exportables y
reportes programados."""

import io
import time
from datetime import date, timedelta
from decimal import Decimal

import pytest
from httpx import AsyncClient

from app.core.enums import EstadoServicio, Rol, TipoServicio
from app.core.tiempo import ahora, hoy
from app.integrations import correo
from app.modules.afiliaciones import ciclo
from app.modules.cartera import service as cartera
from app.modules.dashboard import reportes, service
from app.modules.dashboard.models import ReporteProgramado
from app.modules.encuestas.models import Encuesta
from app.modules.rutas.models import ParadaRuta, Ruta
from app.modules.servicios import service as servicios
from app.modules.servicios.models import Servicio
from tests import fabricas
from tests.conftest import crear_usuario, login

pytestmark = pytest.mark.integration

HOY = hoy()
DESDE, HASTA = HOY - timedelta(days=10), HOY


@pytest.fixture
async def operacion(db):
    """Un mes de operacion pequeno pero completo, en Cali y Bogota."""
    cali1, _ = await fabricas.afiliada(db, HOY - timedelta(days=2), telefono="+573001000001")
    cali2, _ = await fabricas.afiliada(db, HOY - timedelta(days=1), telefono="+573001000002")
    bogota, _ = await fabricas.afiliada(
        db, HOY - timedelta(days=3), ciudad="Bogotá", telefono="+573001000003"
    )
    # Una familia que paga su primera cuota y otra que se retira.
    await db.run_sync(
        lambda s: cartera.registrar_pago_manual(
            s,
            familia_id=cali1.id,
            valor=Decimal(45_000),
            medio="efectivo",
            referencia="EF-1",
            fecha_pago=None,
            cuota_id=None,
            notas=None,
            usuario_id=None,
        )
    )
    await db.run_sync(ciclo.dar_de_baja, bogota, "se mudo")
    # Una consulta completada, encuestada con 4, dentro de una ruta cumplida.
    servicio = Servicio(
        familia_id=cali1.id,
        tipo_codigo="consulta_domiciliaria",
        tipo=TipoServicio.DOMICILIARIO,
        ciudad="Cali",
        programado_para=ahora() - timedelta(days=1),
        estado=EstadoServicio.COMPLETADO,
    )
    db.add(servicio)
    await db.flush()
    db.add(
        Encuesta(
            servicio_id=servicio.id,
            familia_id=cali1.id,
            token="t1",
            programada_para=ahora(),
            enviada_en=ahora(),
            respondida_en=ahora(),
            puntaje=4,
            estado="respondida",
        )
    )
    ruta = Ruta(
        fecha=HOY - timedelta(days=1),
        ciudad="Cali",
        estado="finalizada",
        inicio_real=ahora() - timedelta(days=1, hours=2),
        fin_real=ahora() - timedelta(days=1),
    )
    db.add(ruta)
    await db.flush()
    estimada = ahora() - timedelta(days=1)
    db.add(
        ParadaRuta(
            ruta_id=ruta.id,
            servicio_id=servicio.id,
            orden=1,
            estado="completada",
            llegada_estimada=estimada,
            llegada_en=estimada + timedelta(minutes=10),
            salida_en=estimada + timedelta(minutes=40),
        )
    )
    await db.flush()


async def _calcular(db, ciudad=None, codigos=None):
    return (await db.run_sync(service.calcular, DESDE, HASTA, ciudad, codigos))["indicadores"]


# --- Seccion 8 Indicadores ---------------------------------------------------------------


@pytest.mark.obligacion("8-01", "8-09", "8-10", "8-13", "8-17", "8-18")
async def test_indicadores_del_periodo(db, operacion):
    i = await _calcular(db)
    assert (i["afiliaciones"], i["retiros"]) == (3, 1)
    assert i["recaudo"] == 45_000.0
    assert i["facturado"] == 3 * 45_000.0
    assert i["servicios_por_tipo"] == {"consulta_domiciliaria": 1}
    assert i["satisfaccion"]["promedio"] == 4.0 and i["satisfaccion"]["tasa_respuesta"] == 1.0
    assert i["cumplimiento_rutas"]["cumplimiento"] == 1.0
    assert i["cumplimiento_rutas"]["puntualidad"] == 1.0


@pytest.mark.obligacion("8-16")
async def test_reprogramados_cuenta_cada_servicio_una_vez(db):
    """Unidad 6b (decidido con el usuario el 2026-12-11): servicios distintos reprogramados en el
    periodo, de la historia de estados. Uno movido dos veces cuenta uno; fuera del periodo, nada."""
    familia, _ = await fabricas.afiliada(db, HOY, telefono="+573001000021")

    def nuevo(s):
        servicio = Servicio(
            familia_id=familia.id,
            tipo_codigo="consulta_domiciliaria",
            tipo=TipoServicio.DOMICILIARIO,
            ciudad=familia.ciudad,
            programado_para=ahora(),
            estado=EstadoServicio.AGENDADO,
        )
        s.add(servicio)
        s.flush()
        return servicio

    dos_veces, una_vez, _nunca = [await db.run_sync(nuevo) for _ in range(3)]
    for servicio, veces in ((dos_veces, 2), (una_vez, 1)):
        for _ in range(veces):
            await db.run_sync(
                servicios.cambiar_estado, servicio, EstadoServicio.REPROGRAMADO, "No estaba"
            )
            await db.run_sync(servicios.cambiar_estado, servicio, EstadoServicio.AGENDADO)
    assert await _calcular(db, codigos=["reprogramados"]) == {"reprogramados": 2}
    pasado = service.periodo(HOY - timedelta(days=40), HOY - timedelta(days=30), None)
    assert await db.run_sync(service.reprogramados, pasado) == 0


@pytest.mark.obligacion("8-09")
async def test_filtro_por_ciudad(db, operacion):
    i = await _calcular(db, ciudad="Cali", codigos=["afiliaciones", "retiros", "recaudo"])
    assert i == {"afiliaciones": 2, "retiros": 0, "recaudo": 45_000.0}


@pytest.mark.obligacion("8-12")
async def test_mora_al_cierre(db):
    await fabricas.afiliada(db, HOY - timedelta(days=40), telefono="+573001000009")
    await db.run_sync(cartera.generar_cuotas, HOY)
    i = await _calcular(db, codigos=["mora"])
    assert i["mora"]["contratos_en_mora"] == 1 and i["mora"]["saldo_vencido"] > 0


@pytest.mark.obligacion("8-12")
async def test_la_mora_de_un_cierre_pasado_no_cambia_al_pagar_despues(db):
    """Una cuota vencida al cierre sigue en mora ese dia aunque se pague despues: si no, la
    serie de la evolucion mostraria los meses pasados sin mora."""
    familia, contrato = await fabricas.afiliada(
        db, HOY - timedelta(days=70), telefono="+573001000011"
    )
    await db.run_sync(cartera.generar_cuotas, HOY)
    cuotas = await db.run_sync(lambda s: cartera.cuotas_abiertas(s, contrato.id))
    primera = min(cuotas, key=lambda c: c.fecha_vencimiento)
    cierre = primera.fecha_vencimiento + timedelta(days=1)
    assert cierre < HOY
    pasado = service.periodo(cierre - timedelta(days=10), cierre, None)

    antes = await db.run_sync(service.mora, pasado)
    assert antes["contratos_en_mora"] == 1
    saldo = sum((c.valor - c.valor_pagado for c in cuotas), Decimal(0))
    await db.run_sync(
        lambda s: cartera.registrar_pago_manual(
            s,
            familia_id=familia.id,
            valor=saldo,
            medio="efectivo",
            referencia="EF-MORA",
            fecha_pago=None,
            cuota_id=None,
            notas=None,
            usuario_id=None,
        )
    )
    assert await db.run_sync(service.mora, pasado) == antes
    hoy = await db.run_sync(service.mora, service.periodo(HOY - timedelta(days=10), HOY, None))
    assert hoy["contratos_en_mora"] == 0


async def test_cache_y_rendimiento(db, operacion):
    inicio = time.perf_counter()
    primera = await _calcular(db)
    assert time.perf_counter() - inicio < 2  # el tablero responde en menos de dos segundos
    await fabricas.afiliada(db, HOY, telefono="+573001000010")
    assert (await _calcular(db))["afiliaciones"] == primera["afiliaciones"]  # cacheado
    from app.core import cache

    cache.obtener().limpiar("dashboard:")
    assert (await _calcular(db))["afiliaciones"] == primera["afiliaciones"] + 1


async def test_periodo_invalido(client: AsyncClient, headers):
    resp = await client.get(
        "/api/v1/dashboard/indicadores",
        params={"desde": str(HASTA), "hasta": str(DESDE)},
        headers=headers,
    )
    assert resp.status_code == 422


@pytest.mark.obligacion("8-01")
async def test_definiciones_documentadas(client: AsyncClient, headers):
    defs = (await client.get("/api/v1/dashboard/definiciones", headers=headers)).json()
    assert {d["codigo"] for d in defs} == set(service.INDICADORES)
    assert all(len(d["formula"]) > 20 for d in defs)


async def test_el_medico_no_ve_el_dashboard(client: AsyncClient, db):
    await crear_usuario(db, "vet@timu.co", Rol.MEDICO)
    resp = await client.get(
        "/api/v1/dashboard/indicadores",
        params={"desde": str(DESDE), "hasta": str(HASTA)},
        headers=await login(client, "vet@timu.co"),
    )
    assert resp.status_code == 403


# --- Seccion 8 Exportables y reportes ---------------------------------------------------------


@pytest.mark.obligacion("8-01")
async def test_exporta_csv_y_excel(client: AsyncClient, db, operacion, equipo):
    await db.commit()
    headers = await login(client, equipo[Rol.GERENCIA].email)
    params = {"desde": str(DESDE), "hasta": str(HASTA)}
    csv = await client.get(
        "/api/v1/dashboard/indicadores", params={**params, "formato": "csv"}, headers=headers
    )
    assert csv.headers["content-type"].startswith("text/csv")
    assert "Afiliaciones" in csv.content.decode("utf-8-sig")

    xlsx = await client.get(
        "/api/v1/dashboard/indicadores", params={**params, "formato": "xlsx"}, headers=headers
    )
    from openpyxl import load_workbook

    libro = load_workbook(io.BytesIO(xlsx.content))
    assert libro.sheetnames == ["Indicadores", "Definiciones"]
    valores = [fila[0] for fila in libro["Indicadores"].iter_rows(values_only=True)]
    assert "Afiliaciones" in valores


# --- Evolucion: series del panel ----------------------------------------------------------------


def test_doce_meses_que_terminan_en_el_periodo():
    meses = service.tramos(date(2026, 11, 13))
    assert len(meses) == 12
    assert meses[0] == (date(2025, 12, 1), date(2025, 12, 31))
    assert meses[1] == (date(2026, 1, 1), date(2026, 1, 31))
    assert meses[-1] == (date(2026, 11, 1), date(2026, 11, 13))


def test_periodo_comparable():
    # Este mes: el mismo tramo del mes anterior.
    assert service.periodo_comparable(date(2026, 11, 1), date(2026, 11, 13)) == (
        date(2026, 10, 1),
        date(2026, 10, 13),
    )
    # Un mes de 31 dias contra uno de 30.
    assert service.periodo_comparable(date(2026, 12, 1), date(2026, 12, 31)) == (
        date(2026, 11, 1),
        date(2026, 11, 30),
    )
    # Este ano: el mismo tramo del ano anterior.
    assert service.periodo_comparable(date(2026, 1, 1), date(2026, 11, 13)) == (
        date(2025, 1, 1),
        date(2025, 11, 13),
    )
    # Ultimos 30 dias: los 30 dias de antes.
    assert service.periodo_comparable(date(2026, 10, 15), date(2026, 11, 13)) == (
        date(2026, 9, 15),
        date(2026, 10, 14),
    )


@pytest.mark.obligacion("8-01")
async def test_evolucion_por_la_api(client: AsyncClient, db, operacion, equipo):
    await db.commit()
    headers = await login(client, equipo[Rol.GERENCIA].email)
    resp = await client.get(
        "/api/v1/dashboard/evolucion",
        params={"desde": str(DESDE), "hasta": str(HASTA), "codigos": ["afiliaciones", "vigentes"]},
        headers=headers,
    )
    assert resp.status_code == 200, resp.text
    datos = resp.json()
    meses = datos["meses"]
    assert len(meses) == 12
    assert meses[-1]["periodo"]["hasta"] == str(HOY)
    assert [m["parcial"] for m in meses[:-1]] == [False] * 11
    assert sum(m["indicadores"]["afiliaciones"] for m in meses) == 3
    assert meses[-1]["indicadores"]["vigentes"] == 2  # la de Bogota se retiro
    assert set(datos["anterior"]["indicadores"]) == {"afiliaciones", "vigentes"}

    invalido = await client.get(
        "/api/v1/dashboard/evolucion",
        params={"desde": str(HASTA), "hasta": str(DESDE)},
        headers=headers,
    )
    assert invalido.status_code == 422


@pytest.mark.obligacion("12-03")
async def test_cada_perfil_ve_las_cifras_de_su_funcion(client: AsyncClient, db, operacion, equipo):
    # Seccion 12 (docs/perfiles-y-permisos.md): encima de su linea de hoy, cada perfil ve sus
    # cifras y solo esas; los exportables son de Gerencia.
    await db.commit()
    params = {"desde": str(DESDE), "hasta": str(HASTA)}
    for rol, suyos in service.INDICADORES_POR_ROL.items():
        sesion = await login(client, equipo[rol].email)
        resp = await client.get("/api/v1/dashboard/indicadores", params=params, headers=sesion)
        assert resp.status_code == 200, (rol, resp.text)
        assert set(resp.json()["indicadores"]) == set(suyos), rol
        # Y la base le deja leer lo que cada cifra cuenta: sin permiso, saldria vacia.
        if "satisfaccion" in suyos:
            assert resp.json()["indicadores"]["satisfaccion"]["promedio"] == 4.0, rol
    atencion = await login(client, equipo[Rol.ATENCION_CLIENTE].email)
    for url, extra in (
        ("indicadores", {"codigos": ["recaudo", "afiliaciones"]}),
        ("evolucion", {"codigos": ["vigentes"]}),
        ("indicadores", {"formato": "csv"}),
    ):
        resp = await client.get(
            f"/api/v1/dashboard/{url}", params={**params, **extra}, headers=atencion
        )
        assert resp.status_code == 403, (url, extra)


@pytest.mark.obligacion("12-09")
async def test_quien_lleva_comercial_y_administracion_ve_las_cifras_de_las_dos(
    client: AsyncClient, db, operacion
):
    await crear_usuario(
        db, "laura@timu.co", Rol.ADMINISTRACION, perfiles=[Rol.ADMINISTRACION, Rol.COMERCIAL]
    )
    sesion = await login(client, "laura@timu.co")
    params = {"desde": str(DESDE), "hasta": str(HASTA)}
    resp = await client.get("/api/v1/dashboard/indicadores", params=params, headers=sesion)
    assert resp.status_code == 200, resp.text
    esperadas = set(service.INDICADORES_POR_ROL[Rol.ADMINISTRACION]) | set(
        service.INDICADORES_POR_ROL[Rol.COMERCIAL]
    )
    assert set(resp.json()["indicadores"]) == esperadas
    csv = await client.get(
        "/api/v1/dashboard/indicadores", params={**params, "formato": "csv"}, headers=sesion
    )
    assert csv.status_code == 403, "los exportables siguen siendo de Gerencia"


async def test_gerencia_filtra_por_ciudad_desde_la_api(client: AsyncClient, db, operacion, equipo):
    # La ciudad se lee de la familia: sin poder leer familias, la base devolveria ceros.
    await db.commit()
    resp = await client.get(
        "/api/v1/dashboard/indicadores",
        params={
            "desde": str(DESDE),
            "hasta": str(HASTA),
            "ciudad": "Cali",
            "codigos": ["afiliaciones", "recaudo"],
        },
        headers=await login(client, equipo[Rol.GERENCIA].email),
    )
    assert resp.json()["indicadores"] == {"afiliaciones": 2, "recaudo": 45_000.0}


async def test_el_medico_no_ve_la_evolucion(client: AsyncClient, db):
    await crear_usuario(db, "vet2@timu.co", Rol.MEDICO)
    resp = await client.get(
        "/api/v1/dashboard/evolucion",
        params={"desde": str(DESDE), "hasta": str(HASTA)},
        headers=await login(client, "vet2@timu.co"),
    )
    assert resp.status_code == 403


def test_periodo_anterior():
    lunes = date(2026, 10, 19)
    assert reportes.periodo_anterior("semanal", lunes) == (date(2026, 10, 12), date(2026, 10, 18))
    assert reportes.periodo_anterior("mensual", date(2026, 11, 1)) == (
        date(2026, 10, 1),
        date(2026, 10, 31),
    )
    assert reportes.periodo_anterior("diaria", lunes) == (date(2026, 10, 18), date(2026, 10, 18))


@pytest.mark.obligacion("8-01", "9-03", "I-18")
async def test_reporte_semanal_por_correo(client: AsyncClient, db, operacion, headers, monkeypatch):
    enviados = []
    # Con servidor de correo: sin el, el reporte no sale (unidad 8d-3, la prueba de abajo).
    monkeypatch.setattr(correo, "configurado", lambda: True)
    monkeypatch.setattr(
        correo,
        "enviar",
        lambda destino, asunto, cuerpo, adjuntos=None: enviados.append((destino, asunto, adjuntos))
        or "enviado",
    )
    await db.commit()
    malo = await client.post(
        "/api/v1/dashboard/reportes",
        json={
            "nombre": "x",
            "periodicidad": "semanal",
            "destinatarios": ["a@b.co"],
            "indicadores": ["inventado"],
        },
        headers=headers,
    )
    assert malo.status_code == 422
    creado = await client.post(
        "/api/v1/dashboard/reportes",
        json={
            "nombre": "Gerencia semanal",
            "periodicidad": "semanal",
            "destinatarios": ["gerencia@timu.co", "socios@timu.co"],
        },
        headers=headers,
    )
    assert creado.status_code == 201, creado.text

    lunes = HOY - timedelta(days=HOY.weekday())
    martes = lunes + timedelta(days=1)
    assert (await db.run_sync(reportes.enviar_programados, martes))["enviados"] == 0
    assert (await db.run_sync(reportes.enviar_programados, lunes))["enviados"] == 1
    assert [d for d, _, _ in enviados] == ["gerencia@timu.co", "socios@timu.co"]
    nombre, contenido, tipo = enviados[0][2][0]
    assert nombre.endswith(".xlsx") and contenido.startswith(b"PK")
    # El mismo dia no sale dos veces.
    reporte = await db.get(ReporteProgramado, creado.json()["id"])
    reporte.ultimo_envio = ahora()
    assert (await db.run_sync(reportes.enviar_programados, HOY))["enviados"] == 0


@pytest.mark.obligacion("8-01", "9-03")
async def test_sin_servidor_de_correo_el_reporte_no_se_da_por_enviado(db, operacion, monkeypatch):
    """Unidad 8d-3 (IP-13, IB-39): sin SMTP, `correo.enviar` no envia y devuelve «no_configurado».
    Antes el reporte se apuntaba como enviado y el panel decia «ultimo envio»."""
    monkeypatch.setattr(correo, "configurado", lambda: False)
    monkeypatch.setattr(
        correo, "enviar", lambda destino, asunto, cuerpo, adjuntos=None: "no_configurado"
    )
    reporte = ReporteProgramado(
        nombre="Gerencia diaria", periodicidad="diaria", destinatarios=["gerencia@timu.co"]
    )
    db.add(reporte)
    await db.flush()
    resumen = await db.run_sync(reportes.enviar_programados, HOY)
    assert resumen == {"enviados": 0, "fallidos": 1}
    assert reporte.ultimo_envio is None
    assert reporte.ultimo_error == "No salió. Falta configurar el correo de la plataforma."
