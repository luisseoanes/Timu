from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, Integer, String
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.core.auditoria import Auditable
from app.core.database import Base, EnumDb, TimestampMixin, UUIDMixin
from app.core.enums import PropositoToken, Rol


def _solo_el_principal(contexto: Any) -> list[str]:
    return [contexto.get_current_parameters().get("rol", Rol.ADMINISTRACION)]


class Usuario(Base, UUIDMixin, TimestampMixin, Auditable):
    """Usuario del panel operativo o del portal de familias (rol FAMILIA).

    Se identifica por email o por telefono: muchas familias solo tienen WhatsApp.
    """

    __tablename__ = "usuarios"
    __checks__ = {
        "aliada_con_clinica": "(rol = 'aliada') = (clinica_aliada_id IS NOT NULL)",
        "email_formato": "email IS NULL OR email ~ '^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$'",
        "telefono_formato": "telefono IS NULL OR telefono ~ '^\\+[1-9][0-9]{7,14}$'",
        "nombre_no_vacio": "btrim(nombre) <> ''",
        # 12-09 (unidad 59): la persona tiene todos sus perfiles; `rol` es el principal.
        "perfiles_con_principal": "rol = ANY (perfiles)",
        "perfiles_sin_repetidos": "sin_repetidos(perfiles)",
        # Como SOLOS en app/core/database.py: el Administrador de la plataforma no ve nada
        # operativo, y la familia y la aliada solo sus filas.
        "perfiles_solos": (
            "cardinality(perfiles) = 1"
            " OR NOT (perfiles && ARRAY['admin', 'familia', 'aliada']::rol[])"
        ),
    }
    __table_args__ = (
        CheckConstraint("email IS NOT NULL OR telefono IS NOT NULL", name="con_identificador"),
        # Las vistas de Administracion (equipo, aliadas, familias, inactivos) y sus recuentos:
        # la tabla crece con cada familia que entra al portal.
        Index("ix_usuarios_rol_activo", "rol", "activo"),
        # Quien lleva un perfil (`perfiles @> ARRAY[...]`): responsables, reparto comercial.
        Index("ix_usuarios_perfiles", "perfiles", postgresql_using="gin"),
    )

    email: Mapped[str | None] = mapped_column(String(255), unique=True, index=True)
    telefono: Mapped[str | None] = mapped_column(String(32), unique=True, index=True)
    nombre: Mapped[str] = mapped_column(String(160))
    hashed_password: Mapped[str] = mapped_column(String(255))
    # El perfil principal: abre su pestana del Inicio y su barra del celular.
    rol: Mapped[Rol] = mapped_column(EnumDb(Rol), default=Rol.ADMINISTRACION)
    # Todos sus perfiles, con el principal (respuesta 51: tres personas llevan Administracion y
    # ademas otra funcion). La base y los permisos le dan la union.
    perfiles: Mapped[list[Rol]] = mapped_column(ARRAY(EnumDb(Rol)), default=_solo_el_principal)
    activo: Mapped[bool] = mapped_column(Boolean, default=True)
    # 6.22 Solo para el rol aliada: la clinica cuyas remisiones puede ver.
    clinica_aliada_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("clinicas_aliadas.id"), index=True
    )

    def tiene(self, *roles: str) -> bool:
        """Si la persona lleva alguno de esos perfiles (12-09: la union de los suyos)."""
        return not set(roles).isdisjoint(self.perfiles)


class Sesion(Base, UUIDMixin, TimestampMixin):
    """Seccion 11 Sesion renovable. El refresh token solo se guarda como hash."""

    __tablename__ = "sesiones"

    usuario_id: Mapped[UUID] = mapped_column(
        ForeignKey("usuarios.id", ondelete="CASCADE"), index=True
    )
    refresh_hash: Mapped[str] = mapped_column(String(64), unique=True)
    # Hash del refresh ya rotado: si alguien lo vuelve a presentar, fue robado.
    refresh_hash_anterior: Mapped[str | None] = mapped_column(String(64), index=True)
    expira_en: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revocada_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ip: Mapped[str | None] = mapped_column(String(64))
    user_agent: Mapped[str | None] = mapped_column(String(255))


class TokenUsoUnico(Base, UUIDMixin, TimestampMixin):
    """Seccion 11 / Seccion 14 Enlaces de recuperacion y de activacion del portal."""

    __tablename__ = "tokens_uso_unico"
    __checks__ = {
        "intentos_no_negativos": "intentos >= 0",
    }

    usuario_id: Mapped[UUID] = mapped_column(
        ForeignKey("usuarios.id", ondelete="CASCADE"), index=True
    )
    proposito: Mapped[str] = mapped_column(
        EnumDb(PropositoToken)
    )  # recuperacion | activacion | codigo_ingreso
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expira_en: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    usado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Seccion 11 Intentos fallidos con un codigo de ingreso; al tope, el codigo se invalida.
    intentos: Mapped[int] = mapped_column(Integer, default=0)
