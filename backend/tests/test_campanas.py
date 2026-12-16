"""6.16 segmentos; 6.18 campanas con previsualizacion, envio controlado,
resultados y programacion recurrente."""

from datetime import timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select

from app.core.enums import Rol
from app.core.tiempo import ahora, hoy
from app.modules.afiliaciones import ciclo
from app.modules.campanas import segmentos, service
from app.modules.campanas.models import Campana, DestinatarioCampana, EjecucionCampana
from app.modules.cartera import service as cartera
from app.modules.comunicaciones.models import BajaComunicaciones, Mensaje, PlantillaWhatsApp
from app.modules.preventivos.models import EventoPreventivo
from tests import fabricas
from tests.conftest import crear_usuario, login

pytestmark = pytest.mark.integration

PLANTILLA = "promo_vacunas"


@pytest.fixture
async def base(db):
    """Cali con perro, Bogota con gato, Cali en mora y una baja (que nunca cuenta)."""
    db.add(
        PlantillaWhatsApp(
            nombre=PLANTILLA,
            titulo="Descuento en vacunas",
            cuerpo="Hola {{1}}, {{2}} tiene descuento en vacunas",
            variables=["titular", "mascota"],
            estado_aprobacion="aprobada",
            activa=True,
        )
    )
    cali, _ = await fabricas.afiliada(db, hoy(), telefono="+573001000001")
    bogota, _ = await fabricas.afiliada(db, hoy(), ciudad="Bogotá", telefono="+573001000002")
    bogota.mascotas[0].especie = "felino"
    # Congelada: debe desde hace 15 dias (a los 30 se cancelaria, respuesta 47 de TIMU).
    morosa, contrato = await fabricas.afiliada(
        db, hoy() - timedelta(days=15), telefono="+573001000003"
    )
    await db.run_sync(cartera.generar_cuotas, hoy())
    await db.run_sync(cartera.revisar_cartera, hoy())
    retirada, _ = await fabricas.afiliada(db, hoy(), telefono="+573001000004")
    await db.run_sync(ciclo.dar_de_baja, retirada, "se mudo")
    cali.titular_nombre, morosa.titular_nombre = "Ana Cali", "Mora Cali"
    await db.flush()
    return {"cali": cali, "bogota": bogota, "morosa": morosa}


# --- 6.16 Segmentos ----------------------------------------------------------------------


@pytest.mark.obligacion("6.2-08", "6.2-11", "6.16-02", "6.16-04", "6.16-10", "6.18-05", "6.18-06")
async def test_filtros_combinables(db, base):
    def contar(**filtros):
        return db.run_sync(segmentos.contar, segmentos.FiltrosSegmento(**filtros))

    assert await contar() == 3  # la baja nunca entra
    assert await contar(ciudades=["Cali"]) == 2
    assert await contar(especies=["felino"]) == 1
    assert await contar(dias_mora_min=5) == 1
    assert await contar(ciudades=["Cali"], dias_mora_min=5) == 1
    assert await contar(ciudades=["Bogotá"], dias_mora_min=5) == 0
    assert await contar(sin_servicio_dias=30) == 3


