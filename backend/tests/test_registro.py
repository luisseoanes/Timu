"""6.1 Registro en linea: ciudad, peludos con su plan, pago y formulario posterior."""

from datetime import datetime, timedelta
from decimal import Decimal
from urllib.parse import parse_qs, urlparse
from uuid import UUID

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select, text

from app.core.config import settings
from app.core.database import ContextoDb, fijar_contexto
from app.core.enums import Rol
from app.core.tiempo import ahora, hoy
from app.modules.afiliaciones import registro
from app.modules.afiliaciones.models import SolicitudAfiliacion
from app.modules.cartera import pasarela
from app.modules.cartera.models import Contrato, Cuota, Pago
from app.modules.comercial import service as comercial
from app.modules.comercial.models import Interesado
from app.modules.comunicaciones.models import Mensaje
from app.modules.familias.models import ContactoFamilia, Familia
from app.modules.institucional import service as institucional
from app.modules.preventivos.models import EventoPreventivo
from app.modules.tareas.models import Tarea
from scripts import seed
from tests import fabricas
from tests.conftest import crear_usuario, login
from tests.test_cartera import _evento

pytestmark = pytest.mark.integration

API = "/api/v1/afiliaciones/registro"


@pytest.fixture
async def timu(db, monkeypatch) -> dict[str, UUID]:
    """Los planes de TIMU (Medellin y Bogota) y la pasarela de pruebas."""
    monkeypatch.setattr(settings, "WOMPI_EVENTS_SECRET", "secreto-eventos")
    monkeypatch.setattr(settings, "WOMPI_INTEGRITY_SECRET", "secreto-integridad")
    planes = {p.codigo: p.id for p in await db.run_sync(seed.crear_planes_timu)}
    await db.run_sync(fabricas.plantillas_aprobadas)
    await db.commit()
    return planes


def _registro(timu, **cambios) -> dict:
    datos = {
        "ciudad": "Medellín",
        "peludos": [
            {"nombre": "Luna", "especie": "felino", "plan_id": str(timu["colita_feliz"])},
            {"nombre": "Max", "especie": "canino", "plan_id": str(timu["mi_amigo_fiel"])},
        ],
        "periodicidad": "mensual",
        "contacto": {"nombre": "Ana Ruiz", "telefono": "3001234567", "email": "ana@correo.co"},
        "acepta_condiciones": True,
        "acepta_tratamiento_datos": True,
    }
    return {**datos, **cambios}


def _formulario(token: str, documento: str = "52111222", **cambios) -> dict:
    datos = {
        "token": token,
        "titular": {
            "titular_nombre": "Ana Ruiz Gomez",
            "tipo_documento": "CC",
            "documento": documento,
            "telefono": "3001234567",
            "email": "ana@correo.co",
            "barrio": "El Poblado",
            "direccion": "Calle 10 # 43-12",
            "complemento": "Torre 2 apto 501",
        },
        "contactos": [{"nombre": "Pedro Ruiz", "telefono": "3009876543", "relacion": "esposo"}],
        "clave": "clave-segura-1",
        "peludos": [
            {
                "posicion": 1,
                "nombre": "Lunita",
                "sexo": "hembra",
                "fecha_nacimiento": "2022-01-01",
                "peso_kg": 4.2,
            },
            {"posicion": 2, "nombre": "Max", "fecha_nacimiento": "2020-06-01", "peso_kg": 18},
        ],
    }
    return {**datos, **cambios}


async def _pagar(db, referencia: str, valor: Decimal) -> None:
    evento, _ = await db.run_sync(pasarela.registrar_evento, _evento(referencia, int(valor * 100)))
    assert await db.run_sync(pasarela.procesar_evento, evento.id) == "procesado"
    await db.commit()


async def _iniciar_y_pagar(client, db, timu, **cambios) -> dict:
    inicio = await client.post(API, json=_registro(timu, **cambios))
    assert inicio.status_code == 201, inicio.text
    datos = inicio.json()
    await _pagar(db, datos["referencia"], Decimal(datos["valor"]))
    return datos


async def test_la_ciudad_y_los_planes_salen_del_catalogo(client: AsyncClient, timu):
    # Las once donde TIMU afilia (respuesta 53): a las demas se les dice que aun no hay planes.
    ciudades = (await client.get(f"{API}/ciudades")).json()
    assert ciudades == sorted(seed.MUNICIPIOS) and "Envigado" in ciudades and len(ciudades) == 11
    bogota = (await client.get(f"{API}/planes", params={"ciudad": "bogota"})).json()
    assert [p["codigo"] for p in bogota] == ["colita_feliz", "mi_amigo_fiel"]
    assert bogota[0]["tarifas"][0] == {"peludos": 1, "valor": "35500.00"}
    cotizacion = await client.post(
        f"{API}/cotizacion",
        json={
            "ciudad": "Medellín",
            "peludos": [{"especie": "felino", "plan_id": str(timu["colita_feliz"])}],
        },
    )
    anual = next(c for c in cotizacion.json() if c["periodicidad"] == "anual")
    assert (anual["valor_periodo"], anual["descuento"]) == ("378000.00", True)


@pytest.mark.obligacion("6.5-06", parte="la atención según el municipio")
async def test_la_web_publica_sabe_donde_no_se_va_a_domicilio(client: AsyncClient):
    """Respuesta 63 de TIMU (unidad 70): el registro, la portada y la pagina del plan lo dicen de
    frente al elegir la ciudad. Solo los municipios que no son a domicilio, con el texto que lee
    la familia; sin sesion."""
    atencion = (await client.get(f"{API}/atencion-en-casa")).json()
    assert {a["ciudad"]: a["modo_atencion"] for a in atencion} == {
        "Barbosa": "sin_domicilio",
        "Copacabana": "zona_centrica",
        "Girardota": "sin_domicilio",
    }
    girardota = next(a for a in atencion if a["ciudad"] == "Girardota")
    assert girardota["texto"].startswith("En Girardota no tenemos atención a domicilio")


