"""6.20 Encuesta al cierre, respuesta por enlace o WhatsApp, seguimiento y alerta
por calificacion baja."""

from datetime import timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.core.config import settings
from app.core.enums import EstadoServicio, Rol, TipoServicio
from app.core.tiempo import ahora, hoy
from app.modules.comunicaciones import service as comunicaciones
from app.modules.comunicaciones.models import Mensaje, PlantillaWhatsApp
from app.modules.encuestas import service
from app.modules.encuestas.models import ConfiguracionEncuesta, Encuesta
from app.modules.servicios import service as servicios
from app.modules.servicios.models import Servicio
from app.modules.tareas.models import Tarea
from app.workers.tasks import encuestas as tarea
from tests import fabricas
from tests.conftest import crear_usuario

pytestmark = pytest.mark.integration


def _plantillas(db) -> None:
    for nombre in ("encuesta_satisfaccion", "seguimiento_post"):
        db.add(
            PlantillaWhatsApp(
                nombre=nombre,
                cuerpo="Hola {{1}}, como te fue con {{2}}? Califica aqui: {{3}}",
                variables=["titular", "mascota", "enlace"],
                estado_aprobacion="aprobada",
                activa=True,
            )
        )


async def _atendido(db, tipo="control_post", telefono="+573001112233") -> Servicio:
    """Servicio en atencion, atendido por una medica, listo para completarse."""
    familia, _ = await fabricas.afiliada(db, hoy(), telefono=telefono)
    medica = await crear_usuario(db, f"vet{telefono[-4:]}@timu.co", Rol.MEDICO)
    servicio = Servicio(
        familia_id=familia.id,
        mascota_id=familia.mascotas[0].id,
        tipo_codigo=tipo,
        tipo=TipoServicio.CLINICO,
        ciudad="Cali",
        programado_para=ahora() - timedelta(hours=1),
        profesional_id=medica.id,
        estado=EstadoServicio.EN_ATENCION,
    )
    db.add(servicio)
    await db.flush()
    return servicio


async def _completado_con_encuesta(db) -> Encuesta:
    servicio = await _atendido(db)
    await db.run_sync(servicios.cambiar_estado, servicio, EstadoServicio.COMPLETADO)
    (encuesta,) = await db.run_sync(service.programar, servicio.id)
    return encuesta


async def _enviada(db) -> Encuesta:
    _plantillas(db)
    encuesta = await _completado_con_encuesta(db)
    await db.run_sync(service.enviar_pendientes, ahora() + timedelta(hours=3))
    assert encuesta.estado == "enviada"
    return encuesta


# --- 6.20 Programacion y envio ------------------------------------------------------


@pytest.mark.obligacion("6.20-01", "6.20-06", "7-08")
async def test_completar_el_servicio_programa_la_encuesta(db, tareas):
    servicio = await _atendido(db)
    await db.run_sync(servicios.cambiar_estado, servicio, EstadoServicio.COMPLETADO)
    assert await tareas.de("encuestas.enviar_encuesta") == [(str(servicio.id),)]

    (encuesta,) = await db.run_sync(service.programar, servicio.id)
    assert encuesta.tipo == "satisfaccion" and encuesta.estado == "pendiente"
    assert encuesta.responsable_id == servicio.profesional_id
    demora = encuesta.programada_para - ahora()
    assert timedelta(hours=1, minutes=55) < demora <= timedelta(hours=2)
    # Repetible: no duplica.
    assert await db.run_sync(service.programar, servicio.id) == []


async def test_seguimiento_segun_el_tipo_de_atencion(db):
    db.add(
        ConfiguracionEncuesta(
            tipo_servicio_codigo="control_post", demora_horas=1, seguimiento_dias=3
        )
    )
    servicio = await _atendido(db)
    await db.run_sync(servicios.cambiar_estado, servicio, EstadoServicio.COMPLETADO)
    encuestas = await db.run_sync(service.programar, servicio.id)
    tipos = {e.tipo: e.programada_para - ahora() for e in encuestas}
    assert set(tipos) == {"satisfaccion", "seguimiento"}
    assert tipos["seguimiento"] > timedelta(days=2, hours=23)


