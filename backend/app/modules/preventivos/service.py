"""6.8 / 6.9 / 6.13 / 6.15 Calendario preventivo, autorizacion, agenda y carnet."""

import hashlib
import secrets
from datetime import date, datetime, timedelta
from typing import Any
from uuid import UUID

import structlog
from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import acotar_publico
from app.core.enums import EstadoServicio
from app.core.errores import NoEncontrado, ReglaNegocio
from app.core.plantillas import declarar_plantilla
from app.core.tiempo import ahora, hoy
from app.modules.archivos import service as archivos
from app.modules.auth.models import Usuario
from app.modules.cartera import contratos
from app.modules.catalogos.models import Especie, EsquemaPreventivo
from app.modules.comunicaciones import service as comunicaciones
from app.modules.familias import service as familias
from app.modules.familias.models import Familia, Mascota
from app.modules.familias.schemas import MascotaUpdate
from app.modules.preventivos import documento
from app.modules.preventivos.models import CarnetEmitido, EventoPreventivo
from app.modules.servicios import service as servicios
from app.modules.servicios.models import Servicio, ServicioPaso

logger = structlog.get_logger(__name__)

# Hasta esta edad se asume que la mascota no ha completado la serie inicial.
EDAD_SERIE_INICIAL_SEMANAS = 52

PLANTILLA_RECORDATORIO = declarar_plantilla(
    "recordatorio_preventivo",
    "Recordatorio de preventivo",
    "el recordatorio de vacunas y desparasitación",
)


def fechas_esquema(
    esquema: EsquemaPreventivo, nacimiento: date | None, desde: date
) -> tuple[list[date], bool]:
    """Fechas de las dosis a programar para una mascota que entra al plan en `desde`, y si
    son de refuerzo.

    - Cachorro que aun no llega a la edad minima: la serie arranca en esa edad.
    - Cachorro que ya la paso: la serie completa arranca en `desde` (no se conoce su historia;
      el profesional ajusta si trae carnet).
    - Adulto o edad desconocida: una dosis de refuerzo en `desde`.
    """
    if nacimiento is not None:
        edad_semanas = (desde - nacimiento).days // 7
        if edad_semanas < EDAD_SERIE_INICIAL_SEMANAS:
            inicio = max(desde, nacimiento + timedelta(weeks=esquema.edad_minima_semanas))
            return [
                inicio + timedelta(days=esquema.intervalo_inicial_dias * i)
                for i in range(esquema.dosis_iniciales)
            ], False
    return ([desde] if esquema.intervalo_refuerzo_dias else []), True


def calendario_inicial(db: Session, mascota: Mascota, desde: date) -> list[EventoPreventivo]:
    """6.13 Programa los preventivos de la mascota segun los esquemas de su especie.
    Repetible: no duplica esquemas que la mascota ya tenga programados."""
    esquemas = db.scalars(
        select(EsquemaPreventivo).where(
            EsquemaPreventivo.especie_codigo == mascota.especie,
            EsquemaPreventivo.activo.is_(True),
        )
    )
    ya_programados = set(
        db.scalars(
            select(EventoPreventivo.esquema_codigo).where(EventoPreventivo.mascota_id == mascota.id)
        )
    )
    eventos = []
    for esquema in esquemas:
        if esquema.codigo in ya_programados:
            continue
        fechas, refuerzo = fechas_esquema(esquema, mascota.fecha_nacimiento, desde)
        for numero, fecha in enumerate(fechas, start=1):
            evento = EventoPreventivo(
                mascota_id=mascota.id,
                esquema_codigo=esquema.codigo,
                tipo=esquema.tipo,
                dosis_numero=numero,
                es_refuerzo=refuerzo,
                fecha_programada=fecha,
                requiere_autorizacion=esquema.requiere_autorizacion,
            )
            db.add(evento)
            eventos.append(evento)
    db.flush()
    return eventos


# --- Consultas --------------------------------------------------------------------------------


def consulta(
    *,
    mascota_id: UUID | None = None,
    estado: str | None = None,
    desde: date | None = None,
    hasta: date | None = None,
    pendientes_autorizacion: bool = False,
) -> Select[tuple[EventoPreventivo]]:
    stmt = select(EventoPreventivo)
    if mascota_id:
        stmt = stmt.where(EventoPreventivo.mascota_id == mascota_id)
    if estado:
        stmt = stmt.where(EventoPreventivo.estado == estado)
    if desde:
        stmt = stmt.where(EventoPreventivo.fecha_programada >= desde)
    if hasta:
        stmt = stmt.where(EventoPreventivo.fecha_programada <= hasta)
    if pendientes_autorizacion:
        stmt = stmt.where(
            EventoPreventivo.estado == "programado",
            EventoPreventivo.requiere_autorizacion.is_(True),
            EventoPreventivo.autorizado.is_(False),
        )
    return stmt


