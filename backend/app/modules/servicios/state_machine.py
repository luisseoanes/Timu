"""6.10 Maquina de estados de los servicios.

Centraliza las transiciones validas para que rutas, portal y comunicaciones no
reimplementen la logica de estados.
"""

from typing import Any
from uuid import UUID

from app.core.enums import EstadoServicio as E
from app.core.eventos import EventoDominio, declarar_evento
from app.core.outbox import publicar

# Problema de diseno 9 (unidad 6a): lo que espera autorizacion no pasa a la agenda sin ella
# (6.6-09): va por `autorizado`, o se cierra en `no_autorizado`. La familia confirma lo
# programado (problema 2), y sin confirmar la visita no se cae: de `confirmado` se sigue igual
# que de `agendado`.
# Problema de diseno 14 (unidad 8a): la solicitud se queda en `solicitado` hasta que se programa,
# y la que TIMU no cubre se cierra en `no_autorizado` (la que la familia retira, en `cancelado`).
TRANSICIONES: dict[E, set[E]] = {
    E.SOLICITADO: {E.AGENDADO, E.PENDIENTE_AUTORIZACION, E.NO_AUTORIZADO, E.CANCELADO},
    E.PENDIENTE_AUTORIZACION: {E.AUTORIZADO, E.NO_AUTORIZADO, E.CANCELADO},
    E.AUTORIZADO: {E.AGENDADO, E.CANCELADO},
    E.AGENDADO: {E.CONFIRMADO, E.EN_RUTA, E.EN_ATENCION, E.REPROGRAMADO, E.CANCELADO},
    E.CONFIRMADO: {E.EN_RUTA, E.EN_ATENCION, E.REPROGRAMADO, E.CANCELADO},
    E.EN_RUTA: {E.EN_ATENCION, E.REPROGRAMADO, E.CANCELADO},
    E.EN_ATENCION: {E.COMPLETADO, E.CANCELADO},
    E.REPROGRAMADO: {E.AGENDADO, E.CANCELADO},
    E.COMPLETADO: set(),
    E.CANCELADO: set(),
    E.NO_AUTORIZADO: set(),
}


# Un evento por estado de llegada (`servicio.completado`...): los efectos de 6.10 y cualquier
# integracion que quiera enterarse se suscriben al que les interesa.
EVENTOS: dict[E, str] = {estado: declarar_evento(f"servicio.{estado.value}") for estado in E}


class TransicionInvalida(ValueError):
    pass


def puede_transicionar(actual: E, destino: E) -> bool:
    return destino in TRANSICIONES[actual]


def transicionar(actual: E, destino: E) -> E:
    if not puede_transicionar(actual, destino):
        raise TransicionInvalida(f"Transicion no permitida: {actual} -> {destino}")
    return destino


def aplicar(db: Any, servicio: Any, destino: E, *, actor_id: UUID | None = None) -> EventoDominio:
    """Transiciona el servicio Y deja publicado el evento correspondiente.

    Es la unica forma admitida de cambiar el estado de un servicio: `transicionar`
    solo valida, y usarla suelta deja los disparadores de 6.10 sin ejecutar. El
    evento se escribe en el outbox dentro de esta misma transaccion.
    """
    anterior = E(servicio.estado)
    servicio.estado = transicionar(anterior, destino)
    evento = EventoDominio(
        nombre=EVENTOS[destino],
        datos={
            "servicio_id": str(servicio.id),
            "estado_anterior": anterior.value,
            "estado_nuevo": destino.value,
            "actor_id": str(actor_id) if actor_id else None,
        },
    )
    publicar(db, evento)
    return evento
