"""6.19 Mensajeria: bandeja de salida con reintentos, estados de entrega y reglas de Meta.

Ningun modulo llama a la API de WhatsApp directamente: todos encolan aqui. Asi cada envio
queda trazado por destinatario (6.19), respeta la ventana de 24 horas y las bajas
(6.19) y solo usa plantillas aprobadas (6.19).
"""

import re
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any, Literal
from uuid import UUID

import structlog
from sqlalchemy import ColumnElement, and_, func, select, text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import nuevo_id
from app.core.enums import LineaWhatsApp
from app.core.errores import NoEncontrado, ReglaNegocio
from app.core.eventos import EventoDominio, declarar_evento
from app.core.outbox import publicar
from app.core.plantillas import botones_de
from app.core.tiempo import ahora, con_zona
from app.core.validaciones import normalizar_telefono, telefono_whatsapp
from app.integrations import correo
from app.integrations.whatsapp import (
    ErrorWhatsApp,
    WhatsAppClient,
    atiende_el_bot,
    es_falta_de_pago,
    linea_de_avisos,
    lineas_conectadas,
)
from app.modules.archivos import service as archivos
from app.modules.archivos.models import Archivo
from app.modules.comunicaciones.models import (
    BajaComunicaciones,
    ConversacionWhatsApp,
    EstadoMensaje,
    Mensaje,
    PlantillaWhatsApp,
)

logger = structlog.get_logger(__name__)

TAREA_ENVIO = "comunicaciones.enviar_mensaje"
EVENTO_ENCOLADO = declarar_evento("mensaje.encolado")
# Lo publica el webhook al validar la cabecera; el payload se procesa en el worker, de uno en uno
# y en el orden en que llegan: a la vez, un estado pisaba a otro y dos mensajes seguidos de una
# persona podian llegar al bot al reves (entorno de pruebas de 360dialog, 2026-12-04).
EVENTO_WEBHOOK = declarar_evento("whatsapp.webhook_recibido", en_orden=True)
MAX_INTENTOS = 5
# Unidad 8d-3, parte 4 (IB-40, decidido con el usuario el 2026-12-18): un mensaje que acaba fallido
# o sin enviar lo anuncia. Quien marco a alguien como avisado al encolarlo (el preventivo, la
# encuesta, la parada, el aviso de mora) quita la marca y, si su proceso lo reintenta, vuelve a
# avisar, hasta `TOPE_AVISOS` veces por aviso.
EVENTO_NO_SALIO = declarar_evento("mensaje.no_salio")
TOPE_AVISOS = 3
# Lo que devuelve un WhatsApp que espera a que salga el anterior al mismo numero (envio en serie).
EN_ESPERA = "en_espera"
VENTANA = timedelta(hours=24)
# Respuestas que se interpretan como pedido de baja de los envios masivos.
# El saldo de 360dialog a cero (2026-12-02): el error del mensaje empieza asi, para contar los que
# no salieron y avisar a Administracion hasta que vuelva a salir uno.
SIN_SALDO = "Sin saldo en 360dialog"
VENTANA_SALDO = timedelta(days=30)

PALABRAS_BAJA = {"BAJA", "STOP", "NO MAS", "NO MÁS", "DETENER"}

# Fotos, audios, videos y PDF que llegan por WhatsApp (unidad 63e; decidido con el usuario el
# 2026-12-05): se descargan en el worker, hasta 16 MB y con el tipo comprobado por sus bytes.
TAREA_ARCHIVO = "comunicaciones.guardar_archivo"
EVENTO_ARCHIVO = declarar_evento("whatsapp.archivo_recibido")
MAX_ARCHIVO = 16 * 1024 * 1024
_TIPOS_CON_ARCHIVO = frozenset({"image", "audio", "video", "document"})
# El de quien no se afilia se borra seis meses despues del ultimo mensaje de su conversacion,
# como el contacto de un registro en linea abandonado (decidido con el usuario el 2026-12-05).
RETENCION_ARCHIVOS_SIN_FAMILIA = timedelta(days=183)


# --- Plantillas (6.19) -------------------------------------------------------------------


def render(cuerpo: str, variables: list[str]) -> str:
    return re.sub(
        r"\{\{(\d+)\}\}",
        lambda m: variables[int(m.group(1)) - 1] if int(m.group(1)) <= len(variables) else "",
        cuerpo,
    )


def plantilla_vigente(db: Session, nombre: str, idioma: str = "es") -> PlantillaWhatsApp | None:
    return db.scalar(
        select(PlantillaWhatsApp)
        .where(
            PlantillaWhatsApp.nombre == nombre,
            PlantillaWhatsApp.idioma == idioma,
            PlantillaWhatsApp.estado_aprobacion == "aprobada",
            PlantillaWhatsApp.activa.is_(True),
        )
        .order_by(PlantillaWhatsApp.version.desc())
        .limit(1)
    )


def por_que_no_sale(db: Session, plantilla: str) -> Literal["sin_numero", "sin_plantilla"] | None:
    """Si una plantilla que envia el codigo saldria ahora, y si no, por que: lo que un texto de la
    interfaz necesita para no prometer un aviso que no sale (problema de diseno 16). Sin numero
    conectado, `encolar_plantilla` la encola igual y el envio se simula (local y staging).

    Meta guarda un solo texto por nombre: mientras revisa una version nueva, o si la rechaza o la
    pausa, la anterior sigue activa aqui pero tampoco sale (IP-34, unidad 9d)."""
    if not lineas_conectadas():
        return "sin_numero"
    vigente = plantilla_vigente(db, plantilla)
    if vigente is None:
        return "sin_plantilla"
    en_meta_hay_otra = db.scalar(
        select(PlantillaWhatsApp.id)
        .where(
            PlantillaWhatsApp.nombre == plantilla,
            PlantillaWhatsApp.idioma == vigente.idioma,
            PlantillaWhatsApp.version > vigente.version,
            PlantillaWhatsApp.estado_aprobacion.in_(("enviada", "rechazada", "pausada")),
        )
        .limit(1)
    )
    return "sin_plantilla" if en_meta_hay_otra is not None else None


