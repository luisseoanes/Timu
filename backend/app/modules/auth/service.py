import hmac
import secrets
from collections.abc import Callable
from datetime import timedelta
from typing import Literal
from uuid import UUID

import structlog
from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import acotar_publico, nuevo_id
from app.core.enums import PropositoToken, Rol
from app.core.errores import Conflicto, ErrorDominio, NoEncontrado, ReglaNegocio
from app.core.plantillas import declarar_plantilla
from app.core.security import (
    generar_token_opaco,
    hash_password,
    hash_token,
    password_inutilizable,
    verify_password,
)
from app.core.tiempo import ahora, con_zona
from app.core.validaciones import normalizar_telefono
from app.integrations import correo
from app.modules.auth import sesiones
from app.modules.auth.models import TokenUsoUnico, Usuario
from app.modules.auth.schemas import (
    EstadoEnlace,
    UsuarioCreate,
    UsuarioUpdate,
    validar_perfiles,
)
from app.modules.comunicaciones import service as comunicaciones

logger = structlog.get_logger(__name__)

Proposito = Literal["recuperacion", "activacion"]


class EnlaceInvalido(ErrorDominio):
    status_code = 400
    codigo = "enlace_invalido"


# Por WhatsApp a quien no tiene correo: sin la plantilla, el enlace no le llega.
PLANTILLA_ACTIVAR = declarar_plantilla(
    "activar_cuenta", "Activar la cuenta", "el enlace para activar la cuenta del portal"
)
PLANTILLA_RECUPERAR = declarar_plantilla(
    "recuperar_clave", "Recuperar la contraseña", "el enlace para recuperar la contraseña"
)
SIN_CODIGO = "Hoy no podemos enviar códigos por WhatsApp. Entra con tu contraseña."
SIN_RECUPERAR_CORREO = "Hoy no podemos enviar el enlace por correo."
SIN_RECUPERAR_WHATSAPP = "Hoy no podemos enviar el enlace por WhatsApp."
Canal = Literal["correo", "whatsapp"]
PLANTILLA_CODIGO = declarar_plantilla(
    "codigo_ingreso", "Código de ingreso", "el código para entrar al portal con el celular"
)


def _normalizar_identificador(identificador: str) -> tuple[str, str] | None:
    identificador = identificador.strip()
    if "@" in identificador:
        return "email", identificador.lower()
    try:
        return "telefono", normalizar_telefono(identificador)
    except ValueError:
        return None


def get_by_identificador(db: Session, identificador: str) -> Usuario | None:
    par = _normalizar_identificador(identificador)
    if par is None:
        return None
    campo, valor = par
    columna = Usuario.email if campo == "email" else Usuario.telefono
    acotar_publico(db, **{f"ingreso_{campo}": valor})
    return db.scalar(select(Usuario).where(columna == valor))


def _verificar_disponible(
    db: Session, email: str | None, telefono: str | None, excluir: UUID | None = None
) -> None:
    condiciones = []
    if email:
        condiciones.append(Usuario.email == email)
    if telefono:
        condiciones.append(Usuario.telefono == telefono)
    stmt = select(Usuario.id).where(or_(*condiciones))
    if excluir:
        stmt = stmt.where(Usuario.id != excluir)
    if condiciones and db.scalar(stmt.limit(1)):
        raise Conflicto("Ya existe un usuario con ese email o telefono")


# --- El usuario de una clinica aliada --------------------------------------------------------
# aliadas importa auth, asi que auth no puede importarla: aliadas/service.py le conecta, al
# importarse (la API lo carga siempre), que comprueba que la clinica no se elimino.
ExigirAliada = Callable[[Session, UUID], None]
_exigir_aliada: ExigirAliada | None = None


def conectar_aliada(exigir: ExigirAliada) -> None:
    global _exigir_aliada
    _exigir_aliada = exigir


def _con_su_aliada(db: Session, usuario: Usuario) -> None:
    """Despues de guardarlo: entonces la clinica ya no puede cambiar por debajo."""
    if usuario.clinica_aliada_id is None or not usuario.activo:
        return
    if _exigir_aliada is None:
        # Sin conectar, volveria a entrar quien ya no puede.
        raise RuntimeError("auth sin conectar: falta conectar_aliada()")
    _exigir_aliada(db, usuario.clinica_aliada_id)


def create_usuario(db: Session, data: UsuarioCreate) -> Usuario:
    email = data.email.lower() if data.email else None
    _verificar_disponible(db, email, data.telefono)
    usuario = Usuario(
        email=email,
        telefono=data.telefono,
        nombre=data.nombre,
        rol=data.rol,
        perfiles=data.perfiles,
        hashed_password=hash_password(data.password),
        clinica_aliada_id=data.clinica_aliada_id,
    )
    db.add(usuario)
    db.flush()
    _con_su_aliada(db, usuario)
    return usuario


