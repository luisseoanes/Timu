"""6.7 Rutas domiciliarias: planeacion, optimizacion, ejecucion y cambios en caliente."""

from datetime import date, datetime, time, timedelta
from typing import Any
from uuid import UUID

import structlog
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.enums import (
    MODALIDADES_DEL_AUXILIAR,
    MODALIDADES_EN_CASA,
    PERFILES_DE_CAMPO,
    PROGRAMADOS,
    EstadoServicio,
    Rol,
)
from app.core.errores import NoEncontrado, ReglaNegocio
from app.core.eventos import EventoDominio, declarar_evento
from app.core.outbox import publicar
from app.core.plantillas import declarar_plantilla
from app.core.tiempo import ZONA_NEGOCIO, ahora, con_zona
from app.integrations.routing import Coordenada, Visita, insertar_mas_barato, optimizar
from app.modules.archivos import service as archivos
from app.modules.auth.models import Usuario
from app.modules.catalogos import service as catalogos
from app.modules.catalogos.models import Ciudad, TipoServicioCatalogo
from app.modules.comunicaciones import service as comunicaciones
from app.modules.familias.models import Familia, Mascota
from app.modules.rutas import distancias
from app.modules.rutas.models import ParadaRuta, PlanificacionRuta, Ruta
from app.modules.servicios import confirmacion
from app.modules.servicios import service as servicios
from app.modules.servicios.models import Servicio

logger = structlog.get_logger(__name__)

EVENTO_PLANIFICACION = declarar_evento("rutas.planificacion_solicitada")
# Lo que la migracion 0028 puso como barrio a las familias anteriores al campo: no es un
# barrio, y quien sale a campo no debe leerlo como tal.
BARRIO_SIN_REGISTRAR = "Sin registrar"

PLANTILLA_EN_CAMINO = declarar_plantilla(
    "tecnico_en_camino", "Médico en camino", "el aviso de que el médico va en camino"
)


def _segundos(dt: datetime) -> int:
    local = con_zona(dt).astimezone(ZONA_NEGOCIO)
    return local.hour * 3600 + local.minute * 60 + local.second


def _instante(fecha: date, segundos: int) -> datetime:
    return datetime.combine(fecha, time.min, ZONA_NEGOCIO) + timedelta(seconds=segundos)


def _hora(texto: str) -> int:
    h, m = (int(x) for x in texto.split(":"))
    return h * 3600 + m * 60


# --- 6.7 Planeacion ---------------------------------------------------------------------


def solicitar(
    db: Session, fecha: date, ciudad: str, responsables: list[UUID], usuario_id: UUID | None
) -> PlanificacionRuta:
    """Registra la solicitud; el worker la resuelve (la optimizacion es CPU-bound)."""

    if not responsables:
        raise ReglaNegocio("Indique al menos un responsable para las rutas")
    # Solo en una ciudad que el administrador tiene habilitada (catalogo de ciudades activas).
    ciudad = catalogos.ciudad_valida(db, ciudad)
    # Quienes salen a campo: el medico y el auxiliar veterinario (unidad 59), como ofrece el panel.
    activos = set(
        db.scalars(
            select(Usuario.id).where(
                Usuario.id.in_(responsables),
                Usuario.activo.is_(True),
                # Tambien quien lo lleva sin ser su principal (12-09).
                Usuario.perfiles.overlap(list(PERFILES_DE_CAMPO)),
            )
        )
    )
    if len(activos) != len(set(responsables)):
        raise ReglaNegocio("Hay responsables inexistentes, inactivos o que no salen a campo")
    planificacion = PlanificacionRuta(
        fecha=fecha,
        ciudad=ciudad,
        responsables=[str(r) for r in dict.fromkeys(responsables)],
        solicitada_por_id=usuario_id,
    )
    db.add(planificacion)
    db.flush()
    publicar(db, EventoDominio(EVENTO_PLANIFICACION, {"planificacion_id": str(planificacion.id)}))
    return planificacion