def titulos_plantillas(db: Session) -> dict[str, str]:
    """El nombre que da el equipo a cada plantilla (por su codigo de Meta), el de su version mas
    reciente que lo tenga: reglas y campanas lo dicen en lugar del codigo."""
    filas = db.execute(
        select(PlantillaWhatsApp.nombre, PlantillaWhatsApp.titulo)
        .where(PlantillaWhatsApp.titulo.is_not(None))
        .order_by(PlantillaWhatsApp.nombre, PlantillaWhatsApp.version.desc())
    ).tuples()
    titulos: dict[str, str] = {}
    for nombre, titulo in filas:
        if titulo:
            titulos.setdefault(nombre, titulo)
    return titulos


def crear_version_plantilla(db: Session, datos: dict[str, Any]) -> PlantillaWhatsApp:
    ultima = db.scalar(
        select(func.max(PlantillaWhatsApp.version)).where(
            PlantillaWhatsApp.nombre == datos["nombre"],
            PlantillaWhatsApp.idioma == datos.get("idioma", "es"),
        )
    )
    if not datos.get("titulo"):
        # Una version nueva de la misma plantilla conserva el nombre que le da el equipo.
        datos = {**datos, "titulo": titulos_plantillas(db).get(datos["nombre"])}
    plantilla = PlantillaWhatsApp(**datos, version=(ultima or 0) + 1, estado_aprobacion="borrador")
    db.add(plantilla)
    db.flush()
    return plantilla


def _es_la_mas_reciente(db: Session, plantilla: PlantillaWhatsApp) -> bool:
    ultima = db.scalar(
        select(func.max(PlantillaWhatsApp.version)).where(
            PlantillaWhatsApp.nombre == plantilla.nombre,
            PlantillaWhatsApp.idioma == plantilla.idioma,
        )
    )
    return plantilla.version == ultima


def cambiar_estado_plantilla(
    db: Session, plantilla_id: UUID, estado: str, activa: bool | None
) -> PlantillaWhatsApp:
    plantilla = db.get(PlantillaWhatsApp, plantilla_id)
    if plantilla is None:
        raise NoEncontrado("Plantilla no encontrada")
    plantilla.estado_aprobacion = estado
    if activa is None and estado == "aprobada" and _es_la_mas_reciente(db, plantilla):
        # Aprobar el texto nuevo es ponerlo en uso (decidido con el usuario el 2026-11-20): pasa a
        # enviarse solo y la version anterior se retira. Aprobar una version vieja no la activa.
        activa = True
    if activa:
        if estado != "aprobada":
            raise ReglaNegocio("Solo una plantilla aprobada por Meta puede activarse")
        # Una sola version activa por nombre e idioma.
        otras = db.scalars(
            select(PlantillaWhatsApp).where(
                PlantillaWhatsApp.nombre == plantilla.nombre,
                PlantillaWhatsApp.idioma == plantilla.idioma,
                PlantillaWhatsApp.id != plantilla.id,
            )
        )
        for otra in otras:
            otra.activa = False
        # Primero se retira la anterior: el indice unico parcial no admite dos activas ni
        # un instante.
        db.flush()
        plantilla.activa = True
    elif activa is False or estado != "aprobada":
        plantilla.activa = False
    db.flush()
    return plantilla


def cambiar_estado_a_mano(
    db: Session, plantilla_id: UUID, estado: str, activa: bool | None
) -> PlantillaWhatsApp:
    """Lo que marca el equipo. Con WhatsApp conectado, que Meta la aprobo lo trae la
    sincronizacion: marcarla a mano haria intentar envios que Meta rechaza."""
    if estado == "aprobada" and WhatsAppClient(linea_de_avisos()).configurado:
        raise ReglaNegocio(
            "Con WhatsApp conectado, la aprobacion la trae Meta: usa «Sincronizar con Meta»"
        )
    return cambiar_estado_plantilla(db, plantilla_id, estado, activa)


# --- Plantillas en Meta por 360dialog (unidad 63) ---------------------------------------

_CATEGORIAS_META = {
    "utility": "UTILITY",
    "marketing": "MARKETING",
    "authentication": "AUTHENTICATION",
}
# Como dice Meta el estado de una plantilla, en los nuestros. DISABLED es la que Meta desactiva
# por su calidad: deja de poder enviarse, como una rechazada.
_ESTADOS_PLANTILLA_META = {
    "PENDING": "enviada",
    "IN_APPEAL": "enviada",
    "APPROVED": "aprobada",
    "REJECTED": "rechazada",
    "DISABLED": "rechazada",
    "PAUSED": "pausada",
}


def _id_en_meta(db: Session, plantilla: PlantillaWhatsApp) -> str | None:
    """El id de la plantilla en Meta, si alguna version ya se registro."""
    return db.scalar(
        select(PlantillaWhatsApp.id_externo)
        .where(
            PlantillaWhatsApp.nombre == plantilla.nombre,
            PlantillaWhatsApp.idioma == plantilla.idioma,
            PlantillaWhatsApp.id_externo.is_not(None),
        )
        .limit(1)
    )


