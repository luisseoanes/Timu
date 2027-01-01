"""Portal de familias (F3-POR). Cada funcion recibe la familia del usuario conectado y
verifica que lo pedido sea suyo: una mascota, un servicio o un pago ajeno da el mismo
404 que uno inexistente."""

from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import nuevo_id
from app.core.enums import (
    MODALIDADES_EN_CASA,
    PROGRAMADOS,
    EstadoAfiliacion,
    EstadoServicio,
    MedioAutorizacion,
    ModoAtencion,
    TipoServicio,
)
from app.core.errores import Conflicto, NoEncontrado, ReglaNegocio
from app.core.tiempo import ahora, con_punto, con_zona, fin_del_dia, hoy, momento_en_palabras
from app.integrations.payments import construir_link_pago
from app.modules.afiliaciones import altas
from app.modules.cartera import contratos
from app.modules.cartera import service as cartera
from app.modules.cartera.models import AplicacionPago, Cuota, Pago
from app.modules.cartera.periodos import centavos, dinero, nombre_cuota
from app.modules.catalogos import service as catalogos
from app.modules.catalogos.models import TipoServicioCatalogo
from app.modules.clinica import service as clinica
from app.modules.clinica.models import AdjuntoClinico, HistoriaClinica
from app.modules.familias import service as familias
from app.modules.familias.models import Familia, Mascota
from app.modules.familias.schemas import FamiliaUpdate
from app.modules.institucional import service as institucional
from app.modules.planes import service as planes
from app.modules.portal import documento
from app.modules.servicios import cobertura
from app.modules.servicios import service as servicios
from app.modules.servicios.models import Servicio

PREFIJO_PAGO = "POR-"
# Lo que la familia puede agendar sola; lo demas pasa por el equipo.
MODALIDADES_AUTOGESTION = (TipoServicio.DOMICILIARIO, TipoServicio.PREVENTIVO, TipoServicio.CLINICO)


def mascota_propia(db: Session, familia: Familia, mascota_id: UUID) -> Mascota:
    mascota = db.get(Mascota, mascota_id)
    if mascota is None or mascota.familia_id != familia.id:
        raise NoEncontrado("Mascota no encontrada")
    return mascota


def _servicio_propio(db: Session, familia: Familia, servicio_id: UUID) -> Servicio:
    servicio = db.get(Servicio, servicio_id)
    if servicio is None or servicio.familia_id != familia.id:
        raise NoEncontrado("Servicio no encontrado")
    return servicio


# --- Seccion 14 Plan vigente -------------------------------------------------------------------


def _motivo_sin_agendar(contrato: Any) -> str | None:
    """Por que la familia no puede agendar sola ahora, en sus palabras, o None si puede. Son las
    causas del contrato de `servicios.elegibilidad`; las de cada cita (el cupo, la mascota) las
    dice el backend al agendar. En la espera para reactivar si agenda, para despues de que
    vuelva la cobertura (respuesta 48): lo dice el aviso."""
    if contrato.fecha_renovacion < hoy():
        return servicios.PLAN_VENCIDO
    if contrato.estado == EstadoAfiliacion.CONGELADA:
        return servicios.PLAN_EN_PAUSA
    if contrato.estado not in (EstadoAfiliacion.ACTIVA, EstadoAfiliacion.EN_MORA):
        return "Escríbenos por WhatsApp para agendar."
    return None


