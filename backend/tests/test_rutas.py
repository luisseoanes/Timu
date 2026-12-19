"""6.7 Planeacion, optimizacion con ventanas y capacidad, ejecucion, cambios en
caliente y avisos de llegada."""

from datetime import datetime, time, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select

from app.core.config import settings
from app.core.enums import EstadoServicio, MedioAutorizacion, Rol
from app.core.errores import ReglaNegocio
from app.core.tiempo import ZONA_NEGOCIO, dia_en_palabras, hora_en_palabras, hoy
from app.integrations import mapas
from app.integrations.routing import Visita, insertar_mas_barato, optimizar
from app.modules.cartera import contratos
from app.modules.cartera import service as cartera
from app.modules.catalogos.models import Ciudad
from app.modules.comunicaciones import service as comunicaciones
from app.modules.comunicaciones.models import Mensaje, PlantillaWhatsApp
from app.modules.familias.models import Familia
from app.modules.rutas import distancias, service
from app.modules.rutas.models import ConsumoMapas, DistanciaCache, ParadaRuta, Ruta
from app.modules.servicios import confirmacion
from app.modules.servicios import service as servicios
from app.modules.servicios.models import Franja, Servicio
from app.modules.tareas.models import Tarea
from app.workers.tasks import rutas as tarea
from scripts.datos_demo import PLANTILLAS_DEMO
from tests import fabricas
from tests.conftest import crear_usuario, login

DIA = hoy() + timedelta(days=3)
# Casas en Cali alrededor de la base (3.4516, -76.5320).
CASAS = [(3.4600, -76.5300), (3.4700, -76.5250), (3.4400, -76.5400), (3.4550, -76.5100)]
H = 3600


# --- Optimizador (sin base de datos) ----------------------------------------------------------


@pytest.mark.obligacion("6.7-05", "6.7-07", "6.7-11", "C-07")
@pytest.mark.unit
def test_optimizador_respeta_ventanas():
    # Tres visitas a 10 minutos entre si; las ventanas obligan el orden 3, 1, 2.
    tiempos = [[0 if i == j else 600 for j in range(4)] for i in range(4)]
    visitas = [
        Visita(10 * H, 10 * H + 1800, 1800),
        Visita(11 * H, 11 * H + 1800, 1800),
        Visita(8 * H, 8 * H + 1800, 1800),
    ]
    plan = optimizar(tiempos, visitas, vehiculos=1, capacidad=8, jornada=(7 * H, 19 * H))
    assert [nodo for nodo, _ in plan.rutas[0]] == [3, 1, 2]
    for nodo, llegada in plan.rutas[0]:
        assert visitas[nodo - 1].inicio_min <= llegada <= visitas[nodo - 1].inicio_max
    assert plan.descartados == []


@pytest.mark.obligacion("6.7-06")
@pytest.mark.unit
def test_optimizador_respeta_capacidad_y_descarta_lo_imposible():
    tiempos = [[0 if i == j else 300 for j in range(4)] for i in range(4)]
    visitas = [
        Visita(9 * H, 12 * H, 1200),
        Visita(9 * H, 12 * H, 1200),
        Visita(23 * H, 23 * H + 60, 1200),  # fuera de la jornada
    ]
    plan = optimizar(tiempos, visitas, vehiculos=2, capacidad=1, jornada=(7 * H, 19 * H))
    assert sorted(len(r) for r in plan.rutas) == [1, 1]
    assert plan.descartados == [3]


@pytest.mark.obligacion("6.7-09")
@pytest.mark.unit
def test_insercion_mas_barata_respeta_lo_recorrido():
    # Base 0, paradas 1 y 2 en linea; la nueva (3) queda entre ellas.
    t = [
        [0, 100, 300, 200],
        [100, 0, 200, 100],
        [300, 200, 0, 100],
        [200, 100, 100, 0],
    ]
    assert insertar_mas_barato(t, [1, 2], 3) == 1
    # Si la primera ya se recorrio, no se inserta antes de ella.
    assert insertar_mas_barato(t, [1, 2], 3, desde=1) >= 1


# --- Datos ------------------------------------------------------------------------------------


@pytest.fixture
async def agenda(db):
    db.add(
        Franja(
            ciudad="Cali",
            modalidad="domiciliario",
            dia_semana=DIA.weekday(),
            hora_inicio=time(8),
            hora_fin=time(17),
            capacidad=10,
        )
    )
    await db.flush()


async def _servicio(db, casa, hora: int, telefono: str) -> Servicio:
    familia, _ = await fabricas.afiliada(db, hoy(), telefono=telefono)
    if casa is not None:
        familia.latitud, familia.longitud = casa
    tipo = await db.run_sync(servicios.tipo_servicio, "consulta_domiciliaria")
    return await db.run_sync(
        lambda s: servicios.agendar(
            s,
            familia=familia,
            mascota=familia.mascotas[0],
            tipo=tipo,
            inicio=datetime.combine(DIA, time(hora), ZONA_NEGOCIO),
        )
    )


@pytest.fixture
async def dia_con_servicios(db, agenda) -> list[Servicio]:
    return [
        await _servicio(db, CASAS[0], 9, "+573001000001"),
        await _servicio(db, CASAS[1], 11, "+573001000002"),
        await _servicio(db, CASAS[2], 14, "+573001000003"),
        await _servicio(db, None, 10, "+573001000004"),  # sin ubicacion
    ]


@pytest.fixture
async def tecnico(db):
    return await crear_usuario(db, "tecnico@timu.co", Rol.MEDICO)


async def _planificar(db, responsables) -> object:
    p = await db.run_sync(service.solicitar, DIA, "Cali", responsables, None)
    return await db.run_sync(service.planificar, p.id)


def _plantilla(db, nombre: str, variables: int) -> None:
    db.add(
        PlantillaWhatsApp(
            nombre=nombre,
            cuerpo=" ".join(f"{{{{{i}}}}}" for i in range(1, variables + 1)),
            variables=[f"v{i}" for i in range(1, variables + 1)],
            estado_aprobacion="aprobada",
            activa=True,
        )
    )


