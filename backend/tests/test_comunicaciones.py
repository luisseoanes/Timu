"""6.19 Mensajeria por WhatsApp."""

import json
from datetime import timedelta
from pathlib import Path
from uuid import UUID

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select, text

from app.core import plantillas
from app.core.config import settings
from app.core.enums import LineaWhatsApp
from app.core.errores import ReglaNegocio
from app.core.outbox import EventoSaliente
from app.core.tiempo import ahora, hoy
from app.integrations import whatsapp
from app.integrations.whatsapp import ErrorWhatsApp
from app.modules.archivos.models import Archivo
from app.modules.comunicaciones import service
from app.modules.comunicaciones.models import ConversacionWhatsApp, Mensaje, PlantillaWhatsApp
from tests import fabricas
from tests.conftest import login

TEL = "+573001112233"


class WhatsAppFalso:
    def __init__(self, fallos: list[ErrorWhatsApp] | None = None) -> None:
        self.fallos = list(fallos or [])
        self.enviados: list[tuple] = []

    def enviar_plantilla(self, telefono, plantilla, parametros=None, idioma="es"):
        if self.fallos:
            raise self.fallos.pop(0)
        self.enviados.append(("plantilla", telefono, plantilla, parametros))
        return f"wamid.{len(self.enviados)}"

    def enviar_texto(self, telefono, texto):
        if self.fallos:
            raise self.fallos.pop(0)
        self.enviados.append(("texto", telefono, texto))
        return f"wamid.{len(self.enviados)}"


async def _plantilla_aprobada(client: AsyncClient, headers, nombre="recordatorio_pago") -> dict:
    creada = await client.post(
        "/api/v1/comunicaciones/plantillas",
        json={
            "nombre": nombre,
            "cuerpo": "Hola {{1}}, tu cuota de {{2}} vence pronto.",
            "variables": ["nombre", "valor"],
        },
        headers=headers,
    )
    assert creada.status_code == 201, creada.text
    aprobada = await client.patch(
        f"/api/v1/comunicaciones/plantillas/{creada.json()['id']}/estado",
        json={"estado_aprobacion": "aprobada", "activa": True},
        headers=headers,
    )
    return aprobada.json()


async def _enviar(client, headers, **extra):
    return await client.post(
        "/api/v1/comunicaciones/mensajes/plantilla",
        json={
            "telefono": "300 111 2233",
            "plantilla": "recordatorio_pago",
            "variables": ["Ana", "$45.000"],
            **extra,
        },
        headers=headers,
    )


# --- 6.19 Plantillas ---------------------------------------------------------------------


@pytest.mark.obligacion("6.19-07")
async def test_version_nueva_vuelve_a_borrador(client: AsyncClient, headers):
    v1 = await _plantilla_aprobada(client, headers)
    v2 = await client.post(
        "/api/v1/comunicaciones/plantillas",
        json={
            "nombre": "recordatorio_pago",
            "cuerpo": "Hola {{1}}, recuerda tu pago de {{2}}.",
            "variables": ["nombre", "valor"],
        },
        headers=headers,
    )
    assert v2.json()["version"] == 2
    assert v2.json()["estado_aprobacion"] == "borrador"
    # Mientras la v2 no se apruebe, se sigue enviando la v1.
    resp = await _enviar(client, headers)
    assert resp.json()["contenido"] == "Hola Ana, tu cuota de $45.000 vence pronto."
    assert v1["activa"] is True


async def test_activar_una_version_desactiva_las_demas(client: AsyncClient, db, headers):
    await _plantilla_aprobada(client, headers)
    v2 = await _plantilla_aprobada(client, headers)
    assert v2["version"] == 2
    todas = (await client.get("/api/v1/comunicaciones/plantillas", headers=headers)).json()
    assert [(p["version"], p["activa"]) for p in todas] == [(2, True), (1, False)]


@pytest.mark.obligacion("6.19-07")
async def test_aprobar_el_texto_nuevo_lo_pone_en_uso(client: AsyncClient, headers):
    """6.19 Al marcar como aprobada la version mas reciente, pasa a enviarse sola y se retira la
    anterior (decidido con el usuario el 2026-11-20); aprobar una version vieja no la activa."""
    await _plantilla_aprobada(client, headers)
    v2 = await client.post(
        "/api/v1/comunicaciones/plantillas",
        json={
            "nombre": "recordatorio_pago",
            "cuerpo": "Hola {{1}}, recuerda tu pago de {{2}}.",
            "variables": ["nombre", "valor"],
        },
        headers=headers,
    )
    aprobada = await client.patch(
        f"/api/v1/comunicaciones/plantillas/{v2.json()['id']}/estado",
        json={"estado_aprobacion": "aprobada"},
        headers=headers,
    )
    assert aprobada.json()["activa"] is True
    resp = await _enviar(client, headers)
    assert resp.json()["contenido"] == "Hola Ana, recuerda tu pago de $45.000."

    todas = (await client.get("/api/v1/comunicaciones/plantillas", headers=headers)).json()
    v1 = next(p for p in todas if p["version"] == 1)
    assert v1["activa"] is False
    # La v1, pausada y vuelta a aprobar, no le quita el puesto a la v2.
    for estado in ("pausada", "aprobada"):
        await client.patch(
            f"/api/v1/comunicaciones/plantillas/{v1['id']}/estado",
            json={"estado_aprobacion": estado},
            headers=headers,
        )
    todas = (await client.get("/api/v1/comunicaciones/plantillas", headers=headers)).json()
    assert [(p["version"], p["activa"]) for p in todas] == [(2, True), (1, False)]


@pytest.mark.obligacion("6.19-07")
@pytest.mark.obligacion("C-05", parte="las plantillas aprobadas")
async def test_no_se_activa_sin_aprobacion(client: AsyncClient, headers):
    creada = await client.post(
        "/api/v1/comunicaciones/plantillas",
        json={"nombre": "x", "cuerpo": "Hola", "variables": []},
        headers=headers,
    )
    resp = await client.patch(
        f"/api/v1/comunicaciones/plantillas/{creada.json()['id']}/estado",
        json={"estado_aprobacion": "enviada", "activa": True},
        headers=headers,
    )
    assert resp.status_code == 422


class MetaFalso:
    """Sustituye al cliente de 360dialog en lo que toca a las plantillas."""

    configurado = True

    def __init__(self, remotas: list[dict] | None = None) -> None:
        self.creadas: list[tuple] = []
        self.editadas: list[tuple] = []
        self.remotas = remotas or []

    def crear_plantilla(self, nombre, idioma, categoria, componentes) -> str:
        self.creadas.append((nombre, idioma, categoria, componentes))
        return "meta-1"

    def editar_plantilla(self, id_meta, componentes) -> None:
        self.editadas.append((id_meta, componentes))

    def listar_plantillas(self) -> list[dict]:
        return self.remotas


async def _borrador(client, headers, ejemplos=("Ana Ruiz", "$45.000")) -> dict:
    creada = await client.post(
        "/api/v1/comunicaciones/plantillas",
        json={
            "nombre": "recordatorio_pago",
            "cuerpo": "Hola {{1}}, tu cuota de {{2}} vence pronto.",
            "variables": ["titular", "valor"],
            "ejemplos": list(ejemplos),
        },
        headers=headers,
    )
    assert creada.status_code == 201, creada.text
    return creada.json()


@pytest.mark.obligacion("6.19-07")
@pytest.mark.obligacion("I-11", parte="el registro por la API de 360dialog")
async def test_enviar_a_meta_crea_la_primera_version_y_edita_las_siguientes(
    client: AsyncClient, db, headers, monkeypatch
):
    """Meta guarda un texto por nombre e idioma: la primera version se crea y cada version nueva
    edita esa misma plantilla, que vuelve a revision."""
    meta = MetaFalso()
    monkeypatch.setattr(service, "WhatsAppClient", lambda *_: meta)
    v1 = await _borrador(client, headers)
    enviada = await client.post(
        f"/api/v1/comunicaciones/plantillas/{v1['id']}/meta", headers=headers
    )
    assert enviada.status_code == 200, enviada.text
    assert enviada.json()["estado_aprobacion"] == "enviada"
    assert meta.creadas == [
        (
            "recordatorio_pago",
            "es",
            "UTILITY",
            [
                {
                    "type": "BODY",
                    "text": "Hola {{1}}, tu cuota de {{2}} vence pronto.",
                    "example": {"body_text": [["Ana Ruiz", "$45.000"]]},
                }
            ],
        )
    ]
    v2 = await _borrador(client, headers)
    await client.post(f"/api/v1/comunicaciones/plantillas/{v2['id']}/meta", headers=headers)
    assert [e[0] for e in meta.editadas] == ["meta-1"]
    # Una ya enviada no se vuelve a enviar.
    otra_vez = await client.post(
        f"/api/v1/comunicaciones/plantillas/{v2['id']}/meta", headers=headers
    )
    assert otra_vez.status_code == 422


def _con_botones(monkeypatch) -> None:
    """Una plantilla declarada con dos botones, solo para esta prueba."""
    declarada = plantillas.PlantillaDeclarada(
        "con_botones", "Con botones", ["la prueba"], ("Confirmo", "No puedo ese día")
    )
    monkeypatch.setitem(plantillas._DECLARADAS, "con_botones", declarada)


@pytest.mark.obligacion("6.19-07")
async def test_una_plantilla_con_botones_se_registra_con_ellos(
    client: AsyncClient, headers, monkeypatch
):
    """Unidad 9c: los botones los declara el codigo que los atiende, no quien escribe el texto."""
    _con_botones(monkeypatch)
    meta = MetaFalso()
    monkeypatch.setattr(service, "WhatsAppClient", lambda *_: meta)
    datos = {
        "nombre": "con_botones",
        "categoria": "utility",
        "cuerpo": "Hola {{1}}, confirma tu cita.",
        "variables": ["titular"],
        "ejemplos": ["Ana Ruiz"],
    }
    creada = await client.post("/api/v1/comunicaciones/plantillas", json=datos, headers=headers)
    assert creada.status_code == 201, creada.text
    assert creada.json()["botones"] == ["Confirmo", "No puedo ese día"]
    enviada = await client.post(
        f"/api/v1/comunicaciones/plantillas/{creada.json()['id']}/meta", headers=headers
    )
    assert enviada.status_code == 200, enviada.text
    [(_, _, _, componentes)] = meta.creadas
    assert componentes[1] == {
        "type": "BUTTONS",
        "buttons": [
            {"type": "QUICK_REPLY", "text": "Confirmo"},
            {"type": "QUICK_REPLY", "text": "No puedo ese día"},
        ],
    }