@pytest.mark.obligacion("6.5-06", parte="la atención según el municipio")
async def test_el_modelo_del_contrato_en_girardota_dice_que_no_hay_domicilio(
    client: AsyncClient, timu, monkeypatch
):
    """La familia escribe la ciudad como quiere: el modelo busca el municipio por su nombre."""
    from app.modules.afiliaciones import documento

    recibido: dict = {}
    original = documento.generar_modelo
    monkeypatch.setattr(
        documento, "generar_modelo", lambda **kw: (recibido.update(kw), original(**kw))[1]
    )
    cuerpo = {
        "ciudad": "girardota",
        "periodicidad": "mensual",
        "peludos": [{"nombre": "Toby", "especie": "canino", "plan_id": str(timu["mi_amigo_fiel"])}],
    }
    resp = await client.post(f"{API}/contrato-modelo", json=cuerpo)
    assert resp.status_code == 200, resp.text
    assert recibido["donde"].startswith("En Girardota no tenemos atención a domicilio")


async def test_la_aceptacion_en_la_web_guarda_su_fecha_y_su_medio(client: AsyncClient, db, timu):
    resp = await client.post(API, json=_registro(timu))
    assert resp.status_code == 201, resp.text
    solicitud = await db.scalar(select(SolicitudAfiliacion))
    assert solicitud.aceptacion["medio"] == "formulario_web"
    assert solicitud.aceptacion["fecha"][:10] and solicitud.aceptacion["version_terminos"]


async def test_el_modelo_del_contrato_se_lee_antes_de_pagar_sin_guardar_nada(
    client: AsyncClient, db, timu
):
    """R3-PUB-02: la familia acepta un contrato que puede leer. El modelo lleva lo elegido con
    el precio que cobra el backend, y no crea solicitud, familia ni pago."""
    cuerpo = {
        "ciudad": "medellin",
        "periodicidad": "trimestral",
        "peludos": [{"nombre": "Toby", "especie": "canino", "plan_id": str(timu["mi_amigo_fiel"])}],
    }
    resp = await client.post(f"{API}/contrato-modelo", json=cuerpo)
    assert resp.status_code == 200, resp.text
    assert resp.headers["content-type"] == "application/pdf"
    assert resp.content.startswith(b"%PDF")
    assert "modelo-contrato-timu.pdf" in resp.headers["content-disposition"]
    assert await db.scalar(select(func.count()).select_from(SolicitudAfiliacion)) == 0
    # Un plan que no se vende para la especie no da modelo: el mismo calculo que cobra.
    gato_en_otro = {**cuerpo, "peludos": [{**cuerpo["peludos"][0], "especie": "tortuga"}]}
    assert (await client.post(f"{API}/contrato-modelo", json=gato_en_otro)).status_code == 422


async def test_el_contacto_de_timu_sale_de_los_datos_de_timu(client: AsyncClient, db):
    """R3-PUB-04: el WhatsApp lo escribe Administracion, ya no una variable de entorno."""
    assert (await client.get(f"{API}/contacto")).json() == {"whatsapp": None}
    await db.run_sync(institucional.actualizar, {"whatsapp": "+573001112233"})
    await db.commit()
    assert (await client.get(f"{API}/contacto")).json() == {"whatsapp": "+573001112233"}


@pytest.mark.obligacion("6.12-04")
async def test_el_valor_lo_calcula_el_backend_y_no_hay_familia_hasta_el_formulario(
    client: AsyncClient, db, timu
):
    inicio = await client.post(API, json=_registro(timu, periodicidad="trimestral"))
    assert inicio.status_code == 201, inicio.text
    datos = inicio.json()
    # 2 peludos: tarifa de 2 de cada plan (30.500 + 61.000) por tres meses, sin descuento.
    assert datos["valor"] == "274500.00"
    enlace = parse_qs(urlparse(datos["enlace_pago"]).query)
    assert enlace["amount-in-cents"] == ["27450000"]
    assert enlace["customer-data:email"] == ["ana@correo.co"]
    assert len(datos["token"]) > 20
    solicitud = await db.scalar(
        select(SolicitudAfiliacion).where(
            SolicitudAfiliacion.referencia_pago == datos["referencia"]
        )
    )
    assert (solicitud.familia_id, solicitud.ciudad, solicitud.estado) == (
        None,
        "Medellín",
        "pendiente_pago",
    )
    assert solicitud.contacto_telefono == "+573001234567"
    assert solicitud.token_hash != datos["token"]  # solo la huella
    pago = await db.get(Pago, solicitud.pago_id)
    assert (pago.familia_id, pago.valor) == (None, Decimal("274500.00"))
    assert await db.scalar(select(func.count()).select_from(Familia)) == 0


@pytest.mark.parametrize(
    ("cambios", "mensaje"),
    [
        ({"acepta_condiciones": False}, "aceptar las condiciones"),
        ({"sitio_web": "http://spam"}, "rechazada"),
        ({"ciudad": "Cali"}, "cobertura en Cali"),
    ],
)
async def test_rechaza_sin_aceptar_un_bot_o_una_ciudad_sin_cobertura(
    client: AsyncClient, timu, cambios, mensaje
):
    resp = await client.post(API, json=_registro(timu, **cambios))
    assert resp.status_code == 422 and mensaje in resp.text


async def test_rechaza_nombres_repetidos_y_planes_que_no_se_venden_en_la_ciudad(
    client: AsyncClient, timu
):
    repetidos = _registro(timu)
    repetidos["peludos"][1]["nombre"] = " luna "
    resp = await client.post(API, json=repetidos)
    assert resp.status_code == 422 and "nombre distinto" in resp.text
    bogota = _registro(timu, ciudad="Bogotá")
    bogota["peludos"][1]["plan_id"] = str(timu["amigos_por_siempre"])
    resp = await client.post(API, json=bogota)
    assert resp.status_code == 422 and "no esta disponible en Bogotá" in resp.text