def _plantilla_demo(db, nombre: str) -> None:
    """La de `datos_demo`, con su texto real."""
    _, titulo, categoria, cuerpo, variables = next(p for p in PLANTILLAS_DEMO if p[0] == nombre)
    db.add(
        PlantillaWhatsApp(
            nombre=nombre,
            titulo=titulo,
            categoria=categoria,
            cuerpo=cuerpo,
            variables=variables,
            estado_aprobacion="aprobada",
            activa=True,
        )
    )


# --- 6.7 Planeacion -----------------------------------------------------------------


async def test_planificacion_se_encola_al_worker(client: AsyncClient, db, headers, tecnico, tareas):
    resp = await client.post(
        "/api/v1/rutas/planificaciones",
        json={"fecha": str(DIA), "ciudad": "Cali", "responsables": [str(tecnico.id)]},
        headers=headers,
    )
    assert resp.status_code == 202, resp.text
    assert resp.json()["estado"] == "pendiente"
    assert await tareas.de("rutas.planificar") == [(resp.json()["id"],)]


@pytest.mark.obligacion("6.7-06")
async def test_solo_se_planea_en_ciudades_habilitadas_y_con_quien_sale_a_campo(
    client: AsyncClient, db, headers, tecnico
):
    """El administrador habilita las ciudades (Catalogos): en otra no se planea, aunque se pida
    desde fuera del panel. Y las rutas son de quien sale a campo: medico u Operaciones."""
    tecnico_id = tecnico.id
    apagada = await db.scalar(select(Ciudad).where(Ciudad.nombre != "Cali").limit(1))
    apagada.activa = False
    apagada_nombre = apagada.nombre
    comercial = await crear_usuario(db, "ventas-rutas@timu.co", Rol.COMERCIAL)
    comercial_id = comercial.id
    await db.commit()

    async def planear(ciudad, responsable):
        return await client.post(
            "/api/v1/rutas/planificaciones",
            json={"fecha": str(DIA), "ciudad": ciudad, "responsables": [str(responsable)]},
            headers=headers,
        )

    resp = await planear(apagada_nombre, tecnico_id)
    assert resp.status_code == 422
    assert "no esta en el catalogo de ciudades activas" in resp.json()["detail"]
    resp = await planear("Cali", comercial_id)
    assert resp.status_code == 422
    assert "no salen a campo" in resp.json()["detail"]
    # El nombre se escribe como se quiera: queda el canonico del catalogo.
    resp = await planear("cali", tecnico_id)
    assert resp.status_code == 202, resp.text
    assert resp.json()["ciudad"] == "Cali"


@pytest.mark.obligacion("6.7-01", "6.7-02", "6.7-04", "6.7-11", "I-27")
async def test_planificar_agrupa_ordena_y_reporta_lo_que_no_cabe(db, dia_con_servicios, tecnico):
    planificacion = await _planificar(db, [tecnico.id])
    assert planificacion.estado == "lista"
    assert planificacion.resultado["asignados"] == 3
    sin = planificacion.resultado["sin_asignar"]
    assert sin == [{"servicio_id": str(dia_con_servicios[3].id), "motivo": "sin_ubicacion"}]

    (ruta,) = list(await db.scalars(select(Ruta)))
    assert ruta.responsable_id == tecnico.id
    assert [p.servicio_id for p in ruta.paradas] == [s.id for s in dia_con_servicios[:3]]
    for parada, servicio in zip(ruta.paradas, dia_con_servicios, strict=False):
        assert servicio.programado_para <= parada.llegada_estimada
        limite = servicio.programado_para + timedelta(minutes=settings.RUTA_VENTANA_LLEGADA_MIN)
        assert parada.llegada_estimada <= limite
        assert servicio.ruta_id == ruta.id and servicio.profesional_id == tecnico.id
    assert ruta.distancia_km > 0


@pytest.mark.obligacion("6.7-01", "6.7-08")
async def test_dos_tecnicos_se_reparten_la_carga(db, dia_con_servicios, tecnico, monkeypatch):
    otro = await crear_usuario(db, "tecnico2@timu.co", Rol.MEDICO)
    monkeypatch.setattr(settings, "RUTA_MAX_ATENCIONES", 2)
    planificacion = await _planificar(db, [tecnico.id, otro.id])
    assert planificacion.resultado["asignados"] == 3
    rutas = list(await db.scalars(select(Ruta)))
    assert sorted(len(r.paradas) for r in rutas) == [1, 2]


async def _mensajes(db, plantilla: str) -> list[Mensaje]:
    return list(
        await db.scalars(select(Mensaje).where(Mensaje.plantilla == plantilla).order_by(Mensaje.id))
    )


@pytest.mark.obligacion("6.7-07")
@pytest.mark.obligacion("6.5-13", parte="la visita se confirma con su ruta")
async def test_planificar_dice_la_franja_y_quien_va_y_pide_confirmar(
    db, dia_con_servicios, tecnico
):
    """TIMU confirma con fecha, rango horario, servicio, profesional y observaciones (documento 03,
    I.1.6), que solo existen con la ruta. IB-24: antes decia «el medico», sin el dia, y podia ir el
    auxiliar."""
    _plantilla_demo(db, confirmacion.PLANTILLA_VISITA)
    servicio = dia_con_servicios[0]
    servicio.indicaciones = "Amarrar al perro"
    await _planificar(db, [tecnico.id])
    mensajes = await _mensajes(db, confirmacion.PLANTILLA_VISITA)
    assert len(mensajes) == 3  # la cuarta no tiene ubicacion
    [suyo] = [m for m in mensajes if m.familia_id == servicio.familia_id]
    desde, hasta = servicio.llegada_desde, servicio.llegada_hasta
    assert hasta - desde == timedelta(minutes=2 * settings.RUTA_AVISO_MARGEN_MIN)
    assert suyo.contenido == (
        f"Hola Ana Ruiz, TIMU visita a Mascota0 el {dia_en_palabras(desde)}, entre"
        f" {hora_en_palabras(desde)} y {hora_en_palabras(hasta)}, para consulta domiciliaria."
        " Va tecnico. Indicaciones, Amarrar al perro. Confírmala con los botones o en el portal."
    )
    assert (servicio.atiende_nombre, servicio.aviso_confirmacion_mensaje_id) == (
        "tecnico",
        suyo.id,
    )


