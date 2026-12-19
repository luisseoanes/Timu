"""6.5-13 La confirmacion de la cita por WhatsApp (problema de diseno 2, unidad 9c, decidido con el
usuario el 2026-12-19).

A la familia se le pide que confirme con una plantilla que lleva dos botones. «Confirmo» confirma
la cita sola. «No puedo ese dia» no la cancela: deja una tarea a Atencion, porque muchas veces se
quiere otra fecha y cancelar suelta el cupo. Lo que escriba de su mano lo atiende una persona.

La de la clinica sale al programarla, en el worker, cuando ocurre `servicio.agendado`: vale para el
panel, el portal, lo autorizado y lo reprogramado. La de la visita a casa sale con su ruta
(`rutas.service`), que es cuando hay franja y quien va.

El dia habil anterior, lo que sigue sin confirmar deja una tarea por cita, que se cierra sola.
"""

from datetime import datetime, time, timedelta
from uuid import UUID

import structlog
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.calendario import es_habil, habil_siguiente
from app.core.enums import MODALIDADES_EN_CASA, EstadoServicio, MedioAutorizacion, TipoServicio
from app.core.errores import ReglaNegocio
from app.core.plantillas import declarar_plantilla
from app.core.tiempo import (
    ZONA_NEGOCIO,
    ahora,
    cita_en_palabras,
    con_zona,
    dia_en_palabras,
    hora_en_palabras,
    hoy,
)
from app.modules.comunicaciones import service as comunicaciones
from app.modules.comunicaciones.models import Mensaje
from app.modules.familias.models import Familia, Mascota
from app.modules.institucional import service as institucional
from app.modules.servicios import service
from app.modules.servicios.models import Servicio
from app.modules.tareas import service as tareas
from app.modules.tareas.models import Tarea

logger = structlog.get_logger(__name__)

CONFIRMO = "Confirmo"
NO_PUEDO = "No puedo ese día"
BOTONES = (CONFIRMO, NO_PUEDO)

PLANTILLA_CLINICA = declarar_plantilla(
    "confirmacion_clinica",
    "Confirmar la cita en la clínica",
    "el mensaje que le pide a la familia confirmar su cita en la clínica",
    botones=BOTONES,
)

PLANTILLA_VISITA = declarar_plantilla(
    "confirmacion_visita",
    "Confirmar la visita a casa",
    "el mensaje con la franja de llegada que le pide a la familia confirmar la visita",
    botones=BOTONES,
)
PLANTILLA_FRANJA = declarar_plantilla(
    "franja_cambiada",
    "Cambio en la hora de la visita",
    "el aviso de que cambió la hora a la que llega la visita",
)
# Las que piden confirmar: de ellas son los botones.
PIDEN_CONFIRMAR = (PLANTILLA_CLINICA, PLANTILLA_VISITA)

SIN_CONFIRMAR = "cita_sin_confirmar"
NO_PUEDE = "cita_no_puede"
FRANJA_SIN_DECIR = "cita_franja_sin_decir"


def indicaciones_en_frase(servicio: Servicio) -> str:
    """Lo que va tras «Indicaciones,» y antes del punto de la plantilla. Meta no admite una
    variable vacia."""
    return (servicio.indicaciones or "").strip().rstrip(".") or "ninguna"


def de_quien_y_que(db: Session, servicio: Servicio) -> tuple[Familia, str, str]:
    """La familia, el nombre del peludo y el del servicio, para una plantilla de la cita."""
    familia = db.get(Familia, servicio.familia_id)
    assert familia is not None
    mascota = db.get(Mascota, servicio.mascota_id) if servicio.mascota_id else None
    tipo = service.tipo_servicio(db, servicio.tipo_codigo)
    return familia, mascota.nombre if mascota else "tu peludo", tipo.nombre


