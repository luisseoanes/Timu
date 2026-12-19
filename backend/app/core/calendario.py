"""B2 del alcance adicional: los dias habiles de Colombia. Sabado, domingo y festivos no lo son
(respuesta 48 de TIMU, 2026-12-02), y la espera para reactivar se cuenta en horas de dias
habiles (respuesta 59, 2026-12-04: un pago del lunes a las 3 p. m. vuelve el martes).

Los festivos se calculan para cualquier ano con la ley, no se cargan de una lista: no hay que
actualizar nada cada ano. Lo unico que obliga a tocar este modulo es que cambie la ley (paso con
la Ley 2578 de 2026), y ninguna prueba lo detecta: las de `test_calendario.py` comparan con las
listas oficiales de 2026 y 2027.

- Ley 51 de 1983 (Ley Emiliani): unos festivos son fijos y otros se trasladan al lunes
  siguiente si no caen en lunes; tres dependen de la Pascua.
- Ley 2578 de 2026: el 9 de julio (Virgen de Chiquinquira), trasladado al lunes, desde 2026.
"""

from datetime import UTC, date, datetime, time, timedelta
from functools import cache

from app.core.tiempo import ZONA_NEGOCIO

# (mes, dia) que se descansan ese mismo dia.
_FIJOS = ((1, 1), (5, 1), (7, 20), (8, 7), (12, 8), (12, 25))
# (mes, dia) que se trasladan al lunes siguiente.
_TRASLADABLES = ((1, 6), (3, 19), (6, 29), (8, 15), (10, 12), (11, 1), (11, 11))
# Dias desde el domingo de Pascua: Jueves y Viernes Santo no se trasladan; la Ascension,
# Corpus Christi y el Sagrado Corazon si.
_PASCUA_FIJOS = (-3, -2)
_PASCUA_TRASLADABLES = (39, 60, 68)
_CHIQUINQUIRA_DESDE = 2026


def _pascua(ano: int) -> date:
    """Domingo de Pascua del calendario gregoriano (algoritmo de Meeus/Jones/Butcher)."""
    a = ano % 19
    b, c = divmod(ano, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l_ = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l_) // 451
    mes, dia = divmod(h + l_ - 7 * m + 114, 31)
    return date(ano, mes, dia + 1)


def _al_lunes(dia: date) -> date:
    return dia + timedelta(days=(7 - dia.weekday()) % 7)


@cache
def festivos(ano: int) -> frozenset[date]:
    pascua = _pascua(ano)
    trasladables = [date(ano, m, d) for m, d in _TRASLADABLES]
    trasladables += [pascua + timedelta(days=n) for n in _PASCUA_TRASLADABLES]
    if ano >= _CHIQUINQUIRA_DESDE:
        trasladables.append(date(ano, 7, 9))
    return frozenset(
        [date(ano, m, d) for m, d in _FIJOS]
        + [pascua + timedelta(days=n) for n in _PASCUA_FIJOS]
        + [_al_lunes(d) for d in trasladables]
    )


def es_habil(dia: date) -> bool:
    return dia.weekday() < 5 and dia not in festivos(dia.year)


def habil_siguiente(dia: date) -> date:
    """El primer dia habil despues de `dia`."""
    siguiente = dia + timedelta(days=1)
    while not es_habil(siguiente):
        siguiente += timedelta(days=1)
    return siguiente


def sumar_horas_habiles(desde: datetime, horas: int) -> datetime:
    """El momento en que se cumplen `horas` contando solo las de dias habiles, en la hora de
    Colombia (sin horario de verano). Desde un dia no habil, el reloj arranca a las 00:00 del
    siguiente habil. Devuelve UTC, como se guardan las marcas de tiempo."""
    momento = desde.astimezone(ZONA_NEGOCIO)
    restante = timedelta(hours=horas)
    while True:
        siguiente = datetime.combine(momento.date() + timedelta(days=1), time(), ZONA_NEGOCIO)
        if es_habil(momento.date()):
            if restante <= siguiente - momento:
                return (momento + restante).astimezone(UTC)
            restante -= siguiente - momento
        momento = siguiente
