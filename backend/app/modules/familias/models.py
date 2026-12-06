from datetime import date, datetime
from uuid import UUID

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    and_,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.auditoria import Auditable
from app.core.database import Base, EnumDb, TimestampMixin, UUIDMixin
from app.core.enums import EstadoAfiliacion, GeoPrecision, SexoMascota
from app.core.validaciones import TipoDocumento
from app.modules.archivos import service as archivos
from app.modules.archivos.models import Archivo


class Familia(Base, UUIDMixin, TimestampMixin, Auditable):
    """6.1 Gestion de familias. Titular + contacto + ubicacion (usada por rutas 6.7)."""

    __tablename__ = "familias"
    __checks__ = {
        "telefono_formato": "telefono ~ '^\\+[1-9][0-9]{7,14}$'",
        "email_formato": "email IS NULL OR email ~ '^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$'",
        "titular_no_vacio": "btrim(titular_nombre) <> ''",
        "barrio_no_vacio": "btrim(barrio) <> ''",
        "documento_formato": "documento ~ '^[0-9A-Z]+$'",
        "latitud_rango": "latitud IS NULL OR latitud BETWEEN -90 AND 90",
        "longitud_rango": "longitud IS NULL OR longitud BETWEEN -180 AND 180",
        "coordenadas_juntas": "(latitud IS NULL) = (longitud IS NULL)",
        "baja_cancelada": "dada_de_baja_en IS NULL OR estado = 'cancelada'",
    }
    __unicos__ = {
        "usuario_portal": (["usuario_portal_id"], None),
    }
    # Una familia se ata a si misma: el portal solo ve su propia ficha (ver core/scope.py).
    __columna_familia__ = "id"
    __table_args__ = (UniqueConstraint("tipo_documento", "documento"),)

    titular_nombre: Mapped[str] = mapped_column(String(160))
    tipo_documento: Mapped[str] = mapped_column(EnumDb(TipoDocumento), default="CC")
    documento: Mapped[str] = mapped_column(String(32), index=True)
    email: Mapped[str | None] = mapped_column(String(255), index=True)
    telefono: Mapped[str] = mapped_column(String(32), index=True)
    ciudad: Mapped[str] = mapped_column(
        String(80), ForeignKey("ciudades.nombre", onupdate="CASCADE"), index=True
    )
    # 6.1 Zona/sector: el barrio, texto libre y obligatorio. El complemento (torre,
    # apartamento, indicaciones) es opcional y no se mezcla con las notas internas.
    barrio: Mapped[str] = mapped_column(String(120))
    direccion: Mapped[str | None] = mapped_column(String(255))
    complemento: Mapped[str | None] = mapped_column(String(255))
    latitud: Mapped[float | None] = mapped_column()
    longitud: Mapped[float | None] = mapped_column()
    # direccion | ciudad (aproximada) | manual
    geo_precision: Mapped[str | None] = mapped_column(EnumDb(GeoPrecision))
    estado: Mapped[EstadoAfiliacion] = mapped_column(
        EnumDb(EstadoAfiliacion), default=EstadoAfiliacion.PROSPECTO, index=True
    )
    origen: Mapped[str] = mapped_column(String(32), default="panel")  # panel | formulario | ...
    notas: Mapped[str | None] = mapped_column(Text)
    dada_de_baja_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    motivo_baja: Mapped[str | None] = mapped_column(String(255))
    # Unidad 66 (respuesta 52 de TIMU): su registro en linea espera la aprobacion de Comercial.
    # Lo leen el portal (la afiliacion en revision) y la ficha del panel (aprobarla).
    por_aprobar_desde: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Unidad 64 (respuestas 48 y 59 de TIMU): tras pagar estando congelada, cuando vuelve la
    # cobertura. Lo escribe cartera, que guarda la historia en `periodos_sin_cobertura`; la ficha
    # del panel lo dice mientras no ha llegado (la familia ya figura activa).
    cobertura_vuelve: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Habeas data (Ley 1581): los datos personales se sustituyen con la funcion
    # anonimizar_familia() de la base. Las filas se conservan; nada se borra.
    anonimizada_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    usuario_portal_id: Mapped[UUID | None] = mapped_column(ForeignKey("usuarios.id"))

    mascotas: Mapped[list["Mascota"]] = relationship(
        back_populates="familia",
        cascade="save-update, merge",
        lazy="selectin",
        order_by="Mascota.created_at",
    )
    # Solo los vigentes: los dados de baja se conservan, pero no son contactos de la familia.
    contactos: Mapped[list["ContactoFamilia"]] = relationship(
        primaryjoin=lambda: and_(
            ContactoFamilia.familia_id == Familia.id, ContactoFamilia.activo.is_(True)
        ),
        viewonly=True,
        lazy="selectin",
        order_by=lambda: ContactoFamilia.posicion,
    )


