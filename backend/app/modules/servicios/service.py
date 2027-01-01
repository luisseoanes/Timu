"""6.5 / 6.6 / 6.10 Programacion de servicios, elegibilidad, estados y pendientes."""

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from typing import Any, Literal
from uuid import UUID

import structlog
from sqlalchemy import ColumnElement, and_, func, or_, select
from sqlalchemy.orm import Session

from app.core.enums import (
    MODALIDADES_EN_CASA,
    PROGRAMADOS,
    EstadoServicio,
    MedioAutorizacion,
    ModoAtencion,
    PeriodoCupo,
    TipoServicio,
)
from app.core.errores import Conflicto, NoEncontrado, ReglaNegocio
from app.core.eventos import EventoDominio
from app.core.outbox import publicar
from app.core.plantillas import declarar_plantilla
from app.core.tiempo import (
    ZONA_NEGOCIO,
    ahora,
    cita_en_palabras,
    con_punto,
    con_zona,
    fecha_cercana_en_palabras,
    fecha_en_palabras,
    fin_del_dia,
    hoy,
    momento_en_palabras,
)
from app.modules.cartera import contratos
from app.modules.cartera import service as cartera
from app.modules.cartera.models import AfiliacionMascota, Contrato
from app.modules.catalogos import service as catalogos
from app.modules.catalogos.models import Ciudad, TipoServicioCatalogo
from app.modules.comunicaciones import service as comunicaciones
from app.modules.familias.models import Familia, Mascota
from app.modules.institucional import service as institucional
from app.modules.planes import service as planes
from app.modules.planes.models import Plan
from app.modules.reglas import motor
from app.modules.reglas import service as reglas
from app.modules.reglas.contextos import (
    DeLaFamilia,
    DeLaMascota,
    DelPlan,
    DelServicio,
    ServicioElegibilidad,
    ServicioTransicion,
)
from app.modules.servicios import cobertura
from app.modules.servicios.cobertura import Cobertura
from app.modules.servicios.models import (
    BloqueoAgenda,
    EstadoPendiente,
    Franja,
    Pendiente,
    Servicio,
    ServicioPaso,
)
from app.modules.servicios.state_machine import EVENTOS, TransicionInvalida, aplicar, transicionar
from app.modules.tareas import service as tareas

logger = structlog.get_logger(__name__)

# Estados que ocupan cupo en la agenda. Lo que espera autorizacion no (problema de diseno 9,
# unidad 7): su fecha es una propuesta, y el cupo se toma al programarlo.
OCUPAN_CUPO = (
    *PROGRAMADOS,
    EstadoServicio.EN_RUTA,
    EstadoServicio.EN_ATENCION,
)

# La consulta que TIMU gestiona con una aliada (respuestas 67 y 68).
CONSULTA_ALIADA = "consulta_aliada"


@dataclass(frozen=True)
class AutorizacionFamilia:
    """6.5-11 La autorizacion de la familia: por que medio, quien la registro y cuando."""

    medio: str
    por_id: UUID | None
    en: datetime | None = None


def tipo_servicio(db: Session, codigo: str) -> TipoServicioCatalogo:
    tipo = db.scalar(
        select(TipoServicioCatalogo).where(
            TipoServicioCatalogo.codigo == codigo, TipoServicioCatalogo.activo.is_(True)
        )
    )
    if tipo is None:
        raise NoEncontrado(f"Tipo de servicio '{codigo}' inexistente o inactivo")
    return tipo


def obtener(db: Session, servicio_id: UUID) -> Servicio:
    servicio = db.get(Servicio, servicio_id)
    if servicio is None:
        raise NoEncontrado("Servicio no encontrado")
    return servicio


# --- 6.5 Elegibilidad -------------------------------------------------------------------


class NoElegible(ReglaNegocio):
    """No se puede agendar: el mensaje es el del equipo y `para_la_familia`, lo que el portal le
    dice a la familia (unidad 8c)."""

    def __init__(self, mensaje: str, para_la_familia: list[str]) -> None:
        super().__init__(mensaje)
        self.para_la_familia = " ".join(para_la_familia)


# Lo que la familia lee del plan en el portal (`portal._motivo_sin_agendar` y el `plan.ts` del
# portal): un motivo de elegibilidad por el plan se lo dice igual.
PLAN_CANCELADO = "Tu plan está cancelado. Escríbenos por WhatsApp si quieres volver."
SIN_PLAN = "Necesitas un plan activo para agendar."
PLAN_VENCIDO = "Tu plan venció y no se ha renovado: escríbenos por WhatsApp para renovarlo."
PLAN_EN_PAUSA = (
    "Tu plan está en pausa por cuotas vencidas: al pagarlas, la cobertura vuelve 24 horas "
    "hábiles después y podrás agendar."
)
# El de una regla de Administracion guardada antes de que llevara «Lo que ve la familia».
REGLA_SIN_TEXTO = "Esta cita necesita que TIMU la revise."


@dataclass(frozen=True)
class Motivo:
    """Por que no se puede agendar, dicho al equipo y dicho a la familia (unidad 8c, decidido con
    el usuario el 2026-12-15): el portal le explica a la familia con sus palabras. No se crea uno
    sin los dos textos, y todo motivo nuevo lleva el suyo (`backend/CLAUDE.md`)."""

    equipo: str
    familia: str
    # Lo que cambia con la fecha del servicio: la cobertura que vuelve, la carencia que acaba o el
    # cupo de ese mes o ano.
    por_fecha: Literal["cobertura", "carencia", "cupo"] | None = None
    # El primer dia en que ya no lo impide, si depende de la fecha.
    desde: date | None = None

    def __post_init__(self) -> None:
        if not self.equipo.strip() or not self.familia.strip():
            raise ValueError("Un motivo lleva su texto para el equipo y su texto para la familia")


@dataclass
class Elegibilidad:
    elegible: bool
    causas: list[Motivo]
    # Lo que quien agenda tiene que saber sin que impida agendar (la zona centrica, unidad 70).
    avisos: list[str] = field(default_factory=list)
    # El tipo con que si se puede: donde la consulta en la clinica es en una aliada (6.5-10).
    en_su_lugar: TipoServicioCatalogo | None = None
    # Lo que da el plan del peludo para ese tipo en esa fecha (`cobertura.del_tipo`).
    cubre: Cobertura | None = None
    # Si es elegible, que lo cubre y lo que queda en esa fecha.
    cubierto: str = ""

    @property
    def motivos(self) -> list[str]:
        """Los del equipo: el panel, la solicitud y los errores del panel."""
        return [m.equipo for m in self.causas]

    @property
    def para_la_familia(self) -> list[str]:
        return [m.familia for m in self.causas]

    @property
    def desde(self) -> date | None:
        """El primer dia en que si se podria, o None si con otra fecha tampoco."""
        fechas = [m.desde for m in self.causas if m.desde is not None]
        return max(fechas) if fechas and len(fechas) == len(self.causas) else None

    @property
    def aviso(self) -> str:
        """Lo que lee quien agenda en el panel: lo que queda o por que no y, si se gasto el cupo,
        cuando vuelve a haber (textos decididos con el usuario el 2026-12-25)."""
        if self.elegible:
            return self.cubierto
        motivos = " ".join(con_punto(m) for m in self.motivos)
        if self.en_su_lugar is not None:
            return motivos  # si lo cubre, con otro tipo
        if self.desde is None:
            return f"No está cubierto: {motivos}"
        cupo = next((m.desde for m in self.causas if m.por_fecha == "cupo"), None)
        if cupo is None:
            return motivos
        return f"{motivos} Vuelve a tener cupo el {fecha_cercana_en_palabras(cupo)}."

    @property
    def en_carencia(self) -> bool:
        return any(m.por_fecha == "carencia" for m in self.causas)

    @property
    def acaba_sola(self) -> bool:
        """Lo impide solo lo que acaba con los dias, la espera para reactivar o la carencia: nadie
        lo puede adelantar, asi que no hay nada que revisar."""
        return not self.elegible and all(
            m.por_fecha in ("cobertura", "carencia") for m in self.causas
        )

    def sin_la_espera(self) -> "Elegibilidad":
        """Lo que lo impide aparte de la espera para reactivar, que acaba sola."""
        causas = [m for m in self.causas if m.por_fecha != "cobertura"]
        return Elegibilidad(not causas, causas, self.avisos)


def _segun_el_municipio(
    db: Session, familia: Familia, tipo: TipoServicioCatalogo
) -> tuple[Motivo | None, str | None]:
    """6.5 Respuesta 63 de TIMU (unidad 70): el motivo que impide ir a casa donde no hay
    domicilio, o el aviso de la zona centrica. Lo que no va a casa no depende del municipio."""
    if tipo.modalidad not in MODALIDADES_EN_CASA:
        return None, None
    modo = db.scalar(select(Ciudad.modo_atencion).where(Ciudad.nombre == familia.ciudad))
    # A la familia, lo que el portal ya le dice de su municipio (`backend/CLAUDE.md`).
    clinica = institucional.ciudad_de_la_clinica(db)
    para_la_familia = catalogos.atencion_en_casa_de(db, familia.ciudad, clinica) or ""
    if modo == ModoAtencion.SIN_DOMICILIO and not sin_la_clinica(db, familia.ciudad):
        # Respuesta 67 (unidad 72a, texto decidido con el usuario el 2026-12-10): tambien puede
        # ir a consulta a la clinica de TIMU, si su municipio va a ella.
        return (
            Motivo(
                f"En {familia.ciudad} no hay atención a domicilio, lo que el plan da en casa se"
                " atiende por reembolso, que el equipo autoriza antes de ir a la veterinaria, o"
                f" con una consulta en la clínica de TIMU en {clinica}",
                para_la_familia,
            ),
            None,
        )
    if modo == ModoAtencion.SIN_DOMICILIO:
        return (
            Motivo(
                f"En {familia.ciudad} no hay atención a domicilio: lo que el plan da en casa se"
                " atiende por reembolso, que Atención al Afiliado autoriza antes de ir a la"
                " veterinaria",
                para_la_familia,
            ),
            None,
        )
    if modo == ModoAtencion.ZONA_CENTRICA:
        return None, (
            f"En {familia.ciudad} se va a domicilio solo en la zona céntrica y con cita"
            " programada: confirma que la dirección está allí."
        )
    return None, None


