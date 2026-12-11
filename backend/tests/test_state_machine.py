import pytest

from app.core.enums import EstadoServicio as E
from app.modules.servicios.state_machine import TransicionInvalida, transicionar


@pytest.mark.obligacion("6.10-04", "6.10-06")
def test_flujo_normal():
    assert transicionar(E.SOLICITADO, E.AGENDADO) is E.AGENDADO
    assert transicionar(E.AGENDADO, E.EN_RUTA) is E.EN_RUTA
    assert transicionar(E.EN_ATENCION, E.COMPLETADO) is E.COMPLETADO


def test_transicion_invalida():
    with pytest.raises(TransicionInvalida):
        transicionar(E.COMPLETADO, E.AGENDADO)


@pytest.mark.obligacion("6.6-09", parte="el grafo no deja programar sin autorizar")
@pytest.mark.obligacion("6.10-03", parte="Autorizado es un estado del servicio")
@pytest.mark.obligacion("6.10-09", parte="No autorizado es un estado del servicio")
def test_la_autorizacion_va_antes_de_programar():
    """Problema de diseno 9 (unidad 6a): lo que espera autorizacion no pasa a la agenda sin ella.
    El atajo de `pendiente_autorizacion` a `agendado` se cierra: va por `autorizado`, o termina
    en `no_autorizado`, que no tiene salida."""
    with pytest.raises(TransicionInvalida):
        transicionar(E.PENDIENTE_AUTORIZACION, E.AGENDADO)
    assert transicionar(E.PENDIENTE_AUTORIZACION, E.AUTORIZADO) is E.AUTORIZADO
    assert transicionar(E.AUTORIZADO, E.AGENDADO) is E.AGENDADO
    assert transicionar(E.PENDIENTE_AUTORIZACION, E.NO_AUTORIZADO) is E.NO_AUTORIZADO
    for destino in E:
        with pytest.raises(TransicionInvalida):
            transicionar(E.NO_AUTORIZADO, destino)


@pytest.mark.obligacion("6.10-05", parte="Confirmado es un estado del servicio")
def test_lo_confirmado_sigue_el_camino_de_lo_programado():
    """Problema de diseno 2: la familia confirma lo programado, y una visita sin confirmar no
    se cae, asi que de `confirmado` se sigue igual que de `agendado`."""
    assert transicionar(E.AGENDADO, E.CONFIRMADO) is E.CONFIRMADO
    for destino in (E.EN_RUTA, E.EN_ATENCION, E.REPROGRAMADO, E.CANCELADO):
        assert transicionar(E.CONFIRMADO, destino) is destino
        assert transicionar(E.AGENDADO, destino) is destino
