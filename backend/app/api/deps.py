"""Dependencias comunes: sesion de base de datos, usuario actual, permisos y alcance.

Dos capas, y las dos hacen falta:

- `require_roles` responde a "que perfil puede llamar a este endpoint" (Seccion 11).
- `AlcanceActual` + `app.core.scope.restringir` responden a "que filas ve" (portal).

Seccion 11 Todo endpoint declara quien puede usarlo, de una de dos formas:

    @router.get("", dependencies=[Depends(require_roles(*INTERNOS))])   # o el usuario:
    async def f(usuario: Annotated[Usuario, Depends(require_roles(Rol.ADMIN))]): ...

    @router.post("/webhook", dependencies=[Depends(publico)])           # abierto a proposito

`tests/test_permisos.py` recorre todas las rutas y falla si alguna no declara ninguna:
ningun endpoint queda abierto por omision.
"""

from collections.abc import Callable, Coroutine, Iterable
from dataclasses import replace
from typing import Annotated, Any
from uuid import UUID

from fastapi import Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import ContextoDb, acotar_publico, contexto_de, fijar_contexto, get_db
from app.core.enums import PERFILES_DE_CAMPO, Rol
from app.core.errores import NoEncontrado
from app.core.scope import Alcance
from app.core.security import decode_access_token
from app.modules.auth.models import Sesion, Usuario
from app.modules.familias.models import Familia

# scope="function": el commit de get_db ocurre antes de enviar la respuesta. Con el alcance por
# defecto ("request", desde FastAPI 0.118) se confirmaba despues: el cliente recibia el exito
# antes de que existiera lo escrito (tests/test_transacciones.py).
DbSession = Annotated[AsyncSession, Depends(get_db, scope="function")]

# Perfiles del equipo de TIMU (todo menos el portal de familias y la clinica aliada). Cada uno
# hace lo suyo (Seccion 12, docs/perfiles-y-permisos.md): pocas rutas los admiten a todos.
INTERNOS = (
    Rol.ADMIN,
    Rol.GERENCIA,
    Rol.COMERCIAL,
    Rol.ATENCION_CLIENTE,
    Rol.ADMINISTRACION,
    Rol.MEDICO,
    Rol.AUXILIAR,
)
TODOS = (*INTERNOS, Rol.FAMILIA)

# El refresh token solo viaja a las rutas de sesion, no en cada peticion.
RUTA_COOKIE_RENOVACION = f"{settings.API_V1_PREFIX}/auth"

_ERROR_CREDENCIALES = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED, detail="Credenciales invalidas"
)


def establecer_cookie_sesion(response: Response, token: str, renovacion: str | None = None) -> None:
    """Deja el JWT (y el refresh token, si se emite) en cookies httpOnly.

    httpOnly: JavaScript no la puede leer, asi que una XSS no se lleva la sesion.
    Es la razon de no usar localStorage, con historia clinica de por medio.
    SameSite=lax: el navegador no la envia en peticiones cross-site, lo que cubre
    el grueso del CSRF sin necesidad de un token aparte.
    """
    comunes: dict[str, Any] = {
        "httponly": True,
        "secure": settings.COOKIE_SECURE,
        "samesite": settings.COOKIE_SAMESITE,
        "domain": settings.COOKIE_DOMAIN,
    }
    response.set_cookie(
        key=settings.COOKIE_NAME,
        value=token,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        path="/",
        **comunes,
    )
    if renovacion is not None:
        response.set_cookie(
            key=settings.COOKIE_REFRESH_NAME,
            value=renovacion,
            max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
            path=RUTA_COOKIE_RENOVACION,
            **comunes,
        )


def borrar_cookie_sesion(response: Response) -> None:
    response.delete_cookie(key=settings.COOKIE_NAME, path="/", domain=settings.COOKIE_DOMAIN)
    response.delete_cookie(
        key=settings.COOKIE_REFRESH_NAME,
        path=RUTA_COOKIE_RENOVACION,
        domain=settings.COOKIE_DOMAIN,
    )


def _uuid(valor: Any) -> UUID | None:
    try:
        return UUID(str(valor))
    except ValueError:
        return None


async def _sesion_vigente(db: AsyncSession, sid: UUID) -> bool:
    """Seccion 11 Cerrar sesion revoca el token de inmediato, aunque el JWT no haya vencido."""
    sesion = await db.get(Sesion, sid)
    return sesion is not None and sesion.revocada_en is None


