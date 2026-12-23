"""Clientes de terceros: Wompi, WhatsApp (Meta), SMTP y Google Maps.

Sin red: `httpx.Client` se sustituye por uno con `MockTransport`, asi que se prueba la
peticion que de verdad se arma (URL, cabeceras, cuerpo) y como se clasifica cada
respuesta. La clasificacion temporal/permanente decide si se reintenta un cobro o un
mensaje: equivocarse es cobrar dos veces o perder una notificacion.
"""

import base64
import hashlib
import json
import smtplib
from datetime import datetime
from urllib.parse import parse_qs, urlparse
from zoneinfo import ZoneInfo

import httpx
import pytest

from app.core.config import settings
from app.core.enums import LineaWhatsApp
from app.integrations import correo, geocodificacion, mapas, payments, whatsapp

pytestmark = pytest.mark.unit


class Red:
    """Responde en orden lo que se le encola y guarda las peticiones recibidas."""

    def __init__(self) -> None:
        self.peticiones: list[httpx.Request] = []
        self._respuestas: list[httpx.Response | Exception] = []

    def responde(self, *respuestas: httpx.Response | Exception) -> None:
        self._respuestas.extend(respuestas)

    def _manejar(self, peticion: httpx.Request) -> httpx.Response:
        self.peticiones.append(peticion)
        respuesta = self._respuestas.pop(0)
        if isinstance(respuesta, Exception):
            raise respuesta
        return respuesta

    @property
    def ultima(self) -> httpx.Request:
        return self.peticiones[-1]


@pytest.fixture
def red(monkeypatch) -> Red:
    simulada = Red()
    real = httpx.Client

    def cliente(*args, **kwargs):
        return real(*args, transport=httpx.MockTransport(simulada._manejar), **kwargs)

    monkeypatch.setattr(httpx, "Client", cliente)
    return simulada


def _cuerpo(peticion: httpx.Request) -> dict:
    return json.loads(peticion.content)


def _caida_de_red() -> httpx.ConnectError:
    return httpx.ConnectError("conexion rechazada")


# --- Wompi ------------------------------------------------------------------------------------


@pytest.fixture
def wompi(monkeypatch):
    monkeypatch.setattr(settings, "WOMPI_API_URL", "https://sandbox.wompi.test/v1/")
    monkeypatch.setattr(settings, "WOMPI_PUBLIC_KEY", "pub_test")
    monkeypatch.setattr(settings, "WOMPI_PRIVATE_KEY", "prv_test")
    monkeypatch.setattr(settings, "WOMPI_INTEGRITY_SECRET", "integridad")
    monkeypatch.setattr(settings, "WOMPI_EVENTS_SECRET", "eventos")
    return payments.ClienteWompi()


def _evento_firmado(secreto: str) -> dict:
    datos = {"transaction": {"id": "tx-1", "status": "APPROVED", "amount_in_cents": 4500000}}
    propiedades = ["transaction.id", "transaction.status", "transaction.amount_in_cents"]
    cadena = "tx-1APPROVED4500000" + "1700000000" + secreto
    return {
        "data": datos,
        "timestamp": 1700000000,
        "signature": {
            "properties": propiedades,
            "checksum": hashlib.sha256(cadena.encode()).hexdigest().upper(),
        },
    }


def test_evento_wompi_con_checksum_valido(wompi):
    assert payments.verificar_evento_wompi(_evento_firmado("eventos"))


def test_evento_wompi_alterado_o_firmado_con_otro_secreto(wompi):
    alterado = _evento_firmado("eventos")
    alterado["data"]["transaction"]["amount_in_cents"] = 100
    assert not payments.verificar_evento_wompi(alterado)
    assert not payments.verificar_evento_wompi(_evento_firmado("otro"))
    assert not payments.verificar_evento_wompi({"data": {}})


def test_sin_secreto_de_eventos_solo_se_acepta_fuera_de_produccion(monkeypatch):
    monkeypatch.setattr(settings, "WOMPI_EVENTS_SECRET", "")
    assert payments.verificar_evento_wompi({"data": {}})
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    assert not payments.verificar_evento_wompi({"data": {}})