def sin_la_clinica(db: Session, ciudad: str) -> Motivo | None:
    """6.5 Por que una familia de `ciudad` no tiene consulta en la clinica de TIMU, o None si la
    tiene: su municipio no va a ella, o no se sabe donde esta la clinica."""
    if not db.scalar(select(Ciudad.a_la_clinica).where(Ciudad.nombre == ciudad)):
        en_aliada = consulta_en_aliada(db, ciudad)
        if en_aliada is not None:
            # Texto decidido con el usuario el 2026-12-21 (unidad 72b, parte 4).
            return Motivo(
                f"En {ciudad}, la consulta en clínica es en una clínica aliada."
                f" Regístrala como {en_aliada.nombre}",
                f"En {ciudad}, la consulta en clínica es en una clínica aliada, y la gestiona el"
                " equipo de TIMU.",
            )
        return Motivo(
            f"Las familias de {ciudad} no tienen consulta en la clínica de TIMU",
            f"La consulta en la clínica de TIMU no está disponible en {ciudad}.",
        )
    if not institucional.ciudad_de_la_clinica(db):
        return Motivo(
            "La clínica de TIMU no tiene ciudad en los Datos de TIMU: "
            "la escribe el administrador de la plataforma",
            "Por ahora no podemos agendar consultas en la clínica. Escríbenos por WhatsApp.",
        )
    return None


def consulta_en_aliada(db: Session, ciudad: str) -> TipoServicioCatalogo | None:
    """6.5-10 El tipo con que se pide la consulta en una clinica aliada en `ciudad`, o None si alli
    no se ofrece: su municipio va a la clinica de TIMU, el tipo esta apagado o no hay una clinica
    activa con convenio vigente a la que remitir (respuestas 67 y 68 de TIMU)."""
    if db.scalar(select(Ciudad.a_la_clinica).where(Ciudad.nombre == ciudad)):
        return None
    tipo = db.scalar(
        select(TipoServicioCatalogo).where(
            TipoServicioCatalogo.codigo == CONSULTA_ALIADA, TipoServicioCatalogo.activo.is_(True)
        )
    )
    # La familia no lee las clinicas ni sus convenios: la base solo responde si o no (0104).
    if tipo is None or not db.scalar(select(func.hay_clinica_aliada(ciudad, hoy()))):
        return None
    return tipo


def donde_se_atiende(db: Session, ciudad: str, contratados: list[Plan]) -> str | None:
    """6.5 Lo que el contrato dice de donde se presta en `ciudad` (nombre canonico): el aviso del
    municipio donde no se va a domicilio sin mas (respuesta 63) o, en los demas, donde es la
    consulta (respuestas 67 y 68). None si sus planes no la dan."""
    clinica = institucional.ciudad_de_la_clinica(db)
    if (en_casa := catalogos.atencion_en_casa_de(db, ciudad, clinica)) is not None:
        return en_casa
    if not any(planes.da_consulta(p) for p in contratados):
        return None
    modalidades = set(
        db.scalars(
            select(TipoServicioCatalogo.modalidad).where(
                TipoServicioCatalogo.beneficio_codigo == planes.CONSULTA_MEDICA,
                TipoServicioCatalogo.activo.is_(True),
            )
        )
    )
    en_aliada = consulta_en_aliada(db, ciudad) is not None
    lugares = []
    if TipoServicio.DOMICILIARIO in modalidades:
        lugares.append("a domicilio")
    if TipoServicio.CLINICO in modalidades and sin_la_clinica(db, ciudad) is None:
        lugares.append(f"en nuestra clínica de {clinica}")
    if en_aliada:
        lugares.append("en una clínica aliada")
    if not lugares:
        return None
    frase = f"La consulta médica es {' o '.join(lugares)}."
    if en_aliada:
        frase += " La de la clínica aliada se pide antes a TIMU, que la gestiona."
    return frase


def _agenda(db: Session, ciudad: str, modalidad: str) -> str | None:
    """La ciudad cuya agenda atiende `modalidad` a una familia de `ciudad`: la de la clinica para
    la consulta en la clinica, que es una sola con su capacidad (2026-12-08), y la suya para lo
    demas. None si no tiene esa agenda."""
    if modalidad != TipoServicio.CLINICO:
        return ciudad
    if sin_la_clinica(db, ciudad):
        return None
    return institucional.ciudad_de_la_clinica(db)


def elegibilidad(
    db: Session,
    familia: Familia,
    mascota: Mascota | None,
    tipo: TipoServicioCatalogo,
    para: datetime | None = None,
) -> Elegibilidad:
    """Plan vigente, con cobertura (en mora, los dias de gracia, si; congelada o en la espera
    para reactivar, no), mascota valida, beneficio sin carencia y con cupo, reglas adicionales
    `servicio.elegibilidad` y, si va a casa, el modo del municipio (unidad 70). Devuelve todos
    los motivos, no solo el primero, para que quien agenda sepa que resolver, y los avisos que
    no impiden agendar.

    `para` es cuando seria el servicio: la carencia tiene que haber acabado ese dia, el cupo que se
    mira es el de su mes o su ano (`cobertura`, 6.5-07), y en la espera para reactivar se puede
    agendar para despues de que vuelva la cobertura (respuesta 48 de TIMU: lo que cae dentro, se
    reprograma). Sin `para` (una remision, que sirve desde que se emite), cuenta ahora.

    El beneficio y su cupo son los del plan del peludo que recibe el servicio (6.3): cada
    uno tiene el suyo. Sin mascota, se toma el unico peludo del contrato; con varios hay que
    decir cual."""
    motivos: list[Motivo] = []
    if familia.dada_de_baja_en is not None:
        return Elegibilidad(False, [Motivo("La familia está dada de baja", PLAN_CANCELADO)])
    contrato = contratos.contrato_vigente(db, familia.id)
    if contrato is None:
        return Elegibilidad(False, [Motivo("La familia no tiene un plan vigente", SIN_PLAN)])
    if contrato.fecha_renovacion < hoy():
        motivos.append(
            Motivo(
                f"El plan venció el {contrato.fecha_renovacion:%d/%m/%Y} y no se renovó",
                PLAN_VENCIDO,
            )
        )
    if (sin_cobertura := _sin_cobertura(db, contrato, para)) is not None:
        motivos.append(sin_cobertura)
    if mascota is not None:
        if mascota.familia_id != familia.id:
            motivos.append(
                Motivo("La mascota no pertenece a la familia", "Ese peludo no está en tu familia.")
            )
            return Elegibilidad(False, motivos)
        if not mascota.activa:
            motivos.append(
                Motivo(
                    f"{mascota.nombre} está dada de baja",
                    f"{mascota.nombre} ya no está en tu plan.",
                )
            )
    linea = _linea(db, contrato, mascota.id if mascota else None)
    if linea is None:
        motivos.append(
            Motivo(
                f"{mascota.nombre} no está afiliada en el contrato",
                f"{mascota.nombre} todavía no está en tu plan.",
            )
            if mascota
            else Motivo(
                "Indica la mascota: cada peludo tiene su plan y su cupo",
                "Elige para cuál de tus peludos es la cita.",
            )
        )
        return Elegibilidad(False, motivos)

    plan = planes.obtener(db, linea.plan_id)
    dia = _local(para).date() if para is not None else hoy()
    cubre = cobertura.del_tipo(db, contrato, linea, tipo, dia)
    peludo = mascota.nombre if mascota else _nombre_del_peludo(db, linea.mascota_id)
    if cubre is None:
        motivos.append(
            Motivo(
                f"El plan {plan.nombre} no incluye {tipo.nombre}",
                f"El plan {plan.nombre} de {peludo} no incluye {tipo.nombre}.",
            )
        )
    elif cubre.empieza is not None:
        motivos.append(_en_carencia(db, contrato, linea, tipo, cubre, peludo))
    elif cubre.agotada:
        motivos.append(_sin_cupo(db, contrato, cubre, peludo))

    contexto = ServicioElegibilidad(
        familia=DeLaFamilia(ciudad=familia.ciudad, estado=familia.estado),
        plan=DelPlan(codigo=plan.codigo),
        servicio=DelServicio(tipo=tipo.codigo, modalidad=tipo.modalidad),
        mascota=DeLaMascota(especie=mascota.especie if mascota else None),
    )
    for r in reglas.evaluar(db, contexto, plan_id=plan.id):
        # «Lo que ve la familia» (unidad 8c); una regla guardada antes no lo lleva.
        motivos.append(
            Motivo(r.accion["motivo"], r.accion.get("motivo_familia") or REGLA_SIN_TEXTO)
        )
    sin_domicilio, aviso = _segun_el_municipio(db, familia, tipo)
    if sin_domicilio:
        motivos.append(sin_domicilio)
    en_su_lugar = None
    if tipo.modalidad == TipoServicio.CLINICO and (
        sin_clinica := sin_la_clinica(db, familia.ciudad)
    ):
        motivos.append(sin_clinica)
        en_su_lugar = consulta_en_aliada(db, familia.ciudad)
    return Elegibilidad(
        not motivos,
        motivos,
        [aviso] if aviso else [],
        en_su_lugar,
        cubre,
        _lo_cubre(cubre, peludo) if cubre is not None and not motivos else "",
    )


