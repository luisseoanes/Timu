"""6.2 / 6.4 Cartera: contratos, cuotas, pagos, cobro recurrente y eventos de la pasarela."""

from decimal import Decimal
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select

from app.api.deps import DbSession, requiere
from app.core.enums import Rol
from app.core.errores import NoEncontrado
from app.modules.auth.models import Usuario
from app.modules.cartera import contratos, pasarela, service
from app.modules.cartera.models import EventoPasarela, MedioPagoRecurrente, Pago
from app.modules.cartera.schemas import (
    Cancelacion,
    ContratoCreate,
    ContratoListado,
    ContratoRead,
    EstadoCuenta,
    EventoPasarelaRead,
    MedioPagoCreate,
    MedioPagoRead,
    PagoManual,
    PagoRead,
    RecuentosCartera,
    RecuentosEventosPasarela,
)
from app.modules.familias import service as familias
from app.modules.planes import service as planes
from app.schemas.common import Page, ParamsListado, paginar

router = APIRouter(prefix="/cartera", tags=["cartera"])
# El cambio de plan opera sobre el contrato (contratos.py); conserva su ruta y su etiqueta
# bajo /planes, donde lo busca el panel.
planes_router = APIRouter(prefix="/planes", tags=["planes"])

# Perfiles de cada ruta (Seccion 12, docs/perfiles-y-permisos.md).
# Unidad 59: el cobro, los pagos y la cancelacion los lleva Administracion (respuesta 51;
# documento 03, I.1.4 y I.1.10); Atencion al Afiliado lee el contrato para informar a la familia.
ADMINISTRACION = Depends(requiere(Rol.ADMINISTRACION))
Administracion = Annotated[Usuario, Depends(requiere(Rol.ADMINISTRACION))]
COMERCIAL = Depends(requiere(Rol.COMERCIAL))
LECTURA = Depends(requiere(Rol.COMERCIAL, Rol.ATENCION_CLIENTE, Rol.ADMINISTRACION))
ADMIN = Depends(requiere(Rol.ADMIN))
Cartera = Annotated[Usuario, Depends(requiere(Rol.ADMIN, Rol.COMERCIAL))]


@router.post(
    "/contratos",
    response_model=ContratoRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[COMERCIAL],
)
async def crear_contrato(db: DbSession, data: ContratoCreate) -> Any:
    """6.2 Contrato directo (afiliacion asistida). La afiliacion completa, con pago y
    contrato en PDF, esta en /afiliaciones."""
    familia = await db.run_sync(familias.obtener, data.familia_id)
    contrato, _ = await db.run_sync(
        lambda s: service.crear_contrato(
            s,
            familia,
            {p.mascota_id: p.plan_id for p in data.peludos},
            periodicidad=data.periodicidad,
            fecha_inicio=data.fecha_inicio,
        )
    )
    return contrato