def test_link_de_pago_firmado_con_integridad(wompi):
    url = payments.construir_link_pago(
        "AF-1", 4500000, email="ana@correo.co", redireccion="https://timu.co/gracias"
    )
    params = {k: v[0] for k, v in parse_qs(urlparse(url).query).items()}
    esperado = hashlib.sha256(b"AF-14500000COPintegridad").hexdigest()
    assert url.startswith("https://checkout.wompi.co/p/?")
    assert params == {
        "public-key": "pub_test",
        "currency": "COP",
        "amount-in-cents": "4500000",
        "reference": "AF-1",
        "signature:integrity": esperado,
        "customer-data:email": "ana@correo.co",
        "redirect-url": "https://timu.co/gracias",
    }
    sin_opcionales = parse_qs(urlparse(payments.construir_link_pago("AF-2", 100)).query)
    assert "customer-data:email" not in sin_opcionales
    assert "redirect-url" not in sin_opcionales
    assert "expiration-time" not in sin_opcionales


def test_link_de_pago_con_vencimiento_firma_tambien_la_fecha(wompi):
    # Bogota es UTC-5: la fecha viaja en UTC, con el formato del ejemplo de Wompi.
    vence = datetime(2026, 11, 11, 9, 30, tzinfo=ZoneInfo("America/Bogota"))
    url = payments.construir_link_pago("AF-3", 9150000, vence=vence)
    params = {k: v[0] for k, v in parse_qs(urlparse(url).query).items()}
    assert params["expiration-time"] == "2026-11-11T14:30:00.000Z"
    cadena = b"AF-39150000COP2026-11-11T14:30:00.000Zintegridad"
    assert params["signature:integrity"] == hashlib.sha256(cadena).hexdigest()


@pytest.mark.obligacion("9-05", parte="los dos tokens de aceptacion que exige Wompi")
def test_tokens_de_aceptacion_con_la_llave_publica_en_la_cabecera(wompi, red):
    # `/merchants/{llave}` se retira el 2026-10-31 segun Wompi: la llave va en la cabecera.
    red.responde(
        httpx.Response(
            200,
            json={
                "data": {
                    "presigned_acceptance": {"acceptance_token": "acept-1"},
                    "presigned_personal_data_auth": {"acceptance_token": "datos-1"},
                }
            },
        )
    )
    assert wompi.tokens_aceptacion() == payments.TokensAceptacion(
        politica="acept-1", datos_personales="datos-1"
    )
    assert red.ultima.method == "GET"
    assert str(red.ultima.url) == "https://sandbox.wompi.test/v1/merchants/info"
    assert red.ultima.headers["x-merchant-public-key"] == "pub_test"


@pytest.mark.obligacion("9-05", parte="los dos tokens de aceptacion que exige Wompi")
def test_crear_fuente_de_pago_con_la_llave_privada(wompi, red):
    red.responde(httpx.Response(201, json={"data": {"id": 7788}}))
    tokens = payments.TokensAceptacion(politica="acept-1", datos_personales="datos-1")
    assert wompi.crear_fuente_pago("tok_tarjeta", "ana@correo.co", tokens) == "7788"
    assert str(red.ultima.url).endswith("/payment_sources")
    assert red.ultima.headers["Authorization"] == "Bearer prv_test"
    assert _cuerpo(red.ultima) == {
        "type": "CARD",
        "token": "tok_tarjeta",
        "customer_email": "ana@correo.co",
        "acceptance_token": "acept-1",
        "accept_personal_auth": "datos-1",
    }


def test_cobro_recurrente_firmado_sobre_la_fuente(wompi, red):
    red.responde(httpx.Response(201, json={"data": {"id": "tx-9", "status": "PENDING"}}))
    respuesta = wompi.cobrar_fuente(
        referencia="CU-1", valor_centavos=4500000, email="ana@correo.co", fuente_id="7788"
    )
    assert respuesta == {"id": "tx-9", "status": "PENDING"}
    cuerpo = _cuerpo(red.ultima)
    assert cuerpo["payment_source_id"] == 7788, "Wompi exige el id numerico"
    assert cuerpo["recurrent"] is True
    assert cuerpo["amount_in_cents"] == 4500000
    assert cuerpo["signature"] == hashlib.sha256(b"CU-14500000COPintegridad").hexdigest()
    assert red.ultima.headers["Authorization"] == "Bearer prv_test"


def test_cobro_con_fuente_no_numerica_se_envia_tal_cual(wompi, red):
    red.responde(httpx.Response(201, json={"data": {"id": "tx-10"}}))
    wompi.cobrar_fuente(referencia="CU-2", valor_centavos=100, email="a@b.co", fuente_id="ps_x")
    assert _cuerpo(red.ultima)["payment_source_id"] == "ps_x"