@pytest.mark.obligacion("9-03", "I-18")
async def test_el_pago_deja_el_registro_pagado_y_envia_el_enlace(client: AsyncClient, db, timu):
    datos = await _iniciar_y_pagar(client, db, timu)
    consulta = (await client.post(f"{API}/consulta", json={"token": datos["token"]})).json()
    assert consulta["estado"] == "pagada"
    assert [(p["nombre"], p["valor_mensual"]) for p in consulta["peludos"]] == [
        ("Luna", "30500.00"),
        ("Max", "61000.00"),
    ]
    # La manada que pago se dice con el nombre y el color de cada plan (R3-PUB-02).
    assert all(p["plan_nombre"] and p["plan_color"] for p in consulta["peludos"])
    correo = await db.scalar(select(Mensaje).where(Mensaje.destino == "ana@correo.co"))
    whatsapp = await db.scalar(select(Mensaje).where(Mensaje.plantilla == "completar_afiliacion"))
    assert whatsapp is not None and whatsapp.destino == "+573001234567"
    # Completar los datos no activa la afiliacion: la deja para Comercial (unidad 8d-3, IB-34).
    assert "Para que revisemos tu afiliacion" in correo.contenido
    assert "/afiliacion/completar?token=" in correo.contenido
    # El token del enlace tambien abre el registro.
    token_enlace = correo.contenido.split("token=")[1].split()[0]
    otra = await client.post(f"{API}/consulta", json={"token": token_enlace})
    assert otra.json()["estado"] == "pagada"


@pytest.mark.obligacion("9-03")
async def test_sin_servidor_de_correo_el_enlace_de_la_afiliacion_llega_solo_por_whatsapp(
    client: AsyncClient, db, timu, monkeypatch
):
    """Unidad 8d-3 (lo que dice el Inicio del administrador): sin servidor, el correo con el enlace
    para completar la afiliacion queda sin enviar y el WhatsApp sale igual."""
    from app.modules.comunicaciones import service as comunicaciones

    monkeypatch.setattr(settings, "SMTP_HOST", "")
    await _iniciar_y_pagar(client, db, timu)
    correo = await db.scalar(select(Mensaje).where(Mensaje.destino == "ana@correo.co"))
    whatsapp = await db.scalar(select(Mensaje).where(Mensaje.plantilla == "completar_afiliacion"))
    assert await db.run_sync(comunicaciones.procesar_envio, correo.id) == "sin_configurar"
    assert whatsapp is not None and whatsapp.estado == "encolado"


async def _comercial(client, db) -> dict[str, str]:
    await crear_usuario(db, "ventas@timu.co", Rol.COMERCIAL)
    return await login(client, "ventas@timu.co")


async def _por_aprobar(db) -> SolicitudAfiliacion:
    return await db.scalar(
        select(SolicitudAfiliacion).where(SolicitudAfiliacion.estado == "por_aprobar")
    )


async def _aprobar(client, db) -> None:
    """Respuesta 52 de TIMU: Comercial aprueba la afiliacion antes de activarla."""
    solicitud_id = (await _por_aprobar(db)).id
    h = await _comercial(client, db)
    resp = await client.post(f"/api/v1/afiliaciones/{solicitud_id}/aprobacion", headers=h)
    assert resp.status_code == 200, resp.text
    assert resp.json()["estado"] == "completada"


@pytest.mark.obligacion("6.12-01", parte="la aprobación de Comercial antes de activar")
async def test_el_formulario_deja_la_afiliacion_por_aprobar_con_el_portal_abierto(
    client: AsyncClient, db, timu
):
    """Respuesta 52 de TIMU (2026-12-04): cada afiliacion nueva la revisa y la aprueba
    Comercial antes de activarla. Decidido con el usuario el 2026-12-05: la ficha y el portal se
    crean (6.12 pide el perfil automatico), pero el contrato, la cuota, el calendario preventivo y
    la bienvenida esperan a la aprobacion, y Comercial recibe una tarea."""
    datos = await _iniciar_y_pagar(client, db, timu)
    resp = await client.post(f"{API}/completar", json=_formulario(datos["token"]))
    assert resp.status_code == 200, resp.text
    assert resp.json()["estado"] == "por_aprobar"
    # A la familia no se le nombra el area: «nuestro equipo» (pedido por el usuario el 2026-12-05).
    assert "nuestro equipo" in resp.json()["mensaje"].lower()
    assert "Comercial" not in resp.json()["mensaje"]
    assert settings.COOKIE_NAME in resp.cookies

    familia = await db.scalar(select(Familia).where(Familia.documento == "52111222"))
    assert familia.estado == "prospecto" and familia.por_aprobar_desde is not None
    assert await db.scalar(select(Contrato).where(Contrato.familia_id == familia.id)) is None
    plantillas = set(
        await db.scalars(select(Mensaje.plantilla).where(Mensaje.familia_id == familia.id))
    )
    assert "bienvenida" not in plantillas
    tarea = await db.scalar(select(Tarea).where(Tarea.titulo.startswith("Aprobar la afiliación")))
    assert (tarea.area, tarea.prioridad, tarea.familia_id) == ("comercial", "alta", familia.id)
    # El portal ve que la afiliacion esta en revision.
    mia = await client.get("/api/v1/portal/mi-familia")
    assert mia.json()["por_aprobar_desde"] is not None
    # El formulario no se repite.
    otra_vez = await client.post(f"{API}/completar", json=_formulario(datos["token"]))
    assert otra_vez.json()["estado"] == "por_aprobar"