def _sin_cobertura(db: Session, contrato: Contrato, para: datetime | None) -> Motivo | None:
    """Respuesta 47 de TIMU (2026-12-02): en mora (los cinco dias de gracia) la familia conserva
    todos los servicios del plan. Congelada, no, ni hasta 24 horas habiles despues de pagar."""
    sin = contratos.sin_cobertura(db, contrato)
    if sin is None:
        return None
    if sin.vuelve is None:
        return Motivo(
            "La afiliación está congelada por mora, y la cobertura vuelve 24 horas hábiles "
            "después de ponerse al día",
            PLAN_EN_PAUSA,
        )
    if para is not None and para >= sin.vuelve:
        return None
    cuando = momento_en_palabras(sin.vuelve)
    return Motivo(
        f"La cobertura vuelve {cuando}: se puede agendar desde entonces",
        con_punto(f"Tu cobertura vuelve {cuando}") + " Elige una fecha desde entonces.",
        por_fecha="cobertura",
        desde=_local(sin.vuelve).date(),
    )


def _linea(db: Session, contrato: Contrato, mascota_id: UUID | None) -> AfiliacionMascota | None:
    """La afiliacion de ese peludo o, si no se dice cual, la del unico del contrato."""
    vigentes = contratos.lineas(db, contrato)
    if mascota_id is None:
        return vigentes[0] if len(vigentes) == 1 else None
    return next((v for v in vigentes if v.mascota_id == mascota_id), None)


def _el_unico_peludo(db: Session, familia: Familia) -> Mascota | None:
    contrato = contratos.contrato_vigente(db, familia.id)
    linea = _linea(db, contrato, None) if contrato else None
    return db.get(Mascota, linea.mascota_id) if linea else None


def _nombre_del_peludo(db: Session, mascota_id: UUID) -> str:
    mascota = db.get(Mascota, mascota_id)
    return mascota.nombre if mascota else "tu peludo"


def _lo_cubre(cubre: Cobertura, peludo: str) -> str:
    """Texto decidido con el usuario el 2026-12-25."""
    if cubre.disponibles is None:
        return f"El plan de {peludo} lo cubre, sin tope de usos."
    queda = "queda" if cubre.disponibles == 1 else "quedan"
    return (
        f"El plan de {peludo} lo cubre. Le {queda} {cubre.disponibles} de {cubre.cupo} "
        f"{cubre.cuando()}."
    )


def _en_carencia(
    db: Session,
    contrato: Contrato,
    linea: AfiliacionMascota,
    tipo: TipoServicioCatalogo,
    cubre: Cobertura,
    peludo: str,
    mover: Servicio | None = None,
) -> Motivo:
    """Ese dia el beneficio aun no lo cubre: cuentan los dias desde que el peludo se afilio
    (decidido con el usuario el 2026-12-25, provisional hasta la respuesta 12). Sin carencia, es que
    el contrato aun no empieza. `mover`, si es una cita que ya existe."""
    empieza = fecha_cercana_en_palabras(cubre.cubre_desde)
    if cubre.carencia_dias == 0:
        equipo = f"El plan de {peludo} empieza el {empieza}"
        familia = f"{equipo}."
    else:
        dias = "24 horas" if cubre.carencia_dias == 1 else f"{cubre.carencia_dias} días"
        cuando = f"cubre {cubre.nombre} desde el {empieza}, {dias} después de afiliarse"
        afiliado = fecha_cercana_en_palabras(cubre.afiliado_desde)
        equipo = f"{peludo} está en carencia. Su plan {cuando} ({afiliado})"
        familia = f"El plan de {peludo} {cuando}."
    return Motivo(
        equipo,
        familia,
        por_fecha="carencia",
        desde=cobertura.primer_dia(db, contrato, linea, tipo, cubre.cubre_desde, mover),
    )


def _sin_cupo(
    db: Session,
    contrato: Contrato,
    cubre: Cobertura,
    peludo: str,
    mover: Servicio | None = None,
) -> Motivo:
    """El cupo del mes o del ano de la cita se gasto: en otro periodo puede haber (`mover`, si es
    una cita que ya existe). Lo que lee el equipo, decidido con el usuario el 2026-12-25."""
    por = "mes" if cubre.periodo == PeriodoCupo.MENSUAL else "año"
    return Motivo(
        f"{peludo} ya gastó el cupo de {cubre.nombre} {cubre.de_cuando()} "
        f"({cubre.cupo} por {por})",
        f"{peludo} ya usó lo que su plan incluye de {cubre.nombre} {cubre.cuando()} "
        f"({cubre.cupo} por {por}).",
        # Con un cupo de cero no lo hay en ninguna fecha.
        por_fecha="cupo" if cubre.cupo else None,
        desde=cobertura.vuelve_a_haber(db, contrato, cubre, mover),
    )


# --- 6.1 Servicios de la familia en un rango: utilizados y pendientes -------------------------

# Lo que todavia va a ocurrir o espera una decision. Completado es lo utilizado; cancelado,
# ninguna de las dos.
PENDIENTES = (
    EstadoServicio.SOLICITADO,
    EstadoServicio.PENDIENTE_AUTORIZACION,
    *PROGRAMADOS,
    EstadoServicio.EN_RUTA,
    EstadoServicio.EN_ATENCION,
    EstadoServicio.REPROGRAMADO,
)
# 6.6 Pendientes derivados de una atencion que siguen abiertos.
PENDIENTES_ATENCION_ABIERTOS = (
    EstadoPendiente.PENDIENTE_AUTORIZACION,
    EstadoPendiente.AUTORIZADO,
    EstadoPendiente.EN_GESTION,
)


@dataclass
class ResumenServicios:
    desde: date
    hasta: date
    utilizados: list[Servicio]
    pendientes: list[Servicio]
    cancelados: list[Servicio]
    pendientes_atencion: list[Pendiente]
    cupos: list[Cobertura]


def resumen(
    db: Session,
    familia: Familia,
    desde: date,
    hasta: date,
    mascota_id: UUID | None = None,
    incluir_cancelados: bool = False,
) -> ResumenServicios:
    """Servicios de la familia (o de una de sus mascotas) cuya fecha cae en el rango, en hora
    de Colombia: la programada o, si aun no la tiene, la de la solicitud. El cupo de cada
    beneficio se cuenta en su propio periodo en curso, no en el rango."""
    if hasta < desde:
        raise ReglaNegocio("La fecha final del rango es anterior a la inicial")
    inicio = _utc(datetime.combine(desde, time.min, ZONA_NEGOCIO))
    fin = _utc(datetime.combine(hasta, time.max, ZONA_NEGOCIO))
    fecha = func.coalesce(Servicio.programado_para, Servicio.created_at)
    consulta = select(Servicio).where(
        Servicio.familia_id == familia.id, fecha >= inicio, fecha <= fin
    )
    if mascota_id is not None:
        consulta = consulta.where(Servicio.mascota_id == mascota_id)
    servicios = list(db.scalars(consulta.order_by(fecha.desc(), Servicio.id)))

    abiertos = (
        select(Pendiente)
        .join(Servicio, Servicio.id == Pendiente.servicio_origen_id)
        .where(
            Servicio.familia_id == familia.id,
            Pendiente.estado.in_(PENDIENTES_ATENCION_ABIERTOS),
            Pendiente.created_at >= inicio,
            Pendiente.created_at <= fin,
        )
    )
    if mascota_id is not None:
        abiertos = abiertos.where(Servicio.mascota_id == mascota_id)

    cupos: list[Cobertura] = []
    contrato = contratos.contrato_vigente(db, familia.id)
    if contrato is not None:
        for linea in contratos.lineas(db, contrato):
            if mascota_id is None or linea.mascota_id == mascota_id:
                cupos += cobertura.del_plan(db, contrato, linea, hoy())
    return ResumenServicios(
        desde=desde,
        hasta=hasta,
        utilizados=[s for s in servicios if s.estado == EstadoServicio.COMPLETADO],
        pendientes=[s for s in servicios if s.estado in PENDIENTES],
        cancelados=(
            [s for s in servicios if s.estado == EstadoServicio.CANCELADO]
            if incluir_cancelados
            else []
        ),
        pendientes_atencion=list(db.scalars(abiertos.order_by(Pendiente.created_at, Pendiente.id))),
        cupos=cupos,
    )


# --- 6.5 Disponibilidad y agendamiento --------------------------------------------------


def _local(dt: datetime) -> datetime:
    return con_zona(dt).astimezone(ZONA_NEGOCIO)


def _entrada(dt: datetime) -> datetime:
    """Hora recibida del usuario: sin zona se entiende como hora de Colombia."""
    return dt.replace(tzinfo=ZONA_NEGOCIO) if dt.tzinfo is None else dt


def _utc(dt: datetime) -> datetime:
    """Todo instante se guarda y se compara en UTC; la agenda se piensa en hora local."""
    return con_zona(dt)


def entrada_utc(dt: datetime) -> datetime:
    """Hora recibida del usuario, en UTC: sin zona se entiende como hora de Colombia."""
    return _utc(_entrada(dt))


def _bloqueado(db: Session, dia: date, ciudad: str, modalidad: str) -> BloqueoAgenda | None:
    return db.scalar(
        select(BloqueoAgenda).where(
            BloqueoAgenda.fecha == dia,
            or_(BloqueoAgenda.ciudad.is_(None), BloqueoAgenda.ciudad == ciudad),
            or_(BloqueoAgenda.modalidad.is_(None), BloqueoAgenda.modalidad == modalidad),
        )
    )


def _franjas(db: Session, dia: date, ciudad: str, modalidad: str) -> list[Franja]:
    return list(
        db.scalars(
            select(Franja)
            .where(
                Franja.ciudad == ciudad,
                Franja.modalidad == modalidad,
                Franja.dia_semana == dia.weekday(),
                Franja.activa.is_(True),
            )
            .order_by(Franja.hora_inicio)
        )
    )


def _ocupados(
    db: Session, franja_id: UUID, inicio: datetime, fin: datetime, excluir: UUID | None = None
) -> int:
    stmt = (
        select(func.count())
        .select_from(Servicio)
        .where(
            Servicio.franja_id == franja_id,
            Servicio.estado.in_(OCUPAN_CUPO),
            and_(Servicio.programado_para < _utc(fin), Servicio.termina_en > _utc(inicio)),
        )
    )
    if excluir:
        stmt = stmt.where(Servicio.id != excluir)
    return int(db.scalar(stmt) or 0)


@dataclass
class Cupo:
    inicio: datetime
    fin: datetime
    disponibles: int