def enviar_a_meta(db: Session, plantilla_id: UUID) -> PlantillaWhatsApp:
    """Manda la version a revision en Meta: la primera se crea y las siguientes editan la misma
    plantilla, porque Meta guarda un texto por nombre e idioma."""
    plantilla = db.get(PlantillaWhatsApp, plantilla_id)
    if plantilla is None:
        raise NoEncontrado("Plantilla no encontrada")
    if plantilla.estado_aprobacion not in ("borrador", "rechazada"):
        raise ReglaNegocio("Solo se envia a revision un borrador o una version rechazada")
    if not _es_la_mas_reciente(db, plantilla):
        raise ReglaNegocio("Solo se envia la version mas reciente: Meta guarda un texto")
    # Las plantillas se registran y salen por un solo numero (decidido el 2026-12-04).
    cliente = WhatsAppClient(linea_de_avisos())
    if not cliente.configurado:
        raise ReglaNegocio("WhatsApp no esta conectado: no hay a donde enviarla")
    componentes: list[dict[str, Any]]
    if plantilla.categoria == "authentication":
        # Unidad 8d-3 (IB-30): Meta da a la autenticacion un texto fijo, sin cuerpo ni ejemplos,
        # con la recomendacion de seguridad, los minutos que vale el codigo y el boton de copiarlo.
        componentes = [
            {"type": "BODY", "add_security_recommendation": True},
            {"type": "FOOTER", "code_expiration_minutes": settings.TOKEN_CODIGO_MINUTOS},
            {
                "type": "BUTTONS",
                "buttons": [{"type": "OTP", "otp_type": "COPY_CODE", "text": "Copiar código"}],
            },
        ]
    else:
        if len(plantilla.ejemplos) != len(plantilla.variables):
            raise ReglaNegocio("Falta un ejemplo de cada variable: Meta los pide para revisarla")
        cuerpo: dict[str, Any] = {"type": "BODY", "text": plantilla.cuerpo}
        if plantilla.ejemplos:
            cuerpo["example"] = {"body_text": [list(plantilla.ejemplos)]}
        componentes = [cuerpo]
        if botones := botones_de(plantilla.nombre):
            componentes.append(
                {
                    "type": "BUTTONS",
                    "buttons": [{"type": "QUICK_REPLY", "text": texto} for texto in botones],
                }
            )
    id_meta = _id_en_meta(db, plantilla)
    try:
        if id_meta:
            cliente.editar_plantilla(id_meta, componentes)
        else:
            id_meta = cliente.crear_plantilla(
                plantilla.nombre,
                plantilla.idioma,
                _CATEGORIAS_META[plantilla.categoria],
                componentes,
            )
    except ErrorWhatsApp as e:
        raise ReglaNegocio(f"Meta no recibio la plantilla: {e}") from e
    plantilla.id_externo = id_meta
    plantilla.estado_aprobacion = "enviada"
    plantilla.motivo_rechazo = None
    db.flush()
    return plantilla


def sincronizar_plantillas(db: Session) -> int:
    """Trae de Meta el estado de cada plantilla y lo aplica a la ultima version enviada (no a un
    borrador posterior). Aprobada pasa a enviarse; pausada o rechazada deja de hacerlo.
    Devuelve cuantas cambiaron."""
    cliente = WhatsAppClient(linea_de_avisos())
    if not cliente.configurado:
        return 0
    actualizadas = 0
    for remota in cliente.listar_plantillas():
        estado = _ESTADOS_PLANTILLA_META.get(str(remota.get("status")))
        if estado is None:
            continue
        plantilla = db.scalar(
            select(PlantillaWhatsApp)
            .where(
                PlantillaWhatsApp.nombre == remota.get("name"),
                PlantillaWhatsApp.idioma == remota.get("language"),
                PlantillaWhatsApp.estado_aprobacion != "borrador",
            )
            .order_by(PlantillaWhatsApp.version.desc())
            .limit(1)
        )
        if plantilla is None:
            continue  # registrada en Meta por otro medio: la plataforma no la conoce
        plantilla.id_externo = plantilla.id_externo or str(remota.get("id"))
        motivo = remota.get("rejected_reason") if estado == "rechazada" else None
        if (plantilla.estado_aprobacion, plantilla.motivo_rechazo) == (estado, motivo):
            continue
        plantilla.motivo_rechazo = motivo
        cambiar_estado_plantilla(db, plantilla.id, estado, None)
        actualizadas += 1
    db.flush()
    return actualizadas


# --- Bajas y ventana (6.19) --------------------------------------------------------------


def _baja_activa(destino: str) -> ColumnElement[bool]:
    return and_(BajaComunicaciones.destino == destino, BajaComunicaciones.reactivada_en.is_(None))


def esta_de_baja(db: Session, destino: str) -> bool:
    return bool(db.scalar(select(BajaComunicaciones.id).where(_baja_activa(destino))))


def registrar_baja(
    db: Session, destino: str, *, canal: str = "whatsapp", motivo: str | None = None
) -> BajaComunicaciones:
    existente = db.scalar(select(BajaComunicaciones).where(_baja_activa(destino)))
    if existente:
        return existente
    baja = BajaComunicaciones(destino=destino, canal=canal, motivo=motivo)
    db.add(baja)
    db.flush()
    return baja


def quitar_baja(db: Session, destino: str) -> None:
    baja = db.scalar(select(BajaComunicaciones).where(_baja_activa(destino)))
    if baja is None:
        raise NoEncontrado("El destino no esta dado de baja")
    baja.reactivada_en = ahora()
    db.flush()