@pytest.mark.obligacion("6.12-02", "6.12-03", "6.12-04", "6.12-05", "6.12-07", "9-02", "I-28")
async def test_al_aprobarla_comercial_se_crea_la_afiliacion_desde_ese_dia(
    client: AsyncClient, db, timu, almacenamiento, monkeypatch
):
    """La cobertura, el periodo pagado y la renovacion cuentan desde la aprobacion (decidido con
    el usuario el 2026-12-05): la familia no pierde los dias que tarda la revision."""
    from app.modules.afiliaciones import service as afiliaciones

    datos = await _iniciar_y_pagar(client, db, timu)
    resp = await client.post(f"{API}/completar", json=_formulario(datos["token"]))
    assert resp.json()["estado"] == "por_aprobar", resp.text
    dia_de_la_aprobacion = hoy() + timedelta(days=2)
    monkeypatch.setattr(afiliaciones, "hoy", lambda: dia_de_la_aprobacion)
    await _aprobar(client, db)

    familia = await db.scalar(select(Familia).where(Familia.documento == "52111222"))
    await db.refresh(familia, ["mascotas"])
    assert (familia.estado, familia.barrio, familia.complemento) == (
        "activa",
        "El Poblado",
        "Torre 2 apto 501",
    )
    assert familia.por_aprobar_desde is None
    tarea = await db.scalar(select(Tarea).where(Tarea.titulo.startswith("Aprobar la afiliación")))
    assert tarea.estado == "cerrada"
    # El nombre se corrige en el formulario; la especie no se cambia.
    assert sorted((m.nombre, m.especie) for m in familia.mascotas) == [
        ("Lunita", "felino"),
        ("Max", "canino"),
    ]
    contactos = await db.scalar(
        select(func.count())
        .select_from(ContactoFamilia)
        .where(ContactoFamilia.familia_id == familia.id)
    )
    assert contactos == 1
    contrato = await db.scalar(select(Contrato).where(Contrato.familia_id == familia.id))
    assert contrato.valor_periodo == Decimal("91500.00")
    assert contrato.fecha_inicio == dia_de_la_aprobacion
    cuota = await db.scalar(select(Cuota).where(Cuota.contrato_id == contrato.id))
    assert cuota.estado == "pagada"
    assert len(contrato.evidencia_aceptacion["sha256_documento"]) == 64
    assert any(c.startswith("contrato/") for c in almacenamiento.objetos)
    preventivos = await db.scalar(
        select(func.count())
        .select_from(EventoPreventivo)
        .where(EventoPreventivo.mascota_id.in_([m.id for m in familia.mascotas]))
    )
    assert preventivos > 0
    plantillas = set(
        await db.scalars(select(Mensaje.plantilla).where(Mensaje.familia_id == familia.id))
    )
    assert "bienvenida" in plantillas and "activar_cuenta" not in plantillas
    # El enlace del formulario salio antes de que existiera la familia: ahora es suyo, sale en
    # su historial y se anonimiza con ella.
    previos = (
        select(func.count())
        .select_from(Mensaje)
        .where(Mensaje.destino.in_(["ana@correo.co", "+573001234567"]))
    )
    assert await db.scalar(previos.where(Mensaje.familia_id.is_(None))) == 0
    assert await db.scalar(previos.where(Mensaje.familia_id == familia.id)) >= 2

    # Con la clave elegida entra al portal; el formulario no se repite.
    ingreso = await client.post(
        "/api/v1/auth/login", data={"username": "ana@correo.co", "password": "clave-segura-1"}
    )
    assert ingreso.status_code == 200
    otra_vez = await client.post(f"{API}/completar", json=_formulario(datos["token"]))
    assert otra_vez.json()["estado"] == "completada"
    assert await db.scalar(select(func.count()).select_from(Contrato)) == 1


@pytest.mark.obligacion("6.12-01", parte="la aprobación de Comercial antes de activar")
async def test_si_comercial_la_rechaza_dice_por_que_y_pide_devolver_el_pago(
    client: AsyncClient, db, timu
):
    """Decidido con el usuario el 2026-12-05: el rechazo lleva un motivo, la ficha no se activa,
    sale el aviso a la familia si su plantilla esta aprobada en Meta, y cartera recibe una tarea
    para devolver el pago, que la plataforma no devuelve sola."""
    datos = await _iniciar_y_pagar(client, db, timu)
    await client.post(f"{API}/completar", json=_formulario(datos["token"]))
    solicitud = await _por_aprobar(db)
    solicitud_id, pago_id = solicitud.id, solicitud.pago_id
    h = await _comercial(client, db)
    url = f"/api/v1/afiliaciones/{solicitud_id}/rechazo"
    assert (await client.post(url, json={"motivo": " "}, headers=h)).status_code == 422
    motivo = "La dirección queda fuera de la zona de cobertura"
    resp = await client.post(url, json={"motivo": f"{motivo}."}, headers=h)
    assert resp.status_code == 200, resp.text
    assert resp.json()["estado"] == "rechazada"

    await db.refresh(solicitud)
    assert solicitud.rechazo_motivo == f"{motivo}." and solicitud.decidida_en is not None
    familia = await db.get(Familia, solicitud.familia_id)
    await db.refresh(familia)
    assert familia.por_aprobar_desde is None and familia.dada_de_baja_en is not None
    assert familia.motivo_baja == f"Afiliación rechazada: {motivo}."
    assert await db.scalar(select(Contrato).where(Contrato.familia_id == familia.id)) is None
    aviso = await db.scalar(select(Mensaje).where(Mensaje.plantilla == "afiliacion_rechazada"))
    # La plantilla cierra la frase: el motivo va sin su punto (IB-31, unidad 9d).
    assert aviso.destino == "+573001234567" and motivo in aviso.variables
    devolver = await db.scalar(select(Tarea).where(Tarea.titulo.startswith("Devolver el pago")))
    assert (devolver.area, devolver.prioridad, devolver.familia_id) == (
        "cartera",
        "alta",
        familia.id,
    )
    assert "$91.500" in devolver.descripcion and datos["referencia"] in devolver.descripcion
    aprobar = await db.scalar(select(Tarea).where(Tarea.titulo.startswith("Aprobar la afiliación")))
    assert aprobar.estado == "cerrada"
    # Ya decidida, no se aprueba ni se rechaza otra vez.
    otra = await client.post(f"/api/v1/afiliaciones/{solicitud_id}/aprobacion", headers=h)
    assert otra.status_code == 422
    assert pago_id is not None


