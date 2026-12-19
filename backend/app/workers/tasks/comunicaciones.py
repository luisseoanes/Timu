"""6.18 / 6.19 Envio y procesamiento de mensajes. La logica vive en el servicio del modulo;
aqui se ejecuta, se reprograma y se le conecta a quien atiende los mensajes entrantes."""

from datetime import timedelta
from typing import Any
from uuid import UUID

import structlog

from app.core.database import sesion_worker
from app.core.enums import LineaWhatsApp
from app.core.eventos import EventoDominio, al_ocurrir
from app.integrations import storage, whatsapp
from app.modules.comercial import conversacion as comercial
from app.modules.comunicaciones import service
from app.modules.comunicaciones.models import EstadoMensaje
from app.modules.encuestas import service as encuestas
from app.modules.familias import service as familias
from app.modules.servicios import confirmacion
from app.workers.celery_app import celery_app

logger = structlog.get_logger(__name__)

# Espera creciente entre intentos: 30 s, 2 min, 8 min, 32 min.
_ESPERAS = (30, 120, 480, 1920)
# Un archivo, si 360dialog o la red fallan: 1, 5 y 30 minutos (Meta lo guarda 7 dias). Pocos
# intentos: 20 errores en una hora bloquean la descarga media hora a ese numero.
_ESPERAS_ARCHIVO = (60, 300, 1800)


def _calificacion_de_encuesta(db: Any, telefono: str, texto: str, _: UUID | None, __: str) -> bool:
    """6.20 Un "1" a "5" en respuesta a una encuesta reciente es su calificacion, llegue al
    numero que llegue."""
    return encuestas.respuesta_whatsapp(db, telefono, texto) is not None


def _conversacion_comercial(
    db: Any, telefono: str, texto: str, familia: UUID | None, linea: str
) -> bool:
    """6.11 Todo lo demas que llega al numero del bot lo atiende la conversacion comercial (o el
    asesor): el de Comercial o, si es el unico conectado, el de Atencion, salvo lo de una familia
    (respuesta 61; `whatsapp.atiende_el_bot`). Lo demas lo contesta el equipo desde la app hasta
    que exista el menu del afiliado (unidad 36; decidido con el usuario el 2026-12-04)."""
    if not whatsapp.atiende_el_bot(linea, familia is not None):
        return False
    comercial.procesar_entrante(db, telefono, texto, familia, linea)
    return True


service.conectar_entrantes(
    familias.familia_por_telefono, _calificacion_de_encuesta, _conversacion_comercial
)
service.conectar_copias(comercial.escribe_una_persona)
service.conectar_botones(confirmacion.al_tocar_boton)


@al_ocurrir(service.EVENTO_ENCOLADO)
def _al_encolar(evento: EventoDominio) -> None:
    celery_app.send_task(service.TAREA_ENVIO, args=[evento.datos["mensaje_id"]])


@al_ocurrir(service.EVENTO_WEBHOOK)
def _al_recibir_webhook(evento: EventoDominio) -> None:
    """Corre en `outbox.drenar_en_orden`, de uno en uno: cada webhook en su transaccion."""
    with sesion_worker() as db:
        # Uno encolado antes de la 63f no trae numero: entonces solo habia el del bot.
        linea = evento.datos.get("linea", LineaWhatsApp.COMERCIAL)
        service.procesar_evento_whatsapp(db, evento.datos["payload"], linea)


@celery_app.task(name=service.TAREA_ENVIO, bind=True, max_retries=len(_ESPERAS))
def enviar_mensaje(self: Any, mensaje_id: str) -> str:
    with sesion_worker() as db:
        estado = service.procesar_envio(db, UUID(mensaje_id))
    if estado == "reintentar":
        espera = _ESPERAS[min(self.request.retries, len(_ESPERAS) - 1)]
        raise self.retry(countdown=espera)
    if estado in (EstadoMensaje.ENVIADO, EstadoMensaje.FALLIDO, EstadoMensaje.SIN_CONFIGURAR):
        # Envio en serie por numero: el siguiente sale ahora, despues del commit de este.
        with sesion_worker() as db:
            siguiente = service.siguiente_en_cola(db, UUID(mensaje_id))
        if siguiente is not None:
            celery_app.send_task(service.TAREA_ENVIO, args=[str(siguiente)])
    return estado


@celery_app.task(name="comunicaciones.sincronizar_plantillas")
def sincronizar_plantillas() -> dict[str, int]:
    """Unidad 63: trae de Meta el estado de cada plantilla (aprobada, rechazada, pausada por su
    calidad). Sin conexion con 360dialog no hace nada. Solo lee de Meta: sin efectos fuera."""
    with sesion_worker() as db:
        return {"actualizadas": service.sincronizar_plantillas(db)}


@celery_app.task(name="comunicaciones.reencolar_pendientes")
def reencolar_pendientes() -> dict[str, int]:
    """Barrido: mensajes encolados cuya tarea se perdio (p. ej. un worker que murio a
    mitad del envio). La espera supera la del ultimo reintento para no duplicar."""
    with sesion_worker() as db:
        ids = service.pendientes_por_reencolar(db, timedelta(minutes=45))
    for mensaje_id in ids:
        celery_app.send_task(service.TAREA_ENVIO, args=[str(mensaje_id)])
    return {"reencolados": len(ids)}


@al_ocurrir(service.EVENTO_ARCHIVO)
def _al_recibir_archivo(evento: EventoDominio) -> None:
    datos = evento.datos
    celery_app.send_task(
        service.TAREA_ARCHIVO, args=[datos["mensaje_id"], datos["media_id"], datos["tipo"]]
    )


@celery_app.task(name=service.TAREA_ARCHIVO, bind=True, max_retries=len(_ESPERAS_ARCHIVO))
def guardar_archivo(self: Any, mensaje_id: str, media_id: str, tipo: str) -> str:
    """Unidad 63e: la foto, el audio, el video o el PDF de un mensaje, desde 360dialog."""
    with sesion_worker() as db:
        estado = service.guardar_archivo(db, UUID(mensaje_id), media_id, tipo)
    if estado != "reintentar":
        return estado
    if self.request.retries >= len(_ESPERAS_ARCHIVO):
        with sesion_worker() as db:
            service.archivo_sin_guardar(db, UUID(mensaje_id), "360dialog no respondió")
        return "descartado"
    raise self.retry(countdown=_ESPERAS_ARCHIVO[self.request.retries])


@celery_app.task(name="comunicaciones.purgar_archivos_de_interesados")
def purgar_archivos_de_interesados() -> dict[str, int]:
    """Ley 1581: los archivos de quien no se afilia, seis meses despues de su ultimo mensaje
    (decidido con el usuario el 2026-12-05). Se borran del almacenamiento despues de confirmar."""
    with sesion_worker() as db:
        claves = service.purgar_archivos_sin_familia(db)
    for clave in claves:
        storage.eliminar(clave)
    return {"purgados": len(claves)}
