"""6.19 Cliente de la Cloud API de WhatsApp por 360dialog, con plantillas aprobadas.

TIMU eligio 360dialog el 2026-12-02 (la coexistencia pide un socio de Meta). La API es la de
Meta con otra direccion y otra cabecera: `D360-API-KEY`, la clave que TIMU genera en su Hub. A un
cliente directo 360dialog no le firma los webhooks: manda la cabecera `Authorization` que le
configuramos (aceptado por el usuario el 2026-12-03, excepcion de docs/estandares-calidad.md).
"""

import base64
import hmac
from typing import Any
from urllib.parse import urlsplit, urlunsplit

import httpx
import structlog

from app.core.config import settings
from app.core.enums import LineaWhatsApp

logger = structlog.get_logger(__name__)

PRODUCCION = "https://waba-v2.360dialog.io"
PRUEBAS = "https://waba-sandbox.360dialog.io"
# En el entorno de pruebas los mensajes van por /v1/messages; en produccion, por /messages.
_RUTA_MENSAJES = {PRODUCCION: "/messages", PRUEBAS: "/v1/messages"}
RUTA_WEBHOOK = "/v1/configs/webhook"
# El usuario de la autenticacion basica del webhook: lo que se guarda en secreto es la clave.
_USUARIO_WEBHOOK = "timu"


class ErrorWhatsApp(Exception):
    """`temporal` indica si vale la pena reintentar (red, 429, 5xx). `sin_saldo`, que 360dialog
    no envia por falta de pago: a cero detiene todo lo que sale hasta que se recarga.
    `para_mostrar`, lo que ve el equipo, en palabras (el mensaje es tecnico y va al registro)."""

    def __init__(
        self,
        mensaje: str,
        *,
        temporal: bool,
        sin_saldo: bool = False,
        para_mostrar: str | None = None,
    ) -> None:
        super().__init__(mensaje)
        self.temporal = temporal
        self.sin_saldo = sin_saldo
        self.para_mostrar = para_mostrar


# Las dos senales de pago que documenta 360dialog: el error 131042 de Meta («Business eligibility
# payment issue») y su propio 400 «Could not send message due to lack of payment».
CODIGO_PAGO_META = "131042"


def es_falta_de_pago(texto: str) -> bool:
    return CODIGO_PAGO_META in texto or "lack of payment" in texto.lower()


def cabecera_del_webhook() -> str:
    """La cabecera `Authorization` que 360dialog manda en cada webhook (autenticacion basica)."""
    credencial = f"{_USUARIO_WEBHOOK}:{settings.WHATSAPP_WEBHOOK_SECRETO}".encode()
    return "Basic " + base64.b64encode(credencial).decode()


def verificar_webhook(autorizacion: str) -> bool:
    """Compara en tiempo constante la cabecera recibida. Sin secreto, solo en local."""
    if not settings.WHATSAPP_WEBHOOK_SECRETO:
        return settings.ENVIRONMENT in ("local", "test")
    return hmac.compare_digest(autorizacion.encode(), cabecera_del_webhook().encode())


def _clave(linea: str) -> str:
    if linea == LineaWhatsApp.COMERCIAL:
        return settings.WHATSAPP_API_KEY_COMERCIAL
    return settings.WHATSAPP_API_KEY_ATENCION


def lineas_conectadas() -> list[LineaWhatsApp]:
    """Los numeros de TIMU que tienen su clave puesta, en orden fijo."""
    return [linea for linea in LineaWhatsApp if _clave(linea)]


def linea_de_avisos() -> LineaWhatsApp:
    """Por donde salen las plantillas (decidido con el usuario el 2026-12-04): Atencion al
    Afiliado, o el de Comercial si es el unico conectado. Sin ninguno, Atencion: no sale nada."""
    conectadas = lineas_conectadas()
    return conectadas[0] if conectadas else LineaWhatsApp.ATENCION


def linea_del_bot() -> LineaWhatsApp:
    """El numero que lleva el bot comercial: el de Comercial, o el unico conectado (respuesta 61
    de TIMU, 2026-12-04: empieza con el de Atencion, que lleva tambien las ventas). Sin ninguno,
    el de Comercial."""
    conectadas = lineas_conectadas()
    if len(conectadas) == 1:
        return conectadas[0]
    return LineaWhatsApp.COMERCIAL


