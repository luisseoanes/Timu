from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import (
    ARRAY,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    event,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.auditoria import Auditable
from app.core.database import Base, EnumDb, JSONTipo, TimestampMixin, UUIDMixin
from app.core.enums import EstadoRemision, TipoAliada
from app.modules.aliadas import horario as horarios


class ClinicaAliada(Base, UUIDMixin, TimestampMixin, Auditable):
    """6.22 Clinica aliada: atiende lo que TIMU no hace en casa, con convenio por plan. Las que
    `en_portada` las muestra la portada publica en la red de TIMU (R3-PUB-04), en su `orden`."""

    __tablename__ = "clinicas_aliadas"
    __checks__ = {
        "orden_no_negativo": "orden_portada >= 0",
        "tipos_al_menos_uno": "cardinality(tipos) > 0",
        "tipos_sin_repetidos": "sin_repetidos(tipos)",
        # «Aliada», lo que no es ninguno de los demas, no acompana a otro.
        "tipos_otro_solo": "cardinality(tipos) = 1 OR NOT ('otro' = ANY (tipos::text[]))",
        "eliminada_inactiva": "eliminada_en IS NULL OR NOT activa",
    }
    # El NIT de una eliminada queda libre: si vuelve a la red, se registra de nuevo.
    __unicos__ = {"nit": (["nit"], "eliminada_en IS NULL")}

    nombre: Mapped[str] = mapped_column(String(160))
    nit: Mapped[str | None] = mapped_column(String(20))
    ciudad: Mapped[str] = mapped_column(
        String(80), ForeignKey("ciudades.nombre", onupdate="CASCADE"), index=True
    )
    direccion: Mapped[str | None] = mapped_column(String(255))
    # «Frente al parque»: aparte de la direccion, que es la que se busca en un mapa.
    como_llegar: Mapped[str | None] = mapped_column(String(255))
    # [{"numero": "+57…", "whatsapp": bool, "nota": str | None}], el principal primero.
    telefonos: Mapped[list[dict[str, Any]]] = mapped_column(JSONTipo, default=list)
    email: Mapped[str | None] = mapped_column(String(255))
    servicios: Mapped[str | None] = mapped_column(Text)  # especialidades
    activa: Mapped[bool] = mapped_column(Boolean, default=True)
    # Definitivo (`service.eliminar`): sale de todas las listas y se conserva por su historial.
    # `activa` es lo que se apaga por un tiempo.
    eliminada_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Todo lo que es, lo principal primero (peluqueria y tienda, por ejemplo).
    tipos: Mapped[list[TipoAliada]] = mapped_column(
        ARRAY(EnumDb(TipoAliada)), default=lambda: [TipoAliada.CLINICA]
    )
    # Donde atiende: en su sede, a domicilio, en los dos o en ninguno (un especialista que va a
    # donde lo llaman).
    tiene_sede: Mapped[bool] = mapped_column(Boolean, default=True)
    a_domicilio: Mapped[bool] = mapped_column(Boolean, default=False)
    # `HorarioAliada` (aliadas/horario.py), o nada si no se sabe.
    horario_semanal: Mapped[dict[str, Any] | None] = mapped_column(JSONTipo)
    # R3-PUB-04 Lo que dice de ella la portada.
    en_portada: Mapped[bool] = mapped_column(Boolean, default=False)
    barrio: Mapped[str | None] = mapped_column(String(120))
    presentacion: Mapped[str | None] = mapped_column(Text)
    orden_portada: Mapped[int] = mapped_column(Integer, default=0)
    # use_alter: cierra el ciclo usuarios -> clinicas_aliadas -> archivos -> usuarios (quien lo
    # subio). Sin el, no hay orden de creacion (test_los_modelos_se_ordenan_sin_ciclos).
    logo_archivo_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("archivos.id", use_alter=True), index=True
    )
    # Las de antes de la 0106, que nadie lee ya: `_de_antes` las deja al dia para la version
    # anterior mientras se despliega. Se borran en un despliegue posterior.
    tipo: Mapped[str] = mapped_column(EnumDb(TipoAliada), default=TipoAliada.CLINICA)
    telefono: Mapped[str | None] = mapped_column(String(32))
    horario: Mapped[str | None] = mapped_column(String(255))
    atiende_24h: Mapped[bool] = mapped_column(Boolean, default=False)


