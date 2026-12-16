"""6.18 / 6.19 Plantillas, envios, traza de mensajes y bajas."""

from datetime import date, datetime, time, timedelta
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import or_, select

from app.api.deps import DbSession, publico, requiere
from app.core.config import settings
from app.core.enums import LineaWhatsApp, Rol
from app.core.plantillas import PLANTILLAS_DE_PANTALLAS_PUBLICAS
from app.core.tiempo import ZONA_NEGOCIO
from app.integrations import correo
from app.integrations.whatsapp import linea_de_avisos, lineas_conectadas
from app.modules.comunicaciones import service
from app.modules.comunicaciones.models import BajaComunicaciones, Mensaje, PlantillaWhatsApp
from app.modules.comunicaciones.schemas import (
    BajaCreate,
    BajaRead,
    CanalesPublicos,
    ConexionCorreo,
    ConexionWhatsApp,
    EnvioPlantilla,
    EnvioTexto,
    LineaConexion,
    MensajeRead,
    PlantillaCreate,
    PlantillaEstado,
    PlantillaRead,
)
from app.schemas.common import Page, ParamsListado, paginar

router = APIRouter(prefix="/comunicaciones", tags=["comunicaciones"])

# Perfiles de cada ruta (Seccion 12, docs/perfiles-y-permisos.md).
ADMIN = Depends(requiere(Rol.ADMIN))
ATENCION = Depends(requiere(Rol.ATENCION_CLIENTE))
ADMIN_Y_MENSAJERIA = Depends(
    requiere(Rol.ADMIN, Rol.COMERCIAL, Rol.ATENCION_CLIENTE, Rol.ADMINISTRACION)
)
COMERCIAL_Y_ATENCION = Depends(requiere(Rol.COMERCIAL, Rol.ATENCION_CLIENTE))
# Unidad 59: Administracion cobra por WhatsApp las cuotas y las deudas de servicios (documento
# 03, I.1.9 y I.1.10): manda mensajes y ve las bajas; darlas y quitarlas no es suyo.
MENSAJERIA = Depends(requiere(Rol.COMERCIAL, Rol.ATENCION_CLIENTE, Rol.ADMINISTRACION))


@router.get("/plantillas", response_model=list[PlantillaRead], dependencies=[ADMIN_Y_MENSAJERIA])
async def listar_plantillas(db: DbSession, nombre: str | None = None) -> list[PlantillaWhatsApp]:
    stmt = select(PlantillaWhatsApp).order_by(
        PlantillaWhatsApp.nombre, PlantillaWhatsApp.version.desc()
    )
    if nombre:
        stmt = stmt.where(PlantillaWhatsApp.nombre == nombre)
    return list(await db.scalars(stmt))


@router.post(
    "/plantillas",
    response_model=PlantillaRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[ADMIN],
)
async def crear_plantilla(db: DbSession, data: PlantillaCreate) -> PlantillaWhatsApp:
    """Crea una version nueva en borrador. El texto de una version no se edita: Meta la aprobo
    tal cual, asi que un cambio es otra version que vuelve a revision."""
    return await db.run_sync(service.crear_version_plantilla, data.model_dump())


@router.patch(
    "/plantillas/{plantilla_id}/estado", response_model=PlantillaRead, dependencies=[ADMIN]
)
async def cambiar_estado_plantilla(
    db: DbSession, plantilla_id: UUID, data: PlantillaEstado
) -> PlantillaWhatsApp:
    return await db.run_sync(
        service.cambiar_estado_a_mano, plantilla_id, data.estado_aprobacion, data.activa
    )


@router.post("/plantillas/{plantilla_id}/meta", response_model=PlantillaRead, dependencies=[ADMIN])
async def enviar_plantilla_a_meta(db: DbSession, plantilla_id: UUID) -> PlantillaWhatsApp:
    """Unidad 63: la manda a revision en Meta por 360dialog."""
    return await db.run_sync(service.enviar_a_meta, plantilla_id)


@router.post("/plantillas/sincronizar", dependencies=[ADMIN])
async def sincronizar_plantillas(db: DbSession) -> dict[str, int]:
    """Trae de Meta el estado de cada plantilla (tambien lo hace el beat cada hora)."""
    return {"actualizadas": await db.run_sync(service.sincronizar_plantillas)}


@router.get("/canales", response_model=CanalesPublicos, dependencies=[Depends(publico)])
async def canales(db: DbSession) -> CanalesPublicos:
    """Unidad 8d-3: si sale el correo y cada plantilla que prometen las pantallas sin sesion. Es un
    dato global: no dice nada de ninguna cuenta, y no da el porque (numero o plantilla)."""
    salen = {
        nombre: await db.run_sync(service.por_que_no_sale, nombre) is None
        for nombre in PLANTILLAS_DE_PANTALLAS_PUBLICAS
    }
    return CanalesPublicos(correo=correo.configurado(), **salen)


@router.get(
    "/correo",
    response_model=ConexionCorreo,
    dependencies=[Depends(requiere(Rol.ADMIN, Rol.GERENCIA))],
)
async def conexion_correo() -> ConexionCorreo:
    """Unidad 8d-3: si hay servidor de correo. Lo lee el Inicio del administrador; sin servidor no
    sale ningun correo (IP-11). Las pantallas que solo necesitan si o no leen `/canales`."""
    return ConexionCorreo(configurado=correo.configurado())