def test_consultar_transaccion(wompi, red):
    red.responde(httpx.Response(200, json={"data": {"id": "tx-9", "status": "APPROVED"}}))
    assert wompi.consultar_transaccion("tx-9")["status"] == "APPROVED"
    assert str(red.ultima.url).endswith("/transactions/tx-9")
    assert red.ultima.headers["Authorization"] == "Bearer pub_test"


@pytest.mark.parametrize(
    ("respuesta", "temporal"),
    [
        (httpx.Response(503), True),
        (httpx.Response(500), True),
        (httpx.Response(429), True),
        (_caida_de_red(), True),
        (httpx.Response(422, text="tarjeta rechazada"), False),
        (httpx.Response(401), False),
    ],
)
def test_wompi_clasifica_los_errores_para_saber_si_reintentar(wompi, red, respuesta, temporal):
    red.responde(respuesta)
    with pytest.raises(payments.ErrorPasarela) as error:
        wompi.consultar_transaccion("tx-1")
    assert error.value.temporal is temporal


def test_el_rechazo_de_wompi_conserva_el_motivo(wompi, red):
    red.responde(httpx.Response(422, text="CARD_DECLINED: fondos insuficientes"))
    with pytest.raises(payments.ErrorPasarela, match="fondos insuficientes"):
        wompi.consultar_transaccion("tx-1")


# --- WhatsApp ---------------------------------------------------------------------------------


@pytest.fixture
def wa(monkeypatch):
    monkeypatch.setattr(settings, "WHATSAPP_API_KEY_ATENCION", "clave-360")
    monkeypatch.setattr(settings, "WHATSAPP_API_KEY_COMERCIAL", "")
    monkeypatch.setattr(settings, "WHATSAPP_PRUEBAS", False)
    return whatsapp.WhatsAppClient(LineaWhatsApp.ATENCION)


def _wamid(id_: str = "wamid.1") -> httpx.Response:
    return httpx.Response(200, json={"messages": [{"id": id_}]})


@pytest.mark.obligacion("I-08")
def test_la_cabecera_secreta_del_webhook(monkeypatch):
    """360dialog no firma los webhooks de un cliente directo: manda la cabecera `Authorization`
    que le configuramos (aceptado por el usuario el 2026-12-03)."""
    monkeypatch.setattr(settings, "WHATSAPP_WEBHOOK_SECRETO", "s" * 40)
    cabecera = whatsapp.cabecera_del_webhook()
    assert cabecera == "Basic " + base64.b64encode(b"timu:" + b"s" * 40).decode()
    assert whatsapp.verificar_webhook(cabecera)
    assert not whatsapp.verificar_webhook(cabecera + "x")
    assert not whatsapp.verificar_webhook("")


def test_sin_secreto_del_webhook_solo_se_acepta_fuera_de_produccion(monkeypatch):
    monkeypatch.setattr(settings, "WHATSAPP_WEBHOOK_SECRETO", "")
    assert whatsapp.verificar_webhook("")
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    assert not whatsapp.verificar_webhook("")


@pytest.mark.obligacion("3-07", "14-09")
def test_sin_credenciales_no_sale_nada(monkeypatch, red):
    monkeypatch.setattr(settings, "WHATSAPP_API_KEY_ATENCION", "")
    monkeypatch.setattr(settings, "WHATSAPP_API_KEY_COMERCIAL", "")
    cliente = whatsapp.WhatsAppClient(LineaWhatsApp.ATENCION)
    assert not cliente.configurado
    assert cliente.enviar_texto("573001112233", "hola") == "no_configurado"
    assert red.peticiones == []


@pytest.mark.obligacion("6.19-01", "6.19-02")
@pytest.mark.obligacion("C-05", parte="la Cloud API por 360dialog")
def test_enviar_texto(wa, red):
    red.responde(_wamid("wamid.texto"))
    assert wa.enviar_texto("573001112233", "Su servicio va en camino") == "wamid.texto"
    assert str(red.ultima.url) == "https://waba-v2.360dialog.io/messages"
    assert red.ultima.headers["D360-API-KEY"] == "clave-360"
    assert "Authorization" not in red.ultima.headers
    assert _cuerpo(red.ultima) == {
        "messaging_product": "whatsapp",
        "to": "573001112233",
        "type": "text",
        "text": {"body": "Su servicio va en camino"},
    }


