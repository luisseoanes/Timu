"""B2 del alcance adicional: el calendario de dias habiles de Colombia, que cuenta la espera para
reactivar (respuestas 48 y 59 de TIMU: 24 horas habiles; sabado, domingo y festivos no lo son)."""

from datetime import UTC, date, datetime

import pytest

from app.core.calendario import es_habil, festivos, sumar_horas_habiles
from app.core.tiempo import ZONA_NEGOCIO, cita_en_palabras, con_punto, momento_en_palabras

# Las listas oficiales (Ley 51 de 1983 y, desde 2026, la Ley 2578 de 2026: la Virgen de
# Chiquinquira, el 9 de julio trasladado al lunes), comprobadas el 2026-12-05.
FESTIVOS_2026 = {
    date(2026, 1, 1),
    date(2026, 1, 12),
    date(2026, 3, 23),
    date(2026, 4, 2),
    date(2026, 4, 3),
    date(2026, 5, 1),
    date(2026, 5, 18),
    date(2026, 6, 8),
    date(2026, 6, 15),
    date(2026, 6, 29),
    date(2026, 7, 13),
    date(2026, 7, 20),
    date(2026, 8, 7),
    date(2026, 8, 17),
    date(2026, 10, 12),
    date(2026, 11, 2),
    date(2026, 11, 16),
    date(2026, 12, 8),
    date(2026, 12, 25),
}
FESTIVOS_2027 = {
    date(2027, 1, 1),
    date(2027, 1, 11),
    date(2027, 3, 22),
    date(2027, 3, 25),
    date(2027, 3, 26),
    date(2027, 5, 1),
    date(2027, 5, 10),
    date(2027, 5, 31),
    date(2027, 6, 7),
    date(2027, 7, 5),
    date(2027, 7, 12),
    date(2027, 7, 20),
    date(2027, 8, 7),
    date(2027, 8, 16),
    date(2027, 10, 18),
    date(2027, 11, 1),
    date(2027, 11, 15),
    date(2027, 12, 8),
    date(2027, 12, 25),
}


@pytest.mark.obligacion("6.2-06")
def test_los_festivos_son_los_de_la_ley() -> None:
    assert festivos(2026) == FESTIVOS_2026
    assert festivos(2027) == FESTIVOS_2027
    # Antes de la Ley 2578 no habia festivo de la Virgen de Chiquinquira.
    assert date(2025, 7, 14) not in festivos(2025)


@pytest.mark.obligacion("6.2-06")
def test_sabado_domingo_y_festivos_no_son_habiles() -> None:
    assert es_habil(date(2026, 12, 4))  # viernes
    assert not es_habil(date(2026, 12, 5))  # sabado
    assert not es_habil(date(2026, 12, 6))  # domingo
    assert not es_habil(date(2026, 12, 8))  # martes festivo
    assert es_habil(date(2026, 12, 24))  # la Nochebuena es habil por ley


def _bogota(*partes: int) -> datetime:
    return datetime(*partes, tzinfo=ZONA_NEGOCIO)


@pytest.mark.obligacion("6.2-06")
@pytest.mark.parametrize(
    ("desde", "vuelve"),
    [
        # Respuesta 59: un pago del lunes a las 3 p. m. vuelve el martes.
        (_bogota(2026, 11, 30, 15), _bogota(2026, 12, 1, 15)),
        # El viernes por la tarde: el fin de semana no cuenta.
        (_bogota(2026, 12, 11, 15), _bogota(2026, 12, 14, 15)),
        # Con el lunes festivo (12 de enero de 2026), el martes.
        (_bogota(2026, 1, 9, 15), _bogota(2026, 1, 13, 15)),
        # En sabado: cuenta el lunes entero.
        (_bogota(2026, 12, 12, 10), _bogota(2026, 12, 15, 0)),
        # El 24 de diciembre: el 25 es festivo.
        (_bogota(2026, 12, 24, 15), _bogota(2026, 12, 28, 15)),
        # El martes 8 de diciembre (festivo), a mediodia: cuenta el miercoles entero.
        (_bogota(2026, 12, 8, 12), _bogota(2026, 12, 10, 0)),
    ],
)
def test_las_24_horas_se_cuentan_solo_en_dias_habiles(desde: datetime, vuelve: datetime) -> None:
    assert sumar_horas_habiles(desde, 24) == vuelve


@pytest.mark.obligacion("6.2-06")
def test_la_hora_se_cuenta_en_colombia_aunque_llegue_en_utc() -> None:
    # Viernes 11 de diciembre a las 11 p. m. en Bogota es sabado a las 4 a. m. en UTC.
    desde = datetime(2026, 12, 12, 4, tzinfo=UTC)
    vuelve = sumar_horas_habiles(desde, 24)
    assert vuelve == _bogota(2026, 12, 14, 23)
    assert vuelve.tzinfo is UTC


@pytest.mark.obligacion("6.2-06")
def test_la_vuelta_se_dice_en_palabras() -> None:
    assert (
        momento_en_palabras(_bogota(2026, 12, 14, 15))
        == "el lunes 14 de diciembre a las 3:00 p. m."
    )
    assert momento_en_palabras(_bogota(2026, 12, 2, 9, 5)) == (
        "el miércoles 2 de diciembre a las 9:05 a. m."
    )
    # A medianoche ese dia entero ya cuenta: solo el dia.
    assert momento_en_palabras(_bogota(2026, 12, 15, 0)) == "el martes 15 de diciembre"
    # Al cerrar la frase no se duplica el punto de «p. m.».
    assert con_punto("vuelve el lunes a las 3:00 p. m.") == "vuelve el lunes a las 3:00 p. m."
    assert con_punto("vuelve el martes 15 de diciembre") == "vuelve el martes 15 de diciembre."


@pytest.mark.obligacion("6.10-11", parte="cancelar avisa a la familia")
def test_la_cita_se_dice_en_palabras_sin_a_m_ni_p_m() -> None:
    """La fecha del aviso de una cita cancelada (unidad 8b-2): sin «el» delante (va tras «del») y
    con «de la mañana», «de la tarde» o «de la noche» en vez de «a. m.» o «p. m.», para que la
    frase de la plantilla pueda cerrar con punto (decidido con el usuario el 2026-12-15)."""
    assert cita_en_palabras(_bogota(2026, 12, 22, 16, 20)) == (
        "martes 22 de diciembre a las 4:20 de la tarde"
    )
    assert (
        cita_en_palabras(_bogota(2026, 12, 22, 9, 5))
        == "martes 22 de diciembre a las 9:05 de la mañana"
    )
    assert (
        cita_en_palabras(_bogota(2026, 12, 22, 12, 30))
        == "martes 22 de diciembre a las 12:30 de la tarde"
    )
    assert (
        cita_en_palabras(_bogota(2026, 12, 22, 13))
        == "martes 22 de diciembre a la 1:00 de la tarde"
    )
    assert (
        cita_en_palabras(_bogota(2026, 12, 22, 18, 59))
        == "martes 22 de diciembre a las 6:59 de la tarde"
    )
    assert (
        cita_en_palabras(_bogota(2026, 12, 22, 19))
        == "martes 22 de diciembre a las 7:00 de la noche"
    )
    assert (
        cita_en_palabras(_bogota(2026, 12, 22, 1, 10))
        == "martes 22 de diciembre a la 1:10 de la mañana"
    )
    # A medianoche, el dia entero: solo el dia, como `momento_en_palabras`.
    assert cita_en_palabras(_bogota(2026, 12, 22, 0)) == "martes 22 de diciembre"