@pytest.mark.obligacion("6.7-07")
async def test_si_la_llegada_se_sale_de_la_franja_se_avisa_y_sigue_confirmada(
    db, dia_con_servicios, tecnico
):
    """IB-24, decidido con el usuario el 2026-12-19: la franja se decia una vez, y otra parada podia
    moverla sin que la familia lo supiera."""
    _plantilla_demo(db, confirmacion.PLANTILLA_VISITA)
    _plantilla_demo(db, confirmacion.PLANTILLA_FRANJA)
    await _planificar(db, [tecnico.id])
    ruta = await db.scalar(select(Ruta))
    movida, quieta = ruta.paradas[1], ruta.paradas[2]
    servicio = await db.get(Servicio, movida.servicio_id)
    await _confirmar(db, servicio)
    antes = servicio.llegada_desde

    # Dentro de la franja dicha no se le escribe otra vez.
    movida.llegada_estimada += timedelta(minutes=settings.RUTA_AVISO_MARGEN_MIN - 1)
    assert await db.run_sync(service.poner_franjas, ruta) == 0
    assert servicio.llegada_desde == antes

    movida.llegada_estimada += timedelta(hours=1)
    assert await db.run_sync(service.poner_franjas, ruta) == 1
    [aviso] = await _mensajes(db, confirmacion.PLANTILLA_FRANJA)
    assert aviso.familia_id == servicio.familia_id
    assert f"Ahora llegamos entre {hora_en_palabras(servicio.llegada_desde)}" in aviso.contenido
    assert servicio.llegada_desde > antes and servicio.estado == "confirmado"
    # Lo mismo otra vez no repite el aviso, y a la otra familia no se le dice nada.
    assert await db.run_sync(service.poner_franjas, ruta) == 0
    assert len(await _mensajes(db, confirmacion.PLANTILLA_VISITA)) == 3
    assert quieta.aviso_ventana_en is not None


@pytest.mark.obligacion("6.7-07")
async def test_planear_otra_vez_solo_avisa_si_la_franja_cambio(db, dia_con_servicios, tecnico):
    """IP-17: al cancelar la ruta, lo que la familia sabe sigue siendo verdad si la nueva llega a la
    misma hora."""
    _plantilla_demo(db, confirmacion.PLANTILLA_VISITA)
    _plantilla_demo(db, confirmacion.PLANTILLA_FRANJA)
    await _planificar(db, [tecnico.id])
    await db.run_sync(service.cancelar, await db.scalar(select(Ruta)))
    await _planificar(db, [tecnico.id])
    assert len(await _mensajes(db, confirmacion.PLANTILLA_VISITA)) == 3
    assert await _mensajes(db, confirmacion.PLANTILLA_FRANJA) == []


@pytest.mark.obligacion("6.7-07")
async def test_el_cambio_de_hora_que_no_sale_deja_una_tarea_para_llamar(
    db, dia_con_servicios, tecnico, en_worker, monkeypatch
):
    """Sin ella, la familia espera a la hora que se le dijo primero."""
    monkeypatch.setattr(settings, "WHATSAPP_API_KEY_ATENCION", "")
    monkeypatch.setattr(settings, "WHATSAPP_API_KEY_COMERCIAL", "")
    _plantilla_demo(db, confirmacion.PLANTILLA_VISITA)
    _plantilla_demo(db, confirmacion.PLANTILLA_FRANJA)
    await _planificar(db, [tecnico.id])
    ruta = await db.scalar(select(Ruta))
    movida = ruta.paradas[1]
    primero = movida.aviso_ventana_mensaje_id
    movida.llegada_estimada += timedelta(hours=2)
    await db.run_sync(service.poner_franjas, ruta)
    mensaje_id = movida.aviso_ventana_mensaje_id
    # Al mismo numero salen en orden: primero el que pedia confirmar, que aqui tampoco sale.
    await db.run_sync(comunicaciones.procesar_envio, primero)
    assert await db.run_sync(comunicaciones.procesar_envio, mensaje_id) == "sin_configurar"
    await en_worker(tarea.aviso_no_salio, str(mensaje_id))
    [llamar] = await db.scalars(select(Tarea).where(Tarea.origen == confirmacion.FRANJA_SIN_DECIR))
    servicio_id = movida.servicio_id
    assert (llamar.servicio_id, llamar.area) == (servicio_id, "servicio_cliente")

    # Revisor de diseno de la 9c: sabe la hora vieja, asi que ni figura como avisada ni se le deja
    # de escribir si al planear otra vez la visita cae en la franja que nunca se le dijo.
    detalle = await db.run_sync(service._a_quien_y_donde, {servicio_id})
    assert detalle[servicio_id]["avisada"] is False
    assert await db.run_sync(service.poner_franjas, ruta) == 1
    assert len(await _mensajes(db, confirmacion.PLANTILLA_FRANJA)) == 2


async def test_el_aviso_de_la_parada_que_no_sale_no_la_deja_avisada(
    db, dia_con_servicios, tecnico, tareas, en_worker, monkeypatch
):
    """IB-40 (unidad 8d-3, parte 4, decidido con el usuario el 2026-12-18): la ventana de llegada y
    «en camino» quedaban avisadas al encolar su mensaje, saliera o no. Ahora, si no sale, la marca
    se quita. No se reintenta: el aviso es del momento (la ventana al planear, «en camino» al
    salir), y uno tarde engana mas que ninguno."""
    monkeypatch.setattr(settings, "WHATSAPP_API_KEY_ATENCION", "")
    monkeypatch.setattr(settings, "WHATSAPP_API_KEY_COMERCIAL", "")
    _plantilla_demo(db, confirmacion.PLANTILLA_VISITA)
    _plantilla(db, service.PLANTILLA_EN_CAMINO, 2)
    await _planificar(db, [tecnico.id])
    ruta = await db.scalar(select(Ruta))
    primera, segunda = ruta.paradas[0], ruta.paradas[1]
    await db.run_sync(service.iniciar, ruta, tecnico.id)
    await db.run_sync(service.en_camino, primera, tecnico.id)
    for mensaje_id in (primera.aviso_ventana_mensaje_id, primera.aviso_en_camino_mensaje_id):
        assert await db.run_sync(comunicaciones.procesar_envio, mensaje_id) == "sin_configurar"
    anunciados = await tareas.de(tarea.TAREA_AVISO_NO_SALIO)
    assert anunciados == [
        (str(primera.aviso_ventana_mensaje_id),),
        (str(primera.aviso_en_camino_mensaje_id),),
    ]
    for (mensaje_id,) in anunciados:
        assert await en_worker(tarea.aviso_no_salio, mensaje_id) == 1
        assert await en_worker(tarea.aviso_no_salio, mensaje_id) == 0
    assert (primera.aviso_ventana_en, primera.aviso_en_camino_en) == (None, None)
    # La otra parada, cuyo aviso no se proceso, sigue avisada.
    assert segunda.aviso_ventana_en is not None


