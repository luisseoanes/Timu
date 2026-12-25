"""6.5 Servicios, elegibilidad, estados, pendientes y bandeja de tareas."""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from uuid import UUID

import pytest
from httpx import AsyncClient
from sqlalchemy import select, text, update
from sqlalchemy.exc import DBAPIError

from app.core.auditoria import Accion, RegistroAuditoria
from app.core.config import settings
from app.core.enums import EstadoServicio, MedioAutorizacion, Rol, TipoServicio
from app.core.outbox import EventoSaliente
from app.core.tiempo import ZONA_NEGOCIO, ahora, cita_en_palabras, hoy
from app.modules.afiliaciones import ciclo
from app.modules.cartera import contratos
from app.modules.cartera import service as cartera
from app.modules.cartera.models import PeriodoSinCobertura
from app.modules.catalogos.models import TipoServicioCatalogo
from app.modules.comunicaciones.models import Mensaje, PlantillaWhatsApp
from app.modules.familias.models import Familia, Mascota
from app.modules.reglas.models import Regla
from app.modules.servicios import cobertura
from app.modules.servicios import service as servicios
from app.modules.servicios.models import (
    EstadoDelServicio,
    Franja,
    Pendiente,
    Servicio,
    ServicioPaso,
)
from app.modules.tareas.models import Tarea
from tests import fabricas
from tests.conftest import crear_usuario, del_medico, login

DIA = hoy() + timedelta(days=7)


def _hora(h: int, m: int = 0, dia: date = DIA) -> str:
    return datetime.combine(dia, time(h, m)).isoformat()  # sin zona: hora de Colombia


@pytest.fixture
async def agenda(db):
    for modalidad in ("domiciliario", "preventivo"):
        db.add(
            Franja(
                ciudad="Cali",
                modalidad=modalidad,
                dia_semana=DIA.weekday(),
                hora_inicio=time(8),
                hora_fin=time(12),
                capacidad=1,
            )
        )
    await db.flush()


@dataclass
class Ids:
    """Solo ids: una peticion fallida revierte la sesion y expira los objetos ORM."""

    id: UUID
    mascota_id: UUID


def ids(familia) -> Ids:
    return Ids(familia.id, familia.mascotas[0].id)


@pytest.fixture
async def afiliada(db, agenda) -> Ids:
    familia, _ = await fabricas.afiliada(db, hoy())
    await db.commit()
    return ids(familia)


async def _agendar(
    client, headers, familia: Ids, tipo="consulta_domiciliaria", inicio=None, autorizacion=None
):
    """Con `autorizacion` (un medio), la familia ya lo autorizo (unidad 7)."""
    cuerpo = {
        "familia_id": str(familia.id),
        "mascota_id": str(familia.mascota_id),
        "tipo_codigo": tipo,
        "inicio": inicio or _hora(9),
    }
    if autorizacion:
        cuerpo["autorizacion_familia"] = {"medio": autorizacion}
    return await client.post("/api/v1/servicios", json=cuerpo, headers=headers)


# --- 6.5 --------------------------------------------------------------------------------


@pytest.mark.obligacion("6.5-01")
@pytest.mark.obligacion("6.5-10", parte="los huecos de la agenda de TIMU")
async def test_disponibilidad_descuenta_lo_agendado(client: AsyncClient, headers, afiliada):
    params = {"fecha": str(DIA), "ciudad": "Cali", "tipo_codigo": "consulta_domiciliaria"}
    antes = (
        await client.get("/api/v1/agenda/disponibilidad", params=params, headers=headers)
    ).json()
    assert len(antes) == 5  # 08:00-12:00 en bloques de 45 minutos
    assert all(c["disponibles"] == 1 for c in antes)

    await _agendar(client, headers, afiliada, inicio=_hora(8, 45))
    despues = (
        await client.get("/api/v1/agenda/disponibilidad", params=params, headers=headers)
    ).json()
    assert [c["disponibles"] for c in despues] == [1, 0, 1, 1, 1]


@pytest.mark.obligacion("6.5-12")
async def test_rechaza_cupo_tomado(client: AsyncClient, db, headers, afiliada):
    assert (await _agendar(client, headers, afiliada)).status_code == 201
    otra, _ = await fabricas.afiliada(db, hoy(), telefono="+573109998877")
    otra = ids(otra)
    await db.commit()
    # 09:30 se cruza con la atencion de 09:00 a 09:45.
    resp = await _agendar(client, headers, otra, inicio=_hora(9, 30))
    assert resp.status_code == 422
    assert "cupo" in resp.json()["detail"]


@pytest.mark.obligacion("6.5-12")
async def test_fuera_de_franja_y_dia_bloqueado(client: AsyncClient, headers, afiliada):
    fuera = await _agendar(client, headers, afiliada, inicio=_hora(11, 30))
    assert "No hay agenda" in fuera.json()["detail"]
    await client.post(
        "/api/v1/agenda/bloqueos", json={"fecha": str(DIA), "motivo": "Festivo"}, headers=headers
    )
    bloqueado = await _agendar(client, headers, afiliada)
    assert "Festivo" in bloqueado.json()["detail"]


@pytest.mark.obligacion("6.5-12")
async def test_no_agenda_en_el_pasado(client: AsyncClient, headers, afiliada):
    resp = await _agendar(client, headers, afiliada, inicio=_hora(9, dia=hoy() - timedelta(days=1)))
    assert resp.status_code == 422


# --- 6.5 --------------------------------------------------------------------------------


async def test_elegibilidad_explica_los_motivos(client: AsyncClient, db, headers, agenda):
    sin_plan = await db.run_sync(fabricas.familia)
    congelada, contrato = await fabricas.afiliada(db, hoy(), telefono="+573109998877")
    contrato.estado = "congelada"
    congelada = ids(congelada)
    await db.commit()

    resp = await client.get(
        "/api/v1/servicios/elegibilidad",
        params={"familia_id": str(sin_plan.id), "tipo_codigo": "consulta_domiciliaria"},
        headers=headers,
    )
    assert resp.json() == {
        "elegible": False,
        "motivos": ["La familia no tiene un plan vigente"],
        "desde": None,
        "aviso": "No está cubierto: La familia no tiene un plan vigente.",
        "avisos": [],
        "en_su_lugar": None,
    }

    agendar = await _agendar(client, headers, congelada)
    assert agendar.status_code == 422
    assert "congelada por mora" in agendar.json()["detail"]


@pytest.mark.obligacion("6.2-06")
async def test_en_la_espera_para_reactivar_se_agenda_despues_de_que_vuelve(
    client: AsyncClient, db, headers, agenda
):
    """Respuesta 48 de TIMU: la cobertura vuelve 24 horas habiles despues de pagar, y lo que cae
    dentro de la espera se reprograma. Se puede agendar para despues, no antes."""
    familia, contrato = await fabricas.afiliada(db, hoy(), telefono="+573109998855")
    vuelve = datetime.combine(DIA, time(10), ZONA_NEGOCIO)
    db.add(
        PeriodoSinCobertura(
            contrato_id=contrato.id,
            familia_id=familia.id,
            desde=ahora() - timedelta(days=3),
            hasta=vuelve,
        )
    )
    en_espera = ids(familia)
    await db.commit()

    antes = await _agendar(client, headers, en_espera, inicio=_hora(9, 30))
    assert antes.status_code == 422
    assert "La cobertura vuelve el" in antes.json()["detail"]
    assert "a las 10:00 a. m." in antes.json()["detail"]
    params = {"familia_id": str(en_espera.id), "tipo_codigo": "consulta_domiciliaria"}
    consulta = await client.get("/api/v1/servicios/elegibilidad", params=params, headers=headers)
    assert consulta.json()["elegible"] is False
    params["para"] = _hora(10, 15)
    consulta = await client.get("/api/v1/servicios/elegibilidad", params=params, headers=headers)
    assert consulta.json()["elegible"] is True and consulta.json()["motivos"] == []
    despues = await _agendar(client, headers, en_espera, inicio=_hora(10, 15))
    assert despues.status_code == 201, despues.text


@pytest.mark.obligacion("6.23-02")
async def test_en_los_dias_de_gracia_se_agenda(client: AsyncClient, db, headers, agenda):
    """Respuesta 47 de TIMU (2026-12-02): del dia 1 al 5 despues del corte la familia esta en
    mora y conserva el acceso a todos los servicios del plan."""
    familia, contrato = await fabricas.afiliada(db, hoy(), telefono="+573109998866")
    contrato.estado = "en_mora"
    en_mora = ids(familia)
    await db.commit()
    agendar = await _agendar(client, headers, en_mora)
    assert agendar.status_code == 201, agendar.text


async def test_cupo_del_beneficio(client: AsyncClient, db, headers, agenda):
    p = await db.run_sync(
        fabricas.plan,
        "con_cupo",
        beneficios=[{"beneficio_codigo": "consulta_medica", "cupo": 1}],
    )
    familia, _ = await fabricas.afiliada(db, hoy(), p)
    familia = ids(familia)
    await db.commit()
    assert (await _agendar(client, headers, familia)).status_code == 201
    segunda = await _agendar(client, headers, familia, inicio=_hora(10, 30))
    assert "ya gastó el cupo" in segunda.json()["detail"]
    no_incluido = await _agendar(client, headers, familia, tipo="vacunacion", inicio=_hora(11))
    assert "no incluye" in no_incluido.json()["detail"]


# --- 6.5 Estados, autorizacion y pasos ---------------------------------------------


@pytest.mark.obligacion("6.5-08", "6.8-07", "6.10-06")
async def test_ciclo_de_vacunacion(client: AsyncClient, db, headers, equipo, afiliada, tareas):
    # La validacion del profesional (6.5-08): un tipo que la pide (vacunacion, desde la unidad 7,
    # solo pide la de la familia).
    await _tipo(db, "vacunacion", profesional=True, familia=False)
    creado = await _agendar(client, headers, afiliada, tipo="vacunacion")
    servicio = creado.json()
    await del_medico(db, servicio["id"], equipo[Rol.MEDICO])
    assert servicio["estado"] == "pendiente_autorizacion"
    # La regla servicio_requiere_autorizacion dejo tarea para el equipo medico.
    tarea = await db.scalar(select(Tarea).where(Tarea.servicio_id == UUID(servicio["id"])))
    assert (tarea.area, tarea.prioridad) == ("medico", "alta")

    url = f"/api/v1/servicios/{servicio['id']}"
    sin_autorizar = await client.post(
        f"{url}/estado", json={"estado": "en_atencion"}, headers=headers
    )
    assert sin_autorizar.status_code == 422

    autorizado = await client.post(f"{url}/autorizar", headers=headers)
    assert autorizado.json()["estado"] == "agendado"
    await client.post(f"{url}/estado", json={"estado": "en_atencion"}, headers=headers)

    incompleto = await client.post(f"{url}/estado", json={"estado": "completado"}, headers=headers)
    assert "Aplicación" in incompleto.json()["detail"]

    paso = await client.put(
        f"{url}/pasos/aplicacion", json={"datos": {"producto": "Nobivac"}}, headers=headers
    )
    assert "lote" in paso.json()["detail"]
    await client.put(
        f"{url}/pasos/aplicacion",
        json={"datos": {"producto": "Nobivac", "lote": "A12"}},
        headers=headers,
    )

    completado = await client.post(f"{url}/estado", json={"estado": "completado"}, headers=headers)
    assert completado.json()["estado"] == "completado"
    assert await tareas.de("encuestas.enviar_encuesta") == [(servicio["id"],)]


async def test_un_paso_se_corrige_en_atencion_y_queda_fijo_al_completar(
    client: AsyncClient, db, headers, afiliada
):
    # Antes la matriz de RLS no daba UPDATE sobre servicio_pasos: corregir un paso daba 500.
    servicio = (
        await _agendar(client, headers, afiliada, tipo="vacunacion", autorizacion="whatsapp")
    ).json()
    url = f"/api/v1/servicios/{servicio['id']}"
    vet = await crear_usuario(db, "vet@timu.co", Rol.MEDICO)
    await del_medico(db, servicio["id"], vet)
    medico = await login(client, "vet@timu.co")
    await client.post(f"{url}/estado", json={"estado": "en_atencion"}, headers=medico)

    lote = {"producto": "Nobivac", "lote": "A12"}
    primero = await client.put(f"{url}/pasos/aplicacion", json={"datos": lote}, headers=medico)
    assert primero.status_code == 200
    corregido = await client.put(
        f"{url}/pasos/aplicacion", json={"datos": {**lote, "lote": "A21"}}, headers=medico
    )
    assert corregido.status_code == 200, corregido.text
    assert corregido.json()["datos"]["lote"] == "A21"
    # La bitacora guarda la version anterior.
    paso = await db.scalar(
        select(ServicioPaso).where(ServicioPaso.servicio_id == UUID(servicio["id"]))
    )
    edicion = await db.scalar(
        select(RegistroAuditoria).where(
            RegistroAuditoria.entidad_id == str(paso.id),
            RegistroAuditoria.accion == Accion.EDITAR,
        )
    )
    assert edicion is not None

    await client.post(f"{url}/estado", json={"estado": "completado"}, headers=medico)
    despues = await client.put(f"{url}/pasos/aplicacion", json={"datos": lote}, headers=medico)
    assert despues.status_code == 422
    assert "durante la atencion" in despues.json()["detail"]