def por_rutear(db: Session, fecha: date, ciudad: str | None = None) -> list[Servicio]:
    """Servicios en casa de la familia, agendados para ese dia, sin ruta aun. Sin ciudad,
    los de todas: el panel abre sin una ciudad elegida."""
    inicio = datetime.combine(fecha, time.min, ZONA_NEGOCIO)
    stmt = select(Servicio).where(
        Servicio.tipo.in_(MODALIDADES_EN_CASA),
        Servicio.estado.in_(PROGRAMADOS),
        Servicio.ruta_id.is_(None),
        Servicio.programado_para >= inicio,
        Servicio.programado_para < inicio + timedelta(days=1),
    )
    if ciudad:
        stmt = stmt.where(Servicio.ciudad == ciudad)
    return list(db.scalars(stmt.order_by(Servicio.programado_para)))


def _base(db: Session, ciudad: str) -> Coordenada:
    c = db.scalar(select(Ciudad).where(Ciudad.nombre == ciudad))
    if c is None or c.latitud is None or c.longitud is None:
        raise ReglaNegocio(f"La ciudad {ciudad} no tiene coordenadas de base en el catalogo")
    return c.latitud, c.longitud


def _duracion(db: Session, servicio: Servicio) -> int:
    minutos = db.scalar(
        select(TipoServicioCatalogo.duracion_min).where(
            TipoServicioCatalogo.codigo == servicio.tipo_codigo
        )
    )
    return (minutos or 30) * 60


def _visita(db: Session, servicio: Servicio, medicos: tuple[int, ...] | None = None) -> Visita:
    """6.7 La atencion empieza dentro de la ventana acordada con la familia: desde
    la hora agendada hasta RUTA_VENTANA_LLEGADA_MIN despues. `medicos`, si viene, son los unicos
    responsables que pueden atenderla (una consulta, unidad 59)."""
    assert servicio.programado_para is not None
    inicio = _segundos(servicio.programado_para)
    return Visita(
        inicio_min=inicio,
        inicio_max=inicio + settings.RUTA_VENTANA_LLEGADA_MIN * 60,
        duracion=_duracion(db, servicio),
        vehiculos=medicos,
    )


def _lo_atiende_un_auxiliar(servicio: Servicio) -> bool:
    """Unidad 59 (respuesta 50): el auxiliar aplica vacunas y desparasitantes; lo demas, un
    medico."""
    return servicio.tipo in MODALIDADES_DEL_AUXILIAR


