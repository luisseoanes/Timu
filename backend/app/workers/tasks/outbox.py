"""Drena la tabla de eventos salientes (ver app/core/outbox.py).

Corre en el worker, con sesion SINCRONA: Celery no es async y mezclar asyncio.run()
con sesiones async dentro de una tarea trae mas problemas que soluciones. La logica
vive en `procesar_pendientes`, que recibe la sesion: asi la prueban las pruebas y la
usa el fixture `tareas`, en vez de una copia.
"""

from app.core.database import sesion_worker
from app.core.outbox import procesar_en_orden, procesar_pendientes
from app.workers.celery_app import celery_app


@celery_app.task(name="outbox.drenar")
def drenar() -> dict[str, int]:
    """Despacha un lote de eventos pendientes y confirma el resultado."""
    with sesion_worker() as db:
        return procesar_pendientes(db)


@celery_app.task(name="outbox.drenar_en_orden")
def drenar_en_orden() -> dict[str, int]:
    """Despacha de uno en uno, y en su orden, los eventos declarados `en_orden`."""
    with sesion_worker() as db:
        return procesar_en_orden(db)