def test_un_boton_cabe_en_lo_que_admite_meta():
    with pytest.raises(ValueError, match="25 caracteres"):
        plantillas.declarar_plantilla("prueba_boton", "Prueba", "prueba", botones=("x" * 26,))


@pytest.mark.parametrize(
    ("de", "original", "llega"),
    [
        ("573001112233", "wamid.plantilla", True),
        ("573009998877", "wamid.plantilla", False),  # el mensaje era de otro numero
        ("573001112233", "wamid.desconocido", False),
    ],
)
async def test_el_boton_llega_con_el_mensaje_al_que_responde(db, monkeypatch, de, original, llega):
    """Meta dice en `context.id` que mensaje se toco: no hay que interpretar el texto."""
    tocados: list[tuple[str, str, str]] = []

    def atender(_, mensaje: Mensaje, boton: str, linea: str) -> bool:
        tocados.append((mensaje.plantilla, boton, linea))
        return True

    monkeypatch.setattr(service, "_al_tocar_boton", atender)
    contestados: list[str] = []
    monkeypatch.setattr(service, "_respondedores", (lambda *a: contestados.append(a[2]) or True,))
    db.add(
        Mensaje(
            canal="whatsapp",
            linea="atencion",
            destino="+573001112233",
            plantilla="con_botones",
            contenido="Confirma",
            estado="enviado",
            id_externo="wamid.plantilla",
        )
    )
    await db.flush()
    evento = _evento(
        messages=[
            {
                "from": de,
                "id": "wamid.r",
                "type": "button",
                "button": {"payload": "Confirmo", "text": "Confirmo"},
                "context": {"id": original},
            }
        ]
    )
    await db.run_sync(service.procesar_evento_whatsapp, evento, "atencion")
    assert tocados == ([("con_botones", "Confirmo", "atencion")] if llega else [])
    # Atendido, no pasa a la encuesta ni al bot; sin atender, sigue su camino de siempre.
    assert contestados == ([] if llega else ["Confirmo"])


async def test_la_plantilla_de_autenticacion_se_registra_con_el_formato_de_meta(
    client: AsyncClient, headers, monkeypatch
):
    """Unidad 8d-3 (IB-30): Meta da a la autenticacion un texto fijo, sin cuerpo propio ni
    ejemplos, con la recomendacion de seguridad, los minutos que vale el codigo y el boton de
    copiarlo."""
    meta = MetaFalso()
    monkeypatch.setattr(service, "WhatsAppClient", lambda *_: meta)
    creada = await client.post(
        "/api/v1/comunicaciones/plantillas",
        json={
            "nombre": "codigo_ingreso",
            "categoria": "authentication",
            "cuerpo": "Tu código de verificación es *{{1}}*. Por tu seguridad, no lo compartas.",
            "variables": ["codigo"],
        },
        headers=headers,
    )
    assert creada.status_code == 201, creada.text
    enviada = await client.post(
        f"/api/v1/comunicaciones/plantillas/{creada.json()['id']}/meta", headers=headers
    )
    assert enviada.status_code == 200, enviada.text
    assert meta.creadas == [
        (
            "codigo_ingreso",
            "es",
            "AUTHENTICATION",
            [
                {"type": "BODY", "add_security_recommendation": True},
                {"type": "FOOTER", "code_expiration_minutes": settings.TOKEN_CODIGO_MINUTOS},
                {
                    "type": "BUTTONS",
                    "buttons": [{"type": "OTP", "otp_type": "COPY_CODE", "text": "Copiar código"}],
                },
            ],
        )
    ]


async def test_sin_el_ejemplo_de_cada_variable_no_se_envia_a_meta(
    client: AsyncClient, headers, monkeypatch
):
    """Meta pide un ejemplo por variable para revisar el texto."""
    monkeypatch.setattr(service, "WhatsAppClient", lambda *_: MetaFalso())
    borrador = await _borrador(client, headers, ejemplos=())
    resp = await client.post(
        f"/api/v1/comunicaciones/plantillas/{borrador['id']}/meta", headers=headers
    )
    assert resp.status_code == 422 and "ejemplo" in resp.json()["detail"]


@pytest.mark.obligacion("6.19-07")
async def test_sincronizar_trae_de_meta_la_aprobacion_el_rechazo_y_la_pausa(
    client: AsyncClient, db, headers, monkeypatch
):
    """Lo que Meta decide llega solo: aprobada pasa a enviarse, rechazada guarda el motivo, y una
    pausada por su calidad deja de enviarse (antes la plataforma no se enteraba)."""
    meta = MetaFalso()
    monkeypatch.setattr(service, "WhatsAppClient", lambda *_: meta)
    v1 = await _borrador(client, headers)
    await client.post(f"/api/v1/comunicaciones/plantillas/{v1['id']}/meta", headers=headers)

    def remota(status: str, **extra) -> list[dict]:
        return [
            {
                "name": "recordatorio_pago",
                "language": "es",
                "id": "meta-1",
                "status": status,
                **extra,
            }
        ]

    async def estado() -> tuple[str, bool, str | None]:
        todas = (await client.get("/api/v1/comunicaciones/plantillas", headers=headers)).json()
        p = todas[0]
        return p["estado_aprobacion"], p["activa"], p["motivo_rechazo"]

    meta.remotas = remota("PENDING")
    await client.post("/api/v1/comunicaciones/plantillas/sincronizar", headers=headers)
    assert await estado() == ("enviada", False, None)
    meta.remotas = remota("APPROVED")
    sincronizadas = await client.post(
        "/api/v1/comunicaciones/plantillas/sincronizar", headers=headers
    )
    assert sincronizadas.json() == {"actualizadas": 1}
    assert await estado() == ("aprobada", True, None)
    meta.remotas = remota("PAUSED")
    await client.post("/api/v1/comunicaciones/plantillas/sincronizar", headers=headers)
    assert await estado() == ("pausada", False, None)

    # Una version nueva enviada y rechazada guarda el motivo; un borrador posterior no se toca.
    v2 = await _borrador(client, headers)
    await client.post(f"/api/v1/comunicaciones/plantillas/{v2['id']}/meta", headers=headers)
    await _borrador(client, headers)
    meta.remotas = remota("REJECTED", rejected_reason="INVALID_FORMAT")
    await client.post("/api/v1/comunicaciones/plantillas/sincronizar", headers=headers)
    todas = (await client.get("/api/v1/comunicaciones/plantillas", headers=headers)).json()
    assert [(p["version"], p["estado_aprobacion"], p["motivo_rechazo"]) for p in todas] == [
        (3, "borrador", None),
        (2, "rechazada", "INVALID_FORMAT"),
        (1, "pausada", None),
    ]


@pytest.mark.obligacion("6.19-07")
async def test_con_whatsapp_conectado_la_aprobacion_la_trae_meta(
    client: AsyncClient, headers, monkeypatch
):
    monkeypatch.setattr(settings, "WHATSAPP_API_KEY_ATENCION", "clave-360")
    monkeypatch.setattr(service, "WhatsAppClient", lambda *_: MetaFalso())
    borrador = await _borrador(client, headers)
    resp = await client.patch(
        f"/api/v1/comunicaciones/plantillas/{borrador['id']}/estado",
        json={"estado_aprobacion": "aprobada"},
        headers=headers,
    )
    assert resp.status_code == 422 and "Meta" in resp.json()["detail"]
    conexion = await client.get("/api/v1/comunicaciones/whatsapp", headers=headers)
    sin_problemas = {"sin_saldo_desde": None, "sin_enviar": 0}
    assert conexion.json() == {
        "conectado": True,
        "pruebas": False,
        "linea_de_avisos": "atencion",
        "lineas": [
            {"linea": "atencion", "conectado": True, **sin_problemas},
            {"linea": "comercial", "conectado": False, **sin_problemas},
        ],
    }


async def test_variables_deben_coincidir_con_el_cuerpo(client: AsyncClient, headers):
    resp = await client.post(
        "/api/v1/comunicaciones/plantillas",
        json={"nombre": "x", "cuerpo": "Hola {{1}} {{3}}", "variables": ["a", "b"]},
        headers=headers,
    )
    assert resp.status_code == 422


async def test_envio_con_plantilla_no_aprobada(client: AsyncClient, headers):
    resp = await _enviar(client, headers)
    assert resp.status_code == 422
    assert "no esta aprobada" in resp.json()["detail"]


async def test_envio_con_variables_incompletas(client: AsyncClient, headers):
    await _plantilla_aprobada(client, headers)
    resp = await _enviar(client, headers, variables=["Ana"])
    assert resp.status_code == 422


# --- 6.19 Cola y reintentos --------------------------------------------------------------


async def test_envio_se_encola_despues_del_commit(client: AsyncClient, headers, tareas):
    await _plantilla_aprobada(client, headers)
    resp = await _enviar(client, headers)
    assert resp.status_code == 202
    assert resp.json()["estado"] == "encolado"
    assert resp.json()["destino"] == TEL
    assert await tareas.de(service.TAREA_ENVIO) == [(resp.json()["id"],)]


async def test_un_texto_libre_sale_sin_esperar_al_barrido(client: AsyncClient, db, headers, tareas):
    """El texto se creaba sin estado (el valor por defecto llega al guardarlo) y `_encolar` no
    publicaba su envio: salia a los 45 minutos, con `reencolar_pendientes`. Visto en el entorno
    de pruebas de 360dialog el 2026-12-04."""
    await db.run_sync(
        service.procesar_evento_whatsapp,
        _evento(messages=[{"from": "573001112233", "id": "w1", "text": {"body": "hola"}}]),
    )
    await db.commit()
    tareas.enviadas.clear()  # la respuesta del bot a ese "hola" la mira la prueba siguiente
    resp = await client.post(
        "/api/v1/comunicaciones/mensajes/texto",
        json={"telefono": TEL, "texto": "Ya vamos en camino"},
        headers=headers,
    )
    assert resp.status_code == 202, resp.text
    assert (resp.json()["id"],) in await tareas.de(service.TAREA_ENVIO)