def _linea_abierta(db: Session, telefono: str, linea: str | None = None) -> str | None:
    """El numero de TIMU con la ventana de 24 horas abierta para esta persona: Meta la abre por
    numero de empresa (unidad 63f). Sin decir cual, el ultimo al que escribio."""
    consulta = select(ConversacionWhatsApp.linea).where(
        ConversacionWhatsApp.telefono == telefono,
        ConversacionWhatsApp.ultimo_entrante_en > ahora() - VENTANA,
    )
    if linea is not None:
        consulta = consulta.where(ConversacionWhatsApp.linea == linea)
    return db.scalar(consulta.order_by(ConversacionWhatsApp.ultimo_entrante_en.desc()).limit(1))


def ventana_abierta(db: Session, telefono: str, linea: str | None = None) -> bool:
    """Si se le puede escribir texto libre a la persona: por `linea`, o por cualquier numero."""
    return _linea_abierta(db, telefono, linea) is not None


# --- Encolado (6.19) ---------------------------------------------------------------------


def _encolar(db: Session, mensaje: Mensaje) -> Mensaje:
    mensaje.id = mensaje.id or nuevo_id()  # el default de la columna solo se aplica en el flush
    # Lo mismo con el estado: sin esto, un texto libre (que no lo fija) no publicaba su envio y
    # salia a los 45 minutos, con el barrido de `reencolar_pendientes`.
    mensaje.estado = mensaje.estado or EstadoMensaje.ENCOLADO
    db.add(mensaje)
    if mensaje.estado == EstadoMensaje.ENCOLADO:
        # El envio sale cuando la transaccion se confirma (outbox), nunca antes.
        publicar(db, EventoDominio(EVENTO_ENCOLADO, {"mensaje_id": str(mensaje.id)}))
    return mensaje


def encolar_plantilla(
    db: Session,
    *,
    telefono: str,
    plantilla: str,
    variables: list[str] | None = None,
    familia_id: UUID | None = None,
    masivo: bool = False,
    campana_id: UUID | None = None,
    idioma: str = "es",
) -> Mensaje:
    variables = variables or []
    vigente = plantilla_vigente(db, plantilla, idioma)
    if vigente is None:
        raise ReglaNegocio(f"La plantilla '{plantilla}' no esta aprobada y activa")
    if len(variables) != len(vigente.variables):
        raise ReglaNegocio(
            f"La plantilla '{plantilla}' espera {len(vigente.variables)} variables "
            f"({', '.join(vigente.variables)}) y recibio {len(variables)}"
        )
    telefono = normalizar_telefono(telefono)
    omitido = masivo and esta_de_baja(db, telefono)
    mensaje = Mensaje(
        familia_id=familia_id,
        canal="whatsapp",
        destino=telefono,
        linea=linea_de_avisos(),
        plantilla=plantilla,
        variables=variables,
        contenido=render(vigente.cuerpo, variables),
        masivo=masivo,
        campana_id=campana_id,
        estado=EstadoMensaje.OMITIDO if omitido else EstadoMensaje.ENCOLADO,
        error="Destinatario dado de baja de envios masivos" if omitido else None,
    )
    _encolar(db, mensaje)
    db.flush()
    return mensaje


def encolar_texto(
    db: Session,
    *,
    telefono: str,
    texto: str,
    familia_id: UUID | None = None,
    linea: str | None = None,
) -> Mensaje:
    """Texto libre, por el numero `linea` o, sin decirlo, por el ultimo al que la persona
    escribio: solo dentro de su ventana de 24 horas en ese numero."""
    telefono = normalizar_telefono(telefono)
    abierta = _linea_abierta(db, telefono, linea)
    if abierta is None:
        raise ReglaNegocio(
            "Fuera de la ventana de 24 horas desde el ultimo mensaje de la persona "
            "solo se pueden enviar plantillas aprobadas"
        )
    mensaje = Mensaje(
        familia_id=familia_id, canal="whatsapp", linea=abierta, destino=telefono, contenido=texto
    )
    _encolar(db, mensaje)
    db.flush()
    return mensaje


def encolar_correo(
    db: Session,
    *,
    email: str,
    asunto: str,
    cuerpo: str,
    familia_id: UUID | None = None,
    masivo: bool = False,
) -> Mensaje:
    omitido = masivo and esta_de_baja(db, email)
    mensaje = Mensaje(
        familia_id=familia_id,
        canal="email",
        destino=email,
        asunto=asunto,
        contenido=cuerpo,
        masivo=masivo,
        estado=EstadoMensaje.OMITIDO if omitido else EstadoMensaje.ENCOLADO,
    )
    _encolar(db, mensaje)
    db.flush()
    return mensaje


# --- Envio (ejecutado por el worker) ----------------------------------------------------------


def asignar_familia(db: Session, familia_id: UUID, destinos: list[str], desde: datetime) -> int:
    """Mensajes enviados a estos destinos desde `desde` sin familia (el registro en linea
    escribe antes de que exista): pasan a la familia, a su historial y a su anonimizacion."""
    if not destinos:
        return 0
    mensajes = list(
        db.scalars(
            select(Mensaje).where(
                Mensaje.familia_id.is_(None),
                Mensaje.destino.in_(destinos),
                Mensaje.created_at >= desde,
            )
        )
    )
    for mensaje in mensajes:
        mensaje.familia_id = familia_id
    db.flush()
    return len(mensajes)