def test_en_pruebas_se_envia_al_entorno_de_pruebas_de_360dialog(wa, red, monkeypatch):
    monkeypatch.setattr(settings, "WHATSAPP_PRUEBAS", True)
    red.responde(_wamid())
    whatsapp.WhatsAppClient(LineaWhatsApp.ATENCION).enviar_texto("573001112233", "hola")
    assert str(red.ultima.url) == "https://waba-sandbox.360dialog.io/v1/messages"


def test_configurar_el_webhook_con_su_cabecera(wa, red, monkeypatch):
    """La direccion que recibe los mensajes se configura por la API de 360dialog, con la
    cabecera secreta que despues valida el webhook."""
    monkeypatch.setattr(settings, "WHATSAPP_WEBHOOK_SECRETO", "s" * 40)
    red.responde(httpx.Response(201, json={"url": "https://api.timu.co/api/v1/webhooks/whatsapp"}))
    wa.configurar_webhook("https://api.timu.co/api/v1/webhooks/whatsapp")
    assert str(red.ultima.url) == "https://waba-v2.360dialog.io/v1/configs/webhook"
    assert red.ultima.headers["D360-API-KEY"] == "clave-360"
    assert _cuerpo(red.ultima) == {
        "url": "https://api.timu.co/api/v1/webhooks/whatsapp",
        "headers": {"Authorization": whatsapp.cabecera_del_webhook()},
    }


def test_inicializar_configura_el_webhook_si_hay_clave_y_direccion(wa, red, monkeypatch):
    """Paso de preparacion en `inicializar`, repetible en cada despliegue. Sin direccion no llama;
    un fallo pasajero de 360dialog no frena el despliegue, uno de configuracion si."""
    monkeypatch.setattr(settings, "WHATSAPP_WEBHOOK_URL", "")
    assert whatsapp.asegurar_webhook() == "sin_configurar"
    assert red.peticiones == []

    monkeypatch.setattr(
        settings, "WHATSAPP_WEBHOOK_URL", "https://api.timu.co/api/v1/webhooks/whatsapp"
    )
    red.responde(httpx.Response(201, json={}))
    assert whatsapp.asegurar_webhook() == "configurado: atencion"
    red.responde(httpx.Response(503))
    assert whatsapp.asegurar_webhook() == "fallo_pasajero"
    red.responde(httpx.Response(401, json={"error": "Unauthorized"}))
    with pytest.raises(whatsapp.ErrorWhatsApp):
        whatsapp.asegurar_webhook()


@pytest.mark.obligacion("6.19-01")
def test_cada_numero_de_timu_usa_su_clave(monkeypatch, red):
    """TIMU tiene dos numeros (respuesta 54, 2026-12-04), y en 360dialog la clave es por numero."""
    monkeypatch.setattr(settings, "WHATSAPP_API_KEY_ATENCION", "clave-atencion")
    monkeypatch.setattr(settings, "WHATSAPP_API_KEY_COMERCIAL", "clave-comercial")
    monkeypatch.setattr(settings, "WHATSAPP_PRUEBAS", False)
    for linea, clave in (("atencion", "clave-atencion"), ("comercial", "clave-comercial")):
        red.responde(_wamid())
        whatsapp.WhatsAppClient(LineaWhatsApp(linea)).enviar_texto("573001112233", "hola")
        assert red.ultima.headers["D360-API-KEY"] == clave


def test_las_plantillas_salen_por_atencion_o_por_el_unico_numero_conectado(monkeypatch):
    """Decidido con el usuario el 2026-12-04: las plantillas se registran y salen por Atencion
    al Afiliado; si solo esta conectado el de Comercial, por ese."""
    claves = {"WHATSAPP_API_KEY_ATENCION": "", "WHATSAPP_API_KEY_COMERCIAL": ""}
    casos = [({}, "atencion"), ({"WHATSAPP_API_KEY_COMERCIAL": "c"}, "comercial")]
    casos.append(
        ({"WHATSAPP_API_KEY_ATENCION": "a", "WHATSAPP_API_KEY_COMERCIAL": "c"}, "atencion")
    )
    for cambio, esperada in casos:
        for nombre, valor in {**claves, **cambio}.items():
            monkeypatch.setattr(settings, nombre, valor)
        assert whatsapp.linea_de_avisos() == esperada