def disponibilidad(db: Session, dia: date, ciudad: str, tipo: TipoServicioCatalogo) -> list[Cupo]:
    """Los cupos del dia para una familia de `ciudad`; la consulta en la clinica, en la agenda de
    la clinica."""
    agenda = _agenda(db, ciudad, tipo.modalidad)
    if agenda is None:
        return []
    ciudad = agenda
    if _bloqueado(db, dia, ciudad, tipo.modalidad):
        return []
    duracion = timedelta(minutes=tipo.duracion_min)
    limite_pasado = ahora()
    cupos = []
    for franja in _franjas(db, dia, ciudad, tipo.modalidad):
        inicio = datetime.combine(dia, franja.hora_inicio, ZONA_NEGOCIO)
        cierre = datetime.combine(dia, franja.hora_fin, ZONA_NEGOCIO)
        while inicio + duracion <= cierre:
            if inicio > limite_pasado:
                libres = franja.capacidad - _ocupados(db, franja.id, inicio, inicio + duracion)
                cupos.append(Cupo(inicio, inicio + duracion, max(libres, 0)))
            inicio += duracion
    return cupos


def _reservar(
    db: Session,
    ciudad: str,
    tipo: TipoServicioCatalogo,
    inicio: datetime,
    excluir: UUID | None = None,
    *,
    con_cupo: bool = True,
) -> tuple[Franja, datetime]:
    """Valida que haya cupo real en [inicio, inicio+duracion] y bloquea la franja hasta el
    commit, para que dos agendamientos simultaneos no tomen el mismo cupo. Sin `con_cupo`, solo
    que la fecha sea una propuesta posible (dentro de una franja, ni pasada ni bloqueada): lo que
    espera autorizacion no toma el cupo (unidad 7)."""
    if tipo.modalidad == TipoServicio.ALIADA:
        # La cita la da la aliada (unidad 72b, parte 4): se emite su remision (`aliadas.emitir`).
        raise ReglaNegocio(f"{tipo.nombre} no se programa en una franja: se emite su remisión")
    local = _local(inicio)
    if local <= ahora():
        raise ReglaNegocio("No se puede agendar en el pasado")
    # La consulta en la clinica, en la agenda de la clinica (2026-12-08).
    agenda = _agenda(db, ciudad, tipo.modalidad)
    if agenda is None:
        sin_clinica = sin_la_clinica(db, ciudad)
        raise ReglaNegocio(
            sin_clinica.equipo if sin_clinica else "No hay agenda para ese tipo de servicio"
        )
    ciudad = agenda
    fin = local + timedelta(minutes=tipo.duracion_min)
    bloqueo = _bloqueado(db, local.date(), ciudad, tipo.modalidad)
    if bloqueo:
        raise ReglaNegocio(f"No hay atención ese día: {bloqueo.motivo}")
    for franja in _franjas(db, local.date(), ciudad, tipo.modalidad):
        dentro = franja.hora_inicio <= local.time() and fin.time() <= franja.hora_fin
        if dentro and fin.date() == local.date():
            if not con_cupo:
                return franja, fin
            bloqueada = db.get(Franja, franja.id, with_for_update=True, populate_existing=True)
            assert bloqueada is not None
            if _ocupados(db, bloqueada.id, local, fin, excluir) >= bloqueada.capacidad:
                raise ReglaNegocio("Ese horario ya no tiene cupo. Elige otro.")
            return bloqueada, fin
    raise ReglaNegocio("No hay agenda disponible para ese horario, ciudad y tipo de servicio")


def agendar(
    db: Session,
    *,
    familia: Familia,
    mascota: Mascota | None,
    tipo: TipoServicioCatalogo,
    inicio: datetime,
    observaciones: str | None = None,
    pendiente: Pendiente | None = None,
    familia_autorizo: AutorizacionFamilia | None = None,
    familia_no_hace_falta: bool = False,
    indicaciones: str | None = None,
) -> Servicio:
    """6.5 Con las autorizaciones que pide su tipo, toma el cupo y queda programado. Si falta
    alguna, la fecha queda como propuesta sin tomar el cupo y espera (problema de diseno 9,
    unidad 7). `familia_autorizo`, la de la familia si ya la dio (al agendar desde el panel
    despues de hablar con ella, en el portal, o la de su preventivo). `familia_no_hace_falta`, un
    preventivo que no la pide o que ya la tuvo en su visita sin medio registrado. Sin decir el
    peludo es del unico de la familia: sin el, el servicio no gastaba el cupo de nadie."""
    mascota = mascota or _el_unico_peludo(db, familia)
    servicio = _nuevo(
        familia,
        mascota,
        tipo,
        observaciones=observaciones,
        pendiente=pendiente,
        familia_no_hace_falta=familia_no_hace_falta,
    )
    servicio.indicaciones = indicaciones
    return _programar(db, servicio, familia, mascota, tipo, inicio, familia_autorizo)


def _nuevo(
    familia: Familia,
    mascota: Mascota | None,
    tipo: TipoServicioCatalogo,
    *,
    observaciones: str | None = None,
    pendiente: Pendiente | None = None,
    familia_no_hace_falta: bool = False,
) -> Servicio:
    return Servicio(
        familia_id=familia.id,
        mascota_id=mascota.id if mascota else None,
        tipo_codigo=tipo.codigo,
        tipo=tipo.modalidad,
        ciudad=familia.ciudad,
        requiere_autorizacion=tipo.requiere_autorizacion,
        pide_autorizacion_familia=tipo.autorizacion_familia and not familia_no_hace_falta,
        pendiente_origen_id=pendiente.id if pendiente else None,
        observaciones=observaciones,
        estado=EstadoServicio.SOLICITADO,
    )


def _programar(
    db: Session,
    servicio: Servicio,
    familia: Familia,
    mascota: Mascota | None,
    tipo: TipoServicioCatalogo,
    inicio: datetime,
    familia_autorizo: AutorizacionFamilia | None,
    actor_id: UUID | None = None,
) -> Servicio:
    """De `solicitado` a la agenda: tiene que ser elegible para esa fecha. Con las autorizaciones
    que pide su tipo, toma el cupo; sin ellas, la fecha queda como propuesta y espera."""
    inicio = _entrada(inicio)
    if mascota is not None:
        cobertura.tomar_turno(db, mascota.id)
    resultado = elegibilidad(db, familia, mascota, tipo, _utc(inicio))
    if not resultado.elegible:
        raise NoElegible(
            "No se puede agendar: " + "; ".join(resultado.motivos), resultado.para_la_familia
        )
    if familia_autorizo is not None and servicio.pide_autorizacion_familia:
        _registrar_familia(servicio, familia_autorizo)
    espera = bool(faltan_autorizaciones(servicio))
    franja, fin = _reservar(db, servicio.ciudad, tipo, inicio, con_cupo=not espera)
    servicio.programado_para = _utc(inicio)
    servicio.termina_en = _utc(fin)
    servicio.franja_id = franja.id
    db.add(servicio)
    db.flush()
    cambiar_estado(
        db,
        servicio,
        EstadoServicio.PENDIENTE_AUTORIZACION if espera else EstadoServicio.AGENDADO,
        actor_id=actor_id,
    )
    return servicio


def solicitar(
    db: Session,
    *,
    familia: Familia,
    mascota: Mascota,
    tipo: TipoServicioCatalogo,
    canal: MedioAutorizacion,
    por_id: UUID,
    observaciones: str | None = None,
    fecha: date | None = None,
) -> Servicio:
    """6.5-03 La solicitud (problema de diseno 14): el servicio se queda en `solicitado` (Pendiente,
    6.10-01), sin fecha, con su canal y quien la registro. Si no es elegible, se registra igual con
    los motivos, y el equipo la programa cuando lo sea o la rechaza. La regla `servicio_solicitado`
    le deja la tarea a Atencion. `fecha`, el dia para el que se pidio, si se eligio uno sin poder
    agendarlo: los motivos son los de ese dia, y el equipo lo lee en las observaciones."""
    if fecha is not None and fecha < hoy():
        raise ReglaNegocio("Esa fecha ya pasó")
    if familia.dada_de_baja_en is not None:
        raise ReglaNegocio("La familia está dada de baja")
    if mascota.familia_id != familia.id:
        raise ReglaNegocio("La mascota no pertenece a la familia")
    if not mascota.activa:
        raise ReglaNegocio(f"{mascota.nombre} está dada de baja")
    contrato = contratos.contrato_vigente(db, familia.id)
    if contrato is not None and all(
        linea.mascota_id != mascota.id for linea in contratos.lineas(db, contrato)
    ):
        raise ReglaNegocio(f"{mascota.nombre} no está afiliada: se afilia antes de pedir servicios")
    para = fin_del_dia(fecha) if fecha else None
    motivos = elegibilidad(db, familia, mascota, tipo, para).motivos
    if fecha is not None:
        para_cuando = f"La pidió para el {fecha_en_palabras(fecha)}."
        observaciones = f"{para_cuando} {observaciones}" if observaciones else para_cuando
    servicio = _nuevo(familia, mascota, tipo, observaciones=observaciones)
    servicio.canal = canal
    servicio.solicitado_por_id = por_id
    servicio.motivos_solicitud = motivos
    db.add(servicio)
    db.flush()
    # Nace en `solicitado`, sin transicion: el evento y las reglas salen aqui.
    publicar(
        db,
        EventoDominio(
            nombre=EVENTOS[EstadoServicio.SOLICITADO],
            datos={
                "servicio_id": str(servicio.id),
                "estado_anterior": None,
                "estado_nuevo": EstadoServicio.SOLICITADO.value,
                "actor_id": str(por_id),
            },
        ),
    )
    _disparadores(db, servicio, None, EstadoServicio.SOLICITADO)
    return servicio