def _aviso_pausa(contrato: Any, sin: contratos.SinCobertura | None) -> str | None:
    """Que sigue disponible con cuotas vencidas, dicho de frente (R4-CIE-02). En mora, los dias de
    gracia de la respuesta 47 de TIMU: todo el plan, salvo agregar un peludo (provisional: TIMU no
    lo dijo). En pausa, ningun servicio del plan, tampoco la orientacion virtual (respuesta del
    2026-12-04). Pagado, la espera de 24 horas habiles con la hora en que vuelve (48 y 59)."""
    if contrato.estado == EstadoAfiliacion.CONGELADA:
        return (
            "Mientras el plan esté en pausa no tienes ningún servicio del plan: no se agendan "
            "visitas, no se agregan peludos y no puedes hablar con un veterinario por el plan. Al "
            "pagar lo vencido, la cobertura vuelve 24 horas hábiles después."
        )
    if sin is not None and sin.vuelve is not None:
        vuelve = momento_en_palabras(sin.vuelve)
        return (
            con_punto(f"Recibimos tu pago: la cobertura de tu plan vuelve {vuelve}")
            + " Ya puedes agendar visitas para cuando vuelva, y desde entonces podrás hablar "
            "con un veterinario y agregar peludos."
        )
    if contrato.estado == EstadoAfiliacion.EN_MORA:
        return (
            "Tienes cuotas vencidas, y mientras tanto sigues con todos los servicios del plan, "
            "salvo agregar peludos. Págalas pronto para que tu plan no quede en pausa."
        )
    return None


def _motivo_sin_orientacion(sin: contratos.SinCobertura | None) -> str | None:
    if sin is None:
        return None
    if sin.vuelve is None:
        return "Con el plan en pausa no puedes hablar con un veterinario por el plan."
    vuelve = momento_en_palabras(sin.vuelve)
    return con_punto(f"Podrás hablar con un veterinario cuando vuelva la cobertura, {vuelve}")


def plan(db: Session, familia: Familia) -> dict[str, Any]:
    """La afiliacion vigente: cada peludo con su plan, lo que paga y sus beneficios con el
    cupo que le queda (cada uno tiene el suyo)."""
    contrato = contratos.contrato_vigente(db, familia.id)
    if contrato is None:
        raise NoEncontrado("La familia no tiene un plan vigente")
    sin = contratos.sin_cobertura(db, contrato)
    peludos = []
    for linea in contratos.lineas(db, contrato):
        p = planes.obtener(db, linea.plan_id)
        mascota = db.get(Mascota, linea.mascota_id)
        assert mascota is not None
        beneficios = [
            {
                "beneficio_codigo": c.beneficio_codigo,
                "nombre": c.nombre,
                "cupo": c.cupo,
                "periodo": c.periodo,
                "usados": c.usados,
                "disponibles": c.disponibles,
                "cobertura_pct": c.cobertura_pct,
                # El primer dia que lo cubre, si esta en carencia: antes salia como disponible.
                "empieza": c.empieza,
            }
            for c in cobertura.del_plan(db, contrato, linea, hoy())
        ]
        peludos.append(
            {
                "mascota_id": linea.mascota_id,
                "mascota": mascota.nombre,
                "plan": p.nombre,
                # El color del catalogo (manual de marca, regla 5): el portal no lo deduce.
                "color": p.color,
                "valor_mensual": dinero(linea.valor_mensual),
                "afiliado_desde": linea.afiliado_desde,
                "beneficios": beneficios,
            }
        )
    # 6.5 Respuesta 63 (unidad 70): sin domicilio no se ofrece lo que va a casa, y se dice por que.
    modo = catalogos.modo_atencion(db, familia.ciudad)
    # Y la consulta en la clinica, solo si su municipio va a ella (2026-12-08).
    sin_clinica = servicios.sin_la_clinica(db, familia.ciudad)
    # O en una aliada, que la gestiona TIMU (respuestas 67 y 68; unidad 72b, parte 4b).
    en_aliada = servicios.consulta_en_aliada(db, familia.ciudad)
    modalidades = tuple(
        m
        for m in MODALIDADES_AUTOGESTION
        if not (modo == ModoAtencion.SIN_DOMICILIO and m in MODALIDADES_EN_CASA)
        and not (sin_clinica and m == TipoServicio.CLINICO)
    )
    return {
        "mascotas": peludos,
        "estado": contrato.estado,
        "motivo_sin_agendar": _motivo_sin_agendar(contrato),
        "motivo_sin_alta": altas.motivo_sin_alta(db, contrato),
        "aviso_pausa": _aviso_pausa(contrato, sin),
        # Sin cobertura no hay orientacion virtual (unidad 64a): el portal no la ofrece.
        "motivo_sin_orientacion": _motivo_sin_orientacion(sin),
        # Cuando vuelve la cobertura en la espera para reactivar; vacio si cubre o si esta
        # congelada.
        "cobertura_vuelve": sin.vuelve if sin else None,
        # Como es la atencion en casa en su municipio, en sus palabras; None si se va a domicilio.
        "atencion_en_casa": catalogos.atencion_en_casa_de(
            db, familia.ciudad, institucional.ciudad_de_la_clinica(db)
        ),
        "modo_atencion": modo,
        # Texto decidido con el usuario el 2026-12-20: ni la clinica, que se sabe al emitir, ni el
        # reembolso, sin construir (AD-01).
        "consulta_en_aliada": (
            f"En {familia.ciudad}, la consulta en clínica es en una clínica aliada. Pídela aquí y"
            " el equipo de TIMU la gestiona."
            if en_aliada
            else None
        ),
        "tipos_agendables": [
            {"codigo": t.codigo, "nombre": t.nombre, "modalidad": t.modalidad}
            for t in db.scalars(
                select(TipoServicioCatalogo)
                .where(
                    TipoServicioCatalogo.activo.is_(True),
                    or_(
                        TipoServicioCatalogo.modalidad.in_(modalidades),
                        TipoServicioCatalogo.id == (en_aliada.id if en_aliada else None),
                    ),
                )
                .order_by(TipoServicioCatalogo.nombre)
            )
        ],
        "periodicidad": contrato.periodicidad,
        "valor_periodo": dinero(contrato.valor_periodo),
        "valor_mensual": dinero(contrato.valor_mensual),
        "fecha_inicio": contrato.fecha_inicio,
        "fecha_renovacion": contrato.fecha_renovacion,
        # Uno creado por fuera de la afiliacion (la demostracion, o lo que llegue de Notarius) no
        # tiene PDF: el portal no ofrece abrirlo.
        "contrato_en_pdf": contrato.documento_archivo_id is not None,
    }


