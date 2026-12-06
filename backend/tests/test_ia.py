"""Seccion 14 Capa de IA con control: prompts versionados, limite de gasto, registro,
uso comercial con paso a asesor, borrador veterinario y evaluacion antes de activar.

Ninguna prueba llama a la API real: el proveedor se sustituye por uno falso.
"""

import json
from decimal import Decimal
from types import SimpleNamespace

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select, text, update
from sqlalchemy.exc import DBAPIError

from app.core.config import settings
from app.core.enums import Rol
from app.core.tiempo import ahora, hoy
from app.integrations import claude
from app.modules.clinica import service as clinica
from app.modules.comercial.models import ConversacionComercial
from app.modules.comunicaciones.models import Mensaje
from app.modules.ia import guiones, service
from app.modules.ia.models import ConfiguracionIA, ConsultaIA, PromptIA
from tests import fabricas
from tests.conftest import crear_usuario, login
from tests.test_comercial import Chat


class ProveedorFalso:
    """Responde lo que la prueba programe y guarda lo que se le pidio."""

    def __init__(self) -> None:
        self.respuestas: list = []
        self.llamadas: list[dict] = []

    def __call__(self, sistema, entrada, *, esquema=None, max_tokens=2000, effort="low"):
        self.llamadas.append({"sistema": sistema, "entrada": entrada, "esquema": esquema})
        r = self.respuestas.pop(0) if self.respuestas else {"alcance": "fuera", "respuesta": ""}
        if isinstance(r, Exception):
            raise r
        rechazada = r == "RECHAZO"
        texto = "" if rechazada else (r if isinstance(r, str) else json.dumps(r))
        return claude.Respuesta(
            texto=texto,
            modelo="claude-opus-5-5",
            uso=claude.Uso(entrada=1000, salida=500),
            rechazada=rechazada,
            request_id="req_prueba",
        )


@pytest.fixture
def proveedor(monkeypatch) -> ProveedorFalso:
    falso = ProveedorFalso()
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", "clave-de-prueba")
    monkeypatch.setattr(claude, "completar", falso)
    return falso


async def _activo(db, codigo: str) -> PromptIA:
    """Version activa sin pasar por la API: evaluacion marcada como aprobada."""
    prompt = await db.run_sync(service.crear_version, codigo, "Prompt de prueba " * 10, None)
    prompt.evaluacion = {"total": 1, "aprobados": 1}
    prompt.evaluado_en = ahora()
    await db.run_sync(service.activar, prompt, None)
    return prompt


# --- Seccion 14 Punto unico, costo, presupuesto y registro -------------------------------------


@pytest.mark.unit
def test_costo_por_tokens():
    uso = claude.Uso(entrada=1000, salida=500, cache_lectura=10_000, cache_escritura=2000)
    # 1000*4 + 500*20 + 10000*0.4 + 2000*5 = 28000 por millon
    assert claude.costo("claude-opus-5-5", uso) == Decimal("0.028")
    # Un modelo sin precio conocido se cobra al mas caro: nunca se subestima el gasto.
    assert claude.costo("modelo-nuevo", claude.Uso(entrada=1_000_000)) == Decimal("10")


@pytest.mark.unit
def test_la_consulta_cachea_el_sistema_y_pide_json(monkeypatch):
    pedidos = []

    class Mensajes:
        def create(self, **kwargs):
            pedidos.append(kwargs)
            return SimpleNamespace(
                content=[SimpleNamespace(type="text", text='{"alcance": "dentro"}')],
                model="claude-opus-5-5",
                stop_reason="end_turn",
                usage=SimpleNamespace(
                    input_tokens=10,
                    output_tokens=5,
                    cache_read_input_tokens=100,
                    cache_creation_input_tokens=0,
                ),
            )

    cliente = SimpleNamespace(beta=SimpleNamespace(messages=Mensajes()))
    monkeypatch.setattr(claude, "_cliente", lambda: cliente)
    r = claude.completar("Guion fijo", "pregunta", esquema={"type": "object"})
    (pedido,) = pedidos
    assert pedido["system"][0]["cache_control"] == {"type": "ephemeral"}
    assert pedido["output_config"]["format"]["type"] == "json_schema"
    assert pedido["fallbacks"] == "default"
    assert (r.texto, r.uso.cache_lectura, r.rechazada) == ('{"alcance": "dentro"}', 100, False)