@pytest.mark.obligacion("12-07")
async def test_el_auxiliar_atiende_su_vacunacion_y_no_una_consulta(
    client: AsyncClient, db, headers, afiliada
):
    """Unidad 59 (respuesta 50): el auxiliar sale a la ruta y completa la aplicacion de lo que
    tiene asignado; una consulta es del medico, aunque por error quedara a su nombre, y
    autorizar un servicio (la validacion profesional) tampoco es suyo."""
    vacuna = (
        await _agendar(client, headers, afiliada, tipo="vacunacion", autorizacion="whatsapp")
    ).json()
    url = f"/api/v1/servicios/{vacuna['id']}"
    consulta = (await _agendar(client, headers, afiliada)).json()
    # La agenda de la prueba tiene un cupo por modalidad: el ajeno se inserta ya agendado.
    inicio = datetime.combine(DIA, time(11), ZONA_NEGOCIO)
    ajeno = Servicio(
        familia_id=afiliada.id,
        mascota_id=afiliada.mascota_id,
        tipo_codigo="vacunacion",
        tipo="preventivo",
        estado="agendado",
        ciudad="Cali",
        programado_para=inicio,
        termina_en=inicio + timedelta(minutes=20),
    )
    db.add(ajeno)
    await db.commit()
    ajeno_id = str(ajeno.id)
    auxiliar = await crear_usuario(db, "auxiliar@timu.co", Rol.AUXILIAR)
    await del_medico(db, vacuna["id"], auxiliar)
    await del_medico(db, consulta["id"], auxiliar)
    campo = await login(client, "auxiliar@timu.co")

    suyos = (await client.get("/api/v1/servicios", headers=campo)).json()["items"]
    assert {s["id"] for s in suyos} == {vacuna["id"], consulta["id"]}
    assert (await client.get(f"/api/v1/servicios/{ajeno_id}", headers=campo)).status_code == 404

    await client.post(f"{url}/estado", json={"estado": "en_atencion"}, headers=campo)
    aplicado = await client.put(
        f"{url}/pasos/aplicacion",
        json={"datos": {"producto": "Nobivac", "lote": "A12"}},
        headers=campo,
    )
    assert aplicado.status_code == 200, aplicado.text
    completado = await client.post(f"{url}/estado", json={"estado": "completado"}, headers=campo)
    assert completado.json()["estado"] == "completado"

    otra = f"/api/v1/servicios/{consulta['id']}"
    atender = await client.post(f"{otra}/estado", json={"estado": "en_atencion"}, headers=campo)
    assert atender.status_code == 403
    valorar = await client.put(
        f"{otra}/pasos/valoracion", json={"datos": {"hallazgos": "x"}}, headers=campo
    )
    assert valorar.status_code == 403
    assert (await client.post(f"{otra}/autorizar", headers=campo)).status_code == 403


async def test_transicion_invalida(client: AsyncClient, headers, afiliada):
    servicio = (await _agendar(client, headers, afiliada)).json()
    resp = await client.post(
        f"/api/v1/servicios/{servicio['id']}/estado", json={"estado": "completado"}, headers=headers
    )
    assert resp.status_code == 422
    assert "No se puede pasar de programado a realizado" in resp.json()["detail"]


@pytest.mark.obligacion("6.10-08")
async def test_cancelar_exige_motivo_y_libera_cupo(client: AsyncClient, headers, afiliada):
    servicio = (await _agendar(client, headers, afiliada)).json()
    url = f"/api/v1/servicios/{servicio['id']}/estado"
    assert (
        await client.post(url, json={"estado": "cancelado"}, headers=headers)
    ).status_code == 422
    await client.post(url, json={"estado": "cancelado", "motivo": "Viaje"}, headers=headers)
    assert (await _agendar(client, headers, afiliada)).status_code == 201


async def _confirmar(db, servicio_id: str) -> None:
    servicio = await db.get(Servicio, UUID(servicio_id))
    await db.run_sync(
        lambda s: servicios.confirmar(s, servicio, medio=MedioAutorizacion.WHATSAPP, por_id=None)
    )
    await db.commit()


@pytest.mark.unit
@pytest.mark.obligacion("6.10-05", parte="lo confirmado cuenta como lo programado")
def test_todo_grupo_de_estados_con_lo_programado_lleva_lo_confirmado():
    """Unidad 9a: la confirmacion no cambia lo que la cita ocupa, gasta ni sigue. Al abrir la 9,
    tres de estos grupos la olvidaban y nada avisaba, porque nada pasaba aun a `confirmado`."""
    grupos = {
        nombre: set(valor)
        for nombre, valor in (vars(servicios) | vars(cobertura)).items()
        if isinstance(valor, tuple | set | frozenset)
        and EstadoServicio.AGENDADO in valor
        and all(isinstance(e, EstadoServicio) for e in valor)
    }
    assert {"OCUPAN_CUPO", "GASTAN_BENEFICIO", "PENDIENTES", "SIN_EMPEZAR"} <= set(grupos)
    sin_confirmado = [
        n for n, estados in grupos.items() if EstadoServicio.CONFIRMADO not in estados
    ]
    assert sin_confirmado == []


@pytest.mark.obligacion("6.5-01")
@pytest.mark.obligacion("6.10-05", parte="lo confirmado cuenta como lo programado")
async def test_lo_confirmado_ocupa_su_franja(client: AsyncClient, db, headers, afiliada):
    """Visto el 2026-12-14 (unidad 8a): confirmarla la liberaba, y otra familia la tomaba."""
    servicio = (await _agendar(client, headers, afiliada)).json()
    otra = ids((await fabricas.afiliada(db, hoy(), telefono="+573109998877"))[0])
    await _confirmar(db, servicio["id"])
    resp = await _agendar(client, headers, otra)
    assert resp.status_code == 422, resp.text
    assert "cupo" in resp.json()["detail"]


@pytest.mark.obligacion("6.23-06", parte="al retirar un peludo")
@pytest.mark.obligacion("6.10-05", parte="lo confirmado cuenta como lo programado")
@pytest.mark.parametrize("como", ["retiro", "cancelacion"])
async def test_lo_confirmado_no_sobrevive_al_peludo_ni_al_contrato(
    client: AsyncClient, db, headers, agenda, como
):
    _, peludo = await _dos_peludos(db)
    servicio = (await _agendar(client, headers, peludo)).json()
    await _confirmar(db, servicio["id"])
    if como == "retiro":
        await _retirar(client, headers, peludo)
    else:
        contrato = await db.run_sync(contratos.contrato_vigente, peludo.id)
        await db.run_sync(cartera.cancelar, contrato, "Se muda")
    await db.commit()
    visita = await db.get(Servicio, UUID(servicio["id"]))
    assert visita.estado == "cancelado"


# Unidad 8b-2 (decidido con el usuario el 2026-12-15): el motivo de un cambio de estado pide de
# 3 a 255 caracteres sin contar los espacios de los extremos, lo mismo que dice la pista del panel.
# Antes, cancelar aceptaba «ok» y uno de 256 llegaba a la columna y daba 500.
_MOTIVOS_INVALIDOS = ["  ab  ", "x" * 256]


def _motivo_rechazado(resp) -> bool:
    """El 422 es del motivo (la validacion del cuerpo), no de una regla del estado."""
    errores = resp.json().get("errores") or []
    return resp.status_code == 422 and [e["campo"] for e in errores] == ["body.motivo"]


@pytest.mark.obligacion("6.10-08")
async def test_el_motivo_de_cancelar_pide_de_3_a_255_caracteres(
    client: AsyncClient, headers, afiliada
):
    servicio = (await _agendar(client, headers, afiliada)).json()
    url = f"/api/v1/servicios/{servicio['id']}/estado"
    for motivo in _MOTIVOS_INVALIDOS:
        resp = await client.post(
            url, json={"estado": "cancelado", "motivo": motivo}, headers=headers
        )
        assert _motivo_rechazado(resp), (motivo, resp.json())
    resp = await client.post(
        url, json={"estado": "cancelado", "motivo": " Viaje "}, headers=headers
    )
    assert resp.json()["motivo_estado"] == "Viaje"


@pytest.mark.obligacion("6.10-07")
async def test_el_motivo_de_reprogramar_pide_de_3_a_255_caracteres(
    client: AsyncClient, headers, afiliada
):
    servicio = (await _agendar(client, headers, afiliada)).json()
    url = f"/api/v1/servicios/{servicio['id']}/reprogramar"
    for motivo in _MOTIVOS_INVALIDOS:
        resp = await client.post(url, json={"inicio": _hora(10), "motivo": motivo}, headers=headers)
        assert _motivo_rechazado(resp), (motivo, resp.json())


@pytest.mark.obligacion("6.10-09", parte="el motivo del no pide de 3 a 255 caracteres")
@pytest.mark.parametrize(
    ("ruta", "cuerpo"),
    [
        ("rechazar", {}),
        ("no-autorizar", {}),
        ("autorizacion-familia", {"aprobado": False, "medio": "whatsapp"}),
    ],
)
async def test_el_motivo_de_un_no_pide_de_3_a_255_caracteres(
    client: AsyncClient, headers, afiliada, ruta, cuerpo
):
    servicio = (await _agendar(client, headers, afiliada)).json()
    url = f"/api/v1/servicios/{servicio['id']}/{ruta}"
    for motivo in _MOTIVOS_INVALIDOS:
        resp = await client.post(url, json={**cuerpo, "motivo": motivo}, headers=headers)
        assert _motivo_rechazado(resp), (ruta, motivo, resp.json())


@pytest.mark.obligacion("6.5-12", "6.10-07", "7-08")
async def test_reprogramar_dispara_tarea_de_operaciones(client: AsyncClient, db, headers, afiliada):
    servicio = (await _agendar(client, headers, afiliada)).json()
    resp = await client.post(
        f"/api/v1/servicios/{servicio['id']}/reprogramar",
        json={"inicio": _hora(10, 30), "motivo": "La familia no estara"},
        headers=headers,
    )
    assert resp.json()["estado"] == "agendado"
    assert resp.json()["programado_para"].startswith(f"{DIA}T15:30")  # 10:30 Colombia en UTC
    tarea = await db.scalar(select(Tarea).where(Tarea.origen == "servicio_reprogramado"))
    assert tarea.area == "operaciones"


# --- 6.6 Pendientes ---------------------------------------------------------------------


@pytest.mark.obligacion("6.6-06")
async def test_pendiente_no_avanza_sin_autorizacion(
    client: AsyncClient, db, headers, equipo, afiliada
):
    servicio = (await _agendar(client, headers, afiliada)).json()
    await del_medico(db, servicio["id"], equipo[Rol.MEDICO])
    pendiente = (
        await client.post(
            f"/api/v1/servicios/{servicio['id']}/pendientes",
            json={"descripcion": "Radiografia de cadera"},
            headers=headers,
        )
    ).json()
    url = f"/api/v1/pendientes/{pendiente['id']}"
    bloqueado = await client.post(f"{url}/avance", json={"estado": "en_gestion"}, headers=headers)
    assert "sin autorizacion" in bloqueado.json()["detail"]

    autorizado = await client.post(
        f"{url}/autorizacion", json={"medio": "whatsapp"}, headers=headers
    )
    assert autorizado.json()["estado"] == "autorizado"
    assert autorizado.json()["medio_autorizacion"] == "whatsapp"
    await client.post(f"{url}/avance", json={"estado": "en_gestion"}, headers=headers)
    sin_resolucion = await client.post(
        f"{url}/avance", json={"estado": "resuelto"}, headers=headers
    )
    assert sin_resolucion.status_code == 422
    resuelto = await client.post(
        f"{url}/avance", json={"estado": "resuelto", "resolucion": "Sin hallazgos"}, headers=headers
    )
    assert resuelto.json()["estado"] == "resuelto"


@pytest.mark.obligacion("6.6-09", parte="el grafo no deja programar sin autorizar")
@pytest.mark.obligacion("6.10-03", parte="Autorizado es un estado del servicio")
async def test_lo_que_espera_autorizacion_no_se_programa_sin_ella(
    client: AsyncClient, db, headers, equipo, afiliada
):
    """Reproducido el 2026-11-25: «Confirmar agenda» pasaba a `agendado` un servicio que esperaba
    su autorizacion, y el planificador lo metia en la ruta. Ahora la API lo rechaza, y
    autorizar lo lleva por `autorizado` hasta la agenda (problema de diseno 9, unidad 6a)."""
    await _tipo(db, "vacunacion", profesional=True, familia=False)
    servicio = (await _agendar(client, headers, afiliada, tipo="vacunacion")).json()
    assert servicio["estado"] == "pendiente_autorizacion"
    await del_medico(db, servicio["id"], equipo[Rol.MEDICO])
    url = f"/api/v1/servicios/{servicio['id']}"
    atajo = await client.post(f"{url}/estado", json={"estado": "agendado"}, headers=headers)
    assert atajo.status_code == 422, atajo.text
    # Autorizar, no autorizar y confirmar se registran con su accion, que guarda quien y cuando:
    # el cambio de estado suelto no los hace.
    for propio in ("autorizado", "no_autorizado", "confirmado"):
        suelto = await client.post(f"{url}/estado", json={"estado": propio}, headers=headers)
        assert suelto.status_code == 422, (propio, suelto.text)
    autorizado = await client.post(f"{url}/autorizar", headers=headers)
    assert autorizado.json()["estado"] == "agendado"
    eventos = [
        e.nombre
        for e in await db.scalars(select(EventoSaliente).order_by(EventoSaliente.id))
        if e.datos.get("servicio_id") == servicio["id"]
    ]
    assert eventos[-2:] == ["servicio.autorizado", "servicio.agendado"]


@pytest.mark.obligacion("6.6-06")
async def test_pendiente_rechazado_no_se_agenda(client: AsyncClient, db, headers, equipo, afiliada):
    servicio = (await _agendar(client, headers, afiliada)).json()
    await del_medico(db, servicio["id"], equipo[Rol.MEDICO])
    pendiente = (
        await client.post(
            f"/api/v1/servicios/{servicio['id']}/pendientes",
            json={"descripcion": "Control"},
            headers=headers,
        )
    ).json()
    negado = await client.post(
        f"/api/v1/pendientes/{pendiente['id']}/autorizacion",
        json={"medio": "llamada", "aprobado": False},
        headers=headers,
    )
    # El mismo «No autorizado» que el servicio (problema de diseno 2, unidad 6a).
    assert negado.json()["estado"] == "no_autorizado"
    resp = await client.post(
        "/api/v1/servicios",
        json={
            "familia_id": str(afiliada.id),
            "tipo_codigo": "consulta_domiciliaria",
            "inicio": _hora(10, 30),
            "pendiente_id": pendiente["id"],
        },
        headers=headers,
    )
    assert resp.status_code == 422