async def test_envio_solo_cuando_llega_la_hora(db):
    _plantillas(db)
    encuesta = await _completado_con_encuesta(db)
    assert (await db.run_sync(service.enviar_pendientes, ahora()))["enviadas"] == 0
    resumen = await db.run_sync(service.enviar_pendientes, ahora() + timedelta(hours=3))
    assert resumen["enviadas"] == 1 and encuesta.estado == "enviada"
    mensaje = await db.scalar(select(Mensaje).where(Mensaje.plantilla == "encuesta_satisfaccion"))
    assert encuesta.token in mensaje.contenido


async def test_la_encuesta_que_no_sale_se_reintenta_y_no_cuenta_como_enviada(
    db, tareas, en_worker, monkeypatch
):
    """IB-40 (unidad 8d-3, parte 4, decidido con el usuario el 2026-12-18): la encuesta quedaba
    «enviada» aunque el mensaje no saliera, y contaba en la tasa de respuesta. Ahora vuelve a
    quedar pendiente, para el dia siguiente y no para la pasada de los 15 minutos, y deja de
    contar. Al tercer envio que no sale queda «no enviada»."""
    monkeypatch.setattr(settings, "WHATSAPP_API_KEY_ATENCION", "")
    monkeypatch.setattr(settings, "WHATSAPP_API_KEY_COMERCIAL", "")
    _plantillas(db)
    encuesta = await _completado_con_encuesta(db)
    momento = ahora() + timedelta(hours=3)
    for intento in range(1, comunicaciones.TOPE_AVISOS + 1):
        assert (await db.run_sync(service.enviar_pendientes, momento))["enviadas"] == 1
        assert encuesta.estado == "enviada" and encuesta.mensaje_id is not None
        mensaje_id = encuesta.mensaje_id
        assert await db.run_sync(comunicaciones.procesar_envio, mensaje_id) == "sin_configurar"
        assert (await tareas.de(tarea.TAREA_ENVIO_NO_SALIO))[-1] == (str(mensaje_id),)
        await en_worker(tarea.envio_no_salio, str(mensaje_id))
        assert encuesta.enviada_en is None and encuesta.envios_sin_salir == intento
        if intento < comunicaciones.TOPE_AVISOS:
            assert encuesta.estado == "pendiente"
            assert encuesta.programada_para >= ahora() + timedelta(hours=23)
            assert (await db.run_sync(service.enviar_pendientes, momento))["enviadas"] == 0
            momento = encuesta.programada_para
    assert encuesta.estado == "no_enviada"
    resumen = await db.run_sync(service.resumen, hoy(), hoy() + timedelta(days=5))
    assert resumen["enviadas"] == 0
    # Un anuncio repetido no cambia nada.
    await en_worker(tarea.envio_no_salio, str(mensaje_id))
    assert (encuesta.estado, encuesta.envios_sin_salir) == ("no_enviada", 3)


async def test_sin_plantilla_queda_pendiente(db):
    encuesta = await _completado_con_encuesta(db)
    resumen = await db.run_sync(service.enviar_pendientes, ahora() + timedelta(hours=3))
    assert resumen["fallidas"] == 1 and encuesta.estado == "pendiente"


# --- 6.20 Respuesta y alerta --------------------------------------------------------