@pytest.mark.obligacion("6.12-01", parte="la aprobación de Comercial antes de activar")
async def test_quien_devuelve_el_pago_lo_registra_y_cierra_su_tarea(client: AsyncClient, db, timu):
    datos = await _iniciar_y_pagar(client, db, timu)
    await client.post(f"{API}/completar", json=_formulario(datos["token"]))
    solicitud = await _por_aprobar(db)
    solicitud_id, pago_id = solicitud.id, solicitud.pago_id
    h = await _comercial(client, db)
    await client.post(
        f"/api/v1/afiliaciones/{solicitud_id}/rechazo", json={"motivo": "Datos falsos"}, headers=h
    )
    # Devolver es de Administracion, que lleva el cobro (unidad 59).
    await crear_usuario(db, "cartera@timu.co", Rol.ADMINISTRACION)
    cobros = await login(client, "cartera@timu.co")
    familia_id = (await db.get(SolicitudAfiliacion, solicitud_id)).familia_id
    por_devolver = f"/api/v1/cartera/familias/{familia_id}/pagos-por-devolver"
    [pendiente] = (await client.get(por_devolver, headers=cobros)).json()
    assert pendiente["id"] == str(pago_id)
    url = f"/api/v1/cartera/pagos/{pago_id}/devolucion"
    resp = await client.post(url, json={"nota": "Transferencia Bancolombia 123"}, headers=cobros)
    assert resp.status_code == 200, resp.text
    pago = await db.get(Pago, pago_id)
    await db.refresh(pago)
    assert pago.estado == "reversado" and "Transferencia Bancolombia 123" in pago.notas
    devolver = await db.scalar(select(Tarea).where(Tarea.titulo.startswith("Devolver el pago")))
    assert devolver.estado == "cerrada"
    otra = await client.post(url, json={"nota": "otra vez"}, headers=cobros)
    assert otra.status_code == 422
    assert (await client.get(por_devolver, headers=cobros)).json() == []


async def test_el_motivo_del_rechazo_se_borra_al_anonimizar_la_familia(
    client: AsyncClient, db, timu, headers
):
    """Ley 1581: el motivo puede nombrar a la familia (migracion 0073)."""
    datos = await _iniciar_y_pagar(client, db, timu)
    await client.post(f"{API}/completar", json=_formulario(datos["token"]))
    solicitud = await _por_aprobar(db)
    solicitud_id, familia_id = solicitud.id, solicitud.familia_id
    h = await _comercial(client, db)
    motivo = "Ana Ruiz Gomez ya tiene una deuda con TIMU"
    await client.post(
        f"/api/v1/afiliaciones/{solicitud_id}/rechazo", json={"motivo": motivo}, headers=h
    )
    resp = await client.post(f"/api/v1/familias/{familia_id}/anonimizar", headers=headers)
    assert resp.status_code == 200, resp.text
    solicitud = await db.get(SolicitudAfiliacion, solicitud_id)
    await db.refresh(solicitud)
    assert solicitud.rechazo_motivo == "[anonimizado]"


async def test_solo_comercial_aprueba_una_afiliacion(client: AsyncClient, db, timu):
    datos = await _iniciar_y_pagar(client, db, timu)
    await client.post(f"{API}/completar", json=_formulario(datos["token"]))
    solicitud_id = (await _por_aprobar(db)).id
    await crear_usuario(db, "cartera@timu.co", Rol.ATENCION_CLIENTE)
    atencion = await login(client, "cartera@timu.co")
    resp = await client.post(f"/api/v1/afiliaciones/{solicitud_id}/aprobacion", headers=atencion)
    assert resp.status_code == 403


async def test_el_registro_mueve_el_embudo_comercial(client: AsyncClient, db, timu, almacenamiento):
    datos = await _iniciar_y_pagar(client, db, timu)
    # Quien pago y no completa el formulario ya esta en el embudo, con su contacto.
    interesado = await db.scalar(select(Interesado).where(Interesado.email == "ana@correo.co"))
    assert (interesado.etapa, interesado.origen, interesado.plan_sugerido) == (
        "en_afiliacion",
        "afiliacion",
        "colita_feliz",
    )
    assert interesado.familia_id is None
    resp = await client.post(f"{API}/completar", json=_formulario(datos["token"]))
    assert resp.json()["estado"] == "por_aprobar"
    await db.refresh(interesado)
    assert interesado.etapa == "en_afiliacion", "hasta que Comercial la apruebe"
    await _aprobar(client, db)
    await db.refresh(interesado)
    assert interesado.etapa == "afiliado" and interesado.familia_id is not None
    assert await db.scalar(select(func.count()).select_from(Interesado)) == 1
    embudo = await db.run_sync(comercial.embudo, hoy() - timedelta(days=1), hoy())
    assert embudo["por_etapa"]["afiliado"] == 1 and embudo["conversion"] == 1.0


async def test_comercial_lista_los_registros_que_aun_no_tienen_familia(
    client: AsyncClient, db, timu, equipo
):
    """Un registro en linea no tiene familia hasta el formulario: el listado de Comercial lo
    muestra con su contacto (la revision del 2026-11-20 encontro un 500)."""
    await client.post(API, json=_registro(timu))
    comercial = await login(client, equipo[Rol.COMERCIAL].email)
    resp = await client.get("/api/v1/afiliaciones", headers=comercial)
    assert resp.status_code == 200, resp.text
    [solicitud] = resp.json()
    assert (solicitud["familia_id"], solicitud["contacto_nombre"]) == (None, "Ana Ruiz")
    assert solicitud["ciudad"] == "Medellín"


async def test_antes_de_confirmar_el_pago_no_se_completa(client: AsyncClient, timu):
    inicio = (await client.post(API, json=_registro(timu))).json()
    resp = await client.post(f"{API}/completar", json=_formulario(inicio["token"]))
    assert resp.status_code == 422 and "confirmacion de tu pago" in resp.text


