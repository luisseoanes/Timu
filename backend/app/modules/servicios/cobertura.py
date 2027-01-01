"""6.5-06 y 6.5-07 Lo que cubre el plan de un peludo en una fecha: una sola respuesta, con el
beneficio, desde cuando lo cubre, el periodo de su cupo, lo usado y lo que le queda (problema de
diseno 12, unidad 13).

La usan agendar y reprogramar, las remisiones, el portal y la ficha de la familia. Nadie mas cuenta
usos ni calcula lo que queda."""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.enums import PROGRAMADOS, EstadoServicio, PeriodoCupo
from app.core.tiempo import ZONA_NEGOCIO, con_zona, fecha_en_palabras, hoy, mes_en_palabras
from app.modules.cartera.models import AfiliacionMascota, Contrato
from app.modules.cartera.periodos import sumar_meses
from app.modules.catalogos.models import TipoServicioCatalogo
from app.modules.planes import service as planes
from app.modules.planes.models import Beneficio
from app.modules.servicios.models import Servicio

# Estados que gastan el cupo del beneficio del plan: desde que se programa (problema de diseno 14,
# unidad 8a). Lo pedido, lo que espera autorizacion, lo autorizado sin fecha y lo no autorizado no.
GASTAN_BENEFICIO = (
    *PROGRAMADOS,
    EstadoServicio.EN_RUTA,
    EstadoServicio.EN_ATENCION,
    EstadoServicio.COMPLETADO,
    EstadoServicio.REPROGRAMADO,
)


@dataclass(frozen=True)
class Cobertura:
    mascota_id: UUID
    beneficio_codigo: str
    nombre: str
    cupo: int | None  # None: sin limite
    usados: int
    periodo: str  # mensual | anual
    # El mes o el ano del cupo en que cae la fecha, con sus dos extremos.
    desde: date
    hasta: date
    cobertura_pct: int
    copago: Decimal
    tope_episodio: Decimal | None
    # La fecha por la que se pregunta y el primer dia que cubre: el de la afiliacion del peludo mas
    # los dias de carencia del beneficio.
    dia: date
    afiliado_desde: date
    carencia_dias: int

    @property
    def cubre_desde(self) -> date:
        return self.afiliado_desde + timedelta(days=self.carencia_dias)

    @property
    def empieza(self) -> date | None:
        """El primer dia que lo cubre, si en la fecha preguntada aun no. Sin cupo nunca lo cubre."""
        return self.cubre_desde if self.dia < self.cubre_desde and self.cupo != 0 else None

    @property
    def disponibles(self) -> int | None:
        return None if self.cupo is None else max(self.cupo - self.usados, 0)

    @property
    def agotada(self) -> bool:
        return self.cupo is not None and self.usados >= self.cupo

    @property
    def en_curso(self) -> bool:
        return self.desde <= hoy() <= self.hasta

    @property
    def nombre_periodo(self) -> str:
        """El mes o el ano por su nombre: «enero», «2027»."""
        if self.periodo == PeriodoCupo.MENSUAL:
            return mes_en_palabras(self.desde)
        if settings.CUPO_ANUAL_EMPIEZA == "enero":
            return str(self.desde.year)
        return f"el año de su plan que empieza el {fecha_en_palabras(self.desde)}"

    def cuando(self) -> str:
        """El periodo dicho en una frase: «este mes», «en enero», «este año», «en 2027»."""
        por_afiliacion = self.periodo != PeriodoCupo.MENSUAL and (
            settings.CUPO_ANUAL_EMPIEZA != "enero"
        )
        if self.en_curso and not por_afiliacion:
            return "este mes" if self.periodo == PeriodoCupo.MENSUAL else "este año"
        return f"en {self.nombre_periodo}"

    def de_cuando(self) -> str:
        """«de enero», «de 2027», «del año de su plan que empieza el…»."""
        return f"de {self.nombre_periodo}".replace("de el ", "del ", 1)


def del_tipo(
    db: Session,
    contrato: Contrato,
    linea: AfiliacionMascota,
    tipo: TipoServicioCatalogo,
    dia: date,
) -> Cobertura | None:
    """La cobertura de ese tipo de servicio para el peludo de `linea` ese dia, o None si su plan no
    da el beneficio que gasta."""
    for beneficio in planes.obtener(db, linea.plan_id).beneficios:
        if beneficio.beneficio_codigo == tipo.beneficio_codigo:
            return _de(db, contrato, linea, beneficio, dia)
    return None


def del_plan(
    db: Session, contrato: Contrato, linea: AfiliacionMascota, dia: date
) -> list[Cobertura]:
    """Todo lo que da el plan del peludo, con lo usado en el periodo de ese dia."""
    return [_de(db, contrato, linea, b, dia) for b in planes.obtener(db, linea.plan_id).beneficios]


def _de(
    db: Session, contrato: Contrato, linea: AfiliacionMascota, beneficio: Beneficio, dia: date
) -> Cobertura:
    desde, hasta = periodo_del_cupo(beneficio.periodo_cupo, dia, contrato.fecha_inicio)
    return Cobertura(
        mascota_id=linea.mascota_id,
        beneficio_codigo=beneficio.beneficio_codigo,
        nombre=beneficio.nombre,
        cupo=beneficio.cupo,
        usados=_usos(db, linea.mascota_id, beneficio.beneficio_codigo, desde, hasta),
        periodo=beneficio.periodo_cupo,
        desde=desde,
        hasta=hasta,
        cobertura_pct=beneficio.cobertura_pct,
        copago=beneficio.copago,
        tope_episodio=beneficio.tope_episodio,
        dia=dia,
        afiliado_desde=linea.afiliado_desde,
        carencia_dias=beneficio.carencia_dias or 0,
    )


