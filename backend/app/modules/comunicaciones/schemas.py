import re
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.core.enums import LineaWhatsApp
from app.core.validaciones import TelefonoCO

EstadoAprobacion = Literal["borrador", "enviada", "aprobada", "rechazada", "pausada"]

# Los correos de activacion, restablecimiento y afiliacion llevan un token de un solo uso en el
# enlace, y la encuesta lo lleva en la ruta: quien leyera la traza podria usarlo antes que su
# destinatario.
_TOKEN_EN_ENLACE = re.compile(r"([?&]token=|/encuesta/)[^&/?\s]+")


class PlantillaCreate(BaseModel):
    nombre: str = Field(pattern=r"^[a-z0-9_]{1,120}$", description="Nombre exacto en Meta")
    titulo: str | None = Field(
        default=None,
        min_length=3,
        max_length=120,
        description="Como la llama el equipo; sin el, la version nueva conserva el de la anterior",
    )
    idioma: str = "es"
    categoria: Literal["utility", "marketing", "authentication"] = "utility"
    cuerpo: str = Field(min_length=1, max_length=1024)
    variables: list[str] = Field(default_factory=list, description="Nombre de cada {{n}}")
    ejemplos: list[str] = Field(
        default_factory=list, description="Un ejemplo por variable, que Meta pide para revisarla"
    )

    @model_validator(mode="after")
    def _variables_coinciden(self) -> "PlantillaCreate":
        import re

        usadas = {int(n) for n in re.findall(r"\{\{(\d+)\}\}", self.cuerpo)}
        if usadas != set(range(1, len(self.variables) + 1)):
            raise ValueError("El cuerpo debe usar {{1}}..{{n}}, una por cada variable declarada")
        if self.ejemplos and len(self.ejemplos) != len(self.variables):
            raise ValueError("Va un ejemplo por cada variable, en el mismo orden")
        return self


class PlantillaEstado(BaseModel):
    estado_aprobacion: EstadoAprobacion
    activa: bool | None = None


class PlantillaRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    nombre: str
    titulo: str | None
    idioma: str
    version: int
    categoria: str
    cuerpo: str
    variables: list[str]
    estado_aprobacion: str
    activa: bool
    ejemplos: list[str]
    motivo_rechazo: str | None
    # Los pone la plataforma al registrarla en Meta: no van en el texto ni se editan.
    botones: list[str] = []


class LineaConexion(BaseModel):
    """Un numero de TIMU (unidad 63f): si tiene su clave y si se acabo su saldo en 360dialog."""

    linea: LineaWhatsApp
    conectado: bool
    # El saldo de ese numero a cero: desde cuando no sale nada y cuantos mensajes no salieron.
    sin_saldo_desde: datetime | None
    sin_enviar: int


class CanalesPublicos(BaseModel):
    """Que sale hoy, para las pantallas sin sesion (unidad 8d-3): solo si o no, sin el porque ni
    nada de ninguna cuenta (decidido con el usuario el 2026-12-16)."""

    correo: bool
    codigo_ingreso: bool
    recuperar_clave: bool
    completar_afiliacion: bool


class ConexionCorreo(BaseModel):
    """Si la plataforma tiene servidor de correo (unidad 8d-3): sin el no sale ningun correo."""

    configurado: bool


class ConexionWhatsApp(BaseModel):
    """Si la plataforma esta conectada a 360dialog (con conexion, Meta trae la aprobacion), por
    que numero salen las plantillas y como esta cada numero."""

    conectado: bool
    pruebas: bool
    linea_de_avisos: LineaWhatsApp
    lineas: list[LineaConexion]


class EnvioPlantilla(BaseModel):
    telefono: TelefonoCO
    plantilla: str
    variables: list[str] = Field(default_factory=list)
    familia_id: UUID | None = None


class EnvioTexto(BaseModel):
    telefono: TelefonoCO
    texto: str = Field(min_length=1, max_length=4096)
    familia_id: UUID | None = None


class MensajeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    familia_id: UUID | None
    canal: str
    direccion: str
    destino: str | None
    plantilla: str | None
    contenido: str | None
    estado: str
    intentos: int
    error: str | None
    masivo: bool
    enviado_en: datetime | None
    entregado_en: datetime | None
    leido_en: datetime | None
    created_at: datetime
    # La foto, el audio, el video o el PDF del mensaje (unidad 63e): su tipo y una URL firmada;
    # con el tipo y sin URL, el archivo se borro (anonimizacion o retencion).
    archivo_tipo: str | None = None
    archivo_url: str | None = None

    @field_validator("contenido")
    @classmethod
    def _sin_tokens(cls, contenido: str | None) -> str | None:
        return contenido and _TOKEN_EN_ENLACE.sub(r"\1[oculto]", contenido)


class BajaCreate(BaseModel):
    telefono: TelefonoCO | None = None
    email: EmailStr | None = None
    motivo: str | None = None

    @model_validator(mode="after")
    def _un_destino(self) -> "BajaCreate":
        if bool(self.telefono) == bool(self.email):
            raise ValueError("Indique telefono o email, uno de los dos")
        return self


class BajaRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    destino: str
    canal: str
    motivo: str | None
    created_at: datetime
