"""6.2 / 6.4 / 6.23 Cartera: contrato, cuotas, estados, avisos, pagos y renovacion."""

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from functools import partial
from typing import Any, TypeVar
from uuid import UUID

import structlog
from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.core.calendario import sumar_horas_habiles
from app.core.config import settings
from app.core.database import nuevo_id
from app.core.enums import MESES_PERIODICIDAD, EstadoAfiliacion, EstadoPago, Periodicidad
from app.core.errores import Conflicto, NoEncontrado, ReglaNegocio
from app.core.eventos import EventoDominio, declarar_evento
from app.core.outbox import publicar
from app.core.plantillas import declarar_plantilla
from app.core.tiempo import ZONA_NEGOCIO, ahora, hoy, momento_en_palabras
from app.modules.archivos import service as archivos
from app.modules.archivos.models import Archivo
from app.modules.cartera import contratos
from app.modules.cartera.models import (
    AfiliacionMascota,
    AplicacionPago,
    AvisoCartera,
    Contrato,
    Cuota,
    EstadoCuota,
    MedioPagoRecurrente,
    Pago,
    PeriodoSinCobertura,
)
from app.modules.cartera.periodos import (
    dinero,
    formato_cop,
    periodo,
    sumar_meses,
)
from app.modules.comunicaciones import service as comunicaciones
from app.modules.familias import service as familias
from app.modules.familias.models import Familia, Mascota
from app.modules.planes.models import Plan
from app.modules.reglas import service as reglas
from app.modules.reglas.contextos import CarteraAlerta, CarteraEstado, CarteraRenovacion
from app.modules.tareas import service as tareas
from app.modules.tareas.models import Tarea

logger = structlog.get_logger(__name__)

T = TypeVar("T")

# Respuesta 49 de TIMU (2026-12-02): congelado se siguen generando y venciendo las cuotas, y
# para ponerse al dia se pagan todas las vencidas. Todo contrato vigente emite.
GENERAN_CUOTAS = contratos.VIGENTES

# Problema de diseno 1: cada cambio de estado de un contrato, para que el motor (problemas 4 y
# 10) y cualquier integracion se enteren sin que cartera los llame.
EVENTO_ESTADO = declarar_evento("contrato.estado_cambiado")


# --- 6.2 Contrato -----------------------------------------------------------------------


def _numero(db: Session, dia: date) -> str:
    prefijo = f"C{dia:%Y}-"
    total = db.scalar(select(func.count()).where(Contrato.numero.like(f"{prefijo}%")))
    return f"{prefijo}{(total or 0) + 1:05d}"


def crear_contrato(
    db: Session,
    familia: Familia,
    planes_por_mascota: dict[UUID, UUID],
    *,
    periodicidad: str = Periodicidad.MENSUAL,
    fecha_inicio: date | None = None,
    primera_cuota: bool = True,
) -> tuple[Contrato, Cuota | None]:
    """Crea el contrato vigente de la familia: cada peludo activo con su plan, la
    periodicidad de pago, corte, renovacion y primera cuota.

    El dia de corte es el dia de inicio (hasta el 28, para que exista en todo mes), la primera
    cuota no vence antes del inicio (`contratos.vencimiento_de`) y la renovacion es un ano
    despues del inicio.
    """
    if contratos.contrato_vigente(db, familia.id):
        raise Conflicto("La familia ya tiene un contrato vigente")
    if familia.dada_de_baja_en is not None:
        raise ReglaNegocio("La familia esta dada de baja")
    inicio = fecha_inicio or hoy()
    afiliacion = contratos.cotizar_afiliacion(db, familia, planes_por_mascota, periodicidad)

    contrato = Contrato(
        id=nuevo_id(),
        numero=_numero(db, inicio),
        familia_id=familia.id,
        fecha_inicio=inicio,
        fecha_renovacion=sumar_meses(inicio, 12),
        dia_corte=min(inicio.day, 28),
        periodicidad=periodicidad,
        # Con los valores cotizados desde el alta: la bitacora registra el contrato real.
        valor_mensual=dinero(afiliacion.cotizacion.valor_mensual),
        valor_periodo=dinero(afiliacion.cotizacion.valor_periodo),
        estado=EstadoAfiliacion.ACTIVA,
        saldo_a_favor=dinero(0),
    )
    db.add(contrato)
    db.flush()
    contratos.afiliar(db, contrato, afiliacion)
    cuota = _emitir(db, contrato, periodo(inicio)) if primera_cuota else None
    _sincronizar_familia(db, contrato)
    return contrato, cuota


def _emitir(db: Session, contrato: Contrato, per: str) -> Cuota | None:
    existe = db.scalar(
        select(Cuota.id).where(
            Cuota.contrato_id == contrato.id, Cuota.periodo == per, Cuota.tipo == "cuota"
        )
    )
    if existe:
        return None
    valor = dinero(contrato.valor_periodo)
    meses = MESES_PERIODICIDAD[contrato.periodicidad]
    cuota = Cuota(
        contrato_id=contrato.id,
        periodo=per,
        tipo="cuota",
        meses=meses,
        fecha_vencimiento=contratos.vencimiento_de(contrato, per),
        valor=valor,
        valor_pagado=dinero(0),
        estado=EstadoCuota.PENDIENTE,
        descripcion=_descripcion(per, meses),
    )
    db.add(cuota)
    db.flush()
    # El saldo a favor (creditos por cambio de plan, pagos de mas) se consume primero.
    saldo = dinero(contrato.saldo_a_favor)
    if saldo > 0:
        usado = min(saldo, valor)
        contrato.saldo_a_favor = saldo - usado
        _abonar(cuota, usado)
    return cuota


