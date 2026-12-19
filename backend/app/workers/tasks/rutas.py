"""6.7 Planeacion de rutas en el worker: OR-Tools es CPU-bound."""

from uuid import UUID

import structlog

from app.core.database import sesion_worker
from app.core.enums import EstadoServicio
from app.core.eventos import EventoDominio, al_ocurrir
from app.modules.comunicaciones import service as comunicaciones
from app.modules.rutas import service
from app.modules.servicios import state_machine
from app.workers.celery_app import celery_app

logger = structlog.get_logger(__name__)

TAREA_PLANIFICAR = "rutas.planificar"
TAREA_AVISO_NO_SALIO = "rutas.aviso_no_salio"
TAREA_SACAR = "rutas.sacar_de_la_ruta"


@al_ocurrir(service.EVENTO_PLANIFICACION)
def _al_solicitar(evento: EventoDominio) -> None:
    celery_app.send_task(TAREA_PLANIFICAR, args=[evento.datos["planificacion_id"]])


@celery_app.task(name=TAREA_PLANIFICAR)
def planificar(planificacion_id: str) -> dict[str, object]:
    try:
        with sesion_worker() as db:
            return dict(service.planificar(db, UUID(planificacion_id)).resultado)
    except Exception as exc:
        # La planificacion queda marcada como fallida (en otra transaccion: la primera se
        # revirtio) para que el panel no la muestre pendiente para siempre.
        logger.exception("Planificacion %s fallida", planificacion_id)
        with sesion_worker() as db:
            service.fallo_planificacion(db, UUID(planificacion_id), str(exc))
        raise


@al_ocurrir(comunicaciones.EVENTO_NO_SALIO)
def _al_no_salir_un_mensaje(evento: EventoDominio) -> None:
    celery_app.send_task(TAREA_AVISO_NO_SALIO, args=[evento.datos["mensaje_id"]])


def _al_dejar_la_ruta(evento: EventoDominio) -> None:
    celery_app.send_task(TAREA_SACAR, args=[evento.datos["servicio_id"]])


for _estado in (EstadoServicio.CANCELADO, EstadoServicio.REPROGRAMADO):
    al_ocurrir(state_machine.EVENTOS[_estado])(_al_dejar_la_ruta)


@celery_app.task(name=TAREA_SACAR)
def sacar_de_la_ruta(servicio_id: str) -> int:
    """La visita cancelada o reprogramada por quien no lee las rutas (la familia, Atencion)."""
    with sesion_worker() as db:
        return service.sacar_lo_que_ya_no_va(db, UUID(servicio_id))


@celery_app.task(name=TAREA_AVISO_NO_SALIO)
def aviso_no_salio(mensaje_id: str) -> int:
    """IB-40: el aviso de la parada que no salio deja de figurar como dado (8d-3, parte 4)."""
    with sesion_worker() as db:
        return service.aviso_no_salio(db, UUID(mensaje_id))
