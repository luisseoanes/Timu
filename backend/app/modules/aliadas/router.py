"""6.22 Clinicas aliadas: directorio, convenios, remisiones, acceso de la aliada y
liquidacion."""

import csv
import io
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Any, Self
from uuid import UUID

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile, status
from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    EmailStr,
    Field,
    computed_field,
    model_validator,
)
from sqlalchemy import select

from app.api.deps import DbSession, publico, requiere
from app.core.enums import Rol, TipoAliada
from app.core.errores import Prohibido
from app.core.tiempo import hoy
from app.core.validaciones import TelefonoCO
from app.modules.aliadas import horario as horarios
from app.modules.aliadas import service
from app.modules.aliadas.horario import HorarioAliada
from app.modules.aliadas.models import ClinicaAliada, ConvenioAliada, RemisionAliada
from app.modules.archivos import service as archivos
from app.modules.auth.models import Usuario

router = APIRouter(prefix="/aliadas", tags=["aliadas"])

# Perfiles de cada ruta (Seccion 12, docs/perfiles-y-permisos.md).
ADMIN = Depends(requiere(Rol.ADMIN))
ATENCION = Depends(requiere(Rol.ATENCION_CLIENTE))
ATENCION_Y_ADMINISTRACION = Depends(requiere(Rol.ATENCION_CLIENTE, Rol.ADMINISTRACION))
Atencion = Annotated[Usuario, Depends(requiere(Rol.ATENCION_CLIENTE))]
GERENCIA_Y_ADMINISTRACION = Depends(requiere(Rol.GERENCIA, Rol.ADMINISTRACION))
ADMINISTRACION = Depends(requiere(Rol.ADMINISTRACION))
Administracion = Annotated[Usuario, ADMINISTRACION]
Aliada = Annotated[Usuario, Depends(requiere(Rol.ALIADA))]


def _vacio_es_nada(v: Any) -> Any:
    return (v.strip() or None) if isinstance(v, str) else v


Linea = Annotated[Annotated[str, Field(max_length=255)] | None, BeforeValidator(_vacio_es_nada)]
Texto = Annotated[Annotated[str, Field(max_length=2000)] | None, BeforeValidator(_vacio_es_nada)]


Nit = Annotated[Annotated[str, Field(max_length=20)] | None, BeforeValidator(_vacio_es_nada)]
Correo = Annotated[EmailStr | None, BeforeValidator(_vacio_es_nada)]


class TelefonoAliada(BaseModel):
    """Si es fijo o celular lo dice el numero; el WhatsApp, no."""

    numero: str
    whatsapp: bool = False
    nota: Annotated[
        Annotated[str, Field(max_length=60)] | None, BeforeValidator(_vacio_es_nada)
    ] = None


class TelefonoAliadaIn(TelefonoAliada):
    numero: TelefonoCO


def _tipos(tipos: list[TipoAliada]) -> list[TipoAliada]:
    if len(set(tipos)) != len(tipos):
        raise ValueError("Un tipo esta repetido")
    if TipoAliada.OTRO in tipos and len(tipos) > 1:
        raise ValueError("«Aliada» va solo: es para lo que no es ninguno de los demas")
    return tipos


def _telefonos(telefonos: list[TelefonoAliadaIn]) -> list[TelefonoAliadaIn]:
    if len({t.numero for t in telefonos}) != len(telefonos):
        raise ValueError("Un telefono esta repetido")
    return telefonos


Tipos = Annotated[list[TipoAliada], Field(min_length=1), AfterValidator(_tipos)]
Telefonos = Annotated[list[TelefonoAliadaIn], Field(max_length=8), AfterValidator(_telefonos)]