@pytest.mark.obligacion("12-09")
@pytest.mark.parametrize("principal", [Rol.MEDICO, Rol.ADMINISTRACION])
async def test_quien_sale_a_campo_y_lleva_administracion_ve_la_agenda_y_atiende_lo_suyo(
    client: AsyncClient, db, headers, afiliada, principal
):
    """Con Administracion, la persona ve la agenda entera; lo que solo hace quien sale a campo
    (completar un paso) lo sigue haciendo solo en lo suyo. Y el auxiliar no hace consultas
    aunque lleve Administracion, sea cual sea su perfil principal."""
    consulta = (await _agendar(client, headers, afiliada)).json()
    inicio = datetime.combine(DIA, time(11), ZONA_NEGOCIO)
    ajeno = Servicio(
        familia_id=afiliada.id,
        mascota_id=afiliada.mascota_id,
        tipo_codigo="vacunacion",
        tipo="preventivo",
        estado="agendado",
        ciudad="Cali",
        programado_para=inicio,
        termina_en=inicio + timedelta(minutes=20),
    )
    db.add(ajeno)
    await db.commit()
    ajeno_id = str(ajeno.id)
    medico = await crear_usuario(
        db,
        "medico-adm@timu.co",
        principal,
        perfiles=sorted({principal, Rol.MEDICO, Rol.ADMINISTRACION}, key=str),
    )
    await del_medico(db, consulta["id"], medico)
    sesion = await login(client, "medico-adm@timu.co")
    vistos = (await client.get("/api/v1/servicios", headers=sesion)).json()["items"]
    assert {consulta["id"], ajeno_id} <= {s["id"] for s in vistos}
    assert (await client.get(f"/api/v1/servicios/{ajeno_id}", headers=sesion)).status_code == 200
    aplicar = await client.put(
        f"/api/v1/servicios/{ajeno_id}/pasos/aplicacion",
        json={"datos": {"producto": "Nobivac", "lote": "A12"}},
        headers=sesion,
    )
    assert aplicar.status_code == 404

    auxiliar_principal = Rol.AUXILIAR if principal == Rol.MEDICO else Rol.ADMINISTRACION
    auxiliar = await crear_usuario(
        db,
        "aux-adm@timu.co",
        auxiliar_principal,
        perfiles=sorted({auxiliar_principal, Rol.AUXILIAR, Rol.ADMINISTRACION}, key=str),
    )
    await del_medico(db, consulta["id"], auxiliar)
    campo = await login(client, "aux-adm@timu.co")
    valorar = await client.put(
        f"/api/v1/servicios/{consulta['id']}/pasos/valoracion",
        json={"datos": {"hallazgos": "x"}},
        headers=campo,
    )
    assert valorar.status_code == 403


@pytest.mark.obligacion("12-09", "2-05", "P-09")
async def test_quien_lleva_comercial_y_administracion_trabaja_las_tareas_de_las_dos_areas(
    client: AsyncClient, db
):
    comercial = Tarea(titulo="Cotizar plan", area="comercial")
    cartera = Tarea(titulo="Cobrar la cuota", area="cartera")
    db.add_all([comercial, cartera, Tarea(titulo="Llamar", area="servicio_cliente")])
    await db.commit()
    cartera_id = cartera.id
    laura = await crear_usuario(
        db, "laura@timu.co", Rol.COMERCIAL, perfiles=[Rol.COMERCIAL, Rol.ADMINISTRACION]
    )
    laura_id = laura.id
    sesion = await login(client, "laura@timu.co")
    vistas = (await client.get("/api/v1/tareas", headers=sesion)).json()["items"]
    assert {t["titulo"] for t in vistas} == {"Cotizar plan", "Cobrar la cuota"}
    iniciada = await client.post(f"/api/v1/tareas/{cartera_id}/iniciar", headers=sesion)
    assert iniciada.status_code == 200, iniciada.text
    asignada = await client.patch(
        f"/api/v1/tareas/{cartera_id}/asignacion",
        json={"usuario_id": str(laura_id)},
        headers=sesion,
    )
    assert asignada.status_code == 200, asignada.text


# --- 6.4 Bandeja de tareas --------------------------------------------------------------


async def test_cada_perfil_ve_y_trabaja_las_tareas_de_su_area(client: AsyncClient, db, headers):
    """Seccion 12: comercial ve las comerciales; atencion al afiliado, las de servicio al cliente;
    Administracion, las de cartera (unidad 59); una tarea de otra area no existe para el, ni para
    trabajarla."""
    comercial = Tarea(titulo="Cotizar plan", area="comercial")
    cartera = Tarea(titulo="Cobrar la cuota", area="cartera")
    db.add_all([comercial, cartera, Tarea(titulo="Llamar", area="servicio_cliente")])
    await db.commit()
    await crear_usuario(db, "ventas@timu.co", Rol.COMERCIAL)
    ventas = await login(client, "ventas@timu.co")
    vistas = (await client.get("/api/v1/tareas", headers=ventas)).json()["items"]
    assert [t["titulo"] for t in vistas] == ["Cotizar plan"]
    ajena = await client.post(f"/api/v1/tareas/{cartera.id}/iniciar", headers=ventas)
    assert ajena.status_code == 404
    atencion = (await client.get("/api/v1/tareas", headers=headers)).json()["items"]
    assert {t["titulo"] for t in atencion} == {"Llamar"}
    await crear_usuario(db, "cobros@timu.co", Rol.ADMINISTRACION)
    cobros = await login(client, "cobros@timu.co")
    administracion = (await client.get("/api/v1/tareas", headers=cobros)).json()["items"]
    assert {t["titulo"] for t in administracion} == {"Cobrar la cuota"}


async def test_iniciar_una_tarea_no_la_saca_de_las_pendientes(client: AsyncClient, db, headers):
    """Las pendientes son abiertas y en progreso: al iniciar una sigue a la vista hasta cerrarla.
    Y el recuento puede dejar fuera las que ya dice otra bandeja (las de una conversacion)."""
    hecha = Tarea(
        titulo="Hecha",
        area="servicio_cliente",
        estado="cerrada",
        cerrada_en=ahora(),
        resolucion="Resuelta",
    )
    abierta = Tarea(titulo="Llamar", area="servicio_cliente")
    conversacion = Tarea(
        titulo="WhatsApp: pasar a asesor", area="servicio_cliente", origen="conversacion"
    )
    db.add_all([hecha, abierta, conversacion])
    await db.commit()
    await client.post(f"/api/v1/tareas/{abierta.id}/iniciar", headers=headers)

    def titulos(resp):
        return {t["titulo"] for t in resp.json()["items"]}

    pendientes = await client.get("/api/v1/tareas", params={"estado": "pendiente"}, headers=headers)
    assert titulos(pendientes) == {"Llamar", "WhatsApp: pasar a asesor"}
    sin_conversaciones = await client.get(
        "/api/v1/tareas",
        params={"estado": "pendiente", "excluir_origen": "conversacion"},
        headers=headers,
    )
    assert titulos(sin_conversaciones) == {"Llamar"}


async def test_la_bandeja_filtra_por_varias_areas(client: AsyncClient, db):
    """El Inicio de una persona con varios perfiles muestra en cada pestana las tareas de ese
    perfil (12-09): las de Administracion son de dos areas, operaciones y cartera."""
    db.add_all(
        [
            Tarea(titulo="Cotizar plan", area="comercial"),
            Tarea(titulo="Cobrar la cuota", area="cartera"),
            Tarea(titulo="Reprogramar", area="operaciones"),
        ]
    )
    await db.commit()
    await crear_usuario(
        db, "laura@timu.co", Rol.COMERCIAL, perfiles=[Rol.COMERCIAL, Rol.ADMINISTRACION]
    )
    sesion = await login(client, "laura@timu.co")

    async def titulos(*areas: str) -> set[str]:
        resp = await client.get("/api/v1/tareas", params={"area": list(areas)}, headers=sesion)
        assert resp.status_code == 200, resp.text
        return {t["titulo"] for t in resp.json()["items"]}

    assert await titulos("operaciones", "cartera") == {"Cobrar la cuota", "Reprogramar"}
    assert await titulos("comercial") == {"Cotizar plan"}


@pytest.mark.obligacion("2-05")
async def test_una_tarea_solo_se_asigna_a_quien_ve_su_area(
    client: AsyncClient, db, equipo, headers
):
    """Seccion 12: asignarla a otro perfil la perderia (no la veria ni en «Mis tareas")."""
    ids = {rol: usuario.id for rol, usuario in equipo.items()}
    tarea = Tarea(titulo="Llamar", area="servicio_cliente")
    db.add(tarea)
    await db.commit()
    tarea_id = tarea.id
    for rol in (Rol.MEDICO, Rol.GERENCIA, Rol.COMERCIAL):
        resp = await client.patch(
            f"/api/v1/tareas/{tarea_id}/asignacion",
            json={"usuario_id": str(ids[rol])},
            headers=headers,
        )
        assert resp.status_code == 422, rol
        assert "no ve las tareas de Servicio al cliente" in resp.json()["detail"]
    ok = await client.patch(
        f"/api/v1/tareas/{tarea_id}/asignacion",
        json={"usuario_id": str(ids[Rol.ATENCION_CLIENTE])},
        headers=headers,
    )
    assert ok.status_code == 200, ok.text


async def test_quien_pide_una_tarea_a_otra_area_la_sigue_y_el_area_la_trabaja(
    client: AsyncClient, db, equipo
):
    """Comercial pide una tarea a Operaciones: le llega sin responsable (la toma alguien del
    area) y diciendo quien la pidio; Comercial la sigue en «Pedidas por mi», sin trabajarla."""
    comercial = await login(client, equipo[Rol.COMERCIAL].email)
    administracion = await login(client, equipo[Rol.ADMINISTRACION].email)
    creada = await client.post(
        "/api/v1/tareas",
        json={"titulo": "Revisar la direccion de Ana", "area": "operaciones"},
        headers=comercial,
    )
    assert creada.status_code == 201, creada.text
    tarea_id = creada.json()["id"]

    def titulos(resp):
        return [t["titulo"] for t in resp.json()["items"]]

    # Operaciones la ve, sin responsable, y sabe quien la pidio.
    bandeja = await client.get("/api/v1/tareas", headers=administracion)
    [fila] = [t for t in bandeja.json()["items"] if t["id"] == tarea_id]
    assert fila["asignada_a_id"] is None
    assert fila["creada_por"]["nombre"] == equipo[Rol.COMERCIAL].nombre
    assert fila["creada_por"]["rol"] == "comercial"
    # Comercial no la tiene en su bandeja (es de otra area), pero si en las que pidio.
    assert "Revisar la direccion de Ana" not in titulos(
        await client.get("/api/v1/tareas", headers=comercial)
    )
    pedidas = await client.get("/api/v1/tareas", params={"pedidas_por_mi": True}, headers=comercial)
    assert titulos(pedidas) == ["Revisar la direccion de Ana"]
    # Seguirla no es trabajarla: tomarla o cerrarla es del area.
    tomar = await client.post(f"/api/v1/tareas/{tarea_id}/iniciar", headers=comercial)
    assert tomar.status_code == 404


async def test_la_bandeja_dice_que_regla_creo_cada_tarea_automatica(
    client: AsyncClient, db, headers
):
    regla = await db.scalar(select(Regla).where(Regla.activa).limit(1))
    db.add(Tarea(titulo="Llamar por la renovacion", area="servicio_cliente", origen=regla.codigo))
    await db.commit()
    nombre = regla.nombre
    bandeja = await client.get("/api/v1/tareas", headers=headers)
    [fila] = [t for t in bandeja.json()["items"] if t["titulo"] == "Llamar por la renovacion"]
    assert fila["origen_nombre"] == nombre
    assert fila["creada_por"] is None


async def test_bandeja_asigna_prioriza_y_cierra(client: AsyncClient, equipo, headers):
    atencion = equipo[Rol.ATENCION_CLIENTE]
    for titulo, prioridad in (("Llamar", "baja"), ("Urgente", "alta"), ("Revisar", "media")):
        await client.post(
            "/api/v1/tareas",
            json={"titulo": titulo, "area": "servicio_cliente", "prioridad": prioridad},
            headers=headers,
        )
    bandeja = (await client.get("/api/v1/tareas", headers=headers)).json()
    assert [t["titulo"] for t in bandeja["items"]] == ["Urgente", "Revisar", "Llamar"]

    tarea_id = bandeja["items"][0]["id"]
    await client.patch(
        f"/api/v1/tareas/{tarea_id}/asignacion",
        json={"usuario_id": str(atencion.id)},
        headers=headers,
    )
    mias = (await client.get("/api/v1/tareas", params={"mias": True}, headers=headers)).json()
    assert [t["titulo"] for t in mias["items"]] == ["Urgente"]

    cerrada = await client.post(
        f"/api/v1/tareas/{tarea_id}/cerrar",
        json={"resolucion": "Resuelto por telefono"},
        headers=headers,
    )
    assert cerrada.json()["estado"] == "cerrada"
    otra_vez = await client.post(
        f"/api/v1/tareas/{tarea_id}/cerrar", json={"resolucion": "x" * 5}, headers=headers
    )
    assert otra_vez.status_code == 422


async def test_la_bandeja_dice_a_quien_afecta_cada_tarea(client: AsyncClient, db, headers):
    """R2-PAN-05: el titular de la familia y, si es de un servicio, su tipo y su mascota."""
    familia_id, luna_id, _ = await _familia_con_servicios(db)
    servicio_id = await db.scalar(
        select(Servicio.id).where(Servicio.mascota_id == luna_id).limit(1)
    )
    titular = (await db.get(Familia, familia_id)).titular_nombre
    luna = (await db.get(Mascota, luna_id)).nombre
    db.add(
        Tarea(
            titulo="Autorizar servicio",
            area="servicio_cliente",
            familia_id=familia_id,
            servicio_id=servicio_id,
        )
    )
    db.add(Tarea(titulo="Revisar la auditoria", area="servicio_cliente"))
    await db.commit()

    items = (await client.get("/api/v1/tareas", headers=headers)).json()["items"]
    de_servicio = next(t for t in items if t["titulo"] == "Autorizar servicio")
    assert de_servicio["familia"] == {"id": str(familia_id), "titular_nombre": titular}
    assert de_servicio["servicio"] == {
        "id": str(servicio_id),
        "tipo_codigo": "consulta_domiciliaria",
        "mascota_nombre": luna,
    }
    suelta = next(t for t in items if t["titulo"] == "Revisar la auditoria")
    assert suelta["familia"] is None and suelta["servicio"] is None


async def test_bandeja_desempata_por_vencimiento_con_las_sin_fecha_al_final(
    client: AsyncClient, headers
):
    """Mismo orden que sirve el indice ix_tareas_bandeja: prioridad y luego vencimiento."""
    for titulo, prioridad, dias in (
        ("Sin fecha", "alta", None),
        ("En una semana", "alta", 7),
        ("Manana", "alta", 1),
        ("Baja hoy", "baja", 0),
    ):
        await client.post(
            "/api/v1/tareas",
            json={
                "titulo": titulo,
                "area": "servicio_cliente",
                "prioridad": prioridad,
                "vence_en_dias": dias,
            },
            headers=headers,
        )
    bandeja = (await client.get("/api/v1/tareas", headers=headers)).json()
    assert [t["titulo"] for t in bandeja["items"]] == [
        "Manana",
        "En una semana",
        "Sin fecha",
        "Baja hoy",
    ]