def _descripcion(per: str, meses: int) -> str:
    if meses == 1:
        return f"Cuota {per}"
    hasta = periodo(sumar_meses(date.fromisoformat(f"{per}-01"), meses - 1))
    return f"Cuota {per} a {hasta} ({meses} meses)"


def _abonar(cuota: Cuota, valor: Decimal) -> None:
    cuota.valor_pagado = dinero(cuota.valor_pagado) + valor
    cuota.estado = (
        EstadoCuota.PAGADA
        if dinero(cuota.valor_pagado) >= dinero(cuota.valor)
        else EstadoCuota.PARCIAL
    )


# --- 6.2 Generacion de cuotas -----------------------------------------------------------


def generar_cuotas(db: Session, dia: date | None = None) -> int:
    """Emite las cuotas que vencen dentro de la ventana de emision. Repetible sin duplicar:
    cada periodo se emite una sola vez por contrato (ademas de la restriccion unica)."""
    dia = dia or hoy()
    limite = dia + timedelta(days=settings.CUOTA_EMISION_DIAS_ANTES)
    emitidas = 0
    por_emitir = db.scalars(select(Contrato).where(Contrato.estado.in_(GENERAN_CUOTAS)))
    for contrato in list(por_emitir):
        emitidas += _aislado(db, contrato, partial(_emitir_pendientes, db, contrato, limite)) or 0
    db.flush()
    return emitidas


def _emitir_pendientes(db: Session, contrato: Contrato, limite: date) -> int:
    ultima = db.scalar(
        select(Cuota)
        .where(Cuota.contrato_id == contrato.id, Cuota.tipo == "cuota")
        .order_by(Cuota.periodo.desc())
        .limit(1)
    )
    per = _siguiente(ultima) if ultima else periodo(contrato.fecha_inicio)
    emitidas = 0
    while contratos.vencimiento_de(contrato, per) <= limite:
        contratos.aplicar_cambios_programados(db, contrato, contratos.vencimiento_de(contrato, per))
        cuota = _emitir(db, contrato, per)
        if cuota:
            emitidas += 1
        meses = MESES_PERIODICIDAD[contrato.periodicidad]
        per = periodo(sumar_meses(date.fromisoformat(f"{per}-01"), meses))
    return emitidas


def _siguiente(cuota: Cuota) -> str:
    """Periodo de la cuota que sigue a `cuota`: los meses que cubre despues."""
    return periodo(sumar_meses(date.fromisoformat(f"{cuota.periodo}-01"), cuota.meses))


def _aislado(db: Session, contrato: Contrato, fn: Callable[[], T]) -> T | None:
    """Corre el trabajo de un contrato en su propio savepoint. Los procesos diarios recorren
    todos los contratos en una transaccion: sin esto, un dato raro en uno solo revertiria
    las cuotas, estados y avisos de todos los demas."""
    try:
        with db.begin_nested():
            return fn()
    except Exception:  # noqa: BLE001  se registra y el lote sigue
        logger.exception("Proceso de cartera fallido para el contrato %s", contrato.id)
        return None


# --- 6.2 Estados de cartera --------------------------------------------------------


def peludos(db: Session, contrato: Contrato) -> list[dict[str, Any]]:
    """Los peludos vigentes del contrato con su plan y lo que paga cada uno al mes."""
    filas = db.execute(
        select(AfiliacionMascota, Mascota.nombre, Mascota.especie, Plan.nombre)
        .join(Mascota, Mascota.id == AfiliacionMascota.mascota_id)
        .join(Plan, Plan.id == AfiliacionMascota.plan_id)
        .where(AfiliacionMascota.contrato_id == contrato.id, AfiliacionMascota.activa.is_(True))
        .order_by(AfiliacionMascota.created_at, AfiliacionMascota.id)
    ).tuples()
    return [
        {
            "mascota_id": linea.mascota_id,
            "nombre": nombre,
            "especie": especie,
            "plan_id": linea.plan_id,
            "plan_nombre": plan,
            "valor_mensual": dinero(linea.valor_mensual),
        }
        for linea, nombre, especie, plan in filas
    ]


def cuotas_abiertas(db: Session, contrato_id: UUID) -> list[Cuota]:
    return list(
        db.scalars(
            select(Cuota)
            .where(Cuota.contrato_id == contrato_id, Cuota.estado.in_(EstadoCuota.ABIERTAS))
            .order_by(Cuota.fecha_vencimiento, Cuota.tipo)
        )
    )


def _dias_mora(cuotas: list[Cuota], dia: date) -> int:
    vencidas = [c for c in cuotas if c.fecha_vencimiento < dia]
    return max((dia - vencidas[0].fecha_vencimiento).days, 0) if vencidas else 0


def _sincronizar_familia(db: Session, contrato: Contrato) -> None:
    """6.23 El estado de la familia refleja el de su contrato vigente."""

    familia = db.get(Familia, contrato.familia_id)
    assert familia is not None
    if familia.dada_de_baja_en is None and familia.estado != contrato.estado:
        familias.cambiar_estado(db, familia, contrato.estado)