def rechazar(db: Session, servicio: Servicio, motivo: str, usuario_id: UUID) -> Servicio:
    """6.10-09 La solicitud que TIMU no cubre se cierra en No autorizado con su motivo (decidido
    con el usuario el 2026-12-14); la que la familia retira se cancela."""
    if servicio.estado != EstadoServicio.SOLICITADO:
        raise ReglaNegocio("Solo se rechaza una solicitud")
    if not motivo or not motivo.strip():
        raise ReglaNegocio("Indique el motivo")
    return cambiar_estado(
        db, servicio, EstadoServicio.NO_AUTORIZADO, motivo.strip()[:255], actor_id=usuario_id
    )


def faltan_autorizaciones(servicio: Servicio) -> list[str]:
    """6.5-11 Las autorizaciones que pide el servicio y aun no tiene: `profesional`, `familia`."""
    faltan = []
    if servicio.requiere_autorizacion and not servicio.autorizado:
        faltan.append("profesional")
    if servicio.pide_autorizacion_familia and servicio.familia_autorizo_en is None:
        faltan.append("familia")
    return faltan


def _registrar_familia(servicio: Servicio, autorizacion: AutorizacionFamilia) -> None:
    servicio.familia_autorizo_medio = autorizacion.medio
    servicio.familia_autorizo_por_id = autorizacion.por_id
    servicio.familia_autorizo_en = autorizacion.en or ahora()


SIN_CUPO_AL_AUTORIZAR = "autorizado_sin_cupo"


def _al_autorizar(db: Session, servicio: Servicio, actor_id: UUID | None) -> None:
    """Con la ultima autorizacion, el servicio pasa a `autorizado` y se programa en su fecha
    propuesta si todavia cabe. Si no (sin cupo, en el pasado o un dia bloqueado), se queda
    autorizado con una tarea para que Atencion lo programe en otra fecha (decidido con el usuario
    el 2026-12-11)."""
    if servicio.estado != EstadoServicio.PENDIENTE_AUTORIZACION or faltan_autorizaciones(servicio):
        return
    cambiar_estado(db, servicio, EstadoServicio.AUTORIZADO, actor_id=actor_id)
    tipo = tipo_servicio(db, servicio.tipo_codigo)
    assert servicio.programado_para is not None
    familia = db.get(Familia, servicio.familia_id)
    assert familia is not None
    mascota = db.get(Mascota, servicio.mascota_id) if servicio.mascota_id else None
    if mascota is not None:
        cobertura.tomar_turno(db, mascota.id)
    try:
        # Lo que esperaba no gastaba el cupo del plan (unidad 8a): si ya se agoto, no se programa.
        resultado = elegibilidad(db, familia, mascota, tipo, servicio.programado_para)
        if not resultado.elegible:
            raise NoElegible("; ".join(resultado.motivos), resultado.para_la_familia)
        with db.begin_nested():
            franja, fin = _reservar(
                db, servicio.ciudad, tipo, servicio.programado_para, excluir=servicio.id
            )
    except ReglaNegocio as e:
        propuesta = momento_en_palabras(servicio.programado_para)
        tareas.crear(
            db,
            titulo="Programar el servicio autorizado: su fecha ya no se puede",
            area="servicio_cliente",
            prioridad="alta",
            vence_en_dias=0,
            descripcion=(
                f"Se autorizó, pero su fecha propuesta ({propuesta}) ya no se puede: "
                f"{con_punto(str(e))} "
                "Acuerda otra con la familia y prográmalo."
            ),
            familia_id=servicio.familia_id,
            servicio_id=servicio.id,
            origen=SIN_CUPO_AL_AUTORIZAR,
            clave=f"{SIN_CUPO_AL_AUTORIZAR}:{servicio.id}",
        )
        return
    servicio.franja_id = franja.id
    servicio.termina_en = _utc(fin)
    cambiar_estado(db, servicio, EstadoServicio.AGENDADO, actor_id=actor_id)


def programar(
    db: Session,
    servicio: Servicio,
    inicio: datetime,
    usuario_id: UUID,
    familia_autorizo: AutorizacionFamilia | None = None,
    indicaciones: str | None = None,
) -> Servicio:
    """Una solicitud (6.5-03), con la autorizacion de la familia si ya la dio; o lo autorizado
    cuya fecha propuesta ya no se podia, en otra fecha con cupo. Las dos tienen que ser elegibles
    para esa fecha, y su tarea se cierra."""
    tipo = tipo_servicio(db, servicio.tipo_codigo)
    familia = db.get(Familia, servicio.familia_id)
    assert familia is not None
    mascota = db.get(Mascota, servicio.mascota_id) if servicio.mascota_id else None
    if indicaciones is not None:
        servicio.indicaciones = indicaciones
    if servicio.estado == EstadoServicio.SOLICITADO:
        return _programar(
            db, servicio, familia, mascota, tipo, inicio, familia_autorizo, usuario_id
        )
    if servicio.estado != EstadoServicio.AUTORIZADO:
        raise ReglaNegocio("Solo se programa una solicitud o un servicio autorizado")
    inicio = _entrada(inicio)
    # Lo autorizado no gasta el cupo del plan hasta programarse (unidad 8a): se mira ahora.
    if mascota is not None:
        cobertura.tomar_turno(db, mascota.id)
    resultado = elegibilidad(db, familia, mascota, tipo, _utc(inicio))
    if not resultado.elegible:
        raise NoElegible(
            "No se puede agendar: " + "; ".join(resultado.motivos), resultado.para_la_familia
        )
    franja, fin = _reservar(db, servicio.ciudad, tipo, inicio, excluir=servicio.id)
    servicio.programado_para = _utc(inicio)
    servicio.termina_en = _utc(fin)
    servicio.franja_id = franja.id
    cambiar_estado(db, servicio, EstadoServicio.AGENDADO, actor_id=usuario_id)
    tareas.cerrar_las_de_servicios(db, [servicio.id], "Se cerró sola: el servicio se programó")
    return servicio


def autorizacion_familia(
    db: Session,
    servicio: Servicio,
    *,
    aprobado: bool,
    medio: str,
    usuario_id: UUID,
    motivo: str | None = None,
) -> Servicio:
    """6.5-11 Registra la respuesta de la familia, con quien la tomo y por que medio. Si dice
    que no, el servicio queda No autorizado con su motivo (6.10-09)."""
    if not servicio.pide_autorizacion_familia:
        raise ReglaNegocio("Este servicio no pide la autorizacion de la familia")
    if servicio.estado != EstadoServicio.PENDIENTE_AUTORIZACION:
        raise ReglaNegocio("El servicio no esta esperando autorizacion")
    if servicio.familia_autorizo_en is not None:
        raise ReglaNegocio("La familia ya lo autorizo")
    if not aprobado:
        if not motivo:
            raise ReglaNegocio("Indique por que la familia no lo autorizo")
        return no_autorizar(db, servicio, f"{motivo}"[:255], usuario_id)
    _registrar_familia(servicio, AutorizacionFamilia(medio=medio, por_id=usuario_id))
    db.flush()
    _al_autorizar(db, servicio, usuario_id)
    db.flush()
    return servicio


def no_autorizar(db: Session, servicio: Servicio, motivo: str, usuario_id: UUID) -> Servicio:
    """6.10-09 Lo que espera autorizacion y no se autoriza (la familia o el profesional) se cierra
    con su motivo; sus tareas se cierran."""
    if servicio.estado != EstadoServicio.PENDIENTE_AUTORIZACION:
        raise ReglaNegocio("El servicio no esta esperando autorizacion")
    if not motivo or not motivo.strip():
        raise ReglaNegocio("Indique el motivo")
    cambiar_estado(db, servicio, EstadoServicio.NO_AUTORIZADO, motivo[:255], actor_id=usuario_id)
    tareas.cerrar_las_de_servicios(db, [servicio.id], f"Se cerró sola: no se autorizó ({motivo})")
    return servicio


def lo_sigue_su_remision(servicio: Servicio) -> bool:
    """Lo remitido a una clinica aliada lo cierra ella al reportar la atencion, o se anula en
    Aliadas. Cambiarlo suelto dejaba viva la remision, y al reportarla fallaba."""
    return servicio.tipo == TipoServicio.ALIADA and servicio.estado != EstadoServicio.SOLICITADO


def por_que_no_se_confirma(servicio: Servicio) -> str | None:
    """Por que no se puede confirmar ahora, o None. Una remision no: la cita la da la aliada."""
    if servicio.tipo == TipoServicio.ALIADA:
        return "La cita de una clinica aliada no se confirma aqui"
    if servicio.estado != EstadoServicio.AGENDADO or servicio.programado_para is None:
        return "Solo se confirma un servicio programado"
    if con_zona(servicio.programado_para) <= ahora():
        return "La hora de la cita ya paso"
    return None


def confirmar(
    db: Session,
    servicio: Servicio,
    *,
    medio: MedioAutorizacion,
    por_id: UUID | None,
    visto: datetime | None = None,
) -> Servicio:
    """6.5-13 y 6.10-05 La familia confirma la cita programada (problema de diseno 2): en el portal
    o al equipo, que registra su respuesta. Ya confirmada, no hace nada: conserva el primero que
    la confirmo. Sin confirmar, la visita no se cae. `visto`, la fecha que tenia delante quien lo
    registra: si otro la movio, no confirma la nueva."""
    if visto is not None and (
        servicio.programado_para is None or con_zona(servicio.programado_para) != con_zona(visto)
    ):
        raise Conflicto("La cita cambió de fecha mientras la mirabas. Revisa la nueva.")
    if servicio.estado == EstadoServicio.CONFIRMADO:
        return servicio
    por_que = por_que_no_se_confirma(servicio)
    if por_que is not None:
        raise ReglaNegocio(por_que)
    servicio.confirmado_en = ahora()
    servicio.confirmado_por_id = por_id
    servicio.confirmado_medio = medio
    return cambiar_estado(db, servicio, EstadoServicio.CONFIRMADO, actor_id=por_id)


def poner_indicaciones(db: Session, servicio: Servicio, indicaciones: str | None) -> Servicio:
    """Lo que la familia debe saber de su cita, mientras la cita siga abierta."""
    if servicio.estado not in SIN_EMPEZAR:
        raise ReglaNegocio("El servicio ya empezo o esta cerrado: sus indicaciones no cambian")
    servicio.indicaciones = indicaciones
    db.flush()
    return servicio