class Mascota(Base, UUIDMixin, TimestampMixin, Auditable):
    """6.1 Gestion de mascotas. Ancla de historia clinica (6.14) y carnet digital (6.15)."""

    __tablename__ = "mascotas"
    __checks__ = {
        "nombre_no_vacio": "btrim(nombre) <> ''",
        "peso_positivo": "peso_kg IS NULL OR peso_kg > 0",
        "baja_coherente": "activa = (dada_de_baja_en IS NULL)",
    }
    # Destino de la clave compuesta de documentos_familia: la mascota de esa familia.
    __unicos__ = {"id_familia": (["id", "familia_id"], None)}
    __columna_familia__ = "familia_id"

    familia_id: Mapped[UUID] = mapped_column(
        ForeignKey("familias.id", ondelete="CASCADE"), index=True
    )
    nombre: Mapped[str] = mapped_column(String(120))
    especie: Mapped[str] = mapped_column(
        String(40), ForeignKey("especies.codigo", onupdate="CASCADE"), index=True
    )
    raza: Mapped[str | None] = mapped_column(String(80))
    sexo: Mapped[str | None] = mapped_column(EnumDb(SexoMascota))
    fecha_nacimiento: Mapped[date | None] = mapped_column(Date)
    peso_kg: Mapped[float | None] = mapped_column()
    esterilizada: Mapped[bool | None] = mapped_column(Boolean)
    foto_archivo_id: Mapped[UUID | None] = mapped_column(ForeignKey("archivos.id"), index=True)
    activa: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    dada_de_baja_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    motivo_baja: Mapped[str | None] = mapped_column(String(255))

    familia: Mapped[Familia] = relationship(back_populates="mascotas")
    # Se carga con las mascotas: toda lectura de la familia (ficha, listado, portal) trae
    # la URL firmada de cada foto sin una consulta por mascota.
    foto: Mapped[Archivo | None] = relationship(lazy="selectin", viewonly=True)

    @property
    def foto_url(self) -> str | None:
        """URL firmada y temporal de la foto; nunca la clave del almacenamiento."""
        return archivos.url(self.foto) if self.foto and not self.foto.purgado_en else None


class ContactoFamilia(Base, UUIDMixin, TimestampMixin, Auditable):
    """6.1 Contactos adicionales de la familia: solo para consulta del equipo. No tienen acceso
    a la plataforma ni reciben sus mensajes.

    Como mucho tres vigentes: cada uno ocupa una posicion del 1 al 3, unica entre los
    vigentes, asi que la base rechaza el cuarto aunque lleguen dos altas a la vez. Darlo de
    baja lo marca y libera su posicion; nada se borra.
    """

    __tablename__ = "contactos_familia"
    __checks__ = {
        "posicion_rango": "posicion BETWEEN 1 AND 3",
        "nombre_no_vacio": "btrim(nombre) <> ''",
        "telefono_formato": "telefono ~ '^\\+[1-9][0-9]{7,14}$'",
        "email_formato": "email IS NULL OR email ~ '^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$'",
        "baja_coherente": "activo = (dado_de_baja_en IS NULL)",
    }
    __unicos__ = {"posicion_vigente": (["familia_id", "posicion"], "activo")}
    __columna_familia__ = "familia_id"

    familia_id: Mapped[UUID] = mapped_column(ForeignKey("familias.id"), index=True)
    posicion: Mapped[int] = mapped_column(Integer)
    nombre: Mapped[str] = mapped_column(String(160))
    telefono: Mapped[str] = mapped_column(String(32))
    relacion: Mapped[str | None] = mapped_column(String(60))
    email: Mapped[str | None] = mapped_column(String(255))
    activo: Mapped[bool] = mapped_column(Boolean, default=True)
    dado_de_baja_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