def reevaluar_estado(
    db: Session, contrato: Contrato, dia: date | None = None, *, puede_cancelar: bool = True
) -> str:
    """Deriva el estado del contrato de las reglas `cartera.estado` (dias parametrizables).

    Devuelve la transicion ocurrida: 'sin_cambio', 'en_mora', 'congelada', 'reactivada' o
    'cancelada'. Cancelar pasa por `cancelar`, con todo lo que arrastra (respuesta 47 de TIMU:
    a los 30 dias sin pago la plataforma cancela sola). Un pago no cancela (`puede_cancelar`):
    quien abona y sigue debiendo 30 dias o mas lo decide la revision diaria.
    """
    if contrato.estado == EstadoAfiliacion.CANCELADA:
        return "sin_cambio"
    dia = dia or hoy()
    abiertas = cuotas_abiertas(db, contrato.id)
    dias = _dias_mora(abiertas, dia)
    for c in abiertas:
        c.dias_mora = max((dia - c.fecha_vencimiento).days, 0)
    contexto = CarteraEstado(
        dias_mora=dias,
        cuotas_vencidas=sum(1 for c in abiertas if c.fecha_vencimiento < dia),
        saldo_pendiente=float(sum(dinero(c.valor) - dinero(c.valor_pagado) for c in abiertas)),
        estado_actual=contrato.estado,
    )
    resultado = reglas.primera(db, contexto, planes=contratos.planes_del_contrato(db, contrato))
    if resultado is None:
        return "sin_cambio"
    nuevo = EstadoAfiliacion(resultado.accion["estado"])
    anterior = contrato.estado
    if nuevo == anterior:
        return "sin_cambio"
    if nuevo == EstadoAfiliacion.CANCELADA:
        if not puede_cancelar:
            return "sin_cambio"
        cancelar(db, contrato, MOTIVO_CANCELADA_POR_MORA)
        _notificar_transicion(db, contrato, "cancelada")
        return "cancelada"
    contrato.estado = nuevo
    db.flush()
    extra: list[str] = []
    familia = db.get(Familia, contrato.familia_id)
    assert familia is not None
    if nuevo == EstadoAfiliacion.CONGELADA:
        _abrir_periodo_sin_cobertura(db, contrato, dia)
        familia.cobertura_vuelve = None
    elif anterior == EstadoAfiliacion.CONGELADA:
        vuelve = _cerrar_periodo_sin_cobertura(db, contrato)
        familia.cobertura_vuelve = vuelve
        extra = [momento_en_palabras(vuelve)]
    _sincronizar_familia(db, contrato)
    _publicar_estado(db, contrato, anterior)
    transicion = "reactivada" if anterior == EstadoAfiliacion.CONGELADA else nuevo.value
    _notificar_transicion(db, contrato, transicion, extra)
    return transicion


# Respuesta 48 de TIMU (2026-12-02), confirmada como espera obligatoria el 2026-12-04: la
# cobertura vuelve 24 horas habiles despues de confirmado el pago.
HORAS_HABILES_PARA_REACTIVAR = 24


def _abrir_periodo_sin_cobertura(db: Session, contrato: Contrato, dia: date) -> None:
    """Congelada desde que empieza el dia en que se congela (respuesta 47: al empezar el dia 6),
    nunca despues de ahora."""
    inicio = datetime.combine(dia, time(), ZONA_NEGOCIO).astimezone(UTC)
    db.add(
        PeriodoSinCobertura(
            contrato_id=contrato.id, familia_id=contrato.familia_id, desde=min(inicio, ahora())
        )
    )
    db.flush()


def _cerrar_periodo_sin_cobertura(db: Session, contrato: Contrato) -> datetime:
    """Sale de congelada: la cobertura vuelve 24 horas habiles despues de ahora, cuando la
    pasarela aprueba el pago o el equipo lo registra (decidido con el usuario el 2026-12-04), o
    cuando la revision diaria lo saca por otra causa, como una regla editada (2026-12-05). Solo
    espera quien estaba congelado. Se redondea al minuto siguiente: la hora que se le dice a la
    familia es exacta."""
    vuelve = sumar_horas_habiles(ahora(), HORAS_HABILES_PARA_REACTIVAR)
    if vuelve.second or vuelve.microsecond:
        vuelve = vuelve.replace(second=0, microsecond=0) + timedelta(minutes=1)
    periodo = db.scalar(
        select(PeriodoSinCobertura).where(
            PeriodoSinCobertura.contrato_id == contrato.id, PeriodoSinCobertura.hasta.is_(None)
        )
    )
    if periodo is None:
        # Congelada sin periodo: no debiera quedar ninguna tras la migracion 0074.
        periodo = PeriodoSinCobertura(
            contrato_id=contrato.id, familia_id=contrato.familia_id, desde=ahora()
        )
        db.add(periodo)
    periodo.hasta = vuelve
    db.flush()
    return vuelve


_PLANTILLAS_TRANSICION = {
    "congelada": declarar_plantilla(
        "afiliacion_congelada", "Afiliación congelada", "el aviso de que el plan se congeló"
    ),
    "reactivada": declarar_plantilla(
        "afiliacion_reactivada",
        "Afiliación reactivada",
        "el aviso de que se recibió el pago y desde cuándo vuelve la cobertura",
    ),
    "cancelada": declarar_plantilla(
        "afiliacion_cancelada",
        "Afiliación cancelada",
        "el aviso de que el plan se canceló por cuotas sin pagar",
    ),
}

MOTIVO_CANCELADA_POR_MORA = "Cancelada por la regla de mora: 30 días sin pago"


def _notificar_transicion(
    db: Session, contrato: Contrato, transicion: str, extra: list[str] | None = None
) -> None:
    """La reactivacion dice desde cuando vuelve la cobertura (`extra`); un solo aviso, al
    confirmar el pago, no otro al volver (decidido con el usuario el 2026-12-05)."""
    plantilla = _PLANTILLAS_TRANSICION.get(transicion)
    if plantilla is None:
        return
    _notificar(db, contrato, plantilla, extra or [])