def pedir(db: Session, servicio: Servicio, plantilla: str, variables: list[str]) -> bool:
    """Encola la plantilla que pide confirmar y lo marca en la cita. Un mensaje que no puede salir
    no frena nada: queda en el registro, y la tarea del dia anterior lo dice."""
    familia = db.get(Familia, servicio.familia_id)
    assert familia is not None
    try:
        with db.begin_nested():
            mensaje = comunicaciones.encolar_plantilla(
                db,
                telefono=familia.telefono,
                plantilla=plantilla,
                variables=variables,
                familia_id=familia.id,
            )
            servicio.aviso_confirmacion_en = ahora()
            servicio.aviso_confirmacion_mensaje_id = mensaje.id
    except ReglaNegocio as e:
        logger.error("Confirmacion sin pedir", servicio_id=str(servicio.id), error=str(e))
        return False
    return True


def pedir_la_de_la_clinica(db: Session, servicio_id: UUID) -> bool:
    """La cita que se acaba de programar en la clinica. Repetir el evento no la pide dos veces; con
    otra fecha si, porque reprogramar borra la marca."""
    servicio = db.get(Servicio, servicio_id, with_for_update=True)
    if (
        servicio is None
        or servicio.tipo != TipoServicio.CLINICO
        or servicio.aviso_confirmacion_en is not None
        or service.por_que_no_se_confirma(servicio) is not None
    ):
        return False
    assert servicio.programado_para is not None
    familia, peludo, que = de_quien_y_que(db, servicio)
    direccion = institucional.obtener(db).clinica_direccion
    if not direccion:
        logger.error("Confirmacion sin pedir: falta la direccion de la clinica en Datos de TIMU")
        return False
    return pedir(
        db,
        servicio,
        PLANTILLA_CLINICA,
        [
            familia.titular_nombre,
            peludo,
            que,
            cita_en_palabras(servicio.programado_para),
            direccion,
            indicaciones_en_frase(servicio),
        ],
    )


def decir_la_franja(db: Session, servicio: Servicio) -> UUID | None:
    """La franja de la visita, que la ruta acaba de poner en la cita. La primera vez, con el mensaje
    que pide confirmar. Si ya se le habia dicho otra, solo el cambio: no se le pide confirmar otra
    vez (decidido con el usuario el 2026-12-19). Devuelve el mensaje, o None si no pudo salir."""
    assert servicio.llegada_desde is not None and servicio.llegada_hasta is not None
    familia, peludo, que = de_quien_y_que(db, servicio)
    entre = [hora_en_palabras(servicio.llegada_desde), hora_en_palabras(servicio.llegada_hasta)]
    dia = dia_en_palabras(servicio.llegada_desde)
    if servicio.aviso_confirmacion_en is None:
        salio = pedir(
            db,
            servicio,
            PLANTILLA_VISITA,
            [
                familia.titular_nombre,
                peludo,
                dia,
                *entre,
                que[:1].lower() + que[1:],
                servicio.atiende_nombre or "el equipo de TIMU",
                indicaciones_en_frase(servicio),
            ],
        )
        return servicio.aviso_confirmacion_mensaje_id if salio else None
    try:
        with db.begin_nested():
            mensaje = comunicaciones.encolar_plantilla(
                db,
                telefono=familia.telefono,
                plantilla=PLANTILLA_FRANJA,
                variables=[familia.titular_nombre, peludo, dia, *entre],
                familia_id=familia.id,
            )
    except ReglaNegocio as e:
        logger.error("Cambio de franja sin avisar", servicio_id=str(servicio.id), error=str(e))
        _llamar_por_la_franja(db, servicio)
        return None
    return mensaje.id


def franja_sin_decir(db: Session, servicio: Servicio, mensaje_id: UUID) -> None:
    """El mensaje de la franja no salio: la familia no la sabe. Si era el que pide confirmar, lo
    dice la tarea del dia anterior; si era un cambio, espera a otra hora y hay que llamarla."""
    servicio.franja_dicha_en = None
    if servicio.aviso_confirmacion_en is None or (
        servicio.aviso_confirmacion_mensaje_id == mensaje_id
    ):
        return
    _llamar_por_la_franja(db, servicio)