async def test_la_consulta_dice_si_la_pasarela_rechazo_el_pago(client: AsyncClient, db, timu):
    inicio = (await client.post(API, json=_registro(timu))).json()
    consulta = (await client.post(f"{API}/consulta", json={"token": inicio["token"]})).json()
    assert (consulta["estado"], consulta["estado_pago"]) == ("pendiente_pago", "pendiente")
    centavos = int(Decimal(inicio["valor"]) * 100)
    evento, _ = await db.run_sync(
        pasarela.registrar_evento, _evento(inicio["referencia"], centavos, "DECLINED")
    )
    await db.run_sync(pasarela.procesar_evento, evento.id)
    await db.commit()
    consulta = (await client.post(f"{API}/consulta", json={"token": inicio["token"]})).json()
    assert (consulta["estado"], consulta["estado_pago"]) == ("pendiente_pago", "rechazado")


async def test_un_token_que_no_existe_no_abre_nada(client: AsyncClient, timu):
    resp = await client.post(f"{API}/consulta", json={"token": "x" * 43})
    assert resp.status_code == 404


@pytest.mark.obligacion("6.12-02")
async def test_un_documento_existente_completa_su_ficha(client: AsyncClient, db, timu):
    existente = await db.run_sync(fabricas.familia, ciudad="Medellín", mascotas=0)
    existente.email = None
    documento = existente.documento
    await db.commit()
    datos = await _iniciar_y_pagar(client, db, timu)
    resp = await client.post(f"{API}/completar", json=_formulario(datos["token"], documento))
    assert resp.json()["estado"] == "por_aprobar", resp.text
    familias = list(await db.scalars(select(Familia).where(Familia.documento == documento)))
    assert len(familias) == 1
    await db.refresh(familias[0])
    # Llena lo que faltaba, sin sobrescribir lo que el equipo ya tenia.
    assert (familias[0].email, familias[0].titular_nombre) == ("ana@correo.co", "Ana Ruiz")


async def test_una_mascota_de_la_ficha_fuera_del_registro_va_a_revision(
    client: AsyncClient, db, timu
):
    """La tarifa depende de cuantos peludos hay: una mascota activa de la ficha que no se
    eligio en el registro no queda fuera sin que el equipo lo decida. Lo ve Comercial al
    aprobarla (unidad 66): la solicitud queda en error con su tarea."""
    existente = await db.run_sync(fabricas.familia, ciudad="Medellín")
    documento = existente.documento
    await db.commit()
    datos = await _iniciar_y_pagar(client, db, timu)
    resp = await client.post(f"{API}/completar", json=_formulario(datos["token"], documento))
    assert resp.json()["estado"] == "por_aprobar"
    solicitud_id = (await _por_aprobar(db)).id
    h = await _comercial(client, db)
    resp = await client.post(f"/api/v1/afiliaciones/{solicitud_id}/aprobacion", headers=h)
    assert resp.json()["estado"] == "error"
    assert await db.scalar(select(func.count()).select_from(Contrato)) == 0
    tarea = await db.scalar(select(Tarea).where(Tarea.clave.startswith("afiliacion_error:")))
    assert "Elige el plan de: Mascota0" in tarea.descripcion


async def test_con_un_contrato_vigente_no_se_afilia_dos_veces(client: AsyncClient, db, timu):
    plan = await db.run_sync(fabricas.plan, "otro")
    familia, _ = await fabricas.afiliada(db, hoy(), plan, ciudad="Medellín")
    documento = familia.documento
    await db.commit()
    datos = await _iniciar_y_pagar(client, db, timu)
    resp = await client.post(f"{API}/completar", json=_formulario(datos["token"], documento))
    assert resp.json()["estado"] == "revision"
    assert await db.scalar(select(func.count()).select_from(Contrato)) == 1
    tarea = await db.scalar(select(Tarea).where(Tarea.titulo.like("Registro en linea%")))
    assert tarea is not None and "suman los peludos" in tarea.descripcion
    solicitud = await db.scalar(
        select(SolicitudAfiliacion).where(
            SolicitudAfiliacion.referencia_pago == datos["referencia"]
        )
    )
    await db.refresh(solicitud)
    assert solicitud.estado == "error"


async def test_recuerda_a_las_24_horas_y_avisa_al_equipo_a_las_48(
    client: AsyncClient, db, timu, en_worker
):
    from app.workers.tasks.afiliaciones import recordar_registros

    datos = await _iniciar_y_pagar(client, db, timu)
    solicitud = await db.scalar(
        select(SolicitudAfiliacion).where(
            SolicitudAfiliacion.referencia_pago == datos["referencia"]
        )
    )
    primer_enlace = solicitud.token_enlace_hash
    assert await en_worker(recordar_registros) == {"recordados": 0, "tareas": 0}

    solicitud.pagada_en = ahora() - timedelta(hours=25)
    await db.flush()
    assert await en_worker(recordar_registros) == {"recordados": 1, "tareas": 0}
    await db.refresh(solicitud)
    assert solicitud.token_enlace_hash != primer_enlace  # enlace nuevo
    assert await en_worker(recordar_registros) == {"recordados": 0, "tareas": 0}

    solicitud.pagada_en = ahora() - timedelta(hours=49)
    await db.flush()
    assert await en_worker(recordar_registros) == {"recordados": 0, "tareas": 1}
    assert await en_worker(recordar_registros) == {"recordados": 0, "tareas": 0}


