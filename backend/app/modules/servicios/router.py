"""6.5 / 6.6 / 6.10 Programacion de servicios, pendientes y estados."""

from collections.abc import Iterable
from datetime import date, datetime, time, timedelta
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)
from sqlalchemy import or_, select

from app.api.deps import DbSession, requiere, solo_lo_suyo
from app.core.enums import (
    MODALIDADES_DEL_AUXILIAR,
    PERFILES_DE_CAMPO,
    EstadoServicio,
    MedioAutorizacion,
    Rol,
    TipoServicio,
)
from app.core.errores import NoEncontrado, Prohibido, ReglaNegocio
from app.core.tiempo import ZONA_NEGOCIO, hoy
from app.modules.auth.models import Usuario
from app.modules.catalogos import service as catalogos
from app.modules.familias import service as familias
from app.modules.servicios import service
from app.modules.servicios.models import (
    BloqueoAgenda,
    EstadoPendiente,
    Franja,
    Pendiente,
    Servicio,
    ServicioPaso,
)
from app.schemas.common import Page, ParamsListado, paginar

router = APIRouter(prefix="/servicios", tags=["servicios"])
agenda_router = APIRouter(prefix="/agenda", tags=["servicios"])
pendientes_router = APIRouter(prefix="/pendientes", tags=["servicios"])

# Perfiles de cada ruta (Seccion 12, docs/perfiles-y-permisos.md). Quien sale a campo, el medico
# y el auxiliar veterinario (unidad 59), solo ve y mueve lo suyo (`_de_quien_sale`).
_ATENCION_ADMINISTRACION_Y_CAMPO = (Rol.ATENCION_CLIENTE, Rol.ADMINISTRACION, *PERFILES_DE_CAMPO)
ATENCION_ADMINISTRACION_Y_CAMPO = Depends(requiere(*_ATENCION_ADMINISTRACION_Y_CAMPO))
AtencionAdministracionYCampo = Annotated[Usuario, ATENCION_ADMINISTRACION_Y_CAMPO]
ATENCION_Y_ADMINISTRACION = Depends(requiere(Rol.ATENCION_CLIENTE, Rol.ADMINISTRACION))
AtencionYAdministracion = Annotated[Usuario, ATENCION_Y_ADMINISTRACION]
Atencion = Annotated[Usuario, Depends(requiere(Rol.ATENCION_CLIENTE))]
MEDICO = Depends(requiere(Rol.MEDICO))
Medico = Annotated[Usuario, Depends(requiere(Rol.MEDICO))]
Campo = Annotated[Usuario, Depends(requiere(*PERFILES_DE_CAMPO))]
ADMINISTRACION = Depends(requiere(Rol.ADMINISTRACION))


# Por donde dio la familia su respuesta, cuando la registra el equipo (los del pendiente).
MedioDelEquipo = Literal["whatsapp", "llamada", "presencial", "correo"]


def _en_una_linea(texto: str) -> str | None:
    """Meta rechaza una variable de plantilla con saltos de linea o espacios seguidos. Vacia, no
    hay indicaciones."""
    return " ".join(texto.split()) or None


# Lo que la familia debe saber de su cita (unidad 9b): lo lee en el portal.
Indicaciones = Annotated[str, StringConstraints(max_length=300), AfterValidator(_en_una_linea)]


class AutorizacionAlAgendar(BaseModel):
    medio: MedioDelEquipo


class ServicioCreate(BaseModel):
    familia_id: UUID
    mascota_id: UUID | None = None
    tipo_codigo: str
    inicio: datetime = Field(description="Con zona horaria; sin ella se asume hora de Colombia")
    observaciones: str | None = None
    indicaciones: Indicaciones | None = None
    pendiente_id: UUID | None = None
    # 6.5-11 La familia ya lo autorizo, y por donde (unidad 7): si su tipo la pide, se registra.
    autorizacion_familia: AutorizacionAlAgendar | None = None


class SolicitudCreate(BaseModel):
    """6.5-03 Lo que la familia pide sin fecha, por el canal por el que llego (unidad 8a)."""

    familia_id: UUID
    mascota_id: UUID
    tipo_codigo: str
    canal: MedioDelEquipo
    observaciones: str | None = None
    fecha: date | None = Field(
        default=None, description="El dia para el que se pidio, si ese dia no se podia agendar"
    )


class ServicioRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    familia_id: UUID
    mascota_id: UUID | None
    tipo_codigo: str
    tipo: str
    estado: str
    ciudad: str
    programado_para: datetime | None
    termina_en: datetime | None
    requiere_autorizacion: bool
    autorizado: bool
    autorizado_en: datetime | None
    pide_autorizacion_familia: bool
    familia_autorizo_en: datetime | None
    familia_autorizo_medio: str | None
    profesional_id: UUID | None
    pendiente_origen_id: UUID | None
    observaciones: str | None
    indicaciones: str | None = Field(default=None, description="Lo que la familia lee de su cita")
    motivo_estado: str | None
    # 6.5-13 La familia la confirmo (unidad 9b): vacios si aun no.
    confirmado_en: datetime | None = None
    confirmado_medio: str | None = None
    # 6.5-03 La solicitud (unidad 8a): vacios si se agendo con su fecha de una vez.
    canal: str | None = None
    solicitado_por_id: UUID | None = None
    motivos_solicitud: list[str] | None = Field(
        default=None, description="Por que no era elegible el dia que se pidio"
    )
    created_at: datetime


class FamiliaDeServicio(BaseModel):
    id: UUID
    titular_nombre: str


class MascotaDeServicio(BaseModel):
    id: UUID
    nombre: str
    especie: str


class ServicioListado(ServicioRead):
    """Fila del listado: el servicio con a quien se atiende (R2-PAN-05)."""

    familia: FamiliaDeServicio
    mascota: MascotaDeServicio | None


class CupoBeneficioRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    beneficio_codigo: str
    nombre: str
    cupo: int | None = Field(description="Vacio: sin limite")
    usados: int
    periodo: str = Field(description="mensual o anual, en curso")
    empieza: date | None = Field(
        default=None, description="El primer dia que lo cubre, mientras esta en carencia"
    )
    mascota_id: UUID | None = Field(description="El peludo: cada uno tiene su plan y su cupo")


class ResumenServiciosRead(BaseModel):
    """6.1 Servicios de la familia en un rango: lo utilizado y lo pendiente, por separado."""

    model_config = ConfigDict(from_attributes=True)

    desde: date
    hasta: date
    utilizados: list[ServicioRead]
    pendientes: list[ServicioRead]
    cancelados: list[ServicioRead]
    pendientes_atencion: list["PendienteRead"]
    cupos: list[CupoBeneficioRead]


# El motivo de un cambio de estado (unidad 8b-2, decidido con el usuario el 2026-12-15): de 3 a 255
# caracteres sin los espacios de los extremos, como la pista del panel. Cabe en `motivo_estado`.
Motivo = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=255)]


class Transicion(BaseModel):
    estado: EstadoServicio
    motivo: Motivo | None = None
    # Al cancelar desde el panel, la casilla «Avisar a la familia por WhatsApp» (unidad 8b-2).
    avisar_familia: bool = False

    @model_validator(mode="after")
    def _avisar_solo_al_cancelar(self) -> "Transicion":
        if self.avisar_familia and self.estado != EstadoServicio.CANCELADO:
            raise ValueError("Solo se avisa a la familia al cancelar")
        return self


class AvisoAlCancelarRead(BaseModel):
    """Si al cancelar se puede avisar a la familia: `aplica` con fecha y sin atender, `puede` si
    sale hoy, y `por_que` si aplica y no sale (unidad 8b-2, problema de diseno 16)."""

    aplica: bool
    puede: bool
    por_que: Literal["sin_numero", "sin_plantilla"] | None
    # Las reglas de Administracion que le escriben a la familia al cancelar (IP-32).
    reglas: list[str] = []


class Reprogramacion(BaseModel):
    inicio: datetime
    motivo: Motivo
    aunque_sin_cupo: bool = Field(
        default=False,
        description="A un mes o un ano sin cupo del plan: el equipo la mueve sabiendolo",
    )


class AvisoAlReprogramarRead(BaseModel):
    """Lo que el equipo lee antes de mover una cita: si su plan la cubre en esa fecha y que cupo
    gasta. Sin cupo se puede mover con `aunque_sin_cupo`; sin cobertura, no."""

    puede: bool
    sin_cupo: bool
    aviso: str | None
    desde: date | None = Field(description="El primer dia en que si se podria, si hay uno")


