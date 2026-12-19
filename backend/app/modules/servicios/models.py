from datetime import date, datetime, time
from enum import StrEnum
from typing import Any
from uuid import UUID

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    Time,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.auditoria import Auditable
from app.core.database import Base, EnumDb, JSONTipo, TimestampMixin, UUIDMixin
from app.core.enums import EstadoServicio, MedioAutorizacion, TipoServicio


class Franja(Base, UUIDMixin, TimestampMixin, Auditable):
    """6.5 Disponibilidad semanal por ciudad y modalidad. `capacidad` = atenciones
    simultaneas posibles (profesionales o vehiculos disponibles en esa franja)."""

    __tablename__ = "franjas_agenda"
    __checks__ = {
        "dia_semana_rango": "dia_semana BETWEEN 0 AND 6",
        "horario": "hora_fin > hora_inicio",
        "capacidad_positiva": "capacidad > 0",
    }

    ciudad: Mapped[str] = mapped_column(
        String(80), ForeignKey("ciudades.nombre", onupdate="CASCADE"), index=True
    )
    modalidad: Mapped[str] = mapped_column(EnumDb(TipoServicio), index=True)
    dia_semana: Mapped[int] = mapped_column(Integer)  # 0 = lunes
    hora_inicio: Mapped[time] = mapped_column(Time)
    hora_fin: Mapped[time] = mapped_column(Time)
    capacidad: Mapped[int] = mapped_column(Integer, default=1)
    activa: Mapped[bool] = mapped_column(Boolean, default=True)


class BloqueoAgenda(Base, UUIDMixin, TimestampMixin):
    """Dias sin atencion (festivos, capacitaciones) por ciudad; ciudad vacia = todas."""

    __tablename__ = "bloqueos_agenda"

    fecha: Mapped[date] = mapped_column(Date, index=True)
    ciudad: Mapped[str | None] = mapped_column(
        String(80), ForeignKey("ciudades.nombre", onupdate="CASCADE"), index=True
    )
    modalidad: Mapped[str | None] = mapped_column(EnumDb(TipoServicio))
    motivo: Mapped[str] = mapped_column(String(160))