@event.listens_for(ClinicaAliada, "before_insert")
@event.listens_for(ClinicaAliada, "before_update")
def _de_antes(_mapper: Any, _conexion: Any, clinica: ClinicaAliada) -> None:
    # Antes del INSERT aun no estan los valores por defecto de lo que no se escribio.
    clinica.tipo = (clinica.tipos or [TipoAliada.CLINICA])[0]
    clinica.telefono = clinica.telefonos[0]["numero"][:32] if clinica.telefonos else None
    clinica.horario = (horarios.en_palabras(clinica.horario_semanal) or "")[:255] or None
    clinica.atiende_24h = horarios.es_24_horas(clinica.horario_semanal)


class ConvenioAliada(Base, UUIDMixin, TimestampMixin, Auditable):
    """6.22 Lo que la aliada cubre para un plan (o para todos, sin plan), con su
    tarifa y vigencia. La remision solo se emite contra un convenio vigente."""

    __tablename__ = "convenios_aliadas"
    __checks__ = {
        "cobertura_rango": "cobertura_pct BETWEEN 0 AND 100",
        "tarifa_no_negativa": "tarifa IS NULL OR tarifa >= 0",
        "tope_no_negativo": "tope_cubierto IS NULL OR tope_cubierto >= 0",
        "vigencia": "vigente_hasta IS NULL OR vigente_hasta >= vigente_desde",
    }

    clinica_id: Mapped[UUID] = mapped_column(ForeignKey("clinicas_aliadas.id"), index=True)
    plan_id: Mapped[UUID | None] = mapped_column(ForeignKey("planes.id"), index=True)
    beneficio: Mapped[str] = mapped_column(String(160))  # "Consulta especializada"
    cobertura_pct: Mapped[int] = mapped_column(Integer, default=100)
    tarifa: Mapped[Decimal] = mapped_column(Numeric(12, 2))  # valor convenido por atencion
    tope_cubierto: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    vigente_desde: Mapped[date] = mapped_column(Date)
    vigente_hasta: Mapped[date | None] = mapped_column(Date)
    activo: Mapped[bool] = mapped_column(Boolean, default=True)


class RemisionAliada(Base, UUIDMixin, TimestampMixin, Auditable):
    """6.22 Remision: se emite solo con plan vigente, cartera al dia y beneficio
    disponible. La aliada la valida con el codigo y reporta la atencion sobre ella."""

    __tablename__ = "remisiones_aliadas"
    __checks__ = {
        "cobertura_rango": "cobertura_pct BETWEEN 0 AND 100",
        "valores_no_negativos": (
            "(valor_cubierto IS NULL OR valor_cubierto >= 0) AND (tope_cubierto IS NULL"
            " OR tope_cubierto >= 0) AND (valor_atencion IS NULL OR valor_atencion >= 0)"
        ),
        "utilizada_reportada": (
            "estado <> 'utilizada' OR (fecha_atencion IS NOT NULL" " AND reportada_en IS NOT NULL)"
        ),
        "anulada_con_motivo": "estado <> 'anulada' OR motivo_anulacion IS NOT NULL",
        "vencida_sin_reporte": "estado::text <> 'vencida' OR reportada_en IS NULL",
    }
    __columna_familia__ = "familia_id"

    codigo: Mapped[str] = mapped_column(String(12), unique=True)
    clinica_id: Mapped[UUID] = mapped_column(ForeignKey("clinicas_aliadas.id"), index=True)
    convenio_id: Mapped[UUID] = mapped_column(ForeignKey("convenios_aliadas.id"), index=True)
    familia_id: Mapped[UUID] = mapped_column(ForeignKey("familias.id"), index=True)
    mascota_id: Mapped[UUID] = mapped_column(ForeignKey("mascotas.id"), index=True)
    servicio_id: Mapped[UUID] = mapped_column(ForeignKey("servicios.id"), index=True)
    motivo: Mapped[str] = mapped_column(Text)
    beneficio_aplicado: Mapped[str | None] = mapped_column(String(160))
    cobertura_pct: Mapped[int] = mapped_column(Integer)
    tope_cubierto: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    vence_en: Mapped[date] = mapped_column(Date)
    # emitida | utilizada | anulada | vencida
    estado: Mapped[str] = mapped_column(EnumDb(EstadoRemision), default="emitida", index=True)
    emitida_por_id: Mapped[UUID | None] = mapped_column(ForeignKey("usuarios.id"), index=True)
    # 6.22 Lo que reporta la aliada.
    fecha_atencion: Mapped[date | None] = mapped_column(Date, index=True)
    valor_atencion: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    valor_cubierto: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    resumen_atencion: Mapped[str | None] = mapped_column(Text)
    reportada_por_id: Mapped[UUID | None] = mapped_column(ForeignKey("usuarios.id"), index=True)
    reportada_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    motivo_anulacion: Mapped[str | None] = mapped_column(String(255))