# --- Seccion 14 Historia y carnet ---------------------------------------------------------


def historia(db: Session, familia: Familia, mascota_id: UUID) -> list[dict[str, Any]]:
    """Solo lo firmado y sin las notas de uso interno del equipo medico."""

    mascota = mascota_propia(db, familia, mascota_id)
    return [
        clinica.presentar(e, "familia")
        for e in clinica.historia(db, mascota.id, solo_firmadas=True)
    ]


def url_adjunto(db: Session, familia: Familia, adjunto_id: UUID) -> dict[str, str]:
    adjunto = db.get(AdjuntoClinico, adjunto_id)
    entrada = db.get(HistoriaClinica, adjunto.historia_id) if adjunto else None
    if entrada is None or entrada.familia_id != familia.id or entrada.estado != "firmada":
        raise NoEncontrado("Adjunto no encontrado")
    return clinica.url_adjunto(db, adjunto_id, "familia")


def adjuntos(db: Session, familia: Familia, historia_id: UUID) -> list[Any]:
    entrada = db.get(HistoriaClinica, historia_id)
    if entrada is None or entrada.familia_id != familia.id or entrada.estado != "firmada":
        raise NoEncontrado("Entrada no encontrada")
    return clinica.adjuntos(db, historia_id)


# --- Seccion 14 Autogestion de servicios -------------------------------------------------------