def _llamar_por_la_franja(db: Session, servicio: Servicio) -> None:
    assert servicio.llegada_desde is not None and servicio.llegada_hasta is not None
    tareas.crear(
        db,
        titulo="Decirle a la familia que cambió la hora de su visita",
        area="servicio_cliente",
        prioridad="alta",
        vence_en_dias=0,
        descripcion=(
            f"El mensaje del cambio no salió, y la familia tiene otra hora. La visita del "
            f"{dia_en_palabras(servicio.llegada_desde)} llega ahora entre "
            f"{hora_en_palabras(servicio.llegada_desde)} y "
            f"{hora_en_palabras(servicio.llegada_hasta)}."
        ),
        familia_id=servicio.familia_id,
        servicio_id=servicio.id,
        origen=FRANJA_SIN_DECIR,
        clave=f"{FRANJA_SIN_DECIR}:{servicio.id}:{con_zona(servicio.llegada_desde):%Y-%m-%dT%H:%M}",
    )


def no_salio(db: Session, mensaje_id: UUID) -> int:
    """IB-40: el mensaje no salio, y la cita deja de figurar como pedida. No se reintenta: la tarea
    del dia anterior dice que no salio y alguien llama."""
    quitadas = 0
    for servicio in db.scalars(
        select(Servicio).where(Servicio.aviso_confirmacion_mensaje_id == mensaje_id)
    ):
        servicio.aviso_confirmacion_en = servicio.aviso_confirmacion_mensaje_id = None
        quitadas += 1
    db.flush()
    return quitadas


# --- Lo que responde la familia ---------------------------------------------------------------


def al_tocar_boton(db: Session, original: Mensaje, boton: str, linea: str) -> bool:
    """El boton que la familia toco en el mensaje de su cita. La plataforma le contesta en la misma
    conversacion: acaba de escribir, asi que la ventana de 24 horas esta abierta."""
    if boton not in BOTONES:
        return False
    servicio = db.scalar(
        select(Servicio)
        .where(Servicio.aviso_confirmacion_mensaje_id == original.id)
        .with_for_update()
    )
    if servicio is None:
        if original.plantilla not in PIDEN_CONFIRMAR:
            return False
        # Se reprogramo despues de este mensaje: la de ahora tiene el suyo.
        respuesta = YA_CAMBIO
    elif boton == CONFIRMO:
        respuesta = _confirma(db, servicio)
    else:
        respuesta = _no_puede(db, servicio)
    assert original.destino is not None
    comunicaciones.encolar_texto(
        db,
        telefono=original.destino,
        texto=respuesta,
        familia_id=original.familia_id,
        linea=linea,
    )
    return True


YA_CAMBIO = "Esa cita ya cambió o se cerró. En el portal de TIMU está cómo quedó."


def _confirma(db: Session, servicio: Servicio) -> str:
    try:
        service.confirmar(db, servicio, medio=MedioAutorizacion.WHATSAPP, por_id=None)
    except ReglaNegocio:
        return YA_CAMBIO
    assert servicio.programado_para is not None
    return f"Listo, tu cita del {dia_en_palabras(servicio.programado_para)} quedó confirmada."


def _no_puede(db: Session, servicio: Servicio) -> str:
    if servicio.estado not in (EstadoServicio.AGENDADO, EstadoServicio.CONFIRMADO):
        return YA_CAMBIO
    assert servicio.programado_para is not None
    cita = cita_en_palabras(servicio.programado_para)
    tareas.crear(
        db,
        titulo="La familia no puede en la fecha de su cita",
        area="servicio_cliente",
        prioridad="alta",
        vence_en_dias=0,
        descripcion=(
            f"Tocó «{NO_PUEDO}» en el mensaje de su cita del {cita}. La cita sigue programada y "
            "con su cupo. Acuerda otra fecha con la familia y reprográmala, o cancélala."
        ),
        familia_id=servicio.familia_id,
        servicio_id=servicio.id,
        origen=NO_PUEDE,
        clave=f"{NO_PUEDE}:{servicio.id}:{con_zona(servicio.programado_para):%Y-%m-%dT%H:%M}",
    )
    return "Gracias por avisar. El equipo de TIMU te escribe para buscar otra fecha."


# --- La tarea del dia habil anterior -----------------------------------------------------------


