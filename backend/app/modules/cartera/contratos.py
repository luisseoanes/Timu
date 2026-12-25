"""6.2 / 6.3 / 6.23 Vida del contrato: vigencia, peludos con su plan, valor y cambio de plan.

Opera sobre `Contrato`, `AfiliacionMascota`, `Cuota` y `CambioPlan`. El precio sale siempre
de `planes.cotizar`: cada peludo paga la tarifa de su plan para el numero de peludos del
contrato. El catalogo (planes, tarifas, beneficios, recomendacion) sigue en `planes`, que no
conoce los contratos.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from uuid import UUID

from sqlalchemy import ColumnElement, or_, select, update
from sqlalchemy.orm import Session

from app.core.enums import MESES_PERIODICIDAD, EstadoAfiliacion
from app.core.errores import ReglaNegocio
from app.core.tiempo import ZONA_NEGOCIO, ahora, hoy, momento_en_palabras
from app.modules.cartera.models import (
    AfiliacionMascota,
    Contrato,
    Cuota,
    EstadoCuota,
    PeriodoSinCobertura,
)
from app.modules.cartera.periodos import dinero, periodo, sumar_meses, vencimiento
from app.modules.familias.models import Familia, Mascota
from app.modules.planes import service as planes
from app.modules.planes.models import CambioPlan, Plan
from app.modules.planes.service import Cotizacion
from app.modules.reglas import service as reglas
from app.modules.reglas.contextos import DeLaFamilia, PlanCambio, PlanDelCambio

VIGENTES = (EstadoAfiliacion.ACTIVA, EstadoAfiliacion.EN_MORA, EstadoAfiliacion.CONGELADA)


def contrato_vigente(db: Session, familia_id: UUID) -> Contrato | None:
    return db.scalar(
        select(Contrato).where(Contrato.familia_id == familia_id, Contrato.estado.in_(VIGENTES))
    )


@dataclass(frozen=True)
class SinCobertura:
    """El contrato vigente no cubre nada ahora: congelado (`vuelve` vacio) o en la espera para
    reactivar, hasta `vuelve` (respuestas 48 y 59 de TIMU)."""

    vuelve: datetime | None


def sin_cobertura(
    db: Session, contrato: Contrato, momento: datetime | None = None
) -> SinCobertura | None:
    """6.2-06 / 6.23-08 Por que el contrato no cubre nada en `momento` (ahora, si no se dice), o
    None si cubre. Congelado nunca cubre, tenga o no su periodo (uno anterior a la unidad 64)."""
    if contrato.estado == EstadoAfiliacion.CONGELADA:
        return SinCobertura(None)
    periodo = _periodo_en(db, PeriodoSinCobertura.contrato_id == contrato.id, momento)
    return SinCobertura(periodo.hasta) if periodo else None


def motivo_sin_cobertura(sin: SinCobertura) -> str:
    """Por que no cubre, para terminar una frase: '...: <motivo>'."""
    if sin.vuelve is None:
        return (
            "el plan esta congelado por mora y la cobertura vuelve 24 horas habiles despues de "
            "ponerse al dia"
        )
    return f"la cobertura vuelve {momento_en_palabras(sin.vuelve)}"


def periodo_sin_cobertura(
    db: Session, familia_id: UUID, momento: datetime | None = None
) -> PeriodoSinCobertura | None:
    """El periodo sin cobertura de la familia que contiene `momento`, si lo hay. Para quien no
    lee los contratos (la clinica aliada): todo contrato congelado tiene el suyo abierto."""
    return _periodo_en(db, PeriodoSinCobertura.familia_id == familia_id, momento)


def dia_sin_cobertura(db: Session, familia_id: UUID, dia: date) -> bool:
    """Si la familia no tuvo cobertura ese dia, para lo que se reporta despues de hecho (la
    atencion de una aliada). El dia en que se congela no la tiene (desde que empieza); el dia en
    que vuelve si, aunque vuelva por la tarde: quien atendio lo valido a esa hora (decidido con
    el usuario el 2026-12-05)."""
    siguiente = datetime.combine(dia + timedelta(days=1), time(), ZONA_NEGOCIO)
    return (
        db.scalar(
            select(PeriodoSinCobertura.id)
            .where(
                PeriodoSinCobertura.familia_id == familia_id,
                PeriodoSinCobertura.desde < siguiente,
                or_(PeriodoSinCobertura.hasta.is_(None), PeriodoSinCobertura.hasta >= siguiente),
            )
            .limit(1)
        )
        is not None
    )


def _periodo_en(
    db: Session, condicion: ColumnElement[bool], momento: datetime | None
) -> PeriodoSinCobertura | None:
    momento = momento or ahora()
    return db.scalar(
        select(PeriodoSinCobertura)
        .where(
            condicion,
            PeriodoSinCobertura.desde <= momento,
            or_(PeriodoSinCobertura.hasta.is_(None), PeriodoSinCobertura.hasta > momento),
        )
        .order_by(PeriodoSinCobertura.desde.desc())
        .limit(1)
    )


def lineas(db: Session, contrato: Contrato) -> list[AfiliacionMascota]:
    """Los peludos vigentes del contrato, en el orden en que entraron. Se consulta siempre:
    la relacion `Contrato.mascotas` puede estar cargada de antes de un cambio."""
    return list(
        db.scalars(
            select(AfiliacionMascota)
            .where(AfiliacionMascota.contrato_id == contrato.id, AfiliacionMascota.activa.is_(True))
            .order_by(AfiliacionMascota.created_at, AfiliacionMascota.id)
        )
    )


def planes_del_contrato(db: Session, contrato: Contrato) -> set[UUID]:
    """Los planes de sus peludos vigentes: las reglas de un plan aplican al contrato."""
    return {v.plan_id for v in lineas(db, contrato)}


def plan_de_mascota(db: Session, mascota_id: UUID) -> Plan | None:
    """El plan con el que esta afiliado hoy un peludo; ninguno si no esta en un contrato."""
    plan_id = db.scalar(
        select(AfiliacionMascota.plan_id).where(
            AfiliacionMascota.mascota_id == mascota_id, AfiliacionMascota.activa.is_(True)
        )
    )
    return planes.obtener(db, plan_id) if plan_id else None


def _especies(db: Session, mascota_ids: list[UUID]) -> dict[UUID, str]:
    filas = db.execute(select(Mascota.id, Mascota.especie).where(Mascota.id.in_(mascota_ids)))
    return dict(filas.tuples().all())


def _cotizar(
    db: Session,
    contrato: Contrato,
    peludos: list[tuple[UUID, UUID]],
    validar: set[int],
) -> Cotizacion:
    """Cotiza el contrato con `peludos` (mascota, plan) en su periodicidad."""
    familia = db.get(Familia, contrato.familia_id)
    assert familia is not None
    especies = _especies(db, [m for m, _ in peludos])
    return planes.cotizar(
        db,
        familia.ciudad,
        [(especies[m], p) for m, p in peludos],
        contrato.periodicidad,
        validar=validar,
    )


def _aplicar(contrato: Contrato, vigentes: list[AfiliacionMascota], cot: Cotizacion) -> None:
    for linea, cotizado in zip(vigentes, cot.peludos, strict=True):
        linea.plan_id = cotizado.plan.id
        linea.valor_mensual = dinero(cotizado.valor_mensual)
    contrato.valor_mensual = dinero(cot.valor_mensual)
    contrato.valor_periodo = dinero(cot.valor_periodo)


# --- Alta del contrato ------------------------------------------------------------------------


@dataclass
class Afiliacion:
    """Peludos de la familia con su plan, cotizados: lo que se firma al crear el contrato."""

    mascotas: list[Mascota]
    planes: list[UUID]
    cotizacion: Cotizacion


def cotizar_afiliacion(
    db: Session, familia: Familia, planes_por_mascota: dict[UUID, UUID], periodicidad: str
) -> Afiliacion:
    """Todos los peludos activos de la familia entran al contrato, cada uno con su plan: la
    tarifa depende de cuantos son, asi que ninguno puede quedar fuera."""
    activas = list(
        db.scalars(
            select(Mascota)
            .where(Mascota.familia_id == familia.id, Mascota.activa.is_(True))
            .order_by(Mascota.created_at, Mascota.id)
        )
    )
    if not activas:
        raise ReglaNegocio("La familia necesita al menos una mascota activa para afiliarse")
    faltan = [m.nombre for m in activas if m.id not in planes_por_mascota]
    if faltan:
        raise ReglaNegocio(f"Elige el plan de: {', '.join(faltan)}")
    ajenas = set(planes_por_mascota) - {m.id for m in activas}
    if ajenas:
        raise ReglaNegocio("Hay mascotas que no son peludos activos de la familia")
    elegidos = [planes_por_mascota[m.id] for m in activas]
    cot = planes.cotizar(
        db,
        familia.ciudad,
        [(m.especie, p) for m, p in zip(activas, elegidos, strict=True)],
        periodicidad,
    )
    return Afiliacion(activas, elegidos, cot)


def afiliar(db: Session, contrato: Contrato, afiliacion: Afiliacion) -> None:
    """Crea la linea de cada peludo del contrato recien creado y fija sus valores. La que siguiera
    abierta en un contrato cancelado se cierra: quien vuelve empieza de nuevo (documento 03 de TIMU,
    I.1.10), y un peludo solo tiene una vigente."""
    db.execute(
        update(AfiliacionMascota)
        .where(
            AfiliacionMascota.mascota_id.in_([m.id for m in afiliacion.mascotas]),
            AfiliacionMascota.activa.is_(True),
        )
        .values(activa=False, dada_de_baja_en=ahora())
    )
    nuevas = [
        AfiliacionMascota(
            familia_id=contrato.familia_id,
            contrato_id=contrato.id,
            mascota_id=m.id,
            plan_id=plan_id,
            valor_mensual=dinero(0),
            afiliado_desde=contrato.fecha_inicio,
        )
        for m, plan_id in zip(afiliacion.mascotas, afiliacion.planes, strict=True)
    ]
    db.add_all(nuevas)
    _aplicar(contrato, nuevas, afiliacion.cotizacion)
    db.flush()


# --- Alta y retiro de un peludo (6.3) ---------------------------------------------------------


def _recalcular(
    db: Session,
    contrato: Contrato,
    vigentes: list[AfiliacionMascota],
    *,
    tipo: str,
    mascota_id: UUID,
    validar: set[int],
    usuario_id: UUID | None,
    plan_anterior_id: UUID | None = None,
    plan_nuevo_id: UUID | None = None,
) -> CambioPlan | None:
    """Recalcula el contrato con `vigentes`. El nuevo valor aplica desde la siguiente cuota:
    las ya emitidas no cambian. Si cambia, queda el registro en cambios_plan."""
    anterior = dinero(contrato.valor_periodo)
    cot = _cotizar(db, contrato, [(v.mascota_id, v.plan_id) for v in vigentes], validar)
    _aplicar(contrato, vigentes, cot)
    db.flush()
    if dinero(contrato.valor_periodo) == anterior:
        return None
    cambio = CambioPlan(
        contrato_id=contrato.id,
        mascota_id=mascota_id,
        tipo=tipo,
        plan_anterior_id=plan_anterior_id,
        plan_nuevo_id=plan_nuevo_id,
        valor_anterior=anterior,
        valor_nuevo=contrato.valor_periodo,
        modo="proxima_cuota",
        fecha_efectiva=hoy(),
        registrado_por_id=usuario_id,
    )
    db.add(cambio)
    db.flush()
    return cambio


def validar_alta(db: Session, contrato: Contrato, especie: str, plan_id: UUID) -> None:
    """Antes de guardar la mascota nueva: su plan se vende en la ciudad, cubre su especie y
    la familia no pasa del maximo de peludos. Un rechazo no deja nada escrito."""
    cotizar_alta(db, contrato, especie, plan_id)


def cotizar_alta(db: Session, contrato: Contrato, especie: str, plan_id: UUID) -> Cotizacion:
    """El contrato con un peludo mas: los que ya estan y el nuevo, a la tarifa del nuevo
    numero de peludos. Valida solo el plan del nuevo."""
    familia = db.get(Familia, contrato.familia_id)
    assert familia is not None
    actuales = lineas(db, contrato)
    especies = _especies(db, [v.mascota_id for v in actuales])
    return planes.cotizar(
        db,
        familia.ciudad,
        [(especies[v.mascota_id], v.plan_id) for v in actuales] + [(especie, plan_id)],
        contrato.periodicidad,
        validar={len(actuales)},
    )


def agregar_mascota(
    db: Session, contrato: Contrato, mascota: Mascota, plan_id: UUID, usuario_id: UUID | None
) -> CambioPlan | None:
    """6.1 / 6.3 Un peludo mas: entra con su plan y todos pasan a la tarifa del nuevo
    numero de peludos desde la siguiente cuota."""
    linea = AfiliacionMascota(
        familia_id=contrato.familia_id,
        contrato_id=contrato.id,
        mascota_id=mascota.id,
        plan_id=plan_id,
        valor_mensual=dinero(0),
        # Un contrato puede registrarse antes de que empiece.
        afiliado_desde=max(hoy(), contrato.fecha_inicio),
    )
    db.add(linea)
    db.flush()
    vigentes = lineas(db, contrato)
    return _recalcular(
        db,
        contrato,
        vigentes,
        tipo="mascota_alta",
        mascota_id=mascota.id,
        validar={vigentes.index(linea)},
        usuario_id=usuario_id,
        plan_nuevo_id=plan_id,
    )


def retirar_mascota(
    db: Session, contrato: Contrato, mascota_id: UUID, motivo: str, usuario_id: UUID | None
) -> CambioPlan | None:
    """6.3 El peludo sale del contrato y los demas pasan a la tarifa del nuevo numero de
    peludos desde la siguiente cuota (si eran 4 y sale 1, pagan la de 3). En la misma
    transaccion, lo suyo sigue al retiro como sigue a una cancelacion (problema de diseno 1,
    unidad 5): lo que conecta cada dominio de `SIGUEN_AL_RETIRO`."""
    faltan = [d for d in SIGUEN_AL_RETIRO if d not in _al_retirar]
    if faltan:
        # Sin aliadas, su remision seguiria por usar; sin servicios, sus visitas seguirian
        # agendadas y en la ruta. Ninguno de los dos avisaria.
        raise RuntimeError(
            f"contratos sin conectar: falta conectar_al_retirar() de {', '.join(faltan)}"
        )
    vigentes = lineas(db, contrato)
    linea = next((v for v in vigentes if v.mascota_id == mascota_id), None)
    if linea is None:
        return None
    if len(vigentes) == 1:
        raise ReglaNegocio(
            "Es el unico peludo de la afiliacion: para retirarlo hay que cancelar el contrato"
        )
    linea.activa = False
    linea.dada_de_baja_en = ahora()
    vigentes.remove(linea)
    for dominio in SIGUEN_AL_RETIRO:
        _al_retirar[dominio](db, mascota_id, motivo)
    return _recalcular(
        db,
        contrato,
        vigentes,
        tipo="mascota_baja",
        mascota_id=mascota_id,
        validar=set(),
        usuario_id=usuario_id,
        plan_anterior_id=linea.plan_id,
    )


# --- Lo que sigue al retiro de un peludo en otro dominio ----------------------------------------
# aliadas y servicios importan contratos, asi que contratos no puede importarlos: cada uno le
# conecta, al importar su service.py (que la API y el worker cargan siempre), que hacer con lo
# del peludo cuando sale del contrato. Es la cancelacion (`cartera.conectar_al_cancelar`) para
# un solo peludo: aliadas corta la vigencia de su remision; servicios cancela lo que no ha
# empezado.
AlRetirar = Callable[[Session, UUID, str], None]

# Quienes siguen al retiro, en el orden en que actuan. Sin uno, retirar falla.
SIGUEN_AL_RETIRO = ("aliadas", "servicios")

_al_retirar: dict[str, AlRetirar] = {}


def conectar_al_retirar(dominio: str, seguir: AlRetirar) -> None:
    if dominio not in SIGUEN_AL_RETIRO:
        raise ValueError(f"{dominio} no esta entre los que siguen al retiro de un peludo")
    _al_retirar[dominio] = seguir


# --- 6.3 Cambio de plan de un peludo ----------------------------------------------------


def ciclo_actual(contrato: Contrato, dia: date) -> tuple[date, date]:
    """Inicio y fin del periodo de cobro que contiene `dia`: de corte a corte, con los meses
    de la periodicidad del contrato."""
    meses = MESES_PERIODICIDAD[contrato.periodicidad]
    inicio = date(contrato.fecha_inicio.year, contrato.fecha_inicio.month, contrato.dia_corte)
    while sumar_meses(inicio, meses) <= dia:
        inicio = sumar_meses(inicio, meses)
    return inicio, sumar_meses(inicio, meses)


def vencimiento_de(contrato: Contrato, per: str) -> date:
    """6.2 Cuando vence la cuota de un periodo. El corte va hasta el 28, para que exista en todo
    mes, asi que un contrato que empieza el 29, el 30 o el 31 tendria su primera cuota vencida
    antes de empezar, y la familia en mora desde el primer dia: esa cuota vence el dia del
    inicio, como la de un contrato que empieza cualquier otro dia."""
    dia = vencimiento(per, contrato.dia_corte)
    if per == periodo(contrato.fecha_inicio):
        return max(dia, contrato.fecha_inicio)
    return dia


def cuotas_emitidas_desde(db: Session, contrato: Contrato, desde: date) -> int:
    """Cuotas regulares ya emitidas que vencen en `desde` o despues: se emiten unos dias antes
    de vencer, con el valor del contrato en ese momento, asi que un cambio de valor no las
    alcanza."""
    periodos = db.scalars(
        select(Cuota.periodo).where(Cuota.contrato_id == contrato.id, Cuota.tipo == "cuota")
    )
    return sum(1 for per in periodos if vencimiento_de(contrato, per) >= desde)


def prorrateo(contrato: Contrato, diferencia: Decimal, dia: date) -> Decimal:
    """La parte de `diferencia` que corresponde a lo que queda del periodo en curso, por dias:
    lo que se cobra al subir el valor del contrato a mitad de periodo."""
    inicio, fin = ciclo_actual(contrato, dia)
    return dinero(diferencia * (fin - dia).days / (fin - inicio).days)


def cargar_ajuste(
    db: Session,
    contrato: Contrato,
    valor: Decimal,
    dia: date,
    descripcion: str = "Ajuste por cambio de plan",
) -> Cuota:
    per = periodo(dia)
    existentes = list(
        db.scalars(
            select(Cuota).where(
                Cuota.contrato_id == contrato.id,
                Cuota.periodo == per,
                Cuota.tipo.like("ajuste%"),
            )
        )
    )
    abierta = next((c for c in existentes if c.estado in EstadoCuota.ABIERTAS), None)
    if abierta:
        abierta.valor = dinero(abierta.valor) + valor
        return abierta
    cuota = Cuota(
        contrato_id=contrato.id,
        periodo=per,
        tipo="ajuste" if not existentes else f"ajuste{len(existentes) + 1}",
        fecha_vencimiento=dia,
        valor=valor,
        descripcion=descripcion,
    )
    db.add(cuota)
    db.flush()
    return cuota


def cambiar_plan(
    db: Session, contrato: Contrato, mascota_id: UUID, plan_nuevo: Plan, usuario_id: UUID | None
) -> CambioPlan:
    """El peludo pasa a otro plan. Como se cobra lo decide la regla `plan.cambio`: con
    prorrateo diario del periodo en curso, al empezar el siguiente periodo, o rechazado."""
    vigentes = lineas(db, contrato)
    linea = next((v for v in vigentes if v.mascota_id == mascota_id), None)
    if linea is None:
        raise ReglaNegocio("La mascota no esta afiliada en este contrato")
    if linea.plan_id == plan_nuevo.id:
        raise ReglaNegocio("La mascota ya tiene ese plan")
    familia = db.get(Familia, contrato.familia_id)
    assert familia is not None
    plan_anterior = planes.obtener(db, linea.plan_id)
    posicion = vigentes.index(linea)
    peludos = [(v.mascota_id, v.plan_id) for v in vigentes]
    peludos[posicion] = (mascota_id, plan_nuevo.id)
    cot = _cotizar(db, contrato, peludos, {posicion})

    anterior = dinero(contrato.valor_periodo)
    nuevo = dinero(cot.valor_periodo)
    contexto = PlanCambio(
        familia=DeLaFamilia(ciudad=familia.ciudad, estado=familia.estado),
        plan_anterior=PlanDelCambio(plan_anterior.codigo, float(linea.valor_mensual)),
        plan_nuevo=PlanDelCambio(plan_nuevo.codigo, float(cot.peludos[posicion].valor_mensual)),
        sube=nuevo > anterior,
    )
    resultado = reglas.primera(db, contexto, plan_id=plan_nuevo.id)
    if resultado is None:
        raise ReglaNegocio("No hay una regla que defina como cobrar el cambio de plan")
    if resultado.accion["tipo"] == "rechazar":
        raise ReglaNegocio(resultado.accion["motivo"])
    modo = resultado.accion["modo"]

    dia = hoy()
    ajuste = dinero(0)
    fecha_efectiva = dia
    if modo == "diario":
        ajuste = prorrateo(contrato, nuevo - anterior, dia)
    elif modo == "proximo_ciclo":
        fecha_efectiva = ciclo_actual(contrato, dia)[1]

    cambio = CambioPlan(
        contrato_id=contrato.id,
        mascota_id=mascota_id,
        tipo="cambio_plan",
        plan_anterior_id=plan_anterior.id,
        plan_nuevo_id=plan_nuevo.id,
        valor_anterior=anterior,
        valor_nuevo=nuevo,
        ajuste=ajuste,
        modo=modo,
        regla_codigo=resultado.regla,
        fecha_efectiva=fecha_efectiva,
        aplicado=modo != "proximo_ciclo",
        registrado_por_id=usuario_id,
    )
    db.add(cambio)
    if cambio.aplicado:
        _aplicar(contrato, vigentes, cot)
        if ajuste > 0:
            cargar_ajuste(db, contrato, ajuste, dia)
        elif ajuste < 0:
            contrato.saldo_a_favor = dinero(contrato.saldo_a_favor) - ajuste
    db.flush()
    return cambio


def aplicar_cambios_programados(db: Session, contrato: Contrato, hasta: date) -> None:
    """Cambios `proximo_ciclo` cuya fecha llego: se aplican antes de emitir la cuota, con la
    tarifa vigente en ese momento."""
    pendientes = db.scalars(
        select(CambioPlan)
        .where(
            CambioPlan.contrato_id == contrato.id,
            CambioPlan.aplicado.is_(False),
            CambioPlan.fecha_efectiva <= hasta,
        )
        .order_by(CambioPlan.created_at)
    )
    for cambio in pendientes:
        assert cambio.plan_nuevo_id is not None
        vigentes = lineas(db, contrato)
        linea = next((v for v in vigentes if v.mascota_id == cambio.mascota_id), None)
        if linea is not None:
            linea.plan_id = cambio.plan_nuevo_id
            cot = _cotizar(db, contrato, [(v.mascota_id, v.plan_id) for v in vigentes], set())
            _aplicar(contrato, vigentes, cot)
        cambio.aplicado = True
    db.flush()
