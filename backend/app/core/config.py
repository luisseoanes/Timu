from functools import lru_cache
from typing import Literal

from pydantic import PostgresDsn, computed_field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

Ambiente = Literal["local", "test", "staging", "production"]

# Rol de PostgreSQL de la aplicacion. Lo crea una migracion (0013) y le concede los
# permisos sobre los datos; `inicializar` le da LOGIN con APP_DB_PASSWORD.
ROL_APLICACION = "timu_app"

# Valores de desarrollo que nunca pueden llegar a un ambiente desplegado. La clave de
# desarrollo tiene 32 caracteres o mas: PyJWT avisa con una HMAC mas corta.
_SECRET_KEY_LOCAL = "cambiar-en-produccion-solo-para-desarrollo-local"  # noqa: S105
_POSTGRES_PASSWORD_LOCAL = "timu"  # noqa: S105
_APP_DB_PASSWORD_LOCAL = "timu_app"  # noqa: S105
_STORAGE_ACCESS_KEY_LOCAL = "timu-local"
_STORAGE_SECRET_KEY_LOCAL = "timu-local-secreto"  # noqa: S105
# Remitente de desarrollo: `timu.co` no es el dominio de TIMU (timu.com.co), asi que desplegado
# el correo saldria de un dominio ajeno y caeria en spam.
_SMTP_FROM_LOCAL = "TIMU <no-responder@timu.co>"

# Seccion 11 Variables sin las que el servicio no arranca, por ambiente desplegado.
OBLIGATORIAS: dict[str, tuple[str, ...]] = {
    "staging": ("SECRET_KEY", "POSTGRES_PASSWORD", "APP_DB_PASSWORD", "REDIS_URL"),
    "production": (
        "SECRET_KEY",
        "POSTGRES_PASSWORD",
        "APP_DB_PASSWORD",
        "REDIS_URL",
        "WHATSAPP_WEBHOOK_SECRETO",
        "WHATSAPP_WEBHOOK_URL",
        "WOMPI_PUBLIC_KEY",
        "WOMPI_PRIVATE_KEY",
        "WOMPI_EVENTS_SECRET",
        "WOMPI_INTEGRITY_SECRET",
        "GOOGLE_MAPS_API_KEY",
        # Unidad 8d-3 (IB-38): sin servidor, los enlaces del portal y de la afiliacion y los
        # reportes no salen. Staging no lo exige (alli no se envia con la cuenta de TIMU).
        "SMTP_HOST",
    ),
}


