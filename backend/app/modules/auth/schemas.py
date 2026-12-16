from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator

from app.core.enums import Rol
from app.core.validaciones import TelefonoCO

# Los que no se combinan con otro (SOLOS en app/core/database.py y ck_usuarios_perfiles_solos).
PERFILES_SOLOS = frozenset({Rol.ADMIN, Rol.FAMILIA, Rol.ALIADA})


def validar_perfiles(rol: Rol, perfiles: list[Rol]) -> None:
    """12-09: el principal esta entre los perfiles, sin repetidos, y los solos van solos."""
    if rol not in perfiles:
        raise ValueError("El perfil principal tiene que ser uno de sus perfiles")
    if len(set(perfiles)) != len(perfiles):
        raise ValueError("Un perfil repetido")
    if len(perfiles) > 1 and PERFILES_SOLOS & set(perfiles):
        raise ValueError("El administrador, la familia y la aliada no llevan otro perfil")


class UsuarioCreate(BaseModel):
    email: EmailStr | None = None
    telefono: TelefonoCO | None = None
    nombre: str = Field(min_length=2, max_length=160)
    password: str = Field(min_length=8, max_length=128)
    # El principal; `perfiles` son todos los de la persona (sin ellos, solo el principal).
    rol: Rol = Rol.ADMINISTRACION
    perfiles: list[Rol] | None = Field(default=None, min_length=1, max_length=len(Rol))
    clinica_aliada_id: UUID | None = None

    @model_validator(mode="after")
    def _con_identificador(self) -> "UsuarioCreate":
        if not self.email and not self.telefono:
            raise ValueError("Se requiere email o telefono")
        if (self.rol == Rol.ALIADA) != (self.clinica_aliada_id is not None):
            raise ValueError("La clinica aliada se indica si y solo si el rol es aliada")
        if self.perfiles is None:
            self.perfiles = [self.rol]
        validar_perfiles(self.rol, self.perfiles)
        return self


class UsuarioUpdate(BaseModel):
    nombre: str | None = Field(default=None, min_length=2, max_length=160)
    rol: Rol | None = None
    perfiles: list[Rol] | None = Field(default=None, min_length=1, max_length=len(Rol))
    activo: bool | None = None


class RecuentosUsuarios(BaseModel):
    """Cuantos usuarios hay en cada vista de Administracion."""

    equipo: int
    aliadas: int
    familias: int
    inactivos: int


class UsuarioRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    # Al leer no se revalida (como FamiliaRead): un email guardado por SQL o que una version
    # nueva de email-validator pase a rechazar no puede dejar a la cuenta sin ingresar ni
    # tumbar el listado entero con un 500. Se valida al escribir (UsuarioCreate).
    email: str | None
    telefono: str | None
    nombre: str
    rol: Rol
    perfiles: list[Rol]
    activo: bool
    clinica_aliada_id: UUID | None = None


class MiembroEquipo(BaseModel):
    """Lo minimo para elegir a alguien del equipo (responsables de ruta, tareas): sin
    datos de contacto, porque lo ve cualquier perfil interno."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    nombre: str
    rol: Rol
    perfiles: list[Rol]


class Sesion(BaseModel):
    """Respuesta del login y de la renovacion. No lleva tokens: viajan en cookies httpOnly."""

    usuario: UsuarioRead


class RecuperarIn(BaseModel):
    identificador: str = Field(description="Email o telefono de la cuenta", max_length=255)
    # Unidad 8d-3: el canal que elige la persona; el enlace sale solo por ahi, si la cuenta lo
    # tiene. Sin el, el de antes: el correo si la cuenta lo tiene, si no WhatsApp.
    canal: Literal["correo", "whatsapp"] | None = None


class RestablecerIn(BaseModel):
    token: str
    password: str = Field(min_length=8, max_length=128)


class EnlaceIn(BaseModel):
    token: str = Field(max_length=255)


class EstadoEnlace(BaseModel):
    """Lo que la pantalla necesita para decir de entrada si el enlace sirve, sin gastarlo.
    El nombre de pila solo va con un enlace vigente: quien lo tiene ya tiene la credencial."""

    estado: Literal["vigente", "usado", "vencido", "invalido"]
    proposito: Literal["recuperacion", "activacion"] | None = None
    nombre: str | None = None
    expira_en: datetime | None = Field(
        default=None, description="Hasta cuando sirve un enlace vigente: la pantalla lo dice"
    )


class CodigoIn(BaseModel):
    telefono: str = Field(max_length=32)


class VerificacionCodigoIn(BaseModel):
    telefono: str = Field(max_length=32)
    codigo: str = Field(pattern=r"^\s*\d{6}\s*$")