_SIN_CONFIGURAR = "La plataforma no tenía con qué enviarlo. "
# En pasado: queda guardado en el mensaje, y cuando se conecte el canal seguira siendo verdad.
SIN_CORREO = _SIN_CONFIGURAR + "Faltaba configurar el correo de la plataforma."
SIN_NUMERO = _SIN_CONFIGURAR + "Faltaba conectar el número de WhatsApp."


def procesar_envio(db: Session, mensaje_id: UUID, cliente: WhatsAppClient | None = None) -> str:
    """Intenta enviar. Devuelve el estado resultante, o 'reintentar' si el fallo es temporal
    y quedan intentos: el worker reprograma la tarea con espera creciente."""
    mensaje = db.get(Mensaje, mensaje_id, with_for_update=True)
    if mensaje is None or mensaje.estado != EstadoMensaje.ENCOLADO:
        return mensaje.estado if mensaje else "inexistente"
    if mensaje.canal == "whatsapp" and _anterior_en_cola(db, mensaje) is not None:
        # Envio en serie: lo despacha el anterior cuando sale o falla (`siguiente_en_cola`).
        return EN_ESPERA
    mensaje.intentos += 1
    try:
        if mensaje.canal == "email":
            assert mensaje.destino and mensaje.contenido is not None
            resultado = correo.enviar(mensaje.destino, mensaje.asunto or "", mensaje.contenido)
            mensaje.id_externo = None if resultado == "enviado" else resultado
        else:
            assert mensaje.linea
            cliente = cliente or WhatsAppClient(mensaje.linea)
            assert mensaje.destino
            destino = telefono_whatsapp(mensaje.destino)
            if mensaje.plantilla:
                # Una de autenticacion lleva el codigo tambien en el boton (unidad 8d-3, IB-30).
                vigente = plantilla_vigente(db, mensaje.plantilla)
                extra = (
                    {"boton_codigo": mensaje.variables[0]}
                    if vigente and vigente.categoria == "authentication" and mensaje.variables
                    else {}
                )
                mensaje.id_externo = cliente.enviar_plantilla(
                    destino, mensaje.plantilla, mensaje.variables, **extra
                )
            else:
                mensaje.id_externo = cliente.enviar_texto(destino, mensaje.contenido or "")
    except (ErrorWhatsApp, correo.ErrorCorreo) as e:
        sin_saldo = isinstance(e, ErrorWhatsApp) and e.sin_saldo
        mensaje.error = f"{SIN_SALDO}: {e}" if sin_saldo else str(e)
        if e.temporal and mensaje.intentos < MAX_INTENTOS:
            logger.warning("Envio %s fallo (intento %s): %s", mensaje.id, mensaje.intentos, e)
            return "reintentar"
        mensaje.estado = EstadoMensaje.FALLIDO
        logger.error("Envio %s fallido definitivamente: %s", mensaje.id, e)
        _anunciar_que_no_salio(db, mensaje)
        return mensaje.estado
    if mensaje.id_externo == "no_configurado":
        # Unidad 8d-3: los clientes no envian sin su clave o su servidor, y lo dicen asi.
        mensaje.id_externo = None
        mensaje.estado = EstadoMensaje.SIN_CONFIGURAR
        mensaje.error = SIN_CORREO if mensaje.canal == "email" else SIN_NUMERO
        _anunciar_que_no_salio(db, mensaje)
        return mensaje.estado
    mensaje.estado = EstadoMensaje.ENVIADO
    mensaje.enviado_en = ahora()
    mensaje.error = None
    return mensaje.estado


def _anunciar_que_no_salio(db: Session, mensaje: Mensaje) -> None:
    """Sale con la transaccion que deja el mensaje fallido o sin enviar (outbox): quien lo
    escucha busca su marca por el mensaje, asi que uno que no marco nada no hace nada."""
    publicar(db, EventoDominio(EVENTO_NO_SALIO, {"mensaje_id": str(mensaje.id)}))


def _en_cola(mensaje: Mensaje) -> Any:
    return select(Mensaje.id).where(
        Mensaje.canal == "whatsapp",
        Mensaje.linea == mensaje.linea,
        Mensaje.destino == mensaje.destino,
        Mensaje.estado == EstadoMensaje.ENCOLADO,
    )


def _anterior_en_cola(db: Session, mensaje: Mensaje) -> UUID | None:
    """El WhatsApp anterior (por id, UUIDv7: orden de creacion) al mismo numero que sigue sin
    salir. Cada mensaje sale en su propia tarea, y sin esto dos de un mismo turno del bot podian
    llegar al reves (visto en el entorno de pruebas de 360dialog el 2026-12-04)."""
    return db.scalar(_en_cola(mensaje).where(Mensaje.id < mensaje.id).limit(1))


def siguiente_en_cola(db: Session, mensaje_id: UUID) -> UUID | None:
    """El WhatsApp que esperaba a este, al mismo numero: el worker lo despacha cuando este sale o
    falla. Si no lo encuentra (el siguiente aun no existia), su propia tarea ya no espera."""
    mensaje = db.get(Mensaje, mensaje_id)
    if mensaje is None or mensaje.canal != "whatsapp":
        return None
    return db.scalar(_en_cola(mensaje).where(Mensaje.id > mensaje.id).order_by(Mensaje.id).limit(1))


def sin_saldo(db: Session, linea: str) -> tuple[datetime | None, int]:
    """Desde cuando 360dialog no envia por falta de saldo en el numero `linea` (cada uno tiene el
    suyo) y cuantos mensajes no salieron, contando desde el ultimo que si salio por ese numero.
    Sin fallos asi, (None, 0). Lo calcula la funcion `whatsapp_sin_saldo()` de la base (0070):
    Administracion, que lo ve, no lee `mensajes`."""
    primero, cuantos = db.execute(
        text(
            "SELECT primero, cuantos FROM whatsapp_sin_saldo(:prefijo, :desde,"
            " CAST(:linea AS linea_whats_app))"
        ),
        {"prefijo": SIN_SALDO, "desde": ahora() - VENTANA_SALDO, "linea": str(linea)},
    ).one()
    return primero, int(cuantos)