@router.get("/whatsapp", response_model=ConexionWhatsApp, dependencies=[ADMIN_Y_MENSAJERIA])
async def conexion_whatsapp(db: DbSession) -> ConexionWhatsApp:
    """Si hay conexion con 360dialog (con ella, la aprobacion de las plantillas la trae Meta) y si
    se acabo su saldo: a cero no sale ningun mensaje, tampoco los avisos de la operacion."""
    conectadas = lineas_conectadas()
    lineas = []
    for linea in LineaWhatsApp:
        desde, sin_enviar = await db.run_sync(service.sin_saldo, linea)
        lineas.append(
            LineaConexion(
                linea=linea,
                conectado=linea in conectadas,
                sin_saldo_desde=desde,
                sin_enviar=sin_enviar,
            )
        )
    return ConexionWhatsApp(
        conectado=bool(conectadas),
        pruebas=settings.WHATSAPP_PRUEBAS,
        linea_de_avisos=linea_de_avisos(),
        lineas=lineas,
    )


@router.get("/mensajes", response_model=Page[MensajeRead], dependencies=[MENSAJERIA])
async def listar_mensajes(
    db: DbSession,
    params: ParamsListado,
    familia_id: UUID | None = None,
    estado: str | None = None,
    canal: str | None = None,
    campana_id: UUID | None = None,
    q: Annotated[str | None, Query(min_length=3, max_length=120)] = None,
    destino: str | None = None,
    direccion: Literal["entrante", "saliente"] | None = None,
    desde: date | None = None,
    hasta: date | None = None,
) -> Page[MensajeRead]:
    """`q` busca en el texto del mensaje y en el numero (tres letras o mas, por los indices de
    trigramas); `destino` es la conversacion con un numero; `desde` y `hasta`, dias de Colombia."""
    stmt = select(Mensaje)
    if q:
        patron = f"%{q.strip()}%"
        digitos = "".join(c for c in q if c.isdigit())
        numero = [Mensaje.destino.ilike(f"%{digitos}%")] if len(digitos) >= 3 else []
        stmt = stmt.where(or_(Mensaje.contenido.ilike(patron), *numero))
    if destino:
        stmt = stmt.where(Mensaje.destino == destino)
    if direccion:
        stmt = stmt.where(Mensaje.direccion == direccion)
    if desde:
        stmt = stmt.where(Mensaje.created_at >= datetime.combine(desde, time.min, ZONA_NEGOCIO))
    if hasta:
        stmt = stmt.where(
            Mensaje.created_at < datetime.combine(hasta + timedelta(days=1), time.min, ZONA_NEGOCIO)
        )
    if familia_id:
        stmt = stmt.where(Mensaje.familia_id == familia_id)
    if estado:
        stmt = stmt.where(Mensaje.estado == estado)
    if canal:
        stmt = stmt.where(Mensaje.canal == canal)
    if campana_id:
        stmt = stmt.where(Mensaje.campana_id == campana_id)
    return await paginar(
        db,
        stmt,
        params,
        MensajeRead,
        campos_orden={"created_at": Mensaje.created_at, "estado": Mensaje.estado},
        orden_por_defecto="-created_at",
        desempate=Mensaje.id,
    )


@router.post(
    "/mensajes/plantilla",
    response_model=MensajeRead,
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[MENSAJERIA],
)
async def enviar_plantilla(db: DbSession, data: EnvioPlantilla) -> Mensaje:
    return await db.run_sync(
        service.encolar_plantilla,
        telefono=data.telefono,
        plantilla=data.plantilla,
        variables=data.variables,
        familia_id=data.familia_id,
    )


@router.post(
    "/mensajes/texto",
    response_model=MensajeRead,
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[MENSAJERIA],
)
async def enviar_texto(db: DbSession, data: EnvioTexto) -> Mensaje:
    """Texto libre: solo dentro de las 24 horas desde el ultimo mensaje de la persona."""
    return await db.run_sync(
        service.encolar_texto, telefono=data.telefono, texto=data.texto, familia_id=data.familia_id
    )


@router.get("/bajas", response_model=list[BajaRead], dependencies=[MENSAJERIA])
async def listar_bajas(db: DbSession) -> list[BajaComunicaciones]:
    return list(
        await db.scalars(
            select(BajaComunicaciones)
            .where(BajaComunicaciones.reactivada_en.is_(None))
            .order_by(BajaComunicaciones.created_at.desc())
        )
    )


@router.post(
    "/bajas",
    response_model=BajaRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[COMERCIAL_Y_ATENCION],
)
async def registrar_baja(db: DbSession, data: BajaCreate) -> BajaComunicaciones:
    destino = data.telefono or str(data.email)
    canal = "whatsapp" if data.telefono else "email"
    return await db.run_sync(service.registrar_baja, destino, canal=canal, motivo=data.motivo)


@router.delete(
    "/bajas/{destino}",
    status_code=status.HTTP_204_NO_CONTENT,
    # Volver a escribirle a quien pidio no recibir mensajes lo pide la familia: lo registra
    # atencion al cliente; comercial da de baja pero no reactiva (docs/perfiles-y-permisos.md).
    dependencies=[ATENCION],
)
async def quitar_baja(db: DbSession, destino: Annotated[str, "Telefono E.164 o email"]) -> None:
    """Solo administracion: reactivar envios masivos exige que la persona lo haya pedido."""
    await db.run_sync(service.quitar_baja, destino)