def planificar(db: Session, planificacion_id: UUID) -> PlanificacionRuta:
    """Agrupa los servicios del dia en rutas, una por responsable, y las ordena con
    tiempos reales. Lo que no cabe (sin ubicacion, fuera de la jornada, sobre la
    capacidad) queda sin asignar con su motivo."""
    planificacion = db.get(PlanificacionRuta, planificacion_id, with_for_update=True)
    if planificacion is None:
        raise NoEncontrado("Planificacion no encontrada")
    if planificacion.estado != "pendiente":
        return planificacion

    pendientes = por_rutear(db, planificacion.fecha, planificacion.ciudad)
    # Unidad 59: una consulta solo va a la ruta de un medico; el auxiliar lleva los preventivos.
    roles = dict(
        db.execute(
            select(Usuario.id, Usuario.perfiles).where(
                Usuario.id.in_([UUID(r) for r in planificacion.responsables])
            )
        )
        .tuples()
        .all()
    )
    medicos = tuple(
        i for i, r in enumerate(planificacion.responsables) if Rol.MEDICO in roles.get(UUID(r), ())
    )
    sin_asignar: list[dict[str, str]] = []
    ubicables: list[tuple[Servicio, Familia]] = []
    for servicio in pendientes:
        familia = db.get(Familia, servicio.familia_id)
        assert familia is not None
        if familia.latitud is None or familia.longitud is None:
            sin_asignar.append({"servicio_id": str(servicio.id), "motivo": "sin_ubicacion"})
        elif not medicos and not _lo_atiende_un_auxiliar(servicio):
            sin_asignar.append({"servicio_id": str(servicio.id), "motivo": "requiere_medico"})
        else:
            ubicables.append((servicio, familia))

    base = _base(db, planificacion.ciudad)
    puntos: list[Coordenada] = [base] + [(f.latitud, f.longitud) for _, f in ubicables]  # type: ignore[misc]
    metros, segundos = distancias.matriz(db, puntos)
    plan = optimizar(
        segundos,
        [_visita(db, s, None if _lo_atiende_un_auxiliar(s) else medicos) for s, _ in ubicables],
        vehiculos=len(planificacion.responsables),
        capacidad=settings.RUTA_MAX_ATENCIONES,
        jornada=(_hora(settings.RUTA_JORNADA_INICIO), _hora(settings.RUTA_JORNADA_FIN)),
        segundos_busqueda=settings.RUTA_SEGUNDOS_OPTIMIZACION,
    )

    rutas_creadas = 0
    for responsable, recorrido in zip(planificacion.responsables, plan.rutas, strict=True):
        if not recorrido:
            continue
        ruta = Ruta(
            fecha=planificacion.fecha,
            ciudad=planificacion.ciudad,
            responsable_id=UUID(responsable),
            planificacion_id=planificacion.id,
        )
        db.add(ruta)
        db.flush()
        anterior = 0
        total_m = 0
        for orden, (nodo, llegada) in enumerate(recorrido, start=1):
            servicio, familia = ubicables[nodo - 1]
            total_m += metros[anterior][nodo]
            anterior = nodo
            ruta.paradas.append(
                ParadaRuta(
                    servicio_id=servicio.id,
                    orden=orden,
                    latitud=familia.latitud,
                    longitud=familia.longitud,
                    llegada_estimada=_instante(planificacion.fecha, llegada),
                )
            )
            servicio.ruta_id = ruta.id
            servicio.profesional_id = UUID(responsable)
        total_m += metros[anterior][0]
        ruta.distancia_km = round(total_m / 1000, 1)
        primera = recorrido[0][1] - segundos[0][recorrido[0][0]]
        ultima_nodo, ultima_llegada = recorrido[-1]
        fin = (
            ultima_llegada + _duracion(db, ubicables[ultima_nodo - 1][0]) + segundos[ultima_nodo][0]
        )
        ruta.duracion_min = max(0, (fin - primera) // 60)
        rutas_creadas += 1
    for nodo in plan.descartados:
        sin_asignar.append(
            {"servicio_id": str(ubicables[nodo - 1][0].id), "motivo": "no_cabe_en_la_jornada"}
        )

    planificacion.estado = "lista"
    planificacion.resultado = {
        "rutas": rutas_creadas,
        "asignados": len(ubicables) - len(plan.descartados),
        "sin_asignar": sin_asignar,
    }
    db.flush()
    for ruta in db.scalars(select(Ruta).where(Ruta.planificacion_id == planificacion.id)):
        poner_franjas(db, ruta)
    return planificacion


def fallo_planificacion(db: Session, planificacion_id: UUID, error: str) -> None:
    planificacion = db.get(PlanificacionRuta, planificacion_id)
    if planificacion is not None and planificacion.estado == "pendiente":
        planificacion.estado = "fallida"
        planificacion.error = error[:2000]
        db.flush()


# --- Consultas --------------------------------------------------------------------------------


def obtener(db: Session, ruta_id: UUID) -> Ruta:
    ruta = db.get(Ruta, ruta_id)
    if ruta is None:
        raise NoEncontrado("Ruta no encontrada")
    return ruta


def obtener_parada(db: Session, parada_id: UUID) -> ParadaRuta:
    parada = db.get(ParadaRuta, parada_id)
    if parada is None:
        raise NoEncontrado("Parada no encontrada")
    return parada


def cancelar(db: Session, ruta: Ruta) -> Ruta:
    """Deshace una ruta que aun no arranca: sus servicios vuelven a quedar por rutear."""
    if ruta.estado != "planificada":
        raise ReglaNegocio("Solo se cancela una ruta que no ha arrancado")
    for parada in ruta.paradas:
        servicio = db.get(Servicio, parada.servicio_id)
        if servicio is not None and servicio.ruta_id == ruta.id:
            servicio.ruta_id = None
    ruta.estado = "cancelada"
    db.flush()
    return ruta


# --- 6.7 Ejecucion ----------------------------------------------------------------------


def _servicio(db: Session, parada: ParadaRuta) -> Servicio:
    servicio = db.get(Servicio, parada.servicio_id)
    assert servicio is not None
    return servicio


def iniciar(db: Session, ruta: Ruta, usuario_id: UUID) -> Ruta:
    if ruta.estado != "planificada":
        raise ReglaNegocio("La ruta ya arranco o fue cancelada")
    if ruta.responsable_id not in (None, usuario_id):
        raise ReglaNegocio("Solo el responsable arranca la ruta")
    ruta.estado = "en_curso"
    ruta.inicio_real = ahora()
    db.flush()
    return ruta


def _en_curso(parada: ParadaRuta) -> None:
    if parada.ruta.estado != "en_curso":
        raise ReglaNegocio("La ruta no esta en curso")


def _sin_otra_en_curso(parada: ParadaRuta, que: str) -> None:
    """Quien sale a campo atiende una parada a la vez."""
    otra = next(
        (
            p
            for p in parada.ruta.paradas
            if p.estado in ("en_camino", "en_sitio") and p is not parada
        ),
        None,
    )
    if otra is not None:
        raise ReglaNegocio(f"Cierre la parada en curso antes de {que}")


def en_camino(db: Session, parada: ParadaRuta, usuario_id: UUID) -> ParadaRuta:
    """El tecnico sale hacia la familia: el servicio pasa a en ruta y se le avisa."""

    _en_curso(parada)
    if parada.estado != "pendiente":
        raise ReglaNegocio("La parada ya fue atendida o esta en curso")
    _sin_otra_en_curso(parada, "salir hacia otra")
    servicios.cambiar_estado(db, _servicio(db, parada), EstadoServicio.EN_RUTA, actor_id=usuario_id)
    parada.estado = "en_camino"
    _aviso(db, parada, PLANTILLA_EN_CAMINO, "aviso_en_camino_en")
    db.flush()
    return parada


def llegada(db: Session, parada: ParadaRuta, usuario_id: UUID) -> ParadaRuta:
    _en_curso(parada)
    if parada.estado not in ("pendiente", "en_camino"):
        raise ReglaNegocio("La llegada ya se registro")
    # Llegar sin haber avisado que se iba en camino tampoco deja dos paradas abiertas.
    _sin_otra_en_curso(parada, "llegar a otra")
    servicios.cambiar_estado(
        db, _servicio(db, parada), EstadoServicio.EN_ATENCION, actor_id=usuario_id
    )
    parada.estado = "en_sitio"
    parada.llegada_en = ahora()
    db.flush()
    return parada


def salida(
    db: Session,
    parada: ParadaRuta,
    usuario_id: UUID,
    *,
    nota: str | None,
    evidencia: bytes | None = None,
    nombre_evidencia: str | None = None,
) -> ParadaRuta:
    """Cierra la visita: el servicio se completa (si tiene sus pasos obligatorios) y la
    evidencia queda guardada. Con la ultima parada, la ruta termina."""

    _en_curso(parada)
    if parada.estado != "en_sitio":
        raise ReglaNegocio("Registre la llegada antes de la salida")
    servicios.cambiar_estado(
        db, _servicio(db, parada), EstadoServicio.COMPLETADO, actor_id=usuario_id
    )
    if evidencia:
        archivo = archivos.subir(
            db,
            evidencia,
            nombre=nombre_evidencia,
            proposito="adjunto_clinico",
            usuario_id=usuario_id,
        )
        parada.evidencia_archivo_id = archivo.id
    parada.nota = nota
    parada.estado = "completada"
    parada.salida_en = ahora()
    _quizas_finalizar(parada.ruta)
    db.flush()
    return parada


def _quizas_finalizar(ruta: Ruta) -> None:
    if all(p.estado in ("completada", "omitida") for p in ruta.paradas):
        ruta.estado = "finalizada"
        ruta.fin_real = ahora()


# --- 6.7 Cambios en caliente ------------------------------------------------------------


def _coordenada(parada: ParadaRuta) -> Coordenada:
    assert parada.latitud is not None and parada.longitud is not None
    return parada.latitud, parada.longitud


def _pendientes(ruta: Ruta) -> list[ParadaRuta]:
    return [p for p in ruta.paradas if p.estado == "pendiente"]


def _renumerar(ruta: Ruta, pendientes: list[ParadaRuta] | None = None) -> None:
    """Lo recorrido conserva su orden, lo pendiente sigue y lo omitido va al final."""
    por_orden = sorted(ruta.paradas, key=lambda p: p.orden)
    hechas = [p for p in por_orden if p.estado not in ("pendiente", "omitida")]
    omitidas = [p for p in por_orden if p.estado == "omitida"]
    if pendientes is None:
        pendientes = [p for p in por_orden if p.estado == "pendiente"]
    for orden, p in enumerate([*hechas, *pendientes, *omitidas], start=1):
        p.orden = orden


def recalcular_llegadas(db: Session, ruta: Ruta) -> None:
    """Reestima la llegada de lo que falta: desde la ultima parada cerrada (o la base) se
    suman viaje y atencion, esperando cuando se llega antes de la ventana."""
    pendientes = sorted(_pendientes(ruta), key=lambda p: p.orden)
    if not pendientes:
        return
    cerradas = [p for p in ruta.paradas if p.estado != "pendiente" and p.latitud is not None]
    cerradas.sort(key=lambda p: p.orden)
    if cerradas:
        ultima = cerradas[-1]
        origen: Coordenada = (ultima.latitud, ultima.longitud)  # type: ignore[assignment]
        reloj = _segundos(ultima.salida_en or ultima.llegada_en or ahora())
    else:
        origen = _base(db, ruta.ciudad)
        reloj = (
            _segundos(ruta.inicio_real) if ruta.inicio_real else _hora(settings.RUTA_JORNADA_INICIO)
        )
    puntos = [origen] + [_coordenada(p) for p in pendientes]
    _, segundos = distancias.matriz(db, puntos)
    anterior = 0
    for i, parada in enumerate(pendientes, start=1):
        servicio = _servicio(db, parada)
        visita = _visita(db, servicio)
        llegada_s = max(reloj + segundos[anterior][i], visita.inicio_min)
        parada.llegada_estimada = _instante(ruta.fecha, llegada_s)
        reloj = llegada_s + visita.duracion
        anterior = i


def omitir(
    db: Session, parada: ParadaRuta, motivo: str, *, cancelar_servicio: bool, usuario_id: UUID
) -> ParadaRuta:
    """Saca la parada de la ruta; las demas se renumeran y se reestima su llegada. El
    servicio se cancela o vuelve a quedar por rutear."""

    if parada.estado in ("completada", "omitida"):
        raise ReglaNegocio("La parada ya esta cerrada")
    servicio = _servicio(db, parada)
    if cancelar_servicio:
        # Cancelado, el servicio saca su parada de la ruta (`_seguir_servicio`).
        servicios.cambiar_estado(
            db, servicio, EstadoServicio.CANCELADO, motivo, actor_id=usuario_id
        )
        return parada
    servicio.ruta_id = None
    servicio.profesional_id = None
    if servicio.estado not in PROGRAMADOS:
        raise ReglaNegocio("Solo un servicio aun no atendido vuelve a quedar por rutear")
    _sacar(db, parada, motivo)
    return parada


def _sacar(db: Session, parada: ParadaRuta, motivo: str) -> None:
    parada.estado = "omitida"
    parada.motivo_omision = motivo
    ruta = parada.ruta
    _renumerar(ruta)
    if ruta.estado == "en_curso":
        _quizas_finalizar(ruta)
    recalcular_llegadas(db, ruta)
    poner_franjas(db, ruta)


def _seguir_servicio(
    db: Session, servicio: Servicio, anterior: EstadoServicio, destino: EstadoServicio
) -> None:
    """Un servicio cancelado sale de su ruta, lo cancele quien lo cancele (la ficha, la parada o
    el contrato de la familia): antes seguia como parada y la ruta lo visitaba. Reprogramado sale
    igual y vuelve a quedar por rutear: con la ruta del dia viejo puesta, no entraba en la del
    nuevo (encontrado el 2026-12-19)."""
    if (
        destino not in (EstadoServicio.CANCELADO, EstadoServicio.REPROGRAMADO)
        or servicio.ruta_id is None
    ):
        return
    parada = db.scalar(
        select(ParadaRuta).where(
            ParadaRuta.ruta_id == servicio.ruta_id,
            ParadaRuta.servicio_id == servicio.id,
            ParadaRuta.estado.not_in(("completada", "omitida")),
        )
    )
    if parada is not None:
        _sacar(db, parada, servicio.motivo_estado or "Servicio cancelado")
    if destino == EstadoServicio.REPROGRAMADO:
        servicio.ruta_id = None
        servicio.profesional_id = None


servicios.conectar_al_cambiar_estado("rutas", _seguir_servicio)


def sacar_lo_que_ya_no_va(db: Session, servicio_id: UUID) -> int:
    """Lo mismo que `_seguir_servicio`, en el worker y con cualquier perfil (encontrado el
    2026-12-19). La familia que cancela en el portal y Atencion, que cancela o reprograma, no leen
    las paradas: la base no se las ensena, no da error y la visita seguia en la ruta. Si ya salio,
    no hace nada."""
    servicio = db.get(Servicio, servicio_id)
    if servicio is None:
        return 0
    sacadas = 0
    for parada in db.scalars(
        select(ParadaRuta).where(
            ParadaRuta.servicio_id == servicio.id,
            ParadaRuta.estado.not_in(("completada", "omitida")),
        )
    ):
        if servicio.estado == EstadoServicio.CANCELADO:
            _sacar(db, parada, servicio.motivo_estado or "Servicio cancelado")
        elif servicio.ruta_id != parada.ruta_id:
            _sacar(db, parada, "La visita cambió de fecha")
        else:
            continue
        sacadas += 1
    return sacadas


def agregar(db: Session, ruta: Ruta, servicio_id: UUID) -> ParadaRuta:
    """Inserta un servicio en la posicion que menos tiempo agrega, sin tocar lo ya
    recorrido ni reordenar a mano el resto."""
    if ruta.estado not in ("planificada", "en_curso"):
        raise ReglaNegocio("La ruta esta cerrada")
    servicio = db.get(Servicio, servicio_id)
    if servicio is None:
        raise NoEncontrado("Servicio no encontrado")
    if servicio.ruta_id is not None:
        raise ReglaNegocio("El servicio ya esta en una ruta")
    if servicio.estado not in PROGRAMADOS or servicio.ciudad != ruta.ciudad:
        raise ReglaNegocio("Solo se agrega un servicio programado de la misma ciudad")
    if (
        servicio.programado_para is None
        or con_zona(servicio.programado_para).astimezone(ZONA_NEGOCIO).date() != ruta.fecha
    ):
        raise ReglaNegocio("El servicio no es de la fecha de la ruta")
    responsable = db.get(Usuario, ruta.responsable_id)
    # El auxiliar no hace consultas, aunque lleve otro perfil que no sea el de medico (12-09).
    if responsable is not None and not responsable.tiene(Rol.MEDICO):
        if not _lo_atiende_un_auxiliar(servicio):
            raise ReglaNegocio("Ese servicio lo atiende un medico: la ruta es de un auxiliar")
    activas = [p for p in ruta.paradas if p.estado != "omitida"]
    if len(activas) >= settings.RUTA_MAX_ATENCIONES:
        raise ReglaNegocio("La ruta ya tiene el maximo de atenciones del tecnico")
    familia = db.get(Familia, servicio.familia_id)
    assert familia is not None
    if familia.latitud is None or familia.longitud is None:
        raise ReglaNegocio("La familia no tiene ubicacion; no se puede rutear")

    pendientes = sorted(_pendientes(ruta), key=lambda p: p.orden)
    base = _base(db, ruta.ciudad)
    nuevo: Coordenada = (familia.latitud, familia.longitud)
    puntos = [base] + [_coordenada(p) for p in pendientes] + [nuevo]
    _, segundos = distancias.matriz(db, puntos)
    secuencia = list(range(1, len(pendientes) + 1))
    posicion = insertar_mas_barato(segundos, secuencia, len(puntos) - 1)

    parada = ParadaRuta(
        servicio_id=servicio.id, orden=0, latitud=familia.latitud, longitud=familia.longitud
    )
    ruta.paradas.append(parada)
    nuevas_pendientes = [*pendientes[:posicion], parada, *pendientes[posicion:]]
    _renumerar(ruta, nuevas_pendientes)
    servicio.ruta_id = ruta.id
    servicio.profesional_id = ruta.responsable_id
    db.flush()
    recalcular_llegadas(db, ruta)
    poner_franjas(db, ruta)
    return parada


# --- 6.7 Avisos -------------------------------------------------------------------------


def _aviso(db: Session, parada: ParadaRuta, plantilla: str, marca: str) -> None:
    """Una sola vez por parada y tipo de aviso. Sin plantilla aprobada se registra y la
    operacion sigue: un aviso que no sale no frena la ruta."""

    if getattr(parada, marca) is not None:
        return
    servicio = _servicio(db, parada)
    familia = db.get(Familia, servicio.familia_id)
    mascota = db.get(Mascota, servicio.mascota_id) if servicio.mascota_id else None
    assert familia is not None
    variables = [familia.titular_nombre, mascota.nombre if mascota else "tu mascota"]
    try:
        with db.begin_nested():
            mensaje = comunicaciones.encolar_plantilla(
                db,
                telefono=familia.telefono,
                plantilla=plantilla,
                variables=variables,
                familia_id=familia.id,
            )
            setattr(parada, marca, ahora())
            setattr(parada, _MENSAJE_DE[marca], mensaje.id)
    except Exception as e:  # noqa: BLE001
        logger.error("Aviso %s sin enviar para la parada %s: %s", plantilla, parada.id, e)


# Cada marca de aviso de la parada, con la columna de su mensaje (unidad 8d-3, parte 4).
_MENSAJE_DE = {
    "aviso_ventana_en": "aviso_ventana_mensaje_id",
    "aviso_en_camino_en": "aviso_en_camino_mensaje_id",
}


def aviso_no_salio(db: Session, mensaje_id: UUID) -> int:
    """IB-40 (unidad 8d-3, parte 4, decidido con el usuario el 2026-12-18): el aviso de la parada
    no salio, y su marca se quita para que no diga que se aviso. No se reintenta: la ventana se
    avisa al planear y «en camino» al salir, y un aviso tarde engana mas que ninguno. Solo cambia
    lo que sigue marcado con ese mensaje: un anuncio repetido no hace nada."""
    quitadas = 0
    for marca, columna in _MENSAJE_DE.items():
        for parada in db.scalars(
            select(ParadaRuta).where(
                getattr(ParadaRuta, columna) == mensaje_id, getattr(ParadaRuta, marca).is_not(None)
            )
        ):
            setattr(parada, marca, None)
            quitadas += 1
            if marca == "aviso_ventana_en":
                confirmacion.franja_sin_decir(db, _servicio(db, parada), mensaje_id)
    db.flush()
    return quitadas


def poner_franjas(db: Session, ruta: Ruta) -> int:
    """6.7-07 e IB-24: lo que se le dice a cada familia que falta por visitar, entre que horas llega
    y quien va. Corre cada vez que las llegadas se recalculan. La franja dicha solo cambia si la
    llegada se sale de ella, y entonces se le avisa (decidido con el usuario el 2026-12-19): antes
    se decia una vez y otra parada podia moverla sin que nadie lo supiera. Devuelve los mensajes."""
    margen = timedelta(minutes=settings.RUTA_AVISO_MARGEN_MIN)
    responsable = db.get(Usuario, ruta.responsable_id) if ruta.responsable_id else None
    enviados = 0
    for parada in _pendientes(ruta):
        if parada.llegada_estimada is None:
            continue
        servicio = _servicio(db, parada)
        llegada_ = con_zona(parada.llegada_estimada)
        if responsable is not None:
            servicio.atiende_nombre = responsable.nombre
        sigue_dentro = (
            servicio.llegada_desde is not None
            and servicio.llegada_hasta is not None
            and con_zona(servicio.llegada_desde) <= llegada_ <= con_zona(servicio.llegada_hasta)
        )
        if sigue_dentro and servicio.franja_dicha_en is not None:
            continue  # ya lo sabe, aunque la ruta se haya planeado otra vez
        if not sigue_dentro:
            servicio.llegada_desde, servicio.llegada_hasta = llegada_ - margen, llegada_ + margen
        mensaje_id = confirmacion.decir_la_franja(db, servicio)
        servicio.franja_dicha_en = ahora() if mensaje_id else None
        parada.aviso_ventana_en = ahora() if mensaje_id else None
        parada.aviso_ventana_mensaje_id = mensaje_id
        enviados += mensaje_id is not None
    db.flush()
    return enviados


def _a_quien_y_donde(db: Session, servicio_ids: set[UUID]) -> dict[UUID, dict[str, Any]]:
    """Lo que necesita quien sale a campo de cada servicio: a quien atiende, donde y en que
    ventana lo espera la familia. Tres consultas por lote, no por parada, y solo las columnas
    que se muestran: cargar la familia entera traeria tambien sus mascotas y contactos."""
    if not servicio_ids:
        return {}
    servicios_ = db.execute(
        select(
            Servicio.id,
            Servicio.familia_id,
            Servicio.mascota_id,
            Servicio.tipo_codigo,
            Servicio.programado_para,
            Servicio.observaciones,
            Servicio.franja_dicha_en,
        ).where(Servicio.id.in_(servicio_ids))
    ).all()
    familias = {
        f.id: f
        for f in db.execute(
            select(
                Familia.id,
                Familia.titular_nombre,
                Familia.telefono,
                Familia.direccion,
                Familia.complemento,
                Familia.barrio,
            ).where(Familia.id.in_({s.familia_id for s in servicios_}))
        )
    }
    mascota_ids = {s.mascota_id for s in servicios_ if s.mascota_id is not None}
    mascotas = (
        {
            m.id: m
            for m in db.execute(
                select(
                    Mascota.id,
                    Mascota.nombre,
                    Mascota.especie,
                    Mascota.fecha_nacimiento,
                    Mascota.peso_kg,
                ).where(Mascota.id.in_(mascota_ids))
            )
        }
        if mascota_ids
        else {}
    )
    ventana = timedelta(minutes=settings.RUTA_VENTANA_LLEGADA_MIN)
    detalle: dict[UUID, dict[str, Any]] = {}
    for s in servicios_:
        familia = familias[s.familia_id]
        mascota = mascotas.get(s.mascota_id)
        detalle[s.id] = {
            "tipo_codigo": s.tipo_codigo,
            "observaciones": s.observaciones,
            "ventana_desde": s.programado_para,
            "ventana_hasta": s.programado_para + ventana if s.programado_para else None,
            "avisada": s.franja_dicha_en is not None,
            "familia": {
                "id": familia.id,
                "titular_nombre": familia.titular_nombre,
                "telefono": familia.telefono,
                "direccion": familia.direccion,
                "complemento": familia.complemento,
                "barrio": None if familia.barrio == BARRIO_SIN_REGISTRAR else familia.barrio,
            },
            "mascota": (
                {
                    "id": mascota.id,
                    "nombre": mascota.nombre,
                    "especie": mascota.especie,
                    "fecha_nacimiento": mascota.fecha_nacimiento,
                    "peso_kg": mascota.peso_kg,
                }
                if mascota is not None
                else None
            ),
        }
    return detalle


def presentar_por_rutear(db: Session, servicios_: list[Servicio]) -> list[dict[str, Any]]:
    detalle = _a_quien_y_donde(db, {s.id for s in servicios_})
    return [
        {
            "id": s.id,
            "familia_id": s.familia_id,
            "ciudad": s.ciudad,
            "programado_para": s.programado_para,
        }
        | detalle[s.id]
        for s in servicios_
    ]


def presentar_varias(db: Session, rutas: list[Ruta]) -> list[dict[str, Any]]:
    """R2-PAN-06 Cada parada lleva a quien se atiende y donde: en campo, una parada que
    solo dice el tipo de servicio obliga a abrir el servicio y despues la familia."""
    detalle = _a_quien_y_donde(db, {p.servicio_id for r in rutas for p in r.paradas})
    return [
        {
            "id": ruta.id,
            "fecha": ruta.fecha,
            "ciudad": ruta.ciudad,
            "responsable_id": ruta.responsable_id,
            "estado": ruta.estado,
            "distancia_km": ruta.distancia_km,
            "duracion_min": ruta.duracion_min,
            "inicio_real": ruta.inicio_real,
            "fin_real": ruta.fin_real,
            "paradas": [
                {
                    "id": p.id,
                    "servicio_id": p.servicio_id,
                    "orden": p.orden,
                    "estado": p.estado,
                    "latitud": p.latitud,
                    "longitud": p.longitud,
                    "llegada_estimada": p.llegada_estimada,
                    "llegada_en": p.llegada_en,
                    "salida_en": p.salida_en,
                    "nota": p.nota,
                    "motivo_omision": p.motivo_omision,
                }
                | detalle[p.servicio_id]
                for p in sorted(ruta.paradas, key=lambda p: p.orden)
            ],
        }
        for ruta in rutas
    ]


def presentar(db: Session, ruta: Ruta) -> dict[str, Any]:
    return presentar_varias(db, [ruta])[0]