# Lo que cabe en `servicios.motivo_estado`.
LARGO_MOTIVO = 255


def _de_quien_gasta(db: Session, servicio: Servicio) -> UUID | None:
    """El peludo de la cita o, si no lo dice, el unico de la familia."""
    contrato = contratos.contrato_vigente(db, servicio.familia_id)
    linea = _linea(db, contrato, servicio.mascota_id) if contrato else None
    return linea.mascota_id if linea else None


def reprogramar(
    db: Session,
    servicio: Servicio,
    nuevo_inicio: datetime,
    motivo: str,
    *,
    aunque_sin_cupo: bool = False,
) -> Servicio:
    """La cita, en otra fecha que su plan cubra (`al_mover`). Movida sin cupo, queda escrito con el
    motivo en la auditoria."""
    nuevo_inicio = _entrada(nuevo_inicio)
    tipo = tipo_servicio(db, servicio.tipo_codigo)
    if (peludo := _de_quien_gasta(db, servicio)) is not None:
        cobertura.tomar_turno(db, peludo)
    mover = al_mover(db, servicio, _utc(nuevo_inicio))
    if mover.impide is not None:
        if not (mover.sin_cupo and aunque_sin_cupo):
            raise NoElegible(
                f"No se puede reprogramar: {mover.impide.equipo}", [mover.impide.familia]
            )
        assert mover.gasta is not None
        nota = f" (sin cupo {mover.gasta.de_cuando()})"
        motivo = motivo[: LARGO_MOTIVO - len(nota)] + nota
    franja, fin = _reservar(db, servicio.ciudad, tipo, nuevo_inicio, excluir=servicio.id)
    cambiar_estado(db, servicio, EstadoServicio.REPROGRAMADO, motivo)
    # Lo que la familia confirmo era la fecha anterior: la nueva se confirma otra vez (unidad 9b).
    servicio.confirmado_en = servicio.confirmado_por_id = servicio.confirmado_medio = None
    servicio.aviso_confirmacion_en = servicio.aviso_confirmacion_mensaje_id = None
    servicio.llegada_desde = servicio.llegada_hasta = servicio.franja_dicha_en = None
    servicio.atiende_nombre = None
    servicio.programado_para = _utc(nuevo_inicio)
    servicio.termina_en = _utc(fin)
    servicio.franja_id = franja.id
    # Reprogramado solo sale a agendado; si faltaba autorizacion (lo agendado antes de la unidad
    # 7 que la sigue esperando), se sigue exigiendo antes de pasar a ruta o atencion.
    cambiar_estado(db, servicio, EstadoServicio.AGENDADO)
    return servicio


@dataclass(frozen=True)
class AlMover:
    """6.5-06 Lo que pasa con el plan si una cita se mueve a otra fecha (decidido con el usuario el
    2026-12-25)."""

    # Por que ese dia no la cubre, si no la cubre.
    impide: Motivo | None = None
    # El mes o el ano en que gastaria un cupo, si no es el que ya gasta, y el que dejaria libre.
    gasta: Cobertura | None = None
    libera: Cobertura | None = None

    @property
    def sin_cupo(self) -> bool:
        """Lo impide solo el cupo: el equipo puede moverla diciendolo."""
        return self.impide is not None and self.gasta is not None

    @property
    def aviso(self) -> str | None:
        """Lo que lee el equipo antes de moverla: una cita gasta el mes en que cae."""
        if self.impide is not None:
            aviso = con_punto(self.impide.equipo)
            if self.gasta is not None:
                periodo = "ese mes" if self.gasta.periodo == PeriodoCupo.MENSUAL else "ese año"
                aviso += f" Si la mueves aquí, tendrá {self.gasta.usados + 1} {periodo}."
            return aviso
        if self.gasta is None:
            return None
        libera = f" y libera uno {self.libera.de_cuando()}" if self.libera else ""
        return f"Gasta un cupo {self.gasta.de_cuando()}{libera}."


def al_mover(db: Session, servicio: Servicio, para: datetime) -> AlMover:
    """Sin cobertura ese dia, o en carencia, no se mueve. A otro mes u otro ano sin cupo, la familia
    no la mueve y el equipo si, diciendolo. Dentro del mismo periodo no gasta otro uso, y el cupo no
    se mira."""
    contrato = contratos.contrato_vigente(db, servicio.familia_id)
    linea = _linea(db, contrato, servicio.mascota_id) if contrato else None
    if contrato is None or linea is None:
        return AlMover()  # sin plan no quedan citas: la baja y el retiro las cancelan
    if (sin_cobertura := _sin_cobertura(db, contrato, para)) is not None:
        return AlMover(impide=sin_cobertura)
    tipo = tipo_servicio(db, servicio.tipo_codigo)
    gasta = cobertura.del_tipo(db, contrato, linea, tipo, _local(para).date())
    if gasta is not None and gasta.empieza is not None:
        peludo = _nombre_del_peludo(db, linea.mascota_id)
        return AlMover(impide=_en_carencia(db, contrato, linea, tipo, gasta, peludo, servicio))
    if gasta is None or gasta.cupo is None or cobertura.ya_cuenta(servicio, gasta):
        return AlMover()
    if gasta.agotada:
        peludo = _nombre_del_peludo(db, linea.mascota_id)
        return AlMover(impide=_sin_cupo(db, contrato, gasta, peludo, servicio), gasta=gasta)
    libera = None
    if servicio.programado_para is not None:
        dia = _local(servicio.programado_para).date()
        libera = cobertura.del_tipo(db, contrato, linea, tipo, dia)
    if libera is not None and not cobertura.ya_cuenta(servicio, libera):
        libera = None
    return AlMover(gasta=gasta, libera=libera)


# --- 6.10 Estados con disparadores -------------------------------------------------------


# --- El aviso a la familia cuando el equipo cancela (unidad 8b-2) ----------------------------
# Decidido con el usuario el 2026-12-15: plantilla propia, solo cuando cancela el equipo desde el
# panel y lo pide, con el titular, el peludo, el servicio y la fecha (el motivo no: lo escribe el
# equipo para el equipo). El portal, la baja, el retiro de un peludo y la remision cancelan por
# `cambiar_estado` y no pasan por aqui: tienen su aviso o no lo piden.

PLANTILLA_CANCELADO = declarar_plantilla(
    "servicio_cancelado",
    "Servicio cancelado",
    "el aviso a la familia de que el equipo canceló una cita con fecha",
)

# Lo que tiene fecha y aun no se atiende: en atencion el profesional ya esta con la familia.
_SE_AVISA_AL_CANCELAR = {
    EstadoServicio.PENDIENTE_AUTORIZACION,
    EstadoServicio.AUTORIZADO,
    *PROGRAMADOS,
    EstadoServicio.EN_RUTA,
    EstadoServicio.REPROGRAMADO,
}


@dataclass
class AvisoAlCancelar:
    """Lo que el panel dice antes de cancelar: si el aviso aplica (fecha y sin atender), si sale
    hoy y, si no, por que (`comunicaciones.por_que_no_sale`). `reglas`, los nombres de las de
    Administracion que le escriben a la familia al cancelar (IP-32): salen aunque el equipo no
    marque la casilla, tambien en una solicitud."""

    aplica: bool
    puede: bool = False
    por_que: str | None = None
    reglas: list[str] = field(default_factory=list)


def aviso_al_cancelar(db: Session, servicio: Servicio) -> AvisoAlCancelar:
    avisan = _reglas_que_avisan(db, servicio, EstadoServicio.CANCELADO)
    if servicio.programado_para is None or servicio.estado not in _SE_AVISA_AL_CANCELAR:
        return AvisoAlCancelar(aplica=False, reglas=avisan)
    por_que = comunicaciones.por_que_no_sale(db, PLANTILLA_CANCELADO)
    return AvisoAlCancelar(aplica=True, puede=por_que is None, por_que=por_que, reglas=avisan)


def _reglas_que_avisan(db: Session, servicio: Servicio, destino: EstadoServicio) -> list[str]:
    """Las reglas que le escribirian a la familia al pasar a `destino`, si su mensaje sale hoy. Una
    con una plantilla que pide otras variables no sale: `_disparadores` manda siempre dos."""
    contexto = _contexto(db, servicio, EstadoServicio(servicio.estado), destino)
    avisan = []
    for r in reglas.evaluar(db, contexto):
        if r.accion["tipo"] != "notificar":
            continue
        plantilla = r.accion["plantilla"]
        vigente = comunicaciones.plantilla_vigente(db, plantilla)
        if (
            vigente is not None
            and len(vigente.variables) == VARIABLES_DE_UNA_REGLA
            and comunicaciones.por_que_no_sale(db, plantilla) is None
        ):
            avisan.append(r.nombre)
    return avisan


def cancelar_desde_el_panel(
    db: Session, servicio: Servicio, motivo: str | None, *, avisar_familia: bool
) -> Servicio:
    """Cancela y, si el equipo lo pide y puede salir, avisa a la familia. Lo que se puede se mira
    antes: cancelado, el servicio ya no lo admite. Si deja de poder entre abrir el modal y
    confirmar, se cancela igual sin aviso."""
    aviso = aviso_al_cancelar(db, servicio)
    cambiar_estado(db, servicio, EstadoServicio.CANCELADO, motivo)
    if avisar_familia and aviso.puede:
        _avisar_cancelacion(db, servicio)
    return servicio