def _tipo_autogestionable(db: Session, familia: Familia, codigo: str) -> Any:
    """Lo que la familia gestiona sola y, donde se ofrece, la consulta en una aliada."""
    tipo = servicios.tipo_servicio(db, codigo)
    en_aliada = servicios.consulta_en_aliada(db, familia.ciudad)
    if tipo.modalidad not in MODALIDADES_AUTOGESTION and tipo is not en_aliada:
        raise ReglaNegocio("Ese tipo de servicio se solicita a traves del equipo de TIMU")
    return tipo


def disponibilidad(db: Session, familia: Familia, fecha: date, tipo_codigo: str) -> list[Any]:
    tipo = _tipo_autogestionable(db, familia, tipo_codigo)
    if tipo.modalidad == TipoServicio.ALIADA:
        return []  # la cita la da la aliada
    return _horarios(db, familia, tipo, fecha)


def _horarios(db: Session, familia: Familia, tipo: Any, fecha: date) -> list[Any]:
    cupos = servicios.disponibilidad(db, fecha, familia.ciudad, tipo)
    contrato = contratos.contrato_vigente(db, familia.id)
    sin = contratos.sin_cobertura(db, contrato) if contrato is not None else None
    if sin is None or (vuelve := sin.vuelve) is None:
        return cupos
    # En la espera para reactivar, del dia en que vuelve la cobertura solo las horas que ya cubre.
    return [c for c in cupos if c.inicio >= vuelve]


# Hasta donde se busca un dia con horarios: mas alla no se propone ninguno.
DIAS_POR_DELANTE = 31


def _con_horarios(db: Session, familia: Familia, tipo: Any, desde: date | None) -> date | None:
    """El primer dia desde ese en que ademas queda algun horario: el portal abre ahi el calendario
    y lo dice, y el primero de enero puede estar bloqueado."""
    if desde is None:
        return None
    dias = (desde + timedelta(days=n) for n in range(DIAS_POR_DELANTE))
    return next(
        (d for d in dias if any(c.disponibles > 0 for c in _horarios(db, familia, tipo, d))), None
    )


def agendar(
    db: Session,
    familia: Familia,
    *,
    mascota_id: UUID,
    tipo_codigo: str,
    inicio: datetime,
    observaciones: str | None,
) -> Servicio:
    """Mismas reglas que el panel: elegibilidad (plan, cartera, cupo) y cupo real."""

    mascota = mascota_propia(db, familia, mascota_id)
    tipo = _tipo_autogestionable(db, familia, tipo_codigo)
    if tipo.modalidad == TipoServicio.ALIADA:
        raise ReglaNegocio("Esa consulta se pide sin fecha: la gestiona el equipo de TIMU")
    if tipo.modalidad == TipoServicio.PREVENTIVO:
        # DEU-3 Una visita preventiva sin su preventivo no aplicaba nada al completarse.
        raise ReglaNegocio("Elige cuál de sus preventivos vas a agendar")
    return servicios.agendar(
        db,
        familia=familia,
        mascota=mascota,
        tipo=tipo,
        inicio=inicio,
        observaciones=f"[portal] {observaciones}" if observaciones else "[portal]",
        # Lo que la familia agenda en el portal es su autorizacion (problema de diseno 9).
        familia_autorizo=servicios.AutorizacionFamilia(
            medio=MedioAutorizacion.PORTAL, por_id=familia.usuario_portal_id
        ),
    )


def solicitar(
    db: Session,
    familia: Familia,
    *,
    mascota_id: UUID,
    tipo_codigo: str,
    observaciones: str | None,
    fecha: date | None = None,
) -> Servicio:
    """6.5-03 «Pedir que TIMU lo revise» (problema de diseno 14): la solicitud sin fecha, por el
    portal y a nombre de quien entro, con los motivos si no es elegible (los de `fecha`, si eligio
    un dia que no se podia). La revisa Atencion."""
    mascota = mascota_propia(db, familia, mascota_id)
    tipo = _tipo_autogestionable(db, familia, tipo_codigo)
    if tipo.modalidad == TipoServicio.PREVENTIVO:
        raise ReglaNegocio("Elige cuál de sus preventivos vas a agendar")
    if _solicitud_abierta(db, familia, mascota.id, tipo.codigo) is not None:
        raise ReglaNegocio(YA_PEDIDA)
    assert familia.usuario_portal_id is not None
    return servicios.solicitar(
        db,
        familia=familia,
        mascota=mascota,
        tipo=tipo,
        canal=MedioAutorizacion.PORTAL,
        por_id=familia.usuario_portal_id,
        observaciones=observaciones,
        fecha=fecha,
    )


