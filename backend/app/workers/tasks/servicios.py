"""6.5-13 La confirmacion de las citas (unidad 9c): pedirla al programar, quitar la marca de la que
no salio, la tarea del dia habil anterior y cerrarla cuando ya no hace falta."""

from uuid import UUID

from app.core.database import sesion_worker
from app.core.enums import EstadoServicio
from app.core.eventos import EventoDominio, al_ocurrir
from app.modules.comunicaciones import service as comunicaciones
from app.modules.servicios import confirmacion, state_machine
from app.workers.celery_app import celery_app

TAREA_PEDIR = "servicios.pedir_confirmacion"
TAREA_NO_SALIO = "servicios.confirmacion_no_salio"
TAREA_CERRAR = "servicios.cerrar_tareas_de_confirmacion"


@al_ocurrir(state_machine.EVENTOS[EstadoServicio.AGENDADO])
def _al_programar(evento: EventoDominio) -> None:
    celery_app.send_task(TAREA_PEDIR, args=[evento.datos["servicio_id"]])


@celery_app.task(name=TAREA_PEDIR)
def pedir_confirmacion(servicio_id: str) -> bool:
    with sesion_worker() as db:
        return confirmacion.pedir_la_de_la_clinica(db, UUID(servicio_id))


@al_ocurrir(comunicaciones.EVENTO_NO_SALIO)
def _al_no_salir_un_mensaje(evento: EventoDominio) -> None:
    celery_app.send_task(TAREA_NO_SALIO, args=[evento.datos["mensaje_id"]])


@celery_app.task(name=TAREA_NO_SALIO)
def confirmacion_no_salio(mensaje_id: str) -> int:
    with sesion_worker() as db:
        return confirmacion.no_salio(db, UUID(mensaje_id))


def _al_dejar_de_esperar(evento: EventoDominio) -> None:
    celery_app.send_task(
        TAREA_CERRAR, args=[evento.datos["servicio_id"], evento.datos["estado_nuevo"]]
    )


for _estado in confirmacion.CIERRAN_LAS_TAREAS:
    al_ocurrir(state_machine.EVENTOS[_estado])(_al_dejar_de_esperar)


@celery_app.task(name=TAREA_CERRAR)
def cerrar_tareas_de_confirmacion(servicio_id: str, estado: str) -> int:
    with sesion_worker() as db:
        return confirmacion.cerrar_tareas(db, UUID(servicio_id), EstadoServicio(estado))


@celery_app.task(name="servicios.tareas_sin_confirmar")
def tareas_sin_confirmar() -> dict[str, int]:
    """Cada hora de la tarde de un dia habil: una tarea por cita sin confirmar."""
    with sesion_worker() as db:
        return {"creadas": confirmacion.tareas_sin_confirmar(db)}
