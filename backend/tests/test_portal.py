"""Seccion 14 Portal de familias: datos, historia, carnet, autogestion, pagos,
actualizacion de datos e ingreso con codigo por WhatsApp."""

import re
from datetime import date, datetime, time, timedelta
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import select, text, update

from app.core.auditoria import RegistroAuditoria
from app.core.config import settings
from app.core.database import ContextoDb, fijar_contexto
from app.core.enums import EstadoEventoPreventivo, MedioAutorizacion, Rol, TipoPreventivo
from app.core.security import hash_password
from app.core.tiempo import (
    ZONA_NEGOCIO,
    ahora,
    fecha_cercana_en_palabras,
    fecha_en_palabras,
    hoy,
    mes_en_palabras,
)
from app.modules.aliadas import service as aliadas
from app.modules.aliadas.models import ClinicaAliada, ConvenioAliada
from app.modules.auth import service as auth_service
from app.modules.auth.models import TokenUsoUnico, Usuario
from app.modules.cartera import contratos, pasarela
from app.modules.cartera.models import AfiliacionMascota, Contrato, Pago, PeriodoSinCobertura
from app.modules.cartera.periodos import sumar_meses
from app.modules.catalogos.models import TipoServicioCatalogo
from app.modules.clinica import service as clinica
from app.modules.comunicaciones.models import Mensaje, PlantillaWhatsApp
from app.modules.familias.models import Familia, Mascota
from app.modules.institucional.models import DatosTimu
from app.modules.planes import service as planes
from app.modules.portal import service as servicio_portal
from app.modules.preventivos.models import EventoPreventivo
from app.modules.reglas.models import Regla
from app.modules.rutas.models import Ruta
from app.modules.servicios import service as servicios
from app.modules.servicios.models import BloqueoAgenda, Franja, Servicio
from app.modules.tareas import service as tareas
from app.modules.tareas.models import Tarea
from tests import fabricas
from tests.conftest import PASSWORD, crear_usuario, login
from tests.test_cartera import _evento

pytestmark = pytest.mark.integration

DIA = hoy() + timedelta(days=5)


async def _familia_portal(db, telefono: str, email: str):
    familia, contrato = await fabricas.afiliada(db, hoy(), telefono=telefono)
    usuario = Usuario(
        email=email,
        telefono=telefono,
        nombre=familia.titular_nombre,
        rol=Rol.FAMILIA,
        hashed_password=hash_password(PASSWORD),
    )
    db.add(usuario)
    await db.flush()
    familia.usuario_portal_id = usuario.id
    await db.flush()
    return familia, contrato, usuario


@pytest.fixture
async def portal(client: AsyncClient, db):
    """Dos familias con portal; se entra como la primera."""
    propia, contrato, usuario = await _familia_portal(db, "+573001110001", "ana@correo.co")
    ajena, _, _ = await _familia_portal(db, "+573001110002", "beto@correo.co")
    db.add(
        Franja(
            ciudad="Cali",
            modalidad="domiciliario",
            dia_semana=DIA.weekday(),
            hora_inicio=time(8),
            hora_fin=time(12),
            capacidad=2,
        )
    )
    datos = {
        "familia_id": propia.id,
        "mascota_id": propia.mascotas[0].id,
        "contrato_id": contrato.id,
        "usuario_id": usuario.id,
        "ajena_id": ajena.id,
        "mascota_ajena_id": ajena.mascotas[0].id,
    }
    await db.commit()
    return {**datos, "headers": await login(client, "ana@correo.co")}


async def _clinica_en_medellin(db) -> None:
    """La clinica de TIMU en Medellin, como en los Datos de TIMU de la portada."""
    datos = await db.scalar(select(DatosTimu))
    datos.clinica_ciudad = "Medellín"


# --- Seccion 14 Datos y plan --------------------------------------------------------------


@pytest.mark.obligacion("14-03", "A-02", "B-24")
async def test_ve_su_plan_y_estado_de_cuenta(client, db, portal):
    h = portal["headers"]
    # En un municipio que va a la clinica de TIMU (la familia de la fabrica vive en Cali, que no).
    familia = await db.get(Familia, portal["familia_id"])
    familia.ciudad = "Medellín"
    await _clinica_en_medellin(db)
    await db.commit()
    plan = (await client.get("/api/v1/portal/plan", headers=h)).json()
    assert plan["estado"] == "activa"
    assert [m["color"] for m in plan["mascotas"]] == ["verde"]
    # Lo decide el backend y lo dice el plan: si puede agendar y que (DEU-2), incluida la
    # consulta en la clinica, que el portal no ofrecia.
    assert plan["motivo_sin_agendar"] is None
    assert plan["motivo_sin_alta"] is None and plan["aviso_pausa"] is None
    modalidades = {t["modalidad"] for t in plan["tipos_agendables"]}
    assert modalidades == {"domiciliario", "preventivo", "clinico"}
    cuenta = (await client.get("/api/v1/portal/estado-cuenta", headers=h)).json()
    assert cuenta["contrato"]["familia_id"] == str(portal["familia_id"])


@pytest.mark.obligacion("6.5-06", parte="la atención según el municipio")
async def test_sin_domicilio_el_plan_no_ofrece_visitas_en_casa_y_dice_por_que(client, db, portal):
    """Respuesta 63 de TIMU (unidad 70): en Girardota no hay atencion a domicilio. El portal no
    ofrece lo que va a casa y le dice a la familia, de frente, que es por reembolso, y que puede
    agendar la consulta en la clinica de TIMU, que si le ofrece (respuesta 67, unidad 72a)."""
    familia = await db.get(Familia, portal["familia_id"])
    familia.ciudad = "Girardota"
    await _clinica_en_medellin(db)
    await db.commit()
    plan = (await client.get("/api/v1/portal/plan", headers=portal["headers"])).json()
    assert {t["modalidad"] for t in plan["tipos_agendables"]} == {"clinico"}
    assert plan["atencion_en_casa"] == (
        "En Girardota no tenemos atención a domicilio, lo que tu plan da en casa se atiende en"
        " una veterinaria cerca de ti, por reembolso (antes de ir, escríbenos para autorizarlo)."
        " Si prefieres, puedes agendar la consulta en nuestra clínica de Medellín."
    )


@pytest.mark.obligacion("6.5-06", parte="la atención según el municipio")
async def test_en_la_zona_centrica_el_plan_avisa_y_deja_agendar_en_casa(client, db, portal):
    """Copacabana (decidido el 2026-12-06, D3): la familia sabe donde vive, asi que agenda sola
    con el aviso; si esta fuera de la zona centrica, escribe antes."""
    familia = await db.get(Familia, portal["familia_id"])
    familia.ciudad = "Copacabana"
    await _clinica_en_medellin(db)
    await db.commit()
    plan = (await client.get("/api/v1/portal/plan", headers=portal["headers"])).json()
    assert {t["modalidad"] for t in plan["tipos_agendables"]} == {
        "domiciliario",
        "preventivo",
        "clinico",
    }
    assert plan["modo_atencion"] == "zona_centrica"
    assert plan["atencion_en_casa"] == (
        "En Copacabana vamos a domicilio solo en la zona céntrica, con cita programada. Si vives"
        " fuera de ella, escríbenos antes de agendar."
    )


@pytest.mark.obligacion("6.5-12")
@pytest.mark.obligacion("6.5-10", parte="los huecos de la agenda de TIMU")
async def test_quien_no_va_a_la_clinica_no_la_agenda_desde_el_portal(client, db, portal):
    """Un municipio que no va a la clinica de TIMU no la ve en el portal. Bogota lo era de forma
    provisional (2026-12-08); TIMU respondio el 2026-12-10 (67) que alli es en una aliada:
    unidad 72."""
    familia = await db.get(Familia, portal["familia_id"])
    familia.ciudad = "Bogotá"
    await db.commit()
    plan = (await client.get("/api/v1/portal/plan", headers=portal["headers"])).json()
    assert {t["modalidad"] for t in plan["tipos_agendables"]} == {"domiciliario", "preventivo"}


async def test_a_domicilio_el_plan_no_dice_nada_del_municipio(client, portal):
    plan = (await client.get("/api/v1/portal/plan", headers=portal["headers"])).json()
    assert plan["atencion_en_casa"] is None


async def test_ve_su_linea_y_no_la_de_otra_familia(client, db, portal):
    """R3-POR-01 El inicio del portal es la linea de la familia: la misma que ve el equipo,
    con cada estacion ligada a su peludo, y sin nada de otra familia."""
    propio, ajeno = (
        EventoPreventivo(
            mascota_id=mascota_id,
            tipo=TipoPreventivo.VACUNA,
            fecha_programada=hoy() + timedelta(days=10),
            estado=EstadoEventoPreventivo.PROGRAMADO,
        )
        for mascota_id in (portal["mascota_id"], portal["mascota_ajena_id"])
    )
    db.add_all([propio, ajeno])
    await db.commit()

    resp = await client.get("/api/v1/portal/linea", headers=portal["headers"])
    assert resp.status_code == 200, resp.text
    cuerpo = resp.json()
    assert cuerpo["familia_id"] == str(portal["familia_id"])
    assert [p["color"] for p in cuerpo["planes"]] == ["verde"]
    preventivos = [e for e in cuerpo["estaciones"] if e["tipo"] == "preventivo"]
    assert [(e["referencia_id"], e["mascota_id"]) for e in preventivos] == [
        (str(propio.id), str(portal["mascota_id"]))
    ]
    assert any(e["tipo"] == "cuota" for e in cuerpo["estaciones"])