@pytest.mark.obligacion("6.16-01", "6.16-05", "6.16-09", "6.18-02", "6.18-07")
async def test_segmentar_por_zona_edad_y_preventivos(client: AsyncClient, db, base, headers):
    """6.16 zona, edad y condiciones preventivas; 6.18 campanas por zona y preventivas."""
    cali, bogota, morosa = base["cali"], base["bogota"], base["morosa"]
    bogota.barrio = "Chapinero"
    cali.mascotas[0].fecha_nacimiento = hoy() - timedelta(days=200)  # cachorro: 0 anos
    bogota.mascotas[0].fecha_nacimiento = hoy() - timedelta(days=365 * 9)  # mayor: 8 o 9
    db.add_all(
        [
            EventoPreventivo(
                mascota_id=cali.mascotas[0].id,
                tipo="vacuna",
                fecha_programada=hoy() - timedelta(days=10),
            ),
            EventoPreventivo(
                mascota_id=morosa.mascotas[0].id,
                tipo="desparasitacion_interna",
                fecha_programada=hoy() + timedelta(days=5),
            ),
        ]
    )
    await db.flush()

    def contar(**filtros):
        return db.run_sync(segmentos.contar, segmentos.FiltrosSegmento(**filtros))

    # Zona: el barrio, sin distinguir mayusculas ni espacios.
    assert await contar(barrios=["  chapinero "]) == 1
    assert await contar(barrios=["El Poblado"]) == 2
    # Edad en anos cumplidos; sin fecha de nacimiento no entra.
    assert await contar(edad_max_anios=1) == 1
    assert await contar(edad_min_anios=7) == 1
    assert await contar(edad_min_anios=1, edad_max_anios=6) == 0
    # Preventivos vencidos, por vencer y de un tipo.
    assert await contar(preventivo_vencido=True) == 1
    assert await contar(preventivo_en_dias=7) == 1
    assert await contar(preventivo_vencido=True, preventivo_en_dias=7) == 2
    assert await contar(preventivo_en_dias=7, tipos_preventivo=["vacuna"]) == 0

    # Comercial lo ve igual desde la API (la base le deja leer mascotas y preventivos).
    await db.commit()
    resp = await client.post(
        "/api/v1/segmentos/previsualizacion",
        json={"preventivo_vencido": True, "preventivo_en_dias": 7},
        headers=headers,
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["total"] == 2


@pytest.mark.obligacion("6.16-06")
async def test_segmento_guardado_muestra_su_alcance(client: AsyncClient, db, base, headers):
    await db.commit()
    creado = await client.post(
        "/api/v1/segmentos",
        json={"nombre": "Cali al dia", "filtros": {"ciudades": ["Cali"], "estados": ["activa"]}},
        headers=headers,
    )
    assert creado.status_code == 201, creado.text
    conteo = await client.get(f"/api/v1/segmentos/{creado.json()['id']}/conteo", headers=headers)
    assert conteo.json()["total"] == 1
    assert conteo.json()["muestra"][0]["titular"] == "Ana Cali"


# --- 6.18 Creacion y previsualizacion ----------------------------------------------------


async def _campana(client, headers, **extra) -> dict:
    datos = {
        "nombre": "Vacunas de octubre",
        "plantilla": PLANTILLA,
        "variables": ["titular_nombre", "mascota_nombre"],
        "segmento": {"ciudades": ["Cali"]},
        **extra,
    }
    return await client.post("/api/v1/campanas", json=datos, headers=headers)


@pytest.mark.obligacion("6.16-11", "6.18-01", "6.18-05", "6.18-10")
async def test_campana_se_valida_contra_la_plantilla(client, db, base, headers):
    await db.commit()
    assert (await _campana(client, headers, plantilla="no_aprobada")).status_code == 422
    assert (await _campana(client, headers, variables=["titular_nombre"])).status_code == 422
    assert (
        await _campana(client, headers, variables=["titular_nombre", "cumpleanos"])
    ).status_code == 422
    creada = await _campana(client, headers)
    assert creada.status_code == 201
    # DEU-10: la ficha dice la plantilla como la llama el equipo, no por su codigo de Meta.
    assert creada.json()["plantilla_titulo"] == "Descuento en vacunas"
    [listada] = (await client.get("/api/v1/campanas", headers=headers)).json()
    assert listada["plantilla_titulo"] == "Descuento en vacunas"


@pytest.mark.obligacion("6.16-11", "6.18-01", "6.18-09")
async def test_previsualizacion_con_exclusiones(client, db, base, headers):
    db.add(BajaComunicaciones(destino="+573001000003", canal="whatsapp"))
    await db.commit()
    campana = (await _campana(client, headers)).json()
    vista = (
        await client.get(f"/api/v1/campanas/{campana['id']}/previsualizacion", headers=headers)
    ).json()
    assert (vista["audiencia"], vista["excluidos_por_baja"], vista["se_enviaran"]) == (2, 1, 1)
    assert vista["ejemplos"][0]["mensaje"].startswith("Hola Ana Cali, Mascota0")


@pytest.mark.obligacion("6.18-01", "12-04")
async def test_solo_comercial_o_admin_crean_campanas(client, db, base):
    await crear_usuario(db, "op@timu.co", Rol.ADMINISTRACION)
    resp = await _campana(client, await login(client, "op@timu.co"))
    assert resp.status_code == 403


# --- 6.18 Envio controlado ---------------------------------------------------------------


async def _lanzada(db, base, **campana) -> Campana:
    c = await db.run_sync(
        service.guardar,
        None,
        {
            "nombre": "Prueba",
            "plantilla": PLANTILLA,
            "variables": ["titular_nombre", "mascota_nombre"],
            "segmento": {},
            **campana,
        },
        None,
    )
    await db.run_sync(service.programar, c, None, campana.get("recurrencia", "ninguna"))
    assert await db.run_sync(service.lanzar_programadas, ahora() + timedelta(seconds=1)) == 1
    return c


@pytest.mark.obligacion("6.18-09")
async def test_envio_al_ritmo_permitido_y_respetando_bajas(db, base):
    db.add(BajaComunicaciones(destino="+573001000002", canal="whatsapp"))
    campana = await _lanzada(db, base)
    ejecucion = await db.scalar(select(EjecucionCampana))
    assert (ejecucion.audiencia, ejecucion.excluidos) == (3, 1)

    primera = await db.run_sync(service.despachar, 1)
    assert primera["encolados"] == 1 and campana.estado == "en_envio"
    segunda = await db.run_sync(service.despachar, 10)
    assert segunda == {"encolados": 1, "excluidos": 0, "terminadas": 1}
    assert campana.estado == "finalizada"

    mensajes = list(await db.scalars(select(Mensaje).where(Mensaje.campana_id == campana.id)))
    assert len(mensajes) == 2 and all(m.masivo for m in mensajes)
    excluido = await db.scalar(
        select(DestinatarioCampana).where(DestinatarioCampana.estado == "excluido")
    )
    assert (excluido.telefono, excluido.motivo_exclusion) == ("+573001000002", "baja_voluntaria")


@pytest.mark.obligacion("6.18-09")
async def test_baja_posterior_a_congelar_la_audiencia_tambien_se_respeta(db, base):
    campana = await _lanzada(db, base)
    db.add(BajaComunicaciones(destino="+573001000001", canal="whatsapp"))
    await db.flush()
    await db.run_sync(service.despachar, 10)
    traza = await db.scalar(
        select(DestinatarioCampana).where(DestinatarioCampana.telefono == "+573001000001")
    )
    assert traza.estado == "excluido"
    assert (
        await db.scalar(
            select(func.count())
            .select_from(Mensaje)
            .where(Mensaje.campana_id == campana.id, Mensaje.estado == "encolado")
        )
        == 2
    )


@pytest.mark.obligacion("6.18-13")
async def test_cancelar_detiene_lo_pendiente(db, base):
    campana = await _lanzada(db, base)
    await db.run_sync(service.despachar, 1)
    await db.run_sync(service.cancelar, campana)
    await db.run_sync(service.despachar, 10)
    assert (
        await db.scalar(
            select(func.count()).select_from(Mensaje).where(Mensaje.campana_id == campana.id)
        )
        == 1
    )


# --- 6.18 Resultados ---------------------------------------------------------------------


@pytest.mark.obligacion("6.18-12", "6.18-13")
async def test_resultados_y_exportacion(client, db, base, headers):
    campana = await _lanzada(db, base)
    await db.run_sync(service.despachar, 10)
    mensajes = list(
        await db.scalars(
            select(Mensaje).where(Mensaje.campana_id == campana.id).order_by(Mensaje.destino)
        )
    )
    mensajes[0].estado, mensajes[0].entregado_en, mensajes[0].leido_en = "leido", ahora(), ahora()
    mensajes[1].estado = "entregado"
    mensajes[2].estado = "fallido"
    db.add(
        Mensaje(
            canal="whatsapp",
            linea="atencion",
            direccion="entrante",
            destino=mensajes[0].destino,
            contenido="Quiero agendar",
            estado="recibido",
            # En produccion llega en su propia transaccion, despues del envio.
            created_at=ahora() + timedelta(minutes=5),
        )
    )
    campana_id = campana.id
    await db.commit()

    r = (await client.get(f"/api/v1/campanas/{campana_id}/resultados", headers=headers)).json()
    assert r["audiencia"] == 3 and r["encolados"] == 3
    assert (r["entregados"], r["leidos"], r["respondidos"], r["fallidos"]) == (2, 1, 1, 1)

    csv = await client.get(
        f"/api/v1/campanas/{campana_id}/resultados", params={"formato": "csv"}, headers=headers
    )
    assert csv.headers["content-type"].startswith("text/csv")
    assert csv.text.count("\n") == 4 and "respondio" in csv.text.splitlines()[0]


@pytest.mark.obligacion("6.18-13")
async def test_lo_que_no_salio_por_falta_del_numero_no_cuenta_como_enviado(
    client, db, base, headers
):
    """Unidad 8d-3 (IB-37): sin numero conectado, el mensaje queda «Sin enviar», y la campana lo
    cuenta como no salido, no como enviado."""
    campana = await _lanzada(db, base)
    await db.run_sync(service.despachar, 10)
    mensajes = list(await db.scalars(select(Mensaje).where(Mensaje.campana_id == campana.id)))
    mensajes[0].estado = "enviado"
    mensajes[1].estado = "sin_configurar"
    mensajes[2].estado = "fallido"
    campana_id = campana.id
    await db.commit()

    r = (await client.get(f"/api/v1/campanas/{campana_id}/resultados", headers=headers)).json()
    assert (r["encolados"], r["enviados"], r["fallidos"]) == (3, 1, 2)


# --- 6.18 Programadas y recurrentes ------------------------------------------------------


@pytest.mark.obligacion("6.18-03")
async def test_campana_programada_a_futuro(db, base):
    c = await db.run_sync(
        service.guardar,
        None,
        {"nombre": "Futuro", "plantilla": PLANTILLA, "variables": ["titular_nombre", "ciudad"]},
        None,
    )
    await db.run_sync(service.programar, c, ahora() + timedelta(days=2), "ninguna")
    assert await db.run_sync(service.lanzar_programadas, ahora()) == 0
    assert (
        await db.run_sync(service.lanzar_programadas, ahora() + timedelta(days=2, minutes=1)) == 1
    )


@pytest.mark.obligacion("6.16-12", "6.18-03")
async def test_campana_recurrente_se_repite_sola(db, base):
    campana = await _lanzada(db, base, recurrencia="semanal")
    await db.run_sync(service.despachar, 10)
    assert campana.estado == "programada"
    assert campana.proxima_ejecucion > ahora() + timedelta(days=6)
    otra = await db.run_sync(service.lanzar_programadas, ahora() + timedelta(days=7, minutes=1))
    assert otra == 1
    assert await db.scalar(select(func.count()).select_from(EjecucionCampana)) == 2
