from datetime import datetime
from enum import StrEnum, nonmember
from uuid import UUID

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, EnumDb, JSONTipo, TimestampMixin, UUIDMixin
from app.core.enums import (
    CanalComunicacion,
    CategoriaPlantilla,
    DireccionMensaje,
    EstadoAprobacionPlantilla,
    LineaWhatsApp,
)
from app.core.plantillas import botones_de
from app.modules.archivos import service as archivos
from app.modules.archivos.models import Archivo


class EstadoMensaje(StrEnum):
    ENCOLADO = "encolado"
    ENVIADO = "enviado"
    ENTREGADO = "entregado"
    LEIDO = "leido"
    FALLIDO = "fallido"
    RECIBIDO = "recibido"  # entrante
    OMITIDO = "omitido"  # destinatario dado de baja de envios masivos
    # Unidad 8d-3: no salio porque falta el numero de WhatsApp o el servidor de correo. Antes
    # quedaba «enviado» y nadie lo distinguia de lo que si salio (IB-37, IB-38). Al final,
    # como lo anade la migracion 0089 (`ADD VALUE`).
    SIN_CONFIGURAR = "sin_configurar"

    # Orden de avance: un estado de entrega atrasado no retrocede el mensaje.
    ORDEN = nonmember({ENCOLADO: 0, ENVIADO: 1, ENTREGADO: 2, LEIDO: 3})


class Mensaje(Base, UUIDMixin, TimestampMixin):
    """6.18 / 6.19 Trazabilidad de cada mensaje enviado o recibido (WhatsApp, email)."""

    __tablename__ = "mensajes"
    __checks__ = {
        "intentos_no_negativos": "intentos >= 0",
        # Todo WhatsApp sale o llega por uno de los dos numeros de TIMU; un correo, por ninguno.
        "linea_solo_whatsapp": "(canal = 'whatsapp') = (linea IS NOT NULL)",
    }
    __columna_familia__ = "familia_id"
    # El buscador de Mensajes (texto libre en el mensaje o el numero, y fechas): sin estos
    # indices recorreria la tabla entera, que crece con cada envio (migracion 0059).
    __table_args__ = (
        Index(
            "ix_mensajes_contenido_trgm",
            "contenido",
            postgresql_using="gin",
            postgresql_ops={"contenido": "gin_trgm_ops"},
        ),
        Index(
            "ix_mensajes_destino_trgm",
            "destino",
            postgresql_using="gin",
            postgresql_ops={"destino": "gin_trgm_ops"},
        ),
        Index("ix_mensajes_created_at", "created_at"),
    )

    familia_id: Mapped[UUID | None] = mapped_column(ForeignKey("familias.id"), index=True)
    canal: Mapped[str] = mapped_column(EnumDb(CanalComunicacion), default="whatsapp", index=True)
    # El numero de TIMU por el que sale o llega (unidad 63f); en un correo, ninguno.
    linea: Mapped[str | None] = mapped_column(EnumDb(LineaWhatsApp))
    direccion: Mapped[str] = mapped_column(EnumDb(DireccionMensaje), default="saliente")
    destino: Mapped[str | None] = mapped_column(String(255), index=True)
    plantilla: Mapped[str | None] = mapped_column(String(120))
    variables: Mapped[list[str]] = mapped_column(JSONTipo, default=list)
    asunto: Mapped[str | None] = mapped_column(String(255))
    contenido: Mapped[str | None] = mapped_column(Text)
    estado: Mapped[str] = mapped_column(
        EnumDb(EstadoMensaje), default=EstadoMensaje.ENCOLADO, index=True
    )
    id_externo: Mapped[str | None] = mapped_column(String(120), index=True)
    intentos: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str | None] = mapped_column(Text)
    masivo: Mapped[bool] = mapped_column(Boolean, default=False)
    enviado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    entregado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    leido_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    campana_id: Mapped[UUID | None] = mapped_column(ForeignKey("campanas.id"), index=True)
    # La foto, el audio, el video o el PDF que llego con el mensaje (unidad 63e), una vez
    # descargado de 360dialog. Si no se pudo guardar, `error` dice por que.
    archivo_id: Mapped[UUID | None] = mapped_column(ForeignKey("archivos.id"), index=True)
    # Se carga con los mensajes: la traza trae la URL firmada de cada archivo sin una consulta
    # por mensaje (unidad 63e-2).
    archivo: Mapped[Archivo | None] = relationship(lazy="selectin", viewonly=True)

    @property
    def archivo_tipo(self) -> str | None:
        return self.archivo.content_type if self.archivo else None

    @property
    def archivo_url(self) -> str | None:
        """URL firmada y temporal del archivo; nunca la clave. Purgado, ninguna."""
        if self.archivo is None or self.archivo.purgado_en:
            return None
        return archivos.url(self.archivo)