async def test_actualiza_contacto_auditado_pero_no_su_documento(client, db, portal):
    resp = await client.patch(
        "/api/v1/portal/mi-familia",
        json={"telefono": "310 555 1234", "direccion": "Cra 10 # 5-20", "documento": "999"},
        headers=portal["headers"],
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["telefono"] == "+573105551234"
    assert resp.json()["documento"] != "999"
    registro = await db.scalar(
        select(RegistroAuditoria)
        .where(RegistroAuditoria.entidad_id == str(portal["familia_id"]))
        .order_by(RegistroAuditoria.created_at.desc())
    )
    assert registro.usuario_id == portal["usuario_id"]
    assert "telefono" in registro.cambios


async def test_telefono_invalido_se_rechaza(client, portal):
    resp = await client.patch(
        "/api/v1/portal/mi-familia", json={"telefono": "123"}, headers=portal["headers"]
    )
    assert resp.status_code == 422


# --- Seccion 14 Historia y carnet ---------------------------------------------------------


@pytest.mark.obligacion("14-05", "A-02", "B-25")
async def test_historia_solo_lo_firmado_y_sin_notas_internas(client, db, portal):
    medico = await crear_usuario(db, "vet@timu.co", Rol.MEDICO)
    firmada = await db.run_sync(
        clinica.crear_entrada,
        portal["mascota_id"],
        {"motivo": "Control", "diagnostico": "Sano", "notas_internas": "Familia ansiosa"},
        medico.id,
    )
    await db.run_sync(clinica.firmar, firmada, medico.id)
    await db.run_sync(
        clinica.crear_entrada, portal["mascota_id"], {"motivo": "Borrador"}, medico.id
    )
    await db.commit()

    h = portal["headers"]
    historia = (
        await client.get(f"/api/v1/portal/mascotas/{portal['mascota_id']}/historia", headers=h)
    ).json()
    assert [e["motivo"] for e in historia] == ["Control"]
    assert "notas_internas" not in historia[0]

    ajena = await client.get(
        f"/api/v1/portal/mascotas/{portal['mascota_ajena_id']}/historia", headers=h
    )
    assert ajena.status_code == 404


@pytest.mark.obligacion("6.15-01", "14-06", "A-02", "B-26")
async def test_carnet_de_sus_mascotas(client, portal):
    h = portal["headers"]
    propio = await client.get(f"/api/v1/portal/mascotas/{portal['mascota_id']}/carnet", headers=h)
    assert propio.status_code == 200
    ajeno = await client.get(
        f"/api/v1/portal/mascotas/{portal['mascota_ajena_id']}/carnet", headers=h
    )
    assert ajeno.status_code == 404


# --- Seccion 14 Autogestion --------------------------------------------------------------------


def _hora(h: int, dia=DIA) -> str:
    return datetime.combine(dia, time(h), ZONA_NEGOCIO).isoformat()


@pytest.mark.obligacion("6.5-01", "14-04", "A-02", "B-28")
@pytest.mark.obligacion("6.5-10", parte="los huecos de la agenda de TIMU")
@pytest.mark.obligacion("6.5-11", parte="lo que la familia agenda en el portal es su autorizacion")
async def test_lo_que_la_familia_agenda_en_el_portal_es_su_autorizacion(client, db, portal):
    """Problema de diseno 9 (unidad 7): un tipo que pide la autorizacion de la familia no espera
    si lo agenda ella en el portal; queda registrada, con el portal como medio."""
    await db.execute(
        update(TipoServicioCatalogo)
        .where(TipoServicioCatalogo.codigo == "consulta_domiciliaria")
        .values(autorizacion_familia=True)
    )
    await db.commit()
    agendado = await client.post(
        "/api/v1/portal/servicios",
        json={
            "mascota_id": str(portal["mascota_id"]),
            "tipo_codigo": "consulta_domiciliaria",
            "inicio": _hora(9),
        },
        headers=portal["headers"],
    )
    assert agendado.status_code == 201, agendado.text
    assert agendado.json()["estado"] == "agendado"
    servicio = await db.get(Servicio, UUID(agendado.json()["id"]))
    assert (servicio.pide_autorizacion_familia, servicio.familia_autorizo_medio) == (True, "portal")


async def test_la_cita_que_espera_dice_que_autorizacion_le_falta(client, db, portal):
    """Unidad 7c: el portal le dice a la familia si falta su autorizacion o la del medico
    (texto decidido con el usuario el 2026-12-12), sin copiar las reglas del backend."""
    for pide_familia, profesional in ((True, False), (False, True)):
        db.add(
            Servicio(
                familia_id=portal["familia_id"],
                mascota_id=portal["mascota_id"],
                tipo_codigo="vacunacion",
                tipo="preventivo",
                ciudad="Cali",
                estado="pendiente_autorizacion",
                programado_para=datetime.combine(
                    DIA, time(9 if pide_familia else 10), ZONA_NEGOCIO
                ),
                pide_autorizacion_familia=pide_familia,
                requiere_autorizacion=profesional,
            )
        )
    await db.commit()
    citas = (await client.get("/api/v1/portal/servicios", headers=portal["headers"])).json()
    faltan = sorted(
        tuple(c["falta_autorizacion"]) for c in citas if c["estado"] == "pendiente_autorizacion"
    )
    assert faltan == [("familia",), ("profesional",)]


async def test_agenda_reprograma_y_cancela_dentro_de_las_reglas(client, portal):
    h = portal["headers"]
    cupos = await client.get(
        "/api/v1/portal/disponibilidad",
        params={"fecha": str(DIA), "tipo_codigo": "consulta_domiciliaria"},
        headers=h,
    )
    assert cupos.status_code == 200 and cupos.json()
    agendado = await client.post(
        "/api/v1/portal/servicios",
        json={
            "mascota_id": str(portal["mascota_id"]),
            "tipo_codigo": "consulta_domiciliaria",
            "inicio": _hora(9),
        },
        headers=h,
    )
    assert agendado.status_code == 201, agendado.text
    servicio_id = agendado.json()["id"]

    movido = await client.post(
        f"/api/v1/portal/servicios/{servicio_id}/reprogramacion",
        json={"inicio": _hora(10, DIA), "motivo": "Cambio de turno"},
        headers=h,
    )
    assert movido.status_code == 200, movido.text
    cancelado = await client.post(
        f"/api/v1/portal/servicios/{servicio_id}/cancelacion",
        json={"motivo": "Viaje", "estado": "agendado"},
        headers=h,
    )
    assert cancelado.json()["estado"] == "cancelado"


@pytest.mark.obligacion("6.5-06", parte="reprogramar mira el cupo del mes nuevo")
async def test_no_la_cambia_a_un_mes_gastado_y_lo_dice_con_sus_palabras(client, db, portal):
    """Con una consulta al mes y la del mes siguiente ya programada (unidad 13)."""
    plan = await db.run_sync(
        fabricas.plan,
        "una_al_mes",
        beneficios=[{"beneficio_codigo": "consulta_medica", "cupo": 1, "periodo_cupo": "mensual"}],
    )
    await db.execute(
        text("UPDATE afiliaciones_mascota SET plan_id = :p WHERE mascota_id = :m"),
        {"p": plan.id, "m": portal["mascota_id"]},
    )
    citas = [
        Servicio(
            familia_id=portal["familia_id"],
            mascota_id=portal["mascota_id"],
            tipo_codigo="consulta_domiciliaria",
            tipo="domiciliario",
            estado="agendado",
            ciudad="Cali",
            programado_para=datetime.combine(dia, time(9), ZONA_NEGOCIO),
        )
        for dia in (DIA, DIA + timedelta(days=35))
    ]
    db.add_all(citas)
    await db.flush()
    cita = citas[0].id
    await db.commit()
    resp = await client.post(
        f"/api/v1/portal/servicios/{cita}/reprogramacion",
        json={"inicio": _hora(10, DIA + timedelta(days=35)), "motivo": "Me voy de viaje"},
        headers=portal["headers"],
    )
    assert resp.status_code == 422
    assert "ya usó lo que su plan incluye de Consulta médica en " in resp.json()["detail"]


@pytest.mark.obligacion("14-04")
@pytest.mark.obligacion("6.5-10", parte="los huecos de la agenda de TIMU")
async def test_no_agenda_lo_que_no_es_autogestionable(client, portal):
    resp = await client.post(
        "/api/v1/portal/servicios",
        json={
            "mascota_id": str(portal["mascota_id"]),
            "tipo_codigo": "atencion_aliada",
            "inicio": _hora(9),
        },
        headers=portal["headers"],
    )
    assert resp.status_code == 422


@pytest.mark.obligacion("6.5-03", parte="la solicitud en la API")
async def test_la_familia_pide_que_timu_lo_revise(client, db, portal):
    """Problema de diseno 14: desde el portal la familia pide el servicio sin fecha y TIMU lo
    revisa. Queda en Pendiente, por el portal y a nombre de quien entro, con los motivos si no es
    elegible, y con la mascota de otra familia no se puede."""
    resp = await client.post(
        "/api/v1/portal/solicitudes",
        json={
            "mascota_id": str(portal["mascota_id"]),
            "tipo_codigo": "consulta_domiciliaria",
            "observaciones": "Tiene tos hace dos dias",
        },
        headers=portal["headers"],
    )
    assert resp.status_code == 201, resp.text
    assert (resp.json()["estado"], resp.json()["programado_para"]) == ("solicitado", None)
    servicio = await db.get(Servicio, UUID(resp.json()["id"]))
    assert (servicio.canal, servicio.solicitado_por_id) == ("portal", portal["usuario_id"])
    assert servicio.motivos_solicitud == []
    # Que «Pedir que TIMU lo revise» funcione: Atencion recibe la tarea de resolverla.
    tareas_ = list(await db.scalars(select(Tarea).where(Tarea.servicio_id == servicio.id)))
    assert [(t.area, t.estado, t.titulo) for t in tareas_] == [
        ("servicio_cliente", "abierta", "Programar o rechazar la solicitud")
    ]

    ajena = await client.post(
        "/api/v1/portal/solicitudes",
        json={
            "mascota_id": str(portal["mascota_ajena_id"]),
            "tipo_codigo": "consulta_domiciliaria",
        },
        headers=portal["headers"],
    )
    assert ajena.status_code in (403, 404, 422)
    aliada = await client.post(
        "/api/v1/portal/solicitudes",
        json={"mascota_id": str(portal["mascota_id"]), "tipo_codigo": "atencion_aliada"},
        headers=portal["headers"],
    )
    assert aliada.status_code == 422


async def test_no_toca_servicios_de_otra_familia(client, db, portal, monkeypatch):
    from app.modules.familias.models import Familia
    from app.modules.servicios import service as servicios

    ajena = await db.get(Familia, portal["ajena_id"])
    tipo = await db.run_sync(servicios.tipo_servicio, "consulta_domiciliaria")
    servicio = await db.run_sync(
        lambda s: servicios.agendar(
            s,
            familia=ajena,
            mascota=ajena.mascotas[0],
            tipo=tipo,
            inicio=datetime.combine(DIA, time(11), ZONA_NEGOCIO),
        )
    )
    servicio_id = servicio.id
    await db.commit()
    resp = await client.post(
        f"/api/v1/portal/servicios/{servicio_id}/cancelacion",
        json={"motivo": "No es mio", "estado": "agendado"},
        headers=portal["headers"],
    )
    assert resp.status_code == 404


async def test_cambios_con_poca_antelacion_van_por_el_equipo(client, portal, monkeypatch):
    h = portal["headers"]
    agendado = await client.post(
        "/api/v1/portal/servicios",
        json={
            "mascota_id": str(portal["mascota_id"]),
            "tipo_codigo": "consulta_domiciliaria",
            "inicio": _hora(9),
        },
        headers=h,
    )
    # A tiempo, la cita dice que se puede cambiar y cancelar: el portal no copia las reglas.
    [cita] = (await client.get("/api/v1/portal/servicios", headers=h)).json()
    assert (cita["puede_cambiar"], cita["puede_cancelar"], cita["sin_cambios"]) == (
        True,
        True,
        None,
    )
    monkeypatch.setattr(settings, "PORTAL_ANTELACION_HORAS", 24 * 30)
    [tarde] = (await client.get("/api/v1/portal/servicios", headers=h)).json()
    assert (tarde["puede_cambiar"], tarde["puede_cancelar"]) == (False, False)
    assert tarde["sin_cambios"].startswith("Faltan menos de 720 horas")
    resp = await client.post(
        f"/api/v1/portal/servicios/{agendado.json()['id']}/cancelacion",
        json={"motivo": "Tarde", "estado": "agendado"},
        headers=h,
    )
    assert resp.status_code == 422 and "Faltan menos de" in resp.json()["detail"]


@pytest.mark.obligacion("14-04")
@pytest.mark.obligacion("6.10-05", parte="lo confirmado cuenta como lo programado")
async def test_la_cita_confirmada_sigue_en_el_portal_y_se_cambia_igual(client, db, portal):
    """Unidad 9a: confirmarla la sacaba de las proximas citas y no dejaba cambiarla ni cancelar."""
    h = portal["headers"]
    cita = (
        await client.post(
            "/api/v1/portal/servicios",
            json={
                "mascota_id": str(portal["mascota_id"]),
                "tipo_codigo": "consulta_domiciliaria",
                "inicio": _hora(9),
            },
            headers=h,
        )
    ).json()

    async def confirmar() -> None:
        servicio = await db.get(Servicio, UUID(cita["id"]))
        await db.run_sync(
            lambda s: servicios.confirmar(s, servicio, medio=MedioAutorizacion.PORTAL, por_id=None)
        )
        await db.commit()

    await confirmar()
    [vista] = (await client.get("/api/v1/portal/servicios", headers=h)).json()
    assert (vista["estado"], vista["puede_cambiar"], vista["puede_cancelar"]) == (
        "confirmado",
        True,
        True,
    )
    movida = await client.post(
        f"/api/v1/portal/servicios/{cita['id']}/reprogramacion",
        json={"inicio": _hora(10), "motivo": "Cambio de turno"},
        headers=h,
    )
    # Con otra fecha, lo confirmado deja de valer: vuelve a estar programada.
    assert (movida.status_code, movida.json()["estado"]) == (200, "agendado"), movida.text
    await confirmar()
    cancelada = await client.post(
        f"/api/v1/portal/servicios/{cita['id']}/cancelacion",
        json={"motivo": "Viaje", "estado": "confirmado"},
        headers=h,
    )
    assert cancelada.json()["estado"] == "cancelado", cancelada.text


async def _cita(client, portal, tipo="consulta_domiciliaria", hora=9) -> dict:
    resp = await client.post(
        "/api/v1/portal/servicios",
        json={
            "mascota_id": str(portal["mascota_id"]),
            "tipo_codigo": tipo,
            "inicio": _hora(hora),
            "observaciones": "El porton verde",
        },
        headers=portal["headers"],
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


async def _confirmar(client, portal, cita: dict, fecha: str | None = None):
    return await client.post(
        f"/api/v1/portal/servicios/{cita['id']}/confirmacion",
        json={"programado_para": fecha or cita["programado_para"]},
        headers=portal["headers"],
    )


@pytest.mark.obligacion("6.10-05")
@pytest.mark.obligacion("6.5-13", parte="la familia confirma en el portal")
async def test_la_visita_a_casa_se_confirma_cuando_tiene_ruta(client, db, portal):
    """Decidido con el usuario el 2026-12-19: antes de la ruta no hay franja ni quien va."""
    h = portal["headers"]
    cita = await _cita(client, portal)
    assert cita["puede_confirmar"] is False
    pronto = await _confirmar(client, portal, cita)
    assert pronto.status_code == 422, pronto.text

    ruta = Ruta(fecha=DIA, ciudad="Cali")
    db.add(ruta)
    await db.flush()
    servicio = await db.get(Servicio, UUID(cita["id"]))
    servicio.ruta_id = ruta.id
    servicio.indicaciones = "Traer el carnet"
    await db.commit()
    [vista] = (await client.get("/api/v1/portal/servicios", headers=h)).json()
    assert (vista["puede_confirmar"], vista["indicaciones"]) == (True, "Traer el carnet")
    # Las observaciones mezclan notas del equipo: no salen.
    assert "observaciones" not in vista

    confirmada = await _confirmar(client, portal, cita)
    assert confirmada.status_code == 200, confirmada.text
    assert (confirmada.json()["estado"], confirmada.json()["puede_confirmar"]) == (
        "confirmado",
        False,
    )
    fila = await db.get(Servicio, UUID(cita["id"]), populate_existing=True)
    assert (fila.confirmado_medio, fila.confirmado_por_id) == ("portal", portal["usuario_id"])
    # Tocar dos veces no es un error.
    assert (await _confirmar(client, portal, cita)).status_code == 200


@pytest.mark.obligacion("6.10-05", parte="la familia confirma en el portal")
async def test_la_de_la_clinica_se_confirma_desde_que_se_programa(client, db, portal):
    familia = await db.get(Familia, portal["familia_id"])
    familia.ciudad = "Medellín"
    await _clinica_en_medellin(db)
    db.add(
        Franja(
            ciudad="Medellín",
            modalidad="clinico",
            dia_semana=DIA.weekday(),
            hora_inicio=time(8),
            hora_fin=time(12),
            capacidad=2,
        )
    )
    await db.commit()
    cita = await _cita(client, portal, tipo="consulta_clinica")
    assert cita["puede_confirmar"] is True
    assert (await _confirmar(client, portal, cita)).json()["estado"] == "confirmado"


@pytest.mark.obligacion("6.10-05", parte="la familia confirma en el portal")
async def test_no_se_confirma_una_fecha_que_la_familia_no_vio_ni_una_cita_ajena(client, db, portal):
    """Como al cancelar (IF-6): si TIMU la movio con la pagina abierta, no confirma la otra."""
    cita = await _cita(client, portal)
    cita_id = UUID(cita["id"])
    ruta = Ruta(fecha=DIA, ciudad="Cali")
    db.add(ruta)
    await db.flush()
    servicio = await db.get(Servicio, cita_id)
    servicio.ruta_id = ruta.id
    servicio.programado_para += timedelta(minutes=45)
    servicio.termina_en += timedelta(minutes=45)
    await db.commit()
    resp = await _confirmar(client, portal, cita)
    assert resp.status_code == 409 and "cambió" in resp.json()["detail"], resp.text
    servicio = await db.get(Servicio, cita_id)
    servicio.familia_id, servicio.mascota_id = portal["ajena_id"], portal["mascota_ajena_id"]
    await db.commit()
    assert (await _confirmar(client, portal, cita)).status_code == 404


# --- Seccion 14 Pagos --------------------------------------------------------------------------


@pytest.mark.obligacion("6.2-12", "14-07", "A-02")
async def test_pago_en_linea_actualiza_y_da_comprobante(client, db, portal):
    h = portal["headers"]
    inicio = await client.post("/api/v1/portal/pagos", json={}, headers=h)
    assert inicio.status_code == 201, inicio.text
    pago = inicio.json()["pago"]
    assert pago["referencia_externa"] in inicio.json()["enlace_pago"]
    pendiente = await client.get(f"/api/v1/portal/pagos/{pago['id']}/comprobante", headers=h)
    assert pendiente.status_code == 422

    # Llega el webhook de la pasarela.
    registro, _ = await db.run_sync(
        pasarela.registrar_evento, _evento(pago["referencia_externa"], 4_500_000)
    )
    assert await db.run_sync(pasarela.procesar_evento, registro.id) == "procesado"
    await db.commit()

    cuenta = (await client.get("/api/v1/portal/estado-cuenta", headers=h)).json()
    assert float(cuenta["saldo_pendiente"]) == 0
    comprobante = await client.get(f"/api/v1/portal/pagos/{pago['id']}/comprobante", headers=h)
    assert comprobante.status_code == 200
    assert comprobante.content.startswith(b"%PDF-")


async def test_comprobante_de_otra_familia_no(client, db, portal):
    otro = Pago(
        familia_id=portal["ajena_id"],
        referencia_externa="AJENO-1",
        valor=1000,
        estado="aprobado",
    )
    db.add(otro)
    await db.commit()
    resp = await client.get(
        f"/api/v1/portal/pagos/{otro.id}/comprobante", headers=portal["headers"]
    )
    assert resp.status_code == 404


# --- Seccion 11 Codigo por WhatsApp ------------------------------------------------------------


async def _codigo_enviado(db, telefono: str) -> str:
    mensaje = await db.scalar(
        select(Mensaje)
        .where(Mensaje.destino == telefono, Mensaje.plantilla == "codigo_ingreso")
        .order_by(Mensaje.created_at.desc())
    )
    return re.search(r"\b(\d{6})\b", mensaje.contenido).group(1)


@pytest.fixture
async def plantilla_codigo(db, monkeypatch):
    # Con numero conectado: sin el, el codigo no saldria y la API lo dice (unidad 8d-3).
    monkeypatch.setattr(settings, "WHATSAPP_API_KEY_ATENCION", "clave")
    db.add(
        PlantillaWhatsApp(
            nombre="codigo_ingreso",
            # El texto fijo de Meta para la autenticacion, con el codigo como unica variable
            # (unidad 8d-3, IB-30).
            categoria="authentication",
            cuerpo="Tu código de verificación es *{{1}}*. Por tu seguridad, no lo compartas.",
            variables=["codigo"],
            estado_aprobacion="aprobada",
            activa=True,
        )
    )
    await db.commit()


async def test_ingreso_con_codigo(client, db, portal, plantilla_codigo):
    client.cookies.clear()
    # Con numero y plantilla, la pantalla ofrece el codigo (unidad 8d-3), y el codigo sale y vale
    # TOKEN_CODIGO_MINUTOS (10, lo que dice la pantalla).
    assert (await client.get("/api/v1/comunicaciones/canales")).json()["codigo_ingreso"] is True
    resp = await client.post("/api/v1/auth/codigo", json={"telefono": "300 111 0001"})
    assert resp.status_code == 202
    codigo = await _codigo_enviado(db, "+573001110001")
    token = await db.scalar(
        select(TokenUsoUnico).where(TokenUsoUnico.proposito == auth_service.PROPOSITO_CODIGO)
    )
    assert settings.TOKEN_CODIGO_MINUTOS == 10
    assert abs(token.expira_en - token.created_at - timedelta(minutes=10)) < timedelta(seconds=5)
    ingreso = await client.post(
        "/api/v1/auth/codigo/verificacion", json={"telefono": "3001110001", "codigo": codigo}
    )
    assert ingreso.status_code == 200, ingreso.text
    assert (await client.get("/api/v1/portal/mi-familia")).status_code == 200
    # Un solo uso.
    client.cookies.clear()
    otra = await client.post(
        "/api/v1/auth/codigo/verificacion", json={"telefono": "3001110001", "codigo": codigo}
    )
    assert otra.status_code == 401


@pytest.mark.obligacion("14-03")
async def test_el_codigo_sale_con_el_formato_de_autenticacion_de_meta(
    client, db, portal, plantilla_codigo
):
    """Unidad 8d-3 (IB-30): solo el codigo, y otra vez en el boton de copiarlo. Con el nombre y el
    codigo, como antes, Meta no tenia esa plantilla y el codigo no llegaba nunca."""
    from app.modules.comunicaciones import service as comunicaciones

    class Cliente:
        def enviar_plantilla(self, telefono, plantilla, parametros=None, idioma="es", **extra):
            self.enviado = (plantilla, parametros, extra)
            return "wamid.1"

    client.cookies.clear()
    await client.post("/api/v1/auth/codigo", json={"telefono": "300 111 0001"})
    codigo = await _codigo_enviado(db, "+573001110001")
    mensaje = await db.scalar(select(Mensaje).where(Mensaje.plantilla == "codigo_ingreso"))
    cliente = Cliente()
    assert await db.run_sync(comunicaciones.procesar_envio, mensaje.id, cliente) == "enviado"
    assert cliente.enviado == ("codigo_ingreso", [codigo], {"boton_codigo": codigo})


async def test_codigo_con_intentos_limitados(client, db, portal, plantilla_codigo, monkeypatch):
    client.cookies.clear()
    await client.post("/api/v1/auth/codigo", json={"telefono": "3001110001"})
    codigo = await _codigo_enviado(db, "+573001110001")
    errado = "000000" if codigo != "000000" else "111111"
    for _ in range(settings.CODIGO_MAX_INTENTOS):
        r = await client.post(
            "/api/v1/auth/codigo/verificacion", json={"telefono": "3001110001", "codigo": errado}
        )
        assert r.status_code == 401
    # Agotados los intentos, ni el correcto sirve.
    correcto = await client.post(
        "/api/v1/auth/codigo/verificacion", json={"telefono": "3001110001", "codigo": codigo}
    )
    assert correcto.status_code == 401


async def test_codigo_no_revela_si_el_numero_existe(client, db, plantilla_codigo):
    resp = await client.post("/api/v1/auth/codigo", json={"telefono": "3009998877"})
    assert resp.status_code == 202
    assert await db.scalar(select(Mensaje).where(Mensaje.destino == "+573009998877")) is None


@pytest.mark.obligacion("14-03")
async def test_familia_no_entra_a_lo_interno(client, portal):
    for ruta in (
        "/api/v1/servicios",
        "/api/v1/cartera/contratos/x",
        "/api/v1/clinica/virtual/cola",
    ):
        resp = await client.get(ruta, headers=portal["headers"])
        assert resp.status_code in (403, 422), ruta


# --- Lo que el portal no deja hacer y lo que lista -------------------------------------------


async def test_el_plan_muestra_cada_beneficio_con_lo_que_queda(client, db, portal):
    from app.modules.cartera import contratos
    from app.modules.planes import service as planes

    plan = await db.run_sync(contratos.plan_de_mascota, portal["mascota_id"])
    beneficios = [
        {"beneficio_codigo": "consulta_medica", "cupo": 6},
        {"beneficio_codigo": "orientacion_virtual"},
    ]
    await db.run_sync(planes.reemplazar_beneficios, plan, beneficios)
    await db.commit()
    # Cada peludo con su plan y sus beneficios: la familia tiene uno.
    (peludo,) = (await client.get("/api/v1/portal/plan", headers=portal["headers"])).json()[
        "mascotas"
    ]
    assert peludo["mascota_id"] == str(portal["mascota_id"])
    beneficios = peludo["beneficios"]
    por_tipo = {b["beneficio_codigo"]: b for b in beneficios}
    assert (
        por_tipo["consulta_medica"]["usados"],
        por_tipo["consulta_medica"]["disponibles"],
    ) == (0, 6)
    assert (
        por_tipo["orientacion_virtual"]["disponibles"] is None
    ), "sin cupo no hay tope que mostrar"


async def test_sin_contrato_vigente_no_hay_plan_ni_pago(client, db, portal):
    from app.modules.cartera import service as cartera
    from app.modules.cartera.models import Contrato

    contrato = await db.get(Contrato, portal["contrato_id"])
    await db.run_sync(cartera.cancelar, contrato, "Se muda")
    await db.commit()
    h = portal["headers"]
    assert (await client.get("/api/v1/portal/plan", headers=h)).status_code == 404
    pago = await client.post("/api/v1/portal/pagos", json={}, headers=h)
    assert pago.status_code == 422 and "contrato vigente" in pago.json()["detail"]


@pytest.mark.obligacion("6.2-19")
async def test_lista_sus_pagos_y_no_paga_lo_que_no_debe(client, db, portal):
    from uuid import uuid4

    h = portal["headers"]
    iniciado = (await client.post("/api/v1/portal/pagos", json={}, headers=h)).json()["pago"]
    assert [p["id"] for p in (await client.get("/api/v1/portal/pagos", headers=h)).json()] == [
        iniciado["id"]
    ]
    cuota_ajena = await client.post(
        "/api/v1/portal/pagos", json={"cuota_id": str(uuid4())}, headers=h
    )
    assert cuota_ajena.status_code == 404

    registro, _ = await db.run_sync(
        pasarela.registrar_evento, _evento(iniciado["referencia_externa"], 4_500_000)
    )
    await db.run_sync(pasarela.procesar_evento, registro.id)
    await db.commit()
    sin_saldo = await client.post("/api/v1/portal/pagos", json={}, headers=h)
    assert sin_saldo.status_code == 422 and "saldo" in sin_saldo.json()["detail"]


async def test_sus_servicios_activos_y_los_pasados_a_pedido(client, portal):
    h = portal["headers"]
    agendado = await client.post(
        "/api/v1/portal/servicios",
        json={
            "mascota_id": str(portal["mascota_id"]),
            "tipo_codigo": "consulta_domiciliaria",
            "inicio": _hora(9),
        },
        headers=h,
    )
    servicio_id = agendado.json()["id"]
    assert [s["id"] for s in (await client.get("/api/v1/portal/servicios", headers=h)).json()] == [
        servicio_id
    ]

    await client.post(
        f"/api/v1/portal/servicios/{servicio_id}/cancelacion",
        json={"motivo": "Viaje", "estado": "agendado"},
        headers=h,
    )
    assert (await client.get("/api/v1/portal/servicios", headers=h)).json() == []
    pasados = (
        await client.get("/api/v1/portal/servicios", params={"incluir_pasados": True}, headers=h)
    ).json()
    assert [s["estado"] for s in pasados] == ["cancelado"]

    # Lo cancelado ya no se mueve ni se vuelve a cancelar desde el portal.
    otra_vez = await client.post(
        f"/api/v1/portal/servicios/{servicio_id}/cancelacion",
        json={"motivo": "Viaje", "estado": "cancelado"},
        headers=h,
    )
    assert otra_vez.status_code == 422
    mover = await client.post(
        f"/api/v1/portal/servicios/{servicio_id}/reprogramacion",
        json={"inicio": _hora(10), "motivo": "Otro dia"},
        headers=h,
    )
    assert mover.status_code == 422 and "ya no se puede cambiar" in mover.json()["detail"]


async def test_actualizar_sin_cambios_se_rechaza(client, portal):
    resp = await client.patch("/api/v1/portal/mi-familia", json={}, headers=portal["headers"])
    assert resp.status_code == 422 and "cambios" in resp.json()["detail"]


@pytest.mark.obligacion("14-05")
async def test_adjuntos_solo_de_su_historia_firmada(client, db, portal, almacenamiento):
    from uuid import uuid4

    medico = await crear_usuario(db, "vet@timu.co", Rol.MEDICO)
    firmada = await db.run_sync(
        clinica.crear_entrada,
        portal["mascota_id"],
        {"motivo": "Control", "diagnostico": "Sano"},
        medico.id,
    )
    await db.run_sync(clinica.firmar, firmada, medico.id)
    borrador = await db.run_sync(
        clinica.crear_entrada, portal["mascota_id"], {"motivo": "Borrador"}, medico.id
    )
    pdf = b"%PDF-1.4 examen"
    adjunto = await db.run_sync(
        lambda s: clinica.adjuntar(
            s, firmada, pdf, nombre="examen.pdf", descripcion="Hemograma", usuario_id=medico.id
        )
    )
    oculto = await db.run_sync(
        lambda s: clinica.adjuntar(
            s, borrador, pdf, nombre="borrador.pdf", descripcion=None, usuario_id=medico.id
        )
    )
    ids = {
        "firmada": firmada.id,
        "borrador": borrador.id,
        "adjunto": adjunto.id,
        "oculto": oculto.id,
    }
    await db.commit()
    h = portal["headers"]

    lista = (
        await client.get(f"/api/v1/portal/historias/{ids['firmada']}/adjuntos", headers=h)
    ).json()
    assert [(a["nombre"], a["descripcion"]) for a in lista] == [("examen.pdf", "Hemograma")]
    assert (
        await client.get(f"/api/v1/portal/historias/{ids['borrador']}/adjuntos", headers=h)
    ).status_code == 404
    assert (
        await client.get(f"/api/v1/portal/historias/{uuid4()}/adjuntos", headers=h)
    ).status_code == 404

    url = (await client.get(f"/api/v1/portal/adjuntos/{ids['adjunto']}/url", headers=h)).json()
    assert url["nombre"] == "examen.pdf" and url["url"].startswith("https://")
    assert (
        await client.get(f"/api/v1/portal/adjuntos/{ids['oculto']}/url", headers=h)
    ).status_code == 404
    assert (
        await client.get(f"/api/v1/portal/adjuntos/{uuid4()}/url", headers=h)
    ).status_code == 404


async def test_adjuntos_de_otra_familia_no(client, db, portal):
    medico = await crear_usuario(db, "vet@timu.co", Rol.MEDICO)
    ajena = await db.run_sync(
        clinica.crear_entrada,
        portal["mascota_ajena_id"],
        {"motivo": "Control", "diagnostico": "Sano"},
        medico.id,
    )
    await db.run_sync(clinica.firmar, ajena, medico.id)
    adjunto = await db.run_sync(
        lambda s: clinica.adjuntar(
            s, ajena, b"%PDF-1.4 x", nombre="ajeno.pdf", descripcion=None, usuario_id=medico.id
        )
    )
    ids = (ajena.id, adjunto.id)
    await db.commit()
    h = portal["headers"]
    assert (
        await client.get(f"/api/v1/portal/historias/{ids[0]}/adjuntos", headers=h)
    ).status_code == 404
    assert (await client.get(f"/api/v1/portal/adjuntos/{ids[1]}/url", headers=h)).status_code == 404


async def test_codigo_sin_plantilla_o_para_numeros_que_no_son_de_una_cuenta(
    client, db, portal, monkeypatch
):
    client.cookies.clear()
    monkeypatch.setattr(settings, "WHATSAPP_API_KEY_ATENCION", "clave")
    # Sin la plantilla aprobada el codigo no sale, y la API lo dice igual a todos, tenga cuenta el
    # numero o no (unidad 8d-3, IB-42): es un dato global.
    for telefono in ("300 111 0001", "3009998877"):
        resp = await client.post("/api/v1/auth/codigo", json={"telefono": telefono})
        assert (resp.status_code, resp.json()["detail"]) == (422, auth_service.SIN_CODIGO)
    assert await db.scalar(select(Mensaje).where(Mensaje.plantilla == "codigo_ingreso")) is None
    for telefono in ("3009990000", "no es un celular"):
        resp = await client.post(
            "/api/v1/auth/codigo/verificacion", json={"telefono": telefono, "codigo": "123456"}
        )
        assert resp.status_code == 401, telefono


# --- 6.1 Fotos de sus mascotas ----------------------------------------------------------------

FOTO = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


async def test_la_familia_sube_cambia_y_quita_la_foto_de_su_mascota(client, portal, almacenamiento):
    h = portal["headers"]
    url = f"/api/v1/portal/mascotas/{portal['mascota_id']}/foto"
    for nombre in ("luna.png", "luna2.png"):
        resp = await client.put(url, files={"foto": (nombre, FOTO, "image/png")}, headers=h)
        assert resp.status_code == 200, resp.text
        assert "firma=" in resp.json()["foto_url"]
    ficha = (await client.get("/api/v1/portal/mi-familia", headers=h)).json()
    assert "firma=" in ficha["mascotas"][0]["foto_url"]

    quitada = await client.delete(url, headers=h)
    assert quitada.status_code == 200 and quitada.json()["foto_url"] is None
    # El tipo se valida igual que en el panel.
    disfrazada = await client.put(url, files={"foto": ("x.png", b"<svg/>", "image/png")}, headers=h)
    assert disfrazada.status_code == 422


async def test_la_familia_no_toca_la_foto_de_una_mascota_ajena_ni_de_baja(
    client, portal, db, almacenamiento
):
    h = portal["headers"]
    ajena = f"/api/v1/portal/mascotas/{portal['mascota_ajena_id']}/foto"
    resp = await client.put(ajena, files={"foto": ("x.png", FOTO, "image/png")}, headers=h)
    assert resp.status_code == 404
    assert (await client.delete(ajena, headers=h)).status_code == 404

    propia = await db.get(Mascota, portal["mascota_id"])
    propia.activa = False
    propia.dada_de_baja_en = datetime.now(ZONA_NEGOCIO)
    propia.motivo_baja = "Fallecio"
    await db.commit()
    resp = await client.put(
        f"/api/v1/portal/mascotas/{portal['mascota_id']}/foto",
        files={"foto": ("x.png", FOTO, "image/png")},
        headers=h,
    )
    assert resp.status_code == 404


async def test_la_base_no_deja_a_la_familia_cambiar_una_mascota_ajena(db, portal):
    """Si Python fallara, RLS sigue filtrando: la familia solo actualiza sus mascotas."""

    def como_familia(s) -> tuple[int, int]:
        fijar_contexto(
            s,
            ContextoDb(
                rol="familia", usuario_id=portal["usuario_id"], familia_id=portal["familia_id"]
            ),
        )
        consulta = text("UPDATE mascotas SET foto_archivo_id = NULL WHERE id = :m")
        ajena = s.execute(consulta, {"m": portal["mascota_ajena_id"]}).rowcount
        propia = s.execute(consulta, {"m": portal["mascota_id"]}).rowcount
        return ajena, propia

    assert await db.run_sync(como_familia) == (0, 1)


async def test_el_equipo_quita_la_foto_de_una_mascota(client, portal, headers, almacenamiento):
    url = f"/api/v1/mascotas/{portal['mascota_id']}/foto"
    await client.put(url, files={"foto": ("x.png", FOTO, "image/png")}, headers=headers)
    resp = await client.delete(url, headers=headers)
    assert resp.status_code == 200 and resp.json()["foto_url"] is None


@pytest.mark.obligacion("6.23-02")
async def test_en_mora_el_portal_deja_agendar(client, db, portal):
    """Respuesta 47 de TIMU: en los dias de gracia el portal no dice el plan en pausa ni impide
    agendar. Agregar un peludo sigue sin poderse (valor provisional: TIMU no lo dijo)."""
    contrato = await db.get(Contrato, portal["contrato_id"])
    contrato.estado = "en_mora"
    await db.commit()
    plan = (await client.get("/api/v1/portal/plan", headers=portal["headers"])).json()
    assert plan["motivo_sin_agendar"] is None
    assert "todos los servicios" in plan["aviso_pausa"]
    assert "pausa" not in plan["aviso_pausa"].split(".")[0]
    assert (
        plan["motivo_sin_alta"] == "Tienes cuotas vencidas: al pagarlas, podrás agregar un peludo."
    )


@pytest.mark.obligacion("6.2-06")
async def test_en_la_espera_para_reactivar_el_portal_dice_desde_cuando(client, db, portal):
    """Respuestas 48 y 59 de TIMU: pagado, la cobertura vuelve 24 horas habiles despues. El portal
    dice la hora; deja agendar para despues, y orientacion y peludos nuevos, desde entonces."""
    vuelve = datetime(2030, 1, 14, 15, 0, tzinfo=ZONA_NEGOCIO)
    db.add(
        PeriodoSinCobertura(
            contrato_id=portal["contrato_id"],
            familia_id=(await db.get(Contrato, portal["contrato_id"])).familia_id,
            desde=datetime(2026, 1, 1, tzinfo=ZONA_NEGOCIO),
            hasta=vuelve,
        )
    )
    await db.commit()
    plan = (await client.get("/api/v1/portal/plan", headers=portal["headers"])).json()
    assert plan["estado"] == "activa" and plan["motivo_sin_agendar"] is None
    assert plan["aviso_pausa"] == (
        "Recibimos tu pago: la cobertura de tu plan vuelve el lunes 14 de enero a las 3:00 p. m. "
        "Ya puedes agendar visitas para cuando vuelva, y desde entonces podrás hablar con un "
        "veterinario y agregar peludos."
    )
    assert plan["motivo_sin_alta"] == (
        "Podrás agregar un peludo cuando vuelva la cobertura, el lunes 14 de enero a las 3:00 p. m."
    )
    assert plan["motivo_sin_orientacion"].startswith("Podrás hablar con un veterinario cuando")
    assert datetime.fromisoformat(plan["cobertura_vuelve"]) == vuelve


async def test_el_plan_dice_por_que_no_se_puede_agendar(client, db, portal, monkeypatch):
    """DEU-2: el portal no copia las causas de la elegibilidad del backend."""
    contrato = await db.get(Contrato, portal["contrato_id"])
    contrato.estado = "congelada"
    await db.commit()
    plan = (await client.get("/api/v1/portal/plan", headers=portal["headers"])).json()
    assert plan["motivo_sin_agendar"].startswith("Tu plan está en pausa por cuotas vencidas")
    # R4-CIE-02: en pausa tampoco se agrega un peludo, y el plan lo dice antes del formulario con
    # el mismo texto con que la cotizacion lo rechaza. Congelado no hay ningun servicio del plan,
    # tampoco la orientacion virtual (respuesta de TIMU del 2026-12-04).
    assert plan["motivo_sin_alta"] == (
        "Tu plan está en pausa por cuotas vencidas: podrás agregar un peludo cuando vuelva la "
        "cobertura, 24 horas hábiles después de pagarlas."
    )
    assert "no puedes hablar con un veterinario" in plan["aviso_pausa"]
    assert "la cobertura vuelve 24 horas hábiles después" in plan["aviso_pausa"]
    assert plan["motivo_sin_orientacion"] is not None and plan["cobertura_vuelve"] is None
    # El estado del plan se comprueba antes que el plan elegido: cualquier id sirve.
    cotizacion = await client.post(
        "/api/v1/portal/peludos/cotizacion",
        json={"especie": "canino", "plan_id": str(uuid4())},
        headers=portal["headers"],
    )
    assert cotizacion.status_code == 422
    assert cotizacion.json()["detail"] == plan["motivo_sin_alta"]
    contrato = await db.get(Contrato, portal["contrato_id"])
    contrato.estado = "activa"
    renovacion = contrato.fecha_renovacion
    await db.commit()
    # Un dia despues de la renovacion, sin renovar.
    monkeypatch.setattr(servicio_portal, "hoy", lambda: renovacion + timedelta(days=1))
    plan = (await client.get("/api/v1/portal/plan", headers=portal["headers"])).json()
    assert plan["motivo_sin_agendar"].startswith("Tu plan venció")


@pytest.mark.obligacion("6.9-03", "9-02", "I-28")
async def test_la_familia_agenda_un_preventivo_concreto(client, db, portal):
    """DEU-3: elige el preventivo; agendarlo es su autorizacion y la visita queda enlazada."""
    db.add(
        Franja(
            ciudad="Cali",
            modalidad="preventivo",
            dia_semana=DIA.weekday(),
            hora_inicio=time(8),
            hora_fin=time(12),
            capacidad=2,
        )
    )
    evento = EventoPreventivo(
        mascota_id=portal["mascota_id"],
        esquema_codigo="can_rabia",
        tipo=TipoPreventivo.VACUNA,
        es_refuerzo=True,
        fecha_programada=hoy() - timedelta(days=3),
        estado=EstadoEventoPreventivo.PROGRAMADO,
        requiere_autorizacion=True,
    )
    ajeno = EventoPreventivo(
        mascota_id=portal["mascota_ajena_id"],
        tipo=TipoPreventivo.VACUNA,
        fecha_programada=hoy(),
        estado=EstadoEventoPreventivo.PROGRAMADO,
    )
    db.add_all([evento, ajeno])
    await db.flush()
    evento_id, ajeno_id = evento.id, ajeno.id
    await db.commit()
    h = portal["headers"]

    [propio] = (await client.get("/api/v1/portal/preventivos", headers=h)).json()
    assert propio["id"] == str(evento_id)
    assert (propio["nombre"], propio["vencido"]) == ("Antirrábica canina, refuerzo", True)
    assert propio["tipo_servicio_codigo"] == "vacunacion"

    # Una vacunacion sin decir cual ya no se agenda: no aplicaria nada al completarse.
    generica = await client.post(
        "/api/v1/portal/servicios",
        json={
            "mascota_id": str(portal["mascota_id"]),
            "tipo_codigo": "vacunacion",
            "inicio": _hora(9),
        },
        headers=h,
    )
    assert generica.status_code == 422
    assert "Elige cuál" in generica.json()["detail"]
    # El de otra familia no existe para esta.
    otro = await client.post(
        f"/api/v1/portal/preventivos/{ajeno_id}/visita", json={"inicio": _hora(9)}, headers=h
    )
    assert otro.status_code == 404

    visita = await client.post(
        f"/api/v1/portal/preventivos/{evento_id}/visita", json={"inicio": _hora(9)}, headers=h
    )
    assert visita.status_code == 201, visita.text
    assert visita.json()["estado"] == "agendado"
    await db.refresh(evento := await db.get(EventoPreventivo, evento_id))
    assert (evento.servicio_id, evento.autorizado) == (UUID(visita.json()["id"]), True)
    assert evento.medio_autorizacion == "portal"
    assert (await client.get("/api/v1/portal/preventivos", headers=h)).json() == []


# --- Unidad 8c: la familia sabe por que no puede agendar y pide que TIMU lo revise ----------
# Decidido con el usuario el 2026-12-15 (problema de diseno 14): al elegir peludo y servicio, el
# portal pregunta si puede; si no, le dice por que con sus palabras y le ofrece pedirlo, salvo con
# el plan en pausa o vencido. Lo que depende de la fecha se mira al agendar.


def _regla_en_cali(db) -> None:
    db.add(
        Regla(
            codigo="sin_domicilio_en_cali",
            nombre="Sin domicilio en Cali esta semana",
            evento="servicio.elegibilidad",
            condicion={"campo": "familia.ciudad", "op": "eq", "valor": "Cali"},
            accion={
                "tipo": "rechazar",
                "motivo": "Cali sin medico a domicilio esta semana",
                "motivo_familia": "Esta semana no tenemos médicos a domicilio en Cali.",
            },
            prioridad=10,
        )
    )


async def _puede(client, portal, mascota_id=None, fecha: date | None = None) -> dict:
    resp = await client.get(
        "/api/v1/portal/elegibilidad",
        params={
            "mascota_id": str(mascota_id or portal["mascota_id"]),
            "tipo_codigo": "consulta_domiciliaria",
            **({"fecha": fecha.isoformat()} if fecha else {}),
        },
        headers=portal["headers"],
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


@pytest.mark.obligacion("6.5-03", parte="el porqué dicho a la familia")
async def test_antes_de_elegir_la_fecha_sabe_si_puede_y_por_que(client, db, portal):
    assert await _puede(client, portal) == {
        "elegible": True,
        "motivos": [],
        "desde": None,
        "puede_pedir": False,
        "ya_pedida": False,
        "si_antes": None,
    }
    _regla_en_cali(db)
    await db.commit()
    assert await _puede(client, portal) == {
        "elegible": False,
        "motivos": ["Esta semana no tenemos médicos a domicilio en Cali."],
        "desde": None,
        "puede_pedir": True,
        "ya_pedida": False,
        "si_antes": None,
    }
    # Al agendar igual, el porque con sus palabras, no con las del equipo.
    resp = await client.post(
        "/api/v1/portal/servicios",
        json={
            "mascota_id": str(portal["mascota_id"]),
            "tipo_codigo": "consulta_domiciliaria",
            "inicio": _hora(9),
        },
        headers=portal["headers"],
    )
    assert resp.status_code == 422
    assert resp.json()["detail"] == "Esta semana no tenemos médicos a domicilio en Cali."


@pytest.mark.obligacion("6.5-03", parte="el porqué dicho a la familia")
async def test_con_el_plan_en_pausa_no_se_ofrece_pedirlo(client, db, portal):
    contrato = await db.get(Contrato, portal["contrato_id"])
    contrato.estado = "congelada"
    await db.commit()
    respuesta = await _puede(client, portal)
    assert respuesta["elegible"] is False and respuesta["puede_pedir"] is False
    assert respuesta["motivos"] == [servicios.PLAN_EN_PAUSA]


@pytest.mark.obligacion("6.5-03", parte="el porqué dicho a la familia")
async def test_en_la_espera_para_reactivar_puede_elegir_fecha(client, db, portal):
    """Respuesta 48: se agenda para despues de que vuelve; eso se mira con la fecha elegida."""
    db.add(
        PeriodoSinCobertura(
            contrato_id=portal["contrato_id"],
            familia_id=portal["familia_id"],
            desde=ahora() - timedelta(days=3),
            hasta=datetime.combine(DIA, time(10), ZONA_NEGOCIO),
        )
    )
    await db.commit()
    # Hoy no, y dice desde que dia si: el calendario se abre ahi. No se pide que TIMU lo revise,
    # porque la espera acaba sola.
    hoy_no = await _puede(client, portal)
    assert (hoy_no["elegible"], hoy_no["puede_pedir"]) == (False, False)
    assert hoy_no["desde"] == DIA.isoformat()
    assert (await _puede(client, portal, fecha=DIA))["elegible"] is True
    # De ese dia, solo las horas en que ya cubre.
    cupos = await client.get(
        "/api/v1/portal/disponibilidad",
        params={"fecha": str(DIA), "tipo_codigo": "consulta_domiciliaria"},
        headers=portal["headers"],
    )
    horas = [datetime.fromisoformat(c["inicio"]).astimezone(ZONA_NEGOCIO) for c in cupos.json()]
    assert horas and min(horas).time() >= time(10)
    antes = await client.post(
        "/api/v1/portal/servicios",
        json={
            "mascota_id": str(portal["mascota_id"]),
            "tipo_codigo": "consulta_domiciliaria",
            "inicio": _hora(9),
        },
        headers=portal["headers"],
    )
    assert antes.status_code == 422
    assert antes.json()["detail"].startswith("Tu cobertura vuelve el ")
    assert antes.json()["detail"].endswith("Elige una fecha desde entonces.")


async def test_no_pregunta_por_el_peludo_de_otra_familia(client, portal):
    resp = await client.get(
        "/api/v1/portal/elegibilidad",
        params={
            "mascota_id": str(portal["mascota_ajena_id"]),
            "tipo_codigo": "consulta_domiciliaria",
        },
        headers=portal["headers"],
    )
    assert resp.status_code in (403, 404, 422)


@pytest.fixture
async def con_una_consulta(db, portal):
    """El plan del peludo da una consulta al mes."""
    p = await db.run_sync(
        fabricas.plan,
        "una_al_mes",
        beneficios=[{"beneficio_codigo": "consulta_medica", "cupo": 1, "periodo_cupo": "mensual"}],
    )
    await db.execute(
        text("UPDATE afiliaciones_mascota SET plan_id = :p WHERE mascota_id = :m"),
        {"p": p.id, "m": portal["mascota_id"]},
    )
    await db.commit()
    return portal


async def _gasta(db, portal, cuando: datetime) -> None:
    db.add(
        Servicio(
            familia_id=portal["familia_id"],
            mascota_id=portal["mascota_id"],
            tipo_codigo="consulta_domiciliaria",
            tipo="domiciliario",
            estado="agendado",
            ciudad="Cali",
            programado_para=cuando,
        )
    )
    await db.commit()


def _en_meses(n: int) -> date:
    """El dia 10 de dentro de `n` meses."""
    return sumar_meses(hoy().replace(day=10), n)


def _con_franja(desde: date) -> date:
    """El primer dia con horarios desde ese: la agenda de `portal` abre un dia a la semana."""
    return desde + timedelta(days=(DIA.weekday() - desde.weekday()) % 7)


@pytest.mark.obligacion("6.5-10")
async def test_con_el_mes_gastado_dice_por_que_y_desde_cuando(client, db, con_una_consulta):
    """Decidido con el usuario el 2026-12-25: el calendario se abre en el primer dia con cupo, y
    la familia puede pedir que TIMU revise uno sin el. Antes el portal ensenaba las franjas y el
    porque salia como error al agendar."""
    await _gasta(db, con_una_consulta, ahora())
    peludo = (await db.get(Mascota, con_una_consulta["mascota_id"])).nombre
    siguiente = _con_franja(_en_meses(1).replace(day=1))
    assert await _puede(client, con_una_consulta) == {
        "elegible": False,
        "motivos": [
            f"{peludo} ya usó lo que su plan incluye de Consulta médica este mes (1 por mes)."
        ],
        "desde": siguiente.isoformat(),
        "puede_pedir": True,
        "ya_pedida": False,
        "si_antes": None,
    }
    assert (await _puede(client, con_una_consulta, fecha=siguiente))["elegible"] is True
    # Un dia de otro mes gastado, con este libre.
    await _gasta(db, con_una_consulta, datetime.combine(_en_meses(2), time(9), ZONA_NEGOCIO))
    otro = await _puede(client, con_una_consulta, fecha=_en_meses(2))
    assert f"en {mes_en_palabras(_en_meses(2))}" in otro["motivos"][0]
    assert otro["desde"] == _con_franja(_en_meses(3).replace(day=1)).isoformat()


@pytest.mark.obligacion("6.5-10")
async def test_el_dia_que_propone_tiene_horarios(client, db, con_una_consulta):
    """El primero de enero, festivo, puede estar bloqueado: la familia leia «Estos horarios son
    desde el 1 de enero» sobre un dia sin ninguno."""
    await _gasta(db, con_una_consulta, ahora())
    primero = _con_franja(_en_meses(1).replace(day=1))
    db.add(BloqueoAgenda(fecha=primero, ciudad="Cali", modalidad="domiciliario", motivo="Festivo"))
    await db.commit()
    siguiente = primero + timedelta(days=7)
    assert (await _puede(client, con_una_consulta))["desde"] == siguiente.isoformat()
    # Sin ninguno en un mes no propone fecha: solo queda pedir que TIMU lo revise.
    await db.execute(update(Franja).values(activa=False))
    await db.commit()
    sin_agenda = await _puede(client, con_una_consulta)
    assert (sin_agenda["desde"], sin_agenda["puede_pedir"]) == (None, True)


async def _al_cambiar(client, portal, servicio_id, fecha: date) -> dict:
    resp = await client.get(
        f"/api/v1/portal/servicios/{servicio_id}/reprogramacion",
        params={"fecha": fecha.isoformat()},
        headers=portal["headers"],
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


@pytest.mark.obligacion("6.5-06", parte="lo que pasa con el cupo al mover una cita")
async def test_al_cambiar_la_fecha_sabe_antes_si_ese_mes_esta_gastado(client, db, con_una_consulta):
    """La familia no la mueve a un mes gastado, y el equipo si (decidido con el usuario el
    2026-12-25): por eso le dice que escriba."""
    for n in (1, 2):
        await _gasta(db, con_una_consulta, datetime.combine(_en_meses(n), time(9), ZONA_NEGOCIO))
    cita = await db.scalar(
        select(Servicio.id)
        .where(Servicio.familia_id == con_una_consulta["familia_id"])
        .order_by(Servicio.programado_para)
        .limit(1)
    )
    libre = {"puede": True, "motivo": None, "desde": None}
    assert await _al_cambiar(client, con_una_consulta, cita, _en_meses(1)) == libre
    assert await _al_cambiar(client, con_una_consulta, cita, _en_meses(3)) == libre
    gastado = await _al_cambiar(client, con_una_consulta, cita, _en_meses(2))
    assert (gastado["puede"], gastado["desde"]) == (
        False,
        _con_franja(_en_meses(3).replace(day=1)).isoformat(),
    )
    assert gastado["motivo"].endswith(
        f"en {mes_en_palabras(_en_meses(2))} (1 por mes). Elige otra fecha o, si tiene que ser "
        "esta, escríbenos por WhatsApp."
    )


@pytest.mark.parametrize("accion", ["reprogramacion", "cancelacion"])
async def test_el_motivo_mas_largo_que_admite_el_portal_se_guarda(client, db, portal, accion):
    """La API admite 255 y le antepone «[portal]»: no cabia en la columna y daba 500."""
    await _gasta(db, portal, datetime.combine(DIA, time(9), ZONA_NEGOCIO))
    cita = await db.scalar(
        select(Servicio.id).where(Servicio.familia_id == portal["familia_id"]).limit(1)
    )
    cuerpo = {"inicio": _hora(11)} if accion == "reprogramacion" else {"estado": "agendado"}
    resp = await client.post(
        f"/api/v1/portal/servicios/{cita}/{accion}",
        json={**cuerpo, "motivo": "x" * 255},
        headers=portal["headers"],
    )
    assert resp.status_code == 200, resp.text


async def test_no_pregunta_por_cambiar_la_cita_de_otra_familia(client, db, portal):
    ajeno = Servicio(
        familia_id=portal["ajena_id"],
        mascota_id=portal["mascota_ajena_id"],
        tipo_codigo="consulta_domiciliaria",
        tipo="domiciliario",
        estado="agendado",
        ciudad="Cali",
        programado_para=ahora() + timedelta(days=5),
    )
    db.add(ajeno)
    await db.flush()
    url = f"/api/v1/portal/servicios/{ajeno.id}/reprogramacion"
    await db.commit()
    resp = await client.get(url, params={"fecha": str(DIA)}, headers=portal["headers"])
    assert resp.status_code == 404


@pytest.mark.obligacion("6.5-03", parte="los motivos, del dia que se pidio")
async def test_la_familia_pide_un_dia_sin_cupo_y_el_equipo_lee_cual_y_por_que(
    client, db, con_una_consulta
):
    dia = _en_meses(1)
    await _gasta(db, con_una_consulta, datetime.combine(dia, time(9), ZONA_NEGOCIO))
    pedida = await client.post(
        "/api/v1/portal/solicitudes",
        json={
            "mascota_id": str(con_una_consulta["mascota_id"]),
            "tipo_codigo": "consulta_domiciliaria",
            "fecha": dia.isoformat(),
        },
        headers=con_una_consulta["headers"],
    )
    assert pedida.status_code == 201, pedida.text
    servicio = await db.get(Servicio, UUID(pedida.json()["id"]))
    assert servicio.programado_para is None
    assert servicio.observaciones == f"La pidió para el {fecha_en_palabras(dia)}."
    [motivo] = servicio.motivos_solicitud
    assert f"de {mes_en_palabras(dia)} " in motivo


@pytest.mark.obligacion("6.10-01")
async def test_la_solicitud_sale_en_sus_proximas_citas(client, portal):
    pedida = await client.post(
        "/api/v1/portal/solicitudes",
        json={"mascota_id": str(portal["mascota_id"]), "tipo_codigo": "consulta_domiciliaria"},
        headers=portal["headers"],
    )
    assert pedida.status_code == 201, pedida.text
    proximas = (await client.get("/api/v1/portal/servicios", headers=portal["headers"])).json()
    assert [(s["id"], s["estado"], s["programado_para"]) for s in proximas] == [
        (pedida.json()["id"], "solicitado", None)
    ]


@pytest.mark.obligacion("6.5-03", parte="la solicitud en la API")
async def test_no_pide_dos_veces_la_misma_revision(client, db, portal):
    """Decidido con el usuario el 2026-12-15: con una solicitud abierta del mismo peludo y servicio,
    no se crea otra (ni otra tarea a Atencion), y el portal lo dice en lugar del boton."""
    _regla_en_cali(db)
    await db.commit()
    cuerpo = {"mascota_id": str(portal["mascota_id"]), "tipo_codigo": "consulta_domiciliaria"}
    primera = await client.post(
        "/api/v1/portal/solicitudes", json=cuerpo, headers=portal["headers"]
    )
    assert primera.status_code == 201, primera.text
    assert await _puede(client, portal) == {
        "elegible": False,
        "motivos": ["Esta semana no tenemos médicos a domicilio en Cali."],
        "desde": None,
        "puede_pedir": False,
        "ya_pedida": True,
        "si_antes": None,
    }
    segunda = await client.post(
        "/api/v1/portal/solicitudes", json=cuerpo, headers=portal["headers"]
    )
    assert segunda.status_code == 422
    assert segunda.json()["detail"] == (
        "Ya le pediste a TIMU que revise esta cita. Verás la respuesta en «Tus citas»."
    )
    abiertas = await db.scalars(
        select(Servicio).where(
            Servicio.familia_id == portal["familia_id"], Servicio.estado == "solicitado"
        )
    )
    assert len(list(abiertas)) == 1


# --- Unidad 8d-1: la familia cancela su solicitud desde el portal ------------------------------


@pytest.mark.obligacion("6.5-03", parte="la solicitud en la API")
async def test_la_familia_cancela_su_solicitud(client, db, portal):
    """Decidido con el usuario el 2026-12-15 (problema de diseno 14): la solicitud se cancela
    siempre, con su motivo, porque no tiene fecha que exija antelacion, y su tarea se cierra sola.
    No se cambia: se cancela y se pide otra."""
    h = portal["headers"]
    pedida = await client.post(
        "/api/v1/portal/solicitudes",
        json={"mascota_id": str(portal["mascota_id"]), "tipo_codigo": "consulta_domiciliaria"},
        headers=h,
    )
    solicitud_id = pedida.json()["id"]
    [listada] = (await client.get("/api/v1/portal/servicios", headers=h)).json()
    assert (listada["puede_cancelar"], listada["puede_cambiar"], listada["sin_cambios"]) == (
        True,
        False,
        None,
    )
    resp = await client.post(
        f"/api/v1/portal/servicios/{solicitud_id}/cancelacion",
        json={"motivo": "Ya no hace falta", "estado": "solicitado"},
        headers=h,
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["estado"] == "cancelado"
    tarea = await db.scalar(select(Tarea).where(Tarea.servicio_id == UUID(solicitud_id)))
    assert tarea is not None and tarea.estado == "cerrada"
    # Cancelada, se puede volver a pedir.
    otra = await client.post(
        "/api/v1/portal/solicitudes",
        json={"mascota_id": str(portal["mascota_id"]), "tipo_codigo": "consulta_domiciliaria"},
        headers=h,
    )
    assert otra.status_code == 201, otra.text


async def test_cancelar_la_solicitud_que_timu_acaba_de_agendar_no_cancela_la_cita(
    client, db, portal, headers
):
    """Unidad 8d-3 (IF-6, decidido con el usuario el 2026-12-16): si TIMU agenda la solicitud
    mientras la familia tiene abierto el modal de cancelarla, el boton de «Cancelar la solicitud»
    no cancela la cita. La familia manda el estado que vio y la API lo compara."""
    h = portal["headers"]
    pedida = await client.post(
        "/api/v1/portal/solicitudes",
        json={"mascota_id": str(portal["mascota_id"]), "tipo_codigo": "consulta_domiciliaria"},
        headers=h,
    )
    solicitud_id = pedida.json()["id"]
    agendada = await client.post(
        f"/api/v1/servicios/{solicitud_id}/programar", json={"inicio": _hora(9)}, headers=headers
    )
    assert agendada.json()["estado"] == "agendado", agendada.text
    resp = await client.post(
        f"/api/v1/portal/servicios/{solicitud_id}/cancelacion",
        json={"motivo": "Ya no hace falta", "estado": "solicitado"},
        headers=h,
    )
    assert resp.status_code == 409, resp.text
    assert resp.json()["detail"] == (
        "Esta cita cambió mientras la mirabas. Revisa cómo quedó antes de cancelarla."
    )
    [cita] = (await client.get("/api/v1/portal/servicios", headers=h)).json()
    assert cita["estado"] == "agendado"


async def test_la_autorizada_sin_fecha_se_cancela_siempre_y_cierra_su_tarea(client, db, portal):
    """Revisor de diseno de la 8d-3 (decidido con el usuario el 2026-12-17): lo autorizado que no
    pudo quedar en su fecha no tiene horario, como la solicitud. Su fecha muerta no decide la
    antelacion (si ya paso, decia «Faltan menos de 4 horas»), se cancela siempre y no se cambia, y
    al cancelarla se cierra la tarea de Atencion de programarla."""
    servicio = Servicio(
        familia_id=portal["familia_id"],
        mascota_id=portal["mascota_id"],
        tipo_codigo="consulta_domiciliaria",
        tipo="domiciliario",
        ciudad="Cali",
        estado="autorizado",
        programado_para=ahora() - timedelta(days=1),
    )
    db.add(servicio)
    await db.flush()
    servicio_id = servicio.id
    await db.run_sync(
        lambda s: tareas.crear(
            s,
            titulo="Programar el servicio autorizado: su fecha ya no se puede",
            area="servicio_cliente",
            familia_id=portal["familia_id"],
            servicio_id=servicio_id,
            origen=servicios.SIN_CUPO_AL_AUTORIZAR,
            clave=f"{servicios.SIN_CUPO_AL_AUTORIZAR}:{servicio_id}",
        )
    )
    await db.commit()
    h = portal["headers"]
    [cita] = (await client.get("/api/v1/portal/servicios", headers=h)).json()
    assert (cita["puede_cambiar"], cita["puede_cancelar"], cita["sin_cambios"]) == (
        False,
        True,
        None,
    )
    resp = await client.post(
        f"/api/v1/portal/servicios/{servicio_id}/cancelacion",
        json={"motivo": "Ya no hace falta", "estado": "autorizado"},
        headers=h,
    )
    assert resp.json()["estado"] == "cancelado", resp.text
    tarea = await db.scalar(select(Tarea).where(Tarea.servicio_id == servicio_id))
    assert tarea is not None and tarea.estado == "cerrada"


# --- Unidad 72b, parte 4b: la consulta en una clinica aliada, desde el portal --------------------


@pytest.fixture
async def en_bogota(db, portal):
    """La familia vive en Bogota, que no va a la clinica de TIMU, con una aliada con convenio."""
    await db.execute(update(Familia).values(ciudad="Bogotá"))
    clinica = ClinicaAliada(
        nombre="Clinica Norte",
        ciudad="Bogotá",
        direccion="Calle 127 # 15-30",
        como_llegar="Frente al parque",
        telefonos=[{"numero": "+576017654321", "whatsapp": False, "nota": None}],
        nit="900123456",
    )
    db.add(clinica)
    await db.flush()
    db.add(
        ConvenioAliada(
            clinica_id=clinica.id,
            beneficio="Radiografia",
            cobertura_pct=80,
            tarifa=120000,
            vigente_desde=hoy() - timedelta(days=30),
        )
    )
    p = await db.run_sync(
        fabricas.plan,
        "con_consulta",
        beneficios=[{"beneficio_codigo": "consulta_medica", "cupo": 1}],
    )
    await db.execute(
        text("UPDATE afiliaciones_mascota SET plan_id = :p WHERE mascota_id = :m"),
        {"p": p.id, "m": portal["mascota_id"]},
    )
    datos = {**portal, "clinica_id": clinica.id}
    await db.commit()
    return datos


async def _pedir(client, familia):
    return await client.post(
        "/api/v1/portal/solicitudes",
        json={
            "mascota_id": str(familia["mascota_id"]),
            "tipo_codigo": "consulta_aliada",
            "observaciones": "Tose por las noches",
        },
        headers=familia["headers"],
    )


async def _emitir(db, familia, servicio_id: str):
    """Atencion la remite desde la ficha de la solicitud (`test_aliadas.py`)."""
    atencion = await crear_usuario(db, "atiende@timu.co", Rol.ATENCION_CLIENTE)
    remision = await db.run_sync(
        lambda s: aliadas.emitir(
            s,
            clinica_id=familia["clinica_id"],
            mascota_id=familia["mascota_id"],
            tipo_codigo="consulta_aliada",
            motivo="Tose por las noches",
            usuario_id=atencion.id,
            servicio_id=UUID(servicio_id),
        )
    )
    datos = {"id": remision.id, "codigo": remision.codigo, "vence_en": str(remision.vence_en)}
    await db.commit()
    return datos


@pytest.mark.obligacion("6.5-10")
async def test_la_familia_de_bogota_pide_la_consulta_en_la_aliada(client, db, en_bogota):
    """Respuestas 67 y 68 de TIMU: se le propone, la pide sin fecha y le llega a Atencion. Antes el
    portal solo le ofrecia lo que va a su casa."""
    h = en_bogota["headers"]
    plan = (await client.get("/api/v1/portal/plan", headers=h)).json()
    tipos = {t["codigo"]: t["modalidad"] for t in plan["tipos_agendables"]}
    assert tipos["consulta_aliada"] == "aliada"
    assert "consulta_clinica" not in tipos and "atencion_aliada" not in tipos
    assert plan["consulta_en_aliada"] == (
        "En Bogotá, la consulta en clínica es en una clínica aliada. Pídela aquí y el equipo de "
        "TIMU la gestiona."
    )
    params = {"mascota_id": str(en_bogota["mascota_id"]), "tipo_codigo": "consulta_aliada"}
    puede = await client.get("/api/v1/portal/elegibilidad", params=params, headers=h)
    assert puede.json() == {
        "elegible": True,
        "motivos": [],
        "desde": None,
        "puede_pedir": True,
        "ya_pedida": False,
        "si_antes": None,
    }
    # No tiene franjas de TIMU ni se agenda con fecha.
    cupos = await client.get(
        "/api/v1/portal/disponibilidad",
        params={"fecha": str(DIA), "tipo_codigo": "consulta_aliada"},
        headers=h,
    )
    assert cupos.json() == []
    con_fecha = await client.post(
        "/api/v1/portal/servicios", json={**params, "inicio": _hora(9)}, headers=h
    )
    assert con_fecha.status_code == 422
    assert "se pide sin fecha" in con_fecha.json()["detail"]

    pedida = await _pedir(client, en_bogota)
    assert pedida.status_code == 201, pedida.text
    assert (pedida.json()["estado"], pedida.json()["programado_para"]) == ("solicitado", None)
    tarea = await db.scalar(select(Tarea).where(Tarea.servicio_id == UUID(pedida.json()["id"])))
    assert (tarea.area, tarea.estado) == ("servicio_cliente", "abierta")
    otra = await client.get("/api/v1/portal/elegibilidad", params=params, headers=h)
    assert (otra.json()["puede_pedir"], otra.json()["ya_pedida"]) == (False, True)
    assert (await _pedir(client, en_bogota)).status_code == 422


async def _puede_en_aliada(client, familia):
    resp = await client.get(
        "/api/v1/portal/elegibilidad",
        params={"mascota_id": str(familia["mascota_id"]), "tipo_codigo": "consulta_aliada"},
        headers=familia["headers"],
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


@pytest.mark.obligacion("6.5-10")
async def test_sin_cupo_la_consulta_en_la_aliada_dice_por_que_y_deja_pedirla(client, db, en_bogota):
    """No se elige fecha, asi que cuenta el cupo de hoy. Con el cupo contado en la fecha de la cita
    el portal dejo de avisarlo y ofrecia pedirla como si le quedara (2026-12-25)."""
    db.add(
        Servicio(
            familia_id=en_bogota["familia_id"],
            mascota_id=en_bogota["mascota_id"],
            tipo_codigo="consulta_domiciliaria",
            tipo="domiciliario",
            estado="completado",
            ciudad="Bogotá",
            programado_para=ahora(),
        )
    )
    await db.commit()
    puede = await _puede_en_aliada(client, en_bogota)
    [motivo] = puede.pop("motivos")
    assert "ya usó lo que su plan incluye de Consulta médica este año (1 por año)." in motivo
    # No hay calendario que abrir en otra fecha: la cita la da la aliada.
    assert puede == {
        "elegible": False,
        "desde": None,
        "puede_pedir": True,
        "ya_pedida": False,
        "si_antes": None,
    }


PARTICULAR = (
    "Si la necesita antes, puedes pedirla por WhatsApp como servicio particular, con su costo."
)


async def _en_carencia(db, familia, dias: int) -> date:
    """Le pone esa carencia a la consulta de su plan. Devuelve el primer dia que la cubre."""
    plan = await db.run_sync(contratos.plan_de_mascota, familia["mascota_id"])
    consulta = {"beneficio_codigo": "consulta_medica", "cupo": 1, "carencia_dias": dias}
    await db.run_sync(planes.reemplazar_beneficios, plan, [consulta])
    desde = await db.scalar(
        select(AfiliacionMascota.afiliado_desde).where(
            AfiliacionMascota.mascota_id == familia["mascota_id"]
        )
    )
    await db.commit()
    return desde + timedelta(days=dias)


@pytest.mark.obligacion("6.5-06", parte="la carencia del beneficio")
async def test_en_carencia_el_portal_abre_el_primer_dia_y_dice_que_hacer_si_urge(
    client, db, portal
):
    """No ofrece pedir que TIMU lo revise, porque el equipo tampoco la puede programar: acaba sola.
    La salida es el servicio particular, como dice TIMU de quien esta sin cobertura (respuesta
    48)."""
    dias = (DIA - hoy()).days + 1
    empieza = await _en_carencia(db, portal, dias)
    params = {
        "mascota_id": str(portal["mascota_id"]),
        "tipo_codigo": "consulta_domiciliaria",
        "fecha": str(hoy()),
    }
    resp = await client.get("/api/v1/portal/elegibilidad", params=params, headers=portal["headers"])
    puede = resp.json()
    [motivo] = puede.pop("motivos")
    dicho = "24 horas" if dias == 1 else f"{dias} días"
    assert motivo == (
        f"El plan de Mascota0 cubre Consulta médica desde el {fecha_cercana_en_palabras(empieza)},"
        f" {dicho} después de afiliarse."
    )
    con_horarios = date.fromisoformat(puede.pop("desde"))
    assert con_horarios >= empieza
    assert puede == {
        "elegible": False,
        "puede_pedir": False,
        "ya_pedida": False,
        "si_antes": PARTICULAR,
    }


@pytest.mark.obligacion("6.5-06", parte="la carencia del beneficio")
async def test_en_carencia_la_consulta_en_la_aliada_se_pide_desde_ese_dia(client, db, en_bogota):
    """No tiene fecha que elegir. Pedida antes, la solicitud esperaria semanas sin que nadie la
    pudiera remitir."""
    empieza = await _en_carencia(db, en_bogota, 30)
    assert await _puede_en_aliada(client, en_bogota) == {
        "elegible": False,
        "motivos": [
            "El plan de Mascota0 cubre Consulta médica desde el"
            f" {fecha_cercana_en_palabras(empieza)}, 30 días después de afiliarse."
        ],
        "desde": None,
        "puede_pedir": False,
        "ya_pedida": False,
        "si_antes": f"Podrás pedirla desde ese día. {PARTICULAR}",
    }
    # Y ese dia, si.
    await db.execute(update(AfiliacionMascota).values(afiliado_desde=hoy() - timedelta(days=30)))
    await db.commit()
    puede = await _puede_en_aliada(client, en_bogota)
    assert (puede["elegible"], puede["puede_pedir"], puede["si_antes"]) == (True, True, None)


@pytest.mark.obligacion("6.5-10")
async def test_en_la_espera_para_reactivar_la_consulta_en_la_aliada_se_pide_igual(
    client, db, en_bogota
):
    """La espera acaba sola en 24 horas habiles y TIMU la gestiona despues: no hay fecha que
    elegir que lo arregle."""
    db.add(
        PeriodoSinCobertura(
            contrato_id=en_bogota["contrato_id"],
            familia_id=en_bogota["familia_id"],
            desde=ahora() - timedelta(days=1),
            hasta=ahora() + timedelta(days=1),
        )
    )
    await db.commit()
    assert await _puede_en_aliada(client, en_bogota) == {
        "elegible": True,
        "motivos": [],
        "desde": None,
        "puede_pedir": True,
        "ya_pedida": False,
        "si_antes": None,
    }


@pytest.mark.obligacion("6.5-10")
@pytest.mark.parametrize("por_que", ["sin_aliada", "va_a_la_clinica"])
async def test_solo_se_ofrece_donde_hay_una_aliada_y_no_la_clinica(client, db, en_bogota, por_que):
    if por_que == "sin_aliada":
        await db.execute(update(ClinicaAliada).values(activa=False))
    else:
        await db.execute(update(Familia).values(ciudad="Medellín"))
        await db.execute(update(ClinicaAliada).values(ciudad="Medellín"))
        await _clinica_en_medellin(db)
    await db.commit()
    h = en_bogota["headers"]
    plan = (await client.get("/api/v1/portal/plan", headers=h)).json()
    assert "consulta_aliada" not in {t["codigo"] for t in plan["tipos_agendables"]}
    assert plan["consulta_en_aliada"] is None
    pedida = await _pedir(client, en_bogota)
    assert pedida.status_code == 422
    assert "a traves del equipo de TIMU" in pedida.json()["detail"]


@pytest.mark.obligacion("6.5-10")
async def test_la_cita_en_la_aliada_dice_donde_con_que_codigo_y_hasta_cuando(client, db, en_bogota):
    """La remision guarda la hora de emision como fecha del servicio: en «Tus citas» salia como
    Programada a esa hora, entre las pasadas, y decia que faltaban menos de 4 horas."""
    h = en_bogota["headers"]
    pedida = (await _pedir(client, en_bogota)).json()
    remision = await _emitir(db, en_bogota, pedida["id"])
    citas = (await client.get("/api/v1/portal/servicios", headers=h)).json()
    assert len(citas) == 1
    cita = citas[0]
    assert (cita["id"], cita["estado"], cita["programado_para"]) == (pedida["id"], "agendado", None)
    assert cita["remision"] == {
        "situacion": "vigente",
        "clinica": "Clinica Norte",
        # Con como llegar: es lo que lee la familia para ir.
        "direccion": "Calle 127 # 15-30, Frente al parque",
        "telefono": "+576017654321",
        "codigo": remision["codigo"],
        "emitida_en": str(hoy()),
        "vence_en": remision["vence_en"],
        "fecha_atencion": None,
    }
    # Hay que anular el codigo: la cancela el equipo.
    assert (cita["puede_cambiar"], cita["puede_cancelar"], cita["puede_confirmar"]) == (
        False,
        False,
        False,
    )
    assert cita["sin_cambios"] == "Para cancelarla, escríbenos por WhatsApp."
    cancelar = await client.post(
        f"/api/v1/portal/servicios/{cita['id']}/cancelacion",
        json={"motivo": "Ya no", "estado": "agendado"},
        headers=h,
    )
    assert cancelar.status_code == 422


@pytest.mark.obligacion("6.5-10")
async def test_la_cita_en_la_aliada_sigue_a_su_remision(client, db, en_bogota, monkeypatch):
    """Con el plan en pausa la clinica no la recibe, y vencida o anulada ya no sirve: el codigo solo
    se ensena mientras vale."""
    h = en_bogota["headers"]
    pedida = (await _pedir(client, en_bogota)).json()
    remision = await _emitir(db, en_bogota, pedida["id"])

    async def leer() -> dict:
        citas = await client.get(
            "/api/v1/portal/servicios", params={"incluir_pasados": True}, headers=h
        )
        return citas.json()[0]

    pausa = PeriodoSinCobertura(
        contrato_id=en_bogota["contrato_id"],
        familia_id=en_bogota["familia_id"],
        desde=ahora() - timedelta(hours=1),
    )
    db.add(pausa)
    await db.commit()
    suspendida = (await leer())["remision"]
    assert (suspendida["situacion"], suspendida["codigo"]) == ("suspendida", None)
    await db.execute(update(PeriodoSinCobertura).values(hasta=ahora() - timedelta(minutes=1)))
    await db.commit()
    assert (await leer())["remision"]["situacion"] == "vigente"

    with monkeypatch.context() as m:
        m.setattr("app.modules.aliadas.service.hoy", lambda: hoy() + timedelta(days=31))
        vencida = await leer()
        assert (vencida["remision"]["situacion"], vencida["remision"]["codigo"]) == (
            "vencida",
            None,
        )

    def reportar(s):
        aliadas.reportar_atencion(
            s,
            remision["codigo"],
            en_bogota["clinica_id"],
            fecha=hoy(),
            valor_atencion=100000,
            resumen="Tos leve.",
            usuario_id=en_bogota["usuario_id"],
        )

    await db.run_sync(reportar)
    await db.commit()
    usada = await leer()
    assert (usada["estado"], usada["remision"]["situacion"]) == ("completado", "usada")
    assert (usada["remision"]["fecha_atencion"], usada["remision"]["codigo"]) == (str(hoy()), None)


async def test_cancelado_su_servicio_la_remision_no_ensena_el_codigo(client, db, en_bogota):
    """Antes del 2026-12-21 se podia cancelar el servicio sin anular la remision: la clinica ya no
    la puede reportar, asi que a la familia no se le manda alli."""
    h = en_bogota["headers"]
    pedida = (await _pedir(client, en_bogota)).json()
    await _emitir(db, en_bogota, pedida["id"])
    await db.execute(
        update(Servicio)
        .where(Servicio.id == UUID(pedida["id"]))
        .values(estado="cancelado", motivo_estado="La familia desistio")
    )
    await db.commit()
    citas = await client.get(
        "/api/v1/portal/servicios", params={"incluir_pasados": True}, headers=h
    )
    remision = citas.json()[0]["remision"]
    assert (remision["situacion"], remision["codigo"]) == ("anulada", None)


async def test_la_familia_solo_lee_sus_remisiones_y_la_clinica_a_la_que_va(db, en_bogota):
    """Lo decide la base (RLS): ni las remisiones de otra ni las clinicas a las que no va."""
    await _emitir(db, en_bogota, await _solicitud_de(db, en_bogota))
    db.add(ClinicaAliada(nombre="Otra clinica", ciudad="Bogotá"))
    await db.commit()

    async def ve(familia_id) -> tuple[int, int]:
        await db.run_sync(
            fijar_contexto,
            ContextoDb(rol="familia", usuario_id=en_bogota["usuario_id"], familia_id=familia_id),
        )
        remisiones = await db.scalar(text("SELECT count(*) FROM remisiones_aliadas"))
        clinicas = await db.scalar(text("SELECT count(*) FROM clinicas_aliadas"))
        return remisiones, clinicas

    assert await ve(en_bogota["familia_id"]) == (1, 1)
    assert await ve(en_bogota["ajena_id"]) == (0, 0)


async def _solicitud_de(db, familia) -> str:
    servicio = Servicio(
        familia_id=familia["familia_id"],
        mascota_id=familia["mascota_id"],
        tipo_codigo="consulta_aliada",
        tipo="aliada",
        ciudad="Bogotá",
        estado="solicitado",
    )
    db.add(servicio)
    await db.flush()
    return str(servicio.id)