# --- R2-PAN-08 Bandeja: lo que falta por autorizar, por agendar y lo ya agendado ---------------

# Lo que vence en el proximo mes: tiempo para pedir la autorizacion y agendar la visita.
VENTANA_BANDEJA_DIAS = 30

VISTAS_BANDEJA = ("por_autorizar", "por_agendar", "agendados", "todos")


def _condicion_vista(vista: str, dia: date) -> Any:
    programado = EventoPreventivo.estado == "programado"
    cerca = EventoPreventivo.fecha_programada <= dia + timedelta(days=VENTANA_BANDEJA_DIAS)
    sin_autorizar = EventoPreventivo.requiere_autorizacion.is_(
        True
    ) & EventoPreventivo.autorizado.is_(False)
    if vista == "por_autorizar":
        return programado & sin_autorizar & cerca
    if vista == "por_agendar":
        return programado & ~sin_autorizar & EventoPreventivo.servicio_id.is_(None) & cerca
    if vista == "agendados":
        return programado & EventoPreventivo.servicio_id.is_not(None)
    return programado


def _de_la_bandeja(
    condicion: Any, ciudad: str | None, q: str | None, familia_id: UUID | None = None
) -> Select[Any]:
    stmt = (
        select(EventoPreventivo, Mascota, Familia)
        .join(Mascota, Mascota.id == EventoPreventivo.mascota_id)
        .join(Familia, Familia.id == Mascota.familia_id)
        .where(
            condicion,
            # 6.23-07 Quien cancela o se da de baja, y el peludo retirado, no son trabajo del
            # equipo. Sus preventivos no se cancelan: si vuelve, vuelven a la bandeja.
            Familia.estado.in_(contratos.VIGENTES),
            Mascota.activa.is_(True),
        )
    )
    if ciudad:
        stmt = stmt.where(Familia.ciudad == ciudad)
    if familia_id:
        stmt = stmt.where(Familia.id == familia_id)
    if q:
        patron = f"%{q}%"
        stmt = stmt.where(Familia.titular_nombre.ilike(patron) | Mascota.nombre.ilike(patron))
    return stmt


def siguiente_paso(evento: EventoPreventivo) -> str:
    """Lo que toca hacer con un preventivo programado: el panel no copia la regla."""
    if evento.requiere_autorizacion and not evento.autorizado:
        return "autorizar"
    return "agendar" if evento.servicio_id is None else "visita"


def recuentos_bandeja(
    db: Session, *, ciudad: str | None = None, q: str | None = None
) -> dict[str, int]:
    """Cuantos preventivos hay en cada vista de la bandeja."""
    dia = hoy()
    return {
        vista: db.scalar(
            select(func.count()).select_from(
                _de_la_bandeja(_condicion_vista(vista, dia), ciudad, q).subquery()
            )
        )
        or 0
        for vista in VISTAS_BANDEJA
    }


def bandeja(
    db: Session,
    vista: str,
    *,
    ciudad: str | None = None,
    q: str | None = None,
    familia_id: UUID | None = None,
    limit: int = 20,
    offset: int = 0,
) -> tuple[list[dict[str, Any]], int]:
    """Los preventivos de la vista agrupados por familia (la familia autoriza de una vez), las
    familias con lo mas antiguo primero. Pagina por familias, no por preventivos: una familia
    nunca queda partida entre dos paginas."""
    condicion = _condicion_vista(vista, hoy())
    por_familia = (
        _de_la_bandeja(condicion, ciudad, q, familia_id)
        .with_only_columns(Familia.id, func.min(EventoPreventivo.fecha_programada).label("primera"))
        .group_by(Familia.id)
    )
    total = db.scalar(select(func.count()).select_from(por_familia.subquery())) or 0
    pagina = db.execute(
        por_familia.order_by(func.min(EventoPreventivo.fecha_programada), Familia.id)
        .limit(limit)
        .offset(offset)
    ).all()
    ids = [fila[0] for fila in pagina]
    if not ids:
        return [], int(total)
    filas = db.execute(
        _de_la_bandeja(condicion, None, None)
        .where(Familia.id.in_(ids))
        .order_by(EventoPreventivo.fecha_programada, Mascota.nombre, EventoPreventivo.id)
    ).all()
    esquemas = dict(
        db.execute(select(EsquemaPreventivo.codigo, EsquemaPreventivo.nombre)).tuples().all()
    )
    visitas = {
        s.id: s
        for s in db.scalars(
            select(Servicio).where(
                Servicio.id.in_({e.servicio_id for e, _, _ in filas if e.servicio_id})
            )
        )
    }
    grupos: dict[UUID, dict[str, Any]] = {}
    for evento, mascota, familia in filas:
        grupo = grupos.setdefault(
            familia.id,
            {
                "familia_id": familia.id,
                "titular_nombre": familia.titular_nombre,
                "ciudad": familia.ciudad,
                "telefono": familia.telefono,
                "eventos": [],
            },
        )
        visita = visitas.get(evento.servicio_id) if evento.servicio_id else None
        grupo["eventos"].append(
            {
                "evento": evento,
                "nombre": esquemas.get(evento.esquema_codigo or "", evento.tipo),
                "mascota_nombre": mascota.nombre,
                "especie": mascota.especie,
                "siguiente": siguiente_paso(evento),
                "visita": (
                    {
                        "id": visita.id,
                        "programado_para": visita.programado_para,
                        "estado": visita.estado,
                    }
                    if visita
                    else None
                ),
            }
        )
    return [grupos[i] for i in ids], int(total)