@pytest.mark.obligacion("6.11-01")
async def test_la_respuesta_del_bot_sale_sin_esperar_al_barrido(db, tareas):
    evento = _evento(
        messages=[
            {"from": "573001112233", "id": "wamid.b", "type": "text", "text": {"body": "Hola"}}
        ]
    )
    await db.run_sync(service.procesar_evento_whatsapp, evento)
    respuestas = (await db.scalars(select(Mensaje).where(Mensaje.direccion == "saliente"))).all()
    assert respuestas, "el bot no respondio"
    assert await tareas.de(service.TAREA_ENVIO) == [(str(m.id),) for m in respuestas]


async def test_procesar_envio_exitoso(client: AsyncClient, db, headers):
    await _plantilla_aprobada(client, headers)
    mensaje_id = UUID((await _enviar(client, headers)).json()["id"])
    wa = WhatsAppFalso()
    assert await db.run_sync(service.procesar_envio, mensaje_id, wa) == "enviado"
    assert wa.enviados == [("plantilla", "573001112233", "recordatorio_pago", ["Ana", "$45.000"])]
    mensaje = await db.get(Mensaje, mensaje_id)
    assert mensaje.id_externo == "wamid.1"
    assert mensaje.intentos == 1
    # Una segunda ejecucion (tarea duplicada) no reenvia.
    assert await db.run_sync(service.procesar_envio, mensaje_id, wa) == "enviado"
    assert len(wa.enviados) == 1


async def test_fallo_temporal_reintenta_y_luego_falla(client: AsyncClient, db, headers):
    await _plantilla_aprobada(client, headers)
    mensaje_id = UUID((await _enviar(client, headers)).json()["id"])
    wa = WhatsAppFalso([ErrorWhatsApp("503", temporal=True)] * service.MAX_INTENTOS)
    for _ in range(service.MAX_INTENTOS - 1):
        assert await db.run_sync(service.procesar_envio, mensaje_id, wa) == "reintentar"
    assert await db.run_sync(service.procesar_envio, mensaje_id, wa) == "fallido"
    mensaje = await db.get(Mensaje, mensaje_id)
    assert (mensaje.intentos, mensaje.error) == (service.MAX_INTENTOS, "503")


async def test_fallo_permanente_no_reintenta(client: AsyncClient, db, headers):
    await _plantilla_aprobada(client, headers)
    mensaje_id = UUID((await _enviar(client, headers)).json()["id"])
    wa = WhatsAppFalso([ErrorWhatsApp("numero invalido", temporal=False)])
    assert await db.run_sync(service.procesar_envio, mensaje_id, wa) == "fallido"


# --- Unidad 8d-3, parte 4: lo que no sale se anuncia (IB-40) --------------------------------


async def _anunciados(db) -> list[str]:
    datos = await db.scalars(
        select(EventoSaliente.datos)
        .where(EventoSaliente.nombre == service.EVENTO_NO_SALIO)
        .order_by(EventoSaliente.id)
    )
    return [d["mensaje_id"] for d in datos]


async def test_lo_que_no_sale_se_anuncia_una_sola_vez(
    client: AsyncClient, db, headers, monkeypatch
):
    """IB-40 (decidido con el usuario el 2026-12-18): quien marca a alguien como avisado al
    encolar el aviso se entera de que no salio, para quitar la marca y volver a intentarlo. Se
    anuncia al fallar del todo, al quedar sin enviar por falta de numero y cuando Meta avisa del
    fallo de algo que salio, una sola vez. No al reintentar un fallo temporal ni al salir."""
    await _plantilla_aprobada(client, headers)
    ids = [
        UUID((await _enviar(client, headers, telefono=f"300 111 22{n}")).json()["id"])
        for n in range(40, 45)
    ]
    temporal, permanente, sin_numero, por_meta, salio = ids
    wa = WhatsAppFalso([ErrorWhatsApp("503", temporal=True)])
    assert await db.run_sync(service.procesar_envio, temporal, wa) == "reintentar"
    wa = WhatsAppFalso([ErrorWhatsApp("numero invalido", temporal=False)])
    assert await db.run_sync(service.procesar_envio, permanente, wa) == "fallido"
    monkeypatch.setattr(settings, "WHATSAPP_API_KEY_ATENCION", "")
    monkeypatch.setattr(settings, "WHATSAPP_API_KEY_COMERCIAL", "")
    assert await db.run_sync(service.procesar_envio, sin_numero) == "sin_configurar"
    wa = WhatsAppFalso()
    assert await db.run_sync(service.procesar_envio, por_meta, wa) == "enviado"
    assert await db.run_sync(service.procesar_envio, salio, wa) == "enviado"
    fallo = _evento(statuses=[{"id": "wamid.1", "status": "failed", "errors": [{"title": "x"}]}])
    await db.run_sync(service.procesar_evento_whatsapp, fallo)
    # Meta puede repetir el estado: el fallo ya anunciado no se anuncia otra vez.
    await db.run_sync(service.procesar_evento_whatsapp, fallo)
    assert await _anunciados(db) == [str(permanente), str(sin_numero), str(por_meta)]


# --- 6.19 Envio en serie por numero ---------------------------------------------------------


async def _dos_textos(db, telefono=TEL) -> tuple[UUID, UUID]:
    """Dos textos al mismo numero, como un turno del bot: el orden es el de su creacion."""
    db.add(ConversacionWhatsApp(telefono=telefono, linea="comercial", ultimo_entrante_en=ahora()))
    await db.flush()
    primero = await db.run_sync(service.encolar_texto, telefono=telefono, texto="uno")
    segundo = await db.run_sync(service.encolar_texto, telefono=telefono, texto="dos")
    return primero.id, segundo.id


@pytest.mark.obligacion("6.11-01")
async def test_dos_mensajes_al_mismo_numero_salen_en_orden(db):
    """Cada mensaje sale en su propia tarea: el segundo de un turno del bot llego antes que el
    primero en el entorno de pruebas de 360dialog (2026-12-04)."""
    primero, segundo = await _dos_textos(db)
    wa = WhatsAppFalso()
    assert await db.run_sync(service.procesar_envio, segundo, wa) == service.EN_ESPERA
    assert wa.enviados == []
    assert (await db.get(Mensaje, segundo)).intentos == 0
    assert await db.run_sync(service.procesar_envio, primero, wa) == "enviado"
    assert await db.run_sync(service.siguiente_en_cola, primero) == segundo
    assert await db.run_sync(service.procesar_envio, segundo, wa) == "enviado"
    assert [texto for _, _, texto in wa.enviados] == ["uno", "dos"]


async def test_al_salir_un_mensaje_la_tarea_despacha_el_siguiente(
    db, en_worker, tareas, monkeypatch
):
    from app.workers.tasks import comunicaciones as tareas_comunicaciones

    primero, segundo = await _dos_textos(db)
    monkeypatch.setattr(service, "WhatsAppClient", lambda *_: WhatsAppFalso())
    assert await en_worker(tareas_comunicaciones.enviar_mensaje, str(primero)) == "enviado"
    assert (service.TAREA_ENVIO, (str(segundo),)) in tareas.enviadas


async def test_uno_que_falla_del_todo_deja_salir_al_siguiente(db):
    primero, segundo = await _dos_textos(db)
    temporal = WhatsAppFalso([ErrorWhatsApp("360dialog respondio 503", temporal=True)])
    assert await db.run_sync(service.procesar_envio, primero, temporal) == "reintentar"
    # Mientras el primero espera su reintento, el segundo no se adelanta.
    assert await db.run_sync(service.procesar_envio, segundo, WhatsAppFalso()) == service.EN_ESPERA
    permanente = WhatsAppFalso([ErrorWhatsApp("numero invalido", temporal=False)])
    assert await db.run_sync(service.procesar_envio, primero, permanente) == "fallido"
    assert await db.run_sync(service.siguiente_en_cola, primero) == segundo
    assert await db.run_sync(service.procesar_envio, segundo, WhatsAppFalso()) == "enviado"


async def test_otro_numero_no_espera(db):
    await _dos_textos(db)
    _, otro = await _dos_textos(db, "+573009998877")
    # El "dos" de otro numero espera solo a su "uno", no a los del primero.
    assert await db.run_sync(service.procesar_envio, otro, WhatsAppFalso()) == service.EN_ESPERA
    primero_otro = await db.scalar(
        select(Mensaje.id).where(Mensaje.destino == "+573009998877", Mensaje.contenido == "uno")
    )
    assert await db.run_sync(service.procesar_envio, primero_otro, WhatsAppFalso()) == "enviado"


# --- Unidad 8d-3: lo que no sale no queda «Enviado» (IP-14, IB-37 e IB-38) -------------------


@pytest.mark.obligacion("6.1-12")
async def test_sin_numero_conectado_el_whatsapp_queda_sin_enviar(db, monkeypatch):
    """Sin la clave del numero, el cliente no envia nada: antes quedaba «Enviado», y el panel no
    podia distinguirlo de lo que si salio (pasa en local y en staging)."""
    monkeypatch.setattr(settings, "WHATSAPP_API_KEY_COMERCIAL", "")
    primero, segundo = await _dos_textos(db)
    assert await db.run_sync(service.procesar_envio, primero) == "sin_configurar"
    mensaje = await db.get(Mensaje, primero)
    assert (mensaje.estado, mensaje.enviado_en, mensaje.id_externo) == (
        "sin_configurar",
        None,
        None,
    )
    assert mensaje.error == (
        "La plataforma no tenía con qué enviarlo. Faltaba conectar el número de WhatsApp."
    )
    # El siguiente al mismo numero no se queda esperando a uno que no va a salir.
    assert await db.run_sync(service.siguiente_en_cola, primero) == segundo