def _avisar_cancelacion(db: Session, servicio: Servicio) -> None:
    familia = db.get(Familia, servicio.familia_id)
    assert familia is not None and servicio.programado_para is not None
    mascota = db.get(Mascota, servicio.mascota_id) if servicio.mascota_id else None
    tipo = db.scalar(
        select(TipoServicioCatalogo).where(TipoServicioCatalogo.codigo == servicio.tipo_codigo)
    )
    variables = [
        familia.titular_nombre,
        mascota.nombre if mascota else "tu peludo",
        tipo.nombre if tipo else servicio.tipo_codigo,
        cita_en_palabras(servicio.programado_para),
    ]
    try:
        with db.begin_nested():
            comunicaciones.encolar_plantilla(
                db,
                telefono=familia.telefono,
                plantilla=PLANTILLA_CANCELADO,
                variables=variables,
                familia_id=familia.id,
            )
    except ReglaNegocio as e:
        # La cancelacion vale sin el aviso: queda en el registro, como el rechazo de afiliacion.
        logger.error("Aviso de cancelacion sin enviar", servicio_id=str(servicio.id), error=str(e))


def cambiar_estado(
    db: Session,
    servicio: Servicio,
    destino: EstadoServicio,
    motivo: str | None = None,
    *,
    actor_id: UUID | None = None,
) -> Servicio:
    """Valida la transicion (6.10) y sus requisitos, la registra (auditoria) y ejecuta las
    reglas `servicio.transicion` (tareas y mensajes)."""
    anterior = EstadoServicio(servicio.estado)
    try:
        transicionar(anterior, destino)
    except TransicionInvalida as e:
        # Con las palabras del panel (unidad 9d): se ve tal cual, con la ficha desactualizada.
        de, a = (motor.estado_en_palabras(e) for e in (anterior, destino))
        raise ReglaNegocio(f"No se puede pasar de {de} a {a}") from e
    if destino in (EstadoServicio.EN_RUTA, EstadoServicio.EN_ATENCION):
        if faltan_autorizaciones(servicio):
            raise ReglaNegocio("El servicio requiere autorizacion registrada antes de atenderse")
    if destino == EstadoServicio.COMPLETADO:
        faltantes = pasos_faltantes(db, servicio)
        if faltantes:
            raise ReglaNegocio("Faltan pasos obligatorios: " + ", ".join(faltantes))
    if destino in (EstadoServicio.CANCELADO, EstadoServicio.REPROGRAMADO) and not motivo:
        raise ReglaNegocio("Indique el motivo")
    # `aplicar` cambia el estado y deja el evento servicio.<estado> en el outbox (6.10).
    aplicar(db, servicio, destino, actor_id=actor_id)
    servicio.motivo_estado = motivo
    db.flush()
    if anterior == EstadoServicio.SOLICITADO:
        # La solicitud se resolvio (unidad 8a): su tarea se cierra antes de que las reglas del
        # estado nuevo dejen las suyas.
        remitida = destino == EstadoServicio.AGENDADO and servicio.tipo == TipoServicio.ALIADA
        como = "se remitió a una clínica aliada" if remitida else _RESUELTA[destino]
        tareas.cerrar_las_de_servicios(db, [servicio.id], f"Se cerró sola: la solicitud {como}")
    elif anterior == EstadoServicio.AUTORIZADO and destino == EstadoServicio.CANCELADO:
        # Cancelado, ya no hay que acordar otra fecha: la tarea de `_al_autorizar` se cierra
        # (revisor de diseno de la 8d-3, 2026-12-17).
        tareas.cerrar_las_de_servicios(
            db, [servicio.id], "Se cerró sola: el servicio autorizado se canceló"
        )
    faltan = [d for d in SIGUEN_AL_SERVICIO if d not in _al_cambiar_estado]
    if faltan:
        # Sin preventivos, completar una vacuna dejaria su preventivo sin aplicar; sin rutas,
        # un servicio cancelado se seguiria visitando. Ninguno de los dos avisaria.
        raise RuntimeError(
            f"servicios sin conectar: falta conectar_al_cambiar_estado() de {', '.join(faltan)}"
        )
    for dominio in SIGUEN_AL_SERVICIO:
        _al_cambiar_estado[dominio](db, servicio, anterior, destino)
    _disparadores(db, servicio, anterior, destino)
    return servicio


# --- Lo que sigue al servicio en otro dominio ---------------------------------------------------
# preventivos (agenda sus visitas) y rutas (las recorre) importan servicios, asi que servicios no
# puede importarlos: cada uno le conecta, al importar su service.py (que la API y el worker
# cargan siempre), lo que hace cuando un servicio cambia de estado. Preventivos, cuando su
# visita se autoriza, se completa o se cancela; rutas, cuando se cancela una de sus paradas.
AlCambiarEstado = Callable[[Session, Servicio, EstadoServicio, EstadoServicio], None]

# Quienes siguen al servicio, en el orden en que actuan. Sin uno, cambiar_estado falla.
SIGUEN_AL_SERVICIO = ("preventivos", "rutas")

_al_cambiar_estado: dict[str, AlCambiarEstado] = {}


def conectar_al_cambiar_estado(dominio: str, seguir: AlCambiarEstado) -> None:
    if dominio not in SIGUEN_AL_SERVICIO:
        raise ValueError(f"{dominio} no esta entre los que siguen al servicio")
    _al_cambiar_estado[dominio] = seguir


# Problema de diseno 1: al cancelarse el contrato, lo que no ha empezado se cancela y lo que esta
# en curso no se toca: se avisa a Administracion (area de operaciones) para que decida.
SIN_EMPEZAR = (
    EstadoServicio.SOLICITADO,
    EstadoServicio.PENDIENTE_AUTORIZACION,
    EstadoServicio.AUTORIZADO,
    *PROGRAMADOS,
    EstadoServicio.REPROGRAMADO,
)
EN_CURSO = (EstadoServicio.EN_RUTA, EstadoServicio.EN_ATENCION)


def _cortar(
    db: Session,
    de: ColumnElement[bool],
    *,
    motivo_estado: str,
    titulo: str,
    descripcion: str,
    origen: str,
    clave: str,
    contrato_id: UUID | None = None,
) -> list[UUID]:
    """Lo que no ha empezado de `de` se cancela con su motivo (y sale de su ruta,
    `rutas._seguir_servicio`), y lo que esta en ruta o en atencion deja una tarea a
    Administracion para que decida. Lo de una clinica aliada lo sigue su remision (aliadas), salvo
    la solicitud, que aun no la tiene.
    Devuelve los cancelados."""
    abiertos = db.scalars(
        select(Servicio)
        .where(
            de,
            Servicio.estado.in_(SIN_EMPEZAR + EN_CURSO),
            or_(
                Servicio.tipo != TipoServicio.ALIADA,
                Servicio.estado == EstadoServicio.SOLICITADO,
            ),
        )
        .order_by(Servicio.id)
    ).all()
    cancelados = []
    for servicio in abiertos:
        if servicio.estado in EN_CURSO:
            tareas.crear(
                db,
                titulo=titulo,
                area="operaciones",
                prioridad="alta",
                vence_en_dias=0,
                descripcion=descripcion,
                familia_id=servicio.familia_id,
                servicio_id=servicio.id,
                contrato_id=contrato_id,
                origen=origen,
                clave=f"{clave}:{servicio.id}",
            )
        else:
            cambiar_estado(db, servicio, EstadoServicio.CANCELADO, motivo_estado[:255])
            cancelados.append(servicio.id)
    return cancelados


def _seguir_cancelacion(db: Session, contrato: Contrato, motivo: str) -> None:
    """6.23-07 Un contrato cancelado no deja visitas por hacer (`_cortar`). Lo de una clinica
    aliada lo sigue aliadas: corta la vigencia de la remision, lo atendido hasta ese dia se
    sigue reportando (decidido con el usuario el 2026-11-16) y, si no se usa, el proceso diario
    la vence y cancela su servicio. Sus tareas las cierra la cancelacion, todas las de la
    familia."""
    _cortar(
        db,
        Servicio.familia_id == contrato.familia_id,
        motivo_estado=f"Se canceló el contrato: {motivo}",
        titulo="Servicio en curso de un contrato cancelado: decidir si se termina",
        descripcion=(
            f"Se canceló el contrato de la familia ({motivo}) con este servicio en curso. "
            "No se canceló solo."
        ),
        origen="contrato_cancelado",
        clave=f"contrato_cancelado:{contrato.id}",
        contrato_id=contrato.id,
    )


def _seguir_retiro(db: Session, mascota_id: UUID, motivo: str) -> None:
    """6.23-06 El peludo que sale del contrato no deja visitas por hacer: lo mismo que al
    cancelar, solo con lo suyo (problema de diseno 1, unidad 5). La familia sigue afiliada, asi
    que solo se cierran las tareas de sus servicios cancelados; las demas siguen."""
    mascota = db.get(Mascota, mascota_id)
    assert mascota is not None
    cancelados = _cortar(
        db,
        Servicio.mascota_id == mascota_id,
        motivo_estado=f"Se retiró el peludo: {motivo}",
        titulo="Servicio en curso de un peludo retirado: decidir si se termina",
        descripcion=(
            f"Se retiró a {mascota.nombre} del contrato ({motivo}) con este servicio en curso. "
            "No se canceló solo."
        ),
        origen="peludo_retirado",
        clave=f"peludo_retirado:{mascota_id}",
    )
    tareas.cerrar_las_de_servicios(db, cancelados, f"Se cerró sola: se retiró el peludo ({motivo})")


cartera.conectar_al_cancelar("servicios", _seguir_cancelacion)
contratos.conectar_al_retirar("servicios", _seguir_retiro)


_RESUELTA = {
    EstadoServicio.AGENDADO: "se programó",
    EstadoServicio.PENDIENTE_AUTORIZACION: "se programó y espera su autorización",
    EstadoServicio.NO_AUTORIZADO: "no se autorizó",
    EstadoServicio.CANCELADO: "se canceló",
}


# El titular y la fecha de la cita: lo que una regla `servicio.transicion` le pasa a su plantilla.
VARIABLES_DE_UNA_REGLA = 2