def autorizar_varios(
    db: Session, evento_ids: list[UUID], usuario_id: UUID, medio: str, aprobado: bool
) -> list[EventoPreventivo]:
    """La familia autoriza (o no) de una vez lo que se le pidio. Si uno no se puede autorizar,
    no se autoriza ninguno: la transaccion se revierte entera."""
    return [autorizar(db, obtener(db, i), usuario_id, medio, aprobado) for i in evento_ids]


def obtener(db: Session, evento_id: UUID) -> EventoPreventivo:
    evento = db.get(EventoPreventivo, evento_id)
    if evento is None:
        raise NoEncontrado("Evento preventivo no encontrado")
    return evento


def _hay_peso_posterior(db: Session, evento: EventoPreventivo, fecha: date) -> bool:
    """Si la mascota ya tiene un peso anotado en una aplicacion posterior a `fecha`."""
    return bool(
        db.scalar(
            select(EventoPreventivo.id)
            .where(
                EventoPreventivo.mascota_id == evento.mascota_id,
                EventoPreventivo.id != evento.id,
                EventoPreventivo.peso_kg.is_not(None),
                EventoPreventivo.fecha_aplicacion > fecha,
            )
            .limit(1)
        )
    )


def _mascota(db: Session, mascota_id: UUID) -> Mascota:
    mascota = db.get(Mascota, mascota_id)
    if mascota is None:
        raise NoEncontrado("Mascota no encontrada")
    return mascota


def _esquema(db: Session, codigo: str | None) -> EsquemaPreventivo | None:
    if codigo is None:
        return None
    return db.scalar(select(EsquemaPreventivo).where(EsquemaPreventivo.codigo == codigo))


# --- 6.9 Autorizacion -------------------------------------------------------------------


def autorizar(
    db: Session, evento: EventoPreventivo, usuario_id: UUID, medio: str, aprobado: bool
) -> EventoPreventivo:
    """Registra la autorizacion (o el rechazo) de la familia. Sin autorizacion registrada,
    un preventivo que la requiere no se puede aplicar."""
    if evento.estado != "programado":
        raise ReglaNegocio("Solo se autoriza un preventivo programado")
    if not evento.requiere_autorizacion:
        raise ReglaNegocio("Este preventivo no requiere autorizacion")
    evento.autorizado = aprobado
    evento.autorizado_por_id = usuario_id
    evento.autorizado_en = ahora()
    evento.medio_autorizacion = medio
    servicio = db.get(Servicio, evento.servicio_id) if evento.servicio_id else None
    if not aprobado:
        evento.estado = "cancelado"
        evento.motivo_cancelacion = "La familia no autorizo el preventivo"
        # Su visita, si la esperaba, queda No autorizada (6.10-09).
        if servicio is not None and servicio.estado == EstadoServicio.PENDIENTE_AUTORIZACION:
            servicios.no_autorizar(db, servicio, evento.motivo_cancelacion, usuario_id)
    elif servicio is not None:
        # La familia autoriza una vez: su visita queda con su autorizacion y, si era la ultima, se
        # programa (unidad 7).
        if servicio.pide_autorizacion_familia and servicio.familia_autorizo_en is None:
            servicios.autorizacion_familia(
                db, servicio, aprobado=True, medio=medio, usuario_id=usuario_id
            )
        elif servicio.requiere_autorizacion and not servicio.autorizado:
            # Lo agendado antes de la unidad 7: la de la familia contaba como la de la visita.
            servicios.autorizar(db, servicio, usuario_id)
    db.flush()
    return evento