def elegibilidad(
    db: Session, familia: Familia, mascota_id: UUID, tipo_codigo: str, fecha: date | None = None
) -> dict[str, Any]:
    """Unidad 8c (problema de diseno 14): si puede agendarlo ese dia (hoy, si no lo dice) y, si
    no, por que, con sus palabras, y el primer dia con horarios en que si, donde el portal abre el
    calendario (unidad 13). Puede pedir que TIMU lo revise salvo con el plan en pausa o vencido,
    que tienen su aviso, en la espera para reactivar y en carencia, que acaban solas y el equipo
    tampoco puede adelantar, y en un preventivo, que se agenda desde su preventivo. La consulta en
    una aliada se pide siempre, tambien si puede: no tiene franjas de TIMU (unidad 72b, parte 4b) ni
    fecha que elegir, asi que su cupo y su carencia son los de hoy. `si_antes`, lo que puede hacer
    en carencia si no puede esperar."""
    mascota = mascota_propia(db, familia, mascota_id)
    tipo = _tipo_autogestionable(db, familia, tipo_codigo)
    en_aliada = tipo.modalidad == TipoServicio.ALIADA
    para = fin_del_dia(fecha) if fecha is not None and not en_aliada else None
    resultado = servicios.elegibilidad(db, familia, mascota, tipo, para or fin_del_dia(hoy()))
    if en_aliada:
        resultado = resultado.sin_la_espera()
    contrato = contratos.contrato_vigente(db, familia.id)
    ya_pedida = _solicitud_abierta(db, familia, mascota.id, tipo.codigo) is not None
    puede_pedir = (
        (not resultado.elegible or en_aliada)
        and not resultado.acaba_sola
        and not ya_pedida
        and contrato is not None
        and _motivo_sin_agendar(contrato) is None
        and tipo.modalidad != TipoServicio.PREVENTIVO
    )
    return {
        "elegible": resultado.elegible,
        "motivos": resultado.para_la_familia,
        "desde": None if en_aliada else _con_horarios(db, familia, tipo, resultado.desde),
        "puede_pedir": puede_pedir,
        "ya_pedida": ya_pedida,
        "si_antes": _si_antes(resultado, en_aliada),
    }


# TIMU lo dice de quien esta sin cobertura: puede «solicitar el servicio como particular y asumir su
# costo» (respuesta 48). De la carencia no dice nada: es lectura nuestra, decidida con el usuario el
# 2026-12-25 y pendiente de confirmar con la 12. La plataforma aun no los agenda (AD-02).
COMO_PARTICULAR = (
    "Si la necesita antes, puedes pedirla por WhatsApp como servicio particular, con su costo."
)


def _si_antes(resultado: servicios.Elegibilidad, en_aliada: bool) -> str | None:
    if not (resultado.en_carencia and resultado.acaba_sola):
        return None
    # Sin calendario que abrir en ese dia, se dice.
    return f"Podrás pedirla desde ese día. {COMO_PARTICULAR}" if en_aliada else COMO_PARTICULAR


YA_PEDIDA = "Ya le pediste a TIMU que revise esta cita. Verás la respuesta en «Tus citas»."