def actualizar_usuario(
    db: Session, usuario_id: UUID, data: UsuarioUpdate, actor: Usuario
) -> Usuario:
    usuario = db.get(Usuario, usuario_id)
    if usuario is None:
        raise NoEncontrado("Usuario no encontrado")
    cambios = data.model_dump(exclude_unset=True)
    de_perfil = "rol" in cambios or "perfiles" in cambios
    if usuario.id == actor.id and (de_perfil or cambios.get("activo") is False):
        raise ReglaNegocio("No puede cambiar su propio perfil ni desactivarse")
    if cambios.get("rol") == Rol.ALIADA and usuario.clinica_aliada_id is None:
        raise ReglaNegocio("Un usuario aliado se crea con su clinica; no se convierte")
    if de_perfil:
        rol = cambios.get("rol", usuario.rol)
        # Solo el principal (como antes de la unidad 59): la persona pasa a tener ese perfil.
        perfiles = cambios.get("perfiles") or (
            [rol] if len(usuario.perfiles) == 1 else list(usuario.perfiles)
        )
        if "perfiles" in cambios and "rol" not in cambios and rol not in perfiles:
            rol = perfiles[0]
        try:
            validar_perfiles(rol, perfiles)
        except ValueError as error:
            raise ReglaNegocio(str(error)) from error
        cambios["rol"], cambios["perfiles"] = rol, perfiles
    for campo, valor in cambios.items():
        setattr(usuario, campo, valor)
    if usuario.rol != Rol.ALIADA:
        usuario.clinica_aliada_id = None
    if cambios.get("activo") is False or de_perfil:
        # Los permisos se fijan al iniciar sesion: cualquier cambio obliga a volver a entrar.
        sesiones.cerrar_todas(db, usuario.id)
    db.flush()
    _con_su_aliada(db, usuario)
    return usuario


def authenticate(db: Session, identificador: str, password: str) -> Usuario | None:
    usuario = get_by_identificador(db, identificador)
    if usuario is None or not verify_password(password, usuario.hashed_password):
        return None
    if not usuario.activo:
        return None
    acotar_publico(db, autenticado=usuario.id)
    return usuario


# --- Enlaces de un solo uso (Seccion 11 / Seccion 14) -------------------------------------------


def emitir_enlace(
    db: Session, usuario: Usuario, proposito: Proposito, canal: Canal | None = None
) -> str:
    acotar_publico(db, usuario=usuario.id)
    # Un enlace nuevo invalida los anteriores del mismo proposito.
    db.execute(
        update(TokenUsoUnico)
        .where(
            TokenUsoUnico.usuario_id == usuario.id,
            TokenUsoUnico.proposito == proposito,
            TokenUsoUnico.usado_en.is_(None),
        )
        .values(usado_en=ahora())
    )
    vigencia = (
        timedelta(minutes=settings.TOKEN_RECUPERACION_MINUTOS)
        if proposito == "recuperacion"
        else timedelta(hours=settings.TOKEN_ACTIVACION_HORAS)
    )
    token = generar_token_opaco()
    db.add(
        TokenUsoUnico(
            usuario_id=usuario.id,
            proposito=proposito,
            token_hash=hash_token(token),
            expira_en=ahora() + vigencia,
        )
    )
    db.flush()
    _enviar_enlace(db, usuario, proposito, token, canal)
    return token


def _enviar_enlace(
    db: Session, usuario: Usuario, proposito: Proposito, token: str, canal: Canal | None
) -> None:
    ruta = "restablecer" if proposito == "recuperacion" else "activar"
    enlace = f"{settings.FRONTEND_URL}/{ruta}?token={token}"
    # Sin canal elegido, el correo si la cuenta lo tiene; si no, WhatsApp.
    canal = canal or ("correo" if usuario.email else "whatsapp")
    if canal == "correo" and usuario.email:
        asunto = (
            "Restablece tu contrasena de TIMU"
            if proposito == "recuperacion"
            else "Activa tu cuenta de TIMU"
        )
        accion = (
            "definir una contrasena nueva" if proposito == "recuperacion" else "activar tu cuenta"
        )
        cuerpo = (
            f"Hola {usuario.nombre},\n\nUsa este enlace para {accion}:\n{enlace}\n\n"
            "Si no lo solicitaste, ignora este mensaje."
        )
        comunicaciones.encolar_correo(db, email=usuario.email, asunto=asunto, cuerpo=cuerpo)
    elif canal == "whatsapp" and usuario.telefono:
        plantilla = PLANTILLA_RECUPERAR if proposito == "recuperacion" else PLANTILLA_ACTIVAR
        try:
            comunicaciones.encolar_plantilla(
                db,
                telefono=usuario.telefono,
                plantilla=plantilla,
                variables=[usuario.nombre, enlace],
            )
        except ReglaNegocio:
            logger.error("No se pudo enviar el enlace de %s: plantilla %s", proposito, plantilla)