# --- 6.8 Aplicacion y proxima fecha -----------------------------------------------------


def _siguiente(db: Session, evento: EventoPreventivo, numero: int) -> EventoPreventivo | None:
    return db.scalar(
        select(EventoPreventivo).where(
            EventoPreventivo.mascota_id == evento.mascota_id,
            EventoPreventivo.esquema_codigo == evento.esquema_codigo,
            EventoPreventivo.dosis_numero == numero,
            EventoPreventivo.estado == "programado",
        )
    )


def aplicar(
    db: Session,
    evento: EventoPreventivo,
    *,
    fecha: date,
    producto: str,
    lote: str | None,
    usuario_id: UUID,
    servicio_id: UUID | None = None,
    peso_kg: float | None = None,
    aplicado_por_nombre: str | None = None,
) -> EventoPreventivo:
    """Registra la aplicacion y recalcula la siguiente fecha a partir de la fecha REAL,
    no de la programada: si la segunda dosis se puso una semana tarde, la tercera corre."""
    if evento.estado != "programado":
        raise ReglaNegocio("El preventivo ya fue aplicado o cancelado")
    if evento.requiere_autorizacion and not evento.autorizado:
        raise ReglaNegocio("Falta la autorizacion de la familia para aplicar este preventivo")
    if fecha > hoy():
        raise ReglaNegocio("La fecha de aplicacion no puede ser futura")
    evento.estado = "aplicado"
    evento.fecha_aplicacion = fecha
    evento.producto = producto
    evento.lote = lote
    evento.peso_kg = peso_kg
    evento.aplicado_por_id = usuario_id
    evento.aplicado_por_nombre = aplicado_por_nombre
    if peso_kg is not None and not _hay_peso_posterior(db, evento, fecha):
        # El peso de la aplicacion es el ultimo conocido: pasa a la ficha de la mascota. Uno
        # anotado con fecha anterior a otro ya registrado no la pisa.
        familias.actualizar_mascota(
            db, _mascota(db, evento.mascota_id), MascotaUpdate(peso_kg=peso_kg)
        )
    if servicio_id:
        evento.servicio_id = servicio_id

    esquema = _esquema(db, evento.esquema_codigo)
    if esquema is not None:
        serie_pendiente = not evento.es_refuerzo and evento.dosis_numero < esquema.dosis_iniciales
        if serie_pendiente:
            proxima = fecha + timedelta(days=esquema.intervalo_inicial_dias)
            refuerzo = False
        elif esquema.intervalo_refuerzo_dias:
            proxima = fecha + timedelta(days=esquema.intervalo_refuerzo_dias)
            refuerzo = True
        else:
            proxima = None
        if proxima is not None:
            siguiente = _siguiente(db, evento, evento.dosis_numero + 1)
            if siguiente is None:
                siguiente = EventoPreventivo(
                    mascota_id=evento.mascota_id,
                    esquema_codigo=evento.esquema_codigo,
                    tipo=evento.tipo,
                    dosis_numero=evento.dosis_numero + 1,
                    requiere_autorizacion=esquema.requiere_autorizacion,
                    fecha_programada=proxima,
                )
                db.add(siguiente)
            siguiente.fecha_programada = proxima
            siguiente.es_refuerzo = refuerzo
        evento.proxima_fecha = proxima
    db.flush()
    return evento


def cancelar(db: Session, evento: EventoPreventivo, motivo: str) -> EventoPreventivo:
    if evento.estado != "programado":
        raise ReglaNegocio("Solo se cancela un preventivo programado")
    evento.estado = "cancelado"
    evento.motivo_cancelacion = motivo
    db.flush()
    return evento


# --- 6.8 Agenda preventiva --------------------------------------------------------------


def _vigente(db: Session, familia_id: UUID) -> bool:
    return contratos.contrato_vigente(db, familia_id) is not None


def _y(partes: list[str]) -> str:
    """«a», «a y b», «a, b y c»."""
    return partes[0] if len(partes) == 1 else f"{', '.join(partes[:-1])} y {partes[-1]}"