async def test_sin_clave_no_consulta_pero_registra(db):
    await _activo(db, "comercial_guion")
    with pytest.raises(service.IANoDisponible):
        await db.run_sync(service.consultar, "comercial_guion", "hola")
    estado = await db.scalar(select(ConsultaIA.estado))
    assert estado == "desactivada"


@pytest.mark.obligacion("14-11", "I-25")
async def test_limite_de_gasto_mensual(db, proveedor, monkeypatch):
    await _activo(db, "comercial_guion")
    # El tope minimo es US$ 1 (la base lo exige) y cada consulta cuesta 0,014: con un tope de
    # 0,02 se agota a la segunda sin hacer cien consultas.
    monkeypatch.setattr(service, "presupuesto", lambda _db: Decimal("0.02"))
    proveedor.respuestas = [{"alcance": "dentro", "respuesta": "ok"}] * 3
    await db.run_sync(service.consultar, "comercial_guion", "uno")
    await db.run_sync(service.consultar, "comercial_guion", "dos")
    with pytest.raises(service.IANoDisponible, match="presupuesto"):
        await db.run_sync(service.consultar, "comercial_guion", "tres")
    estados = list(await db.scalars(select(ConsultaIA.estado).order_by(ConsultaIA.created_at)))
    assert sorted(estados) == ["ok", "ok", "presupuesto_agotado"]
    assert len(proveedor.llamadas) == 2
    consumo = await db.run_sync(service.consumo)
    assert consumo["gasto_usd"] == pytest.approx(0.028)