def pendientes_por_reencolar(db: Session, antiguedad: timedelta) -> list[UUID]:
    """Mensajes que siguen encolados mucho despues de creados (broker caido al encolar)."""
    limite = ahora() - antiguedad
    ids = db.scalars(
        select(Mensaje.id).where(
            Mensaje.estado == EstadoMensaje.ENCOLADO, Mensaje.created_at < limite
        )
    )
    return list(ids)


# --- Webhook de Meta (6.19) --------------------------------------------------------------

_ESTADOS_META = {
    "sent": EstadoMensaje.ENVIADO,
    "delivered": EstadoMensaje.ENTREGADO,
    "read": EstadoMensaje.LEIDO,
    "failed": EstadoMensaje.FALLIDO,
}


def _ts(valor: str | None) -> datetime:
    return datetime.fromtimestamp(int(valor), UTC) if valor else ahora()


# --- Entrantes: a quien pertenece el numero y quien contesta lo deciden otros dominios --------
# Casi todos los dominios encolan aqui, asi que comunicaciones no puede depender de ninguno.
# Quien compone el proceso le conecta como identificar a la familia de un numero y la cadena
# de respondedores (`conectar_entrantes`, en app/workers/tasks/comunicaciones.py): cada uno
# recibe (sesion, telefono, texto, familia_id, linea) y dice si atendio el mensaje; `linea` es el
# numero de TIMU al que llego (el bot comercial solo atiende el de Comercial).
IdentificarFamilia = Callable[[Session, str], UUID | None]
Respondedor = Callable[[Session, str, str, UUID | None, str], bool]
# Coexistencia (unidad 63): que hacer cuando alguien del equipo escribe desde la app de WhatsApp.
AlEscribirDesdeLaApp = Callable[[Session, str], None]

_identificar_familia: IdentificarFamilia | None = None
_respondedores: tuple[Respondedor, ...] = ()


_al_escribir_desde_la_app: AlEscribirDesdeLaApp | None = None


def conectar_copias(manejador: AlEscribirDesdeLaApp) -> None:
    """Fija que pasa cuando llega la copia de lo que el equipo escribio desde la app: que el bot
    deje de contestar en esa conversacion (comercial, al importarse los manejadores)."""
    global _al_escribir_desde_la_app
    _al_escribir_desde_la_app = manejador


# Unidad 9c: el boton que la persona toca en una plantilla. Recibe (sesion, el mensaje que se le
# envio, el texto del boton, el numero al que llego) y dice si lo atendio. Meta dice que mensaje es,
# asi que no hay que interpretar nada.
AlTocarBoton = Callable[[Session, Mensaje, str, str], bool]
_al_tocar_boton: AlTocarBoton | None = None


def conectar_botones(manejador: AlTocarBoton) -> None:
    """Fija que pasa al tocar un boton de una plantilla (las citas, en el worker)."""
    global _al_tocar_boton
    _al_tocar_boton = manejador


def _de_que_mensaje_es(db: Session, msg: dict[str, Any], telefono: str) -> Mensaje | None:
    """El mensaje nuestro cuyo boton toco la persona. El destino tiene que ser el suyo: el
    identificador lo pone Meta, pero no se contesta una cita de otro numero."""
    original = (msg.get("context") or {}).get("id")
    if msg.get("type") != "button" or not original:
        return None
    return db.scalar(
        select(Mensaje).where(
            Mensaje.id_externo == original,
            Mensaje.direccion == "saliente",
            Mensaje.destino == telefono,
        )
    )


def conectar_entrantes(identificar: IdentificarFamilia, *respondedores: Respondedor) -> None:
    """Fija como se atienden los mensajes entrantes. Los respondedores se prueban en orden y
    el primero que devuelve True se queda con el mensaje."""
    global _identificar_familia, _respondedores
    _identificar_familia, _respondedores = identificar, respondedores


def _familia_por_telefono(db: Session, telefono: str) -> UUID | None:
    if _identificar_familia is None:
        # Sin conectar, los entrantes se guardarian sin familia y nadie los contestaria.
        raise RuntimeError("comunicaciones sin conectar: falta conectar_entrantes()")
    return _identificar_familia(db, telefono)


def _aplicar_estado(db: Session, st: dict[str, Any]) -> None:
    mensaje = db.scalar(select(Mensaje).where(Mensaje.id_externo == st.get("id")).with_for_update())
    nuevo = _ESTADOS_META.get(st.get("status", ""))
    if mensaje is None or nuevo is None:
        return
    momento = _ts(st.get("timestamp"))
    if nuevo == EstadoMensaje.FALLIDO:
        # Meta puede repetir el estado: el fallo se anuncia la primera vez.
        ya_fallido = mensaje.estado == EstadoMensaje.FALLIDO
        mensaje.estado = nuevo
        errores = st.get("errors") or [{}]
        error = errores[0].get("title") or errores[0].get("message") or "Fallo en Meta"
        pago = es_falta_de_pago(str(errores[0].get("code", ""))) or es_falta_de_pago(error)
        mensaje.error = f"{SIN_SALDO}: {error}" if pago else error
        if not ya_fallido:
            _anunciar_que_no_salio(db, mensaje)
        return
    if nuevo == EstadoMensaje.ENTREGADO:
        mensaje.entregado_en = mensaje.entregado_en or momento
    if nuevo == EstadoMensaje.LEIDO:
        mensaje.leido_en = mensaje.leido_en or momento
        mensaje.entregado_en = mensaje.entregado_en or momento
    # Los eventos pueden llegar desordenados: el estado solo avanza.
    actual = EstadoMensaje.ORDEN.get(mensaje.estado, -1)
    if EstadoMensaje.ORDEN[nuevo] > actual:
        mensaje.estado = nuevo


