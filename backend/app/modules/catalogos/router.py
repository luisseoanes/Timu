"""Catalogos maestros: lectura para los formularios y administracion por codigo."""

from typing import Any, Literal

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select

from app.api.deps import TODOS, DbSession, requiere
from app.core.enums import ModoAtencion, Rol
from app.core.errores import Conflicto, NoEncontrado
from app.modules.catalogos import service
from app.modules.catalogos.models import (
    Ciudad,
    Especie,
    EsquemaPreventivo,
    TipoBeneficio,
    TipoServicioCatalogo,
)

router = APIRouter(prefix="/catalogos", tags=["catalogos"])

# Perfiles de cada ruta (Seccion 12, docs/perfiles-y-permisos.md).
ADMIN = Depends(requiere(Rol.ADMIN))
LECTURA = Depends(requiere(*TODOS))


class CiudadRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    codigo: str
    nombre: str
    departamento: str
    latitud: float | None
    longitud: float | None
    activa: bool
    modo_atencion: ModoAtencion
    a_la_clinica: bool


class ClinicaIn(BaseModel):
    a_la_clinica: bool


class BeneficioIn(BaseModel):
    beneficio_codigo: str = Field(min_length=1, max_length=40)


class ModoIn(BaseModel):
    modo_atencion: ModoAtencion


class ModoCambiado(BaseModel):
    """El modo nuevo y cuantas visitas en casa siguen agendadas alli: el cambio no las toca."""

    ciudad: CiudadRead
    visitas_en_casa_agendadas: int


class EspecieRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    codigo: str
    nombre: str
    activa: bool


class CampoOpcional(BaseModel):
    campo: str
    nombre: str = Field(description="Como se rotula el campo")
    numerico: bool = False


class PasoTipoRead(BaseModel):
    """Paso de la atencion (6.5): el panel arma con esto el formulario de cada paso."""

    codigo: str
    nombre: str
    obligatorio: bool = True
    campos: list[str] = []
    opcionales: list[CampoOpcional] = Field(
        default=[], description="Campos que el paso acepta sin exigirlos, como el peso"
    )
    lo_registra_la_consulta: bool = Field(description="La consulta clinica firmada lo registra")

    @model_validator(mode="before")
    @classmethod
    def _segun_la_consulta(cls, paso: Any) -> Any:
        # El paso del catalogo no lo guarda: lo dice clinica, que es quien lo llena.
        if isinstance(paso, dict):
            paso = {
                **paso,
                "lo_registra_la_consulta": service.lo_registra_la_consulta(paso.get("campos", [])),
            }
        return paso


class TipoBeneficioRead(BaseModel):
    """Lo que un plan da y se gasta (6.5-06)."""

    model_config = ConfigDict(from_attributes=True)
    codigo: str
    nombre: str


class TipoServicioRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    codigo: str
    nombre: str
    modalidad: str
    duracion_min: int
    # 6.5-06 Que beneficio del plan gasta (unidad 72b).
    beneficio_codigo: str
    # 6.5-11 Que autorizaciones pide (unidad 7): la del profesional y la de la familia.
    requiere_autorizacion: bool
    autorizacion_familia: bool
    activo: bool
    pasos: list[PasoTipoRead] = []


class EsquemaPreventivoRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    codigo: str
    especie_codigo: str
    tipo: str
    nombre: str
    edad_minima_semanas: int
    dosis_iniciales: int
    intervalo_inicial_dias: int
    intervalo_refuerzo_dias: int | None
    requiere_autorizacion: bool
    activo: bool


class EsquemaPreventivoIn(BaseModel):
    """6.8 Esquema administrado como dato: un esquema nuevo aplica a las mascotas que
    se calendaricen despues, sin desplegar codigo."""

    codigo: str = Field(pattern=r"^[a-z0-9_]{3,40}$")
    especie_codigo: str
    tipo: Literal["vacuna", "desparasitacion_interna", "desparasitacion_externa"]
    nombre: str = Field(min_length=3, max_length=120)
    edad_minima_semanas: int = Field(default=0, ge=0, le=520)
    dosis_iniciales: int = Field(default=1, ge=1, le=10)
    intervalo_inicial_dias: int = Field(default=0, ge=0, le=365)
    intervalo_refuerzo_dias: int | None = Field(default=None, ge=1, le=1095)
    requiere_autorizacion: bool = True

    @model_validator(mode="after")
    def _serie_coherente(self) -> "EsquemaPreventivoIn":
        if self.dosis_iniciales > 1 and self.intervalo_inicial_dias == 0:
            raise ValueError("Una serie de varias dosis necesita intervalo entre dosis")
        return self


class EsquemaPreventivoUpdate(BaseModel):
    nombre: str | None = Field(default=None, min_length=3, max_length=120)
    edad_minima_semanas: int | None = Field(default=None, ge=0, le=520)
    dosis_iniciales: int | None = Field(default=None, ge=1, le=10)
    intervalo_inicial_dias: int | None = Field(default=None, ge=0, le=365)
    intervalo_refuerzo_dias: int | None = Field(default=None, ge=1, le=1095)
    requiere_autorizacion: bool | None = None


class Activacion(BaseModel):
    activo: bool


@router.get("/ciudades", response_model=list[CiudadRead], dependencies=[LECTURA])
async def ciudades(db: DbSession, incluir_inactivas: bool = False) -> list[Ciudad]:
    stmt = select(Ciudad).order_by(Ciudad.nombre)
    if not incluir_inactivas:
        stmt = stmt.where(Ciudad.activa.is_(True))
    return list(await db.scalars(stmt))


@router.get("/especies", response_model=list[EspecieRead], dependencies=[LECTURA])
async def especies(db: DbSession) -> list[Especie]:
    return list(await db.scalars(select(Especie).order_by(Especie.nombre)))