def test_inicializar_configura_un_webhook_por_numero(monkeypatch, red):
    monkeypatch.setattr(settings, "WHATSAPP_API_KEY_ATENCION", "clave-atencion")
    monkeypatch.setattr(settings, "WHATSAPP_API_KEY_COMERCIAL", "clave-comercial")
    monkeypatch.setattr(settings, "WHATSAPP_PRUEBAS", False)
    monkeypatch.setattr(
        settings, "WHATSAPP_WEBHOOK_URL", "https://api.timu.co/api/v1/webhooks/whatsapp"
    )
    red.responde(httpx.Response(201, json={}))
    red.responde(httpx.Response(201, json={}))
    assert whatsapp.asegurar_webhook() == "configurado: atencion, comercial"
    configurados = {(p.headers["D360-API-KEY"], _cuerpo(p)["url"]) for p in red.peticiones}
    assert configurados == {
        ("clave-atencion", "https://api.timu.co/api/v1/webhooks/whatsapp/atencion"),
        ("clave-comercial", "https://api.timu.co/api/v1/webhooks/whatsapp/comercial"),
    }


def test_un_webhook_rechazado_por_360dialog_es_un_error(wa, red):
    red.responde(httpx.Response(400, json={"error": "url must be HTTPS"}))
    with pytest.raises(whatsapp.ErrorWhatsApp, match="HTTPS"):
        wa.configurar_webhook("http://api.timu.co/api/v1/webhooks/whatsapp")


CUERPO_META = [{"type": "BODY", "text": "Hola {{1}}", "example": {"body_text": [["Ana Ruiz"]]}}]


@pytest.mark.obligacion("I-11", parte="el registro por la API de 360dialog")
def test_crear_una_plantilla_en_meta(wa, red):
    red.responde(httpx.Response(200, json={"id": "meta-77", "status": "PENDING"}))
    assert wa.crear_plantilla("bienvenida", "es", "UTILITY", CUERPO_META) == "meta-77"
    assert str(red.ultima.url) == "https://waba-v2.360dialog.io/message_templates"
    assert red.ultima.headers["D360-API-KEY"] == "clave-360"
    assert _cuerpo(red.ultima) == {
        "name": "bienvenida",
        "language": "es",
        "category": "UTILITY",
        "components": CUERPO_META,
    }


def test_editar_una_plantilla_en_meta(wa, red):
    """Meta edita en el sitio: un nombre por idioma, y el texto nuevo vuelve a revision."""
    red.responde(httpx.Response(200, json={"success": True}))
    wa.editar_plantilla("meta-77", CUERPO_META)
    assert str(red.ultima.url) == "https://waba-v2.360dialog.io/message_templates/meta-77"
    assert _cuerpo(red.ultima) == {"components": CUERPO_META}


def test_listar_las_plantillas_de_meta_recorre_las_paginas(wa, red):
    red.responde(
        httpx.Response(
            200,
            json={
                "data": [{"name": "a", "language": "es", "status": "APPROVED", "id": "1"}],
                "paging": {"cursors": {"after": "c1"}, "next": "https://siguiente"},
            },
        ),
        httpx.Response(
            200,
            json={"data": [{"name": "b", "language": "es", "status": "REJECTED", "id": "2"}]},
        ),
    )
    assert [p["name"] for p in wa.listar_plantillas()] == ["a", "b"]
    assert red.peticiones[0].method == "GET"
    assert parse_qs(urlparse(str(red.peticiones[1].url)).query)["after"] == ["c1"]


@pytest.mark.obligacion("6.19-02")
def test_enviar_plantilla_con_parametros(wa, red):
    red.responde(_wamid())
    wa.enviar_plantilla("573001112233", "recordatorio_cuota", ["Ana", "45.000"])
    plantilla = _cuerpo(red.ultima)["template"]
    assert plantilla["name"] == "recordatorio_cuota"
    assert plantilla["language"] == {"code": "es"}
    assert plantilla["components"] == [
        {
            "type": "body",
            "parameters": [{"type": "text", "text": "Ana"}, {"type": "text", "text": "45.000"}],
        }
    ]


def test_enviar_una_plantilla_de_autenticacion_lleva_el_codigo_tambien_en_el_boton(wa, red):
    """Unidad 8d-3 (IB-30): Meta pide el codigo dos veces, en el cuerpo y en el boton de copiarlo
    (documentacion de las plantillas de autenticacion con boton de copiar el codigo)."""
    red.responde(_wamid())
    wa.enviar_plantilla("573001112233", "codigo_ingreso", ["123456"], boton_codigo="123456")
    assert _cuerpo(red.ultima)["template"]["components"] == [
        {"type": "body", "parameters": [{"type": "text", "text": "123456"}]},
        {
            "type": "button",
            "sub_type": "url",
            "index": "0",
            "parameters": [{"type": "text", "text": "123456"}],
        },
    ]