def _remitente(numero: str) -> str:
    """Los numeros colombianos se normalizan para encontrar a la familia; uno extranjero
    se guarda tal cual en E.164 en lugar de tumbar el resto del webhook."""
    try:
        return normalizar_telefono(numero)
    except ValueError:
        return "+" + numero.lstrip("+")


def _anunciar_archivo(db: Session, mensaje: Mensaje, tipo: str, adjunto: dict[str, Any]) -> None:
    """Si el mensaje trae un archivo de los que se guardan, el worker lo descarga despues: el
    webhook no espera a 360dialog. Un documento que no dice ser PDF ni se pide (un Word puede
    pesar 100 MB), y un sticker queda anotado como antes."""
    media_id = adjunto.get("id")
    if tipo not in _TIPOS_CON_ARCHIVO or not media_id:
        return
    if tipo == "document" and adjunto.get("mime_type") != "application/pdf":
        return
    db.flush()
    publicar(
        db,
        EventoDominio(
            EVENTO_ARCHIVO, {"mensaje_id": str(mensaje.id), "media_id": media_id, "tipo": tipo}
        ),
    )


def guardar_archivo(db: Session, mensaje_id: UUID, media_id: str, tipo: str) -> str:
    """6.19 Descarga de 360dialog, con la clave del numero del mensaje, el archivo que llego con
    el y lo guarda unido a el. Devuelve `guardado`, `descartado` (no se reintenta: un rechazo de
    360dialog, un tipo que no se guarda o uno de mas de 16 MB; `error` dice por que) o
    `reintentar` (red o 360dialog caidos)."""
    mensaje = db.get(Mensaje, mensaje_id)
    if mensaje is None or mensaje.archivo_id is not None or mensaje.linea is None:
        return "descartado"
    try:
        contenido = WhatsAppClient(mensaje.linea).descargar_archivo(media_id, MAX_ARCHIVO)
    except ErrorWhatsApp as e:
        if e.temporal:
            return "reintentar"
        logger.warning("Archivo de WhatsApp sin guardar", mensaje_id=str(mensaje_id), error=str(e))
        archivo_sin_guardar(db, mensaje_id, e.para_mostrar or "360dialog no entregó el archivo")
        return "descartado"
    tipo_real = archivos.tipo_de_medio(contenido, tipo)
    if tipo_real is None:
        archivo_sin_guardar(db, mensaje_id, "no es una imagen, un audio, un video ni un PDF")
        return "descartado"
    archivo = archivos.guardar_bytes(
        db,
        contenido=contenido,
        nombre=f"whatsapp.{archivos.extension(tipo_real)}",
        proposito="whatsapp",
        usuario_id=None,
        tipo=tipo_real,
    )
    mensaje.archivo_id = archivo.id
    db.flush()
    return "guardado"


def archivo_sin_guardar(db: Session, mensaje_id: UUID, motivo: str) -> None:
    """El archivo de un mensaje no se pudo guardar: lo dice su `error` (un mensaje recibido no
    tiene otro), para que el equipo lo busque en la app de WhatsApp."""
    mensaje = db.get(Mensaje, mensaje_id)
    if mensaje is not None:
        mensaje.error = f"El archivo no se guardó: {motivo}"[:1000]
        db.flush()


def purgar_archivos_sin_familia(db: Session) -> list[str]:
    """Ley 1581 (decidido con el usuario el 2026-12-05): los archivos de una conversacion con
    quien no es de una familia se borran seis meses despues de su ultimo mensaje. El mensaje
    queda; el archivo, como constancia, purgado. Devuelve las claves que hay que borrar del
    almacenamiento, despues de confirmar."""
    limite = ahora() - RETENCION_ARCHIVOS_SIN_FAMILIA
    m = Mensaje.__table__.alias("m")
    otro = Mensaje.__table__.alias("otro")
    reciente = (
        select(otro.c.id).where(otro.c.destino == m.c.destino, otro.c.created_at >= limite).exists()
    )
    sin_familia = (
        select(Archivo)
        .join(m, m.c.archivo_id == Archivo.id)
        .where(
            Archivo.purgado_en.is_(None),
            m.c.familia_id.is_(None),
            ~reciente,
            # comunicaciones no depende de familias: el telefono del titular, por SQL.
            text("NOT EXISTS (SELECT 1 FROM familias f WHERE f.telefono = m.destino)"),
        )
    )
    purgados = list(db.scalars(sin_familia))
    for archivo in purgados:
        archivo.purgado_en = ahora()
    db.flush()
    return [a.clave for a in purgados]