@router.get("/beneficios", response_model=list[TipoBeneficioRead], dependencies=[LECTURA])
async def beneficios(db: DbSession) -> list[TipoBeneficio]:
    return list(await db.scalars(select(TipoBeneficio).order_by(TipoBeneficio.nombre)))


@router.get("/tipos-servicio", response_model=list[TipoServicioRead], dependencies=[LECTURA])
async def tipos_servicio(db: DbSession, modalidad: str | None = None) -> list[TipoServicioCatalogo]:
    stmt = select(TipoServicioCatalogo).order_by(TipoServicioCatalogo.nombre)
    if modalidad:
        stmt = stmt.where(TipoServicioCatalogo.modalidad == modalidad)
    return list(await db.scalars(stmt))


@router.get(
    "/esquemas-preventivos", response_model=list[EsquemaPreventivoRead], dependencies=[LECTURA]
)
async def esquemas_preventivos(
    db: DbSession, especie: str | None = None
) -> list[EsquemaPreventivo]:
    stmt = select(EsquemaPreventivo).order_by(
        EsquemaPreventivo.especie_codigo, EsquemaPreventivo.codigo
    )
    if especie:
        stmt = stmt.where(EsquemaPreventivo.especie_codigo == especie)
    return list(await db.scalars(stmt))


@router.post(
    "/esquemas-preventivos",
    response_model=EsquemaPreventivoRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[ADMIN],
)
async def crear_esquema(db: DbSession, data: EsquemaPreventivoIn) -> EsquemaPreventivo:
    if await db.scalar(select(EsquemaPreventivo.id).where(EsquemaPreventivo.codigo == data.codigo)):
        raise Conflicto(f"Ya existe el esquema {data.codigo}")
    if not await db.scalar(select(Especie.id).where(Especie.codigo == data.especie_codigo)):
        raise NoEncontrado(f"Especie {data.especie_codigo} inexistente")
    esquema = EsquemaPreventivo(**data.model_dump())
    db.add(esquema)
    await db.flush()
    return esquema


@router.patch(
    "/esquemas-preventivos/{codigo}", response_model=EsquemaPreventivoRead, dependencies=[ADMIN]
)
async def editar_esquema(
    db: DbSession, codigo: str, data: EsquemaPreventivoUpdate
) -> EsquemaPreventivo:
    """Los cambios aplican a los proximos calculos; lo ya programado no se reescribe."""
    esquema = await db.scalar(select(EsquemaPreventivo).where(EsquemaPreventivo.codigo == codigo))
    if esquema is None:
        raise NoEncontrado(f"Esquema {codigo} inexistente")
    for campo, valor in data.model_dump(exclude_unset=True).items():
        setattr(esquema, campo, valor)
    await db.flush()
    return esquema


@router.patch("/ciudades/{codigo}/modo", response_model=ModoCambiado, dependencies=[ADMIN])
async def cambiar_modo(db: DbSession, codigo: str, data: ModoIn) -> ModoCambiado:
    """6.5 Donde va TIMU a casa (respuesta 63, unidad 70). Lo ya agendado sigue: Administracion
    ve cuantas visitas en casa quedan, para que Administracion decida (decidido el 2026-12-06)."""
    ciudad, quedan = await db.run_sync(service.cambiar_modo, codigo, data.modo_atencion)
    return ModoCambiado(ciudad=CiudadRead.model_validate(ciudad), visitas_en_casa_agendadas=quedan)


@router.patch(
    "/tipos-servicio/{codigo}/beneficio", response_model=TipoServicioRead, dependencies=[ADMIN]
)
async def cambiar_beneficio(db: DbSession, codigo: str, data: BeneficioIn) -> TipoServicioCatalogo:
    """6.5-06 Que beneficio del plan gasta el tipo (unidad 72b). El cupo se cuenta asi desde ya,
    tambien con lo agendado en el periodo."""
    return await db.run_sync(service.cambiar_beneficio, codigo, data.beneficio_codigo)


@router.patch("/ciudades/{codigo}/clinica", response_model=CiudadRead, dependencies=[ADMIN])
async def cambiar_clinica(db: DbSession, codigo: str, data: ClinicaIn) -> Ciudad:
    """6.5 Si las familias del municipio van a la clinica de TIMU: su consulta en la clinica se
    agenda con la agenda de la clinica. Lo ya agendado sigue."""
    return await db.run_sync(service.cambiar_clinica, codigo, data.a_la_clinica)


_ACTIVABLES: dict[str, tuple[type[Any], str]] = {
    "ciudades": (Ciudad, "activa"),
    "especies": (Especie, "activa"),
    "tipos-servicio": (TipoServicioCatalogo, "activo"),
    "esquemas-preventivos": (EsquemaPreventivo, "activo"),
}


@router.patch("/{catalogo}/{codigo}/activo", dependencies=[ADMIN])
async def activar(db: DbSession, catalogo: str, codigo: str, data: Activacion) -> dict[str, Any]:
    """Los catalogos no se borran (hay registros que los referencian): se desactivan."""
    if catalogo not in _ACTIVABLES:
        raise NoEncontrado("Catalogo inexistente")
    modelo, campo = _ACTIVABLES[catalogo]
    obj = await db.scalar(select(modelo).where(modelo.codigo == codigo))
    if obj is None:
        raise NoEncontrado("Registro no encontrado")
    setattr(obj, campo, data.activo)
    return {"codigo": codigo, campo: data.activo}


@router.post("/cargar", dependencies=[ADMIN])
async def cargar(db: DbSession) -> dict[str, dict[str, int]]:
    """Carga o actualiza los datos iniciales. Repetible: no duplica."""
    return await db.run_sync(service.cargar)