def atiende_el_bot(linea: str, de_una_familia: bool) -> bool:
    """Si el bot contesta lo que llega a `linea` (decidido con el usuario el 2026-12-05). En el de
    Comercial, a todos; en el unico conectado, si es otro, solo a quien no es de una familia: lo de
    una familia lo atiende el equipo hasta el menu del afiliado (unidad 36)."""
    if linea != linea_del_bot():
        return False
    return linea == LineaWhatsApp.COMERCIAL or not de_una_familia


def asegurar_webhook() -> str:
    """Paso de `inicializar`: configura en 360dialog el webhook de cada numero que tiene clave,
    en la direccion de la API mas `/<linea>`, si hay direccion. Repetible. Un fallo pasajero (red,
    5xx) no frena el despliegue, y se avisa en el registro; uno de configuracion (clave o
    direccion rechazadas) si, para que alguien lo vea."""
    conectadas = lineas_conectadas()
    if not (conectadas and settings.WHATSAPP_WEBHOOK_URL):
        return "sin_configurar"
    base = settings.WHATSAPP_WEBHOOK_URL.rstrip("/")
    try:
        for linea in conectadas:
            WhatsAppClient(linea).configurar_webhook(f"{base}/{linea}")
    except ErrorWhatsApp as e:
        if not e.temporal:
            raise
        logger.error("No se pudo configurar el webhook de WhatsApp: %s", e)
        return "fallo_pasajero"
    return "configurado: " + ", ".join(conectadas)