def _solicitud_abierta(
    db: Session, familia: Familia, mascota_id: UUID, tipo_codigo: str
) -> Servicio | None:
    """La solicitud del mismo peludo y servicio que TIMU aun no resuelve: no se pide otra
    (decidido con el usuario el 2026-12-15)."""
    return db.scalar(
        select(Servicio)
        .where(
            Servicio.familia_id == familia.id,
            Servicio.mascota_id == mascota_id,
            Servicio.tipo_codigo == tipo_codigo,
            Servicio.estado == EstadoServicio.SOLICITADO,
        )
        .limit(1)
    )


def _a_tiempo(servicio: Servicio) -> bool:
    limite = ahora() + timedelta(hours=settings.PORTAL_ANTELACION_HORAS)
    return servicio.programado_para is not None and con_zona(servicio.programado_para) >= limite


def que_puede(servicio: Servicio) -> dict[str, Any]:
    """Lo que la familia puede hacer sola con una cita, y por que no si hay algo que no. Lo
    usan el listado (el portal no copia las reglas) y `reprogramar` y `cancelar`."""
    if servicio.estado == EstadoServicio.SOLICITADO:
        # Unidad 8d-1 (decidido con el usuario el 2026-12-15): la solicitud no tiene fecha que pida
        # antelacion, y se cancela siempre; no se cambia (se cancela y se pide otra).
        return {"puede_cambiar": False, "puede_cancelar": True, "sin_cambios": None}
    if servicio.estado == EstadoServicio.AUTORIZADO:
        # Lo autorizado que no pudo quedar en su fecha tampoco tiene horario: su fecha ya no vale
        # para la antelacion (revisor de diseno de la 8d-3, decidido con el usuario el 2026-12-17).
        return {"puede_cambiar": False, "puede_cancelar": True, "sin_cambios": None}
    if servicios.lo_sigue_su_remision(servicio):
        # Hay que anular su codigo, y la cita la da la clinica: ni cambia ni se cancela sola
        # (decidido con el usuario el 2026-12-21).
        abierta = servicio.estado in PROGRAMADOS
        return {
            "puede_cambiar": False,
            "puede_cancelar": False,
            "sin_cambios": "Para cancelarla, escríbenos por WhatsApp." if abierta else None,
        }
    cambiar = servicio.estado in PROGRAMADOS and servicio.ruta_id is None
    cancelar = servicio.estado in (*PROGRAMADOS, EstadoServicio.PENDIENTE_AUTORIZACION)
    motivo = None
    if (cambiar or cancelar) and not _a_tiempo(servicio):
        cambiar = cancelar = False
        motivo = (
            f"Faltan menos de {settings.PORTAL_ANTELACION_HORAS} horas: para cambiarla o "
            "cancelarla, escríbenos por WhatsApp."
        )
    elif servicio.estado in PROGRAMADOS and not cambiar:
        motivo = "Ya está en la ruta del día: para cambiarla, escríbenos por WhatsApp."
    return {"puede_cambiar": cambiar, "puede_cancelar": cancelar, "sin_cambios": motivo}


def al_reprogramar(db: Session, familia: Familia, servicio_id: UUID, fecha: date) -> dict[str, Any]:
    """Si puede cambiar esa cita a ese dia y, si no, por que y desde cual si. A un mes o un ano sin
    cupo la mueve el equipo, y se le dice que escriba (textos decididos con el usuario el
    2026-12-25)."""
    servicio = _servicio_propio(db, familia, servicio_id)
    puede = que_puede(servicio)
    if not puede["puede_cambiar"]:
        return {"puede": False, "motivo": puede["sin_cambios"] or SIN_CAMBIOS, "desde": None}
    mover = servicios.al_mover(db, servicio, fin_del_dia(fecha))
    if mover.impide is None:
        return {"puede": True, "motivo": None, "desde": None}
    motivo = mover.impide.familia
    if mover.sin_cupo:
        motivo += " Elige otra fecha o, si tiene que ser esta, escríbenos por WhatsApp."
    tipo = servicios.tipo_servicio(db, servicio.tipo_codigo)
    desde = _con_horarios(db, familia, tipo, mover.impide.desde)
    return {"puede": False, "motivo": motivo, "desde": desde}