@pytest.mark.obligacion("6.20-03", "9-02", "I-28")
async def test_respuesta_por_enlace(client: AsyncClient, db):
    encuesta = await _enviada(db)
    token = encuesta.token
    await db.commit()
    contexto = await client.get(f"/api/v1/encuestas/respuesta/{token}")
    assert contexto.status_code == 200 and contexto.json()["atencion"] == "Control post atención"
    assert "telefono" not in contexto.text

    ok = await client.post(f"/api/v1/encuestas/respuesta/{token}", json={"puntaje": 5})
    assert ok.status_code == 200
    otra = await client.post(f"/api/v1/encuestas/respuesta/{token}", json={"puntaje": 1})
    assert otra.status_code == 422
    assert (await client.get("/api/v1/encuestas/respuesta/no-existe")).status_code == 404
    assert await db.scalar(select(Tarea).where(Tarea.origen == "encuesta")) is None


async def test_encuesta_aun_no_enviada_no_se_responde(client: AsyncClient, db):
    encuesta = await _completado_con_encuesta(db)
    token = encuesta.token
    await db.commit()
    assert (await client.get(f"/api/v1/encuestas/respuesta/{token}")).status_code == 404


@pytest.mark.obligacion("6.20-14")
async def test_calificacion_baja_crea_tarea_con_contexto(client: AsyncClient, db):
    encuesta = await _enviada(db)
    token = encuesta.token
    await db.commit()
    await client.post(
        f"/api/v1/encuestas/respuesta/{token}",
        json={"puntaje": 2, "comentario": "Llegaron tarde"},
    )
    tarea = await db.scalar(select(Tarea).where(Tarea.origen == "encuesta"))
    assert (tarea.area, tarea.prioridad) == ("servicio_cliente", "alta")
    assert "Llegaron tarde" in tarea.descripcion and "vet2233" in tarea.descripcion
    assert tarea.vence_el == hoy()


async def _seguimiento_enviado(db) -> Encuesta:
    _plantillas(db)
    db.add(ConfiguracionEncuesta(tipo_servicio_codigo="control_post", seguimiento_dias=3))
    servicio = await _atendido(db)
    await db.run_sync(servicios.cambiar_estado, servicio, EstadoServicio.COMPLETADO)
    encuestas = await db.run_sync(service.programar, servicio.id)
    await db.run_sync(service.enviar_pendientes, ahora() + timedelta(days=4))
    (seguimiento,) = [e for e in encuestas if e.tipo == "seguimiento"]
    assert seguimiento.estado == "enviada"
    return seguimiento


@pytest.mark.obligacion("6.21-03", "6.21-06")
async def test_el_seguimiento_pregunta_como_sigue_y_una_duda_deja_tarea(client: AsyncClient, db):
    """6.21: el seguimiento no se califica del 1 al 5; dice como sigue la mascota, y una duda o
    una novedad avisan al equipo. El puntaje queda solo para la satisfaccion."""
    encuesta = await _seguimiento_enviado(db)
    token = encuesta.token
    await db.commit()
    contexto = (await client.get(f"/api/v1/encuestas/respuesta/{token}")).json()
    assert contexto["tipo"] == "seguimiento" and contexto["respondida"] is False

    url = f"/api/v1/encuestas/respuesta/{token}"
    assert (await client.post(url, json={"puntaje": 2})).status_code == 422
    assert (await client.post(url, json={"como_sigue": "regular"})).status_code == 422
    ok = await client.post(url, json={"como_sigue": "duda", "comentario": "¿Le sigo dando?"})
    assert ok.status_code == 200 and ok.json()["te_contactamos"] is True
    tarea = await db.scalar(select(Tarea).where(Tarea.origen == "encuesta"))
    assert tarea.titulo == "Duda tras la atención: contactar a la familia"
    assert (tarea.area, tarea.prioridad, tarea.vence_el) == ("servicio_cliente", "media", hoy())
    assert "tiene una duda" in tarea.descripcion and "¿Le sigo dando?" in tarea.descripcion
    assert "Control post atención" in tarea.descripcion