@pytest.mark.obligacion("6.1-12")
@pytest.mark.parametrize(
    ("estado_de_la_nueva", "sale"),
    [("borrador", True), ("enviada", False), ("rechazada", False), ("pausada", False)],
)
async def test_mientras_meta_revisa_otro_texto_la_plantilla_no_sale(
    db, monkeypatch, estado_de_la_nueva, sale
):
    """IP-34 (unidad 9d): Meta guarda un texto por nombre y no envia una plantilla que no este
    aprobada, aunque aqui la version anterior siga activa. Un borrador aun no llego a Meta."""
    monkeypatch.setattr(settings, "WHATSAPP_API_KEY_ATENCION", "clave")
    comunes = {"nombre": "con_version_nueva", "cuerpo": "Hola", "variables": []}
    db.add_all(
        [
            PlantillaWhatsApp(**comunes, version=1, estado_aprobacion="aprobada", activa=True),
            PlantillaWhatsApp(**comunes, version=2, estado_aprobacion=estado_de_la_nueva),
        ]
    )
    await db.flush()
    por_que = await db.run_sync(service.por_que_no_sale, "con_version_nueva")
    assert por_que == (None if sale else "sin_plantilla")


async def test_sin_servidor_de_correo_el_correo_queda_sin_enviar(db, monkeypatch):
    monkeypatch.setattr(settings, "SMTP_HOST", "")
    correo = await db.run_sync(
        lambda s: service.encolar_correo(s, email="ana@example.com", asunto="Hola", cuerpo="Hola")
    )
    assert await db.run_sync(service.procesar_envio, correo.id) == "sin_configurar"
    mensaje = await db.get(Mensaje, correo.id)
    assert (mensaje.estado, mensaje.enviado_en) == ("sin_configurar", None)
    assert mensaje.error == (
        "La plataforma no tenía con qué enviarlo. Faltaba configurar el correo de la plataforma."
    )


async def test_tras_uno_sin_enviar_la_tarea_despacha_el_siguiente(
    db, en_worker, tareas, monkeypatch
):
    from app.workers.tasks import comunicaciones as tareas_comunicaciones

    monkeypatch.setattr(settings, "WHATSAPP_API_KEY_COMERCIAL", "")
    primero, segundo = await _dos_textos(db)
    assert await en_worker(tareas_comunicaciones.enviar_mensaje, str(primero)) == "sin_configurar"
    assert (service.TAREA_ENVIO, (str(segundo),)) in tareas.enviadas


@pytest.mark.obligacion("6.1-12")
async def test_traza_por_familia(client: AsyncClient, db, headers):
    await _plantilla_aprobada(client, headers)
    familia = await client.post(
        "/api/v1/familias",
        json={
            "barrio": "Centro",
            "titular_nombre": "Ana",
            "documento": "123456",
            "telefono": TEL,
            "ciudad": "Cali",
        },
        headers=headers,
    )
    await _enviar(client, headers, familia_id=familia.json()["id"])
    traza = await client.get(
        "/api/v1/comunicaciones/mensajes",
        params={"familia_id": familia.json()["id"]},
        headers=headers,
    )
    assert traza.json()["total"] == 1


@pytest.mark.obligacion("I-08")
async def test_el_equipo_no_lee_los_tokens_de_los_enlaces_de_un_solo_uso(
    client: AsyncClient, db, headers
):
    # El correo de activacion lleva un token vigente: quien lo leyera en la traza de mensajes
    # podria activar la cuenta de la familia. El enlace de la encuesta lleva el suyo en la ruta.
    token = "o9Q7QXYNTJeYPgM00-6dYXtBj6c2"
    db.add(
        Mensaje(
            canal="email",
            direccion="saliente",
            destino="ana@example.com",
            asunto="Activa tu cuenta de TIMU",
            contenido=(
                f"Usa este enlace: {settings.FRONTEND_URL}/activar?token={token}&x=1 "
                f"o califica: {settings.FRONTEND_URL}/encuesta/{token}"
            ),
            estado="enviado",
        )
    )
    await db.commit()
    [mensaje] = (await client.get("/api/v1/comunicaciones/mensajes", headers=headers)).json()[
        "items"
    ]
    assert token not in mensaje["contenido"]
    assert "/activar?token=[oculto]&x=1" in mensaje["contenido"]
    assert mensaje["contenido"].endswith("/encuesta/[oculto]")


# --- 6.19 Webhook: estados y entrantes ---------------------------------------------------


def _evento(**valor) -> dict:
    return {"entry": [{"changes": [{"value": valor}]}]}


def _copia(**echo) -> dict:
    """Lo que el equipo escribe desde la app de WhatsApp (coexistencia): `smb_message_echoes`."""
    mensaje = {
        "from": "573000000000",
        "to": "573001112233",
        "id": "wamid.copia.1",
        "timestamp": "1790000000",
        "type": "text",
        "text": {"body": "Hola, te escribo desde la app"},
        **echo,
    }
    return {
        "entry": [
            {"changes": [{"field": "smb_message_echoes", "value": {"message_echoes": [mensaje]}}]}
        ]
    }


@pytest.mark.obligacion("I-12", parte="registrar lo que el equipo escribe desde la app")
async def test_lo_escrito_desde_la_app_queda_en_la_conversacion(db, monkeypatch):
    """Coexistencia (unidad 63): la copia se guarda como mensaje saliente del equipo, en la
    conversacion de la familia, una sola vez aunque 360dialog reintente, y no abre la ventana de
    24 horas (solo la abre la persona)."""
    familia = await db.run_sync(fabricas.familia, telefono="+573001112233")
    avisados: list[str] = []
    monkeypatch.setattr(service, "_al_escribir_desde_la_app", lambda db, tel: avisados.append(tel))
    conteo = await db.run_sync(service.procesar_evento_whatsapp, _copia())
    await db.run_sync(service.procesar_evento_whatsapp, _copia())
    assert conteo["copias"] == 1
    [copia] = list(await db.scalars(select(Mensaje).where(Mensaje.id_externo == "wamid.copia.1")))
    assert (copia.direccion, copia.estado, copia.contenido) == (
        "saliente",
        "enviado",
        "Hola, te escribo desde la app",
    )
    assert copia.familia_id == familia.id
    assert copia.destino == "+573001112233"
    assert avisados == ["+573001112233"]
    assert not await db.run_sync(service.ventana_abierta, "+573001112233")


async def test_lo_escrito_desde_la_app_de_atencion_no_calla_al_bot_comercial(db, monkeypatch):
    """El bot solo atiende el numero de Comercial: una copia del de Atencion se registra, en su
    linea, y no pasa a un asesor la conversacion comercial de esa persona."""
    avisados: list[str] = []
    monkeypatch.setattr(service, "_al_escribir_desde_la_app", lambda db, tel: avisados.append(tel))
    await db.run_sync(service.procesar_evento_whatsapp, _copia(), LineaWhatsApp.ATENCION)
    copia = await db.scalar(select(Mensaje).where(Mensaje.id_externo == "wamid.copia.1"))
    assert copia.linea == "atencion"
    assert avisados == []


# --- Los dos numeros de TIMU (respuesta 54, unidad 63f) ----------------------------------------


def _entrante(texto: str, n: int = 1) -> dict:
    return _evento(
        messages=[
            {"from": "573001112233", "id": f"wamid.l{n}", "type": "text", "text": {"body": texto}}
        ]
    )


@pytest.mark.obligacion("6.11-01")
async def test_cada_numero_tiene_su_webhook_y_el_bot_solo_atiende_el_de_comercial(
    client: AsyncClient, db, monkeypatch, en_worker
):
    """Decidido con el usuario el 2026-12-04: mientras no exista el menu del afiliado (unidad 36),
    lo que llega al numero de Atencion se registra y el equipo lo contesta desde la app; el bot
    comercial solo contesta en el de Comercial (problema 13: a un afiliado le daba los planes)."""
    from app.workers.tasks import outbox as tarea_outbox

    monkeypatch.setattr(settings, "WHATSAPP_WEBHOOK_SECRETO", "s" * 40)
    cabecera = {"Authorization": whatsapp.cabecera_del_webhook()}
    for n, linea in enumerate(("atencion", "comercial")):
        resp = await client.post(
            f"/api/v1/webhooks/whatsapp/{linea}",
            content=json.dumps(_entrante("Hola", n)).encode(),
            headers=cabecera,
        )
        assert resp.status_code == 200
    otra = await client.post("/api/v1/webhooks/whatsapp/otra", content=b"{}", headers=cabecera)
    assert otra.status_code == 422
    await db.commit()
    await en_worker(tarea_outbox.drenar_en_orden)

    mensajes = (await db.scalars(select(Mensaje).order_by(Mensaje.id))).all()
    assert [(m.direccion, m.linea) for m in mensajes] == [
        ("entrante", "atencion"),
        ("entrante", "comercial"),
        ("saliente", "comercial"),
    ]
    assert mensajes[2].contenido.startswith("Hola, soy el asistente de TIMU")


async def test_la_ventana_de_24_horas_es_de_cada_numero(db):
    """Meta abre la ventana por numero de empresa: escribir a Comercial no deja contestar por
    Atencion con texto libre. Sin decir el numero, el texto sale por el que la persona escribio."""
    await db.run_sync(service.procesar_evento_whatsapp, _entrante("hola"), LineaWhatsApp.COMERCIAL)
    assert await db.run_sync(service.ventana_abierta, TEL, LineaWhatsApp.COMERCIAL)
    assert not await db.run_sync(service.ventana_abierta, TEL, LineaWhatsApp.ATENCION)
    with pytest.raises(ReglaNegocio, match="24 horas"):
        await db.run_sync(
            lambda s: service.encolar_texto(s, telefono=TEL, texto="x", linea="atencion")
        )
    texto = await db.run_sync(lambda s: service.encolar_texto(s, telefono=TEL, texto="Ya vamos"))
    assert texto.linea == "comercial"
    # Despues escribe a Atencion: el texto sin numero sale por el ultimo que uso.
    await db.run_sync(
        service.procesar_evento_whatsapp, _entrante("otra", 2), LineaWhatsApp.ATENCION
    )
    texto = await db.run_sync(lambda s: service.encolar_texto(s, telefono=TEL, texto="Listo"))
    assert texto.linea == "atencion"


