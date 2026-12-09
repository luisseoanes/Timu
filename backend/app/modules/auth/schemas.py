from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator

from app.core.enums import Rol
from app.core.validaciones import TelefonoCO


class UsuarioCreate(BaseModel):
    email: EmailStr | None = None
    telefono: TelefonoCO | None = None
    nombre: str = Field(min_length=2, max_length=160)
    password: str = Field(min_length=8, max_length=128)
    rol: Rol = Rol.ADMINISTRACION
    clinica_aliada_id: UUID | None = None

    @model_validator(mode="after")
    def _con_identificador(self) -> "UsuarioCreate":
        if not self.email and not self.telefono:
            raise ValueError("Se requiere email o telefono")
        if (self.rol == Rol.ALIADA) != (self.clinica_aliada_id is not None):
            raise ValueError("La clinica aliada se indica si y solo si el rol es aliada")
        return self


class UsuarioUpdate(BaseModel):
    nombre: str | None = Field(default=None, min_length=2, max_length=160)
    rol: Rol | None = None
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
    activo: bool
    clinica_aliada_id: UUID | None = None


class MiembroEquipo(BaseModel):
    """Lo minimo para elegir a alguien del equipo (responsables de ruta, tareas): sin
    datos de contacto, porque lo ve cualquier perfil interno."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    nombre: str
    rol: Rol


class Sesion(BaseModel):
    """Respuesta del login y de la renovacion. No lleva tokens: viajan en cookies httpOnly."""

    usuario: UsuarioRead


class RecuperarIn(BaseModel):
    identificador: str = Field(description="Email o telefono de la cuenta", max_length=255)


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
