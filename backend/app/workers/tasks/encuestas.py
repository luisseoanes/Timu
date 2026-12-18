"""6.20 / 6.21 Encuestas de satisfaccion y seguimiento post atencion."""

from uuid import UUID

from app.core.database import sesion_worker
from app.core.enums import EstadoServicio
from app.core.eventos import EventoDominio, al_ocurrir
from app.modules.comunicaciones import service as comunicaciones
from app.modules.encuestas import service
from app.modules.servicios import state_machine
from app.workers.celery_app import celery_app

TAREA_ENCUESTA = "encuestas.enviar_encuesta"
TAREA_ENVIO_NO_SALIO = "encuestas.envio_no_salio"


@al_ocurrir(state_machine.EVENTOS[EstadoServicio.COMPLETADO])
def _al_completar_servicio(evento: EventoDominio) -> None:
    """6.20 La encuesta sale sola al completar el servicio."""
    celery_app.send_task(TAREA_ENCUESTA, args=[evento.datos["servicio_id"]])


@celery_app.task(name=TAREA_ENCUESTA)
def programar_encuesta(servicio_id: str) -> dict[str, int]:
    """6.20 Programa la encuesta (y el seguimiento) con la demora del tipo de atencion."""
    with sesion_worker() as db:
        return {"programadas": len(service.programar(db, UUID(servicio_id)))}


@celery_app.task(name="encuestas.enviar_pendientes")
def enviar_pendientes() -> dict[str, int]:
    """Envia las encuestas y seguimientos cuya hora ya llego."""
    with sesion_worker() as db:
        return service.enviar_pendientes(db)


@al_ocurrir(comunicaciones.EVENTO_NO_SALIO)
def _al_no_salir_un_mensaje(evento: EventoDominio) -> None:
    celery_app.send_task(TAREA_ENVIO_NO_SALIO, args=[evento.datos["mensaje_id"]])


@celery_app.task(name=TAREA_ENVIO_NO_SALIO)
def envio_no_salio(mensaje_id: str) -> str | None:
    """IB-40: la encuesta cuyo mensaje no salio deja de contar como enviada (8d-3, parte 4)."""
    with sesion_worker() as db:
        return service.envio_no_salio(db, UUID(mensaje_id))