async def test_las_plantillas_salen_por_la_linea_de_avisos(
    client: AsyncClient, db, headers, monkeypatch
):
    await _plantilla_aprobada(client, headers)
    monkeypatch.setattr(settings, "WHATSAPP_API_KEY_ATENCION", "")
    monkeypatch.setattr(settings, "WHATSAPP_API_KEY_COMERCIAL", "c")
    solo_comercial = UUID((await _enviar(client, headers)).json()["id"])
    monkeypatch.setattr(settings, "WHATSAPP_API_KEY_ATENCION", "a")
    con_los_dos = UUID((await _enviar(client, headers)).json()["id"])
    assert (await db.get(Mensaje, solo_comercial)).linea == "comercial"
    assert (await db.get(Mensaje, con_los_dos)).linea == "atencion"


async def test_cada_mensaje_sale_por_el_cliente_de_su_numero(db, monkeypatch):
    usados: list[str] = []

    def cliente(linea):
        usados.append(linea)
        return WhatsAppFalso()

    monkeypatch.setattr(service, "WhatsAppClient", cliente)
    await db.run_sync(service.procesar_evento_whatsapp, _entrante("hola"), LineaWhatsApp.ATENCION)
    texto = await db.run_sync(lambda s: service.encolar_texto(s, telefono=TEL, texto="Hola"))
    assert await db.run_sync(service.procesar_envio, texto.id) == "enviado"
    assert usados == ["atencion"]


# --- Un solo numero conectado (respuesta 61, unidad 63f-4) ------------------------------------


def _solo_atencion(monkeypatch) -> None:
    monkeypatch.setattr(settings, "WHATSAPP_API_KEY_ATENCION", "a")
    monkeypatch.setattr(settings, "WHATSAPP_API_KEY_COMERCIAL", "")


def _de(numero: str, texto: str, n: int) -> dict:
    return _evento(
        messages=[{"from": numero, "id": f"wamid.u{n}", "type": "text", "text": {"body": texto}}]
    )


async def _salientes_a(db, telefono: str) -> list[Mensaje]:
    consulta = select(Mensaje).where(Mensaje.direccion == "saliente", Mensaje.destino == telefono)
    return list(await db.scalars(consulta.order_by(Mensaje.id)))


@pytest.mark.obligacion("6.11-02", parte="el bot en el único número conectado")
async def test_con_un_solo_numero_el_bot_atiende_alli_a_quien_no_es_de_una_familia(db, monkeypatch):
    """Respuesta 61 de TIMU (2026-12-04): empieza con un solo numero, el de Atencion, que lleva
    tambien las ventas. Decidido con el usuario el 2026-12-05: ahi el bot contesta, por ese mismo
    numero, a quien no es de una familia; lo de una familia lo atiende el equipo desde la app hasta
    el menu del afiliado (unidad 36), para no darle el menu de planes (problema 13)."""
    _solo_atencion(monkeypatch)
    await db.run_sync(service.procesar_evento_whatsapp, _de("573001112233", "Hola", 1), "atencion")
    salientes = await _salientes_a(db, "+573001112233")
    assert salientes and {m.linea for m in salientes} == {"atencion"}
    assert salientes[0].contenido.startswith("Hola, soy el asistente de TIMU")

    await db.run_sync(fabricas.familia, telefono="+573009998877")
    await db.run_sync(service.procesar_evento_whatsapp, _de("573009998877", "Hola", 2), "atencion")
    assert await _salientes_a(db, "+573009998877") == []


def test_con_un_solo_numero_los_avisos_y_el_bot_van_por_el(monkeypatch):
    """Unidad 8d-3 (lo que dice el Inicio del administrador): con un solo numero conectado, lo del
    otro sale por el: los avisos (las plantillas) y el bot comercial."""
    for conectado, otro in (("ATENCION", "COMERCIAL"), ("COMERCIAL", "ATENCION")):
        monkeypatch.setattr(settings, f"WHATSAPP_API_KEY_{conectado}", "clave")
        monkeypatch.setattr(settings, f"WHATSAPP_API_KEY_{otro}", "")
        esperada = conectado.lower()
        assert (whatsapp.linea_de_avisos(), whatsapp.linea_del_bot()) == (esperada, esperada)


@pytest.mark.obligacion("I-12", parte="la copia de la app calla al bot en el único número")
async def test_con_un_solo_numero_lo_escrito_desde_la_app_calla_alli_al_bot(db, monkeypatch):
    """La copia de lo que el equipo escribe desde la app calla al bot en el numero que lo lleva,
    sea el de Comercial o el unico conectado; a una familia no la atiende el bot en el numero
    unico, asi que no hay a quien callar (ni tarea comercial que abrir)."""
    _solo_atencion(monkeypatch)
    avisados: list[str] = []
    monkeypatch.setattr(service, "_al_escribir_desde_la_app", lambda db, tel: avisados.append(tel))
    await db.run_sync(service.procesar_evento_whatsapp, _copia(), LineaWhatsApp.ATENCION)
    assert avisados == ["+573001112233"]
    await db.run_sync(fabricas.familia, telefono="+573009998877")
    a_una_familia = _copia(id="wamid.copia.2", to="573009998877")
    await db.run_sync(service.procesar_evento_whatsapp, a_una_familia, LineaWhatsApp.ATENCION)
    assert avisados == ["+573001112233"]


async def test_con_los_dos_numeros_el_de_atencion_no_lleva_el_bot(db, monkeypatch):
    """Con los dos conectados, como en la 63f-1: el bot solo en el de Comercial."""
    monkeypatch.setattr(settings, "WHATSAPP_API_KEY_ATENCION", "a")
    monkeypatch.setattr(settings, "WHATSAPP_API_KEY_COMERCIAL", "c")
    assert (whatsapp.linea_del_bot(), whatsapp.atiende_el_bot("atencion", False)) == (
        "comercial",
        False,
    )
    await db.run_sync(service.procesar_evento_whatsapp, _de("573001112233", "Hola", 1), "atencion")
    assert await _salientes_a(db, "+573001112233") == []


# --- Fotos, audios, videos y PDF (unidad 63e-1) -----------------------------------------------

JPEG = b"\xff\xd8\xff\xe0" + b"0" * 32
OGG = b"OggS" + b"\x00" * 32


class ArchivosFalsos:
    """El cliente de 360dialog para descargar: devuelve el contenido o falla como se le diga."""

    def __init__(self, contenido: bytes = JPEG, error: ErrorWhatsApp | None = None) -> None:
        self.contenido, self.error = contenido, error
        self.pedidos: list[tuple[str, str, int]] = []

    def __call__(self, linea):
        self.linea = linea
        return self

    def descargar_archivo(self, media_id: str, limite: int) -> bytes:
        self.pedidos.append((self.linea, media_id, limite))
        if self.error:
            raise self.error
        return self.contenido


def _con_archivo(tipo: str, cuerpo: dict, n: int = 1) -> dict:
    return _evento(
        messages=[{"from": "573001112233", "id": f"wamid.a{n}", "type": tipo, tipo: cuerpo}]
    )


async def _guardar(db, tareas, falso, monkeypatch) -> list[str]:
    monkeypatch.setattr(service, "WhatsAppClient", falso)
    estados = []
    for mensaje_id, media_id, tipo in await tareas.de(service.TAREA_ARCHIVO):
        estados.append(await db.run_sync(service.guardar_archivo, UUID(mensaje_id), media_id, tipo))
    return estados


@pytest.mark.obligacion("6.19-08", parte="los archivos de la conversación")
async def test_una_foto_que_llega_se_guarda_unida_a_su_mensaje(
    db, tareas, monkeypatch, almacenamiento
):
    """Decidido con el usuario el 2026-12-05: imagen, audio, video y PDF de hasta 16 MB, con el
    tipo comprobado por sus bytes. Se descarga despues, en el worker, con la clave del numero por
    el que llego (cada numero tiene la suya en 360dialog)."""
    evento = _con_archivo("image", {"id": "m1", "mime_type": "image/jpeg", "caption": "Mira"})
    await db.run_sync(service.procesar_evento_whatsapp, evento, LineaWhatsApp.ATENCION)
    falso = ArchivosFalsos()
    assert await _guardar(db, tareas, falso, monkeypatch) == ["guardado"]
    assert falso.pedidos == [("atencion", "m1", 16 * 1024 * 1024)]
    mensaje = await db.scalar(select(Mensaje).where(Mensaje.id_externo == "wamid.a1"))
    assert mensaje.contenido == "Mira"
    archivo = await db.get(Archivo, mensaje.archivo_id)
    assert (archivo.proposito, archivo.content_type, archivo.tamano_bytes) == (
        "whatsapp",
        "image/jpeg",
        len(JPEG),
    )
    assert almacenamiento.objetos[archivo.clave] == (JPEG, "image/jpeg")
    # 360dialog reintenta: la misma tarea otra vez no guarda otro archivo.
    otra = await db.run_sync(service.guardar_archivo, mensaje.id, "m1", "image")
    assert otra == "descartado"
    assert await db.scalar(select(func.count()).select_from(Archivo)) == 1


@pytest.mark.obligacion("6.19-08", parte="los archivos de la conversación")
async def test_el_audio_que_el_equipo_manda_desde_la_app_tambien_se_guarda(db, tareas, monkeypatch):
    await db.run_sync(
        service.procesar_evento_whatsapp,
        _copia(type="audio", audio={"id": "m2", "mime_type": "audio/ogg; codecs=opus"}),
        LineaWhatsApp.ATENCION,
    )
    assert await _guardar(db, tareas, ArchivosFalsos(OGG), monkeypatch) == ["guardado"]
    copia = await db.scalar(select(Mensaje).where(Mensaje.id_externo == "wamid.copia.1"))
    assert copia.contenido == "[audio]"
    assert (await db.get(Archivo, copia.archivo_id)).content_type == "audio/ogg"