def _notificar(db: Session, contrato: Contrato, plantilla: str, extra: list[str]) -> UUID | None:
    familia = db.get(Familia, contrato.familia_id)
    assert familia is not None
    try:
        mensaje = comunicaciones.encolar_plantilla(
            db,
            telefono=familia.telefono,
            plantilla=plantilla,
            variables=[familia.titular_nombre, *extra],
            familia_id=familia.id,
        )
    except ReglaNegocio as e:
        logger.error("Aviso %s no enviado a la familia %s: %s", plantilla, familia.id, e)
        return None
    return mensaje.id


# --- 6.2 Avisos de mora -----------------------------------------------------------------


def avisar_mora(db: Session, contrato: Contrato, dia: date | None = None) -> str | None:
    """Envia el aviso mas avanzado que corresponda y no se haya enviado para la cuota mas
    antigua. Los avisos previos que el proceso no alcanzo a enviar se registran omitidos,
    para no mandar varios el mismo dia. Devuelve la clave enviada."""
    dia = dia or hoy()
    abiertas = [c for c in cuotas_abiertas(db, contrato.id) if c.fecha_vencimiento < dia]
    if not abiertas:
        return None
    cuota = abiertas[0]
    dias = (dia - cuota.fecha_vencimiento).days
    aplicables = reglas.evaluar(db, CarteraAlerta(dias_mora=dias))
    registrados = {
        a.clave: a
        for a in db.scalars(select(AvisoCartera).where(AvisoCartera.cuota_id == cuota.id))
    }
    # El que no salio se vuelve a intentar hasta `TOPE_AVISOS` veces (IB-40, unidad 8d-3, parte 4).
    resueltos = {
        clave
        for clave, aviso in registrados.items()
        if not (aviso.no_salio and aviso.sin_salir < comunicaciones.TOPE_AVISOS)
    }
    pendientes = [r for r in aplicables if r.accion["clave"] not in resueltos]
    if not pendientes:
        return None
    elegido, *anteriores = pendientes
    saldo = sum(dinero(c.valor) - dinero(c.valor_pagado) for c in abiertas)
    mensaje_id = _notificar(
        db,
        contrato,
        elegido.accion["plantilla"],
        [formato_cop(saldo), f"{cuota.fecha_vencimiento:%d/%m/%Y}"],
    )
    if mensaje_id is None:
        return None  # sin plantilla disponible: se reintenta en la siguiente corrida
    reintento = registrados.get(elegido.accion["clave"])
    if reintento is None:
        db.add(
            AvisoCartera(
                cuota_id=cuota.id,
                clave=elegido.accion["clave"],
                regla_codigo=elegido.regla,
                mensaje_id=mensaje_id,
            )
        )
    else:
        reintento.mensaje_id, reintento.no_salio = mensaje_id, False
        reintento.regla_codigo = elegido.regla
    for r in anteriores:
        previo = registrados.get(r.accion["clave"])
        if previo is None:
            db.add(
                AvisoCartera(
                    cuota_id=cuota.id, clave=r.accion["clave"], regla_codigo=r.regla, omitido=True
                )
            )
        else:
            # El que no salio y ya no toca queda omitido, como los que el proceso no alcanzo.
            previo.omitido, previo.no_salio = True, False
    db.flush()
    return str(elegido.accion["clave"])


def aviso_no_salio(db: Session, mensaje_id: UUID) -> int:
    """IB-40 (unidad 8d-3, parte 4, decidido con el usuario el 2026-12-18): el aviso de mora no
    salio. Queda pendiente y la revision diaria lo vuelve a intentar, hasta `TOPE_AVISOS` veces.
    Solo cambia el que sigue registrado con ese mensaje: un anuncio repetido no cuenta dos
    veces."""
    aviso = db.scalar(
        select(AvisoCartera).where(
            AvisoCartera.mensaje_id == mensaje_id,
            AvisoCartera.no_salio.is_(False),
            AvisoCartera.omitido.is_(False),
        )
    )
    if aviso is None:
        return 0
    aviso.no_salio = True
    aviso.sin_salir += 1
    db.flush()
    return 1


@dataclass
class ResumenRevision:
    revisados: int = 0
    transiciones: dict[str, int] = field(default_factory=dict)
    avisos: int = 0
    errores: int = 0


def revisar_cartera(db: Session, dia: date | None = None) -> ResumenRevision:
    """Proceso diario: estados (6.2) y avisos."""
    dia = dia or hoy()
    resumen = ResumenRevision()
    revisables = db.scalars(select(Contrato).where(Contrato.estado != EstadoAfiliacion.CANCELADA))
    for contrato in list(revisables):
        resumen.revisados += 1
        resultado = _aislado(db, contrato, partial(_revisar_contrato, db, contrato, dia))
        if resultado is None:
            resumen.errores += 1
            continue
        transicion, avisado = resultado
        if transicion != "sin_cambio":
            resumen.transiciones[transicion] = resumen.transiciones.get(transicion, 0) + 1
        resumen.avisos += avisado
    return resumen


def _revisar_contrato(db: Session, contrato: Contrato, dia: date) -> tuple[str, bool]:
    """Congelada tambien recibe avisos: el de cancelacion llega antes del dia 30."""
    transicion = reevaluar_estado(db, contrato, dia)
    avisado = contrato.estado != EstadoAfiliacion.CANCELADA and bool(avisar_mora(db, contrato, dia))
    return transicion, avisado


# --- 6.2 Pagos --------------------------------------------------------------------------