# --- 6.7 Distancias con cache y tope ----------------------------------------------------


async def test_distancias_se_cachean_y_respetan_el_tope(db, monkeypatch):
    llamadas = []

    def consultar(origenes, destinos):
        llamadas.append(len(destinos))
        return [[(1000, 120) for _ in destinos] for _ in origenes]

    monkeypatch.setattr(mapas, "configurado", lambda: True)
    monkeypatch.setattr(mapas, "consultar", consultar)
    puntos = CASAS[:3]

    _, segundos = await db.run_sync(distancias.matriz, puntos)
    assert segundos[0][1] == 120 and sum(llamadas) == 6
    await db.run_sync(distancias.matriz, puntos)
    assert sum(llamadas) == 6  # todo salio de la cache
    assert await db.scalar(select(func.count()).select_from(DistanciaCache)) == 6

    monkeypatch.setattr(settings, "MAPS_TOPE_DIARIO", 7)
    _, segundos = await db.run_sync(distancias.matriz, [*puntos, CASAS[3]])
    consumo = await db.scalar(select(ConsumoMapas))
    assert consumo.elementos <= 7
    # Lo que no cupo en el tope se estimo, y la matriz quedo completa.
    assert all(segundos[i][j] > 0 for i in range(4) for j in range(4) if i != j)


async def test_sin_proveedor_se_estima(db):
    _, segundos = await db.run_sync(distancias.matriz, CASAS[:2])
    assert 60 < segundos[0][1] < 1800
    assert await db.scalar(select(func.count()).select_from(DistanciaCache)) == 0


# --- 6.7 Ejecucion ----------------------------------------------------------------------


@pytest.mark.obligacion("6.7-01")
async def test_ejecucion_mueve_el_servicio_y_cierra_la_ruta(
    client: AsyncClient, db, dia_con_servicios, tecnico, almacenamiento
):
    _plantilla(db, service.PLANTILLA_EN_CAMINO, 2)
    await _planificar(db, [tecnico.id])
    ruta = await db.scalar(select(Ruta))
    ruta_id, paradas = ruta.id, [(p.id, p.servicio_id) for p in ruta.paradas]
    await db.commit()
    campo = await login(client, tecnico.email)

    assert (await client.post(f"/api/v1/rutas/{ruta_id}/inicio", headers=campo)).status_code == 200
    for parada_id, servicio_id in paradas:
        base = f"/api/v1/rutas/paradas/{parada_id}"
        r = await client.post(f"{base}/en-camino", headers=campo)
        assert r.status_code == 200, r.text
        assert (await client.post(f"{base}/llegada", headers=campo)).status_code == 200
        sin_pasos = await client.post(f"{base}/salida", data={"nota": "ok"}, headers=campo)
        assert sin_pasos.status_code == 422  # faltan los pasos obligatorios de la consulta
        for paso, campos in (
            ("valoracion", {"hallazgos": "Sano"}),
            ("plan", {"recomendaciones": "Ninguna"}),
        ):
            await client.put(
                f"/api/v1/servicios/{servicio_id}/pasos/{paso}",
                json={"datos": campos},
                headers=campo,
            )
        cierre = await client.post(
            f"{base}/salida",
            data={"nota": "Atendido"},
            files={"evidencia": ("foto.png", b"\x89PNG\r\n\x1a\n" + b"0" * 32, "image/png")},
            headers=campo,
        )
        assert cierre.status_code == 200, cierre.text

    final = (await client.get(f"/api/v1/rutas/{ruta_id}", headers=campo)).json()
    assert final["estado"] == "finalizada"
    assert all(p["estado"] == "completada" and p["salida_en"] for p in final["paradas"])
    estados = set(await db.scalars(select(Servicio.estado).where(Servicio.ruta_id == ruta_id)))
    assert estados == {"completado"}
    # 6.7 Cada familia recibio el aviso de "en camino".
    assert (
        await db.scalar(
            select(func.count())
            .select_from(Mensaje)
            .where(Mensaje.plantilla == service.PLANTILLA_EN_CAMINO)
        )
        == 3
    )


async def test_no_se_sale_hacia_dos_paradas_a_la_vez(db, dia_con_servicios, tecnico):
    await _planificar(db, [tecnico.id])
    ruta = await db.scalar(select(Ruta))
    await db.run_sync(service.iniciar, ruta, tecnico.id)
    primera, segunda = ruta.paradas[0], ruta.paradas[1]
    await db.run_sync(service.en_camino, primera, tecnico.id)
    from app.core.errores import ReglaNegocio

    with pytest.raises(ReglaNegocio):
        await db.run_sync(service.en_camino, segunda, tecnico.id)


async def test_no_se_llega_a_otra_parada_con_una_abierta(db, dia_con_servicios, tecnico):
    """Llegar sin avisar que se iba en camino tampoco deja dos paradas abiertas a la vez."""
    from app.core.errores import ReglaNegocio

    await _planificar(db, [tecnico.id])
    ruta = await db.scalar(select(Ruta))
    await db.run_sync(service.iniciar, ruta, tecnico.id)
    primera, segunda = ruta.paradas[0], ruta.paradas[1]
    await db.run_sync(service.llegada, primera, tecnico.id)

    with pytest.raises(ReglaNegocio, match="Cierre la parada en curso"):
        await db.run_sync(service.llegada, segunda, tecnico.id)
    assert (primera.estado, segunda.estado) == ("en_sitio", "pendiente")