def _variables_recordatorio(
    familia: Familia, avisos: list[tuple[EventoPreventivo, Mascota, str]]
) -> list[str]:
    """Las cuatro variables de `recordatorio_preventivo` para todos los preventivos que se
    acercan en una familia: el titular, sus peludos, cada preventivo (con su peludo si hay
    varios y su fecha si no caen el mismo dia) y la fecha mas proxima."""
    peludos = list(dict.fromkeys(m.nombre for _, m, _ in avisos))
    fechas = {e.fecha_programada for e, _, _ in avisos}
    preventivos = []
    for evento, mascota, nombre in avisos:
        texto = f"{nombre} de {mascota.nombre}" if len(peludos) > 1 else nombre
        if len(fechas) > 1:
            texto += f" ({evento.fecha_programada:%d/%m})"
        preventivos.append(texto)
    return [
        familia.titular_nombre,
        _y(peludos),
        _y(list(dict.fromkeys(preventivos))),
        f"{min(fechas):%d/%m/%Y}",
    ]


def agenda_diaria(db: Session, dia: date | None = None) -> dict[str, int]:
    """Avisa a la familia de los preventivos que se acercan (una sola vez por evento) para
    que los agende, en un solo mensaje por familia con todos sus peludos. No recuerda lo ya
    vencido: eso lo gestiona el equipo desde la bandeja. Solo mascotas activas de familias con
    plan vigente. La programa el beat de dia (`celery_app.py`): el aviso llega a un celular."""

    dia = dia or hoy()
    limite = dia + timedelta(days=settings.PREVENTIVO_ANTICIPACION_DIAS)
    resumen = {"avisados": 0, "mensajes": 0, "sin_aviso": 0}
    filas = db.execute(
        select(EventoPreventivo, Mascota, Familia)
        .join(Mascota, Mascota.id == EventoPreventivo.mascota_id)
        .join(Familia, Familia.id == Mascota.familia_id)
        .where(
            EventoPreventivo.estado == "programado",
            EventoPreventivo.notificado_en.is_(None),
            EventoPreventivo.avisos_sin_salir < comunicaciones.TOPE_AVISOS,
            EventoPreventivo.servicio_id.is_(None),
            EventoPreventivo.fecha_programada >= dia,
            EventoPreventivo.fecha_programada <= limite,
            Mascota.activa.is_(True),
            Familia.dada_de_baja_en.is_(None),
        )
        # A igual fecha, en el orden de los peludos de la familia: solo por fecha, dos peludos con
        # un preventivo el mismo dia salian en cualquier orden, y el mensaje decia unas veces
        # «Luna y Toby» y otras «Toby y Luna» (lo vio el CI del 2026-12-05).
        .order_by(
            EventoPreventivo.fecha_programada,
            Mascota.created_at,
            Mascota.id,
            EventoPreventivo.id,
        )
    ).all()
    por_familia: dict[UUID, tuple[Familia, list[tuple[EventoPreventivo, Mascota, str]]]] = {}
    for evento, mascota, familia in filas:
        esquema = _esquema(db, evento.esquema_codigo)
        nombre = esquema.nombre if esquema else evento.tipo
        por_familia.setdefault(familia.id, (familia, []))[1].append((evento, mascota, nombre))
    for familia, avisos in por_familia.values():
        if not _vigente(db, familia.id):
            continue
        try:
            with db.begin_nested():
                mensaje = comunicaciones.encolar_plantilla(
                    db,
                    telefono=familia.telefono,
                    plantilla=PLANTILLA_RECORDATORIO,
                    variables=_variables_recordatorio(familia, avisos),
                    familia_id=familia.id,
                )
                for evento, _, _ in avisos:
                    evento.notificado_en = ahora()
                    evento.aviso_mensaje_id = mensaje.id
            resumen["avisados"] += len(avisos)
            resumen["mensajes"] += 1
        except ReglaNegocio as e:
            logger.error("Recordatorio preventivo sin enviar: %s", e)
            resumen["sin_aviso"] += len(avisos)
    db.flush()
    return resumen


def aviso_no_salio(db: Session, mensaje_id: UUID) -> int:
    """IB-40 (unidad 8d-3, parte 4, decidido con el usuario el 2026-12-18): el recordatorio no
    salio. Sus eventos quedan sin avisar y la agenda del dia siguiente los vuelve a avisar, hasta
    `TOPE_AVISOS` veces cada uno. Solo cambia lo que sigue marcado con ese mensaje: un anuncio
    repetido no cuenta dos veces. El vinculo se queda con el ultimo intento."""
    eventos = list(
        db.scalars(
            select(EventoPreventivo).where(
                EventoPreventivo.aviso_mensaje_id == mensaje_id,
                EventoPreventivo.notificado_en.is_not(None),
            )
        )
    )
    for evento in eventos:
        evento.notificado_en = None
        evento.avisos_sin_salir += 1
    db.flush()
    return len(eventos)