def _contexto(
    db: Session, servicio: Servicio, anterior: EstadoServicio | None, destino: EstadoServicio
) -> ServicioTransicion:
    familia = db.get(Familia, servicio.familia_id)
    assert familia is not None
    faltan = faltan_autorizaciones(servicio)
    return ServicioTransicion(
        estado_anterior=anterior.value if anterior else "",
        estado_nuevo=destino.value,
        servicio=DelServicio(tipo=servicio.tipo_codigo, modalidad=servicio.tipo),
        familia=DeLaFamilia(ciudad=familia.ciudad, estado=familia.estado),
        falta_autorizacion_profesional="profesional" in faltan,
        falta_autorizacion_familia="familia" in faltan,
    )


def _disparadores(
    db: Session, servicio: Servicio, anterior: EstadoServicio | None, destino: EstadoServicio
) -> None:
    """Las reglas `servicio.transicion`. Sin `anterior`, el servicio acaba de nacer en `destino`
    (una solicitud)."""
    familia = db.get(Familia, servicio.familia_id)
    assert familia is not None
    for r in reglas.evaluar(db, _contexto(db, servicio, anterior, destino)):
        if r.accion["tipo"] == "tarea":
            tareas.desde_accion(
                db,
                r.accion,
                r.regla,
                familia_id=familia.id,
                servicio_id=servicio.id,
            )
        elif r.accion["tipo"] == "notificar":
            fecha = (
                f"{_local(servicio.programado_para):%d/%m/%Y %I:%M %p}"
                if servicio.programado_para
                else ""
            )
            try:
                comunicaciones.encolar_plantilla(
                    db,
                    telefono=familia.telefono,
                    plantilla=r.accion["plantilla"],
                    variables=[familia.titular_nombre, fecha],
                    familia_id=familia.id,
                )
            except ReglaNegocio as e:
                logger.error("Disparador %s sin enviar: %s", r.regla, e)


def autorizar(db: Session, servicio: Servicio, usuario_id: UUID) -> Servicio:
    """6.5-08 y 6.5-11 La autorizacion del profesional, con quien y cuando. Si era la ultima que
    faltaba, el servicio pasa por `autorizado` (6.10-03) y se programa si cabe."""
    if not servicio.requiere_autorizacion:
        raise ReglaNegocio("El servicio no requiere autorizacion")
    if servicio.autorizado:
        return servicio
    servicio.autorizado = True
    servicio.autorizado_por_id = usuario_id
    servicio.autorizado_en = ahora()
    db.flush()
    _al_autorizar(db, servicio, usuario_id)
    db.flush()
    return servicio


# --- 6.5 Pasos configurables ------------------------------------------------------------


def pasos_faltantes(db: Session, servicio: Servicio) -> list[str]:
    tipo = tipo_servicio(db, servicio.tipo_codigo)
    hechos = set(
        db.scalars(select(ServicioPaso.paso_codigo).where(ServicioPaso.servicio_id == servicio.id))
    )
    return [p["nombre"] for p in tipo.pasos if p.get("obligatorio") and p["codigo"] not in hechos]


def completar_paso(
    db: Session,
    servicio: Servicio,
    paso_codigo: str,
    datos: dict[str, Any],
    usuario_id: UUID,
) -> ServicioPaso:
    if servicio.estado != EstadoServicio.EN_ATENCION:
        raise ReglaNegocio("Los pasos se registran durante la atencion")
    tipo = tipo_servicio(db, servicio.tipo_codigo)
    paso = next((p for p in tipo.pasos if p["codigo"] == paso_codigo), None)
    if paso is None:
        raise NoEncontrado(f"El tipo {tipo.nombre} no tiene el paso '{paso_codigo}'")
    faltantes = [c for c in paso.get("campos", []) if not datos.get(c)]
    if faltantes:
        raise ReglaNegocio(f"El paso {paso['nombre']} requiere: {', '.join(faltantes)}")
    datos = dict(datos)
    for opcional in paso.get("opcionales", []):
        valor = datos.get(opcional["campo"])
        if valor in (None, ""):
            datos.pop(opcional["campo"], None)
        elif opcional.get("numerico"):
            try:
                cifra = float(str(valor).replace(",", "."))
            except ValueError:
                raise ReglaNegocio(f"{opcional['nombre']} debe ser una cifra") from None
            if not 0 < cifra < 150:
                raise ReglaNegocio(f"{opcional['nombre']} no es un valor posible")
            datos[opcional["campo"]] = cifra
    existente = db.scalar(
        select(ServicioPaso).where(
            ServicioPaso.servicio_id == servicio.id, ServicioPaso.paso_codigo == paso_codigo
        )
    )
    if existente:
        existente.datos = datos
        existente.completado_por_id = usuario_id
        db.flush()
        return existente
    registro = ServicioPaso(
        servicio_id=servicio.id, paso_codigo=paso_codigo, datos=datos, completado_por_id=usuario_id
    )
    db.add(registro)
    db.flush()
    return registro


# --- 6.6 Pendientes ---------------------------------------------------------------------

_SIGUIENTE_PENDIENTE = {
    EstadoPendiente.AUTORIZADO: (EstadoPendiente.EN_GESTION, EstadoPendiente.RESUELTO),
    EstadoPendiente.EN_GESTION: (EstadoPendiente.RESUELTO,),
}


def crear_pendiente(
    db: Session, servicio: Servicio, descripcion: str, requiere_autorizacion: bool
) -> Pendiente:
    pendiente = Pendiente(
        servicio_origen_id=servicio.id,
        descripcion=descripcion,
        requiere_autorizacion=requiere_autorizacion,
        estado=(
            EstadoPendiente.PENDIENTE_AUTORIZACION
            if requiere_autorizacion
            else EstadoPendiente.AUTORIZADO
        ),
    )
    db.add(pendiente)
    db.flush()
    return pendiente


def pendientes(
    db: Session, *, estado: str | None = None, servicio_id: UUID | None = None
) -> list[Pendiente]:
    """6.6 Los pendientes de las atenciones. Los de un servicio, todos: son su historia en la
    ficha. Sin servicio, solo los de familias con contrato vigente y peludos que siguen en el
    (6.23-07, decidido con el usuario el 2026-12-01; el peludo retirado, unidad 5): los de quien
    se va no son trabajo del equipo, y no cambian de estado para que vuelvan si se afilia otra
    vez."""
    stmt = select(Pendiente).order_by(Pendiente.created_at)
    if estado:
        stmt = stmt.where(Pendiente.estado == estado)
    if servicio_id:
        return list(db.scalars(stmt.where(Pendiente.servicio_origen_id == servicio_id)))
    stmt = (
        stmt.join(Servicio, Servicio.id == Pendiente.servicio_origen_id)
        .join(Familia, Familia.id == Servicio.familia_id)
        .outerjoin(Mascota, Mascota.id == Servicio.mascota_id)
        .where(
            Familia.estado.in_(contratos.VIGENTES),
            or_(Servicio.mascota_id.is_(None), Mascota.activa.is_(True)),
        )
    )
    return list(db.scalars(stmt))


def obtener_pendiente(db: Session, pendiente_id: UUID) -> Pendiente:
    pendiente = db.get(Pendiente, pendiente_id)
    if pendiente is None:
        raise NoEncontrado("Pendiente no encontrado")
    return pendiente


def autorizar_pendiente(
    db: Session, pendiente: Pendiente, usuario_id: UUID, medio: str, aprobado: bool
) -> Pendiente:
    """Registra la autorizacion (o el rechazo) de la familia, con quien la tomo y por que medio."""
    if pendiente.estado != EstadoPendiente.PENDIENTE_AUTORIZACION:
        raise ReglaNegocio("El pendiente no esta esperando autorizacion")
    pendiente.estado = EstadoPendiente.AUTORIZADO if aprobado else EstadoPendiente.NO_AUTORIZADO
    pendiente.autorizado_por_id = usuario_id
    pendiente.autorizado_en = ahora()
    pendiente.medio_autorizacion = medio
    db.flush()
    return pendiente


def avanzar_pendiente(
    db: Session, pendiente: Pendiente, destino: str, resolucion: str | None
) -> Pendiente:
    if pendiente.estado == EstadoPendiente.PENDIENTE_AUTORIZACION:
        raise ReglaNegocio("El pendiente no puede avanzar sin autorizacion registrada")
    if destino not in _SIGUIENTE_PENDIENTE.get(EstadoPendiente(pendiente.estado), ()):
        raise ReglaNegocio(f"No se puede pasar de {pendiente.estado} a {destino}")
    pendiente.estado = destino
    if destino == EstadoPendiente.RESUELTO:
        if not resolucion:
            raise ReglaNegocio("Indique la resolucion")
        pendiente.resolucion = resolucion
        pendiente.resuelto_en = ahora()
    db.flush()
    return pendiente


def a_quien_atiende(
    db: Session, familia_ids: set[UUID], mascota_ids: set[UUID]
) -> tuple[dict[UUID, dict[str, Any]], dict[UUID, dict[str, Any]]]:
    """El titular y la mascota de una pagina de servicios: dos consultas por lote, no una por
    fila, y solo las columnas que se muestran."""
    familias = {
        f.id: {"id": f.id, "titular_nombre": f.titular_nombre}
        for f in db.execute(
            select(Familia.id, Familia.titular_nombre).where(Familia.id.in_(familia_ids))
        )
    }
    mascotas = (
        {
            m.id: {"id": m.id, "nombre": m.nombre, "especie": m.especie}
            for m in db.execute(
                select(Mascota.id, Mascota.nombre, Mascota.especie).where(
                    Mascota.id.in_(mascota_ids)
                )
            )
        }
        if mascota_ids
        else {}
    )
    return familias, mascotas


def describir_para_tareas(db: Session, servicio_ids: set[UUID]) -> dict[UUID, dict[str, Any]]:
    """El tipo y la mascota de cada servicio, para nombrar las tareas de la bandeja."""
    filas = db.execute(
        select(Servicio.id, Servicio.tipo_codigo, Mascota.nombre)
        .outerjoin(Mascota, Mascota.id == Servicio.mascota_id)
        .where(Servicio.id.in_(servicio_ids))
    )
    return {
        s.id: {"id": s.id, "tipo_codigo": s.tipo_codigo, "mascota_nombre": s.nombre} for s in filas
    }


tareas.conectar_servicios(describir_para_tareas)