def solicitar_recuperacion(db: Session, identificador: str, canal: Canal | None = None) -> None:
    """Siempre responde igual, exista o no la cuenta: no revela quien esta registrado. Con canal
    (unidad 8d-3), el enlace sale solo por ese, si la cuenta lo tiene; si ese canal no sale hoy,
    se dice antes de buscar la cuenta, igual para todos."""
    if canal == "correo" and not correo.configurado():
        raise ReglaNegocio(SIN_RECUPERAR_CORREO)
    if canal == "whatsapp" and comunicaciones.por_que_no_sale(db, PLANTILLA_RECUPERAR):
        raise ReglaNegocio(SIN_RECUPERAR_WHATSAPP)
    usuario = get_by_identificador(db, identificador)
    if usuario is None or not usuario.activo:
        logger.info("Recuperacion solicitada para identificador inexistente o inactivo")
        return
    if (canal == "correo" and not usuario.email) or (canal == "whatsapp" and not usuario.telefono):
        logger.info("Recuperacion pedida por un canal que la cuenta no tiene")
        return
    emitir_enlace(db, usuario, "recuperacion", canal)


def consultar_enlace(db: Session, token: str) -> EstadoEnlace:
    """Dice si un enlace de recuperacion o de activacion sirve, sin gastarlo, para que la
    pantalla no pida la contrasena dos veces y falle al final. Un enlace sustituido por uno
    mas nuevo cuenta como usado: `emitir_enlace` lo marca asi."""
    token_hash = hash_token(token)
    acotar_publico(db, token=token_hash)
    registro = db.scalar(
        select(TokenUsoUnico).where(
            TokenUsoUnico.token_hash == token_hash,
            TokenUsoUnico.proposito.in_((PropositoToken.RECUPERACION, PropositoToken.ACTIVACION)),
        )
    )
    if registro is None:
        return EstadoEnlace(estado="invalido")
    proposito: Proposito = (
        "recuperacion" if registro.proposito == PropositoToken.RECUPERACION else "activacion"
    )
    if registro.usado_en is not None:
        return EstadoEnlace(estado="usado", proposito=proposito)
    if con_zona(registro.expira_en) <= ahora():
        return EstadoEnlace(estado="vencido", proposito=proposito)
    acotar_publico(db, usuario=registro.usuario_id)
    usuario = db.get(Usuario, registro.usuario_id)
    if usuario is None or not usuario.activo:
        return EstadoEnlace(estado="invalido")
    return EstadoEnlace(
        estado="vigente",
        proposito=proposito,
        nombre=usuario.nombre.split()[0],
        expira_en=con_zona(registro.expira_en),
    )


def restablecer(db: Session, token: str, password: str) -> Usuario:
    token_hash = hash_token(token)
    acotar_publico(db, token=token_hash)
    registro = db.scalar(select(TokenUsoUnico).where(TokenUsoUnico.token_hash == token_hash))
    if registro is None or registro.usado_en is not None or con_zona(registro.expira_en) <= ahora():
        raise EnlaceInvalido("El enlace no es valido o ya expiro; solicite uno nuevo")
    # Un enlace vigente es la credencial: permite cambiar la contrasena y cerrar sus sesiones.
    acotar_publico(db, autenticado=registro.usuario_id)
    usuario = db.get(Usuario, registro.usuario_id)
    if usuario is None or not usuario.activo:
        raise EnlaceInvalido("El enlace no es valido o ya expiro; solicite uno nuevo")
    registro.usado_en = ahora()
    usuario.hashed_password = hash_password(password)
    sesiones.cerrar_todas(db, usuario.id)
    db.flush()
    return usuario


# --- Usuario de portal (Seccion 14) ------------------------------------------------------------


def crear_usuario_portal(
    db: Session,
    *,
    nombre: str,
    email: str | None,
    telefono: str | None,
    clave: str | None = None,
) -> Usuario:
    """Crea (o reutiliza) el acceso de portal de una familia y le envia el enlace de activacion.

    Sin `clave`, la inicial es inutilizable: la familia la define desde el enlace. Con `clave`
    (el registro en linea, que la pide en su formulario) la cuenta nueva queda con ella y no
    hay enlace. Una cuenta que ya existia conserva siempre su contrasena.
    """
    email = email.lower() if email else None
    condiciones = []
    if email:
        condiciones.append(Usuario.email == email)
    if telefono:
        condiciones.append(Usuario.telefono == telefono)
    if not condiciones:
        raise ReglaNegocio("La familia necesita email o telefono para tener acceso al portal")
    existentes = list(db.scalars(select(Usuario).where(or_(*condiciones))))
    if any(u.rol != Rol.FAMILIA for u in existentes):
        raise Conflicto("El email o telefono de la familia pertenece a un usuario interno")
    if len(existentes) > 1:
        raise Conflicto("El email y el telefono pertenecen a cuentas de portal distintas")
    if existentes:
        return existentes[0]
    usuario = Usuario(
        email=email,
        telefono=telefono,
        nombre=nombre,
        rol=Rol.FAMILIA,
        hashed_password=hash_password(clave) if clave else password_inutilizable(),
    )
    db.add(usuario)
    db.flush()
    if clave is None:
        emitir_enlace(db, usuario, "activacion")
    return usuario