class Servicio(Base, UUIDMixin, TimestampMixin, Auditable):
    """6.5 / 6.10 Servicio agendado, con maquina de estados y disparadores de tareas."""

    __tablename__ = "servicios"
    __checks__ = {
        "horario": "termina_en IS NULL OR programado_para IS NULL OR termina_en > programado_para",
        "cancelado_con_motivo": "estado <> 'cancelado' OR motivo_estado IS NOT NULL",
        # Unidad 7: el no de una autorizacion dice por que, y la de la familia, por que medio.
        "no_autorizado_con_motivo": "estado::text <> 'no_autorizado' OR motivo_estado IS NOT NULL",
        "familia_autorizo_con_medio": (
            "familia_autorizo_en IS NULL OR familia_autorizo_medio IS NOT NULL"
        ),
        # Unidad 9b: lo confirmado dice cuando lo confirmo la familia y por que medio.
        "confirmado_con_medio": "confirmado_en IS NULL OR confirmado_medio IS NOT NULL",
        "confirmado_registrado": "estado::text <> 'confirmado' OR confirmado_en IS NOT NULL",
        "franja_de_llegada": (
            "(llegada_desde IS NULL) = (llegada_hasta IS NULL) AND"
            " (llegada_desde IS NULL OR llegada_hasta > llegada_desde)"
        ),
        # Unidad 8a: una solicitud dice quien la registro.
        "solicitud_con_quien": "canal IS NULL OR solicitado_por_id IS NOT NULL",
    }
    __columna_familia__ = "familia_id"

    familia_id: Mapped[UUID] = mapped_column(ForeignKey("familias.id"), index=True)
    mascota_id: Mapped[UUID | None] = mapped_column(ForeignKey("mascotas.id"), index=True)
    tipo_codigo: Mapped[str] = mapped_column(ForeignKey("tipos_servicio.codigo"), index=True)
    tipo: Mapped[TipoServicio] = mapped_column(EnumDb(TipoServicio), index=True)  # modalidad
    estado: Mapped[EstadoServicio] = mapped_column(
        EnumDb(EstadoServicio), default=EstadoServicio.SOLICITADO, index=True
    )
    ciudad: Mapped[str] = mapped_column(
        String(80), ForeignKey("ciudades.nombre", onupdate="CASCADE"), index=True
    )
    programado_para: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    termina_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    franja_id: Mapped[UUID | None] = mapped_column(ForeignKey("franjas_agenda.id"), index=True)
    profesional_id: Mapped[UUID | None] = mapped_column(ForeignKey("usuarios.id"), index=True)
    ruta_id: Mapped[UUID | None] = mapped_column(ForeignKey("rutas.id"), index=True)
    # 6.5-11 Las dos autorizaciones, copiadas del tipo al crearse (cambiar el catalogo no cambia
    # lo que ya existe). La del profesional: quien y cuando.
    requiere_autorizacion: Mapped[bool] = mapped_column(Boolean, default=False)
    autorizado: Mapped[bool] = mapped_column(Boolean, default=False)
    autorizado_por_id: Mapped[UUID | None] = mapped_column(ForeignKey("usuarios.id"), index=True)
    autorizado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # La de la familia: quien la registro, cuando y por que medio (unidad 7).
    pide_autorizacion_familia: Mapped[bool] = mapped_column(Boolean, default=False)
    familia_autorizo_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    familia_autorizo_por_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("usuarios.id"), index=True
    )
    familia_autorizo_medio: Mapped[str | None] = mapped_column(EnumDb(MedioAutorizacion))
    # 6.5-13 La familia confirmo la cita (unidad 9b): cuando, por que medio y quien lo registro
    # (la misma familia en el portal; vacio si lo hizo el boton de WhatsApp). Con otra fecha se
    # borra: lo que confirmo era la anterior.
    confirmado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    confirmado_por_id: Mapped[UUID | None] = mapped_column(ForeignKey("usuarios.id"), index=True)
    confirmado_medio: Mapped[str | None] = mapped_column(EnumDb(MedioAutorizacion))
    # El mensaje que se la pide (unidad 9c): cuando se encolo y cual es. Si no sale, la marca se
    # quita (`mensaje.no_salio`). Por el se sabe de que cita es el boton que toca la familia.
    aviso_confirmacion_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    aviso_confirmacion_mensaje_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("mensajes.id"), index=True
    )
    # Lo que se le dice a la familia de su visita en casa (unidad 9c, IB-24): entre que horas llega
    # y quien va. Lo pone la ruta, y se queda como constancia en la cita porque la familia no lee
    # ni las rutas ni los usuarios. Solo cambia si la llegada se sale de lo que se le dijo.
    llegada_desde: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    llegada_hasta: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    atiende_nombre: Mapped[str | None] = mapped_column(String(160))
    # Cuando se le escribio ESA franja. Vacia, la familia no la sabe, o sabe la anterior: se le
    # escribe la proxima vez que la ruta se mueva.
    franja_dicha_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # use_alter: pendientes tambien apunta a servicios (servicio_origen_id). Sin el, las dos
    # tablas no tienen orden de creacion y SQLAlchemy lo avisa
    # (test_los_modelos_se_ordenan_sin_ciclos).
    pendiente_origen_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("pendientes.id", use_alter=True), index=True
    )
    observaciones: Mapped[str | None] = mapped_column(Text)
    # Lo que la familia debe saber de su cita («Traer el carnet»), que ella lee en el portal. Las
    # observaciones no: mezclan notas del equipo y de la familia (unidad 9b).
    indicaciones: Mapped[str | None] = mapped_column(String(300))
    motivo_estado: Mapped[str | None] = mapped_column(String(255))
    # 6.5-03 La solicitud (problema de diseno 14, unidad 8a): por donde llego, quien la registro y
    # por que no era elegible el dia que se pidio (vacio si lo era). Lo que se agenda con su fecha
    # de una vez no los lleva.
    canal: Mapped[str | None] = mapped_column(EnumDb(MedioAutorizacion))
    solicitado_por_id: Mapped[UUID | None] = mapped_column(ForeignKey("usuarios.id"), index=True)
    motivos_solicitud: Mapped[list[str] | None] = mapped_column(JSONTipo)