async def test_la_base_solo_deja_ver_a_publico_el_registro_de_sus_llaves(
    client: AsyncClient, db, timu
):
    """Si Python fallara, RLS sigue: sin las llaves de un registro, publico no lo ve."""
    uno = (await client.post(API, json=_registro(timu))).json()
    (await client.post(API, json=_registro(timu))).json()
    solicitud = await db.scalar(
        select(SolicitudAfiliacion).where(SolicitudAfiliacion.referencia_pago == uno["referencia"])
    )

    def como_publico(s, llaves: tuple) -> tuple[int, int, int]:
        fijar_contexto(s, ContextoDb(rol="publico", llaves=llaves))
        return (
            s.scalar(text("SELECT count(*) FROM solicitudes_afiliacion")),
            s.scalar(text("SELECT count(*) FROM peludos_solicitud")),
            s.scalar(text("SELECT count(*) FROM pagos")),
        )

    assert await db.run_sync(como_publico, ()) == (0, 0, 0)
    con_llaves = (("registro", str(solicitud.id)), ("referencia_pago", uno["referencia"]))
    assert await db.run_sync(como_publico, con_llaves) == (1, 2, 1)
    assert registro.RECORDAR_DESPUES < registro.TAREA_DESPUES


# --- Lo que no se paga: reintento, cierre a las 48 horas y borrado a los seis meses -----------


async def _rechazar(db, referencia: str, valor: Decimal, **tx) -> None:
    evento_wompi = _evento(referencia, int(valor * 100), "DECLINED", tx_id=f"tx-{referencia}")
    evento_wompi["data"]["transaction"].update(tx)
    evento, _ = await db.run_sync(pasarela.registrar_evento, evento_wompi)
    await db.run_sync(pasarela.procesar_evento, evento.id)
    await db.commit()


async def _envejecer_enlace(db, *referencias: str) -> None:
    """El ultimo enlace se dio hace 49 horas: pasa el plazo del cierre."""
    await db.execute(
        text(
            "UPDATE pagos SET created_at = now() - interval '49 hours'"
            " WHERE referencia_externa = ANY(:referencias)"
        ),
        {"referencias": list(referencias)},
    )
    await db.commit()


async def _solicitud(db, referencia: str) -> SolicitudAfiliacion:
    solicitud = await db.scalar(
        select(SolicitudAfiliacion).where(SolicitudAfiliacion.referencia_pago == referencia)
    )
    await db.refresh(solicitud)
    return solicitud


async def test_el_enlace_de_pago_vence_a_las_24_horas(client: AsyncClient, timu):
    inicio = (await client.post(API, json=_registro(timu))).json()
    vence = parse_qs(urlparse(inicio["enlace_pago"]).query)["expiration-time"][0]
    restante = datetime.fromisoformat(vence) - ahora()
    assert timedelta(hours=23, minutes=59) < restante <= timedelta(hours=24)


async def test_tras_un_rechazo_se_reintenta_en_la_misma_solicitud(client: AsyncClient, db, timu):
    inicio = (await client.post(API, json=_registro(timu))).json()
    token = {"token": inicio["token"]}
    # Mientras el pago no se rechaza no hay reintento: el primero aun puede aprobarse.
    assert (await client.post(f"{API}/reintentar", json=token)).status_code == 422
    await _rechazar(db, inicio["referencia"], Decimal(inicio["valor"]))

    resp = await client.post(f"{API}/reintentar", json=token)
    assert resp.status_code == 200, resp.text
    nuevo = resp.json()
    assert nuevo["referencia"] != inicio["referencia"]
    assert parse_qs(urlparse(nuevo["enlace_pago"]).query)["reference"] == [nuevo["referencia"]]
    consulta = (await client.post(f"{API}/consulta", json=token)).json()
    assert (consulta["estado"], consulta["estado_pago"]) == ("pendiente_pago", "pendiente")
    solicitud = await _solicitud(db, nuevo["referencia"])
    assert solicitud.referencias_anteriores == [inicio["referencia"]]
    assert await db.scalar(select(func.count()).select_from(SolicitudAfiliacion)) == 1

    # El pago nuevo completa el registro como el primero.
    await _pagar(db, nuevo["referencia"], Decimal(inicio["valor"]))
    assert (await client.post(f"{API}/consulta", json=token)).json()["estado"] == "pagada"


async def test_un_aprobado_con_la_referencia_anterior_paga_y_uno_doble_va_al_equipo(
    client: AsyncClient, db, timu
):
    """El reintento propio de Wompi aprueba con la referencia rechazada aunque ya hayamos
    dado otra: ese pago cuenta, y si despues tambien se paga el enlace nuevo, es doble."""
    inicio = (await client.post(API, json=_registro(timu))).json()
    valor = Decimal(inicio["valor"])
    await _rechazar(db, inicio["referencia"], valor)
    nuevo = (await client.post(f"{API}/reintentar", json={"token": inicio["token"]})).json()

    evento, _ = await db.run_sync(
        pasarela.registrar_evento, _evento(inicio["referencia"], int(valor * 100), tx_id="tx-2")
    )
    assert await db.run_sync(pasarela.procesar_evento, evento.id) == "procesado"
    await db.commit()
    solicitud = await _solicitud(db, inicio["referencia"])
    assert solicitud.estado == "pagada"
    assert solicitud.referencias_anteriores == [nuevo["referencia"]]
    vigente = await db.scalar(select(Pago).where(Pago.referencia_externa == nuevo["referencia"]))
    assert vigente.estado == "anulado"

    evento, _ = await db.run_sync(
        pasarela.registrar_evento, _evento(nuevo["referencia"], int(valor * 100), tx_id="tx-3")
    )
    await db.run_sync(pasarela.procesar_evento, evento.id)
    await db.commit()
    doble = await db.scalar(
        select(Tarea).where(Tarea.clave == f"registro_pago_doble:{nuevo['referencia']}")
    )
    assert doble is not None and doble.prioridad == "alta"
    await db.refresh(solicitud)
    assert solicitud.estado == "pagada"