# --- 6.7 Cambios en caliente ------------------------------------------------------------


@pytest.mark.obligacion("6.7-09")
async def test_omitir_renumera_y_libera_el_servicio(db, dia_con_servicios, tecnico):
    await _planificar(db, [tecnico.id])
    ruta = await db.scalar(select(Ruta))
    del_medio = ruta.paradas[1]
    await db.run_sync(
        lambda s: service.omitir(
            s, del_medio, "La familia no esta", cancelar_servicio=False, usuario_id=tecnico.id
        )
    )
    activas = [p for p in ruta.paradas if p.estado != "omitida"]
    assert [p.orden for p in sorted(activas, key=lambda p: p.orden)] == [1, 2]
    liberado = await db.get(Servicio, del_medio.servicio_id)
    assert liberado.ruta_id is None and liberado.estado == "agendado"


async def _confirmar(db, servicio: Servicio) -> None:
    await db.run_sync(
        lambda s: servicios.confirmar(s, servicio, medio=MedioAutorizacion.PORTAL, por_id=None)
    )


@pytest.mark.obligacion("6.7-01")
@pytest.mark.obligacion("6.10-05", parte="lo confirmado cuenta como lo programado")
async def test_lo_confirmado_se_planea_se_agrega_y_se_omite_como_lo_programado(
    db, dia_con_servicios, tecnico
):
    """Unidad 9a: una visita confirmada no entraba en ninguna ruta, ni al planear ni a mano, y
    confirmada en su ruta no se podia devolver a «por rutear»."""
    primera, segunda, *_ = dia_con_servicios
    await _confirmar(db, primera)
    assert primera.id in {s.id for s in await db.run_sync(service.por_rutear, DIA, "Cali")}
    await _planificar(db, [tecnico.id])
    ruta = await db.scalar(select(Ruta))
    parada = next(p for p in ruta.paradas if p.servicio_id == primera.id)

    # La familia confirma tambien lo que ya esta en la ruta.
    await _confirmar(db, segunda)
    await db.run_sync(
        lambda s: service.omitir(
            s, parada, "Cambia de ruta", cancelar_servicio=False, usuario_id=tecnico.id
        )
    )
    assert (primera.estado, primera.ruta_id) == ("confirmado", None)

    vuelve = await db.run_sync(service.agregar, ruta, primera.id)
    assert (vuelve.servicio_id, primera.ruta_id) == (primera.id, ruta.id)


async def test_un_servicio_cancelado_sale_de_su_ruta(db, dia_con_servicios, tecnico):
    """Cancelado desde su ficha, el servicio seguia como parada pendiente: la ruta lo visitaba
    y la parada no se podia omitir (el servicio ya no estaba agendado)."""
    await _planificar(db, [tecnico.id])
    ruta = await db.scalar(select(Ruta))
    del_medio = ruta.paradas[1]
    servicio = await db.get(Servicio, del_medio.servicio_id)
    await db.run_sync(
        servicios.cambiar_estado, servicio, EstadoServicio.CANCELADO, "La familia viaja"
    )
    assert (del_medio.estado, del_medio.motivo_omision) == ("omitida", "La familia viaja")
    activas = sorted((p for p in ruta.paradas if p.estado != "omitida"), key=lambda p: p.orden)
    assert [p.orden for p in activas] == [1, 2]
    assert all(p.llegada_estimada is not None for p in activas)


@pytest.mark.obligacion("6.7-01")
@pytest.mark.obligacion("6.10-07")
async def test_una_visita_reprogramada_sale_de_la_ruta_del_dia_viejo(
    db, dia_con_servicios, tecnico
):
    """Encontrado el 2026-12-19 al abrir la 9b: seguia como parada del dia anterior, y con su ruta
    puesta no entraba en la del dia nuevo."""
    await _planificar(db, [tecnico.id])
    ruta = await db.scalar(select(Ruta))
    parada = ruta.paradas[1]
    servicio = await db.get(Servicio, parada.servicio_id)
    otro_dia = DIA + timedelta(days=7)
    await db.run_sync(
        servicios.reprogramar,
        servicio,
        datetime.combine(otro_dia, time(9), ZONA_NEGOCIO),
        "La familia viaja",
    )
    assert (servicio.estado, servicio.ruta_id, servicio.profesional_id) == ("agendado", None, None)
    assert (parada.estado, parada.motivo_omision) == ("omitida", "La familia viaja")
    assert servicio.id in {s.id for s in await db.run_sync(service.por_rutear, otro_dia, "Cali")}


@pytest.mark.obligacion("6.7-01")
@pytest.mark.parametrize("quien", ["la_familia_cancela", "atencion_reprograma"])
async def test_lo_que_mueve_quien_no_lee_las_rutas_tambien_sale_de_la_suya(
    client: AsyncClient, db, dia_con_servicios, tecnico, tareas, en_worker, quien
):
    """Encontrado el 2026-12-19: la familia y Atencion no leen las paradas, asi que la base no se
    las ensenaba a quien movia la visita, no daba error y la ruta seguia yendo a esa casa."""
    await _planificar(db, [tecnico.id])
    ruta = await db.scalar(select(Ruta))
    parada_id, servicio_id = ruta.paradas[1].id, ruta.paradas[1].servicio_id
    if quien == "la_familia_cancela":
        servicio = await db.get(Servicio, servicio_id)
        familia = await db.get(Familia, servicio.familia_id)
        portal = await crear_usuario(db, "portal@correo.co", Rol.FAMILIA)
        familia.usuario_portal_id = portal.id
        await db.commit()
        sesion = await login(client, "portal@correo.co")
        resp = await client.post(
            f"/api/v1/portal/servicios/{servicio_id}/cancelacion",
            json={"motivo": "Viaje", "estado": "agendado"},
            headers=sesion,
        )
        motivo = "[portal] Viaje"
    else:
        await crear_usuario(db, "solo.atencion@timu.co", Rol.ATENCION_CLIENTE)
        await db.commit()
        sesion = await login(client, "solo.atencion@timu.co")
        otro_dia = datetime.combine(DIA + timedelta(days=7), time(9), ZONA_NEGOCIO)
        resp = await client.post(
            f"/api/v1/servicios/{servicio_id}/reprogramar",
            json={"inicio": otro_dia.isoformat(), "motivo": "La familia viaja"},
            headers=sesion,
        )
        motivo = "La visita cambió de fecha"
    assert resp.status_code == 200, resp.text
    await db.commit()
    # Quien la movio no la ve: hasta que corre el worker sigue en la ruta. Antes, para siempre.
    parada = await db.get(ParadaRuta, parada_id, populate_existing=True)
    assert parada.estado == "pendiente"
    for args in await tareas.de(tarea.TAREA_SACAR):
        await en_worker(tarea.sacar_de_la_ruta, *args)
    parada = await db.get(ParadaRuta, parada_id, populate_existing=True)
    assert (parada.estado, parada.motivo_omision) == ("omitida", motivo)
    # Repetir la tarea no hace nada.
    assert await en_worker(tarea.sacar_de_la_ruta, str(servicio_id)) == 0