def _cancelado_que_debe(db: Session, familia_id: UUID) -> Contrato | None:
    """El contrato cancelado mas reciente de la familia que aun tiene cuotas por pagar."""
    cancelados = db.scalars(
        select(Contrato)
        .where(Contrato.familia_id == familia_id, Contrato.estado == EstadoAfiliacion.CANCELADA)
        .order_by(Contrato.fecha_fin.desc(), Contrato.id.desc())
    )
    return next((c for c in cancelados if cuotas_abiertas(db, c.id)), None)


def aplicar_pago(db: Session, pago: Pago) -> list[AplicacionPago]:
    """Aplica un pago aprobado: primero a la cuota indicada, luego de la mas antigua a la
    mas reciente. Lo que sobre queda como saldo a favor del contrato.

    6.2-12 Lo que se debe de un contrato cancelado se sigue cobrando: sin contrato vigente, el
    pago va al cancelado que aun debe, que sigue cancelado (unidad 61, decidido con el usuario
    el 2026-12-02). Si nadie del equipo lo registro, Cartera se entera (`_avisar_a_cartera`)."""
    if pago.aplicado:
        return []
    contrato = db.get(Contrato, pago.contrato_id) if pago.contrato_id else None
    if contrato is None and pago.familia_id is not None:
        contrato = contratos.contrato_vigente(db, pago.familia_id) or _cancelado_que_debe(
            db, pago.familia_id
        )
    if contrato is None:
        raise ReglaNegocio("La familia no tiene un contrato vigente ni cuotas por pagar")
    pago.contrato_id = contrato.id
    abiertas = cuotas_abiertas(db, contrato.id)
    if pago.cuota_id:
        abiertas.sort(key=lambda c: c.id != pago.cuota_id)
    restante = dinero(pago.valor)
    aplicaciones = []
    for cuota in abiertas:
        if restante <= 0:
            break
        pendiente = dinero(cuota.valor) - dinero(cuota.valor_pagado)
        abono = min(pendiente, restante)
        _abonar(cuota, abono)
        restante -= abono
        aplicacion = AplicacionPago(pago_id=pago.id, cuota_id=cuota.id, valor=abono)
        db.add(aplicacion)
        aplicaciones.append(aplicacion)
    if restante > 0:
        contrato.saldo_a_favor = dinero(contrato.saldo_a_favor) + restante
    pago.aplicado = True
    db.flush()
    if contrato.estado == EstadoAfiliacion.CANCELADA and pago.registrado_por_id is None:
        _avisar_a_cartera(db, pago, contrato, debia=bool(aplicaciones), sobrante=restante)
    reevaluar_estado(db, contrato, puede_cancelar=False)
    return aplicaciones


def _avisar_a_cartera(
    db: Session, pago: Pago, contrato: Contrato, *, debia: bool, sobrante: Decimal
) -> None:
    """Unidad 61: un pago que nadie del equipo registro (iniciado antes de cancelar en la
    pasarela, o un cobro de la tarjeta) llega con el contrato cancelado. Se aplica a lo que
    debia, y que se hace con quien paga despues de cancelado (si vuelve, si se le devuelve)
    espera la respuesta 47 de TIMU: hasta entonces lo decide Cartera con la familia."""
    texto = (
        f"Llegó un pago de {formato_cop(pago.valor)} (referencia {pago.referencia_externa}) "
        f"con el contrato {contrato.numero} ya cancelado. "
        f"{'Se aplicó a lo que debía' if debia else 'No debía nada'} y la afiliación sigue "
        "cancelada."
    )
    if sobrante > 0:
        texto += f" Sobran {formato_cop(sobrante)}, que quedan como saldo a favor."
    tareas.crear(
        db,
        titulo="Pago recibido con el contrato cancelado: revisar con la familia",
        area="cartera",
        prioridad="alta",
        vence_en_dias=1,
        descripcion=texto,
        familia_id=contrato.familia_id,
        contrato_id=contrato.id,
        origen="pago_tras_cancelar",
        clave=f"pago_tras_cancelar:{pago.id}",
    )


def registrar_pago_manual(
    db: Session,
    *,
    familia_id: UUID,
    valor: Decimal,
    medio: str,
    referencia: str,
    fecha_pago: datetime | None,
    cuota_id: UUID | None,
    notas: str | None,
    usuario_id: UUID | None,
) -> Pago:
    if db.scalar(select(Pago.id).where(Pago.referencia_externa == referencia)):
        raise Conflicto(f"Ya existe un pago con la referencia {referencia}")
    if cuota_id:
        cuota = db.get(Cuota, cuota_id)
        contrato = db.get(Contrato, cuota.contrato_id) if cuota else None
        if cuota is None or contrato is None or contrato.familia_id != familia_id:
            raise ReglaNegocio("La cuota no pertenece a la familia")
    pago = Pago(
        id=nuevo_id(),
        familia_id=familia_id,
        cuota_id=cuota_id,
        referencia_externa=referencia,
        proveedor="manual",
        medio=medio,
        valor=dinero(valor),
        estado="aprobado",
        fecha_pago=fecha_pago or ahora(),
        registrado_por_id=usuario_id,
        notas=notas,
    )
    db.add(pago)
    db.flush()
    aplicar_pago(db, pago)
    return pago


# --- 6.4 Renovacion ---------------------------------------------------------------------

VENTANA_RENOVACION_DIAS = 90


def detectar_renovaciones(db: Session, dia: date | None = None) -> int:
    dia = dia or hoy()
    creadas = 0
    por_renovar = db.scalars(
        select(Contrato).where(
            Contrato.estado.in_(contratos.VIGENTES),
            Contrato.fecha_renovacion <= dia + timedelta(days=VENTANA_RENOVACION_DIAS),
        )
    )
    for contrato in list(por_renovar):
        creadas += _aislado(db, contrato, partial(_tareas_renovacion, db, contrato, dia)) or 0
    return creadas