async def test_lo_que_no_es_imagen_audio_video_ni_pdf_no_se_descarga(db, tareas, monkeypatch):
    """Un Word o un sticker quedan anotados, como antes, sin pedirle nada a 360dialog."""
    word = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    for n, (tipo, cuerpo) in enumerate(
        (("document", {"id": "d1", "mime_type": word}), ("sticker", {"id": "s1"})), start=1
    ):
        await db.run_sync(
            service.procesar_evento_whatsapp, _con_archivo(tipo, cuerpo, n), "atencion"
        )
    assert await tareas.de(service.TAREA_ARCHIVO) == []
    contenidos = set(await db.scalars(select(Mensaje.contenido)))
    assert contenidos == {"[document]", "[sticker]"}


async def test_un_archivo_cuyos_bytes_no_cuadran_no_se_guarda(db, tareas, monkeypatch):
    """El tipo lo dicen los bytes, no lo que declara el mensaje: un ejecutable que dice ser una
    foto se descarta, y el mensaje dice por que."""
    evento = _con_archivo("image", {"id": "m1", "mime_type": "image/jpeg"})
    await db.run_sync(service.procesar_evento_whatsapp, evento, "atencion")
    assert await _guardar(db, tareas, ArchivosFalsos(b"MZ\x90\x00" * 8), monkeypatch) == [
        "descartado"
    ]
    mensaje = await db.scalar(select(Mensaje).where(Mensaje.id_externo == "wamid.a1"))
    assert mensaje.archivo_id is None
    assert "no se guardó" in mensaje.error
    assert await db.scalar(select(func.count()).select_from(Archivo)) == 0


async def test_un_rechazo_de_360dialog_no_se_reintenta_y_un_fallo_de_red_si(
    db, tareas, monkeypatch
):
    """Un 400 no se reintenta: cinco fallos en una hora bloquean el numero una hora."""
    evento = _con_archivo("video", {"id": "m1", "mime_type": "video/mp4"})
    await db.run_sync(service.procesar_evento_whatsapp, evento, "atencion")
    [(mensaje_id, media_id, tipo)] = await tareas.de(service.TAREA_ARCHIVO)
    rechazo = ArchivosFalsos(error=ErrorWhatsApp("360dialog rechazo la peticion", temporal=False))
    monkeypatch.setattr(service, "WhatsAppClient", rechazo)
    estado = await db.run_sync(service.guardar_archivo, UUID(mensaje_id), media_id, tipo)
    assert estado == "descartado"
    # En palabras para el equipo, no el texto interno del error (visto en las capturas del
    # 2026-12-05: «El numero no tiene clave de 360dialog»).
    mensaje = await db.get(Mensaje, UUID(mensaje_id))
    assert mensaje.error == "El archivo no se guardó: 360dialog no entregó el archivo"
    caida = ArchivosFalsos(error=ErrorWhatsApp("Error de red", temporal=True))
    monkeypatch.setattr(service, "WhatsAppClient", caida)
    mensaje.error = None
    estado = await db.run_sync(service.guardar_archivo, UUID(mensaje_id), media_id, tipo)
    assert estado == "reintentar"


async def test_los_archivos_de_una_familia_se_borran_al_anonimizarla(
    client: AsyncClient, db, headers, tareas, monkeypatch
):
    """Decidido el 2026-11-30 (problema 13): el archivo sigue a su mensaje y se borra al
    anonimizar la familia, con lo demas que la identifica (Ley 1581)."""
    familia = await db.run_sync(fabricas.familia, telefono="+573001112233")
    evento = _con_archivo("image", {"id": "m1", "mime_type": "image/jpeg"})
    await db.run_sync(service.procesar_evento_whatsapp, evento, "atencion")
    await _guardar(db, tareas, ArchivosFalsos(), monkeypatch)
    clave = await db.scalar(select(Archivo.clave))
    familia_id = familia.id
    await db.flush()
    resp = await client.post(f"/api/v1/familias/{familia_id}/anonimizar", headers=headers)
    assert resp.status_code == 200, resp.text
    ((purgadas,),) = await tareas.de("familias.purgar_archivos")
    assert clave in purgadas


async def test_los_archivos_de_quien_no_se_afilia_se_borran_a_los_seis_meses(
    db, tareas, monkeypatch, en_worker
):
    """Decidido con el usuario el 2026-12-05: el archivo de un interesado que no se afilia se
    borra 6 meses despues del ultimo mensaje de su conversacion, como el registro abandonado.
    El mensaje queda; si el telefono es ya de una familia, sigue a ella."""
    from app.workers.tasks import comunicaciones as tarea

    for n, numero in enumerate(("573001112233", "573005556677", "573009998877"), start=1):
        evento = _evento(
            messages=[
                {
                    "from": numero,
                    "id": f"wamid.v{n}",
                    "type": "image",
                    "image": {"id": f"m{n}", "mime_type": "image/jpeg"},
                }
            ]
        )
        await db.run_sync(service.procesar_evento_whatsapp, evento, "atencion")
    await _guardar(db, tareas, ArchivosFalsos(), monkeypatch)
    await db.run_sync(fabricas.familia, telefono="+573009998877")
    viejo = ahora() - timedelta(days=200)
    await db.execute(
        text("UPDATE mensajes SET created_at = :viejo WHERE destino <> '+573005556677'"),
        {"viejo": viejo},
    )
    borrados: list[str] = []
    monkeypatch.setattr(tarea.storage, "eliminar", borrados.append)
    assert await en_worker(tarea.purgar_archivos_de_interesados) == {"purgados": 1}
    filas = (
        await db.execute(
            select(Mensaje.destino, Archivo.purgado_en, Archivo.clave).join(
                Archivo, Archivo.id == Mensaje.archivo_id
            )
        )
    ).all()
    purgado = {destino: fecha is not None for destino, fecha, _ in filas}
    assert purgado == {"+573001112233": True, "+573005556677": False, "+573009998877": False}
    assert borrados == [c for d, _, c in filas if d == "+573001112233"]


@pytest.mark.obligacion("6.19-08", parte="los archivos de la conversación")
async def test_el_equipo_ve_el_archivo_de_un_mensaje_con_una_url_firmada(
    client: AsyncClient, db, headers, tareas, monkeypatch
):
    """Unidad 63e-2: la traza, la ficha de la familia y la del interesado leen el archivo con el
    mensaje: su tipo y una URL firmada y temporal, nunca la clave del almacenamiento. Purgado,
    queda el tipo y no la URL, para decir que se borro."""
    evento = _con_archivo("image", {"id": "m1", "mime_type": "image/jpeg", "caption": "Mira"})
    await db.run_sync(service.procesar_evento_whatsapp, evento, "atencion")
    await _guardar(db, tareas, ArchivosFalsos(), monkeypatch)
    archivo = await db.scalar(select(Archivo))
    clave = archivo.clave
    await db.flush()
    url = "/api/v1/comunicaciones/mensajes?destino=%2B573001112233"
    [mensaje] = (await client.get(url, headers=headers)).json()["items"]
    assert (mensaje["contenido"], mensaje["archivo_tipo"]) == ("Mira", "image/jpeg")
    assert mensaje["archivo_url"] == f"https://almacenamiento.test/{clave}?firma=prueba"
    assert "clave" not in mensaje

    archivo.purgado_en = ahora()
    await db.flush()
    [mensaje] = (await client.get(url, headers=headers)).json()["items"]
    assert (mensaje["archivo_tipo"], mensaje["archivo_url"]) == ("image/jpeg", None)


async def test_el_historial_y_los_contactos_de_la_app_no_se_guardan(db):
    """Decidido con el usuario el 2026-12-03: el historial que la app envia una vez al conectar se
    recibe (200) y no se guarda; tampoco la sincronizacion de contactos."""
    historial = {
        "entry": [
            {
                "changes": [
                    {
                        "field": "history",
                        "value": {
                            "history": [
                                {
                                    "threads": [
                                        {
                                            "id": "573001112233",
                                            "messages": [
                                                {
                                                    "from": "573001112233",
                                                    "id": "wamid.viejo",
                                                    "timestamp": "1700000000",
                                                    "type": "text",
                                                    "text": {"body": "mensaje de hace meses"},
                                                }
                                            ],
                                        }
                                    ]
                                }
                            ],
                            # Por si algun dia llegan tambien aqui: no son mensajes nuevos.
                            "messages": [
                                {
                                    "from": "573001112233",
                                    "id": "wamid.viejo2",
                                    "timestamp": "1700000000",
                                    "type": "text",
                                    "text": {"body": "otro viejo"},
                                }
                            ],
                        },
                    },
                    {"field": "smb_app_state_sync", "value": {"state_sync": [{"type": "contact"}]}},
                ]
            }
        ]
    }
    conteo = await db.run_sync(service.procesar_evento_whatsapp, historial)
    assert conteo == {"estados": 0, "entrantes": 0, "copias": 0, "ignorados": 2}
    assert await db.scalar(select(func.count()).select_from(Mensaje)) == 0


class SinSaldo:
    """360dialog con el saldo a cero: todo envio falla con el error de pago."""

    configurado = True

    def enviar_texto(self, *args, **kwargs):
        raise ErrorWhatsApp("360dialog rechazo la peticion: 131042", temporal=False, sin_saldo=True)

    enviar_plantilla = enviar_texto


async def test_sin_saldo_el_mensaje_falla_sin_reintentos_y_avisa_a_administracion(
    client: AsyncClient, db, headers, monkeypatch
):
    """El saldo de 360dialog que se acaba (2026-12-02): el mensaje falla a la primera, sin
    gastar reintentos, y Administracion lo ve hasta que vuelve a salir uno."""
    await _plantilla_aprobada(client, headers)
    mensaje_id = UUID((await _enviar(client, headers)).json()["id"])
    assert await db.run_sync(service.procesar_envio, mensaje_id, SinSaldo()) == "fallido"
    mensaje = await db.get(Mensaje, mensaje_id)
    assert mensaje.intentos == 1
    assert mensaje.error.startswith(service.SIN_SALDO)
    # Lo escribe el sistema antes de la peticion, que entra con un perfil del equipo.
    await db.flush()

    monkeypatch.setattr(service, "WhatsAppClient", lambda *_: SinSaldo())
    atencion = await _saldo(client, headers, "atencion")
    assert atencion["sin_saldo_desde"] is not None
    assert atencion["sin_enviar"] == 1
    # Administracion, que es quien recarga, lo ve aunque la base no le deje leer los mensajes.
    admin = await login(client, "admin@timu.co")
    assert (await _saldo(client, admin, "atencion"))["sin_enviar"] == 1

    # Recargado el saldo, el siguiente sale y el aviso se apaga solo.
    otro = UUID((await _enviar(client, headers)).json()["id"])
    await db.run_sync(service.procesar_envio, otro, WhatsAppFalso())
    await db.flush()
    atencion = await _saldo(client, headers, "atencion")
    assert (atencion["sin_saldo_desde"], atencion["sin_enviar"]) == (None, 0)