class ServicioPaso(Base, UUIDMixin, TimestampMixin, Auditable):
    """6.5 Paso del flujo del tipo de servicio, completado en esta atencion."""

    __tablename__ = "servicio_pasos"
    __table_args__ = (UniqueConstraint("servicio_id", "paso_codigo"),)

    servicio_id: Mapped[UUID] = mapped_column(
        ForeignKey("servicios.id", ondelete="CASCADE"), index=True
    )
    paso_codigo: Mapped[str] = mapped_column(String(40))
    completado_por_id: Mapped[UUID | None] = mapped_column(ForeignKey("usuarios.id"), index=True)
    datos: Mapped[dict[str, Any]] = mapped_column(JSONTipo, default=dict)


class EstadoPendiente(StrEnum):
    PENDIENTE_AUTORIZACION = "pendiente_autorizacion"
    AUTORIZADO = "autorizado"
    EN_GESTION = "en_gestion"
    RESUELTO = "resuelto"
    # El mismo «No autorizado» que el servicio (problema de diseno 2; antes `rechazado`).
    NO_AUTORIZADO = "no_autorizado"


class EstadoDelServicio(Base, UUIDMixin):
    """6.5-14 y 8-16 La historia de estados de un servicio (problema de diseno 7, unidad 6b): una
    fila por cambio, desde que se crea. La escribe la base (`registrar_estado_servicio()`, como
    la auditoria), asi que ningun cambio se la salta, y no cambia una vez escrita. Alimenta la
    linea de tiempo y cuenta los reprogramados; un indicador no lee el JSON de la auditoria. El
    motivo no se copia: es texto libre, y la anonimizacion lo borra en el servicio."""

    __tablename__ = "historial_estados_servicio"
    __table_args__ = (Index("ix_historial_estados_servicio_hacia_en", "hacia", "en"),)

    servicio_id: Mapped[UUID] = mapped_column(ForeignKey("servicios.id"), index=True)
    # Vacio al crearse el servicio.
    desde: Mapped[str | None] = mapped_column(EnumDb(EstadoServicio))
    hacia: Mapped[str] = mapped_column(EnumDb(EstadoServicio))
    # Sin llave foranea, como la auditoria: el rastro sobrevive aunque el usuario se elimine.
    usuario_id: Mapped[UUID | None] = mapped_column(index=True)
    en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.clock_timestamp()
    )


class Pendiente(Base, UUIDMixin, TimestampMixin, Auditable):
    """6.6 Pendiente derivado de una atencion. Si requiere autorizacion, no avanza sin ella."""

    __tablename__ = "pendientes"
    __table_args__ = (Index("ix_pendientes_created_at", "created_at"),)

    servicio_origen_id: Mapped[UUID] = mapped_column(ForeignKey("servicios.id"), index=True)
    descripcion: Mapped[str] = mapped_column(Text)
    requiere_autorizacion: Mapped[bool] = mapped_column(Boolean, default=True)
    estado: Mapped[str] = mapped_column(
        EnumDb(EstadoPendiente), default=EstadoPendiente.PENDIENTE_AUTORIZACION, index=True
    )
    autorizado_por_id: Mapped[UUID | None] = mapped_column(ForeignKey("usuarios.id"), index=True)
    autorizado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    medio_autorizacion: Mapped[str | None] = mapped_column(EnumDb(MedioAutorizacion))
    resolucion: Mapped[str | None] = mapped_column(Text)
    resuelto_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