class WhatsAppClient:
    """El cliente de un numero de TIMU (`linea`): cada uno tiene su clave en 360dialog."""

    def __init__(self, linea: str, timeout: float = 15.0) -> None:
        self.linea = LineaWhatsApp(linea)
        self._raiz = PRUEBAS if settings.WHATSAPP_PRUEBAS else PRODUCCION
        self._timeout = timeout

    @property
    def configurado(self) -> bool:
        return bool(_clave(self.linea))

    def _llamar(
        self,
        ruta: str,
        payload: dict[str, Any] | None = None,
        *,
        metodo: str = "POST",
        params: dict[str, Any] | None = None,
    ) -> httpx.Response:
        headers = {"D360-API-KEY": _clave(self.linea)}
        try:
            with httpx.Client(timeout=self._timeout) as client:
                resp = client.request(
                    metodo, f"{self._raiz}{ruta}", json=payload, params=params, headers=headers
                )
        except httpx.TransportError as e:
            raise ErrorWhatsApp(f"Error de red: {e}", temporal=True) from e
        if resp.status_code == 429 or resp.status_code >= 500:
            raise ErrorWhatsApp(f"360dialog respondio {resp.status_code}", temporal=True)
        if resp.status_code >= 400:
            raise ErrorWhatsApp(
                f"360dialog rechazo la peticion: {resp.text[:500]}",
                temporal=False,
                sin_saldo=es_falta_de_pago(resp.text),
            )
        return resp

    def _post(self, payload: dict[str, Any]) -> str:
        """Devuelve el id del mensaje en Meta (wamid)."""
        if not self.configurado:
            logger.warning("WhatsApp sin credenciales; mensaje no enviado a %s", payload["to"])
            return "no_configurado"
        resp = self._llamar(_RUTA_MENSAJES[self._raiz], payload)
        return str(resp.json()["messages"][0]["id"])

    def configurar_webhook(self, url: str) -> None:
        """Dice a 360dialog a donde mandar los mensajes y con que cabecera. Repetible."""
        self._llamar(
            RUTA_WEBHOOK, {"url": url, "headers": {"Authorization": cabecera_del_webhook()}}
        )

    # --- Plantillas (unidad 63): Meta guarda un texto por nombre e idioma -----------------

    def crear_plantilla(
        self, nombre: str, idioma: str, categoria: str, componentes: list[dict[str, Any]]
    ) -> str:
        """Registra la plantilla para que Meta la revise. Devuelve su id en Meta."""
        resp = self._llamar(
            "/message_templates",
            {"name": nombre, "language": idioma, "category": categoria, "components": componentes},
        )
        return str(resp.json()["id"])

    def editar_plantilla(self, id_meta: str, componentes: list[dict[str, Any]]) -> None:
        """Sustituye el texto: Meta la vuelve a revisar (una aprobada, una vez al dia)."""
        self._llamar(f"/message_templates/{id_meta}", {"components": componentes})

    def listar_plantillas(self) -> list[dict[str, Any]]:
        """Todas las plantillas de la cuenta con su estado en Meta, pagina a pagina."""
        plantillas: list[dict[str, Any]] = []
        params: dict[str, Any] = {"limit": 100}
        while True:
            datos = self._llamar("/message_templates", metodo="GET", params=params).json()
            plantillas.extend(datos.get("data", []))
            paging = datos.get("paging") or {}
            despues = (paging.get("cursors") or {}).get("after")
            if not (paging.get("next") and despues):
                return plantillas
            params = {"limit": 100, "after": despues}

    # --- Archivos que llegan (unidad 63e) -----------------------------------------------------

    def descargar_archivo(self, media_id: str, limite: int) -> bytes:
        """El archivo de un mensaje recibido, hasta `limite` bytes. GET /<media_id> da la URL de
        Meta (lookaside.fbsbx.com), que se pide a 360dialog cambiando ese dominio por el suyo y
        con la clave del numero; vale 5 minutos, asi que se descarga enseguida. Un rechazo no es
        temporal: 360dialog bloquea el numero una hora tras cinco fallos en una hora."""
        no_entregado = "360dialog no entregó el archivo"
        demasiado = f"pasa de {limite // (1024 * 1024)} MB"
        if not self.configurado:
            raise ErrorWhatsApp(
                "El numero no tiene clave de 360dialog",
                temporal=False,
                para_mostrar="el número no está conectado a 360dialog",
            )
        try:
            datos = self._llamar(f"/{media_id}", metodo="GET").json()
        except ErrorWhatsApp as e:
            e.para_mostrar = None if e.temporal else no_entregado
            raise
        if int(datos.get("file_size") or 0) > limite:
            raise ErrorWhatsApp(
                f"El archivo supera el maximo de {limite} bytes",
                temporal=False,
                para_mostrar=demasiado,
            )
        meta = urlsplit(str(datos["url"]))
        raiz = urlsplit(self._raiz)
        url = urlunsplit((raiz.scheme, raiz.netloc, meta.path, meta.query, ""))
        headers = {"D360-API-KEY": _clave(self.linea)}
        try:
            with (
                httpx.Client(timeout=self._timeout) as client,
                client.stream("GET", url, headers=headers) as resp,
            ):
                if resp.status_code == 429 or resp.status_code >= 500:
                    raise ErrorWhatsApp(f"360dialog respondio {resp.status_code}", temporal=True)
                if resp.status_code >= 400:
                    raise ErrorWhatsApp(
                        f"360dialog rechazo la descarga ({resp.status_code})",
                        temporal=False,
                        para_mostrar=no_entregado,
                    )
                contenido = bytearray()
                for trozo in resp.iter_bytes():
                    contenido.extend(trozo)
                    if len(contenido) > limite:
                        raise ErrorWhatsApp(
                            f"El archivo supera el maximo de {limite} bytes",
                            temporal=False,
                            para_mostrar=demasiado,
                        )
        except httpx.TransportError as e:
            raise ErrorWhatsApp(f"Error de red: {e}", temporal=True) from e
        return bytes(contenido)

    def enviar_texto(self, telefono: str, texto: str) -> str:
        return self._post(
            {
                "messaging_product": "whatsapp",
                "to": telefono,
                "type": "text",
                "text": {"body": texto},
            }
        )

    def enviar_plantilla(
        self,
        telefono: str,
        plantilla: str,
        parametros: list[str] | None = None,
        idioma: str = "es",
        boton_codigo: str | None = None,
    ) -> str:
        componentes: list[dict[str, Any]] = (
            [{"type": "body", "parameters": [{"type": "text", "text": p} for p in parametros]}]
            if parametros
            else []
        )
        if boton_codigo:
            # Autenticacion (unidad 8d-3): Meta pide el codigo tambien en el boton de copiarlo.
            componentes.append(
                {
                    "type": "button",
                    "sub_type": "url",
                    "index": "0",
                    "parameters": [{"type": "text", "text": boton_codigo}],
                }
            )
        return self._post(
            {
                "messaging_product": "whatsapp",
                "to": telefono,
                "type": "template",
                "template": {
                    "name": plantilla,
                    "language": {"code": idioma},
                    "components": componentes,
                },
            }
        )