@router.get("/contratos", response_model=Page[ContratoListado], dependencies=[LECTURA])
async def listar_contratos(
    db: DbSession,
    estado: str | None = None,
    ciudad: str | None = None,
    q: str | None = None,
    solo_mora: bool = False,
    por_renovar: bool = False,
    orden: Literal["saldo", "titular"] | None = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> Page[ContratoListado]:
    """Cartera para gestionar: los contratos mas atrasados primero, o los que estan por renovar
    (los que vencen antes primero); `orden` pone primero el mayor saldo vencido o va por nombre."""
    filas, total = await db.run_sync(
        lambda s: service.listar_contratos(
            s,
            estado=estado,
            ciudad=ciudad,
            q=q,
            solo_mora=solo_mora,
            por_renovar=por_renovar,
            orden=orden,
            limit=limit,
            offset=offset,
        )
    )
    return Page(
        items=[ContratoListado(**f) for f in filas], total=total, limit=limit, offset=offset
    )


@router.get("/contratos/recuentos", response_model=RecuentosCartera, dependencies=[LECTURA])
async def recuentos(
    db: DbSession, estado: str | None = None, ciudad: str | None = None, q: str | None = None
) -> dict[str, int]:
    """Cuantos contratos hay en cada vista de la bandeja (en mora, por renovar y todos)."""
    return await db.run_sync(
        lambda s: service.recuentos_cartera(s, estado=estado, ciudad=ciudad, q=q)
    )


@router.get("/contratos/{contrato_id}", response_model=ContratoRead, dependencies=[LECTURA])
async def obtener_contrato(db: DbSession, contrato_id: UUID) -> Any:
    return await db.run_sync(service.obtener_contrato, contrato_id)


@router.get("/contratos/{contrato_id}/documento", dependencies=[LECTURA])
async def documento(db: DbSession, contrato_id: UUID) -> dict[str, str]:
    """6.12 Enlace firmado y de vida corta al PDF del contrato."""
    return await db.run_sync(
        service.url_documento, await db.run_sync(service.obtener_contrato, contrato_id)
    )


@router.post(
    "/contratos/{contrato_id}/renovar", response_model=ContratoRead, dependencies=[COMERCIAL]
)
async def renovar(db: DbSession, contrato_id: UUID) -> Any:
    """6.4 Extiende un ano la vigencia del contrato."""
    return await db.run_sync(
        service.renovar, await db.run_sync(service.obtener_contrato, contrato_id)
    )


@router.post(
    "/contratos/{contrato_id}/cancelar", response_model=ContratoRead, dependencies=[ADMINISTRACION]
)
async def cancelar(db: DbSession, contrato_id: UUID, data: Cancelacion) -> Any:
    return await db.run_sync(
        service.cancelar, await db.run_sync(service.obtener_contrato, contrato_id), data.motivo
    )


@router.get(
    "/familias/{familia_id}/estado-cuenta",
    response_model=EstadoCuenta,
    # Comercial lo lee para renovar (6.4): saber si la familia debe antes de ofrecer condiciones.
    dependencies=[LECTURA],
)
async def estado_cuenta(db: DbSession, familia_id: UUID) -> Any:
    """6.2 Cuotas, pagos, saldo y proximo cobro."""
    await db.run_sync(familias.obtener, familia_id)
    return await db.run_sync(service.estado_cuenta, familia_id)


@router.post("/pagos", response_model=PagoRead, status_code=status.HTTP_201_CREATED)
async def registrar_pago(db: DbSession, data: PagoManual, usuario: Administracion) -> Any:
    """6.2 Pago recibido fuera de la pasarela. Se aplica a la cuota indicada o a la
    mas antigua, y actualiza el estado de la familia (reactiva si estaba congelada)."""
    await db.run_sync(familias.obtener, data.familia_id)
    return await db.run_sync(
        service.registrar_pago_manual,
        familia_id=data.familia_id,
        valor=data.valor,
        medio=data.medio,
        referencia=data.referencia,
        fecha_pago=data.fecha_pago,
        cuota_id=data.cuota_id,
        notas=data.notas,
        usuario_id=usuario.id,
    )


class Devolucion(BaseModel):
    nota: str = Field(min_length=1, max_length=300, pattern=r"\S")


@router.get(
    "/familias/{familia_id}/pagos-por-devolver",
    response_model=list[PagoRead],
    dependencies=[ADMINISTRACION],
)
async def pagos_por_devolver(db: DbSession, familia_id: UUID) -> Any:
    """Unidad 66: lo que pago la familia y no quedo en un contrato (una afiliacion rechazada)."""
    return await db.run_sync(service.pagos_por_devolver, familia_id)


@router.post("/pagos/{pago_id}/devolucion", response_model=PagoRead)
async def registrar_devolucion(
    db: DbSession, pago_id: UUID, data: Devolucion, usuario: Administracion
) -> Any:
    """Unidad 66: quien devolvio el pago de una afiliacion rechazada lo registra."""
    pago = await db.get(Pago, pago_id)
    if pago is None:
        raise NoEncontrado("Pago no encontrado")
    return await db.run_sync(service.registrar_devolucion, pago, data.nota, usuario.id)


@router.post(
    "/medios-pago",
    response_model=MedioPagoRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[ADMINISTRACION],
)
async def registrar_medio(db: DbSession, data: MedioPagoCreate) -> Any:
    """6.2 Autorizacion de cobro recurrente con tarjeta tokenizada."""
    familia = await db.run_sync(familias.obtener, data.familia_id)
    return await db.run_sync(
        pasarela.registrar_medio,
        familia,
        token_tarjeta=data.token_tarjeta,
        email=data.email,
        marca=data.marca,
        ultimos4=data.ultimos4,
    )


@router.delete(
    "/medios-pago/{medio_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[ADMINISTRACION]
)
async def revocar_medio(db: DbSession, medio_id: UUID) -> None:
    medio = await db.get(MedioPagoRecurrente, medio_id)
    if medio is None:
        raise NoEncontrado("Medio de pago no encontrado")
    medio.activo = False


@router.get(
    "/eventos-pasarela", response_model=Page[EventoPasarelaRead], dependencies=[ADMINISTRACION]
)
async def eventos(
    db: DbSession, params: ParamsListado, estado: str | None = None
) -> Page[EventoPasarelaRead]:
    stmt = select(EventoPasarela)
    if estado:
        stmt = stmt.where(EventoPasarela.estado == estado)
    return await paginar(
        db,
        stmt,
        params,
        EventoPasarelaRead,
        campos_orden={"created_at": EventoPasarela.created_at},
        orden_por_defecto="-created_at",
        desempate=EventoPasarela.id,
    )


@router.get(
    "/eventos-pasarela/recuentos",
    response_model=RecuentosEventosPasarela,
    dependencies=[ADMINISTRACION],
)
async def recuentos_eventos(db: DbSession) -> RecuentosEventosPasarela:
    """Cuantos eventos hay en cada vista de la bandeja: con error, procesados y todos."""
    filas = await db.execute(
        select(EventoPasarela.estado, func.count()).group_by(EventoPasarela.estado)
    )
    por_estado: dict[str, int] = dict(filas.tuples().all())
    return RecuentosEventosPasarela(
        error=por_estado.get("error", 0),
        procesado=por_estado.get("procesado", 0),
        todos=sum(por_estado.values()),
    )


@router.post(
    "/eventos-pasarela/{evento_id}/reprocesar",
    response_model=EventoPasarelaRead,
    dependencies=[ADMINISTRACION],
)
async def reprocesar(db: DbSession, evento_id: UUID) -> Any:
    """6.2 Vuelve a procesar un evento (p. ej. si fallo por datos incompletos)."""
    await db.run_sync(pasarela.procesar_evento, evento_id, forzar=True)
    return await db.get(EventoPasarela, evento_id)


@router.post(
    "/transacciones/{transaccion_id}/recuperar",
    response_model=EventoPasarelaRead,
    dependencies=[ADMINISTRACION],
)
async def recuperar(db: DbSession, transaccion_id: str) -> Any:
    """6.2 Evento perdido: consulta la transaccion en la pasarela y la concilia."""
    return await db.run_sync(pasarela.recuperar_transaccion, transaccion_id)


# --- 6.3 Cambio de plan (contratos.py) --------------------------------------------------


class CambioPlanIn(BaseModel):
    mascota_id: UUID
    plan_id: UUID


class CambioPlanRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    contrato_id: UUID
    mascota_id: UUID | None
    tipo: str
    plan_anterior_id: UUID | None
    plan_nuevo_id: UUID | None
    valor_anterior: Decimal
    valor_nuevo: Decimal
    ajuste: Decimal
    modo: str | None
    regla_codigo: str | None
    fecha_efectiva: Any
    aplicado: bool


@planes_router.post("/contratos/{contrato_id}/cambio", response_model=CambioPlanRead)
async def cambiar_plan(
    db: DbSession, usuario: Administracion, contrato_id: UUID, data: CambioPlanIn
) -> Any:
    """6.3 Un peludo cambia de plan, con el cobro que defina la regla `plan.cambio`."""
    contrato = await db.run_sync(service.obtener_contrato, contrato_id)
    plan = await db.run_sync(planes.obtener, data.plan_id)
    return await db.run_sync(contratos.cambiar_plan, contrato, data.mascota_id, plan, usuario.id)