class ClinicaIn(BaseModel):
    nombre: str = Field(min_length=3, max_length=160)
    nit: Nit = None
    ciudad: str
    tipos: Tipos = [TipoAliada.CLINICA]
    tiene_sede: bool = True
    a_domicilio: bool = False
    direccion: Linea = None
    como_llegar: Linea = None
    telefonos: Telefonos = []
    email: Correo = None
    servicios: Texto = None
    horario_semanal: HorarioAliada | None = None
    # R3-PUB-04 Lo que dice de ella la portada.
    en_portada: bool = False
    barrio: Annotated[
        Annotated[str, Field(max_length=120)] | None, BeforeValidator(_vacio_es_nada)
    ] = None
    presentacion: Texto = None
    orden_portada: int = Field(default=0, ge=0, le=1000)
    # Lo que manda la ventana de antes (`_como_antes`): se va con ella.
    tipo: TipoAliada | None = None
    horario: Linea = None
    atiende_24h: bool | None = None


# Lo que un aliado siempre tiene: se corrige, pero no se borra.
_OBLIGATORIOS = (
    *("nombre", "ciudad", "tipos", "tiene_sede", "a_domicilio", "telefonos"),
    *("activa", "en_portada", "orden_portada"),
)


class ClinicaUpdate(BaseModel):
    nombre: str | None = Field(default=None, min_length=3, max_length=160)
    nit: Nit = None
    ciudad: str | None = None
    tipos: Tipos | None = None
    tiene_sede: bool | None = None
    a_domicilio: bool | None = None
    direccion: Linea = None
    como_llegar: Linea = None
    telefonos: Telefonos | None = None
    email: Correo = None
    servicios: Texto = None
    horario_semanal: HorarioAliada | None = None
    activa: bool | None = None
    en_portada: bool | None = None
    barrio: Annotated[
        Annotated[str, Field(max_length=120)] | None, BeforeValidator(_vacio_es_nada)
    ] = None
    presentacion: Texto = None
    orden_portada: int | None = Field(default=None, ge=0, le=1000)
    # Lo que manda la ventana de antes (`_como_antes`): se va con ella.
    tipo: TipoAliada | None = None
    horario: Linea = None
    atiende_24h: bool | None = None

    @model_validator(mode="after")
    def _sin_borrar_lo_obligatorio(self) -> Self:
        vacios = [
            c for c in _OBLIGATORIOS if c in self.model_fields_set and getattr(self, c) is None
        ]
        if vacios:
            raise ValueError(f"No puede quedar vacio: {', '.join(vacios)}")
        return self


class ClinicaRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    nombre: str
    nit: str | None
    ciudad: str
    activa: bool
    tipos: list[TipoAliada]
    tipo_nombre: str = ""
    tiene_sede: bool
    a_domicilio: bool
    direccion: str | None
    como_llegar: str | None
    telefonos: list[TelefonoAliada]
    email: str | None
    servicios: str | None
    horario_semanal: HorarioAliada | None
    # El texto que se arma con `horario_semanal`, y si son las 24 horas todos los dias.
    horario: str | None = None
    atiende_24h: bool = False
    en_portada: bool
    barrio: str | None
    presentacion: str | None
    orden_portada: int
    logo_url: str | None = None