def agendar(
    db: Session,
    evento: EventoPreventivo,
    inicio: datetime,
    observaciones: str | None = None,
    *,
    usuario_id: UUID,
) -> EventoPreventivo:
    """Convierte el evento en un servicio contra la disponibilidad real. Si la familia ya autorizo
    el preventivo, la visita nace con esa autorizacion, con su medio, y se programa; si el
    preventivo no la pide, la visita tampoco: no se le pide dos veces (unidad 7)."""

    if evento.estado != "programado":
        raise ReglaNegocio("Solo se agenda un preventivo programado")
    if evento.servicio_id is not None:
        raise ReglaNegocio("El preventivo ya tiene un servicio agendado")
    mascota = _mascota(db, evento.mascota_id)
    familia = db.get(Familia, mascota.familia_id)
    assert familia is not None
    tipo = servicios.tipo_servicio(db, evento.tipo_servicio_codigo)
    familia_autorizo = None
    if evento.autorizado and evento.medio_autorizacion:
        familia_autorizo = servicios.AutorizacionFamilia(
            medio=evento.medio_autorizacion,
            por_id=evento.autorizado_por_id,
            en=evento.autorizado_en,
        )
    servicio = servicios.agendar(
        db,
        familia=familia,
        mascota=mascota,
        tipo=tipo,
        inicio=inicio,
        observaciones=observaciones or f"Preventivo: {evento.tipo} dosis {evento.dosis_numero}",
        familia_autorizo=familia_autorizo,
        # Autorizado en una visita anterior a la unidad 7, sin medio: ya la tuvo.
        familia_no_hace_falta=not evento.requiere_autorizacion
        or (evento.autorizado and not evento.medio_autorizacion),
    )
    evento.servicio_id = servicio.id
    db.flush()
    return evento


def _seguir_servicio(
    db: Session, servicio: Servicio, anterior: EstadoServicio, destino: EstadoServicio
) -> None:
    """El servicio manda (decidido con el usuario en R2-PAN-08): lo que pasa en la visita de un
    preventivo le pasa al preventivo, sin volver a pedir la autorizacion ni el producto."""
    evento = db.scalar(
        select(EventoPreventivo).where(
            EventoPreventivo.servicio_id == servicio.id, EventoPreventivo.estado == "programado"
        )
    )
    if evento is None:
        return
    if destino == EstadoServicio.CANCELADO:
        # Sin su visita, el preventivo vuelve a estar por agendar.
        evento.servicio_id = None
    elif evento.requiere_autorizacion and not evento.autorizado:
        # Autorizado en la visita: vale para el preventivo. La de la familia, con su medio; la de
        # una visita anterior a la unidad 7, la que tenia.
        if servicio.familia_autorizo_en is not None:
            evento.autorizado = True
            evento.autorizado_por_id = servicio.familia_autorizo_por_id
            evento.autorizado_en = servicio.familia_autorizo_en
            evento.medio_autorizacion = servicio.familia_autorizo_medio
        elif servicio.autorizado and not servicio.pide_autorizacion_familia:
            evento.autorizado = True
            evento.autorizado_por_id = servicio.autorizado_por_id
            evento.autorizado_en = servicio.autorizado_en
    if destino == EstadoServicio.COMPLETADO:
        paso = db.scalar(
            select(ServicioPaso).where(
                ServicioPaso.servicio_id == servicio.id, ServicioPaso.paso_codigo == "aplicacion"
            )
        )
        if paso is None or not paso.completado_por_id:
            return
        aplicar(
            db,
            evento,
            fecha=hoy(),
            producto=paso.datos["producto"],
            lote=paso.datos.get("lote"),
            # 6.8 el peso, si se anoto en el paso: va al carnet y, si es el mas reciente,
            # a la ficha de la mascota. Solo cuenta el que el paso valido como cifra.
            peso_kg=peso if isinstance(peso := paso.datos.get("peso_kg"), float) else None,
            usuario_id=paso.completado_por_id,
            aplicado_por_nombre=db.scalar(
                select(Usuario.nombre).where(Usuario.id == paso.completado_por_id)
            ),
            servicio_id=servicio.id,
        )
    db.flush()


servicios.conectar_al_cambiar_estado("preventivos", _seguir_servicio)


# --- 6.15 Carnet --------------------------------------------------------------------