def _registrar_entrante(db: Session, msg: dict[str, Any], linea: str) -> None:
    telefono = _remitente(msg["from"])
    if db.scalar(select(Mensaje.id).where(Mensaje.id_externo == msg.get("id"))):
        return  # Meta reintenta webhooks: el mismo mensaje no se registra dos veces
    familia_id = _familia_por_telefono(db, telefono)
    tipo = str(msg.get("type", "desconocido"))
    cuerpo = msg.get(tipo)
    adjunto: dict[str, Any] = cuerpo if isinstance(cuerpo, dict) else {}
    texto = (
        (msg.get("text") or {}).get("body")
        or (msg.get("button") or {}).get("text")
        or adjunto.get("caption")
    )
    mensaje = Mensaje(
        familia_id=familia_id,
        canal="whatsapp",
        linea=linea,
        direccion="entrante",
        destino=telefono,
        contenido=texto or f"[{tipo}]",
        estado=EstadoMensaje.RECIBIDO,
        id_externo=msg.get("id"),
    )
    db.add(mensaje)
    _anunciar_archivo(db, mensaje, tipo, adjunto)
    momento = _ts(msg.get("timestamp"))
    conversacion = db.scalar(
        select(ConversacionWhatsApp).where(
            ConversacionWhatsApp.telefono == telefono, ConversacionWhatsApp.linea == linea
        )
    )
    if conversacion is None:
        db.add(
            ConversacionWhatsApp(
                telefono=telefono, linea=linea, familia_id=familia_id, ultimo_entrante_en=momento
            )
        )
    else:
        conversacion.ultimo_entrante_en = max(con_zona(conversacion.ultimo_entrante_en), momento)
        conversacion.familia_id = conversacion.familia_id or familia_id
    if texto and texto.strip().upper() in PALABRAS_BAJA:
        registrar_baja(db, telefono, motivo="Solicitada por WhatsApp")
    elif texto:
        # Cada respondedor va aislado: si falla, el mensaje entrante y los estados de entrega
        # del mismo webhook se registran igual.
        try:
            original = _de_que_mensaje_es(db, msg, telefono)
            if original is not None and _al_tocar_boton is not None:
                db.flush()  # la ventana de 24 horas que abre este mensaje, para el acuse
                with db.begin_nested():
                    if _al_tocar_boton(db, original, texto, linea):
                        return
            for responder in _respondedores:
                with db.begin_nested():
                    if responder(db, telefono, texto, familia_id, linea):
                        break
        except Exception:  # noqa: BLE001
            logger.exception("Respuesta automatica fallida para %s", telefono)


# Lo que la app de WhatsApp manda al conectar el numero (el historial, una sola vez) y la
# sincronizacion de sus contactos: se recibe y no se guarda (decidido con el usuario el
# 2026-12-03). Sin esto, el bot contestaria mensajes de hace meses.
_CAMPOS_IGNORADOS = frozenset({"history", "smb_app_state_sync"})


def _registrar_copia(db: Session, echo: dict[str, Any], linea: str) -> bool:
    """Coexistencia (unidad 63): lo que el equipo escribio desde la app llega como copia
    (`smb_message_echoes`). Se guarda como mensaje saliente, en la conversacion de la familia, y el
    bot deja de contestar. No abre la ventana de 24 horas: solo la abre la persona."""
    if not echo.get("to"):
        # Meta omite el numero si la persona usa un nombre de usuario: solo da su identificador.
        logger.warning("Copia de la app sin numero de destino: no se registra")
        return False
    if db.scalar(select(Mensaje.id).where(Mensaje.id_externo == echo.get("id"))):
        return False  # 360dialog reintenta: la misma copia no se registra dos veces
    telefono = _remitente(echo["to"])
    tipo = str(echo.get("type", "desconocido"))
    cuerpo = echo.get(tipo)
    contenido: dict[str, Any] = cuerpo if isinstance(cuerpo, dict) else {}
    texto = contenido.get("body") or contenido.get("caption")
    familia_id = _familia_por_telefono(db, telefono)
    mensaje = Mensaje(
        familia_id=familia_id,
        canal="whatsapp",
        linea=linea,
        direccion="saliente",
        destino=telefono,
        contenido=texto or f"[{tipo}]",
        estado=EstadoMensaje.ENVIADO,
        id_externo=echo.get("id"),
        enviado_en=_ts(echo.get("timestamp")),
    )
    db.add(mensaje)
    _anunciar_archivo(db, mensaje, tipo, contenido)
    db.flush()
    if not atiende_el_bot(linea, familia_id is not None):
        return True  # en este numero el bot no atiende a esta persona: no hay a quien callar
    if _al_escribir_desde_la_app is None:
        raise RuntimeError("comunicaciones sin conectar: falta conectar_copias()")
    try:
        with db.begin_nested():
            _al_escribir_desde_la_app(db, telefono)
    except Exception:  # noqa: BLE001  la copia queda registrada aunque falle lo demas
        logger.exception("No se pudo pasar a un asesor la conversacion de %s", telefono)
    return True


def procesar_evento_whatsapp(
    db: Session, payload: dict[str, Any], linea: str = LineaWhatsApp.COMERCIAL
) -> dict[str, int]:
    """Lo que 360dialog manda al webhook de un numero de TIMU (`linea`). Por omision, el de
    Comercial, el del bot: asi lo usan la siembra y las pruebas de la conversacion."""
    conteo = {"estados": 0, "entrantes": 0, "copias": 0, "ignorados": 0}
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            if change.get("field") in _CAMPOS_IGNORADOS:
                conteo["ignorados"] += 1
                continue
            valor = change.get("value", {})
            for st in valor.get("statuses", []):
                _aplicar_estado(db, st)
                conteo["estados"] += 1
            for msg in valor.get("messages", []):
                _registrar_entrante(db, msg, linea)
                conteo["entrantes"] += 1
            for echo in valor.get("message_echoes", []):
                conteo["copias"] += _registrar_copia(db, echo, linea)
            db.flush()
    return conteo