# --- Seccion 11 Ingreso con codigo de un solo uso por WhatsApp ---------------------------------

PROPOSITO_CODIGO = "codigo_ingreso"


def _usuario_portal_por_telefono(db: Session, telefono: str) -> Usuario | None:
    try:
        normalizado = normalizar_telefono(telefono)
    except ValueError:
        return None
    acotar_publico(db, ingreso_telefono=normalizado)
    usuario = db.scalar(
        select(Usuario).where(
            Usuario.telefono == normalizado,
            Usuario.rol == Rol.FAMILIA,
            Usuario.activo.is_(True),
        )
    )
    if usuario is not None:
        acotar_publico(db, usuario=usuario.id)
    return usuario


def solicitar_codigo(db: Session, telefono: str) -> None:
    """Envia un codigo de 6 digitos. Siempre responde igual: no revela si el numero
    tiene cuenta. Un codigo nuevo invalida el anterior."""
    # Unidad 8d-3 (IB-42): sin numero conectado o sin la plantilla, el codigo no saldria. Se dice,
    # igual para todos y antes de buscar la cuenta: es un dato global, no revela a nadie.
    if comunicaciones.por_que_no_sale(db, PLANTILLA_CODIGO) is not None:
        raise ReglaNegocio(SIN_CODIGO)
    usuario = _usuario_portal_por_telefono(db, telefono)
    if usuario is None or usuario.telefono is None:
        logger.info("Codigo de ingreso pedido para un numero sin cuenta de portal")
        return
    db.execute(
        update(TokenUsoUnico)
        .where(
            TokenUsoUnico.usuario_id == usuario.id,
            TokenUsoUnico.proposito == PROPOSITO_CODIGO,
            TokenUsoUnico.usado_en.is_(None),
        )
        .values(usado_en=ahora())
    )
    codigo = f"{secrets.randbelow(10**6):06d}"
    registro = TokenUsoUnico(
        id=nuevo_id(),
        usuario_id=usuario.id,
        proposito=PROPOSITO_CODIGO,
        expira_en=ahora() + timedelta(minutes=settings.TOKEN_CODIGO_MINUTOS),
        intentos=0,
    )
    # El id del registro sala el hash: dos codigos iguales en momentos distintos no chocan.
    registro.token_hash = hash_token(f"{registro.id}:{codigo}")
    db.add(registro)
    db.flush()
    try:
        comunicaciones.encolar_plantilla(
            db,
            telefono=usuario.telefono,
            plantilla=PLANTILLA_CODIGO,
            # Solo el codigo: Meta da a la autenticacion un texto fijo (unidad 8d-3, IB-30).
            variables=[codigo],
        )
    except ReglaNegocio:
        logger.error("No se pudo enviar el codigo de ingreso: falta la plantilla codigo_ingreso")


def verificar_codigo(db: Session, telefono: str, codigo: str) -> Usuario | None:
    """Devuelve el usuario si el codigo es valido. Un fallo cuenta como intento y, al tope,
    invalida el codigo. No levanta excepcion: quien llama responde 401 y la transaccion
    se confirma, para que el intento quede contado."""
    usuario = _usuario_portal_por_telefono(db, telefono)
    if usuario is None:
        return None
    registro = db.scalar(
        select(TokenUsoUnico)
        .where(
            TokenUsoUnico.usuario_id == usuario.id,
            TokenUsoUnico.proposito == PROPOSITO_CODIGO,
            TokenUsoUnico.usado_en.is_(None),
        )
        .order_by(TokenUsoUnico.created_at.desc())
        .limit(1)
        .with_for_update()
    )
    if registro is None or con_zona(registro.expira_en) <= ahora():
        return None
    if not hmac.compare_digest(hash_token(f"{registro.id}:{codigo.strip()}"), registro.token_hash):
        registro.intentos += 1
        if registro.intentos >= settings.CODIGO_MAX_INTENTOS:
            registro.usado_en = ahora()
        db.flush()
        return None
    registro.usado_en = ahora()
    db.flush()
    acotar_publico(db, autenticado=usuario.id)
    return usuario