def _fila_carnet(evento: EventoPreventivo, esquemas: dict[str, str]) -> dict[str, Any]:
    return {
        "id": str(evento.id),
        "tipo": evento.tipo,
        "nombre": esquemas.get(evento.esquema_codigo or "", evento.tipo),
        "dosis": evento.dosis_numero,
        "refuerzo": evento.es_refuerzo,
        "fecha_programada": evento.fecha_programada.isoformat(),
        "fecha_aplicacion": (
            evento.fecha_aplicacion.isoformat() if evento.fecha_aplicacion else None
        ),
        "producto": evento.producto,
        "lote": evento.lote,
        "peso_kg": evento.peso_kg,
        "aplicado_por": evento.aplicado_por_nombre,
        "proxima_fecha": evento.proxima_fecha.isoformat() if evento.proxima_fecha else None,
    }


def carnet(db: Session, mascota_id: UUID, dia: date | None = None) -> dict[str, Any]:
    """Lo efectivamente aplicado, lo vencido (programado con fecha pasada) y lo proximo.
    Nada de lo programado figura como aplicado."""
    dia = dia or hoy()
    mascota = _mascota(db, mascota_id)
    especie = db.scalar(select(Especie.nombre).where(Especie.codigo == mascota.especie))
    esquemas = dict(
        db.execute(select(EsquemaPreventivo.codigo, EsquemaPreventivo.nombre)).tuples().all()
    )
    eventos = list(
        db.scalars(
            select(EventoPreventivo)
            .where(EventoPreventivo.mascota_id == mascota.id)
            .order_by(EventoPreventivo.fecha_programada, EventoPreventivo.dosis_numero)
        )
    )
    aplicados = [e for e in eventos if e.estado == "aplicado"]
    aplicados.sort(key=lambda e: e.fecha_aplicacion or e.fecha_programada)
    programados = [e for e in eventos if e.estado == "programado"]
    return {
        "mascota": {
            "id": str(mascota.id),
            "nombre": mascota.nombre,
            "especie": especie or mascota.especie,
            "raza": mascota.raza,
            "fecha_nacimiento": (
                mascota.fecha_nacimiento.isoformat() if mascota.fecha_nacimiento else None
            ),
        },
        "aplicados": [_fila_carnet(e, esquemas) for e in aplicados],
        "vencidos": [_fila_carnet(e, esquemas) for e in programados if e.fecha_programada < dia],
        "proximos": [_fila_carnet(e, esquemas) for e in programados if e.fecha_programada >= dia],
    }


def _codigo_unico(db: Session) -> str:
    # Sin caracteres ambiguos (0/O, 1/I): el codigo se dicta por telefono o se transcribe.
    alfabeto = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"
    while True:
        codigo = "".join(secrets.choice(alfabeto) for _ in range(10))
        if not db.scalar(select(CarnetEmitido.id).where(CarnetEmitido.codigo == codigo)):
            return codigo


def emitir_carnet(db: Session, mascota_id: UUID, usuario_id: UUID | None) -> CarnetEmitido:
    """6.15 Genera el PDF con un codigo de verificacion y guarda lo que decia."""

    datos = carnet(db, mascota_id)
    codigo = _codigo_unico(db)
    url_verificacion = f"{settings.FRONTEND_URL}/verificar/{codigo}"
    contenido = documento.generar_carnet(datos, codigo=codigo, url_verificacion=url_verificacion)
    archivo = archivos.guardar_bytes(
        db,
        contenido=contenido,
        nombre=f"carnet-{datos['mascota']['nombre']}-{codigo}.pdf",
        proposito="carnet",
        usuario_id=usuario_id,
    )
    registro = CarnetEmitido(
        codigo=codigo,
        mascota_id=mascota_id,
        archivo_id=archivo.id,
        sha256=hashlib.sha256(contenido).hexdigest(),
        # Lo que dice el PDF, para que la verificacion diga lo mismo (6.15: tambien lo pendiente).
        contenido={k: datos[k] for k in ("mascota", "aplicados", "vencidos", "proximos")},
        emitido_por_id=usuario_id,
    )
    db.add(registro)
    db.flush()
    return registro


def _dosis(fila: dict[str, Any]) -> str | None:
    """La dosis en palabras, como en el carnet impreso: solo las vacunas la llevan."""
    if fila.get("tipo") != "vacuna" or not fila.get("dosis"):
        return None
    return f"Dosis {fila['dosis']}{', refuerzo' if fila.get('refuerzo') else ''}"