@pytest.mark.obligacion("6.21-04", "6.21-05", "6.21-07")
async def test_el_seguimiento_que_va_bien_no_deja_tarea_y_una_novedad_si(db):
    bien = await _seguimiento_enviado(db)
    await db.run_sync(service.responder, bien, None, None, "enlace", "bien")
    assert (bien.estado, bien.puntaje, bien.como_sigue, bien.tarea_id) == (
        "respondida",
        None,
        "bien",
        None,
    )
    servicio_novedad = await _atendido(db, telefono="+573009998877")
    await db.run_sync(servicios.cambiar_estado, servicio_novedad, EstadoServicio.COMPLETADO)
    encuestas = await db.run_sync(service.programar, servicio_novedad.id)
    await db.run_sync(service.enviar_pendientes, ahora() + timedelta(days=4))
    (novedad,) = [e for e in encuestas if e.tipo == "seguimiento"]
    await db.run_sync(service.responder, novedad, None, "Sigue sin comer", "enlace", "novedad")
    tarea = await db.get(Tarea, novedad.tarea_id)
    assert (tarea.titulo, tarea.prioridad) == (
        "Novedad tras la atención: contactar a la familia",
        "alta",
    )


async def test_la_satisfaccion_no_acepta_como_sigue_y_dice_si_te_contactamos(
    client: AsyncClient, db
):
    encuesta = await _enviada(db)
    token = encuesta.token
    await db.commit()
    url = f"/api/v1/encuestas/respuesta/{token}"
    assert (await client.post(url, json={"como_sigue": "bien"})).status_code == 422
    assert (await client.post(url, json={})).status_code == 422
    ok = await client.post(url, json={"puntaje": 2})
    assert ok.json() == {"detail": "Gracias por tu respuesta", "te_contactamos": True}
    tarea = await db.scalar(select(Tarea).where(Tarea.origen == "encuesta"))
    assert tarea.titulo == "Calificación baja (2/5): contactar a la familia"
    assert "Calificó la atención con 2 de 5." in tarea.descripcion


@pytest.mark.obligacion("6.21-04")
async def test_un_numero_por_whatsapp_no_responde_el_seguimiento(db):
    """El numero contesta la satisfaccion enviada (aunque el seguimiento sea mas reciente)."""
    seguimiento = await _seguimiento_enviado(db)
    respondida = await db.run_sync(service.respuesta_whatsapp, "+573001112233", "2")
    assert (respondida.tipo, respondida.puntaje) == ("satisfaccion", 2)
    assert seguimiento.estado == "enviada"


@pytest.mark.obligacion("6.20-03")
async def test_respuesta_por_whatsapp(db):
    encuesta = await _enviada(db)
    evento = {
        "entry": [
            {
                "changes": [
                    {
                        "value": {
                            "messages": [
                                {
                                    "from": "573001112233",
                                    "id": "wamid.encuesta",
                                    "type": "text",
                                    "text": {"body": " 1 "},
                                }
                            ]
                        }
                    }
                ]
            }
        ]
    }
    await db.run_sync(comunicaciones.procesar_evento_whatsapp, evento)
    assert (encuesta.estado, encuesta.puntaje, encuesta.canal_respuesta) == (
        "respondida",
        1,
        "whatsapp",
    )
    assert encuesta.tarea_id is not None


async def test_texto_que_no_es_calificacion_se_ignora(db):
    encuesta = await _enviada(db)
    respuesta = await db.run_sync(service.respuesta_whatsapp, "+573001112233", "hola, gracias")
    assert respuesta is None and encuesta.estado == "enviada"


@pytest.mark.obligacion("6.20-03", "6.20-11", "8-17")
async def test_resumen_por_responsable(client: AsyncClient, db, headers):
    primera = await _enviada(db)
    await db.run_sync(service.responder, primera, 5, None, "enlace")
    datos = await db.run_sync(service.resumen, hoy() - timedelta(days=1), hoy() + timedelta(days=1))
    assert datos["respondidas"] == 1 and datos["promedio"] == 5.0
    assert datos["por_responsable"][0]["responsable"] == "vet2233"
    resp = await client.get(
        "/api/v1/encuestas/resumen",
        params={"desde": str(hoy() - timedelta(days=1)), "hasta": str(hoy() + timedelta(days=1))},
        headers=headers,
    )
    assert resp.status_code == 200


