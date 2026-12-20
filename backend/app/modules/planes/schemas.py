"""Schemas de planes que usan otros dominios: el registro en linea muestra tarifas y cotiza
con el mismo formato que el panel."""

from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.core.enums import ColorPlan, Periodicidad
from app.modules.planes.service import Cotizacion


class TarifaRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    peludos: int
    valor: Decimal


class TarifaPeriodicidadRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    periodicidad: Periodicidad
    valor: Decimal


class PeludoCotizadoRead(BaseModel):
    especie: str
    plan_id: UUID
    plan_nombre: str
    valor_mensual: Decimal


class CotizacionRead(BaseModel):
    """Lo que pagaria la afiliacion con cada periodicidad. `valor_periodo` es lo que cobra
    cada cuota; `ahorro`, lo que se ahorra frente a pagar el mensual por los mismos meses."""

    periodicidad: Periodicidad
    meses: int
    tarifa_de: int = Field(description="Peludos cuya tarifa se aplica (de 1 a 4)")
    peludos: list[PeludoCotizadoRead]
    valor_mensual: Decimal
    valor_periodo: Decimal
    descuento: bool
    ahorro: Decimal


def cotizacion_read(c: Cotizacion) -> CotizacionRead:
    return CotizacionRead(
        periodicidad=Periodicidad(c.periodicidad),
        meses=c.meses,
        tarifa_de=c.tarifa_de,
        peludos=[
            PeludoCotizadoRead(
                especie=p.especie,
                plan_id=p.plan.id,
                plan_nombre=p.plan.nombre,
                valor_mensual=p.valor_mensual,
            )
            for p in c.peludos
        ],
        valor_mensual=c.valor_mensual,
        valor_periodo=c.valor_periodo,
        descuento=c.descuento,
        ahorro=c.ahorro,
    )


class BeneficioPublico(BaseModel):
    """Lo que da el plan, con sus condiciones dichas en palabras
    (`texto`: «1 al mes», «Sin tope de usos · cubre el 40 %»), para que quien se afilia no tenga
    que interpretar cupos ni porcentajes."""

    beneficio_codigo: str
    nombre: str
    # Como se presta: las modalidades de los tipos de servicio activos que lo gastan (la consulta
    # medica, en casa, en la clinica y en una aliada).
    modalidades: list[str]
    cupo: int | None
    periodo_cupo: str
    cobertura_pct: int
    copago: Decimal
    tope_episodio: Decimal | None
    texto: str
    # Desde cuando aplica, en palabras («Desde los 30 días»), y su detalle: R3-PUB-04.
    carencia: str | None
    detalle: str | None


class AdicionalPublico(BaseModel):
    """Lo que el plan da sin ser un tipo de servicio que se agenda (R3-PUB-04): el servicio
    funebre, el desparasitante externo, los beneficios de terceros."""

    nombre: str
    cubre: str
    detalle: str | None
    carencia: str | None
    tercero: bool


class PlanPublico(BaseModel):
    """Lo que ve quien se afilia, o la familia que suma un peludo: precios, especies y
    beneficios, sin datos internos."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    codigo: str
    nombre: str
    descripcion: str | None
    especies: list[str]
    color: ColorPlan
    tarifas: list[TarifaRead]
    tarifas_periodicidad: list[TarifaPeriodicidadRead]
    beneficios: list[BeneficioPublico]
    adicionales: list[AdicionalPublico]
    carencia: str | None
    exclusiones: str | None
    terminos_url: str | None