class ConfiguracionInvalida(RuntimeError):
    """El servicio se niega a arrancar con una configuracion incompleta o insegura."""


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    APP_NAME: str = "TIMU Plataforma"
    API_V1_PREFIX: str = "/api/v1"
    ENVIRONMENT: Ambiente = "local"
    DEBUG: bool = True
    SECRET_KEY: str = _SECRET_KEY_LOCAL
    ALGORITHM: str = "HS256"
    # Seccion 11 Access token corto; la sesion se sostiene con el refresh token.
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 30
    # Seccion 11 / Seccion 14 Enlaces de un solo uso
    TOKEN_RECUPERACION_MINUTOS: int = 30
    TOKEN_ACTIVACION_HORAS: int = 72
    # Seccion 11 Ingreso del portal con codigo por WhatsApp
    TOKEN_CODIGO_MINUTOS: int = 10
    CODIGO_MAX_INTENTOS: int = 5
    # Seccion 14 Anticipacion minima para que la familia cambie un servicio desde el portal
    PORTAL_ANTELACION_HORAS: int = 4
    FRONTEND_URL: str = "http://localhost:5173"
    BACKEND_CORS_ORIGINS: list[str] = ["http://localhost:5173"]

    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432
    # Dueno del esquema: solo lo usan las migraciones y la gestion del rol de la aplicacion.
    POSTGRES_USER: str = "timu"
    POSTGRES_PASSWORD: str = _POSTGRES_PASSWORD_LOCAL
    POSTGRES_DB: str = "timu"
    # Rol con el que se conectan API, workers, scripts y pruebas: sin superusuario ni
    # BYPASSRLS, asi que la base le aplica sus restricciones y politicas. El nombre es fijo
    # (ROL_APLICACION) porque las migraciones le conceden los permisos.
    APP_DB_PASSWORD: str = _APP_DB_PASSWORD_LOCAL
    # La aplicacion puede llegar a la base por un pooler (PgBouncer en compose); vacias, va
    # directo a POSTGRES_HOST:POSTGRES_PORT. Las migraciones van siempre directo.
    APP_DB_HOST: str | None = None
    APP_DB_PORT: int | None = None
    DATABASE_URL_OVERRIDE: str | None = None
    DATABASE_URL_PROPIETARIO_OVERRIDE: str | None = None

    REDIS_URL: str = "redis://localhost:6379/0"

    # Seccion 11 Endurecimiento HTTP
    RATE_LIMIT_POR_MINUTO: int = 120
    RATE_LIMIT_LOGIN_POR_MINUTO: int = 10
    MAX_TAMANO_CARGA_MB: int = 10

    # 6.19 WhatsApp por 360dialog (app/integrations/whatsapp.py). TIMU tiene dos numeros
    # (respuesta 54), y cada uno lleva su clave, que TIMU genera en su Hub: el de Atencion al
    # Afiliado y el de Comercial. Con uno solo, ese lo lleva todo; sin ninguno no sale nada.
    # WHATSAPP_PRUEBAS usa su entorno de pruebas (un solo destinatario y 25 mensajes). El secreto
    # va en la cabecera con que 360dialog llama al webhook, que `inicializar` configura en cada
    # numero con WHATSAPP_WEBHOOK_URL (la direccion publica de la API) mas `/<linea>`.
    WHATSAPP_API_KEY_ATENCION: str = ""
    WHATSAPP_API_KEY_COMERCIAL: str = ""
    WHATSAPP_PRUEBAS: bool = False
    WHATSAPP_WEBHOOK_SECRETO: str = ""
    WHATSAPP_WEBHOOK_URL: str = ""

    # Solo hay una pasarela implementada (app/integrations/payments.py). Otro valor no arranca
    # en lugar de quedarse cobrando por Wompi creyendo que es otra.
    PAYMENTS_PROVIDER: Literal["wompi"] = "wompi"
    WOMPI_PUBLIC_KEY: str = ""
    WOMPI_PRIVATE_KEY: str = ""
    WOMPI_EVENTS_SECRET: str = ""
    WOMPI_INTEGRITY_SECRET: str = ""
    WOMPI_API_URL: str = "https://sandbox.wompi.co/v1"

    # Cartera (F1-CAR): supuestos iniciales, ajustables por ambiente
    CUOTA_EMISION_DIAS_ANTES: int = 5
    COBRO_RECURRENTE_REINTENTOS_DIAS: list[int] = [0, 3, 7]

    GOOGLE_MAPS_API_KEY: str = ""

    # Cobertura (6.5-07): cuando empieza el ano de un cupo «al año», en enero o en el aniversario de
    # la afiliacion. Provisional hasta la respuesta 11 de TIMU (docs/pendientes-externos.md).
    CUPO_ANUAL_EMPIEZA: Literal["enero", "afiliacion"] = "enero"

    # Preventivos (6.8): con cuantos dias se avisa a la familia que se acerca la fecha.
    PREVENTIVO_ANTICIPACION_DIAS: int = 7

    # Rutas (F2-RUT): jornada, capacidad por tecnico y ventana de llegada acordada.
    RUTA_JORNADA_INICIO: str = "07:00"
    RUTA_JORNADA_FIN: str = "19:00"
    RUTA_MAX_ATENCIONES: int = 8
    RUTA_VENTANA_LLEGADA_MIN: int = 60
    RUTA_AVISO_MARGEN_MIN: int = 30
    RUTA_VELOCIDAD_KMH: float = 22.0
    RUTA_SEGUNDOS_OPTIMIZACION: int = 2
    # Distance Matrix se factura por elemento: tope diario antes de pasar a estimar.
    MAPS_TOPE_DIARIO: int = 2000

    # Campanas (6.18): mensajes encolados por minuto, al ritmo que permite Meta.
    CAMPANA_MENSAJES_POR_MINUTO: int = 60

    # Clinicas aliadas (6.22): dias de vigencia de una remision.
    REMISION_VIGENCIA_DIAS: int = 30
    # Dias que tiene la clinica, pasada la vigencia, para reportar una atencion hecha dentro de
    # ella. Despues, la remision sin usar pasa a vencida y su servicio se cancela (libera el
    # cupo). Valor provisional hasta que lo fije TIMU (docs/pendientes-externos.md).
    REMISION_GRACIA_REPORTE_DIAS: int = 7

    # --- Sesion del navegador: el token viaja en cookie httpOnly -------------------------------
    # SECURE debe quedar en True en cualquier ambiente servido por HTTPS.
    COOKIE_NAME: str = "timu_sesion"
    COOKIE_REFRESH_NAME: str = "timu_renovacion"
    COOKIE_SECURE: bool = False
    COOKIE_SAMESITE: Literal["lax", "strict", "none"] = "lax"
    COOKIE_DOMAIN: str | None = None

    # --- Almacenamiento de adjuntos (6.14), compatible S3 -------------------------------------
    # En desarrollo apunta al SeaweedFS del compose; en produccion, al S3 que entregue el
    # cliente. Cambiar de uno a otro es cambiar estas variables, no el codigo.
    STORAGE_ENDPOINT_URL: str | None = "http://almacenamiento:8333"
    # Host con el que el navegador llega al almacenamiento, si no es el mismo que usa la API
    # (en docker compose: almacenamiento:8333 por dentro, localhost por fuera). Vacio con S3.
    STORAGE_PUBLIC_ENDPOINT_URL: str | None = None
    STORAGE_REGION: str = "us-east-1"
    STORAGE_BUCKET: str = "timu-adjuntos"
    STORAGE_ACCESS_KEY: str = _STORAGE_ACCESS_KEY_LOCAL
    STORAGE_SECRET_KEY: str = _STORAGE_SECRET_KEY_LOCAL
    STORAGE_URL_TTL_SEGUNDOS: int = 300

    # Correo saliente (recuperacion de clave, reportes). Vacio = solo se registra en el log.
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM: str = _SMTP_FROM_LOCAL

    # Clave del administrador que crea `scripts.seed`. Vacia en local (usa la de desarrollo);
    # en un ambiente desplegado es obligatoria para correr el seed.
    ADMIN_PASSWORD_INICIAL: str = ""

    # --- Apoyo de IA (F4-IAA) ------------------------------------------------------------------
    # Sin clave la capa queda apagada: todo sigue funcionando con el flujo sin IA.
    ANTHROPIC_API_KEY: str = ""
    # Valor provisional mientras se migra a Gemini (docs/pendientes-externos.md).
    IA_MODELO: str = "claude-haiku-5-5"
    IA_TIMEOUT_SEGUNDOS: float = 30.0

    # --- Observabilidad (Seccion 11) --------------------------------------------------------------
    SENTRY_DSN: str = ""
    LOG_JSON: bool = False

    @field_validator("APP_DB_HOST", "APP_DB_PORT", "COOKIE_DOMAIN", mode="before")
    @classmethod
    def _vacio_es_no_definido(cls, valor: object) -> object:
        """`APP_DB_HOST=` en el .env significa "usa POSTGRES_*", y `COOKIE_DOMAIN=`, la cookie
        del host de la API: no una cadena vacia, que mandaria un `Domain=` vacio."""
        return None if valor == "" else valor

    @property
    def es_desplegado(self) -> bool:
        return self.ENVIRONMENT in ("staging", "production")

    @model_validator(mode="after")
    def _validar_ambiente(self) -> "Settings":
        if not self.es_desplegado:
            return self
        faltantes = [v for v in OBLIGATORIAS[self.ENVIRONMENT] if not getattr(self, v)]
        if faltantes:
            raise ConfiguracionInvalida(
                f"Faltan variables obligatorias para {self.ENVIRONMENT}: {', '.join(faltantes)}"
            )
        errores = []
        if self.SECRET_KEY == _SECRET_KEY_LOCAL or len(self.SECRET_KEY) < 32:
            errores.append("SECRET_KEY debe ser propia del ambiente y tener 32 caracteres o mas")
        if self.POSTGRES_PASSWORD == _POSTGRES_PASSWORD_LOCAL:
            errores.append("POSTGRES_PASSWORD no puede ser el valor de desarrollo")
        if self.APP_DB_PASSWORD == _APP_DB_PASSWORD_LOCAL:
            errores.append("APP_DB_PASSWORD no puede ser el valor de desarrollo")
        if self.DEBUG:
            errores.append("DEBUG debe estar apagado")
        if not self.COOKIE_SECURE:
            errores.append("COOKIE_SECURE debe estar encendido (el ambiente se sirve por HTTPS)")
        if (
            self.STORAGE_ACCESS_KEY == _STORAGE_ACCESS_KEY_LOCAL
            or self.STORAGE_SECRET_KEY == _STORAGE_SECRET_KEY_LOCAL
        ):
            errores.append(
                "STORAGE_ACCESS_KEY y STORAGE_SECRET_KEY no pueden ser las de desarrollo"
            )
        if self.ENVIRONMENT == "production" and not (
            self.WHATSAPP_API_KEY_ATENCION or self.WHATSAPP_API_KEY_COMERCIAL
        ):
            errores.append(
                "Falta la clave de al menos un numero de WhatsApp: WHATSAPP_API_KEY_ATENCION o "
                "WHATSAPP_API_KEY_COMERCIAL"
            )
        if self.ENVIRONMENT == "production" and self.SMTP_FROM == _SMTP_FROM_LOCAL:
            errores.append("SMTP_FROM debe ser la cuenta de envio de TIMU, no la de desarrollo")
        # Usuario y clave juntos, o ninguno: la retransmision SMTP autentica por la IP.
        if bool(self.SMTP_USER) != bool(self.SMTP_PASSWORD):
            errores.append("SMTP_USER y SMTP_PASSWORD van juntos, o ninguno (retransmision)")
        if self.WHATSAPP_WEBHOOK_SECRETO and len(self.WHATSAPP_WEBHOOK_SECRETO) < 32:
            errores.append("WHATSAPP_WEBHOOK_SECRETO debe tener 32 caracteres o mas")
        if self.WHATSAPP_WEBHOOK_URL and not self.WHATSAPP_WEBHOOK_URL.startswith("https://"):
            errores.append("WHATSAPP_WEBHOOK_URL debe ser HTTPS (360dialog no acepta otra)")
        if self.STORAGE_PUBLIC_ENDPOINT_URL and "localhost" in self.STORAGE_PUBLIC_ENDPOINT_URL:
            errores.append("STORAGE_PUBLIC_ENDPOINT_URL no admite localhost")
        if any("localhost" in o or o == "*" for o in self.BACKEND_CORS_ORIGINS):
            errores.append("BACKEND_CORS_ORIGINS no admite localhost ni comodin")
        if errores:
            raise ConfiguracionInvalida(
                f"Configuracion insegura para {self.ENVIRONMENT}: " + "; ".join(errores)
            )
        return self

    @computed_field  # type: ignore[prop-decorator]
    @property
    def DATABASE_URL_SYNC(self) -> str:
        """URL sincrona para Alembic y para los workers de Celery.

        Celery no es async: sus tareas usan una sesion sincrona (ver
        app.core.database.sesion_worker), asi que necesitan el driver psycopg.
        """
        return self.DATABASE_URL.replace("postgresql+asyncpg://", "postgresql+psycopg://")

    @computed_field  # type: ignore[prop-decorator]
    @property
    def DATABASE_URL(self) -> str:
        """Conexion de la aplicacion, con el rol sin privilegios."""
        if self.DATABASE_URL_OVERRIDE:
            return self.DATABASE_URL_OVERRIDE
        return self._url(
            ROL_APLICACION,
            self.APP_DB_PASSWORD,
            host=self.APP_DB_HOST or self.POSTGRES_HOST,
            puerto=self.APP_DB_PORT or self.POSTGRES_PORT,
        )

    @computed_field  # type: ignore[prop-decorator]
    @property
    def DATABASE_URL_PROPIETARIO(self) -> str:
        """Conexion del dueno del esquema: migraciones y gestion de roles, nada mas."""
        if self.DATABASE_URL_PROPIETARIO_OVERRIDE:
            return self.DATABASE_URL_PROPIETARIO_OVERRIDE
        return self._url(
            self.POSTGRES_USER,
            self.POSTGRES_PASSWORD,
            host=self.POSTGRES_HOST,
            puerto=self.POSTGRES_PORT,
        )

    def _url(self, usuario: str, clave: str, *, host: str, puerto: int) -> str:
        return str(
            PostgresDsn.build(
                scheme="postgresql+asyncpg",
                username=usuario,
                password=clave,
                host=host,
                port=puerto,
                path=self.POSTGRES_DB,
            )
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
