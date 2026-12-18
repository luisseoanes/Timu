"""6.8 / 6.13 Agenda preventiva diaria. La logica vive en el servicio del modulo."""

from uuid import UUID

from app.core.database import sesion_worker
from app.core.eventos import EventoDominio, al_ocurrir
from app.modules.comunicaciones import service as comunicaciones
from app.modules.preventivos import service
from app.workers.celery_app import celery_app

TAREA_AVISO_NO_SALIO = "preventivos.aviso_no_salio"


@celery_app.task(name="preventivos.generar_agenda")
def generar_agenda() -> dict[str, int]:
    """6.8 Avisa a las familias de los preventivos que se acercan para agendarlos."""
    with sesion_worker() as db:
        return service.agenda_diaria(db)


@al_ocurrir(comunicaciones.EVENTO_NO_SALIO)
def _al_no_salir_un_mensaje(evento: EventoDominio) -> None:
    celery_app.send_task(TAREA_AVISO_NO_SALIO, args=[evento.datos["mensaje_id"]])


@celery_app.task(name=TAREA_AVISO_NO_SALIO)
def aviso_no_salio(mensaje_id: str) -> int:
    """IB-40: el recordatorio que no salio vuelve a quedar sin avisar (unidad 8d-3, parte 4)."""
    with sesion_worker() as db:
        return service.aviso_no_salio(db, UUID(mensaje_id))