def _tareas_renovacion(db: Session, contrato: Contrato, dia: date) -> int:
    contexto = CarteraRenovacion(
        dias_para_renovacion=(contrato.fecha_renovacion - dia).days, estado=contrato.estado
    )
    creadas = 0
    for r in reglas.evaluar(db, contexto, planes=contratos.planes_del_contrato(db, contrato)):
        tarea = tareas.desde_accion(
            db,
            r.accion,
            r.regla,
            familia_id=contrato.familia_id,
            contrato_id=contrato.id,
            clave=f"renovacion:{contrato.id}:{contrato.fecha_renovacion}:{r.regla}",
        )
        creadas += tarea is not None
    return creadas


def renovar(db: Session, contrato: Contrato) -> Contrato:
    if contrato.estado == EstadoAfiliacion.CANCELADA:
        raise ReglaNegocio("El contrato esta cancelado")
    if contrato.fecha_renovacion > hoy() + timedelta(days=VENTANA_RENOVACION_DIAS):
        raise ReglaNegocio("El contrato aun no esta en ventana de renovacion")
    contrato.fecha_renovacion = sumar_meses(contrato.fecha_renovacion, 12)
    db.flush()
    return contrato


def _publicar_estado(db: Session, contrato: Contrato, anterior: EstadoAfiliacion) -> None:
    publicar(
        db,
        EventoDominio(
            EVENTO_ESTADO,
            {
                "contrato_id": str(contrato.id),
                "familia_id": str(contrato.familia_id),
                "estado_anterior": EstadoAfiliacion(anterior).value,
                "estado_nuevo": EstadoAfiliacion(contrato.estado).value,
            },
        ),
    )


def cancelar(db: Session, contrato: Contrato, motivo: str) -> Contrato:
    """6.23-06 y 6.23-07 Cancela el contrato (tambien dentro de la baja de la familia) y, en la
    misma transaccion, lo que dependia de el (problema de diseno 1): las cuotas futuras, la
    tarjeta, las tareas abiertas (salvo las de Cartera si queda deuda) y lo que conecta cada
    dominio de `SIGUEN_A_LA_CANCELACION`. Los preventivos no se cancelan, porque acabaria su
    serie: la bandeja deja fuera a la familia."""
    if contrato.estado == EstadoAfiliacion.CANCELADA:
        raise ReglaNegocio("El contrato ya esta cancelado")
    faltan = [d for d in SIGUEN_A_LA_CANCELACION if d not in _al_cancelar]
    if faltan:
        # Sin aliadas, la familia conservaria sus remisiones por usar; sin servicios, sus
        # visitas seguirian agendadas y en la ruta. Ninguno de los dos avisaria.
        raise RuntimeError(
            f"cartera sin conectar: falta conectar_al_cancelar() de {', '.join(faltan)}"
        )
    anterior = EstadoAfiliacion(contrato.estado)
    contrato.estado = EstadoAfiliacion.CANCELADA
    contrato.fecha_fin = hoy()
    # Cancelado no cubre por su estado: el periodo de una congelada se cierra, para que no deje
    # sin cobertura el contrato que la familia firme despues.
    for abierto in db.scalars(
        select(PeriodoSinCobertura).where(
            PeriodoSinCobertura.contrato_id == contrato.id, PeriodoSinCobertura.hasta.is_(None)
        )
    ):
        abierto.hasta = max(ahora(), abierto.desde + timedelta(microseconds=1))
    for cuota in cuotas_abiertas(db, contrato.id):
        if cuota.fecha_vencimiento > hoy():
            cuota.estado = EstadoCuota.ANULADA
    # Sin contrato no hay nada que cobrar: la tarjeta autorizada deja de usarse.
    for medio in db.scalars(
        select(MedioPagoRecurrente).where(
            MedioPagoRecurrente.familia_id == contrato.familia_id,
            MedioPagoRecurrente.activo.is_(True),
        )
    ):
        medio.activo = False
    db.flush()

    familia = db.get(Familia, contrato.familia_id)
    assert familia is not None
    familias.cambiar_estado(db, familia, EstadoAfiliacion.CANCELADA, motivo)
    familia.cobertura_vuelve = None
    # Lo que queda abierto ya vencio o vence hoy: se sigue cobrando, y su tarea con ello.
    queda_deuda = bool(cuotas_abiertas(db, contrato.id))
    tareas.cerrar_las_de_la_familia(
        db,
        contrato.familia_id,
        f"Se cerró sola: se canceló el contrato ({motivo})",
        salvo_areas=("cartera",) if queda_deuda else (),
    )
    for dominio in SIGUEN_A_LA_CANCELACION:
        _al_cancelar[dominio](db, contrato, motivo)
    _publicar_estado(db, contrato, anterior)
    return contrato


# --- Lo que sigue a la cancelacion en otro dominio ----------------------------------------------
# aliadas (valida la cartera al remitir) y servicios (al agendar) importan cartera, asi que
# cartera no puede importarlos: cada uno le conecta, al importar su service.py (que la API y el
# worker cargan siempre), que hacer con lo suyo cuando un contrato se cancela. Aliadas corta la
# vigencia de las remisiones por usar; servicios cancela lo que no ha empezado.
AlCancelar = Callable[[Session, Contrato, str], None]

# Quienes siguen a la cancelacion, en el orden en que actuan. Sin uno, cancelar falla.
SIGUEN_A_LA_CANCELACION = ("aliadas", "servicios")

