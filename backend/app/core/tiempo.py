"""Fechas y horas. Las marcas de tiempo se guardan en UTC; las fechas de negocio (corte,
vencimiento, agenda) se calculan en la hora de Colombia."""

from datetime import UTC, date, datetime, time
from zoneinfo import ZoneInfo

ZONA_NEGOCIO = ZoneInfo("America/Bogota")


def ahora() -> datetime:
    return datetime.now(UTC)


def hoy() -> date:
    """Fecha de negocio actual en Colombia."""
    return datetime.now(ZONA_NEGOCIO).date()


def con_zona(dt: datetime) -> datetime:
    """Normaliza a UTC con zona. SQLite devuelve datetimes sin zona aunque se guarden en UTC."""
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


def fin_del_dia(dia: date) -> datetime:
    """El ultimo instante de ese dia en Colombia: lo que se pregunta de un dia sin hora."""
    return con_zona(datetime.combine(dia, time.max, ZONA_NEGOCIO))


_DIAS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
_MESES = (
    "enero",
    "febrero",
    "marzo",
    "abril",
    "mayo",
    "junio",
    "julio",
    "agosto",
    "septiembre",
    "octubre",
    "noviembre",
    "diciembre",
)


def momento_en_palabras(dt: datetime) -> str:
    """'el lunes 14 de diciembre a las 3:00 p. m.' en la hora de Colombia; a medianoche, solo el
    dia ('el martes 15 de diciembre'): ese dia entero ya cuenta."""
    local = con_zona(dt).astimezone(ZONA_NEGOCIO)
    dia = f"el {_DIAS[local.weekday()]} {local.day} de {_MESES[local.month - 1]}"
    if local.hour == 0 and local.minute == 0:
        return dia
    hora = f"{local:%I:%M}".lstrip("0") + (" a. m." if local.hour < 12 else " p. m.")
    return f"{dia} a las {hora}"


def mes_en_palabras(dia: date) -> str:
    """'enero', y con su ano ('enero de 2028') si esta a un ano o mas: solo, no se sabria cual."""
    actual = hoy()
    lejos = abs((dia.year - actual.year) * 12 + dia.month - actual.month) >= 12
    return _MESES[dia.month - 1] + (f" de {dia.year}" if lejos else "")


def fecha_en_palabras(dia: date) -> str:
    """'8 de enero de 2027', sin articulo: la frase pone «el» o «del»."""
    return f"{dia.day} de {_MESES[dia.month - 1]} de {dia.year}"


def fecha_cercana_en_palabras(dia: date) -> str:
    """'1 de enero', y con su ano si faltan once meses o mas: sin el, no se sabria de cual."""
    actual = hoy()
    lejos = abs((dia.year - actual.year) * 12 + dia.month - actual.month) >= 11
    return fecha_en_palabras(dia) if lejos else f"{dia.day} de {_MESES[dia.month - 1]}"


def cita_en_palabras(dt: datetime) -> str:
    """'martes 22 de diciembre a las 4:20 de la tarde' en la hora de Colombia, para una plantilla
    que la pone tras «del» y cierra con punto: sin «el» delante y sin «a. m.» ni «p. m.», que
    dejarian «p. m..» (decidido con el usuario el 2026-12-15). A medianoche, solo el dia."""
    local = con_zona(dt).astimezone(ZONA_NEGOCIO)
    if local.hour == 0 and local.minute == 0:
        return dia_en_palabras(dt)
    return f"{dia_en_palabras(dt)} a {hora_en_palabras(dt)}"


def dia_en_palabras(dt: datetime) -> str:
    """'martes 22 de diciembre' en la hora de Colombia, sin articulo: la frase pone «el» o «del»."""
    local = con_zona(dt).astimezone(ZONA_NEGOCIO)
    return f"{_DIAS[local.weekday()]} {local.day} de {_MESES[local.month - 1]}"


def hora_en_palabras(dt: datetime) -> str:
    """'las 8:30 de la manana' o 'la 1:10 de la tarde', con su articulo: «entre {{4}} y {{5}}»."""
    local = con_zona(dt).astimezone(ZONA_NEGOCIO)
    hora12 = local.hour % 12 or 12
    tramo = (
        "de la mañana" if local.hour < 12 else "de la tarde" if local.hour < 19 else "de la noche"
    )
    return f"{'la' if hora12 == 1 else 'las'} {hora12}:{local.minute:02d} {tramo}"


def con_punto(frase: str) -> str:
    """Cierra una frase que puede acabar en 'p. m.' sin duplicar el punto."""
    return frase if frase.endswith(".") else frase + "."