# --- Agenda: franjas (6.5) y listados ---------------------------------------------------


async def test_administracion_crea_franjas_con_la_ciudad_del_catalogo(client: AsyncClient, db):
    await crear_usuario(db, "ops@timu.co", Rol.ADMINISTRACION)
    cabecera = await login(client, "ops@timu.co")
    franja = {
        "modalidad": "domiciliario",
        "dia_semana": 2,
        "hora_inicio": "08:00",
        "hora_fin": "12:00",
    }

    creada = await client.post(
        "/api/v1/agenda/franjas", json={**franja, "ciudad": " cali "}, headers=cabecera
    )
    assert creada.status_code == 201
    assert (creada.json()["ciudad"], creada.json()["capacidad"]) == ("Cali", 1)

    fuera = await client.post(
        "/api/v1/agenda/franjas", json={**franja, "ciudad": "Gotham"}, headers=cabecera
    )
    assert fuera.status_code == 422 and "catalogo" in fuera.json()["detail"]
    al_reves = await client.post(
        "/api/v1/agenda/franjas",
        json={**franja, "ciudad": "Cali", "hora_inicio": "12:00", "hora_fin": "08:00"},
        headers=cabecera,
    )
    assert al_reves.status_code == 422


async def test_la_agenda_la_lleva_administracion_y_la_consulta_atencion(
    client: AsyncClient, db, agenda
):
    """Seccion 12: atencion al cliente consulta las franjas para proponer opciones (6.5); solo
    Administracion las administra, y el medico no las ve."""
    await crear_usuario(db, "mostrador@timu.co", Rol.ATENCION_CLIENTE)
    atencion = await login(client, "mostrador@timu.co")
    assert len((await client.get("/api/v1/agenda/franjas", headers=atencion)).json()) == 2
    await crear_usuario(db, "vet@timu.co", Rol.MEDICO)
    cabecera = await login(client, "vet@timu.co")
    assert (await client.get("/api/v1/agenda/franjas", headers=cabecera)).status_code == 403
    nueva = await client.post(
        "/api/v1/agenda/franjas",
        json={
            "ciudad": "Cali",
            "modalidad": "virtual",
            "dia_semana": 0,
            "hora_inicio": "08:00",
            "hora_fin": "09:00",
        },
        headers=atencion,
    )
    assert nueva.status_code == 403


async def test_franjas_se_filtran_por_ciudad_y_se_ajustan(client: AsyncClient, headers, db, agenda):
    db.add(
        Franja(
            ciudad="Bogotá",
            modalidad="domiciliario",
            dia_semana=0,
            hora_inicio=time(8),
            hora_fin=time(9),
        )
    )
    await db.flush()
    todas = (await client.get("/api/v1/agenda/franjas", headers=headers)).json()
    cali = (
        await client.get("/api/v1/agenda/franjas", params={"ciudad": "Cali"}, headers=headers)
    ).json()
    assert len(todas) == 3 and {f["ciudad"] for f in cali} == {"Cali"}

    url = f"/api/v1/agenda/franjas/{cali[0]['id']}"
    ajustada = (await client.patch(url, params={"capacidad": 4}, headers=headers)).json()
    assert (ajustada["capacidad"], ajustada["activa"]) == (4, True)
    apagada = (await client.patch(url, params={"activa": False}, headers=headers)).json()
    assert (apagada["capacidad"], apagada["activa"]) == (4, False), "cambiar uno no toca el otro"

    from uuid import uuid4

    inexistente = await client.patch(
        f"/api/v1/agenda/franjas/{uuid4()}", params={"activa": True}, headers=headers
    )
    assert inexistente.status_code == 404


@pytest.mark.obligacion("6.5-01")
async def test_listado_de_servicios_combina_filtros(client: AsyncClient, db, headers, afiliada):
    servicio = (await _agendar(client, headers, afiliada)).json()
    otra, _ = await fabricas.afiliada(db, hoy())
    await db.commit()
    await _agendar(client, headers, ids(otra), inicio=_hora(10))

    def contar(**filtros):
        return client.get("/api/v1/servicios", params=filtros, headers=headers)

    assert (await contar()).json()["total"] == 2
    propios = (await contar(familia_id=str(afiliada.id))).json()
    assert [s["id"] for s in propios["items"]] == [servicio["id"]]
    assert (await contar(estado="agendado", ciudad="Cali")).json()["total"] == 2
    assert (await contar(estado="completado")).json()["total"] == 0
    # Varios a la vez: lo que viene es lo programado y lo confirmado (unidad 9a).
    await _confirmar(db, servicio["id"])
    assert (await contar(estado="agendado")).json()["total"] == 1
    assert (await contar(estado=["agendado", "confirmado"])).json()["total"] == 2
    assert (await contar(estado=["agendado", "otro"])).status_code == 422
    assert (await contar(ciudad="Bogotá")).json()["total"] == 0
    assert (await contar(desde=str(DIA), hasta=str(DIA))).json()["total"] == 2
    assert (await contar(desde=str(DIA + timedelta(days=1)))).json()["total"] == 0
    assert (await contar(hasta=str(DIA - timedelta(days=1)))).json()["total"] == 0
    recientes = (await contar(orden="-programado_para")).json()["items"]
    assert recientes[0]["programado_para"] > recientes[1]["programado_para"]


async def test_un_servicio_inexistente_da_404_tambien_en_sus_pasos(
    client: AsyncClient, headers, afiliada
):
    from uuid import uuid4

    servicio = (await _agendar(client, headers, afiliada)).json()
    assert (await client.get(f"/api/v1/servicios/{servicio['id']}", headers=headers)).json()[
        "id"
    ] == servicio["id"]
    assert (
        await client.get(f"/api/v1/servicios/{servicio['id']}/pasos", headers=headers)
    ).json() == []
    assert (await client.get(f"/api/v1/servicios/{uuid4()}", headers=headers)).status_code == 404
    assert (
        await client.get(f"/api/v1/servicios/{uuid4()}/pasos", headers=headers)
    ).status_code == 404


async def test_pendientes_se_filtran_por_estado_y_servicio(
    client: AsyncClient, db, headers, equipo, afiliada
):
    primero = (await _agendar(client, headers, afiliada)).json()
    segundo = (await _agendar(client, headers, afiliada, inicio=_hora(10))).json()
    for servicio, descripcion in ((primero, "Radiografia"), (segundo, "Ecografia")):
        await del_medico(db, servicio["id"], equipo[Rol.MEDICO])
        await client.post(
            f"/api/v1/servicios/{servicio['id']}/pendientes",
            json={"descripcion": descripcion},
            headers=headers,
        )

    def pendientes(**filtros):
        return client.get("/api/v1/pendientes", params=filtros, headers=headers)

    assert [p["descripcion"] for p in (await pendientes()).json()] == ["Radiografia", "Ecografia"]
    del_segundo = (await pendientes(servicio_id=segundo["id"])).json()
    assert [p["descripcion"] for p in del_segundo] == ["Ecografia"]
    assert len((await pendientes(estado="pendiente_autorizacion")).json()) == 2
    assert (await pendientes(estado="resuelto")).json() == []


# --- 6.23 Lo que sigue a la cancelacion del contrato (problema de diseno 1) -------------------


async def _se_va(db, familia_id: UUID, como: str) -> None:
    """Cancela su contrato, o la da de baja, que antes lo cancela."""
    if como == "baja":
        await db.run_sync(ciclo.dar_de_baja, await db.get(Familia, familia_id), "Se muda")
    else:
        contrato = await db.run_sync(contratos.contrato_vigente, familia_id)
        await db.run_sync(cartera.cancelar, contrato, "Se muda")


@pytest.mark.obligacion("6.23-07")
@pytest.mark.obligacion("6.23-06", parte="al cancelar y al dar de baja")
@pytest.mark.parametrize("como", ["cancelar", "baja"])
async def test_quien_se_va_no_deja_visitas_ni_tareas_por_hacer(
    client: AsyncClient, db, headers, equipo, afiliada, como
):
    """Reproducido el 2026-11-24: cancelado el contrato, sus visitas seguian agendadas y sus
    tareas abiertas. Lo que no ha empezado se cancela con su motivo; lo que esta en atencion no
    se toca y deja una tarea a Operaciones; las demas tareas se cierran solas."""
    agendado = (await _agendar(client, headers, afiliada)).json()
    por_autorizar = (await _agendar(client, headers, afiliada, tipo="vacunacion")).json()
    en_atencion = (await _agendar(client, headers, afiliada, inicio=_hora(10))).json()
    assert (agendado["estado"], por_autorizar["estado"]) == ("agendado", "pendiente_autorizacion")
    await del_medico(db, en_atencion["id"], equipo[Rol.MEDICO])
    atendiendo = await client.post(
        f"/api/v1/servicios/{en_atencion['id']}/estado",
        json={"estado": "en_atencion"},
        headers=headers,
    )
    assert atendiendo.status_code == 200, atendiendo.text

    await _se_va(db, afiliada.id, como)

    servicios = {
        str(s.id): s
        for s in await db.scalars(select(Servicio).where(Servicio.familia_id == afiliada.id))
    }
    for cancelado in (agendado, por_autorizar):
        servicio = servicios[cancelado["id"]]
        assert servicio.estado == "cancelado"
        assert servicio.motivo_estado.startswith("Se canceló el contrato")
        assert servicio.motivo_estado.endswith("Se muda")
    assert servicios[en_atencion["id"]].estado == "en_atencion"
    tareas = list(await db.scalars(select(Tarea).where(Tarea.familia_id == afiliada.id)))
    abiertas = [t for t in tareas if t.estado != "cerrada"]
    assert [(t.area, t.prioridad, str(t.servicio_id)) for t in abiertas] == [
        ("operaciones", "alta", en_atencion["id"])
    ]
    # La de autorizar la vacuna, que dejo su regla al agendarla, se cerro sola y dice por que.
    [autorizar] = [t for t in tareas if str(t.servicio_id) == por_autorizar["id"]]
    assert autorizar.estado == "cerrada" and "se canceló el contrato" in autorizar.resolucion


@pytest.mark.obligacion("6.23-07")
async def test_los_pendientes_de_quien_se_va_salen_del_listado(
    client: AsyncClient, db, headers, equipo, afiliada
):
    """Decidido con el usuario el 2026-12-01: como los preventivos, se filtran sin cambiar de
    estado. En la ficha de su servicio siguen: es su historia."""
    otra, _ = await fabricas.afiliada(db, hoy(), telefono="+573005556677")
    de_otra = ids(otra)
    await db.commit()
    origen = {}
    for familia, hora, descripcion in ((afiliada, 9, "Radiografia"), (de_otra, 11, "Ecografia")):
        servicio = (await _agendar(client, headers, familia, inicio=_hora(hora))).json()
        origen[descripcion] = servicio["id"]
        await del_medico(db, servicio["id"], equipo[Rol.MEDICO])
        creado = await client.post(
            f"/api/v1/servicios/{servicio['id']}/pendientes",
            json={"descripcion": descripcion},
            headers=headers,
        )
        assert creado.status_code == 201, creado.text

    await _se_va(db, afiliada.id, "cancelar")
    await db.commit()

    def pendientes(**filtros):
        return client.get("/api/v1/pendientes", params=filtros, headers=headers)

    assert [p["descripcion"] for p in (await pendientes()).json()] == ["Ecografia"]
    por_autorizar = (await pendientes(estado="pendiente_autorizacion")).json()
    assert [p["descripcion"] for p in por_autorizar] == ["Ecografia"]
    del_servicio = (await pendientes(servicio_id=origen["Radiografia"])).json()
    assert [(p["descripcion"], p["estado"]) for p in del_servicio] == [
        ("Radiografia", "pendiente_autorizacion")
    ]


async def _dos_peludos(db) -> tuple[Ids, Ids]:
    """Una familia afiliada con dos peludos: el que se queda y el que se retira."""
    familia, _ = await fabricas.afiliada(db, hoy(), mascotas=2, telefono="+573007778899")
    queda, retirado = (Ids(familia.id, m.id) for m in familia.mascotas)
    await db.commit()
    return queda, retirado


async def _retirar(client, headers, peludo: Ids) -> None:
    resp = await client.post(
        f"/api/v1/mascotas/{peludo.mascota_id}/baja", json={"motivo": "Fallecio"}, headers=headers
    )
    assert resp.status_code == 200, resp.text


@pytest.mark.obligacion("6.23-06", parte="al retirar un peludo")
async def test_el_peludo_retirado_no_deja_visitas_ni_tareas_por_hacer(
    client: AsyncClient, db, headers, equipo, agenda
):
    """Problema de diseno 1 (unidad 5): retirar un peludo hace lo que cancelar el contrato, solo
    con lo suyo. Lo que no ha empezado se cancela con su motivo y cierra sus tareas; lo que esta
    en atencion no se toca y deja una tarea a Operaciones; lo del otro peludo sigue igual."""
    queda, retirado = await _dos_peludos(db)
    agendado = (await _agendar(client, headers, retirado)).json()
    por_autorizar = (await _agendar(client, headers, retirado, tipo="vacunacion")).json()
    en_atencion = (await _agendar(client, headers, retirado, inicio=_hora(10))).json()
    del_otro = (await _agendar(client, headers, queda, tipo="vacunacion", inicio=_hora(11))).json()
    assert {s["estado"] for s in (agendado, en_atencion)} == {"agendado"}
    assert {s["estado"] for s in (por_autorizar, del_otro)} == {"pendiente_autorizacion"}
    await del_medico(db, en_atencion["id"], equipo[Rol.MEDICO])
    atendiendo = await client.post(
        f"/api/v1/servicios/{en_atencion['id']}/estado",
        json={"estado": "en_atencion"},
        headers=headers,
    )
    assert atendiendo.status_code == 200, atendiendo.text

    await _retirar(client, headers, retirado)
    await db.commit()

    servicios = {
        str(s.id): s
        for s in await db.scalars(select(Servicio).where(Servicio.familia_id == retirado.id))
    }
    for cancelado in (agendado, por_autorizar):
        servicio = servicios[cancelado["id"]]
        assert servicio.estado == "cancelado"
        assert servicio.motivo_estado == "Se retiró el peludo: Fallecio"
    assert servicios[en_atencion["id"]].estado == "en_atencion"
    assert servicios[del_otro["id"]].estado == "pendiente_autorizacion"
    tareas = list(await db.scalars(select(Tarea).where(Tarea.familia_id == retirado.id)))
    abiertas = {str(t.servicio_id): t for t in tareas if t.estado != "cerrada"}
    assert set(abiertas) == {en_atencion["id"], del_otro["id"]}
    en_curso = abiertas[en_atencion["id"]]
    assert (en_curso.area, en_curso.prioridad) == ("operaciones", "alta")
    # La de autorizar su vacuna se cerro sola y dice por que; la del otro peludo sigue abierta.
    [autorizar] = [t for t in tareas if str(t.servicio_id) == por_autorizar["id"]]
    assert autorizar.estado == "cerrada" and "se retiró el peludo" in autorizar.resolucion