_al_cancelar: dict[str, AlCancelar] = {}


def conectar_al_cancelar(dominio: str, seguir: AlCancelar) -> None:
    if dominio not in SIGUEN_A_LA_CANCELACION:
        raise ValueError(f"{dominio} no esta entre los que siguen a la cancelacion")
    _al_cancelar[dominio] = seguir


def url_documento(db: Session, contrato: Contrato) -> dict[str, str]:
    archivo = (
        db.get(Archivo, contrato.documento_archivo_id) if contrato.documento_archivo_id else None
    )
    if archivo is None:
        raise NoEncontrado("El contrato no tiene documento generado")
    return {"url": archivos.url(archivo), "sha256": archivo.sha256}


# --- Listado de cartera ----------------------------------------------------------------------


def _cartera(*, estado: str | None, ciudad: str | None, q: str | None) -> tuple[Select[Any], Any]:
    """Los contratos con su saldo vencido y la fecha de la cuota abierta mas antigua, con los
    filtros comunes a las vistas de la bandeja."""
    vencidas = (
        select(
            Cuota.contrato_id,
            func.sum(Cuota.valor - Cuota.valor_pagado).label("saldo"),
            func.min(Cuota.fecha_vencimiento).label("desde"),
        )
        .where(Cuota.estado.in_(EstadoCuota.ABIERTAS), Cuota.fecha_vencimiento < hoy())
        .group_by(Cuota.contrato_id)
        .subquery()
    )
    stmt = (
        select(
            Contrato,
            Familia.titular_nombre,
            Familia.ciudad,
            vencidas.c.saldo,
            vencidas.c.desde,
        )
        .join(Familia, Familia.id == Contrato.familia_id)
        .outerjoin(vencidas, vencidas.c.contrato_id == Contrato.id)
    )
    if estado:
        stmt = stmt.where(Contrato.estado == estado)
    if ciudad:
        stmt = stmt.where(Familia.ciudad == ciudad)
    if q:
        patron = f"%{q}%"
        stmt = stmt.where(
            Familia.titular_nombre.ilike(patron)
            | Familia.documento.ilike(patron)
            | Contrato.numero.ilike(patron)
        )
    return stmt, vencidas


def _por_renovar() -> Any:
    """La misma ventana que `renovar` y `detectar_renovaciones`: lo que ya se puede renovar."""
    return Contrato.estado.in_(contratos.VIGENTES) & (
        Contrato.fecha_renovacion <= hoy() + timedelta(days=VENTANA_RENOVACION_DIAS)
    )


def recuentos_cartera(
    db: Session, *, estado: str | None = None, ciudad: str | None = None, q: str | None = None
) -> dict[str, int]:
    """Cuantos contratos hay en cada vista de la bandeja, con los mismos filtros."""
    stmt, vencidas = _cartera(estado=estado, ciudad=ciudad, q=q)

    def contar(condicion: Any = None) -> int:
        consulta = stmt if condicion is None else stmt.where(condicion)
        return db.scalar(select(func.count()).select_from(consulta.subquery())) or 0

    return {
        "en_mora": contar(vencidas.c.saldo > 0),
        "por_renovar": contar(_por_renovar()),
        "todos": contar(),
    }


def listar_contratos(
    db: Session,
    *,
    estado: str | None = None,
    ciudad: str | None = None,
    q: str | None = None,
    solo_mora: bool = False,
    por_renovar: bool = False,
    orden: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[dict[str, Any]], int]:
    """Contratos con su saldo vencido y dias de mora (de la cuota abierta mas antigua), los mas
    atrasados primero; los que estan por renovar, los que vencen antes primero. `orden` cambia
    eso (DEU-79): `saldo`, el mayor saldo vencido primero; `titular`, por nombre."""
    dia = hoy()
    stmt, vencidas = _cartera(estado=estado, ciudad=ciudad, q=q)
    if solo_mora:
        stmt = stmt.where(vencidas.c.saldo > 0)
    if por_renovar:
        stmt = stmt.where(_por_renovar())
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    if orden == "saldo":
        clausulas: tuple[Any, ...] = (vencidas.c.saldo.desc().nulls_last(), Contrato.numero)
    elif orden == "titular":
        clausulas = (Familia.titular_nombre, Contrato.numero)
    elif por_renovar:
        clausulas = (Contrato.fecha_renovacion, Contrato.numero)
    else:
        clausulas = (vencidas.c.desde.asc().nulls_last(), Contrato.numero)
    filas = db.execute(stmt.order_by(*clausulas).limit(limit).offset(offset)).all()
    # Los planes de cada contrato de la pagina: uno por peludo, sin repetir.
    planes_de: dict[UUID, dict[str, str]] = {}
    for contrato_id, nombre, color in db.execute(
        select(AfiliacionMascota.contrato_id, Plan.nombre, Plan.color)
        .join(Plan, Plan.id == AfiliacionMascota.plan_id)
        .where(
            AfiliacionMascota.contrato_id.in_([fila[0].id for fila in filas]),
            AfiliacionMascota.activa.is_(True),
        )
    ).tuples():
        planes_de.setdefault(contrato_id, {})[nombre] = color
    ventana = dia + timedelta(days=VENTANA_RENOVACION_DIAS)
    return [
        {
            "id": c.id,
            "numero": c.numero,
            "familia_id": c.familia_id,
            "titular": titular,
            "ciudad": ciudad_familia,
            "plan": ", ".join(sorted(planes_de.get(c.id, {}))),
            "planes": [
                {"nombre": n, "color": color}
                for n, color in sorted(planes_de.get(c.id, {}).items())
            ],
            "estado": c.estado,
            "periodicidad": c.periodicidad,
            "valor_mensual": dinero(c.valor_mensual),
            "valor_periodo": dinero(c.valor_periodo),
            "saldo_vencido": dinero(saldo),
            "dias_mora": (dia - desde).days if desde else 0,
            "fecha_renovacion": c.fecha_renovacion,
            "renovable": c.estado in contratos.VIGENTES and c.fecha_renovacion <= ventana,
        }
        for c, titular, ciudad_familia, saldo, desde in filas
    ], int(total)