def primer_dia(
    db: Session,
    contrato: Contrato,
    linea: AfiliacionMascota,
    tipo: TipoServicioCatalogo,
    dia: date,
    mover: Servicio | None = None,
) -> date | None:
    """El primer dia con cupo desde ese, en que acaba la carencia. `mover`, la cita que se mueve:
    dentro de su propio mes o ano no gasta otro."""
    cubre = del_tipo(db, contrato, linea, tipo, dia)
    if cubre is None or not cubre.agotada or (mover is not None and ya_cuenta(mover, cubre)):
        return dia
    return vuelve_a_haber(db, contrato, cubre, mover)


def vuelve_a_haber(
    db: Session, contrato: Contrato, cubre: Cobertura, mover: Servicio | None = None
) -> date | None:
    """El primer dia del siguiente mes o ano con cupo libre, o None si nunca lo hay (cupo cero).
    `mover`, la cita que se mueve: dentro de su propio mes o ano se mueve aunque este gastado."""
    if not cubre.cupo:
        return None
    siguiente = cubre.hasta + timedelta(days=1)
    while True:
        desde, hasta = periodo_del_cupo(cubre.periodo, siguiente, contrato.fecha_inicio)
        suyo = mover is not None and _cuenta_entre(mover, desde, hasta)
        usos = _usos(db, cubre.mascota_id, cubre.beneficio_codigo, desde, hasta)
        if suyo or usos < cubre.cupo:
            return desde
        siguiente = hasta + timedelta(days=1)


def ya_cuenta(servicio: Servicio, cubre: Cobertura) -> bool:
    """Si ese servicio es uno de los usos de ese periodo."""
    return _cuenta_entre(servicio, cubre.desde, cubre.hasta)


def _cuenta_entre(servicio: Servicio, desde: date, hasta: date) -> bool:
    if servicio.estado not in GASTAN_BENEFICIO or servicio.programado_para is None:
        return False
    return desde <= con_zona(servicio.programado_para).astimezone(ZONA_NEGOCIO).date() <= hasta


def tomar_turno(db: Session, mascota_id: UUID) -> None:
    """Quien va a gastar el cupo de un peludo toma su turno antes de mirarlo y lo tiene hasta
    terminar. Sin el, dos citas a la vez veian el mismo uso libre y pasaban las dos: ahora la
    segunda espera y ya ve la primera. Va antes de bloquear la franja o la solicitud, siempre en ese
    orden, para que dos que se esperan no se bloqueen."""
    db.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(f"cupo:{mascota_id}", 0))))


def periodo_del_cupo(periodo: str, dia: date, afiliacion: date) -> tuple[date, date]:
    """El primer y el ultimo dia del mes o del ano del cupo en que cae `dia`. El ano empieza en
    enero o cada aniversario de la afiliacion, segun `CUPO_ANUAL_EMPIEZA`: solo lo
    lee este fichero, y es provisional hasta la respuesta 11 de TIMU."""
    if periodo == PeriodoCupo.MENSUAL:
        desde = dia.replace(day=1)
        siguiente = sumar_meses(desde, 1)
    elif settings.CUPO_ANUAL_EMPIEZA == "enero":
        desde = date(dia.year, 1, 1)
        siguiente = date(dia.year + 1, 1, 1)
    else:
        anios = dia.year - afiliacion.year
        if sumar_meses(afiliacion, 12 * anios) > dia:
            anios -= 1
        desde = sumar_meses(afiliacion, 12 * anios)
        siguiente = sumar_meses(afiliacion, 12 * (anios + 1))
    return desde, siguiente - timedelta(days=1)


def como_se_cuenta_el_ano() -> str:
    """El ano de un cupo anual, como lo dice el contrato: sale de la misma configuracion con que se
    cuenta, para que la respuesta 11 de TIMU cambie las dos cosas a la vez."""
    if settings.CUPO_ANUAL_EMPIEZA == "enero":
        return "Uno al año va de enero a diciembre, empiece cuando empiece la afiliación."
    return "Uno al año se cuenta desde el inicio del contrato, y otra vez en cada aniversario."


def _usos(db: Session, mascota_id: UUID, beneficio_codigo: str, desde: date, hasta: date) -> int:
    """Servicios del peludo que gastan ese beneficio entre esas dos fechas, en hora de Colombia: los
    de todos los tipos que lo dicen en el catalogo. La consulta es una sola del plan, en casa, en la
    clinica o en una aliada (respuesta 68)."""
    fin = hasta + timedelta(days=1)
    return int(
        db.scalar(
            select(func.count())
            .select_from(Servicio)
            .where(
                Servicio.mascota_id == mascota_id,
                Servicio.tipo_codigo.in_(
                    select(TipoServicioCatalogo.codigo).where(
                        TipoServicioCatalogo.beneficio_codigo == beneficio_codigo
                    )
                ),
                Servicio.estado.in_(GASTAN_BENEFICIO),
                Servicio.programado_para >= _al_empezar(desde),
                Servicio.programado_para < _al_empezar(fin),
            )
        )
        or 0
    )


def _al_empezar(dia: date) -> datetime:
    return con_zona(datetime.combine(dia, time.min, ZONA_NEGOCIO))