@pytest.mark.obligacion("6.23-06", parte="al retirar un peludo")
async def test_los_pendientes_del_peludo_retirado_salen_del_listado(
    client: AsyncClient, db, headers, equipo, agenda
):
    """Como los de quien se va (decidido con el usuario el 2026-12-01): salen del listado sin
    cambiar de estado, y en la ficha de su servicio siguen."""
    queda, retirado = await _dos_peludos(db)
    origen = {}
    for peludo, hora, descripcion in ((retirado, 9, "Radiografia"), (queda, 11, "Ecografia")):
        servicio = (await _agendar(client, headers, peludo, inicio=_hora(hora))).json()
        origen[descripcion] = servicio["id"]
        await del_medico(db, servicio["id"], equipo[Rol.MEDICO])
        creado = await client.post(
            f"/api/v1/servicios/{servicio['id']}/pendientes",
            json={"descripcion": descripcion},
            headers=headers,
        )
        assert creado.status_code == 201, creado.text

    await _retirar(client, headers, retirado)
    await db.commit()

    def pendientes(**filtros):
        return client.get("/api/v1/pendientes", params=filtros, headers=headers)

    assert [p["descripcion"] for p in (await pendientes()).json()] == ["Ecografia"]
    del_servicio = (await pendientes(servicio_id=origen["Radiografia"])).json()
    assert [(p["descripcion"], p["estado"]) for p in del_servicio] == [
        ("Radiografia", "pendiente_autorizacion")
    ]


# --- Bandeja de tareas: filtros y ciclo ----------------------------------------------------------


async def test_la_bandeja_combina_area_estado_asignacion_vencimiento_y_familia(
    client: AsyncClient, db, equipo, afiliada
):
    # Administracion tiene dos areas (operaciones y cartera, unidad 59): con ella se filtra.
    administracion = equipo[Rol.ADMINISTRACION]
    headers = await login(client, administracion.email)

    async def crear(titulo: str, area: str = "operaciones", **extra) -> str:
        resp = await client.post(
            "/api/v1/tareas", json={"titulo": titulo, "area": area, **extra}, headers=headers
        )
        assert resp.status_code == 201, resp.text
        return resp.json()["id"]

    de_la_familia = await crear("Llamar a la familia", familia_id=str(afiliada.id))
    await crear("Cobrar la cuota", area="cartera", asignada_a_id=str(administracion.id))
    vencida = await crear("Revisar ruta", vence_en_dias=0)
    tarea = await db.get(Tarea, UUID(vencida))
    tarea.vence_el = hoy() - timedelta(days=2)
    await db.commit()

    async def titulos(**filtros) -> set[str]:
        resp = await client.get("/api/v1/tareas", params=filtros, headers=headers)
        return {t["titulo"] for t in resp.json()["items"]}

    assert await titulos(area="cartera") == {"Cobrar la cuota"}
    assert await titulos(sin_asignar=True) == {"Llamar a la familia", "Revisar ruta"}
    assert await titulos(mias=True) == {"Cobrar la cuota"}
    assert await titulos(vencidas=True) == {"Revisar ruta"}
    assert await titulos(familia_id=str(afiliada.id)) == {"Llamar a la familia"}

    iniciada = (
        await client.post(f"/api/v1/tareas/{de_la_familia}/iniciar", headers=headers)
    ).json()
    assert iniciada["estado"] == "en_progreso"
    assert (
        await client.post(f"/api/v1/tareas/{de_la_familia}/iniciar", headers=headers)
    ).status_code == 422
    assert await titulos(estado="en_progreso") == {"Llamar a la familia"}

    await client.post(
        f"/api/v1/tareas/{vencida}/cerrar", json={"resolucion": "Ruta revisada"}, headers=headers
    )
    assert await titulos(vencidas=True) == set(), "una tarea cerrada ya no esta vencida"
    reasignar = await client.patch(
        f"/api/v1/tareas/{vencida}/asignacion",
        json={"usuario_id": str(administracion.id)},
        headers=headers,
    )
    assert reasignar.status_code == 422 and "cerrada" in reasignar.json()["detail"]


async def test_una_tarea_inexistente_da_404(client: AsyncClient, headers):
    from uuid import uuid4

    assert (
        await client.post(f"/api/v1/tareas/{uuid4()}/iniciar", headers=headers)
    ).status_code == 404


# --- 6.1 Resumen de servicios de la familia --------------------------------------------------


MES = hoy().replace(day=1)
FIN_MES = (MES + timedelta(days=32)).replace(day=1) - timedelta(days=1)
MES_PASADO = (MES - timedelta(days=1)).replace(day=1)


def _rango(desde: date, hasta: date) -> str:
    return f"desde={desde.isoformat()}&hasta={hasta.isoformat()}"


async def _familia_con_servicios(db):
    """Dos mascotas y servicios en el mes en curso y el anterior, en los estados que cuentan.
    Las fechas son relativas a hoy: el cupo y el rango por defecto dependen del mes."""
    plan = await db.run_sync(
        fabricas.plan,
        codigo="resumen",
        cupos=2,
        beneficios=[{"beneficio_codigo": "consulta_medica", "cupo": 5, "periodo_cupo": "mensual"}],
    )
    familia, _ = await fabricas.afiliada(db, hoy(), p=plan, mascotas=2)
    luna, max_ = familia.mascotas

    def servicio(estado: str, dia: date | None, mascota) -> Servicio:
        s = Servicio(
            familia_id=familia.id,
            mascota_id=mascota.id,
            tipo_codigo="consulta_domiciliaria",
            tipo="domiciliario",
            estado=estado,
            ciudad=familia.ciudad,
            programado_para=datetime.combine(dia, time(10), ZONA_NEGOCIO) if dia else None,
            motivo_estado="La familia cancelo" if estado == "cancelado" else None,
            confirmado_en=ahora() if estado == "confirmado" else None,
            confirmado_medio="portal" if estado == "confirmado" else None,
        )
        db.add(s)
        return s

    hecho = servicio("completado", MES.replace(day=5), luna)
    servicio("agendado", MES.replace(day=20), luna)
    servicio("confirmado", MES.replace(day=21), max_)
    servicio("pendiente_autorizacion", MES.replace(day=25), max_)
    servicio("cancelado", MES.replace(day=12), max_)
    servicio("completado", MES_PASADO.replace(day=28), luna)  # fuera del mes en curso
    servicio("solicitado", None, max_)  # sin fecha: cuenta la de la solicitud (hoy)
    await db.flush()
    db.add(Pendiente(servicio_origen_id=hecho.id, descripcion="Ecografia abdominal"))
    db.add(Pendiente(servicio_origen_id=hecho.id, descripcion="Ya resuelto", estado="resuelto"))
    await db.commit()
    return familia.id, luna.id, max_.id


@pytest.mark.obligacion("6.1-10", "6.1-11")
async def test_el_resumen_separa_utilizados_y_pendientes_en_el_rango(
    client: AsyncClient, db, headers
):
    familia_id, luna_id, _ = await _familia_con_servicios(db)
    url = f"/api/v1/servicios/resumen?familia_id={familia_id}&{_rango(MES, FIN_MES)}"
    datos = (await client.get(url, headers=headers)).json()
    assert [s["estado"] for s in datos["utilizados"]] == ["completado"]
    assert {s["estado"] for s in datos["pendientes"]} == {
        "agendado",
        "confirmado",
        "pendiente_autorizacion",
        "solicitado",
    }
    assert datos["cancelados"] == []
    assert (datos["desde"], datos["hasta"]) == (MES.isoformat(), FIN_MES.isoformat())

    con_cancelados = (await client.get(url + "&incluir_cancelados=true", headers=headers)).json()
    assert [s["estado"] for s in con_cancelados["cancelados"]] == ["cancelado"]

    de_luna = (await client.get(url + f"&mascota_id={luna_id}", headers=headers)).json()
    assert len(de_luna["utilizados"]) == 1
    assert [s["estado"] for s in de_luna["pendientes"]] == ["agendado"]
    assert de_luna["pendientes_atencion"][0]["descripcion"] == "Ecografia abdominal"

    pasado = (
        await client.get(
            f"/api/v1/servicios/resumen?familia_id={familia_id}"
            f"&{_rango(MES_PASADO, MES - timedelta(days=1))}",
            headers=headers,
        )
    ).json()
    assert [s["estado"] for s in pasado["utilizados"]] == ["completado"]
    assert pasado["pendientes"] == []
    # El pendiente se creo hoy: fuera del rango del mes pasado.
    assert pasado["pendientes_atencion"] == []


async def test_el_resumen_por_defecto_es_el_mes_en_curso_con_lo_abierto_de_una_atencion(
    client: AsyncClient, db, headers
):
    familia_id, luna_id, max_id = await _familia_con_servicios(db)
    datos = (
        await client.get(f"/api/v1/servicios/resumen?familia_id={familia_id}", headers=headers)
    ).json()
    assert (datos["desde"], datos["hasta"]) == (MES.isoformat(), FIN_MES.isoformat())
    assert len(datos["utilizados"]) == 1 and len(datos["pendientes"]) == 4
    # El pendiente de la atencion sigue abierto; el resuelto no aparece.
    assert [p["descripcion"] for p in datos["pendientes_atencion"]] == ["Ecografia abdominal"]
    # El cupo del mes de cada peludo (cada uno tiene el suyo): lo programado este mes, sin lo
    # cancelado, lo que no tiene fecha ni lo que espera autorizacion (unidad 8a: gasta desde que
    # se programa). Luna lleva 2 y Max, la confirmada.
    assert sorted(datos["cupos"], key=lambda c: -c["usados"]) == [
        {
            "beneficio_codigo": "consulta_medica",
            "nombre": "Consulta médica",
            "cupo": 5,
            "usados": 2,
            "periodo": "mensual",
            "empieza": None,
            "mascota_id": str(luna_id),
        },
        {
            "beneficio_codigo": "consulta_medica",
            "nombre": "Consulta médica",
            "cupo": 5,
            "usados": 1,
            "periodo": "mensual",
            "empieza": None,
            "mascota_id": str(max_id),
        },
    ]


async def test_el_resumen_rechaza_un_rango_invertido(client: AsyncClient, db, headers):
    familia_id, _, _ = await _familia_con_servicios(db)
    resp = await client.get(
        f"/api/v1/servicios/resumen?familia_id={familia_id}&{_rango(FIN_MES, MES)}",
        headers=headers,
    )
    assert resp.status_code == 422 and "anterior" in resp.text


async def test_el_listado_de_servicios_filtra_por_mascota(client: AsyncClient, db, headers):
    familia_id, luna_id, _ = await _familia_con_servicios(db)
    datos = (
        await client.get(
            f"/api/v1/servicios?familia_id={familia_id}&mascota_id={luna_id}", headers=headers
        )
    ).json()
    assert datos["total"] == 3
    assert {s["mascota_id"] for s in datos["items"]} == {str(luna_id)}


@pytest.mark.obligacion("6.5-04")
async def test_el_listado_dice_a_quien_se_atiende(client: AsyncClient, db, headers):
    """R2-PAN-05: cada servicio trae el titular y la mascota, sin una peticion por fila."""
    familia_id, luna_id, _ = await _familia_con_servicios(db)
    sin_mascota = Servicio(
        familia_id=familia_id,
        mascota_id=None,
        tipo_codigo="consulta_domiciliaria",
        tipo="domiciliario",
        estado="agendado",
        ciudad="Cali",
        programado_para=datetime.combine(MES.replace(day=21), time(10), ZONA_NEGOCIO),
    )
    db.add(sin_mascota)
    await db.flush()
    # Solo valores: una peticion puede expirar los objetos ORM de la sesion.
    sin_id = sin_mascota.id
    titular = (await db.get(Familia, familia_id)).titular_nombre
    luna = await db.get(Mascota, luna_id)
    nombre, especie = luna.nombre, luna.especie
    datos = (await client.get(f"/api/v1/servicios?familia_id={familia_id}", headers=headers)).json()

    assert {s["familia"]["titular_nombre"] for s in datos["items"]} == {titular}
    assert all(s["familia"]["id"] == str(familia_id) for s in datos["items"])
    de_luna = next(s for s in datos["items"] if s["mascota_id"] == str(luna_id))
    assert de_luna["mascota"] == {"id": str(luna_id), "nombre": nombre, "especie": especie}
    sin = next(s for s in datos["items"] if s["id"] == str(sin_id))
    assert sin["mascota"] is None


async def test_el_listado_filtra_los_que_siguen_abiertos(client: AsyncClient, db, headers):
    """R2-PAN-05: los atrasados de la agenda son los que no se completaron ni cancelaron."""
    familia_id, _, _ = await _familia_con_servicios(db)
    todos = (await client.get(f"/api/v1/servicios?familia_id={familia_id}", headers=headers)).json()
    abiertos = (
        await client.get(
            f"/api/v1/servicios?familia_id={familia_id}&abiertos=true", headers=headers
        )
    ).json()
    cerrados = {"completado", "cancelado"}
    assert {s["estado"] for s in todos["items"]} & cerrados
    assert abiertos["total"] == sum(1 for s in todos["items"] if s["estado"] not in cerrados)
    assert not {s["estado"] for s in abiertos["items"]} & cerrados


# --- 6.3 Beneficios y cupo del plan de cada peludo --------------------------------------------