@pytest.mark.obligacion("6.23-07")
async def test_cancelar_el_contrato_saca_sus_visitas_de_la_ruta(db, dia_con_servicios, tecnico):
    """Reproducido el 2026-11-24: la visita de una familia cancelada seguia en `por_rutear` y
    llegaba a la ruta."""
    await _planificar(db, [tecnico.id])
    ruta = await db.scalar(select(Ruta))
    parada = ruta.paradas[1]
    servicio = await db.get(Servicio, parada.servicio_id)
    contrato = await db.run_sync(contratos.contrato_vigente, servicio.familia_id)
    await db.run_sync(cartera.cancelar, contrato, "Se muda")
    assert servicio.estado == "cancelado"
    assert (parada.estado, parada.motivo_omision) == ("omitida", "Se canceló el contrato: Se muda")
    activas = [p for p in ruta.paradas if p.estado != "omitida"]
    assert sorted(p.orden for p in activas) == [1, 2]
    assert servicio.id not in {s.id for s in await db.run_sync(service.por_rutear, DIA, "Cali")}


async def test_omitir_y_cancelar_deja_una_sola_omision(db, dia_con_servicios, tecnico):
    await _planificar(db, [tecnico.id])
    ruta = await db.scalar(select(Ruta))
    primera = ruta.paradas[0]
    await db.run_sync(
        lambda s: service.omitir(
            s, primera, "No contesta", cancelar_servicio=True, usuario_id=tecnico.id
        )
    )
    servicio = await db.get(Servicio, primera.servicio_id)
    assert servicio.estado == "cancelado" and servicio.motivo_estado == "No contesta"
    assert (primera.estado, primera.motivo_omision) == ("omitida", "No contesta")
    assert sorted(p.orden for p in ruta.paradas) == [1, 2, 3]


@pytest.mark.obligacion("6.7-09", "6.7-11")
async def test_agregar_inserta_donde_menos_cuesta(db, agenda, tecnico):
    s1 = await _servicio(db, CASAS[0], 9, "+573001000001")
    s3 = await _servicio(db, (3.4800, -76.5200), 13, "+573001000003")
    await _planificar(db, [tecnico.id])
    ruta = await db.scalar(select(Ruta))
    # La nueva casa queda en medio del camino entre las dos anteriores.
    nuevo = await _servicio(db, (3.4700, -76.5250), 11, "+573001000002")
    parada = await db.run_sync(service.agregar, ruta, nuevo.id)
    orden = [p.servicio_id for p in sorted(ruta.paradas, key=lambda p: p.orden)]
    assert orden == [s1.id, nuevo.id, s3.id]
    assert parada.llegada_estimada is not None and nuevo.ruta_id == ruta.id


async def _vacunacion(db, casa, hora: int, telefono: str) -> Servicio:
    """Un preventivo agendado ese dia, en casa: se inserta ya agendado (la prueba no reserva
    una franja preventiva)."""
    familia, _ = await fabricas.afiliada(db, hoy(), telefono=telefono)
    familia.latitud, familia.longitud = casa
    inicio = datetime.combine(DIA, time(hora), ZONA_NEGOCIO)
    servicio = Servicio(
        familia_id=familia.id,
        mascota_id=familia.mascotas[0].id,
        tipo_codigo="vacunacion",
        tipo="preventivo",
        estado="agendado",
        ciudad="Cali",
        programado_para=inicio,
        termina_en=inicio + timedelta(minutes=20),
    )
    db.add(servicio)
    await db.flush()
    return servicio


@pytest.mark.obligacion("12-07")
async def test_el_auxiliar_sale_con_los_preventivos_y_la_consulta_espera_a_un_medico(
    db, dia_con_servicios, tecnico
):
    """Unidad 59 (respuesta 50): el auxiliar aplica vacunas y desparasitantes y no hace
    consultas. Al planear, una consulta solo va a la ruta de un medico; si nadie sale como
    medico, queda sin asignar con su motivo, en vez de caerle al auxiliar."""
    auxiliar = await crear_usuario(db, "auxiliar@timu.co", Rol.AUXILIAR)
    vacuna = await _vacunacion(db, CASAS[3], 10, "+573001000005")
    solo = await _planificar(db, [auxiliar.id])
    assert solo.resultado["asignados"] == 1
    sin = {s["servicio_id"]: s["motivo"] for s in solo.resultado["sin_asignar"]}
    assert {sin[str(s.id)] for s in dia_con_servicios[:3]} == {"requiere_medico"}
    (ruta,) = list(await db.scalars(select(Ruta)))
    assert [p.servicio_id for p in ruta.paradas] == [vacuna.id]
    assert vacuna.profesional_id == auxiliar.id

    await db.run_sync(service.cancelar, ruta)
    juntos = await _planificar(db, [auxiliar.id, tecnico.id])
    assert juntos.resultado["asignados"] == 4
    for servicio in dia_con_servicios[:3]:
        assert servicio.profesional_id == tecnico.id