SIN_CAMBIOS = "Esa cita ya no se puede cambiar desde el portal"


def _del_portal(motivo: str) -> str:
    """El motivo que escribio la familia, marcado para el equipo y sin pasarse de lo que cabe."""
    return f"[portal] {motivo}"[: servicios.LARGO_MOTIVO]


def reprogramar(
    db: Session, familia: Familia, servicio_id: UUID, inicio: datetime, motivo: str
) -> Servicio:
    servicio = _servicio_propio(db, familia, servicio_id)
    puede = que_puede(servicio)
    if not puede["puede_cambiar"]:
        raise ReglaNegocio(puede["sin_cambios"] or SIN_CAMBIOS)
    return servicios.reprogramar(db, servicio, inicio, _del_portal(motivo))


def su_visita(servicio: Servicio) -> dict[str, Any]:
    """La franja de llegada y quien va, solo mientras la visita tenga ruta: sin ella, la que se le
    dijo ya no vale y todavia no hay otra."""
    campos = ("llegada_desde", "llegada_hasta", "atiende_nombre")
    return {c: getattr(servicio, c) if servicio.ruta_id else None for c in campos}


def puede_confirmar(servicio: Servicio) -> bool:
    """6.5-13 Si la familia puede confirmar la cita (decidido con el usuario el 2026-12-19): la de
    la clinica, desde que se programa; la visita a casa, cuando ya esta en una ruta, porque antes
    no hay franja de llegada ni quien va. El equipo registra su respuesta cuando sea."""
    if servicios.por_que_no_se_confirma(servicio) is not None:
        return False
    return servicio.tipo not in MODALIDADES_EN_CASA or servicio.ruta_id is not None


def confirmar(
    db: Session, familia: Familia, servicio_id: UUID, programado_para: datetime
) -> Servicio:
    """Confirma la fecha que la familia vio: si TIMU la movio mientras la miraba, no confirma la
    otra (como `cancelar`)."""
    servicio = _servicio_propio(db, familia, servicio_id)
    if servicio.programado_para is None or con_zona(servicio.programado_para) != con_zona(
        programado_para
    ):
        raise Conflicto("Esta cita cambió mientras la mirabas. Revisa su nueva fecha.")
    if servicio.estado != EstadoServicio.CONFIRMADO and not puede_confirmar(servicio):
        raise ReglaNegocio("Esa cita ya no se puede confirmar desde el portal")
    return servicios.confirmar(
        db, servicio, medio=MedioAutorizacion.PORTAL, por_id=familia.usuario_portal_id
    )


def cancelar(
    db: Session, familia: Familia, servicio_id: UUID, motivo: str, estado_visto: str
) -> Servicio:
    """Cancela lo que la familia vio: si cambio mientras tenia el modal abierto (TIMU agendo su
    solicitud), no cancela otra cosa (unidad 8d-3, IF-6)."""
    servicio = _servicio_propio(db, familia, servicio_id)
    if servicio.estado != estado_visto:
        raise Conflicto(
            "Esta cita cambió mientras la mirabas. Revisa cómo quedó antes de cancelarla."
        )
    puede = que_puede(servicio)
    if not puede["puede_cancelar"]:
        raise ReglaNegocio(
            puede["sin_cambios"] or "Esa cita ya no se puede cancelar desde el portal"
        )
    return servicios.cambiar_estado(db, servicio, EstadoServicio.CANCELADO, _del_portal(motivo))