async def test_a_las_48_horas_sin_pago_se_cierra_y_comercial_recibe_la_tarea(
    client: AsyncClient, db, timu, en_worker
):
    from app.workers.tasks.afiliaciones import cerrar_registros_sin_pago

    vencido = (await client.post(API, json=_registro(timu))).json()
    rechazado = (
        await client.post(
            API,
            json=_registro(
                timu,
                contacto={
                    "nombre": "Luis Mora",
                    "telefono": "3017778899",
                    "email": "luis@correo.co",
                },
            ),
        )
    ).json()
    reciente = (
        await client.post(
            API,
            json=_registro(
                timu,
                contacto={"nombre": "Eva Paz", "telefono": "3024445566", "email": "eva@correo.co"},
            ),
        )
    ).json()
    await _rechazar(db, rechazado["referencia"], Decimal(rechazado["valor"]))
    # Luis ya es familia (se afilio con el equipo): no hace falta llamarlo.
    familia = await db.run_sync(fabricas.familia, ciudad="Medellín", mascotas=0)
    familia.email = "luis@correo.co"
    await _envejecer_enlace(db, vencido["referencia"], rechazado["referencia"])

    assert await en_worker(cerrar_registros_sin_pago) == {
        "canceladas": 2,
        "tareas": 1,
        "altas_canceladas": 0,
    }
    assert await en_worker(cerrar_registros_sin_pago) == {
        "canceladas": 0,
        "tareas": 0,
        "altas_canceladas": 0,
    }
    estados = {
        r: (await _solicitud(db, r)).estado
        for r in (vencido["referencia"], rechazado["referencia"], reciente["referencia"])
    }
    assert estados == {
        vencido["referencia"]: "cancelada",
        rechazado["referencia"]: "cancelada",
        reciente["referencia"]: "pendiente_pago",
    }
    pagos = dict((await db.execute(select(Pago.referencia_externa, Pago.estado))).tuples().all())
    assert pagos[vencido["referencia"]] == "anulado"
    assert pagos[rechazado["referencia"]] == "rechazado"
    tarea = await db.scalar(select(Tarea).where(Tarea.titulo == "Registro en linea sin pagar"))
    solicitud = await _solicitud(db, vencido["referencia"])
    assert tarea.clave == f"registro_sin_pago:{solicitud.id}" and tarea.area == "comercial"
    assert "Ana Ruiz (+573001234567, ana@correo.co)" in tarea.descripcion
    assert "Luna (felino), Max (canino)" in tarea.descripcion

    # Si aun asi llega el pago (un evento tardio), no se afilia solo: lo decide el equipo.
    await _pagar(db, vencido["referencia"], Decimal(vencido["valor"]))
    tardio = await db.scalar(
        select(Tarea).where(Tarea.titulo == "Pago recibido de un registro en linea ya cerrado")
    )
    assert tardio is not None and tardio.prioridad == "alta"


async def test_a_los_seis_meses_se_borra_el_contacto_de_lo_que_nunca_se_pago(
    client: AsyncClient, db, timu, en_worker
):
    from app.workers.tasks.afiliaciones import (
        anonimizar_registros_abandonados,
        cerrar_registros_sin_pago,
    )

    abandonado = (await client.post(API, json=_registro(timu))).json()
    await _rechazar(
        db,
        abandonado["referencia"],
        Decimal(abandonado["valor"]),
        customer_email="ana@correo.co",
        customer_data={"full_name": "Ana Ruiz", "phone_number": "+573001234567"},
    )
    # Uno pagado del mismo periodo no se toca: es un cliente.
    pagado = await _iniciar_y_pagar(
        client,
        db,
        timu,
        contacto={"nombre": "Luis Mora", "telefono": "3017778899", "email": "luis@correo.co"},
    )
    await _envejecer_enlace(db, abandonado["referencia"])
    assert await en_worker(cerrar_registros_sin_pago) == {
        "canceladas": 1,
        "tareas": 1,
        "altas_canceladas": 0,
    }
    assert await en_worker(anonimizar_registros_abandonados) == {"anonimizados": 0}

    hace_siete_meses = "now() - interval '7 months'"
    await db.execute(text(f"UPDATE solicitudes_afiliacion SET created_at = {hace_siete_meses}"))
    await db.execute(
        text(
            f"UPDATE interesados SET created_at = {hace_siete_meses},"
            f" ultimo_contacto = {hace_siete_meses}"
        )
    )
    await db.commit()
    assert await en_worker(anonimizar_registros_abandonados) == {"anonimizados": 1}
    assert await en_worker(anonimizar_registros_abandonados) == {"anonimizados": 0}

    for tabla in (
        "solicitudes_afiliacion",
        "peludos_solicitud",
        "interesados",
        "tareas",
        "pagos",
        "eventos_pasarela",
        "auditoria",
    ):
        filas = await db.scalar(
            text(f"SELECT count(*) FROM {tabla} t WHERE to_jsonb(t)::text ~ :pii"),
            {"pii": "Ana Ruiz|ana@correo|3001234567"},
        )
        assert filas == 0, tabla
    solicitud = await _solicitud(db, abandonado["referencia"])
    assert solicitud.anonimizada_en is not None and solicitud.contacto_nombre == "Anonimizado"
    # La evidencia de aceptacion se conserva sin la IP ni el navegador.
    assert {"ip", "agente"}.isdisjoint(solicitud.aceptacion)
    assert solicitud.aceptacion["medio"] == "formulario_web"
    # El pagado conserva todo.
    conservado = await _solicitud(db, pagado["referencia"])
    assert (conservado.contacto_nombre, conservado.anonimizada_en) == ("Luis Mora", None)
    assert {"ip", "agente"} <= set(conservado.aceptacion)
    assert (
        await db.scalar(
            select(func.count()).select_from(Interesado).where(Interesado.email == "luis@correo.co")
        )
        == 1
    )


async def test_solo_el_sistema_borra_los_registros_abandonados(db):
    await db.run_sync(fijar_contexto, ContextoDb(rol="admin"))
    with pytest.raises(Exception, match="Solo el sistema"):
        await db.execute(text("SELECT anonimizar_registros_abandonados(now())"))


@pytest.mark.obligacion("6.12-01", parte="la aprobación de Comercial antes de activar")
def test_el_mensaje_por_aprobar_no_da_por_hecha_la_aprobacion():
    """Comercial puede rechazarla (unidad 66): «si la aprueba», no «al aprobarla»."""
    assert "si la aprueba, queda activa en tu portal" in registro.POR_APROBAR