@pytest.mark.obligacion("12-07")
async def test_una_consulta_no_se_agrega_a_la_ruta_de_un_auxiliar(db, agenda):
    auxiliar = await crear_usuario(db, "auxiliar@timu.co", Rol.AUXILIAR)
    await _vacunacion(db, CASAS[0], 9, "+573001000001")
    await _planificar(db, [auxiliar.id])
    ruta = await db.scalar(select(Ruta))
    consulta = await _servicio(db, CASAS[1], 11, "+573001000002")
    with pytest.raises(ReglaNegocio, match="medico"):
        await db.run_sync(service.agregar, ruta, consulta.id)
    otra = await _vacunacion(db, CASAS[2], 13, "+573001000003")
    await db.run_sync(service.agregar, ruta, otra.id)
    assert otra.profesional_id == auxiliar.id


@pytest.mark.obligacion("12-09")
async def test_quien_lleva_administracion_y_medico_sale_a_campo_con_las_consultas(
    db, dia_con_servicios
):
    """Su perfil principal es Administracion, y sale a la ruta como medico: es responsable y
    las consultas le caen a ella."""
    persona = await crear_usuario(
        db, "adm-med@timu.co", Rol.ADMINISTRACION, perfiles=[Rol.ADMINISTRACION, Rol.MEDICO]
    )
    resultado = await _planificar(db, [persona.id])
    assert resultado.resultado["asignados"] == 3
    for servicio in dia_con_servicios[:3]:
        assert servicio.profesional_id == persona.id


@pytest.mark.obligacion("12-09")
async def test_el_auxiliar_que_lleva_administracion_sigue_sin_consultas_en_su_ruta(db, agenda):
    """Su principal es Administracion, y en la ruta es auxiliar: las consultas esperan a un
    medico, al planear y al agregar."""
    persona = await crear_usuario(
        db, "adm-aux@timu.co", Rol.ADMINISTRACION, perfiles=[Rol.ADMINISTRACION, Rol.AUXILIAR]
    )
    consulta = await _servicio(db, CASAS[0], 9, "+573001000001")
    await _vacunacion(db, CASAS[1], 10, "+573001000002")
    resultado = await _planificar(db, [persona.id])
    sin = {s["servicio_id"]: s["motivo"] for s in resultado.resultado["sin_asignar"]}
    assert sin == {str(consulta.id): "requiere_medico"}
    ruta = await db.scalar(select(Ruta))
    otra = await _servicio(db, CASAS[2], 11, "+573001000003")
    with pytest.raises(ReglaNegocio, match="medico"):
        await db.run_sync(service.agregar, ruta, otra.id)


@pytest.mark.obligacion("12-09")
async def test_el_medico_que_lleva_administracion_ve_todas_las_rutas_y_recorre_la_suya(
    client: AsyncClient, db, dia_con_servicios, tecnico
):
    await _planificar(db, [tecnico.id])
    ruta = await db.scalar(select(Ruta))
    ruta_id, parada_id = str(ruta.id), str(ruta.paradas[0].id)
    await crear_usuario(
        db, "med-adm@timu.co", Rol.MEDICO, perfiles=[Rol.MEDICO, Rol.ADMINISTRACION]
    )
    sesion = await login(client, "med-adm@timu.co")
    listado = await client.get("/api/v1/rutas", params={"fecha": str(DIA)}, headers=sesion)
    assert [r["id"] for r in listado.json()] == [ruta_id]
    assert (await client.get(f"/api/v1/rutas/{ruta_id}", headers=sesion)).status_code == 200
    ajena = await client.post(f"/api/v1/rutas/paradas/{parada_id}/en-camino", headers=sesion)
    assert ajena.status_code == 404


async def test_agregar_respeta_la_capacidad(db, dia_con_servicios, tecnico, monkeypatch):
    monkeypatch.setattr(settings, "RUTA_MAX_ATENCIONES", 3)
    await _planificar(db, [tecnico.id])
    ruta = await db.scalar(select(Ruta))
    extra = await _servicio(db, CASAS[3], 15, "+573001000009")
    from app.core.errores import ReglaNegocio

    with pytest.raises(ReglaNegocio, match="maximo"):
        await db.run_sync(service.agregar, ruta, extra.id)


async def test_cancelar_ruta_devuelve_los_servicios(db, dia_con_servicios, tecnico):
    await _planificar(db, [tecnico.id])
    ruta = await db.scalar(select(Ruta))
    await db.run_sync(service.cancelar, ruta)
    pendientes = await db.run_sync(service.por_rutear, DIA, "Cali")
    assert len(pendientes) == 4


# --- Endpoints de consulta y ajuste de rutas --------------------------------------------------


async def test_planificacion_y_servicios_por_rutear_por_api(
    client: AsyncClient, db, headers, dia_con_servicios, tecnico
):
    from uuid import uuid4

    params = {"fecha": str(DIA), "ciudad": "Cali"}
    antes = (await client.get("/api/v1/rutas/por-rutear", params=params, headers=headers)).json()
    assert {s["id"] for s in antes} == {str(s.id) for s in dia_con_servicios}

    plan = await _planificar(db, [tecnico.id])
    await db.commit()
    consultada = (
        await client.get(f"/api/v1/rutas/planificaciones/{plan.id}", headers=headers)
    ).json()
    assert (consultada["id"], consultada["estado"]) == (str(plan.id), plan.estado)
    assert (
        await client.get(f"/api/v1/rutas/planificaciones/{uuid4()}", headers=headers)
    ).status_code == 404

    despues = (await client.get("/api/v1/rutas/por-rutear", params=params, headers=headers)).json()
    pendientes = await db.run_sync(service.por_rutear, DIA, "Cali")
    assert {s["id"] for s in despues} == {str(s.id) for s in pendientes}
    assert len(despues) < len(antes), "lo ruteado ya no esta por rutear"