# --- 6.2 Estado de cuenta ---------------------------------------------------------------


def obtener_contrato(db: Session, contrato_id: UUID) -> Contrato:
    contrato = db.get(Contrato, contrato_id)
    if contrato is None:
        raise NoEncontrado("Contrato no encontrado")
    return contrato


def estado_cuenta(db: Session, familia_id: UUID, max_cuotas: int = 24) -> dict[str, Any]:
    contrato = contratos.contrato_vigente(db, familia_id)
    if contrato is None:
        contrato = db.scalar(
            select(Contrato)
            .where(Contrato.familia_id == familia_id)
            .order_by(Contrato.fecha_inicio.desc())
        )
    if contrato is None:
        raise NoEncontrado("La familia no tiene contratos")
    cuotas = list(
        db.scalars(
            select(Cuota)
            .where(Cuota.contrato_id == contrato.id)
            .order_by(Cuota.fecha_vencimiento.desc(), Cuota.tipo)
            .limit(max_cuotas)
        )
    )
    pagos = list(
        db.scalars(
            select(Pago)
            .where(Pago.familia_id == familia_id)
            .order_by(Pago.created_at.desc())
            .limit(max_cuotas)
        )
    )
    abiertas = cuotas_abiertas(db, contrato.id)
    dia = hoy()
    saldo = sum((dinero(c.valor) - dinero(c.valor_pagado) for c in abiertas), dinero(0))
    vencido = sum(
        (dinero(c.valor) - dinero(c.valor_pagado) for c in abiertas if c.fecha_vencimiento < dia),
        dinero(0),
    )
    proxima = next((c for c in abiertas if c.fecha_vencimiento >= dia), None)
    if proxima:
        proximo_cobro = {"fecha": proxima.fecha_vencimiento, "valor": dinero(proxima.valor)}
    else:
        regulares = [c for c in cuotas if c.tipo == "cuota"]
        ultima = max(regulares, key=lambda c: c.periodo, default=None)
        per = _siguiente(ultima) if ultima else periodo(dia)
        proximo_cobro = {
            "fecha": contratos.vencimiento_de(contrato, per),
            "valor": max(
                dinero(contrato.valor_periodo) - dinero(contrato.saldo_a_favor), dinero(0)
            ),
        }
    return {
        "contrato": contrato,
        "mascotas": peludos(db, contrato),
        "estado": contrato.estado,
        "saldo_pendiente": saldo,
        "saldo_vencido": vencido,
        "saldo_a_favor": dinero(contrato.saldo_a_favor),
        "dias_mora": _dias_mora(abiertas, dia),
        "proximo_cobro": proximo_cobro if contrato.estado != EstadoAfiliacion.CANCELADA else None,
        "cuotas": cuotas,
        "pagos": pagos,
    }


# DEU-75: el listado de familias se ordena por urgencia, los dias de mora de la cuota abierta mas
# atrasada (`dias_mora` lo pone al dia `revisar_mora`). Sin cuotas abiertas, cero.
familias.conectar_orden(
    "urgencia",
    select(func.coalesce(func.max(Cuota.dias_mora), 0))
    .join(Contrato, Contrato.id == Cuota.contrato_id)
    .where(Contrato.familia_id == Familia.id, Cuota.estado.in_(EstadoCuota.ABIERTAS))
    .correlate(Familia)
    .scalar_subquery(),
)


# --- Devolucion de un pago sin afiliacion (unidad 66) ------------------------------------------


def pagos_por_devolver(db: Session, familia_id: UUID) -> list[Pago]:
    """Lo que pago la familia y no quedo en un contrato (una afiliacion rechazada): aprobado y sin
    contrato. Lo devuelve una persona por fuera de la plataforma."""
    return list(
        db.scalars(
            select(Pago)
            .where(
                Pago.familia_id == familia_id,
                Pago.estado == EstadoPago.APROBADO,
                Pago.contrato_id.is_(None),
            )
            .order_by(Pago.id)
        )
    )


def registrar_devolucion(db: Session, pago: Pago, nota: str, usuario_id: UUID) -> Pago:
    """Quien devolvio el pago lo registra: queda reversado, con su nota, y se cierra su tarea.
    Solo un pago aprobado que no quedo en un contrato: el de un contrato se gestiona en cartera."""
    if pago.estado != EstadoPago.APROBADO or pago.contrato_id is not None:
        raise ReglaNegocio("Solo se devuelve un pago aprobado que no quedo en un contrato")
    pago.estado = EstadoPago.REVERSADO
    marca = f"Devuelto el {hoy():%d/%m/%Y}: {nota.strip()}"
    pago.notas = f"{pago.notas}. {marca}" if pago.notas else marca
    pago.registrado_por_id = pago.registrado_por_id or usuario_id
    tarea = db.scalar(select(Tarea).where(Tarea.clave == f"devolucion_pago:{pago.id}"))
    if tarea is not None and tarea.estado != "cerrada":
        tareas.cerrar(db, tarea, marca)
    db.flush()
    return pago