async def _saldo(client: AsyncClient, headers, linea: str) -> dict:
    conexion = (await client.get("/api/v1/comunicaciones/whatsapp", headers=headers)).json()
    return next(n for n in conexion["lineas"] if n["linea"] == linea)


async def test_el_saldo_se_lleva_por_numero(client: AsyncClient, db, headers):
    """Cada numero de TIMU tiene su saldo en 360dialog (unidad 63f): que salga un mensaje por el
    de Comercial no dice que se recargo el de Atencion."""
    await _plantilla_aprobada(client, headers)
    aviso = UUID((await _enviar(client, headers)).json()["id"])
    assert await db.run_sync(service.procesar_envio, aviso, SinSaldo()) == "fallido"
    await db.run_sync(service.procesar_evento_whatsapp, _entrante("hola"), LineaWhatsApp.COMERCIAL)
    texto = await db.run_sync(
        lambda s: service.encolar_texto(s, telefono=TEL, texto="Hola", linea="comercial")
    )
    respuestas = await db.scalars(select(Mensaje.id).where(Mensaje.direccion == "saliente"))
    for mensaje_id in respuestas.all():
        if mensaje_id != aviso:
            await db.run_sync(service.procesar_envio, mensaje_id, WhatsAppFalso())
    assert (await db.get(Mensaje, texto.id)).estado == "enviado"
    await db.flush()

    assert (await _saldo(client, headers, "atencion"))["sin_enviar"] == 1
    assert (await _saldo(client, headers, "comercial"))["sin_enviar"] == 0


async def test_la_conexion_dice_que_numeros_estan_conectados(
    client: AsyncClient, headers, monkeypatch
):
    monkeypatch.setattr(settings, "WHATSAPP_API_KEY_ATENCION", "")
    monkeypatch.setattr(settings, "WHATSAPP_API_KEY_COMERCIAL", "c")
    conexion = (await client.get("/api/v1/comunicaciones/whatsapp", headers=headers)).json()
    assert conexion["conectado"] is True
    assert conexion["linea_de_avisos"] == "comercial"
    assert {n["linea"]: n["conectado"] for n in conexion["lineas"]} == {
        "atencion": False,
        "comercial": True,
    }


@pytest.mark.obligacion("9-03")
async def test_la_conexion_del_correo_dice_si_hay_servidor(
    client: AsyncClient, headers, monkeypatch
):
    """Unidad 8d-3 (IP-11): el Inicio del administrador dice si falta el correo, y el de Gerencia
    lo necesita para los reportes programados."""
    monkeypatch.setattr(settings, "SMTP_HOST", "")
    ruta = "/api/v1/comunicaciones/correo"
    assert (await client.get(ruta, headers=headers)).json() == {"configurado": False}
    monkeypatch.setattr(settings, "SMTP_HOST", "smtp.gmail.com")
    assert (await client.get(ruta, headers=headers)).json() == {"configurado": True}


@pytest.mark.obligacion("9-03")
async def test_las_pantallas_sin_sesion_saben_que_canales_salen(
    client: AsyncClient, db, monkeypatch
):
    """Unidad 8d-3, parte 2 (decidido con el usuario el 2026-12-16): el ingreso, la recuperacion y
    el registro en linea preguntan que sale antes de prometerlo. Sin sesion, solo si o no, sin el
    porque y sin nada de ninguna cuenta."""
    ruta = "/api/v1/comunicaciones/canales"
    monkeypatch.setattr(settings, "SMTP_HOST", "")
    monkeypatch.setattr(settings, "WHATSAPP_API_KEY_ATENCION", "")
    monkeypatch.setattr(settings, "WHATSAPP_API_KEY_COMERCIAL", "")
    await db.run_sync(fabricas.plantillas_aprobadas)
    await db.commit()
    nada = {
        "correo": False,
        "codigo_ingreso": False,
        "recuperar_clave": False,
        "completar_afiliacion": False,
    }
    assert (await client.get(ruta)).json() == nada
    # Con numero: salen las plantillas aprobadas (las de prueba no traen codigo_ingreso).
    monkeypatch.setattr(settings, "WHATSAPP_API_KEY_ATENCION", "a")
    monkeypatch.setattr(settings, "SMTP_HOST", "smtp.gmail.com")
    assert (await client.get(ruta)).json() == {
        "correo": True,
        "codigo_ingreso": False,
        "recuperar_clave": True,
        "completar_afiliacion": True,
    }


def test_los_canales_publicos_son_plantillas_declaradas():
    from app.core.plantillas import PLANTILLAS_DE_PANTALLAS_PUBLICAS, plantillas_declaradas

    assert set(PLANTILLAS_DE_PANTALLAS_PUBLICAS) <= set(plantillas_declaradas())


async def test_el_fallo_de_pago_que_llega_en_el_estado_tambien_cuenta(
    client: AsyncClient, db, headers
):
    """Meta tambien puede avisar del pago en el estado de entrega: `failed` con el 131042."""
    await _plantilla_aprobada(client, headers)
    mensaje_id = UUID((await _enviar(client, headers)).json()["id"])
    await db.run_sync(service.procesar_envio, mensaje_id, WhatsAppFalso())
    await db.run_sync(
        service.procesar_evento_whatsapp,
        _evento(
            statuses=[
                {
                    "id": "wamid.1",
                    "status": "failed",
                    "timestamp": "1790000000",
                    "errors": [{"code": 131042, "title": "Business eligibility payment issue"}],
                }
            ]
        ),
    )
    mensaje = await db.get(Mensaje, mensaje_id)
    assert (mensaje.estado, mensaje.error.startswith(service.SIN_SALDO)) == ("fallido", True)


@pytest.mark.obligacion("I-06")
async def test_estados_de_entrega_avanzan_sin_retroceder(client: AsyncClient, db, headers):
    await _plantilla_aprobada(client, headers)
    mensaje_id = UUID((await _enviar(client, headers)).json()["id"])
    await db.run_sync(service.procesar_envio, mensaje_id, WhatsAppFalso())

    await db.run_sync(
        service.procesar_evento_whatsapp,
        _evento(statuses=[{"id": "wamid.1", "status": "read", "timestamp": "1790000000"}]),
    )
    # El "delivered" llega tarde: no debe devolver el mensaje a entregado.
    await db.run_sync(
        service.procesar_evento_whatsapp,
        _evento(statuses=[{"id": "wamid.1", "status": "delivered", "timestamp": "1789999990"}]),
    )
    mensaje = await db.get(Mensaje, mensaje_id)
    assert mensaje.estado == "leido"
    assert mensaje.leido_en is not None and mensaje.entregado_en is not None


@pytest.mark.obligacion("6.19-05")
async def test_fallo_reportado_por_meta(client: AsyncClient, db, headers):
    await _plantilla_aprobada(client, headers)
    mensaje_id = UUID((await _enviar(client, headers)).json()["id"])
    await db.run_sync(service.procesar_envio, mensaje_id, WhatsAppFalso())
    await db.run_sync(
        service.procesar_evento_whatsapp,
        _evento(
            statuses=[
                {
                    "id": "wamid.1",
                    "status": "failed",
                    "errors": [{"title": "Re-engagement message"}],
                }
            ]
        ),
    )
    mensaje = await db.get(Mensaje, mensaje_id)
    assert (mensaje.estado, mensaje.error) == ("fallido", "Re-engagement message")


async def test_entrante_se_asocia_a_la_familia_una_sola_vez(client: AsyncClient, db, headers):
    familia = await client.post(
        "/api/v1/familias",
        json={
            "barrio": "Centro",
            "titular_nombre": "Ana",
            "documento": "123456",
            "telefono": TEL,
            "ciudad": "Cali",
        },
        headers=headers,
    )
    evento = _evento(
        messages=[
            {
                "from": "573001112233",
                "id": "wamid.in1",
                "type": "text",
                "text": {"body": "Hola, quiero agendar"},
            }
        ]
    )
    await db.run_sync(service.procesar_evento_whatsapp, evento)
    await db.run_sync(service.procesar_evento_whatsapp, evento)  # Meta reintenta
    entrantes = list(await db.scalars(select(Mensaje).where(Mensaje.direccion == "entrante")))
    assert len(entrantes) == 1
    assert str(entrantes[0].familia_id) == familia.json()["id"]


@pytest.mark.obligacion("4-08", "I-08")
async def test_webhook_valida_la_cabecera_secreta_de_360dialog(
    client: AsyncClient, monkeypatch, tareas
):
    """Lo que 360dialog manda se valida con la cabecera secreta que le configuramos, y se responde
    200 enseguida (360dialog da 5 segundos y solo cuenta un 200 como entregado)."""
    monkeypatch.setattr(settings, "WHATSAPP_WEBHOOK_SECRETO", "s" * 40)
    cuerpo = json.dumps(_evento(statuses=[])).encode()
    malo = await client.post(
        "/api/v1/webhooks/whatsapp/comercial",
        content=cuerpo,
        headers={"Authorization": "Basic otra"},
    )
    assert malo.status_code == 401
    sin_cabecera = await client.post("/api/v1/webhooks/whatsapp/comercial", content=cuerpo)
    assert sin_cabecera.status_code == 401
    bueno = await client.post(
        "/api/v1/webhooks/whatsapp/comercial",
        content=cuerpo,
        headers={"Authorization": whatsapp.cabecera_del_webhook()},
    )
    assert bueno.status_code == 200
    # Lo procesa el drenado en orden, no una tarea suelta (ver la prueba siguiente).
    await tareas.drenar()
    assert tareas.enviadas == []