def test_enviar_plantilla_sin_parametros(wa, red):
    red.responde(_wamid())
    wa.enviar_plantilla("573001112233", "bienvenida", idioma="es_CO")
    plantilla = _cuerpo(red.ultima)["template"]
    assert plantilla["components"] == []
    assert plantilla["language"] == {"code": "es_CO"}


@pytest.mark.parametrize(
    ("respuesta", "temporal"),
    [
        (httpx.Response(429), True),
        (httpx.Response(502), True),
        (_caida_de_red(), True),
        (httpx.Response(400, text="numero invalido"), False),
    ],
)
def test_whatsapp_clasifica_los_errores_para_saber_si_reintentar(wa, red, respuesta, temporal):
    red.responde(respuesta)
    with pytest.raises(whatsapp.ErrorWhatsApp) as error:
        wa.enviar_texto("573001112233", "hola")
    assert error.value.temporal is temporal


@pytest.mark.parametrize(
    "respuesta",
    [
        httpx.Response(
            400,
            json={"error": [{"code": 131042, "title": "Business eligibility payment issue"}]},
        ),
        httpx.Response(400, text="Could not send message due to lack of payment."),
    ],
)
def test_sin_saldo_en_360dialog_no_se_reintenta(wa, red, respuesta):
    """A cero, 360dialog detiene todo lo que sale (2026-12-02): no es un fallo pasajero, y se
    distingue de los demas para avisar a Administracion."""
    red.responde(respuesta)
    with pytest.raises(whatsapp.ErrorWhatsApp) as error:
        wa.enviar_texto("573001112233", "hola")
    assert error.value.sin_saldo is True
    assert error.value.temporal is False


def test_un_rechazo_cualquiera_no_es_falta_de_saldo(wa, red):
    red.responde(httpx.Response(400, text="numero invalido"))
    with pytest.raises(whatsapp.ErrorWhatsApp) as error:
        wa.enviar_texto("573001112233", "hola")
    assert error.value.sin_saldo is False


# --- Correo -----------------------------------------------------------------------------------


class SmtpFalso:
    """Sustituye a smtplib.SMTP: registra la conversacion y puede fallar a demanda."""

    instancias: list["SmtpFalso"] = []
    fallo: Exception | None = None

    def __init__(self, host, puerto, timeout):
        self.conexion = (host, puerto, timeout)
        self.pasos: list[str] = []
        self.enviado = None
        SmtpFalso.instancias.append(self)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def starttls(self):
        self.pasos.append("starttls")

    def login(self, usuario, clave):
        self.pasos.append(f"login:{usuario}:{clave}")

    def send_message(self, mensaje):
        if SmtpFalso.fallo:
            raise SmtpFalso.fallo
        self.enviado = mensaje


@pytest.fixture
def smtp(monkeypatch):
    SmtpFalso.instancias, SmtpFalso.fallo = [], None
    monkeypatch.setattr(smtplib, "SMTP", SmtpFalso)
    monkeypatch.setattr(settings, "SMTP_HOST", "smtp.timu.test")
    monkeypatch.setattr(settings, "SMTP_PORT", 587)
    monkeypatch.setattr(settings, "SMTP_USER", "")
    monkeypatch.setattr(settings, "SMTP_FROM", "TIMU <no-responder@timu.co>")
    return SmtpFalso


def test_correo_sin_servidor_no_se_envia(monkeypatch, smtp):
    monkeypatch.setattr(settings, "SMTP_HOST", "")
    assert correo.enviar("ana@correo.co", "Asunto", "Cuerpo") == "no_configurado"
    assert smtp.instancias == []


@pytest.mark.obligacion("9-03", "I-18")
def test_correo_con_tls_y_adjunto(smtp):
    pdf = b"%PDF-1.4 contrato"
    assert (
        correo.enviar(
            "ana@correo.co",
            "Su contrato",
            "Adjuntamos el contrato.",
            [("c.pdf", pdf, "application/pdf")],
        )
        == "enviado"
    )
    (sesion,) = smtp.instancias
    assert sesion.conexion == ("smtp.timu.test", 587, 15)
    assert sesion.pasos == ["starttls"], "sin usuario no se autentica"
    mensaje = sesion.enviado
    assert (mensaje["To"], mensaje["Subject"]) == ("ana@correo.co", "Su contrato")
    assert mensaje["From"] == "TIMU <no-responder@timu.co>"
    (adjunto,) = list(mensaje.iter_attachments())
    assert adjunto.get_filename() == "c.pdf"
    assert adjunto.get_content_type() == "application/pdf"
    assert adjunto.get_content() == pdf