async def get_current_user(request: Request, db: DbSession) -> Usuario:
    token = request.cookies.get(settings.COOKIE_NAME)
    if not token:
        raise _ERROR_CREDENCIALES
    payload = decode_access_token(token)
    if payload is None or "sub" not in payload or payload.get("tipo", "acceso") != "acceso":
        raise _ERROR_CREDENCIALES
    sid, sub = _uuid(payload.get("sid")), _uuid(payload["sub"])
    if sid is None or sub is None:
        raise _ERROR_CREDENCIALES
    # Aun como `publico`: la base solo deja leer la sesion y la cuenta del JWT, ya verificado.
    await db.run_sync(acotar_publico, sesion=sid, autenticado=sub)
    if not await _sesion_vigente(db, sid):
        raise _ERROR_CREDENCIALES
    usuario = await db.get(Usuario, sub)
    if usuario is None or not usuario.activo:
        raise _ERROR_CREDENCIALES
    request.state.sid = payload["sid"]
    await db.run_sync(
        fijar_contexto,
        ContextoDb(
            rol=usuario.rol,
            ademas=tuple(p for p in usuario.perfiles if p != usuario.rol),
            usuario_id=usuario.id,
            clinica_id=usuario.clinica_aliada_id,
            request_id=getattr(request.state, "request_id", None),
        ),
    )
    return usuario


CurrentUser = Annotated[Usuario, Depends(get_current_user)]

Guard = Callable[..., Coroutine[Any, Any, Usuario]]


def require_roles(*roles: Rol) -> Guard:
    """Guard por perfil. Uso: dependencies=[Depends(require_roles(Rol.ADMIN))]

    Responde a "quien puede llamar", no a "que filas ve": para eso esta
    app.core.scope.restringir, y las dos capas son necesarias. Marca la funcion para
    la prueba de la matriz de permisos.
    """

    async def _guard(usuario: CurrentUser) -> Usuario:
        # 12-09: basta uno de los perfiles de la persona.
        if not usuario.tiene(*roles):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Permisos insuficientes")
        return usuario

    _guard.roles = frozenset(roles)  # type: ignore[attr-defined]
    return _guard


# Alias corto, usado por los modulos de la fase 1.
requiere = require_roles


def solo_lo_suyo(usuario: Usuario, admitidos: Iterable[Rol]) -> bool:
    """Seccion 12 Quien sale a campo (el medico y el auxiliar) solo ve y mueve lo suyo, salvo
    que lleve otro perfil que la ruta admite y que no sale a campo: con Administracion, que lleva
    la agenda, ve todo (12-09, decidido con el usuario el 2026-12-08). `admitidos` son los
    perfiles que admite la ruta, los de su `requiere`."""
    otros = set(admitidos) - set(PERFILES_DE_CAMPO)
    return usuario.tiene(*PERFILES_DE_CAMPO) and not usuario.tiene(*otros)


async def publico() -> None:
    """Marca explicita de endpoint abierto (webhooks, login, registro en linea)."""


Admin = Annotated[Usuario, Depends(require_roles(Rol.ADMIN))]


async def get_alcance(usuario: CurrentUser, db: DbSession) -> Alcance:
    """Resuelve que puede ver el sujeto de la peticion.

    Para el personal interno basta el rol. Para el portal hay que averiguar de que
    familia se trata, y si el usuario tiene rol familia pero ninguna familia activa lo
    reclama, no ve nada: se resuelve a familia_id None y `restringir` lo rechaza.
    """
    familia_id: UUID | None = None
    if usuario.rol == Rol.FAMILIA:
        familia_id = await db.scalar(
            select(Familia.id).where(
                Familia.usuario_portal_id == usuario.id, Familia.dada_de_baja_en.is_(None)
            )
        )
        contexto = await db.run_sync(contexto_de)
        if contexto is not None and familia_id is not None:
            await db.run_sync(fijar_contexto, replace(contexto, familia_id=familia_id))
    return Alcance(usuario_id=usuario.id, rol=usuario.rol, familia_id=familia_id)


AlcanceActual = Annotated[Alcance, Depends(get_alcance)]


async def _familia_actual(
    db: DbSession,
    _: Annotated[Usuario, Depends(require_roles(Rol.FAMILIA))],
    alcance: AlcanceActual,
) -> Any:
    """Seccion 14 Familia del usuario de portal. Todo endpoint del portal parte de aqui, asi
    que una familia nunca puede pedir datos de otra."""

    familia = await db.get(Familia, alcance.familia_id) if alcance.familia_id else None
    if familia is None:
        raise NoEncontrado("La cuenta no esta vinculada a una familia activa")
    return familia


FamiliaActual = Annotated[Any, Depends(_familia_actual)]