class PlantillaWhatsApp(Base, UUIDMixin, TimestampMixin):
    """6.19 Plantilla registrada en Meta. Cada cambio de texto es una version nueva,
    porque Meta vuelve a revisarla; solo la version aprobada y activa se usa para enviar."""

    __tablename__ = "plantillas_whatsapp"
    __checks__ = {
        "version_minimo": "version >= 1",
        "activa_aprobada": "NOT activa OR estado_aprobacion = 'aprobada'",
        "idioma_formato": "idioma ~ '^[a-z]{2}(_[A-Z]{2})?$'",
    }
    __unicos__ = {
        "activa": (["nombre", "idioma"], "activa"),
    }
    __table_args__ = (UniqueConstraint("nombre", "idioma", "version"),)

    nombre: Mapped[str] = mapped_column(String(120), index=True)
    # Como la llama el equipo («Aviso de mora»); `nombre` es el codigo con que se registra en Meta.
    titulo: Mapped[str | None] = mapped_column(String(120))
    idioma: Mapped[str] = mapped_column(String(10), default="es")
    version: Mapped[int] = mapped_column(Integer, default=1)
    categoria: Mapped[str] = mapped_column(EnumDb(CategoriaPlantilla), default="utility")
    cuerpo: Mapped[str] = mapped_column(Text)
    variables: Mapped[list[str]] = mapped_column(JSONTipo, default=list)
    estado_aprobacion: Mapped[str] = mapped_column(
        EnumDb(EstadoAprobacionPlantilla), default="borrador"
    )
    activa: Mapped[bool] = mapped_column(Boolean, default=False)
    # Unidad 63: la plantilla en Meta (una por nombre e idioma; cada version nueva la edita), el
    # motivo con que la rechaza y un ejemplo por variable, que Meta pide para revisarla.
    id_externo: Mapped[str | None] = mapped_column(String(64))
    motivo_rechazo: Mapped[str | None] = mapped_column(Text)
    ejemplos: Mapped[list[str]] = mapped_column(
        JSONTipo, default=list, server_default=text("'[]'::jsonb")
    )

    @property
    def botones(self) -> list[str]:
        """Los que declara el codigo para la plantilla (unidad 9c): no se editan en el catalogo."""
        return list(botones_de(self.nombre))


class ConversacionWhatsApp(Base, UUIDMixin, TimestampMixin):
    """6.19 Ultimo mensaje entrante de una persona a cada numero de TIMU: define la ventana de 24
    horas, que Meta abre por numero de empresa (unidad 63f)."""

    __tablename__ = "conversaciones_whatsapp"
    __checks__ = {
        "telefono_formato": "telefono ~ '^\\+[1-9][0-9]{7,14}$'",
    }
    __unicos__ = {"telefono_linea": (["telefono", "linea"], None)}
    __columna_familia__ = "familia_id"

    telefono: Mapped[str] = mapped_column(String(32))
    linea: Mapped[str] = mapped_column(EnumDb(LineaWhatsApp))
    familia_id: Mapped[UUID | None] = mapped_column(ForeignKey("familias.id"), index=True)
    ultimo_entrante_en: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class BajaComunicaciones(Base, UUIDMixin, TimestampMixin):
    """6.19 Quien pidio no recibir mas envios masivos (campanas, promociones)."""

    __tablename__ = "bajas_comunicaciones"
    __unicos__ = {"destino_activa": (["destino"], "reactivada_en IS NULL")}

    destino: Mapped[str] = mapped_column(String(255), index=True)
    canal: Mapped[str] = mapped_column(EnumDb(CanalComunicacion), default="whatsapp")
    motivo: Mapped[str | None] = mapped_column(String(255))
    # Reactivar los envios cierra la baja en vez de borrarla: queda constancia de que la
    # persona pidio no recibir mensajes y de cuando se levanto.
    reactivada_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