def test_correo_se_autentica_si_hay_usuario(monkeypatch, smtp):
    monkeypatch.setattr(settings, "SMTP_USER", "envios")
    monkeypatch.setattr(settings, "SMTP_PASSWORD", "clave")
    correo.enviar("ana@correo.co", "Asunto", "Cuerpo")
    assert smtp.instancias[0].pasos == ["starttls", "login:envios:clave"]


@pytest.mark.parametrize(
    ("fallo", "temporal"),
    [
        (smtplib.SMTPRecipientsRefused({"ana@correo.co": (550, b"no existe")}), False),
        (smtplib.SMTPServerDisconnected("se cayo"), True),
        (ConnectionRefusedError("sin servidor"), True),
    ],
)
def test_correo_clasifica_los_errores_para_saber_si_reintentar(smtp, fallo, temporal):
    smtp.fallo = fallo
    with pytest.raises(correo.ErrorCorreo) as error:
        correo.enviar("ana@correo.co", "Asunto", "Cuerpo")
    assert error.value.temporal is temporal


# --- Google Maps ------------------------------------------------------------------------------


@pytest.fixture
def maps_key(monkeypatch):
    monkeypatch.setattr(settings, "GOOGLE_MAPS_API_KEY", "clave-maps")


def _matriz(*filas: list[dict], status: str = "OK") -> httpx.Response:
    return httpx.Response(200, json={"status": status, "rows": [{"elements": f} for f in filas]})


def _ok(metros: int, segundos: int) -> dict:
    return {"status": "OK", "distance": {"value": metros}, "duration": {"value": segundos}}


@pytest.mark.obligacion("C-07")
def test_distance_matrix_devuelve_metros_y_segundos_por_par(maps_key, red):
    red.responde(_matriz([_ok(1200, 300), {"status": "ZERO_RESULTS"}]))
    assert mapas.configurado()
    resultado = mapas.consultar([(4.6, -74.08)], [(4.65, -74.05), (4.7, -74.1)])
    assert resultado == [[(1200, 300), None]]
    params = red.ultima.url.params
    assert params["origins"] == "4.600000,-74.080000"
    assert params["destinations"] == "4.650000,-74.050000|4.700000,-74.100000"
    assert (params["mode"], params["units"], params["key"]) == ("driving", "metric", "clave-maps")


def test_distance_matrix_rechaza_consultas_por_encima_del_limite(maps_key, red):
    with pytest.raises(ValueError):
        mapas.consultar([(4.6, -74.0)] * 11, [(4.6, -74.0)] * 10)
    with pytest.raises(ValueError):
        mapas.consultar([(4.6, -74.0)] * 26, [(4.6, -74.0)])
    assert red.peticiones == [], "no se paga una consulta que Google iba a rechazar"


@pytest.mark.parametrize(
    "respuesta",
    [
        _matriz(status="OVER_QUERY_LIMIT"),
        _caida_de_red(),
        httpx.Response(200, text="<html>no es json</html>"),
    ],
)
def test_distance_matrix_no_disponible(maps_key, red, respuesta):
    red.responde(respuesta)
    with pytest.raises(mapas.ErrorMapas):
        mapas.consultar([(4.6, -74.0)], [(4.7, -74.1)])


def _geocodigo(*tipos: str, status: str = "OK", lat=4.65, lng=-74.05) -> httpx.Response:
    resultados = [{"types": list(tipos), "geometry": {"location": {"lat": lat, "lng": lng}}}]
    return httpx.Response(200, json={"status": status, "results": resultados})


def test_geocodificar_una_direccion_precisa(maps_key, red):
    red.responde(_geocodigo("street_address"))
    assert geocodificacion.geocodificar("Cra 7 # 72-41", "Bogotá") == (4.65, -74.05)
    params = red.ultima.url.params
    assert params["address"] == "Cra 7 # 72-41, Bogotá, Colombia"
    assert (params["region"], params["components"]) == ("co", "country:CO")


def test_geocodificar_sin_clave_no_consulta(monkeypatch, red):
    monkeypatch.setattr(settings, "GOOGLE_MAPS_API_KEY", "")
    assert geocodificacion.geocodificar("Cra 7 # 72-41", "Bogotá") is None
    assert red.peticiones == []