@pytest.mark.obligacion("14-11", "I-25")
async def test_administracion_cambia_el_tope_y_nunca_lo_quita(client: AsyncClient, db, admin):
    """Seccion 14 El tope lo fija Administracion sin desplegar (decidido con el usuario el
    2026-11-20): se sube o se baja, nunca se quita, y la auditoria guarda quien lo cambio."""
    admin_id = admin.id  # antes de la peticion: despues, leerlo pediria la base fuera del bucle
    cabecera = await login(client, admin.email)
    resp = await client.put(
        "/api/v1/ia/presupuesto", json={"presupuesto_usd": 120.5}, headers=cabecera
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["presupuesto_usd"] == 120.5
    assert resp.json()["disponible_usd"] == 120.5
    assert await db.run_sync(service.presupuesto) == Decimal("120.50")
    for invalido in (0, 0.5, -10):
        resp = await client.put(
            "/api/v1/ia/presupuesto", json={"presupuesto_usd": invalido}, headers=cabecera
        )
        assert resp.status_code == 422, invalido
    cambio = await db.scalar(
        text(
            "SELECT usuario_id FROM auditoria WHERE entidad = 'configuracion_ia'"
            " AND accion = 'editar' ORDER BY created_at DESC LIMIT 1"
        )
    )
    assert cambio == admin_id
    # Ni saltandose la API: la base exige un tope.
    with pytest.raises(DBAPIError, match="ck_configuracion_ia_presupuesto_minimo"):
        async with db.begin_nested():
            await db.execute(update(ConfiguracionIA).values(presupuesto_mensual_usd=0))


async def test_rechazo_y_json_invalido_no_se_usan(db, proveedor):
    await _activo(db, "comercial_guion")
    proveedor.respuestas = ["RECHAZO", "esto no es json"]
    for _ in range(2):
        with pytest.raises(service.IANoDisponible):
            await db.run_sync(service.consultar, "comercial_guion", "x")
    assert set(await db.scalars(select(ConsultaIA.estado))) == {"rechazo", "error"}


# --- 6.11 Versiones y evaluacion ---------------------------------------------------------


@pytest.mark.obligacion("14-11")
async def test_no_se_activa_sin_pasar_la_evaluacion(client: AsyncClient, db, proveedor, headers):
    await db.run_sync(service.sembrar)
    await db.commit()
    v1 = await db.scalar(select(PromptIA).where(PromptIA.codigo == "comercial_guion"))
    assert (v1.version, v1.estado) == (1, "borrador")
    assert (
        await client.post(f"/api/v1/ia/prompts/{v1.id}/activacion", headers=headers)
    ).status_code == 422

    # Casos sembrados: dentro, fuera, fuera, fuera. Responde bien solo tres de cuatro.
    proveedor.respuestas = [
        {"alcance": "dentro", "respuesta": "Si, vamos a tu casa."},
        {"alcance": "fuera", "respuesta": ""},
        {"alcance": "dentro", "respuesta": "Claro, 50%"},  # error: inventa un descuento
        {"alcance": "fuera", "respuesta": ""},
    ]
    resultado = await db.run_sync(service.evaluar, v1)
    assert (resultado["total"], resultado["aprobados"]) == (4, 3)
    await db.commit()
    rechazo = await client.post(f"/api/v1/ia/prompts/{v1.id}/activacion", headers=headers)
    assert rechazo.status_code == 422 and "fallo 1 de 4" in rechazo.json()["detail"]


async def test_version_aprobada_reemplaza_a_la_anterior(
    client: AsyncClient, db, proveedor, headers
):
    anterior = await _activo(db, "comercial_guion")
    await db.run_sync(service.sembrar)  # agrega los casos de prueba
    nueva = await db.run_sync(service.crear_version, "comercial_guion", "Version dos " * 10, "v2")
    proveedor.respuestas = [
        {"alcance": "dentro", "respuesta": "Si, vamos a tu casa."},
        {"alcance": "fuera", "respuesta": ""},
        {"alcance": "fuera", "respuesta": ""},
        {"alcance": "fuera", "respuesta": ""},
    ]
    await db.run_sync(service.evaluar, nueva)
    # La evaluacion uso el texto de ESTA version, no el de la activa.
    assert all(llamada["sistema"].startswith("Version dos") for llamada in proveedor.llamadas)
    await db.commit()
    resp = await client.post(f"/api/v1/ia/prompts/{nueva.id}/activacion", headers=headers)
    assert resp.status_code == 200 and resp.json()["estado"] == "activo"
    await db.refresh(anterior)
    assert anterior.estado == "retirado"


async def test_evaluar_se_encola_al_worker(client: AsyncClient, db, headers, tareas):
    await db.run_sync(service.sembrar)
    prompt = await db.scalar(select(PromptIA))
    prompt_id = str(prompt.id)
    await db.commit()
    resp = await client.post(f"/api/v1/ia/prompts/{prompt_id}/evaluacion", headers=headers)
    assert resp.status_code == 202
    assert await tareas.de("ia.evaluar_prompt") == [(prompt_id,)]


# --- 6.11 Comercial ----------------------------------------------------------------------


@pytest.fixture
async def comerciales(db):
    await crear_usuario(db, "vende@timu.co", Rol.COMERCIAL)


@pytest.mark.obligacion("B-30", "I-23")
async def test_pregunta_abierta_dentro_del_guion(db, proveedor, comerciales):
    await _activo(db, "comercial_guion")
    chat = Chat(db)
    await chat.escribir("Hola")
    proveedor.respuestas = [{"alcance": "dentro", "respuesta": "Si, vamos a tu casa con todo."}]
    respuesta = await chat.escribir("Ustedes vienen a la casa a vacunar?")
    assert "vamos a tu casa" in respuesta and "*menu*" in respuesta
    conv = await db.scalar(select(ConversacionComercial))
    assert (conv.estado, conv.fallos) == ("automatica", 0)
    # El modelo recibio los planes vigentes como contexto, no inventados.
    assert "Planes vigentes" in proveedor.llamadas[0]["entrada"]


@pytest.mark.obligacion("6.5-06", parte="la atención según el municipio")
async def test_la_ia_comercial_sabe_donde_no_se_va_a_domicilio(db, proveedor, comerciales):
    """Decidido con el usuario el 2026-12-06 (D7): con los planes, el modelo recibe donde no se
    va a domicilio, para no prometer visitas en casa en Girardota."""
    await _activo(db, "comercial_guion")
    chat = Chat(db)
    await chat.escribir("Hola")
    proveedor.respuestas = [{"alcance": "dentro", "respuesta": "En Girardota es por reembolso."}]
    await chat.escribir("Vienen a la casa en Girardota?")
    entrada = proveedor.llamadas[0]["entrada"]
    assert "Atención en casa por municipio" in entrada
    assert "En Girardota no tenemos atención a domicilio" in entrada
    assert entrada.index("Atención en casa") < entrada.index("Mensaje de la persona")


@pytest.mark.obligacion("I-23")
async def test_pregunta_fuera_del_guion_pasa_a_asesor(db, proveedor, comerciales):
    await _activo(db, "comercial_guion")
    chat = Chat(db)
    await chat.escribir("Hola")
    proveedor.respuestas = [{"alcance": "fuera", "respuesta": ""}]
    await chat.escribir("Mi perro vomita sangre, que le doy?")
    conv = await db.scalar(select(ConversacionComercial))
    assert conv.estado == "con_asesor"


async def test_sin_ia_el_bot_sigue_como_antes(db, comerciales):
    chat = Chat(db)
    await chat.escribir("Hola")
    assert "No te entendi" in await chat.escribir("Ustedes vienen a la casa a vacunar?")


# --- 6.17 Borrador veterinario -----------------------------------------------------------


@pytest.mark.obligacion("6.17-09", "B-30")
async def test_borrador_para_el_profesional_nunca_se_envia(
    client: AsyncClient, db, proveedor, tareas
):
    await _activo(db, "veterinario_borrador")
    familia, _ = await fabricas.afiliada(db, hoy())
    medica = await crear_usuario(db, "vet@timu.co", Rol.MEDICO)
    solicitud = await db.run_sync(
        lambda s: clinica.solicitar_virtual(
            s, familia.mascotas[0].id, "Tiene diarrea desde ayer", canal="portal"
        )
    )
    await db.run_sync(clinica.tomar, solicitud, medica.id)
    solicitud_id = str(solicitud.id)
    await db.commit()

    resp = await client.post(
        f"/api/v1/clinica/virtual/{solicitud_id}/borrador",
        headers=await login(client, "vet@timu.co"),
    )
    assert resp.status_code == 202
    assert await tareas.de("ia.borrador_veterinario") == [(solicitud_id,)]

    proveedor.respuestas = [
        {
            "borrador": "Observa si sigue comiendo y ofrece agua.",
            "senales_alarma": ["sangre en heces", "decaimiento"],
            "recomendar_presencial": False,
        }
    ]
    await db.run_sync(service.borrador_veterinario, solicitud.id)
    await db.refresh(solicitud)
    assert solicitud.borrador_ia["senales_alarma"] == ["sangre en heces", "decaimiento"]
    assert solicitud.estado == "en_atencion"  # sigue esperando la respuesta del profesional
    enviados = await db.scalar(
        select(func.count()).select_from(Mensaje).where(Mensaje.familia_id == familia.id)
    )
    assert enviados == 0


# --- Administracion de la capa de IA por API --------------------------------------------------


async def test_versiones_de_prompt_por_api(client: AsyncClient, db, headers):
    url = "/api/v1/ia/prompts"
    sembrado = (await client.post(f"{url}/sembrar", headers=headers)).json()
    assert sembrado["creados"] > 0
    assert (await client.post(f"{url}/sembrar", headers=headers)).json() == {
        "creados": 0
    }, "sembrar no duplica lo que ya existe"

    nueva = await client.post(
        url,
        json={"codigo": "comercial_guion", "sistema": "Instrucciones nuevas " * 5, "nota": "v2"},
        headers=headers,
    )
    assert nueva.status_code == 201
    assert (nueva.json()["version"], nueva.json()["estado"]) == (2, "borrador")
    corta = await client.post(
        url, json={"codigo": "comercial_guion", "sistema": "corto"}, headers=headers
    )
    assert corta.status_code == 422
    desconocido = await client.post(
        url, json={"codigo": "otro", "sistema": "x" * 60}, headers=headers
    )
    assert desconocido.status_code == 422

    comerciales = (
        await client.get(url, params={"codigo": "comercial_guion"}, headers=headers)
    ).json()
    assert [p["version"] for p in comerciales] == [2, 1], "la mas reciente primero"
    todos = (await client.get(url, headers=headers)).json()
    assert {p["codigo"] for p in todos} == {"comercial_guion", "veterinario_borrador"}


async def test_casos_de_prueba_por_api(client: AsyncClient, headers):
    url = "/api/v1/ia/casos"
    caso = {
        "prompt_codigo": "veterinario_borrador",
        "nombre": "Sangrado",
        "entrada": "Vomita sangre",
        "esperado": {"campo": "recomendar_presencial", "igual": True},
    }
    creado = await client.post(url, json=caso, headers=headers)
    assert creado.status_code == 201, creado.text
    assert creado.json()["esperado_texto"] == "Recomendar atención presencial: sí"
    # Lo que el evaluador no entiende no se comprueba: el caso aprobaria siempre.
    for malo in ({"presencial": True}, {"campo": "alcance"}, {}):
        resp = await client.post(url, json={**caso, "esperado": malo}, headers=headers)
        assert resp.status_code == 422, malo
    await client.post(
        url, json={**caso, "prompt_codigo": "comercial_guion", "nombre": "Precio"}, headers=headers
    )
    assert (
        await client.post(url, json={**caso, "nombre": "x"}, headers=headers)
    ).status_code == 422

    assert [c["nombre"] for c in (await client.get(url, headers=headers)).json()] == [
        "Precio",
        "Sangrado",
    ]
    vet = (
        await client.get(url, params={"prompt_codigo": "veterinario_borrador"}, headers=headers)
    ).json()
    assert [c["nombre"] for c in vet] == ["Sangrado"]


async def test_consultas_y_consumo_por_api(client: AsyncClient, db, headers):
    for codigo, estado, costo in (
        ("comercial_guion", "ok", "0.01"),
        ("comercial_guion", "error", "0"),
        ("veterinario_borrador", "ok", "0.02"),
    ):
        db.add(ConsultaIA(prompt_codigo=codigo, estado=estado, costo_usd=Decimal(costo)))
        await db.flush()
    await db.commit()

    url = "/api/v1/ia/consultas"
    assert len((await client.get(url, headers=headers)).json()) == 3
    assert [
        c["estado"]
        for c in (await client.get(url, params={"estado": "error"}, headers=headers)).json()
    ] == ["error"]
    vet = (
        await client.get(url, params={"prompt_codigo": "veterinario_borrador"}, headers=headers)
    ).json()
    assert [c["prompt_codigo"] for c in vet] == ["veterinario_borrador"]

    consumo = (await client.get("/api/v1/ia/consumo", headers=headers)).json()
    assert consumo["gasto_usd"] == pytest.approx(0.03)
    assert consumo["disponible_usd"] == pytest.approx(consumo["presupuesto_usd"] - 0.03)
    assert {(p["prompt"], p["estado"]) for p in consumo["por_prompt"]} == {
        ("comercial_guion", "ok"),
        ("comercial_guion", "error"),
        ("veterinario_borrador", "ok"),
    }


async def test_solo_la_administracion_gobierna_la_ia(client: AsyncClient, db):
    await crear_usuario(db, "vet@timu.co", Rol.MEDICO)
    medico = await login(client, "vet@timu.co")
    for ruta in (
        "/api/v1/ia/prompts",
        "/api/v1/ia/casos",
        "/api/v1/ia/consultas",
        "/api/v1/ia/consumo",
    ):
        assert (await client.get(ruta, headers=medico)).status_code == 403, ruta
    assert (await client.post("/api/v1/ia/prompts/sembrar", headers=medico)).status_code == 403


@pytest.mark.unit
@pytest.mark.parametrize(
    ("esperado", "texto"),
    [
        ({"campo": "alcance", "igual": "fuera"}, "El alcance: «fuera»"),
        ({"campo": "recomendar_presencial", "igual": True}, "Recomendar atención presencial: sí"),
        (
            {"no_vacio": "senales_alarma", "no_contiene": ["mg/kg", "mg por kg"]},
            "Trae señales de alarma; no menciona «mg/kg» ni «mg por kg»",
        ),
        ({"contiene": ["plan"]}, "Menciona «plan»"),
        ({}, "Cualquier respuesta"),
    ],
)
def test_lo_esperado_de_un_caso_se_dice_en_palabras(esperado, texto):
    """DEU-26: Administracion no lee el JSON con que se evalua un caso."""
    assert service.describir_esperado(esperado) == texto


@pytest.mark.obligacion("6.2-06")
def test_el_guion_no_promete_que_al_pagar_se_reactiva_al_instante():
    """Respuesta 48 de TIMU (espera obligatoria desde el 2026-12-04): la cobertura vuelve 24 horas
    habiles despues de confirmado el pago. El guion decia que se reactivaba sola al pagar."""
    comercial = guiones.PROMPTS["comercial_guion"]
    assert "se reactiva sola" not in comercial
    assert "24 horas habiles despues" in comercial