@pytest.mark.obligacion("6.5-04", "6.5-05", "6.22-04")
async def test_la_elegibilidad_y_el_cupo_son_los_del_plan_de_cada_peludo(db):
    from app.modules.cartera import contratos
    from app.modules.servicios import service

    consulta = {
        "beneficio_codigo": "consulta_medica",
        "cupo": 1,
        "periodo_cupo": "mensual",
    }
    con_consulta = await db.run_sync(fabricas.plan, "con_consulta", beneficios=[consulta])
    otra = {"beneficio_codigo": "vacunacion", "cupo": None, "periodo_cupo": "anual"}
    sin_consulta = await db.run_sync(fabricas.plan, "sin_consulta", beneficios=[otra])
    familia, contrato = await fabricas.afiliada(db, hoy(), con_consulta, mascotas=2)
    luna, max_ = familia.mascotas
    await db.run_sync(contratos.cambiar_plan, contrato, max_.id, sin_consulta, None)
    tipo = await db.run_sync(service.tipo_servicio, "consulta_domiciliaria")

    sin_mascota = await db.run_sync(service.elegibilidad, familia, None, tipo)
    assert not sin_mascota.elegible and "Indica la mascota" in sin_mascota.motivos[0]
    de_max = await db.run_sync(service.elegibilidad, familia, max_, tipo)
    assert de_max.motivos == ["El plan Plan sin_consulta no incluye Consulta domiciliaria"]
    assert (await db.run_sync(service.elegibilidad, familia, luna, tipo)).elegible

    # Luna gasta su cupo del mes; el de los demas peludos no se toca.
    db.add(
        Servicio(
            familia_id=familia.id,
            mascota_id=luna.id,
            tipo_codigo="consulta_domiciliaria",
            tipo="domiciliario",
            estado="agendado",
            ciudad=familia.ciudad,
            programado_para=datetime.combine(hoy(), time(10), ZONA_NEGOCIO),
        )
    )
    await db.flush()
    agotado = await db.run_sync(service.elegibilidad, familia, luna, tipo)
    assert any("ya gastó el cupo" in m for m in agotado.motivos)


# --- 6.5-14 y 8-16 La historia de estados (problema de diseno 7, unidad 6b) ------------------


async def _historia(db, servicio_id) -> list[tuple]:
    return [
        (h.desde, h.hacia)
        for h in await db.scalars(
            select(EstadoDelServicio)
            .where(EstadoDelServicio.servicio_id == servicio_id)
            .order_by(EstadoDelServicio.en, EstadoDelServicio.id)
        )
    ]


@pytest.mark.obligacion("6.5-14", parte="la historia de estados del servicio")
async def test_cada_cambio_de_estado_queda_en_su_historia(
    client: AsyncClient, db, headers, afiliada
):
    """Agendar crea el servicio y lo programa; reprogramarlo lo saca y lo vuelve a poner. Cada
    cambio deja su fila, con quien lo hizo; lo que no cambia el estado no deja ninguna."""
    servicio = (await _agendar(client, headers, afiliada)).json()
    reprogramado = await client.post(
        f"/api/v1/servicios/{servicio['id']}/estado",
        json={"estado": "reprogramado", "motivo": "La familia no estaba"},
        headers=headers,
    )
    assert reprogramado.status_code == 200, reprogramado.text
    fila = await db.get(Servicio, servicio["id"])
    fila.observaciones = "Llamar antes de llegar"
    await db.flush()

    assert await _historia(db, servicio["id"]) == [
        (None, EstadoServicio.SOLICITADO),
        (EstadoServicio.SOLICITADO, EstadoServicio.AGENDADO),
        (EstadoServicio.AGENDADO, EstadoServicio.REPROGRAMADO),
    ]
    quienes = set(
        await db.scalars(
            select(EstadoDelServicio.usuario_id).where(
                EstadoDelServicio.servicio_id == servicio["id"]
            )
        )
    )
    assert None not in quienes


async def test_la_historia_no_se_edita_ni_se_borra(db, afiliada):
    servicio = Servicio(
        familia_id=afiliada.id,
        tipo_codigo="consulta_domiciliaria",
        tipo="domiciliario",
        ciudad="Cali",
        estado=EstadoServicio.AGENDADO,
    )
    db.add(servicio)
    await db.flush()
    await db.run_sync(servicios.cambiar_estado, servicio, EstadoServicio.CANCELADO, "Se muda")
    for sql in (
        "UPDATE historial_estados_servicio SET hacia = 'completado'",
        "DELETE FROM historial_estados_servicio",
    ):
        with pytest.raises(DBAPIError):
            async with db.begin_nested():
                await db.execute(text(sql))


# --- 6.5-02, 6.5-11 y 6.6-09 Las dos autorizaciones (problema de diseno 9, unidad 7) ----------


async def _tipo(db, codigo: str, *, profesional: bool, familia: bool) -> None:
    """Que autorizaciones pide un tipo (la pantalla que lo edita es la unidad 10)."""
    await db.execute(
        update(TipoServicioCatalogo)
        .where(TipoServicioCatalogo.codigo == codigo)
        .values(requiere_autorizacion=profesional, autorizacion_familia=familia)
    )
    await db.commit()


async def _pedir(client, headers, familia: Ids, hora: int, medio: str | None = None):
    """Agenda una vacunacion; con `medio`, la familia ya la autorizo por ahi."""
    cuerpo: dict = {
        "familia_id": str(familia.id),
        "mascota_id": str(familia.mascota_id),
        "tipo_codigo": "vacunacion",
        "inicio": _hora(hora),
    }
    if medio:
        cuerpo["autorizacion_familia"] = {"medio": medio}
    resp = await client.post("/api/v1/servicios", json=cuerpo, headers=headers)
    assert resp.status_code == 201, resp.text
    return resp.json()


async def _tareas_de(db, servicio_id: str) -> list[tuple]:
    return [
        (t.area, t.estado)
        for t in await db.scalars(
            select(Tarea).where(Tarea.servicio_id == UUID(servicio_id)).order_by(Tarea.id)
        )
    ]


@pytest.mark.obligacion("6.5-11", parte="la autorizacion de la familia, con quien, cuando y medio")
async def test_la_familia_autoriza_al_agendar_y_queda_programado(
    client: AsyncClient, db, headers, afiliada
):
    """Decidido con el usuario el 2026-12-11: quien agenda desde el panel despues de hablar con
    la familia registra ahi su autorizacion (documento 03, I.1.5: el preventivo se ofrece por
    WhatsApp y se agenda a quien acepta). Vacunacion pide solo la de la familia (provisional)."""
    servicio = await _pedir(client, headers, afiliada, 9, medio="whatsapp")
    assert servicio["estado"] == "agendado"
    fila = await db.get(Servicio, UUID(servicio["id"]))
    assert fila.pide_autorizacion_familia and not fila.requiere_autorizacion
    assert fila.familia_autorizo_medio == "whatsapp"
    assert fila.familia_autorizo_en is not None and fila.familia_autorizo_por_id is not None


@pytest.mark.obligacion("6.6-09", "6.10-03")
@pytest.mark.obligacion("6.5-02", parte="la fecha propuesta no ocupa cupo")
async def test_lo_que_espera_autorizacion_no_ocupa_cupo(client: AsyncClient, db, headers, afiliada):
    """Problema de diseno 9: mientras espera, la fecha es una propuesta y no toma el cupo (la
    franja preventiva tiene uno). Al llegar la ultima autorizacion se programa si cabe; si no,
    queda Autorizado con una tarea a Atencion, que lo programa en otra fecha (decidido con el
    usuario el 2026-12-11)."""
    primera = await _pedir(client, headers, afiliada, 9)
    segunda = await _pedir(client, headers, afiliada, 9)
    assert {primera["estado"], segunda["estado"]} == {"pendiente_autorizacion"}
    # Las dos que esperan no toman el cupo de las 9: otra, ya autorizada, si lo toma.
    tercera = await _pedir(client, headers, afiliada, 9, medio="llamada")
    assert tercera["estado"] == "agendado"

    url = f"/api/v1/servicios/{primera['id']}"
    sin_cupo = await client.post(
        f"{url}/autorizacion-familia",
        json={"medio": "whatsapp", "aprobado": True},
        headers=headers,
    )
    assert sin_cupo.status_code == 200, sin_cupo.text
    assert sin_cupo.json()["estado"] == "autorizado"
    assert ("servicio_cliente", "abierta") in await _tareas_de(db, primera["id"])
    # El cambio de estado suelto no lo programa: no tomaria el cupo ni diria la fecha.
    suelto = await client.post(f"{url}/estado", json={"estado": "agendado"}, headers=headers)
    assert suelto.status_code == 422, suelto.text

    programado = await client.post(f"{url}/programar", json={"inicio": _hora(10)}, headers=headers)
    assert programado.status_code == 200, programado.text
    assert programado.json()["estado"] == "agendado"
    assert all(estado == "cerrada" for _, estado in await _tareas_de(db, primera["id"]))


@pytest.mark.obligacion("6.10-09", parte="la familia no autoriza el servicio")
async def test_si_la_familia_no_autoriza_el_servicio_se_cierra(
    client: AsyncClient, db, headers, afiliada
):
    servicio = await _pedir(client, headers, afiliada, 9)
    resp = await client.post(
        f"/api/v1/servicios/{servicio['id']}/autorizacion-familia",
        json={"medio": "llamada", "aprobado": False, "motivo": "Ya la vacunaron en otra clinica"},
        headers=headers,
    )
    assert resp.status_code == 200, resp.text
    assert (resp.json()["estado"], resp.json()["motivo_estado"]) == (
        "no_autorizado",
        "Ya la vacunaron en otra clinica",
    )


async def test_la_espera_por_la_familia_es_trabajo_de_atencion(
    client: AsyncClient, db, headers, afiliada
):
    """Antes, toda espera de autorizacion le dejaba la tarea al medico. La de la familia la
    gestiona Atencion; la del profesional, el medico."""
    servicio = await _pedir(client, headers, afiliada, 9)
    assert await _tareas_de(db, servicio["id"]) == [("servicio_cliente", "abierta")]


@pytest.mark.obligacion("6.5-11", parte="la autorizacion de la familia, con quien, cuando y medio")
@pytest.mark.obligacion("6.5-15", parte="cada tipo dice que autorizaciones pide")
async def test_un_tipo_que_pide_las_dos_espera_a_ambas(
    client: AsyncClient, db, headers, equipo, afiliada
):
    """La ecografia del documento pide la del profesional y la del usuario. Con la de la familia
    sola sigue esperando; cuando el medico da la ultima, el servicio toma su cupo."""
    await _tipo(db, "vacunacion", profesional=True, familia=True)
    servicio = await _pedir(client, headers, afiliada, 9)
    assert sorted(await _tareas_de(db, servicio["id"])) == [
        ("medico", "abierta"),
        ("servicio_cliente", "abierta"),
    ]
    url = f"/api/v1/servicios/{servicio['id']}"
    familia = await client.post(
        f"{url}/autorizacion-familia", json={"medio": "whatsapp", "aprobado": True}, headers=headers
    )
    assert familia.json()["estado"] == "pendiente_autorizacion"
    await del_medico(db, servicio["id"], equipo[Rol.MEDICO])
    medico = await client.post(f"{url}/autorizar", headers=headers)
    assert medico.status_code == 200, medico.text
    assert medico.json()["estado"] == "agendado"

    otro = await _pedir(client, headers, afiliada, 10)
    await del_medico(db, otro["id"], equipo[Rol.MEDICO])
    negado = await client.post(
        f"/api/v1/servicios/{otro['id']}/no-autorizar",
        json={"motivo": "No es seguro con su tratamiento actual"},
        headers=headers,
    )
    assert negado.status_code == 200, negado.text
    assert negado.json()["estado"] == "no_autorizado"


@pytest.mark.obligacion("6.5-15", parte="cada tipo dice que autorizaciones pide")
async def test_el_catalogo_dice_que_autorizaciones_pide_cada_tipo(client: AsyncClient, headers):
    """El panel pregunta por la autorizacion de la familia al agendar solo si el tipo la pide
    (unidad 7b)."""
    tipos = (await client.get("/api/v1/catalogos/tipos-servicio", headers=headers)).json()
    pide = {t["codigo"]: (t["requiere_autorizacion"], t["autorizacion_familia"]) for t in tipos}
    assert pide["vacunacion"] == (False, True)
    assert pide["consulta_domiciliaria"] == (False, False)


# --- 6.5-03 La solicitud (unidad 8a, problema de diseno 14) ------------------------------------


async def _solicitar(
    client, headers, familia: Ids, tipo="consulta_domiciliaria", canal="whatsapp", nota=None
):
    """Lo que la familia pide sin fecha, por el canal por el que llego."""
    cuerpo = {
        "familia_id": str(familia.id),
        "mascota_id": str(familia.mascota_id),
        "tipo_codigo": tipo,
        "canal": canal,
    }
    if nota:
        cuerpo["observaciones"] = nota
    return await client.post("/api/v1/servicios/solicitudes", json=cuerpo, headers=headers)


@pytest.mark.obligacion("6.5-03", parte="la solicitud en la API")
@pytest.mark.obligacion("6.10-01")
async def test_la_solicitud_queda_registrada_sin_fecha(
    client: AsyncClient, db, headers, equipo, afiliada
):
    """Lo que la familia pide por WhatsApp sin fecha queda como servicio en `solicitado`
    (Pendiente), con su canal y quien la registro, y le deja una tarea a Atencion. Antes,
    `solicitado` solo existia un instante dentro de `agendar`."""
    resp = await _solicitar(client, headers, afiliada, nota="Mejor en las mananas")
    assert resp.status_code == 201, resp.text
    s = resp.json()
    assert (s["estado"], s["programado_para"], s["canal"], s["motivos_solicitud"]) == (
        "solicitado",
        None,
        "whatsapp",
        [],
    )
    quienes = {str(equipo[r].id) for r in (Rol.ATENCION_CLIENTE, Rol.ADMINISTRACION)}
    assert s["solicitado_por_id"] in quienes
    assert s["observaciones"] == "Mejor en las mananas"
    # El panel dice cuando se pidio (unidad 8b).
    assert datetime.fromisoformat(s["created_at"]).astimezone(ZONA_NEGOCIO).date() == hoy()
    assert await _tareas_de(db, s["id"]) == [("servicio_cliente", "abierta")]
    historia = await db.scalars(
        select(EstadoDelServicio.hacia).where(EstadoDelServicio.servicio_id == UUID(s["id"]))
    )
    assert list(historia) == ["solicitado"]
    # Sigue en Pendiente: nada la mueve sola.
    leido = await client.get(f"/api/v1/servicios/{s['id']}", headers=headers)
    assert leido.json()["estado"] == "solicitado"