class AutorizacionDeLaFamilia(BaseModel):
    aprobado: bool = True
    medio: MedioDelEquipo
    # Con un no, por que.
    motivo: Motivo | None = None


class NoAutorizacion(BaseModel):
    motivo: Motivo


class Confirmacion(BaseModel):
    """6.5-13 La familia confirmo su cita, y por donde lo dijo."""

    medio: MedioDelEquipo
    programado_para: datetime | None = Field(
        default=None, description="La fecha que tenia delante quien lo registra"
    )


class IndicacionesIn(BaseModel):
    """Vacias, la cita se queda sin indicaciones."""

    indicaciones: Indicaciones | None


class Programacion(BaseModel):
    inicio: datetime = Field(description="Con zona horaria; sin ella se asume hora de Colombia")
    # Al programar una solicitud, la familia ya lo autorizo, y por donde (como al agendar).
    autorizacion_familia: AutorizacionAlAgendar | None = None
    # Sin ellas, se quedan las que tuviera.
    indicaciones: Indicaciones | None = None


class PasoIn(BaseModel):
    datos: dict[str, Any] = Field(default_factory=dict)


class PasoRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    paso_codigo: str
    datos: dict[str, Any]
    completado_por_id: UUID | None
    created_at: datetime


class CupoRead(BaseModel):
    inicio: datetime
    fin: datetime
    disponibles: int