class AliadaPublica(BaseModel):
    """Lo que la portada dice de una aliada de la red, cada dato por separado: nada interno (ni
    NIT, ni correo, ni convenios)."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    nombre: str
    tipos: list[TipoAliada]
    tipo_nombre: str = ""
    tiene_sede: bool
    a_domicilio: bool
    ciudad: str
    barrio: str | None
    direccion: str | None
    como_llegar: str | None
    telefonos: list[TelefonoAliada]
    horario_semanal: HorarioAliada | None
    horario: str | None = None
    atiende_24h: bool = False
    presentacion: str | None
    logo_url: str | None = None


class AliadoNombre(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    nombre: str
    ciudad: str


class AliadoParaRemitir(BaseModel):
    id: UUID
    nombre: str
    tipo_nombre: str


class AntesDeEliminar(BaseModel):
    # Con alguna de las dos no se puede: las que la familia aun puede usar, y las vencidas que la
    # clinica aun puede reportar.
    por_usar: int
    por_reportar: int
    # Las personas que dejan de poder entrar.
    usuarios: int


class Eliminado(BaseModel):
    usuarios_cerrados: int


class ConvenioIn(BaseModel):
    plan_id: UUID | None = None
    beneficio: str = Field(min_length=3, max_length=160)
    cobertura_pct: int = Field(default=100, ge=0, le=100)
    tarifa: Decimal = Field(gt=0)
    tope_cubierto: Decimal | None = Field(default=None, gt=0)
    vigente_desde: date
    vigente_hasta: date | None = None


class ConvenioRead(ConvenioIn):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    clinica_id: UUID
    activo: bool


class RemisionIn(BaseModel):
    clinica_id: UUID
    mascota_id: UUID
    # Que se remite: dice que beneficio gasta y quien lo cubre. Obligatorio, porque una consulta
    # emitida por omision como atencion en aliada gastaria el beneficio equivocado (unidad 72b).
    tipo_codigo: str = Field(min_length=1, max_length=40)
    motivo: str = Field(min_length=5, max_length=2000)
    convenio_id: UUID | None = None
    # La solicitud que se resuelve con esta remision (6.5-03): sin ella nace un servicio nuevo.
    servicio_id: UUID | None = None
    # Lo que la familia lee en su cita del portal, si TIMU ya le consiguio dia y hora, por ejemplo.
    indicaciones: Annotated[
        Annotated[str, Field(max_length=300)] | None, BeforeValidator(_vacio_es_nada)
    ] = None


class RemisionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    codigo: str
    clinica_id: UUID
    familia_id: UUID
    mascota_id: UUID
    servicio_id: UUID
    motivo: str
    beneficio_aplicado: str | None
    cobertura_pct: int
    tope_cubierto: Decimal | None
    vence_en: date
    estado: str
    fecha_atencion: date | None
    valor_atencion: Decimal | None
    valor_cubierto: Decimal | None
    created_at: datetime
    # De quien es y adonde va, en la bandeja (GET /remisiones); al emitir o anular no se piden.
    titular: str | None = None
    mascota: str | None = None
    clinica: str | None = None
    # Al emitir: si la familia ve el codigo en el portal o se lo tiene que dar quien emite.
    familia_en_portal: bool | None = None

    @computed_field  # type: ignore[prop-decorator]
    @property
    def vencida(self) -> bool:
        """Sin usar pasada su fecha: la clinica ya no la acepta. Emitida, aun puede reportar lo
        atendido dentro de la vigencia; vencida, ya paso tambien ese plazo."""
        return self.estado == "vencida" or (self.estado == "emitida" and self.vence_en < hoy())


class RecuentosRemisiones(BaseModel):
    emitida: int
    utilizada: int
    anulada: int
    vencida: int
    todas: int


class AnulacionIn(BaseModel):
    motivo: str = Field(min_length=3, max_length=255)


class AtencionIn(BaseModel):
    fecha: date
    valor_atencion: Decimal = Field(gt=0)
    resumen: str = Field(min_length=5, max_length=4000)


class MascotaRemitida(BaseModel):
    nombre: str
    especie: str
    especie_nombre: str
    raza: str | None


class RemisionVistaAliada(BaseModel):
    """Lo que ve la clinica aliada al validar un codigo (6.22): lo minimo para atender."""

    codigo: str
    estado: str
    vigente: bool
    vencida: bool
    # Por vencer pero sin cobertura (el plan congelado o en la espera para reactivar): por que no
    # sirve ahora, en palabras para la clinica.
    sin_cobertura: str | None
    vence_en: date
    emitida_en: date
    # Entre que fechas se puede reportar la atencion: con la remision sin usar, tambien vencida
    # (una atencion hecha dentro de su vigencia se reporta despues); sin valor si ya se uso o se
    # anulo.
    atencion_desde: date | None
    atencion_hasta: date | None
    # Ultimo dia para reportarla (vigencia mas el plazo de gracia); despues vence sin usarse.
    reportar_hasta: date | None
    titular: str
    documento_ultimos: str
    mascota: MascotaRemitida
    motivo: str
    beneficio: str | None
    cobertura_pct: int
    tope_cubierto: Decimal | None
    fecha_atencion: date | None
    valor_atencion: Decimal | None
    valor_cubierto: Decimal | None
    valor_familia: Decimal | None


class CoberturaAliada(BaseModel):
    valor_atencion: Decimal
    valor_cubierto: Decimal
    valor_familia: Decimal
    # Lo cubierto llego al tope de la remision: la familia asume el resto.
    con_tope: bool


class MiClinica(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    nombre: str
    ciudad: str


class AtendidaAliada(BaseModel):
    codigo: str
    fecha_atencion: date
    titular: str
    mascota: str
    motivo: str
    beneficio: str | None
    valor_atencion: Decimal
    valor_cubierto: Decimal
    valor_familia: Decimal


class AtendidasAliada(BaseModel):
    desde: date
    hasta: date
    atenciones: int
    valor_atenciones: Decimal
    valor_cubierto: Decimal
    valor_familias: Decimal
    items: list[AtendidaAliada]


# --- 6.22 Directorio y convenios ---------------------------------------------------------


def _derivado(clinica: ClinicaAliada, logo_url: str | None) -> dict[str, Any]:
    """Lo que se arma con lo guardado."""
    return {
        "tipo_nombre": service.tipo_nombre(clinica),
        "horario": horarios.en_palabras(clinica.horario_semanal),
        "atiende_24h": horarios.es_24_horas(clinica.horario_semanal),
        "logo_url": logo_url,
    }


async def _leida(db: DbSession, clinica: ClinicaAliada) -> ClinicaRead:
    url = await db.run_sync(service.logo_url, clinica)
    return ClinicaRead.model_validate(clinica).model_copy(update=_derivado(clinica, url))


def _como_antes(clinica: ClinicaAliada, datos: dict[str, Any]) -> dict[str, Any]:
    """La ventana de antes manda un solo tipo y el horario como texto. Solo se aplica lo que
    cambio, para no perder lo que ella no conoce. Se va cuando llegue la nueva."""
    viejos = {c: datos.pop(c) for c in ("tipo", "horario", "atiende_24h") if c in datos}
    if viejos.get("tipo") and [viejos["tipo"]] != (clinica.tipos or [])[:1]:
        datos["tipos"] = [viejos["tipo"]]
    hoy_dice = horarios.en_palabras(clinica.horario_semanal)
    siempre = horarios.es_24_horas(clinica.horario_semanal)
    texto, todas = viejos.get("horario", hoy_dice), viejos.get("atiende_24h")
    todas = siempre if todas is None else todas
    if (texto, todas) != (hoy_dice, siempre):
        solo_24 = texto == "24 horas"
        datos["horario_semanal"] = {"siempre": todas or solo_24, "nota": None if solo_24 else texto}
    return datos


def _datos(clinica: ClinicaAliada, data: ClinicaIn | ClinicaUpdate) -> dict[str, Any]:
    datos = _como_antes(clinica, data.model_dump(mode="json", exclude_unset=True))
    if "horario_semanal" in datos:
        semanal = datos["horario_semanal"]
        datos["horario_semanal"] = horarios.para_guardar(
            HorarioAliada.model_validate(semanal) if semanal else None
        )
    return datos


@router.get("", response_model=list[ClinicaRead], dependencies=[ATENCION_Y_ADMINISTRACION])
async def listar(
    db: DbSession, ciudad: str | None = None, incluir_inactivas: bool = False
) -> list[ClinicaRead]:
    stmt = (
        select(ClinicaAliada)
        .where(ClinicaAliada.eliminada_en.is_(None))
        .order_by(ClinicaAliada.nombre)
    )
    if ciudad:
        stmt = stmt.where(ClinicaAliada.ciudad == ciudad)
    if not incluir_inactivas:
        stmt = stmt.where(ClinicaAliada.activa.is_(True))
    return [await _leida(db, c) for c in await db.scalars(stmt)]


@router.get("/nombres", response_model=list[AliadoNombre], dependencies=[ADMIN])
async def nombres(db: DbSession) -> list[ClinicaAliada]:
    """A que aliados se les puede dar acceso, para quien crea los usuarios. El Administrador de la
    plataforma no lleva la red: solo ve como se llama cada uno."""
    activas = select(ClinicaAliada).where(ClinicaAliada.activa.is_(True))
    return list(await db.scalars(activas.order_by(ClinicaAliada.nombre)))


@router.get("/para-remitir", response_model=list[AliadoParaRemitir], dependencies=[ATENCION])
async def para_remitir(
    db: DbSession, ciudad: str, tipo_codigo: str, mascota_id: UUID | None = None
) -> list[AliadoParaRemitir]:
    """6.22-08 A quien se ofrece remitir: a quien lo atiende y tiene convenio vigente."""
    return [
        AliadoParaRemitir(id=a.id, nombre=a.nombre, tipo_nombre=service.tipo_nombre(a))
        for a in await db.run_sync(service.para_remitir, ciudad, tipo_codigo, mascota_id)
    ]


@router.get("/publicas", response_model=list[AliadaPublica], dependencies=[Depends(publico)])
async def publicas(db: DbSession) -> list[AliadaPublica]:
    """R3-PUB-04 La red de aliadas que muestra la portada, en su orden: la lee cualquiera."""
    return [
        AliadaPublica.model_validate(c).model_copy(update=_derivado(c, url))
        for c, url in await db.run_sync(service.de_la_portada)
    ]


@router.post(
    "",
    response_model=ClinicaRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[ADMINISTRACION],
)
async def crear(db: DbSession, data: ClinicaIn) -> ClinicaRead:
    nueva = ClinicaAliada()
    return await _leida(db, await db.run_sync(service.guardar, nueva, _datos(nueva, data)))


@router.patch("/{clinica_id}", response_model=ClinicaRead, dependencies=[ADMINISTRACION])
async def actualizar(db: DbSession, clinica_id: UUID, data: ClinicaUpdate) -> ClinicaRead:
    clinica = await db.run_sync(service.obtener_clinica, clinica_id)
    return await _leida(db, await db.run_sync(service.guardar, clinica, _datos(clinica, data)))


@router.get(
    "/{clinica_id}/eliminacion", response_model=AntesDeEliminar, dependencies=[ADMINISTRACION]
)
async def antes_de_eliminar(db: DbSession, clinica_id: UUID) -> dict[str, int]:
    """Lo que dice la ventana antes de pedir la confirmacion."""
    clinica = await db.run_sync(service.obtener_clinica, clinica_id)
    return await db.run_sync(service.al_eliminar, clinica)


@router.post("/{clinica_id}/eliminacion", response_model=Eliminado, dependencies=[ADMINISTRACION])
async def eliminar(db: DbSession, clinica_id: UUID) -> Eliminado:
    return Eliminado(usuarios_cerrados=await db.run_sync(service.eliminar, clinica_id))


@router.put("/{clinica_id}/logo", response_model=ClinicaRead)
async def subir_logo(
    db: DbSession,
    usuario: Administracion,
    clinica_id: UUID,
    logo: Annotated[UploadFile, File(description="JPG, PNG o WEBP de hasta 2 MB")],
) -> ClinicaRead:
    clinica = await db.run_sync(service.obtener_clinica, clinica_id)
    contenido = await archivos.leer(logo, "logo_aliada")
    clinica = await db.run_sync(service.subir_logo, clinica, contenido, logo.filename, usuario.id)
    return await _leida(db, clinica)


@router.delete("/{clinica_id}/logo", response_model=ClinicaRead, dependencies=[ADMINISTRACION])
async def quitar_logo(db: DbSession, clinica_id: UUID) -> ClinicaRead:
    clinica = await db.run_sync(service.obtener_clinica, clinica_id)
    return await _leida(db, await db.run_sync(service.quitar_logo, clinica))


@router.get(
    "/{clinica_id}/convenios",
    response_model=list[ConvenioRead],
    dependencies=[ATENCION_Y_ADMINISTRACION],
)
async def convenios(db: DbSession, clinica_id: UUID) -> list[ConvenioAliada]:
    return list(
        await db.scalars(
            select(ConvenioAliada)
            .where(ConvenioAliada.clinica_id == clinica_id)
            .order_by(ConvenioAliada.vigente_desde.desc())
        )
    )


@router.post(
    "/{clinica_id}/convenios",
    response_model=ConvenioRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[ADMINISTRACION],
)
async def crear_convenio(db: DbSession, clinica_id: UUID, data: ConvenioIn) -> ConvenioAliada:
    clinica = await db.run_sync(service.obtener_clinica, clinica_id)
    return await db.run_sync(service.crear_convenio, clinica, data.model_dump())


# --- 6.22 Remisiones ---------------------------------------------------------------------


@router.post("/remisiones", response_model=RemisionRead, status_code=status.HTTP_201_CREATED)
async def emitir(db: DbSession, usuario: Atencion, data: RemisionIn) -> RemisionRead:
    remision = await db.run_sync(
        lambda s: service.emitir(
            s,
            clinica_id=data.clinica_id,
            mascota_id=data.mascota_id,
            tipo_codigo=data.tipo_codigo,
            motivo=data.motivo,
            usuario_id=usuario.id,
            convenio_id=data.convenio_id,
            servicio_id=data.servicio_id,
            indicaciones=data.indicaciones,
        )
    )
    return RemisionRead.model_validate(remision).model_copy(
        update={"familia_en_portal": await db.run_sync(service.tiene_portal, remision)}
    )


@router.get("/remisiones", response_model=list[RemisionRead], dependencies=[ATENCION])
async def remisiones(
    db: DbSession,
    clinica_id: UUID | None = None,
    familia_id: UUID | None = None,
    servicio_id: UUID | None = None,
    estado: str | None = None,
) -> list[RemisionRead]:
    # Las que estan por usar, por la que vence antes; las demas, de la mas reciente a la antigua
    # (el id es UUIDv7: ordena por creacion con el indice de la clave primaria).
    orden = (
        (RemisionAliada.vence_en, RemisionAliada.id)
        if estado == "emitida"
        else (RemisionAliada.id.desc(),)
    )
    stmt = select(RemisionAliada).order_by(*orden).limit(500)
    if clinica_id:
        stmt = stmt.where(RemisionAliada.clinica_id == clinica_id)
    if familia_id:
        stmt = stmt.where(RemisionAliada.familia_id == familia_id)
    if servicio_id:
        stmt = stmt.where(RemisionAliada.servicio_id == servicio_id)
    if estado:
        stmt = stmt.where(RemisionAliada.estado == estado)
    lista = list(await db.scalars(stmt))
    nombres = await db.run_sync(service.quienes, lista)
    return [RemisionRead.model_validate(r).model_copy(update=nombres[r.id]) for r in lista]


@router.get("/remisiones/recuentos", response_model=RecuentosRemisiones, dependencies=[ATENCION])
async def recuentos(db: DbSession, clinica_id: UUID | None = None) -> dict[str, int]:
    return await db.run_sync(service.recuentos, clinica_id)


@router.post("/remisiones/{remision_id}/anulacion", response_model=RemisionRead)
async def anular(
    db: DbSession, usuario: Atencion, remision_id: UUID, data: AnulacionIn
) -> RemisionAliada:
    remision = await db.run_sync(service.obtener_remision, remision_id)
    return await db.run_sync(service.anular, remision, data.motivo, usuario.id)


# --- 6.22 Acceso de la clinica aliada ----------------------------------------------------


def _clinica(usuario: Usuario) -> UUID:
    if usuario.clinica_aliada_id is None:
        raise Prohibido("El usuario no esta asociado a una clinica aliada")
    return usuario.clinica_aliada_id


@router.get("/mi-clinica", response_model=MiClinica)
async def mi_clinica(db: DbSession, usuario: Aliada) -> ClinicaAliada:
    """En que clinica esta quien ingresa (R3-ALI-01)."""
    return await db.run_sync(service.mi_clinica, _clinica(usuario))


@router.get("/mi-clinica/atendidas", response_model=AtendidasAliada)
async def atendidas(db: DbSession, usuario: Aliada, desde: date, hasta: date) -> dict[str, Any]:
    """Lo que la clinica reporto en el periodo y lo que cubrio TIMU, para cuadrar la
    liquidacion (R3-ALI-01)."""
    return await db.run_sync(service.atendidas, _clinica(usuario), desde, hasta)


@router.get("/mi-clinica/remisiones/{codigo}", response_model=RemisionVistaAliada)
async def validar_remision(db: DbSession, usuario: Aliada, codigo: str) -> dict[str, Any]:
    """La aliada valida el beneficio con el codigo que presenta la familia."""
    return await db.run_sync(service.vista_aliada, codigo, _clinica(usuario))


@router.get("/mi-clinica/remisiones/{codigo}/cobertura", response_model=CoberturaAliada)
async def cobertura(
    db: DbSession, usuario: Aliada, codigo: str, valor_atencion: Annotated[Decimal, Query(gt=0)]
) -> dict[str, Any]:
    """Lo que cubre TIMU de un valor y lo que paga la familia, antes de reportar (R3-ALI-01)."""
    return await db.run_sync(service.cobertura_de, codigo, _clinica(usuario), valor_atencion)


@router.post("/mi-clinica/remisiones/{codigo}/atencion", response_model=RemisionVistaAliada)
async def reportar_atencion(
    db: DbSession, usuario: Aliada, codigo: str, data: AtencionIn
) -> dict[str, Any]:
    clinica_id = _clinica(usuario)
    await db.run_sync(
        lambda s: service.reportar_atencion(
            s,
            codigo,
            clinica_id,
            fecha=data.fecha,
            valor_atencion=data.valor_atencion,
            resumen=data.resumen,
            usuario_id=usuario.id,
        )
    )
    return await db.run_sync(service.vista_aliada, codigo, clinica_id)


# --- 6.22 Liquidacion --------------------------------------------------------------------


@router.get("/liquidacion", dependencies=[GERENCIA_Y_ADMINISTRACION], response_model=None)
async def liquidacion(
    db: DbSession,
    desde: date,
    hasta: date,
    clinica_id: UUID | None = None,
    formato: str = "json",
) -> list[dict[str, Any]] | Response:
    filas = await db.run_sync(service.liquidacion, desde, hasta, clinica_id)
    if formato != "csv":
        return filas
    salida = io.StringIO()
    escritor = csv.writer(salida)
    escritor.writerow(
        [
            "clinica",
            "nit",
            "codigo",
            "fecha_atencion",
            "beneficio",
            "valor_atencion",
            "valor_cubierto",
        ]
    )
    for fila in filas:
        for d in fila["detalle"]:
            escritor.writerow(
                [
                    fila["clinica"],
                    fila["nit"] or "",
                    d["codigo"],
                    d["fecha_atencion"],
                    d["beneficio"],
                    d["valor_atencion"],
                    d["valor_cubierto"],
                ]
            )
        escritor.writerow(
            [
                fila["clinica"],
                fila["nit"] or "",
                "TOTAL",
                "",
                f"{fila['atenciones']} atenciones",
                fila["valor_atenciones"],
                fila["saldo_a_pagar"],
            ]
        )
    return Response(
        salida.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="liquidacion-{desde}-{hasta}.csv"'},
    )