@pytest.mark.obligacion("6.5-03", parte="la solicitud en la API")
async def test_la_solicitud_de_quien_no_es_elegible_guarda_sus_motivos(
    client: AsyncClient, db, headers, agenda
):
    """Si no es elegible, la solicitud queda igual, con los motivos de ese dia, y no se puede
    programar mientras lo siga siendo (decidido con el usuario el 2026-12-14)."""
    p = await db.run_sync(
        fabricas.plan,
        "un_cupo",
        beneficios=[{"beneficio_codigo": "consulta_medica", "cupo": 1}],
    )
    familia, _ = await fabricas.afiliada(db, hoy(), p)
    # Gastada hoy y el dia en que se intenta programar: a fin de ano, cada una es de un ano.
    for dia, estado in ((hoy(), "completado"), (DIA, "agendado")):
        db.add(
            Servicio(
                familia_id=familia.id,
                mascota_id=familia.mascotas[0].id,
                tipo_codigo="consulta_domiciliaria",
                tipo="domiciliario",
                estado=estado,
                ciudad=familia.ciudad,
                programado_para=datetime.combine(dia, time(9), ZONA_NEGOCIO),
            )
        )
    familia = ids(familia)
    await db.commit()

    resp = await _solicitar(client, headers, familia, canal="llamada")
    assert resp.status_code == 201, resp.text
    s = resp.json()
    assert s["estado"] == "solicitado"
    assert any("ya gastó el cupo" in m for m in s["motivos_solicitud"])

    programar = await client.post(
        f"/api/v1/servicios/{s['id']}/programar", json={"inicio": _hora(10, 30)}, headers=headers
    )
    assert programar.status_code == 422
    assert "ya gastó el cupo" in programar.json()["detail"]


@pytest.mark.obligacion("6.5-03", parte="la solicitud en la API")
async def test_una_familia_dada_de_baja_no_pide_servicios(client: AsyncClient, db, headers, agenda):
    familia = await db.run_sync(fabricas.familia, telefono="+573109998855")
    familia.estado = "cancelada"
    familia.dada_de_baja_en = ahora()
    baja = ids(familia)
    await db.commit()
    resp = await _solicitar(client, headers, baja)
    assert resp.status_code == 422
    assert "dada de baja" in resp.json()["detail"]


@pytest.mark.obligacion("6.5-03", parte="la solicitud en la API")
async def test_programar_la_solicitud(client: AsyncClient, db, headers, afiliada):
    """Programarla toma el cupo de la agenda y cierra su tarea; si su tipo pide la autorizacion
    de la familia, la fecha queda como propuesta hasta tenerla (unidad 7)."""
    s = (await _solicitar(client, headers, afiliada)).json()
    url = f"/api/v1/servicios/{s['id']}"
    programado = await client.post(f"{url}/programar", json={"inicio": _hora(9)}, headers=headers)
    assert programado.status_code == 200, programado.text
    assert programado.json()["estado"] == "agendado"
    assert programado.json()["programado_para"] is not None
    assert await _tareas_de(db, s["id"]) == [("servicio_cliente", "cerrada")]

    otra = (await _solicitar(client, headers, afiliada, tipo="vacunacion")).json()
    espera = await client.post(
        f"/api/v1/servicios/{otra['id']}/programar", json={"inicio": _hora(10)}, headers=headers
    )
    assert espera.status_code == 200, espera.text
    assert espera.json()["estado"] == "pendiente_autorizacion"
    # La tarea de la solicitud se cierra; queda la de pedir la autorizacion de la familia.
    assert sorted(await _tareas_de(db, otra["id"])) == [
        ("servicio_cliente", "abierta"),
        ("servicio_cliente", "cerrada"),
    ]

    con_ella = (await _solicitar(client, headers, afiliada, tipo="vacunacion")).json()
    autorizada = await client.post(
        f"/api/v1/servicios/{con_ella['id']}/programar",
        json={"inicio": _hora(11), "autorizacion_familia": {"medio": "whatsapp"}},
        headers=headers,
    )
    assert autorizada.status_code == 200, autorizada.text
    assert autorizada.json()["estado"] == "agendado"


@pytest.mark.obligacion("6.5-03", parte="la solicitud en la API")
@pytest.mark.obligacion("6.10-09", parte="la solicitud que TIMU no cubre")
async def test_rechazar_la_solicitud_la_deja_no_autorizada(
    client: AsyncClient, db, headers, afiliada
):
    """TIMU no la cubre: queda No autorizado con su motivo (decidido con el usuario el
    2026-12-14), y su tarea se cierra. Si la familia la retira, se cancela."""
    s = (await _solicitar(client, headers, afiliada)).json()
    url = f"/api/v1/servicios/{s['id']}"
    sin_motivo = await client.post(f"{url}/rechazar", json={"motivo": " "}, headers=headers)
    assert sin_motivo.status_code == 422
    rechazada = await client.post(
        f"{url}/rechazar", json={"motivo": "No lo cubre su plan"}, headers=headers
    )
    assert rechazada.status_code == 200, rechazada.text
    assert (rechazada.json()["estado"], rechazada.json()["motivo_estado"]) == (
        "no_autorizado",
        "No lo cubre su plan",
    )
    assert await _tareas_de(db, s["id"]) == [("servicio_cliente", "cerrada")]
    # Solo se rechaza una solicitud.
    otra = await client.post(f"{url}/rechazar", json={"motivo": "Otra vez"}, headers=headers)
    assert otra.status_code == 422

    retirada = (await _solicitar(client, headers, afiliada)).json()
    cancelada = await client.post(
        f"/api/v1/servicios/{retirada['id']}/estado",
        json={"estado": "cancelado", "motivo": "Ya no la necesita"},
        headers=headers,
    )
    assert cancelada.json()["estado"] == "cancelado"
    assert await _tareas_de(db, retirada["id"]) == [("servicio_cliente", "cerrada")]


@pytest.mark.obligacion("6.5-03", parte="la solicitud en la API")
async def test_el_cambio_de_estado_suelto_no_programa_una_solicitud(
    client: AsyncClient, headers, afiliada
):
    """Programarla pide fecha y que sea elegible: el cambio de estado suelto no lo hace (como con
    lo autorizado, unidad 7)."""
    s = (await _solicitar(client, headers, afiliada)).json()
    url = f"/api/v1/servicios/{s['id']}"
    for destino in ("agendado", "pendiente_autorizacion"):
        suelto = await client.post(f"{url}/estado", json={"estado": destino}, headers=headers)
        assert suelto.status_code == 422, (destino, suelto.text)
    assert (await client.get(url, headers=headers)).json()["estado"] == "solicitado"


async def test_la_base_deja_rechazar_una_solicitud(db, afiliada):
    """La arista de `solicitado` a `no_autorizado` esta en el grafo de la base, no solo en el
    de Python."""
    servicio = Servicio(
        familia_id=afiliada.id,
        mascota_id=afiliada.mascota_id,
        tipo_codigo="consulta_domiciliaria",
        tipo="domiciliario",
        ciudad="Cali",
        estado=EstadoServicio.SOLICITADO,
    )
    db.add(servicio)
    await db.flush()
    await db.execute(
        update(Servicio)
        .where(Servicio.id == servicio.id)
        .values(estado=EstadoServicio.NO_AUTORIZADO, motivo_estado="No lo cubre")
    )


@pytest.mark.obligacion("6.5-07", parte="lo que no se programo no gasta el cupo")
async def test_el_cupo_cuenta_desde_que_se_programa(client: AsyncClient, db, headers, agenda):
    """Lo pedido, lo que espera autorizacion y lo no autorizado no gastan el cupo del plan; solo
    lo programado (problema de diseno 14). Antes contaba todo lo que no estuviera cancelado."""
    await _tipo(db, "consulta_domiciliaria", profesional=False, familia=True)
    p = await db.run_sync(
        fabricas.plan,
        "un_cupo",
        beneficios=[{"beneficio_codigo": "consulta_medica", "cupo": 1}],
    )
    familia, _ = await fabricas.afiliada(db, hoy(), p)
    familia = ids(familia)
    await db.commit()

    pedida = await _solicitar(client, headers, familia)
    assert pedida.json()["motivos_solicitud"] == []
    espera = (await _agendar(client, headers, familia, inicio=_hora(9))).json()
    assert espera["estado"] == "pendiente_autorizacion"
    otra = (await _agendar(client, headers, familia, inicio=_hora(10))).json()
    assert otra["estado"] == "pendiente_autorizacion"
    negada = await client.post(
        f"/api/v1/servicios/{otra['id']}/autorizacion-familia",
        json={"medio": "llamada", "aprobado": False, "motivo": "No la quiere"},
        headers=headers,
    )
    assert negada.json()["estado"] == "no_autorizado"

    # Nada de eso gasto el cupo: la familia autoriza la que espera y se programa.
    autorizada = await client.post(
        f"/api/v1/servicios/{espera['id']}/autorizacion-familia",
        json={"medio": "whatsapp", "aprobado": True},
        headers=headers,
    )
    assert autorizada.json()["estado"] == "agendado", autorizada.text
    # Ahora si se gasto: lo pedido ya no se puede programar.
    tarde = await client.post(
        f"/api/v1/servicios/{pedida.json()['id']}/programar",
        json={"inicio": _hora(11)},
        headers=headers,
    )
    assert "ya gastó el cupo" in tarde.json()["detail"]


@pytest.mark.obligacion("6.5-07", parte="lo que no se programo no gasta el cupo")
async def test_al_autorizar_sin_cupo_del_plan_queda_autorizado_con_tarea(
    client: AsyncClient, db, headers, agenda
):
    """Dos esperan la autorizacion con un solo cupo en el plan: la primera que se autoriza se
    programa; la segunda queda autorizada, con una tarea a Atencion, como cuando su fecha ya no
    se puede (decidido con el usuario el 2026-12-14)."""
    await _tipo(db, "consulta_domiciliaria", profesional=False, familia=True)
    p = await db.run_sync(
        fabricas.plan,
        "un_cupo",
        beneficios=[{"beneficio_codigo": "consulta_medica", "cupo": 1}],
    )
    familia, _ = await fabricas.afiliada(db, hoy(), p)
    familia = ids(familia)
    await db.commit()
    primera = (await _agendar(client, headers, familia, inicio=_hora(9))).json()
    segunda = (await _agendar(client, headers, familia, inicio=_hora(10))).json()
    for s, esperado in ((primera, "agendado"), (segunda, "autorizado")):
        resp = await client.post(
            f"/api/v1/servicios/{s['id']}/autorizacion-familia",
            json={"medio": "whatsapp", "aprobado": True},
            headers=headers,
        )
        assert resp.json()["estado"] == esperado, resp.text
    tarea = await db.scalar(
        select(Tarea).where(
            Tarea.servicio_id == UUID(segunda["id"]),
            Tarea.origen == servicios.SIN_CUPO_AL_AUTORIZAR,
            Tarea.estado == "abierta",
        )
    )
    assert tarea is not None and "ya gastó el cupo" in tarea.descripcion
    # Cancelado, ya no hay fecha que acordar: su tarea se cierra sola (revisor de diseno de la
    # 8d-3, 2026-12-17). Antes quedaba abierta y Atencion buscaba fecha a algo cancelado.
    tarea_id = tarea.id
    cancelado = await client.post(
        f"/api/v1/servicios/{segunda['id']}/estado",
        json={"estado": "cancelado", "motivo": "La familia ya no la necesita"},
        headers=headers,
    )
    assert cancelado.json()["estado"] == "cancelado", cancelado.text
    db.expire_all()
    cerrada = await db.get(Tarea, tarea_id)
    assert cerrada is not None and cerrada.estado == "cerrada"


# --- Unidad 9b: la confirmacion de la cita ---------------------------------------------------


async def _registrar_confirmacion(client, headers, servicio_id: str, medio="llamada"):
    return await client.post(
        f"/api/v1/servicios/{servicio_id}/confirmar", json={"medio": medio}, headers=headers
    )


@pytest.mark.obligacion("6.10-05", parte="el equipo registra la confirmacion")
@pytest.mark.obligacion("6.5-13", parte="la respuesta de la familia queda registrada")
async def test_el_equipo_registra_que_la_familia_confirmo(
    client: AsyncClient, db, headers, afiliada
):
    servicio = (await _agendar(client, headers, afiliada)).json()
    assert (servicio["estado"], servicio["confirmado_en"]) == ("agendado", None)
    resp = await _registrar_confirmacion(client, headers, servicio["id"])
    assert resp.status_code == 200, resp.text
    confirmado = resp.json()
    assert (confirmado["estado"], confirmado["confirmado_medio"]) == ("confirmado", "llamada")
    assert confirmado["confirmado_en"] is not None
    fila = await db.get(Servicio, UUID(servicio["id"]))
    assert fila.confirmado_por_id is not None
    eventos = {
        e.nombre
        for e in await db.scalars(select(EventoSaliente))
        if e.datos.get("servicio_id") == servicio["id"]
    }
    assert "servicio.confirmado" in eventos

    # Otra respuesta de la misma familia no cambia cuando ni por donde lo confirmo.
    otra = (await _registrar_confirmacion(client, headers, servicio["id"], "correo")).json()
    assert (otra["confirmado_medio"], otra["confirmado_en"]) == (
        "llamada",
        confirmado["confirmado_en"],
    )


@pytest.mark.obligacion("6.10-05", parte="el equipo registra la confirmacion")
async def test_solo_se_confirma_lo_programado_que_aun_no_paso(
    client: AsyncClient, db, headers, afiliada
):
    espera = (await _agendar(client, headers, afiliada, tipo="vacunacion")).json()
    assert espera["estado"] == "pendiente_autorizacion"
    resp = await _registrar_confirmacion(client, headers, espera["id"])
    assert resp.status_code == 422 and "programado" in resp.json()["detail"]

    ayer = Servicio(
        familia_id=afiliada.id,
        mascota_id=afiliada.mascota_id,
        tipo_codigo="consulta_domiciliaria",
        tipo=TipoServicio.DOMICILIARIO,
        estado=EstadoServicio.AGENDADO,
        ciudad="Cali",
        programado_para=ahora() - timedelta(days=1),
    )
    remision = Servicio(
        familia_id=afiliada.id,
        mascota_id=afiliada.mascota_id,
        tipo_codigo="atencion_aliada",
        tipo=TipoServicio.ALIADA,
        estado=EstadoServicio.AGENDADO,
        ciudad="Cali",
        programado_para=ahora() + timedelta(days=1),
    )
    db.add_all([ayer, remision])
    await db.flush()
    pasada, de_aliada = str(ayer.id), str(remision.id)
    await db.commit()
    for servicio_id, motivo in ((pasada, "ya paso"), (de_aliada, "aliada")):
        resp = await _registrar_confirmacion(client, headers, servicio_id)
        assert resp.status_code == 422 and motivo in resp.json()["detail"], resp.text