# --- Listado y configuracion por API ----------------------------------------------------------


async def _respondida(db, telefono: str, puntaje: int) -> Encuesta:
    servicio = await _atendido(db, telefono=telefono)
    await db.run_sync(servicios.cambiar_estado, servicio, EstadoServicio.COMPLETADO)
    (encuesta,) = await db.run_sync(service.programar, servicio.id)
    encuesta.estado, encuesta.enviada_en = "enviada", ahora()
    await db.flush()
    encuesta.estado, encuesta.puntaje, encuesta.respondida_en = "respondida", puntaje, ahora()
    await db.flush()
    return encuesta


@pytest.mark.obligacion("6.20-09")
async def test_listado_de_encuestas_combina_filtros(client: AsyncClient, db, headers):
    baja = await _respondida(db, "+573001110001", puntaje=2)
    alta = await _respondida(db, "+573001110002", puntaje=5)
    pendiente = await _completado_con_encuesta(db)
    await db.commit()

    async def ids(**filtros) -> set[str]:
        resp = await client.get("/api/v1/encuestas", params=filtros, headers=headers)
        return {e["id"] for e in resp.json()["items"]}

    assert await ids() == {str(baja.id), str(alta.id), str(pendiente.id)}
    assert await ids(estado="respondida") == {str(baja.id), str(alta.id)}
    assert await ids(estado="respondida", puntaje_max=3) == {str(baja.id)}
    assert await ids(responsable_id=str(alta.responsable_id)) == {str(alta.id)}
    assert await ids(tipo="seguimiento") == set()
    assert await ids(tipo="satisfaccion", estado="pendiente") == {str(pendiente.id)}


@pytest.mark.obligacion("6.20-01", "6.21-02")
async def test_configuracion_general_y_por_tipo_se_reemplaza(client: AsyncClient, headers):
    url = "/api/v1/encuestas/configuracion"
    assert (await client.get(url, headers=headers)).json() == []

    general = (
        await client.put(url, json={"demora_horas": 4, "umbral_alerta": 2}, headers=headers)
    ).json()
    assert (general["tipo_servicio_codigo"], general["demora_horas"], general["umbral_alerta"]) == (
        None,
        4,
        2,
    )
    otra_vez = (await client.put(url, json={"demora_horas": 6}, headers=headers)).json()
    assert (otra_vez["id"], otra_vez["demora_horas"], otra_vez["umbral_alerta"]) == (
        general["id"],
        6,
        3,
    ), "la general se reemplaza entera, no se acumula"
    control = (
        await client.put(
            url,
            json={"tipo_servicio_codigo": "control_post", "seguimiento_dias": 7},
            headers=headers,
        )
    ).json()
    assert control["id"] != general["id"]
    assert {c["tipo_servicio_codigo"] for c in (await client.get(url, headers=headers)).json()} == {
        None,
        "control_post",
    }

    assert (await client.put(url, json={"umbral_alerta": 6}, headers=headers)).status_code == 422
    assert (await client.put(url, json={"seguimiento_dias": 0}, headers=headers)).status_code == 422


async def test_solo_la_administracion_configura_las_encuestas(client: AsyncClient, db):
    from tests.conftest import login

    # Atencion al cliente lee las respuestas (6.20, 6.21) pero no configura cuando salen.
    await crear_usuario(db, "mostrador@timu.co", Rol.ATENCION_CLIENTE)
    comercial = await login(client, "mostrador@timu.co")
    assert (await client.get("/api/v1/encuestas", headers=comercial)).status_code == 200
    assert (
        await client.get("/api/v1/encuestas/configuracion", headers=comercial)
    ).status_code == 403
    assert (
        await client.put("/api/v1/encuestas/configuracion", json={}, headers=comercial)
    ).status_code == 403