def tareas_sin_confirmar(db: Session) -> int:
    """Una tarea por cita que sigue sin confirmar, el dia habil anterior a la cita: un viernes, las
    del sabado, el domingo y el lunes. Se repite cada hora de la tarde sin duplicar (`clave`), para
    cubrir lo que se programa ese mismo dia. Un dia que no es habil no hay quien llame."""
    dia = hoy()
    if not es_habil(dia):
        return 0
    desde = datetime.combine(dia + timedelta(days=1), time.min, ZONA_NEGOCIO)
    hasta = datetime.combine(habil_siguiente(dia) + timedelta(days=1), time.min, ZONA_NEGOCIO)
    creadas = 0
    for servicio in db.scalars(
        select(Servicio)
        .where(
            Servicio.estado == EstadoServicio.AGENDADO,
            Servicio.tipo != TipoServicio.ALIADA,
            Servicio.programado_para >= desde,
            Servicio.programado_para < hasta,
        )
        .order_by(Servicio.programado_para, Servicio.id)
    ):
        creadas += _tarea_sin_confirmar(db, servicio)
    return creadas


def _tarea_sin_confirmar(db: Session, servicio: Servicio) -> bool:
    assert servicio.programado_para is not None
    clave = f"{SIN_CONFIRMAR}:{servicio.id}:{con_zona(servicio.programado_para):%Y-%m-%dT%H:%M}"
    ya = db.scalar(
        select(Tarea.id)
        .where(
            (Tarea.clave == clave)
            # Ya dijo que no puede: esa tarea es la misma llamada.
            | (
                (Tarea.servicio_id == servicio.id)
                & (Tarea.origen == NO_PUEDE)
                & (Tarea.estado != "cerrada")
            )
        )
        .limit(1)
    )
    if ya is not None:
        return False
    en_casa = servicio.tipo in MODALIDADES_EN_CASA
    if en_casa and servicio.ruta_id is None:
        que_paso = (
            "La visita todavía no tiene ruta, así que no hay franja ni quién va. Hay que planear "
            "la ruta, y con ella le sale el mensaje."
        )
    elif servicio.aviso_confirmacion_en is not None:
        que_paso = "Se le pidió por WhatsApp y no ha respondido."
    else:
        que_paso = "El mensaje que se lo pide no salió."
    dia = con_zona(servicio.programado_para).astimezone(ZONA_NEGOCIO).date()
    cuando = (
        "de mañana"
        if dia == hoy() + timedelta(days=1)
        else f"del {dia_en_palabras(servicio.programado_para)}"
    )
    tareas.crear(
        db,
        titulo=f"Confirmar con la familia la cita {cuando}",
        area="servicio_cliente",
        prioridad="alta",
        vence_en_dias=0,
        descripcion=(
            f"{que_paso} Es el {cita_en_palabras(servicio.programado_para)}. Cuando responda, "
            "regístralo en la ficha del servicio."
        ),
        familia_id=servicio.familia_id,
        servicio_id=servicio.id,
        origen=SIN_CONFIRMAR,
        clave=clave,
    )
    return True


# Al llegar la cita a uno de estos estados, ya no hay que confirmarla ni buscarle otra fecha.
_YA_NO_HACE_FALTA = {
    EstadoServicio.CONFIRMADO: "la familia confirmó",
    EstadoServicio.REPROGRAMADO: "la cita cambió de fecha",
    EstadoServicio.CANCELADO: "la cita se canceló",
    EstadoServicio.EN_RUTA: "la visita ya salió",
    EstadoServicio.EN_ATENCION: "la atención empezó",
}
CIERRAN_LAS_TAREAS = tuple(_YA_NO_HACE_FALTA)


def cerrar_tareas(db: Session, servicio_id: UUID, estado: EstadoServicio) -> int:
    """Corre en el worker, con el evento del estado: quien mueve la cita (la familia, el auxiliar)
    no siempre puede tocar las tareas. Confirmar no cierra la de una hora que no se le dijo."""
    origenes = [SIN_CONFIRMAR, NO_PUEDE]
    if estado != EstadoServicio.CONFIRMADO:
        origenes.append(FRANJA_SIN_DECIR)
    abiertas = select(Tarea).where(
        Tarea.servicio_id == servicio_id, Tarea.origen.in_(origenes), Tarea.estado != "cerrada"
    )
    cerradas = 0
    for tarea in db.scalars(abiertas.order_by(Tarea.id)):
        tareas.cerrar(db, tarea, f"Se cerró sola: {_YA_NO_HACE_FALTA[estado]}")
        cerradas += 1
    return cerradas