@pytest.mark.obligacion("6.10-05", parte="el equipo registra la confirmacion")
async def test_el_equipo_no_confirma_una_fecha_que_no_tenia_delante(
    client: AsyncClient, headers, afiliada
):
    """Revisor de diseno de la 9b (2026-12-19): la ventana nombra una fecha, y otra persona la pudo
    mover con la ficha abierta."""
    servicio = (await _agendar(client, headers, afiliada)).json()
    url = f"/api/v1/servicios/{servicio['id']}/confirmar"
    otra = {"medio": "llamada", "programado_para": _hora(10)}
    resp = await client.post(url, json=otra, headers=headers)
    assert resp.status_code == 409 and "cambió de fecha" in resp.json()["detail"], resp.text
    vista = {"medio": "llamada", "programado_para": servicio["programado_para"]}
    assert (await client.post(url, json=vista, headers=headers)).json()["estado"] == "confirmado"


@pytest.mark.obligacion("6.10-05", parte="el equipo registra la confirmacion")
async def test_con_otra_fecha_la_confirmacion_anterior_no_vale(
    client: AsyncClient, headers, afiliada
):
    servicio = (await _agendar(client, headers, afiliada)).json()
    await _registrar_confirmacion(client, headers, servicio["id"])
    movido = await client.post(
        f"/api/v1/servicios/{servicio['id']}/reprogramar",
        json={"inicio": _hora(10), "motivo": "La familia viaja"},
        headers=headers,
    )
    assert movido.status_code == 200, movido.text
    datos = movido.json()
    assert (datos["estado"], datos["confirmado_en"], datos["confirmado_medio"]) == (
        "agendado",
        None,
        None,
    )


@pytest.mark.obligacion("6.10-05", parte="el equipo registra la confirmacion")
async def test_la_base_no_admite_un_confirmado_sin_cuando_ni_por_donde(
    client: AsyncClient, db, headers, afiliada
):
    servicio = (await _agendar(client, headers, afiliada)).json()
    fila = await db.get(Servicio, UUID(servicio["id"]))
    with pytest.raises(DBAPIError, match="confirmado_registrado"):
        await db.run_sync(servicios.cambiar_estado, fila, EstadoServicio.CONFIRMADO)


@pytest.mark.obligacion("6.5-13", parte="la cita lleva sus indicaciones para la familia")
async def test_las_indicaciones_van_en_una_linea_y_no_cambian_lo_cerrado(
    client: AsyncClient, headers, afiliada
):
    """Las leera la familia, tambien en la plantilla, y Meta rechaza en una variable los saltos de
    linea y los espacios seguidos."""
    cuerpo = {
        "familia_id": str(afiliada.id),
        "mascota_id": str(afiliada.mascota_id),
        "tipo_codigo": "consulta_domiciliaria",
        "inicio": _hora(9),
        "observaciones": "Perro nervioso",
        "indicaciones": "  Traer el carnet\n\n  y   ayuno de 8 horas ",
    }
    servicio = (await client.post("/api/v1/servicios", json=cuerpo, headers=headers)).json()
    assert servicio["indicaciones"] == "Traer el carnet y ayuno de 8 horas"
    url = f"/api/v1/servicios/{servicio['id']}"

    async def poner(texto):
        return await client.put(
            f"{url}/indicaciones", json={"indicaciones": texto}, headers=headers
        )

    assert (await poner("Solo el carnet")).json()["indicaciones"] == "Solo el carnet"
    assert (await poner("   ")).json()["indicaciones"] is None
    assert (await poner("x" * 301)).status_code == 422
    await client.post(
        f"{url}/estado", json={"estado": "cancelado", "motivo": "La familia viaja"}, headers=headers
    )
    assert (await poner("Tarde")).status_code == 422


# --- Unidad 8b-2: el aviso a la familia cuando el equipo cancela -----------------------------
# Decidido con el usuario el 2026-12-15: la plantilla propia `servicio_cancelado`, solo cuando
# cancela el equipo desde el panel y lo pide (la casilla), y solo si el servicio tiene fecha y la
# atencion no empezo. El panel pregunta antes si puede salir, para no prometer lo que no sale
# (problema de diseno 16).


def _plantilla_cancelado(db) -> None:
    db.add(
        PlantillaWhatsApp(
            nombre=servicios.PLANTILLA_CANCELADO,
            cuerpo=(
                "Hola {{1}}, cancelamos la cita de {{2}} ({{3}}) del {{4}}. Si quieres agendarla"
                " de nuevo o tienes alguna duda, responde a este mensaje."
            ),
            variables=["titular", "peludo", "servicio", "fecha"],
            estado_aprobacion="aprobada",
            activa=True,
        )
    )


@pytest.fixture
def numero_conectado(monkeypatch):
    monkeypatch.setattr(settings, "WHATSAPP_API_KEY_ATENCION", "clave-360")


async def _avisos_de_cancelacion(db, familia: Ids) -> list[Mensaje]:
    return list(
        await db.scalars(
            select(Mensaje).where(
                Mensaje.familia_id == familia.id,
                Mensaje.plantilla == servicios.PLANTILLA_CANCELADO,
            )
        )
    )


async def _cancelar(client, headers, servicio_id, **extra):
    return await client.post(
        f"/api/v1/servicios/{servicio_id}/estado",
        json={"estado": "cancelado", "motivo": "La familia viaja", **extra},
        headers=headers,
    )


async def _aviso(client, headers, servicio_id) -> dict:
    resp = await client.get(f"/api/v1/servicios/{servicio_id}/aviso-al-cancelar", headers=headers)
    assert resp.status_code == 200, resp.text
    return resp.json()


@pytest.mark.obligacion("6.10-08")
@pytest.mark.obligacion("6.10-11", parte="cancelar avisa a la familia")
async def test_el_equipo_cancela_y_avisa_a_la_familia(
    client: AsyncClient, db, headers, afiliada, numero_conectado
):
    _plantilla_cancelado(db)
    await db.commit()
    servicio = (await _agendar(client, headers, afiliada, inicio=_hora(10, 30))).json()
    assert await _aviso(client, headers, servicio["id"]) == {
        "aplica": True,
        "puede": True,
        "por_que": None,
        "reglas": [],
    }
    resp = await _cancelar(client, headers, servicio["id"], avisar_familia=True)
    assert resp.json()["estado"] == "cancelado"
    familia = await db.get(Familia, afiliada.id)
    mascota = await db.get(Mascota, afiliada.mascota_id)
    tipo = await db.scalar(
        select(TipoServicioCatalogo).where(TipoServicioCatalogo.codigo == "consulta_domiciliaria")
    )
    [aviso] = await _avisos_de_cancelacion(db, afiliada)
    # El motivo no va: lo escribe el equipo para el equipo.
    assert aviso.variables == [
        familia.titular_nombre,
        mascota.nombre,
        tipo.nombre,
        cita_en_palabras(datetime.combine(DIA, time(10, 30), tzinfo=ZONA_NEGOCIO)),
    ]
    assert aviso.destino == familia.telefono


@pytest.mark.obligacion("6.10-11", parte="cancelar avisa a la familia")
async def test_sin_marcar_la_casilla_no_avisa(
    client: AsyncClient, db, headers, afiliada, numero_conectado
):
    _plantilla_cancelado(db)
    await db.commit()
    servicio = (await _agendar(client, headers, afiliada)).json()
    assert (await _cancelar(client, headers, servicio["id"])).status_code == 200
    assert await _avisos_de_cancelacion(db, afiliada) == []


@pytest.mark.obligacion("6.10-08")
async def test_sin_numero_o_sin_plantilla_dice_por_que_no_sale(
    client: AsyncClient, db, headers, afiliada, monkeypatch
):
    servicio = (await _agendar(client, headers, afiliada)).json()
    monkeypatch.setattr(settings, "WHATSAPP_API_KEY_ATENCION", "")
    monkeypatch.setattr(settings, "WHATSAPP_API_KEY_COMERCIAL", "")
    _plantilla_cancelado(db)
    await db.commit()
    assert await _aviso(client, headers, servicio["id"]) == {
        "aplica": True,
        "puede": False,
        "por_que": "sin_numero",
        "reglas": [],
    }
    monkeypatch.setattr(settings, "WHATSAPP_API_KEY_ATENCION", "clave-360")
    await db.execute(
        update(PlantillaWhatsApp)
        .where(PlantillaWhatsApp.nombre == servicios.PLANTILLA_CANCELADO)
        .values(activa=False)
    )
    await db.commit()
    assert await _aviso(client, headers, servicio["id"]) == {
        "aplica": True,
        "puede": False,
        "por_que": "sin_plantilla",
        "reglas": [],
    }
    # Si se pide igual (el modal se abrio antes de que dejara de poder), se cancela sin aviso.
    resp = await _cancelar(client, headers, servicio["id"], avisar_familia=True)
    assert resp.json()["estado"] == "cancelado"
    assert await _avisos_de_cancelacion(db, afiliada) == []


@pytest.mark.obligacion("6.10-08")
async def test_sin_fecha_o_con_la_atencion_empezada_no_aplica(
    client: AsyncClient, db, headers, afiliada, numero_conectado
):
    _plantilla_cancelado(db)
    await db.commit()
    solicitud = (await _solicitar(client, headers, afiliada)).json()
    assert (await _aviso(client, headers, solicitud["id"]))["aplica"] is False
    servicio = (await _agendar(client, headers, afiliada)).json()
    await client.post(
        f"/api/v1/servicios/{servicio['id']}/estado",
        json={"estado": "en_atencion"},
        headers=headers,
    )
    assert (await _aviso(client, headers, servicio["id"]))["aplica"] is False
    await _cancelar(client, headers, servicio["id"], avisar_familia=True)
    await _cancelar(client, headers, solicitud["id"], avisar_familia=True)
    assert await _avisos_de_cancelacion(db, afiliada) == []


@pytest.mark.obligacion("6.10-08")
async def test_avisar_solo_se_pide_al_cancelar(client: AsyncClient, headers, afiliada):
    servicio = (await _agendar(client, headers, afiliada)).json()
    resp = await client.post(
        f"/api/v1/servicios/{servicio['id']}/estado",
        json={"estado": "en_atencion", "avisar_familia": True},
        headers=headers,
    )
    assert resp.status_code == 422


@pytest.mark.obligacion("6.10-08")
async def test_lo_que_cancela_sin_el_panel_no_avisa(
    client: AsyncClient, db, headers, afiliada, numero_conectado
):
    """El portal, la baja y el retiro de un peludo cancelan por `cambiar_estado`: tienen su aviso
    o no lo piden, y no pasan por el del panel."""
    _plantilla_cancelado(db)
    await db.commit()
    servicio = (await _agendar(client, headers, afiliada)).json()
    s = await db.get(Servicio, UUID(servicio["id"]))
    await db.run_sync(
        lambda sesion: servicios.cambiar_estado(
            sesion, sesion.get(Servicio, s.id), EstadoServicio.CANCELADO, "[portal] Viaje"
        )
    )
    assert await _avisos_de_cancelacion(db, afiliada) == []


@pytest.mark.obligacion("6.10-08")
@pytest.mark.obligacion("6.10-11", parte="cancelar avisa a la familia")
async def test_el_medico_cancela_con_aviso(
    client: AsyncClient, db, headers, equipo, afiliada, numero_conectado
):
    """Lo prueba la base con su perfil (RLS): lee la plantilla y escribe el mensaje."""
    _plantilla_cancelado(db)
    await db.commit()
    servicio = (await _agendar(client, headers, afiliada)).json()
    await del_medico(db, servicio["id"], equipo[Rol.MEDICO])
    medico = await login(client, equipo[Rol.MEDICO].email)
    assert (await _aviso(client, medico, servicio["id"]))["puede"] is True
    resp = await _cancelar(client, medico, servicio["id"], avisar_familia=True)
    assert resp.status_code == 200, resp.text
    assert len(await _avisos_de_cancelacion(db, afiliada)) == 1


@pytest.mark.obligacion("6.10-11", parte="cancelar avisa a la familia")
@pytest.mark.parametrize("con_fecha", [True, False])
async def test_si_una_regla_le_escribe_a_la_familia_al_cancelar_el_panel_lo_sabe(
    client: AsyncClient, db, headers, afiliada, numero_conectado, con_fecha
):
    """IP-32 (unidad 9d): el panel decia que la plataforma no le avisaba, y una regla de
    Administracion podia hacerlo sin la casilla, tambien con una solicitud. Solo cuenta si su
    mensaje sale hoy."""
    db.add(
        Regla(
            codigo="avisar_al_cancelar",
            nombre="Avisar al cancelar",
            evento="servicio.transicion",
            condicion={"campo": "estado_nuevo", "op": "eq", "valor": "cancelado"},
            accion={"tipo": "notificar", "plantilla": "aviso_de_la_regla"},
            prioridad=100,
        )
    )
    await db.commit()
    if con_fecha:
        servicio = (await _agendar(client, headers, afiliada)).json()
    else:
        cuerpo = {
            "familia_id": str(afiliada.id),
            "mascota_id": str(afiliada.mascota_id),
            "tipo_codigo": "consulta_domiciliaria",
            "canal": "llamada",
        }
        resp = await client.post("/api/v1/servicios/solicitudes", json=cuerpo, headers=headers)
        servicio = resp.json()
    servicio_id = servicio["id"]
    assert (await _aviso(client, headers, servicio_id))["reglas"] == []  # sin su plantilla
    plantilla = PlantillaWhatsApp(
        nombre="aviso_de_la_regla",
        cuerpo="Hola {{1}}, {{2}} cambió su cita del {{3}}.",
        variables=["titular", "peludo", "fecha"],
        estado_aprobacion="aprobada",
        activa=True,
    )
    db.add(plantilla)
    await db.commit()
    # Una regla manda dos variables: con una plantilla que pide otras, el mensaje no sale.
    assert (await _aviso(client, headers, servicio_id))["reglas"] == []
    plantilla.cuerpo, plantilla.variables = "Hola {{1}}, cambió tu cita del {{2}}.", ["a", "b"]
    await db.commit()
    aviso = await _aviso(client, headers, servicio_id)
    assert (aviso["reglas"], aviso["aplica"]) == (["Avisar al cancelar"], con_fecha)