@pytest.mark.obligacion("6.7-08")
async def test_listado_de_rutas_por_dia_ciudad_y_responsable(
    client: AsyncClient, db, headers, dia_con_servicios, tecnico
):
    await _planificar(db, [tecnico.id])
    ruta = await db.scalar(select(Ruta))
    ruta_id = str(ruta.id)
    await db.commit()

    def listar(**filtros):
        return client.get("/api/v1/rutas", params={"fecha": str(DIA), **filtros}, headers=headers)

    assert [r["id"] for r in (await listar()).json()] == [ruta_id]
    assert (await listar(ciudad="Bogotá")).json() == []
    assert [r["id"] for r in (await listar(responsable_id=str(tecnico.id))).json()] == [ruta_id]
    assert (await listar(fecha=str(DIA + timedelta(days=1)))).json() == []

    cancelada = await client.post(f"/api/v1/rutas/{ruta_id}/cancelacion", headers=headers)
    assert cancelada.json()["estado"] == "cancelada"
    assert (await listar()).json() == [], "las canceladas no salen por defecto"
    assert [r["id"] for r in (await listar(incluir_canceladas=True)).json()] == [ruta_id]


async def test_cada_parada_dice_a_quien_se_atiende_y_donde(
    client: AsyncClient, db, headers, dia_con_servicios, tecnico
):
    """R2-PAN-06 Quien sale a campo lee en la parada la familia, la mascota, la direccion y
    la ventana acordada, sin abrir el servicio y despues la familia."""
    con_mascota, sin_mascota = dia_con_servicios[0], dia_con_servicios[1]
    familia = await db.get(Familia, con_mascota.familia_id)
    familia.direccion, familia.complemento = "Cra 43A # 7 sur-170", "Apto 902"
    mascota = familia.mascotas[0]
    sin_mascota.mascota_id = None
    # Una familia anterior al campo barrio lo tiene relleno con un valor que no es un barrio.
    (await db.get(Familia, sin_mascota.familia_id)).barrio = service.BARRIO_SIN_REGISTRAR
    esperada = {
        "id": str(familia.id),
        "titular_nombre": familia.titular_nombre,
        "telefono": familia.telefono,
        "direccion": "Cra 43A # 7 sur-170",
        "complemento": "Apto 902",
        "barrio": familia.barrio,
    }
    ids = (str(con_mascota.id), str(sin_mascota.id), str(mascota.id), mascota.nombre)
    await db.flush()
    params = {"fecha": str(DIA), "ciudad": "Cali"}

    por_rutear = (
        await client.get("/api/v1/rutas/por-rutear", params=params, headers=headers)
    ).json()
    pendiente = next(s for s in por_rutear if s["id"] == ids[0])
    assert pendiente["familia"] == esperada
    assert (pendiente["tipo_codigo"], pendiente["ciudad"]) == ("consulta_domiciliaria", "Cali")
    # Sin ciudad, lo de todas: el panel abre sin una ciudad elegida.
    todas = await client.get(
        "/api/v1/rutas/por-rutear", params={"fecha": str(DIA)}, headers=headers
    )
    assert {s["id"] for s in todas.json()} == {s["id"] for s in por_rutear}
    otra = {"fecha": str(DIA), "ciudad": "Bogotá"}
    assert (await client.get("/api/v1/rutas/por-rutear", params=otra, headers=headers)).json() == []

    await _planificar(db, [tecnico.id])
    await db.commit()
    (ruta,) = (await client.get("/api/v1/rutas", params=params, headers=headers)).json()
    por_servicio = {p["servicio_id"]: p for p in ruta["paradas"]}
    parada = por_servicio[ids[0]]
    assert parada["familia"] == esperada
    assert (parada["mascota"]["id"], parada["mascota"]["nombre"]) == ids[2:]
    assert parada["tipo_codigo"] == "consulta_domiciliaria"
    desde = datetime.fromisoformat(parada["ventana_desde"])
    hasta = datetime.fromisoformat(parada["ventana_hasta"])
    assert desde == datetime.combine(DIA, time(9), ZONA_NEGOCIO)
    assert hasta - desde == timedelta(minutes=settings.RUTA_VENTANA_LLEGADA_MIN)
    assert por_servicio[ids[1]]["mascota"] is None
    assert por_servicio[ids[1]]["familia"]["barrio"] is None

    # La misma parada, con sus datos, en la respuesta de cada accion sobre la ruta.
    una = (await client.get(f"/api/v1/rutas/{ruta['id']}", headers=headers)).json()
    assert {p["servicio_id"]: p["familia"]["id"] for p in una["paradas"]} == {
        p["servicio_id"]: p["familia"]["id"] for p in ruta["paradas"]
    }


@pytest.mark.obligacion("6.7-01")
async def test_en_campo_se_omite_una_parada_y_administracion_agrega_otra(
    client: AsyncClient, db, headers, dia_con_servicios, tecnico
):
    await _planificar(db, [tecnico.id])
    ruta = await db.scalar(select(Ruta))
    ruta_id, primera = str(ruta.id), ruta.paradas[0].id
    extra = await _servicio(db, CASAS[3], 15, "+573001000009")
    extra_id = str(extra.id)
    await db.commit()
    campo = await login(client, tecnico.email)

    corta = await client.post(
        f"/api/v1/rutas/paradas/{primera}/omision", json={"motivo": "no"}, headers=campo
    )
    assert corta.status_code == 422
    omitida = (
        await client.post(
            f"/api/v1/rutas/paradas/{primera}/omision",
            json={"motivo": "La familia no esta"},
            headers=campo,
        )
    ).json()
    parada = next(p for p in omitida["paradas"] if p["id"] == str(primera))
    assert (parada["estado"], parada["motivo_omision"]) == ("omitida", "La familia no esta")

    # Agregar es de operaciones: quien sale a campo no reorganiza la ruta.
    assert (
        await client.post(
            f"/api/v1/rutas/{ruta_id}/paradas", json={"servicio_id": extra_id}, headers=campo
        )
    ).status_code == 403
    agregada = await client.post(
        f"/api/v1/rutas/{ruta_id}/paradas", json={"servicio_id": extra_id}, headers=headers
    )
    assert agregada.status_code == 201
    assert extra_id in {p["servicio_id"] for p in agregada.json()["paradas"]}
    assert (
        await client.post(f"/api/v1/rutas/{ruta_id}/cancelacion", headers=campo)
    ).status_code == 403