def servicios_de(db: Session, familia: Familia, incluir_pasados: bool) -> list[Servicio]:
    stmt = select(Servicio).where(Servicio.familia_id == familia.id)
    if not incluir_pasados:
        stmt = stmt.where(
            Servicio.estado.in_(
                (
                    # La solicitud sin fecha, «Por confirmar» mientras TIMU la revisa (unidad 8c).
                    EstadoServicio.SOLICITADO,
                    *PROGRAMADOS,
                    EstadoServicio.PENDIENTE_AUTORIZACION,
                    EstadoServicio.AUTORIZADO,
                    EstadoServicio.EN_RUTA,
                    EstadoServicio.EN_ATENCION,
                )
            )
        )
    return list(db.scalars(stmt.order_by(Servicio.programado_para.desc()).limit(200)))


# --- Seccion 14 Pagos en linea -----------------------------------------------------------------


def iniciar_pago(db: Session, familia: Familia, cuota_id: UUID | None) -> tuple[Pago, str]:
    """Pago de una cuota o de todo lo pendiente. Lo confirma el webhook de la pasarela,
    que aplica el pago y actualiza el estado de la familia al instante."""

    contrato = contratos.contrato_vigente(db, familia.id)
    if contrato is None:
        raise ReglaNegocio("La familia no tiene un contrato vigente")
    abiertas = cartera.cuotas_abiertas(db, contrato.id)
    if cuota_id is not None:
        abiertas = [c for c in abiertas if c.id == cuota_id]
        if not abiertas:
            raise NoEncontrado("Cuota no encontrada o ya pagada")
    valor = sum((dinero(c.valor) - dinero(c.valor_pagado) for c in abiertas), Decimal(0))
    if valor <= 0:
        raise ReglaNegocio("No hay saldo pendiente por pagar")
    pago = Pago(
        id=nuevo_id(),
        familia_id=familia.id,
        contrato_id=contrato.id,
        cuota_id=cuota_id,
        referencia_externa=f"{PREFIJO_PAGO}{uuid4().hex[:20].upper()}",
        proveedor="wompi",
        valor=dinero(valor),
        estado="pendiente",
    )
    db.add(pago)
    db.flush()
    enlace = construir_link_pago(
        pago.referencia_externa,
        centavos(pago.valor),
        familia.email,
        redireccion=f"{settings.FRONTEND_URL}/portal/pagos/{pago.id}",
    )
    return pago, enlace


def pagos(db: Session, familia: Familia) -> list[Pago]:
    return list(
        db.scalars(
            select(Pago)
            .where(Pago.familia_id == familia.id, Pago.estado != "anulado")
            .order_by(Pago.created_at.desc())
            .limit(100)
        )
    )


def comprobante(db: Session, familia: Familia, pago_id: UUID) -> bytes:
    pago = db.get(Pago, pago_id)
    if pago is None or pago.familia_id != familia.id:
        raise NoEncontrado("Pago no encontrado")
    if pago.estado != "aprobado":
        raise ReglaNegocio("El comprobante esta disponible cuando el pago se aprueba")
    aplicadas = db.execute(
        select(Cuota.periodo, Cuota.meses, Cuota.tipo, Cuota.descripcion, AplicacionPago.valor)
        .join(Cuota, Cuota.id == AplicacionPago.cuota_id)
        .where(AplicacionPago.pago_id == pago.id)
    ).all()
    return documento.generar_comprobante(
        familia={"titular": familia.titular_nombre, "documento": familia.documento},
        pago={
            "referencia": pago.referencia_externa,
            "fecha": pago.fecha_pago or pago.created_at,
            "medio": pago.medio or pago.proveedor,
            "valor": dinero(pago.valor),
        },
        aplicaciones=[(nombre_cuota(p, m, t, d), dinero(v)) for p, m, t, d, v in aplicadas],
    )


# --- 6.1 Datos de contacto --------------------------------------------------------------


def actualizar_datos(db: Session, familia: Familia, cambios: dict[str, Any]) -> Familia:
    """Contacto y direccion, con las mismas validaciones del panel; la auditoria guarda
    quien cambio que (el usuario de portal)."""

    if not cambios:
        raise ReglaNegocio("No hay cambios")
    return familias.actualizar(db, familia, FamiliaUpdate(**cambios))