def verificar_carnet(db: Session, codigo: str) -> dict[str, Any]:
    """Lo que ve un tercero con el codigo: lo mismo que decia el carnet al emitirse (lo
    aplicado por tipo, con su proxima fecha, y lo pendiente), sin datos de la familia. Mismo 404
    para codigo inexistente que para mal escrito. Un carnet emitido antes de guardar lo
    pendiente lo devuelve como `None`: no se sabe, no es que no hubiera."""
    codigo = codigo.strip().upper()
    acotar_publico(db, carnet=codigo)
    registro = db.scalar(select(CarnetEmitido).where(CarnetEmitido.codigo == codigo))
    if registro is None:
        raise NoEncontrado("Carnet no encontrado")
    contenido = registro.contenido
    mascota = contenido["mascota"]
    pendientes = None
    if "vencidos" in contenido:
        pendientes = [
            {
                "nombre": f["nombre"],
                "dosis": _dosis(f),
                "fecha_programada": f["fecha_programada"],
                "vencido": vencido,
            }
            for vencido, filas in ((True, contenido["vencidos"]), (False, contenido["proximos"]))
            for f in filas
        ]
    return {
        "codigo": registro.codigo,
        "emitido_en": registro.created_at,
        "sha256": registro.sha256,
        "mascota": {k: mascota.get(k) for k in ("nombre", "especie", "raza")},
        "secciones": [
            {
                "tipo": tipo,
                "titulo": titulo,
                "aplicados": [
                    {
                        "nombre": a["nombre"],
                        "dosis": _dosis(a),
                        **{
                            k: a.get(k)
                            for k in (
                                "fecha_aplicacion",
                                "producto",
                                "lote",
                                "peso_kg",
                                "aplicado_por",
                                "proxima_fecha",
                            )
                        },
                    }
                    for a in contenido["aplicados"]
                    if a.get("tipo") == tipo
                ],
            }
            for tipo, titulo, _ in documento.SECCIONES
        ],
        "pendientes": pendientes,
    }


# --- DEU-3 El portal agenda preventivos concretos ---------------------------------------------


def por_agendar_de_familia(db: Session, familia_id: UUID) -> list[dict[str, Any]]:
    """Los preventivos de la familia que esperan su visita: programados y sin servicio, de sus
    mascotas activas, del mas antiguo al mas reciente. Cada uno dicho como en la bandeja
    («Antirrabica canina, refuerzo») y con el tipo de servicio de su visita."""
    filas = db.execute(
        select(EventoPreventivo, Mascota)
        .join(Mascota, Mascota.id == EventoPreventivo.mascota_id)
        .where(
            Mascota.familia_id == familia_id,
            Mascota.activa.is_(True),
            EventoPreventivo.estado == "programado",
            EventoPreventivo.servicio_id.is_(None),
        )
        .order_by(EventoPreventivo.fecha_programada, Mascota.nombre)
    ).all()
    esquemas = dict(
        db.execute(select(EsquemaPreventivo.codigo, EsquemaPreventivo.nombre)).tuples().all()
    )
    hoy_ = hoy()
    return [
        {
            "id": evento.id,
            "mascota_id": mascota.id,
            "mascota_nombre": mascota.nombre,
            "nombre": (
                f"{esquemas.get(evento.esquema_codigo or '', evento.tipo)}, "
                + ("refuerzo" if evento.es_refuerzo else f"dosis {evento.dosis_numero}")
            ),
            "fecha_programada": evento.fecha_programada,
            "vencido": evento.fecha_programada < hoy_,
            "tipo_servicio_codigo": evento.tipo_servicio_codigo,
        }
        for evento, mascota in filas
    ]


def agendar_desde_el_portal(
    db: Session,
    familia_id: UUID,
    evento_id: UUID,
    inicio: datetime,
    observaciones: str | None,
    usuario_id: UUID,
) -> EventoPreventivo:
    """La familia agenda la visita de un preventivo concreto suyo. Agendarlo es su autorizacion
    (medio «portal»), asi que la visita nace autorizada y, al completarse, aplica el preventivo
    (el servicio manda). Antes, el portal agendaba una vacunacion sin decir cual."""
    evento = db.get(EventoPreventivo, evento_id)
    mascota = db.get(Mascota, evento.mascota_id) if evento else None
    if evento is None or mascota is None or mascota.familia_id != familia_id:
        raise NoEncontrado("Preventivo no encontrado")
    if evento.requiere_autorizacion and not evento.autorizado:
        autorizar(db, evento, usuario_id, "portal", aprobado=True)
    return agendar(
        db,
        evento,
        inicio,
        f"[portal] {observaciones}" if observaciones else "[portal]",
        usuario_id=usuario_id,
    )