class TipoEnSuLugar(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    codigo: str
    nombre: str


class ElegibilidadRead(BaseModel):
    elegible: bool
    motivos: list[str]
    desde: date | None = Field(
        description="El primer dia en que si se podria; vacio si con otra fecha tampoco"
    )
    aviso: str = Field(
        description="Lo que lee quien agenda: lo que queda ese dia, o por que no y desde cuando"
    )
    # No impiden agendar: quien agenda los lee antes de confirmar (la zona centrica, unidad 70).
    avisos: list[str]
    # Con que tipo se pide lo mismo donde este no se presta (la consulta en una aliada, 6.5-10).
    en_su_lugar: TipoEnSuLugar | None


class FranjaIn(BaseModel):
    ciudad: str
    modalidad: Literal["domiciliario", "preventivo", "clinico", "virtual", "aliada"]
    dia_semana: int = Field(ge=0, le=6, description="0 = lunes")
    hora_inicio: time
    hora_fin: time
    capacidad: int = Field(default=1, ge=1, le=100)

    @model_validator(mode="after")
    def _orden(self) -> "FranjaIn":
        if self.hora_fin <= self.hora_inicio:
            raise ValueError("La hora de fin debe ser posterior a la de inicio")
        return self


class FranjaRead(FranjaIn):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    activa: bool


class BloqueoIn(BaseModel):
    fecha: date
    ciudad: str | None = None
    modalidad: str | None = None
    motivo: str = Field(min_length=3, max_length=160)


class PendienteIn(BaseModel):
    descripcion: str = Field(min_length=3)
    requiere_autorizacion: bool = True


class AutorizacionPendiente(BaseModel):
    aprobado: bool = True
    medio: Literal["whatsapp", "llamada", "presencial", "portal", "correo"]


class AvancePendiente(BaseModel):
    estado: Literal["en_gestion", "resuelto"]
    resolucion: str | None = None


class PendienteRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    servicio_origen_id: UUID
    descripcion: str
    requiere_autorizacion: bool
    estado: str
    autorizado_por_id: UUID | None
    autorizado_en: datetime | None
    medio_autorizacion: str | None
    resolucion: str | None


# --- Agenda (6.5) -----------------------------------------------------------------------


@agenda_router.get(
    "/disponibilidad", response_model=list[CupoRead], dependencies=[ATENCION_Y_ADMINISTRACION]
)
async def disponibilidad(db: DbSession, fecha: date, ciudad: str, tipo_codigo: str) -> Any:
    ciudad = await db.run_sync(catalogos.ciudad_valida, ciudad)
    tipo = await db.run_sync(service.tipo_servicio, tipo_codigo)
    return await db.run_sync(service.disponibilidad, fecha, ciudad, tipo)


@agenda_router.get(
    "/franjas", response_model=list[FranjaRead], dependencies=[ATENCION_Y_ADMINISTRACION]
)
async def franjas(db: DbSession, ciudad: str | None = None) -> list[Franja]:
    stmt = select(Franja).order_by(Franja.ciudad, Franja.dia_semana, Franja.hora_inicio)
    if ciudad:
        stmt = stmt.where(Franja.ciudad == ciudad)
    return list(await db.scalars(stmt))


@agenda_router.post(
    "/franjas",
    response_model=FranjaRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[ADMINISTRACION],
)
async def crear_franja(db: DbSession, data: FranjaIn) -> Franja:
    datos = data.model_dump()
    datos["ciudad"] = await db.run_sync(catalogos.ciudad_valida, data.ciudad)
    franja = Franja(**datos)
    db.add(franja)
    await db.flush()
    return franja


@agenda_router.patch(
    "/franjas/{franja_id}", response_model=FranjaRead, dependencies=[ADMINISTRACION]
)
async def actualizar_franja(
    db: DbSession, franja_id: UUID, capacidad: int | None = None, activa: bool | None = None
) -> Franja:
    """Reducir capacidad no cancela lo ya agendado: solo limita lo nuevo."""
    franja = await db.get(Franja, franja_id)
    if franja is None:
        raise NoEncontrado("Franja no encontrada")
    if capacidad is not None:
        franja.capacidad = capacidad
    if activa is not None:
        franja.activa = activa
    await db.flush()
    return franja


@agenda_router.post("/bloqueos", status_code=status.HTTP_201_CREATED, dependencies=[ADMINISTRACION])
async def bloquear(db: DbSession, data: BloqueoIn) -> dict[str, str]:
    db.add(BloqueoAgenda(**data.model_dump()))
    return {"detail": f"Agenda bloqueada el {data.fecha:%d/%m/%Y}"}


# --- Servicios --------------------------------------------------------------------------------


@router.get(
    "/elegibilidad", response_model=ElegibilidadRead, dependencies=[ATENCION_Y_ADMINISTRACION]
)
async def elegibilidad(
    db: DbSession,
    familia_id: UUID,
    tipo_codigo: str,
    mascota_id: UUID | None = None,
    para: datetime | None = None,
) -> Any:
    """6.5 Verifica antes de agendar y explica por que no se puede. Con `para` (el inicio
    elegido), en la espera para reactivar dice si esa hora ya tiene cobertura."""
    familia = await db.run_sync(familias.obtener, familia_id)
    mascota = await db.run_sync(familias.obtener_mascota, mascota_id) if mascota_id else None
    return await db.run_sync(
        service.elegibilidad,
        familia,
        mascota,
        await db.run_sync(service.tipo_servicio, tipo_codigo),
        service.entrada_utc(para) if para else None,
    )


def _de_quien_sale(usuario: Usuario, servicio: Servicio, admitidos: Iterable[Rol]) -> Servicio:
    """Seccion 12 Quien sale a campo (el medico y el auxiliar) solo ve y mueve sus servicios (los
    que tiene asignados, tambien por su ruta): para el, uno ajeno no existe. Con otro perfil que
    la ruta admite (Administracion), los ve todos (`solo_lo_suyo`)."""
    if solo_lo_suyo(usuario, admitidos) and servicio.profesional_id != usuario.id:
        raise NoEncontrado("Servicio no encontrado")
    return servicio


def _lo_atiende(usuario: Usuario, servicio: Servicio, admitidos: Iterable[Rol]) -> Servicio:
    """Unidad 59 (respuesta 50): el auxiliar aplica vacunas y desparasitantes; una consulta la
    atiende un medico, aunque por error quedara a nombre del auxiliar."""
    _de_quien_sale(usuario, servicio, admitidos)
    auxiliar = solo_lo_suyo(usuario, admitidos) and not usuario.tiene(Rol.MEDICO)
    if auxiliar and servicio.tipo not in MODALIDADES_DEL_AUXILIAR:
        raise Prohibido("Este servicio lo atiende un medico: el auxiliar no hace consultas")
    return servicio


@router.get("", response_model=Page[ServicioListado])
async def listar(
    db: DbSession,
    usuario: AtencionAdministracionYCampo,
    params: ParamsListado,
    familia_id: UUID | None = None,
    mascota_id: UUID | None = None,
    estado: Annotated[
        list[EstadoServicio] | None, Query(description="Uno o varios: `estado=a&estado=b`")
    ] = None,
    ciudad: str | None = None,
    desde: date | None = None,
    hasta: date | None = None,
    abiertos: bool = Query(False, description="Solo lo que TIMU tiene por atender"),
) -> Page[ServicioListado]:
    stmt = select(Servicio)
    if solo_lo_suyo(usuario, _ATENCION_ADMINISTRACION_Y_CAMPO):
        stmt = stmt.where(Servicio.profesional_id == usuario.id)
    if abiertos:
        stmt = stmt.where(
            Servicio.estado.notin_((EstadoServicio.COMPLETADO, EstadoServicio.CANCELADO)),
            # Lo remitido a una aliada lo sigue ella, y su fecha es la de emision (unidad 72b).
            or_(
                Servicio.tipo != TipoServicio.ALIADA,
                Servicio.estado == EstadoServicio.SOLICITADO,
            ),
        )
    if familia_id:
        stmt = stmt.where(Servicio.familia_id == familia_id)
    if mascota_id:
        stmt = stmt.where(Servicio.mascota_id == mascota_id)
    if estado:
        stmt = stmt.where(Servicio.estado.in_(estado))
    if ciudad:
        stmt = stmt.where(Servicio.ciudad == ciudad)
    if desde:
        stmt = stmt.where(
            Servicio.programado_para >= datetime.combine(desde, time.min, ZONA_NEGOCIO)
        )
    if hasta:
        stmt = stmt.where(
            Servicio.programado_para <= datetime.combine(hasta, time.max, ZONA_NEGOCIO)
        )
    pagina = await paginar(
        db,
        stmt,
        params,
        ServicioRead,
        campos_orden={"programado_para": Servicio.programado_para, "estado": Servicio.estado},
        orden_por_defecto="programado_para",
        desempate=Servicio.id,
    )
    familias, mascotas = await db.run_sync(
        service.a_quien_atiende,
        {s.familia_id for s in pagina.items},
        {s.mascota_id for s in pagina.items if s.mascota_id is not None},
    )
    return Page[ServicioListado](
        items=[
            ServicioListado(
                **s.model_dump(),
                familia=FamiliaDeServicio(**familias[s.familia_id]),
                mascota=MascotaDeServicio(**mascotas[s.mascota_id]) if s.mascota_id else None,
            )
            for s in pagina.items
        ],
        total=pagina.total,
        limit=pagina.limit,
        offset=pagina.offset,
    )


@router.get(
    "/resumen", response_model=ResumenServiciosRead, dependencies=[ATENCION_ADMINISTRACION_Y_CAMPO]
)
async def resumen(
    db: DbSession,
    familia_id: UUID,
    mascota_id: UUID | None = None,
    desde: date | None = None,
    hasta: date | None = None,
    incluir_cancelados: bool = False,
) -> Any:
    """6.1 Utilizados y pendientes de la familia (o de una mascota) en un rango libre; sin
    rango, el mes en curso. Incluye los pendientes abiertos de una atencion (6.6) y el cupo de
    cada beneficio del plan."""
    dia = hoy()
    desde = desde or dia.replace(day=1)
    hasta = hasta or (dia.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
    familia = await db.run_sync(familias.obtener, familia_id)
    return await db.run_sync(service.resumen, familia, desde, hasta, mascota_id, incluir_cancelados)


@router.post("", response_model=ServicioRead, status_code=status.HTTP_201_CREATED)
async def agendar(
    db: DbSession, usuario: AtencionYAdministracion, data: ServicioCreate
) -> Servicio:
    """6.5 Agenda contra disponibilidad real; rechaza cupos tomados y familias no
    elegibles (6.5) con el motivo."""
    familia = await db.run_sync(familias.obtener, data.familia_id)
    mascota = (
        await db.run_sync(familias.obtener_mascota, data.mascota_id) if data.mascota_id else None
    )
    tipo = await db.run_sync(service.tipo_servicio, data.tipo_codigo)
    pendiente = None
    if data.pendiente_id:
        pendiente = await db.run_sync(service.obtener_pendiente, data.pendiente_id)
        if pendiente.estado not in (EstadoPendiente.AUTORIZADO, EstadoPendiente.EN_GESTION):
            raise ReglaNegocio("El pendiente no esta autorizado")
    return await db.run_sync(
        service.agendar,
        familia=familia,
        mascota=mascota,
        tipo=tipo,
        inicio=data.inicio,
        observaciones=data.observaciones,
        indicaciones=data.indicaciones,
        pendiente=pendiente,
        familia_autorizo=(
            service.AutorizacionFamilia(medio=data.autorizacion_familia.medio, por_id=usuario.id)
            if data.autorizacion_familia
            else None
        ),
    )


@router.post("/solicitudes", response_model=ServicioRead, status_code=status.HTTP_201_CREATED)
async def solicitar(
    db: DbSession, usuario: AtencionYAdministracion, data: SolicitudCreate
) -> Servicio:
    """6.5-03 Registra la solicitud sin fecha (problema de diseno 14): queda Pendiente, con su
    canal y quien la registro, y con los motivos si no es elegible."""
    familia = await db.run_sync(familias.obtener, data.familia_id)
    mascota = await db.run_sync(familias.obtener_mascota, data.mascota_id)
    tipo = await db.run_sync(service.tipo_servicio, data.tipo_codigo)
    return await db.run_sync(
        lambda s: service.solicitar(
            s,
            familia=familia,
            mascota=mascota,
            tipo=tipo,
            canal=MedioAutorizacion(data.canal),
            por_id=usuario.id,
            observaciones=data.observaciones,
            fecha=data.fecha,
        )
    )


@router.get("/{servicio_id}", response_model=ServicioRead)
async def obtener(
    db: DbSession, usuario: AtencionAdministracionYCampo, servicio_id: UUID
) -> Servicio:
    servicio = await db.run_sync(service.obtener, servicio_id)
    return _de_quien_sale(usuario, servicio, _ATENCION_ADMINISTRACION_Y_CAMPO)


# Se registran con su accion, que guarda quien, cuando y por que medio (problemas de diseno 9 y
# 2): el cambio de estado suelto no los hace.
CON_SU_ACCION = {EstadoServicio.AUTORIZADO, EstadoServicio.NO_AUTORIZADO, EstadoServicio.CONFIRMADO}
A_LA_AGENDA = {EstadoServicio.AGENDADO, EstadoServicio.PENDIENTE_AUTORIZACION}


@router.post("/{servicio_id}/estado", response_model=ServicioRead)
async def cambiar_estado(
    db: DbSession, usuario: AtencionAdministracionYCampo, servicio_id: UUID, data: Transicion
) -> Servicio:
    """6.10 Transicion validada, auditada y con sus disparadores."""
    if data.estado in CON_SU_ACCION:
        raise ReglaNegocio(f"El estado {data.estado} se registra con su propia accion")
    servicio = _lo_atiende(
        usuario, await db.run_sync(service.obtener, servicio_id), _ATENCION_ADMINISTRACION_Y_CAMPO
    )
    if service.lo_sigue_su_remision(servicio):
        raise ReglaNegocio(
            "Lo remitido a una clínica aliada lo sigue su remisión: la anula Atención al Afiliado"
        )
    if servicio.estado == EstadoServicio.AUTORIZADO and data.estado == EstadoServicio.AGENDADO:
        # Programarlo toma el cupo en una fecha (unidad 7): con /programar.
        raise ReglaNegocio("Un servicio autorizado se programa con su fecha")
    if servicio.estado == EstadoServicio.SOLICITADO and data.estado in A_LA_AGENDA:
        # Una solicitud se programa con su fecha y si es elegible (unidad 8a): con /programar.
        raise ReglaNegocio("Una solicitud se programa con su fecha")
    if data.estado == EstadoServicio.CANCELADO:
        return await db.run_sync(
            lambda s: service.cancelar_desde_el_panel(
                s, servicio, data.motivo, avisar_familia=data.avisar_familia
            )
        )
    return await db.run_sync(service.cambiar_estado, servicio, data.estado, data.motivo)


@router.get("/{servicio_id}/aviso-al-cancelar", response_model=AvisoAlCancelarRead)
async def aviso_al_cancelar(
    db: DbSession, usuario: AtencionAdministracionYCampo, servicio_id: UUID
) -> service.AvisoAlCancelar:
    """Lo que el modal de cancelar dice del aviso a la familia, antes de cancelar."""
    servicio = _lo_atiende(
        usuario, await db.run_sync(service.obtener, servicio_id), _ATENCION_ADMINISTRACION_Y_CAMPO
    )
    return await db.run_sync(service.aviso_al_cancelar, servicio)


@router.get(
    "/{servicio_id}/aviso-al-reprogramar",
    response_model=AvisoAlReprogramarRead,
    dependencies=[ATENCION_Y_ADMINISTRACION],
)
async def aviso_al_reprogramar(
    db: DbSession, servicio_id: UUID, para: datetime
) -> AvisoAlReprogramarRead:
    """6.5-06 Lo que pasa con el cupo del plan si la cita se mueve a esa fecha, antes de moverla."""
    servicio = await db.run_sync(service.obtener, servicio_id)
    mover = await db.run_sync(service.al_mover, servicio, service.entrada_utc(para))
    return AvisoAlReprogramarRead(
        puede=mover.impide is None,
        sin_cupo=mover.sin_cupo,
        aviso=mover.aviso,
        desde=mover.impide.desde if mover.impide else None,
    )


@router.post(
    "/{servicio_id}/reprogramar",
    response_model=ServicioRead,
    dependencies=[ATENCION_Y_ADMINISTRACION],
)
async def reprogramar(db: DbSession, servicio_id: UUID, data: Reprogramacion) -> Servicio:
    return await db.run_sync(
        service.reprogramar,
        await db.run_sync(service.obtener, servicio_id),
        data.inicio,
        data.motivo,
        aunque_sin_cupo=data.aunque_sin_cupo,
    )


@router.post("/{servicio_id}/autorizar", response_model=ServicioRead)
async def autorizar(db: DbSession, usuario: Medico, servicio_id: UUID) -> Servicio:
    return await db.run_sync(
        service.autorizar, await db.run_sync(service.obtener, servicio_id), usuario.id
    )


@router.post("/{servicio_id}/no-autorizar", response_model=ServicioRead)
async def no_autorizar(
    db: DbSession, usuario: Medico, servicio_id: UUID, data: NoAutorizacion
) -> Servicio:
    """6.10-09 El profesional no lo autoriza: queda No autorizado con su motivo."""
    servicio = await db.run_sync(service.obtener, servicio_id)
    return await db.run_sync(service.no_autorizar, servicio, data.motivo, usuario.id)


@router.post("/{servicio_id}/autorizacion-familia", response_model=ServicioRead)
async def autorizacion_familia(
    db: DbSession,
    usuario: AtencionYAdministracion,
    servicio_id: UUID,
    data: AutorizacionDeLaFamilia,
) -> Servicio:
    """6.5-11 La respuesta de la familia, con quien la registro y por que medio. Si era la ultima
    autorizacion, el servicio se programa en su fecha propuesta si cabe (unidad 7)."""
    servicio = await db.run_sync(service.obtener, servicio_id)
    return await db.run_sync(
        lambda s: service.autorizacion_familia(
            s,
            servicio,
            aprobado=data.aprobado,
            medio=data.medio,
            usuario_id=usuario.id,
            motivo=data.motivo,
        )
    )


@router.post("/{servicio_id}/confirmar", response_model=ServicioRead)
async def confirmar(
    db: DbSession, usuario: AtencionYAdministracion, servicio_id: UUID, data: Confirmacion
) -> Servicio:
    """6.5-13 El equipo registra que la familia confirmo su cita, con su medio (unidad 9b). Ella
    la confirma tambien en el portal."""
    servicio = await db.run_sync(service.obtener, servicio_id)
    return await db.run_sync(
        lambda s: service.confirmar(
            s,
            servicio,
            medio=MedioAutorizacion(data.medio),
            por_id=usuario.id,
            visto=data.programado_para,
        )
    )


@router.put(
    "/{servicio_id}/indicaciones",
    response_model=ServicioRead,
    dependencies=[ATENCION_Y_ADMINISTRACION],
)
async def poner_indicaciones(db: DbSession, servicio_id: UUID, data: IndicacionesIn) -> Servicio:
    """Lo que la familia debe saber de su cita, mientras no empiece (unidad 9b)."""
    servicio = await db.run_sync(service.obtener, servicio_id)
    return await db.run_sync(service.poner_indicaciones, servicio, data.indicaciones)


@router.post("/{servicio_id}/programar", response_model=ServicioRead)
async def programar(
    db: DbSession, usuario: AtencionYAdministracion, servicio_id: UUID, data: Programacion
) -> Servicio:
    """Una solicitud, o lo autorizado cuya fecha propuesta ya no se podia, en una fecha con
    cupo."""
    servicio = await db.run_sync(service.obtener, servicio_id)
    return await db.run_sync(
        service.programar,
        servicio,
        data.inicio,
        usuario.id,
        (
            service.AutorizacionFamilia(medio=data.autorizacion_familia.medio, por_id=usuario.id)
            if data.autorizacion_familia
            else None
        ),
    )


@router.post("/{servicio_id}/rechazar", response_model=ServicioRead)
async def rechazar(
    db: DbSession, usuario: AtencionYAdministracion, servicio_id: UUID, data: NoAutorizacion
) -> Servicio:
    """6.10-09 La solicitud que TIMU no cubre queda No autorizado con su motivo."""
    servicio = await db.run_sync(service.obtener, servicio_id)
    return await db.run_sync(service.rechazar, servicio, data.motivo, usuario.id)


@router.get("/{servicio_id}/pasos", response_model=list[PasoRead])
async def pasos(
    db: DbSession, usuario: AtencionAdministracionYCampo, servicio_id: UUID
) -> list[ServicioPaso]:
    servicio = await db.run_sync(service.obtener, servicio_id)
    _de_quien_sale(usuario, servicio, _ATENCION_ADMINISTRACION_Y_CAMPO)
    return list(
        await db.scalars(
            select(ServicioPaso)
            .where(ServicioPaso.servicio_id == servicio_id)
            .order_by(ServicioPaso.created_at)
        )
    )


@router.put("/{servicio_id}/pasos/{paso_codigo}", response_model=PasoRead)
async def completar_paso(
    db: DbSession, usuario: Campo, servicio_id: UUID, paso_codigo: str, data: PasoIn
) -> ServicioPaso:
    """6.5 Registra un paso del flujo configurado para el tipo de servicio."""
    servicio = await db.run_sync(service.obtener, servicio_id)
    _lo_atiende(usuario, servicio, PERFILES_DE_CAMPO)
    return await db.run_sync(service.completar_paso, servicio, paso_codigo, data.datos, usuario.id)


@router.post(
    "/{servicio_id}/pendientes",
    response_model=PendienteRead,
    status_code=status.HTTP_201_CREATED,
)
async def crear_pendiente(
    db: DbSession, usuario: Medico, servicio_id: UUID, data: PendienteIn
) -> Pendiente:
    """6.6 Pendiente derivado de la atencion (examen, control, procedimiento)."""
    servicio = await db.run_sync(service.obtener, servicio_id)
    _de_quien_sale(usuario, servicio, (Rol.MEDICO,))
    return await db.run_sync(
        service.crear_pendiente, servicio, data.descripcion, data.requiere_autorizacion
    )


@pendientes_router.get(
    "", response_model=list[PendienteRead], dependencies=[ATENCION_ADMINISTRACION_Y_CAMPO]
)
async def listar_pendientes(
    db: DbSession, estado: str | None = None, servicio_id: UUID | None = None
) -> list[Pendiente]:
    return await db.run_sync(
        lambda s: service.pendientes(s, estado=estado, servicio_id=servicio_id)
    )


@pendientes_router.post("/{pendiente_id}/autorizacion", response_model=PendienteRead)
async def autorizar_pendiente(
    db: DbSession, usuario: Atencion, pendiente_id: UUID, data: AutorizacionPendiente
) -> Pendiente:
    """Registra la autorizacion de la familia: quien la recibio, cuando y por que medio."""
    pendiente = await db.run_sync(service.obtener_pendiente, pendiente_id)
    return await db.run_sync(
        service.autorizar_pendiente, pendiente, usuario.id, data.medio, data.aprobado
    )


@pendientes_router.post(
    "/{pendiente_id}/avance", response_model=PendienteRead, dependencies=[ATENCION_Y_ADMINISTRACION]
)
async def avanzar_pendiente(db: DbSession, pendiente_id: UUID, data: AvancePendiente) -> Pendiente:
    pendiente = await db.run_sync(service.obtener_pendiente, pendiente_id)
    return await db.run_sync(service.avanzar_pendiente, pendiente, data.estado, data.resolucion)