@pytest.mark.parametrize(
    "respuesta",
    [
        _geocodigo("locality", "political"),  # solo ubica la ciudad: no sirve para la ruta
        _geocodigo(status="ZERO_RESULTS"),
        httpx.Response(200, json={"status": "OK", "results": []}),
        _caida_de_red(),
        httpx.Response(200, text="no es json"),
    ],
)
def test_geocodificar_descarta_lo_impreciso_o_no_disponible(maps_key, red, respuesta):
    red.responde(respuesta)
    assert geocodificacion.geocodificar("Calle falsa 123", "Bogotá") is None


# --- Los archivos que llegan por WhatsApp (unidad 63e) -----------------------------------------

_LOOKASIDE = (
    "https://lookaside.fbsbx.com/whatsapp_business/attachments/"
    "?mid=1892&source=getMedia&ext=1757082791&hash=ARm1"
)


@pytest.mark.obligacion("6.19-08", parte="los archivos de la conversación")
def test_descargar_un_archivo_de_360dialog(wa, red):
    """GET /<media_id> da la URL de Meta (lookaside.fbsbx.com); se descarga por 360dialog
    cambiando ese dominio por el suyo y con la clave del numero (su documentacion, 2026-12-05)."""
    jpeg = b"\xff\xd8\xff\xe0" + b"0" * 10
    red.responde(
        httpx.Response(200, json={"url": _LOOKASIDE, "mime_type": "image/jpeg", "file_size": 14}),
        httpx.Response(200, content=jpeg),
    )
    assert wa.descargar_archivo("m1", limite=100) == jpeg
    pedir, bajar = red.peticiones
    assert str(pedir.url) == "https://waba-v2.360dialog.io/m1"
    assert (bajar.url.host, bajar.url.path) == (
        "waba-v2.360dialog.io",
        "/whatsapp_business/attachments/",
    )
    assert parse_qs(bajar.url.query.decode())["mid"] == ["1892"]
    assert {p.headers["D360-API-KEY"] for p in red.peticiones} == {"clave-360"}


def test_un_archivo_que_360dialog_rechaza_no_se_reintenta(wa, red):
    """Un 400 no se reintenta: cinco fallos en una hora bloquean ese numero una hora."""
    red.responde(httpx.Response(400, json={"error": {"message": "Invalid media id"}}))
    with pytest.raises(whatsapp.ErrorWhatsApp) as e:
        wa.descargar_archivo("m1", limite=100)
    assert not e.value.temporal
    # Lo que ve el equipo en el mensaje: en palabras, no la respuesta de 360dialog.
    assert e.value.para_mostrar == "360dialog no entregó el archivo"


def test_sin_clave_del_numero_no_se_pide_el_archivo(monkeypatch, red):
    monkeypatch.setattr(settings, "WHATSAPP_API_KEY_COMERCIAL", "")
    with pytest.raises(whatsapp.ErrorWhatsApp) as e:
        whatsapp.WhatsAppClient(LineaWhatsApp.COMERCIAL).descargar_archivo("m1", limite=100)
    assert e.value.para_mostrar == "el número no está conectado a 360dialog"
    assert red.peticiones == []


def test_un_archivo_que_pasa_del_limite_no_se_guarda(wa, red):
    """Si Meta dice el tamano, ni se descarga; si no lo dice, se corta al pasar del limite."""
    red.responde(httpx.Response(200, json={"url": _LOOKASIDE, "file_size": 101}))
    with pytest.raises(whatsapp.ErrorWhatsApp, match="supera"):
        wa.descargar_archivo("m1", limite=100)
    assert len(red.peticiones) == 1
    red.responde(
        httpx.Response(200, json={"url": _LOOKASIDE}),
        httpx.Response(200, content=b"x" * (2 * 1024 * 1024 + 1)),
    )
    with pytest.raises(whatsapp.ErrorWhatsApp, match="supera") as e:
        wa.descargar_archivo("m1", limite=2 * 1024 * 1024)
    assert not e.value.temporal
    assert e.value.para_mostrar == "pasa de 2 MB"


def test_descargar_un_archivo_con_la_red_caida_se_reintenta(wa, red):
    red.responde(httpx.Response(200, json={"url": _LOOKASIDE}), _caida_de_red())
    with pytest.raises(whatsapp.ErrorWhatsApp) as e:
        wa.descargar_archivo("m1", limite=100)
    assert e.value.temporal