async def test_los_webhooks_se_procesan_uno_tras_otro_en_el_orden_en_que_llegan(
    client: AsyncClient, db, monkeypatch, en_worker
):
    """Cada webhook se procesaba en su propia tarea, a la vez que los demas: en el entorno de
    pruebas de 360dialog (2026-12-04) un estado «entregado» piso a un «leido», y dos mensajes
    seguidos de una persona podian llegar al bot al reves. Aqui, «Hola» y «2» en dos webhooks."""
    from app.workers.tasks import outbox as tarea_outbox

    monkeypatch.setattr(settings, "WHATSAPP_WEBHOOK_SECRETO", "s" * 40)
    for n, texto in enumerate(("Hola", "2")):
        cuerpo = _evento(
            messages=[{"from": "573001112233", "id": f"wamid.o{n}", "text": {"body": texto}}]
        )
        resp = await client.post(
            "/api/v1/webhooks/whatsapp/comercial",
            content=json.dumps(cuerpo).encode(),
            headers={"Authorization": whatsapp.cabecera_del_webhook()},
        )
        assert resp.status_code == 200
    await db.commit()

    assert await en_worker(tarea_outbox.drenar_en_orden) == {"despachados": 2, "fallidos": 0}
    respuestas = (
        await db.scalars(
            select(Mensaje.contenido).where(Mensaje.direccion == "saliente").order_by(Mensaje.id)
        )
    ).all()
    # El menu por el «Hola»; despues, por el «2», las ciudades y el menu corto.
    assert respuestas[0].startswith("Hola, soy el asistente de TIMU")
    assert respuestas[1].startswith("Atendemos en:")
    assert len(respuestas) == 3


# --- 6.19 Ventana de 24 horas y bajas ----------------------------------------------------


async def test_texto_libre_solo_dentro_de_la_ventana(client: AsyncClient, db, headers):
    datos = {"telefono": TEL, "texto": "Ya vamos en camino"}
    fuera = await client.post("/api/v1/comunicaciones/mensajes/texto", json=datos, headers=headers)
    assert fuera.status_code == 422
    assert "24 horas" in fuera.json()["detail"]

    await db.run_sync(
        service.procesar_evento_whatsapp,
        _evento(messages=[{"from": "573001112233", "id": "w1", "text": {"body": "hola"}}]),
    )
    await db.commit()
    dentro = await client.post("/api/v1/comunicaciones/mensajes/texto", json=datos, headers=headers)
    assert dentro.status_code == 202


async def test_ventana_vencida(db):
    db.add(
        ConversacionWhatsApp(
            telefono=TEL, linea="comercial", ultimo_entrante_en=ahora() - timedelta(hours=25)
        )
    )
    await db.flush()
    assert not await db.run_sync(service.ventana_abierta, TEL)


@pytest.mark.parametrize("texto", ["BAJA", "stop", " No mas "])
async def test_pedir_baja_excluye_de_envios_masivos(
    client: AsyncClient, db, headers, tareas, texto
):
    await _plantilla_aprobada(client, headers)
    await db.run_sync(
        service.procesar_evento_whatsapp,
        _evento(messages=[{"from": "573001112233", "id": "w1", "text": {"body": texto}}]),
    )
    masivo = await db.run_sync(
        service.encolar_plantilla,
        telefono=TEL,
        plantilla="recordatorio_pago",
        variables=["Ana", "$1"],
        masivo=True,
    )
    assert masivo.estado == "omitido"
    # Los mensajes transaccionales (recordatorio de su propio pago) si le llegan.
    individual = await db.run_sync(
        service.encolar_plantilla,
        telefono=TEL,
        plantilla="recordatorio_pago",
        variables=["Ana", "$1"],
    )
    assert individual.estado == "encolado"
    await db.commit()
    assert await tareas.de(service.TAREA_ENVIO) == [(str(individual.id),)]


async def test_atencion_reactiva_los_envios_y_comercial_no(client: AsyncClient, db, headers):
    """La familia pide volver a recibir mensajes: lo registra atencion al cliente (el equipo de
    `headers` sale con ella); comercial da de baja pero no reactiva (Seccion 12)."""
    from app.core.enums import Rol
    from tests.conftest import crear_usuario, login

    await client.post("/api/v1/comunicaciones/bajas", json={"telefono": TEL}, headers=headers)
    await crear_usuario(db, "com@timu.co", Rol.COMERCIAL)
    comercial = await login(client, "com@timu.co")
    url = f"/api/v1/comunicaciones/bajas/{TEL}"
    assert (await client.delete(url, headers=comercial)).status_code == 403
    assert (await client.delete(url, headers=headers)).status_code == 204


async def test_numero_extranjero_no_tumba_el_webhook(db):
    """Revision F1: un remitente no colombiano hacia fallar el lote entero, incluidos los
    estados de entrega que venian en el mismo webhook."""
    evento = _evento(
        messages=[
            {"from": "14155550100", "id": "wamid.ext", "type": "text", "text": {"body": "Hi"}},
            {"from": "573001112233", "id": "wamid.co", "type": "text", "text": {"body": "Hola"}},
        ]
    )
    assert (await db.run_sync(service.procesar_evento_whatsapp, evento))["entrantes"] == 2
    destinos = set(await db.scalars(select(Mensaje.destino).where(Mensaje.direccion == "entrante")))
    assert destinos == {"+14155550100", "+573001112233"}


def test_el_worker_conecta_encuesta_antes_que_la_conversacion_comercial():
    from app.modules.familias import service as familias
    from app.workers.tasks import comunicaciones as tareas

    assert service._identificar_familia is familias.familia_por_telefono
    assert service._respondedores == (
        tareas._calificacion_de_encuesta,
        tareas._conversacion_comercial,
    )


async def test_sin_conectar_un_entrante_falla_en_vez_de_quedar_sin_respuesta(db, monkeypatch):
    monkeypatch.setattr(service, "_identificar_familia", None)
    evento = _evento(messages=[{"from": "573001112233", "id": "wamid.x", "text": {"body": "hola"}}])
    with pytest.raises(RuntimeError, match="sin conectar"):
        await db.run_sync(service.procesar_evento_whatsapp, evento)


async def test_la_plantilla_tiene_nombre_para_el_equipo_y_lo_conserva(client: AsyncClient, headers):
    """DEU-10: el equipo la llama por su titulo; el codigo de Meta queda como dato secundario."""
    url = "/api/v1/comunicaciones/plantillas"
    primera = await client.post(
        url,
        json={"nombre": "aviso_x", "titulo": "Aviso de prueba", "cuerpo": "Hola", "variables": []},
        headers=headers,
    )
    assert primera.json()["titulo"] == "Aviso de prueba"
    # Una version nueva sin titulo conserva el de la anterior.
    segunda = await client.post(
        url, json={"nombre": "aviso_x", "cuerpo": "Hola de nuevo", "variables": []}, headers=headers
    )
    assert (segunda.json()["version"], segunda.json()["titulo"]) == (2, "Aviso de prueba")


async def test_buscar_mensajes_por_texto_numero_y_fecha(client: AsyncClient, db, headers):
    """Mensajes: texto libre en el mensaje o el numero, la conversacion de un numero y las
    fechas (dias de Colombia)."""
    hace_un_mes = ahora() - timedelta(days=30)
    db.add_all(
        [
            Mensaje(
                canal="whatsapp",
                linea="comercial",
                direccion="entrante",
                destino="+573001112233",
                contenido="Hola, ¿la vacuna de Max?",
            ),
            Mensaje(
                canal="whatsapp",
                linea="comercial",
                direccion="saliente",
                destino="+573001112233",
                contenido="Sí, el jueves",
            ),
            Mensaje(
                canal="whatsapp",
                linea="comercial",
                direccion="saliente",
                destino="+573209998877",
                contenido="Tu cuota vence pronto",
            ),
            Mensaje(
                canal="whatsapp",
                linea="comercial",
                direccion="saliente",
                destino="+573209998877",
                contenido="Recordatorio viejo",
                created_at=hace_un_mes,
            ),
        ]
    )
    await db.commit()

    async def contenidos(**params):
        resp = await client.get("/api/v1/comunicaciones/mensajes", params=params, headers=headers)
        assert resp.status_code == 200, resp.text
        return {m["contenido"] for m in resp.json()["items"]}

    assert await contenidos(q="VACUNA") == {"Hola, ¿la vacuna de Max?"}
    # Por el numero, con o sin espacios.
    assert await contenidos(q="300 111 2233") == {"Hola, ¿la vacuna de Max?", "Sí, el jueves"}
    assert await contenidos(destino="+573001112233", direccion="entrante") == {
        "Hola, ¿la vacuna de Max?"
    }
    hoy_co = hoy()
    recientes = await contenidos(desde=str(hoy_co - timedelta(days=7)), hasta=str(hoy_co))
    assert "Recordatorio viejo" not in recientes and "Tu cuota vence pronto" in recientes
    corto = await client.get("/api/v1/comunicaciones/mensajes", params={"q": "ho"}, headers=headers)
    assert corto.status_code == 422


@pytest.mark.obligacion("6.19-06", "I-01")
def test_cada_plantilla_que_envia_el_codigo_esta_declarada():
    """6.19 Lo que falta configurar dice que plantillas faltan y que deja de enviarse sin ellas
    (`core/plantillas.py`). Una plantilla escrita a mano en un envio se le escaparia: cada
    `encolar_plantilla` la cita por una constante de `declarar_plantilla` o por una variable."""
    import ast

    from app.core.plantillas import plantillas_declaradas

    sueltas = []
    for fichero in Path("app/modules").rglob("*.py"):
        for nodo in ast.walk(ast.parse(fichero.read_text())):
            if (
                isinstance(nodo, ast.Call)
                and getattr(nodo.func, "attr", None) == "encolar_plantilla"
            ):
                for argumento in nodo.keywords:
                    if argumento.arg == "plantilla" and isinstance(argumento.value, ast.Constant):
                        sueltas.append(f"{fichero}:{nodo.lineno}")
    assert sueltas == [], f"Plantilla escrita a mano: declararla con declarar_plantilla ({sueltas})"
    for codigo in ("bienvenida", "activar_cuenta", "recordatorio_preventivo", "tecnico_en_camino"):
        assert plantillas_declaradas()[codigo].usos, codigo
