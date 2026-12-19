"""6.5-13 La confirmacion de la cita por WhatsApp (unidad 9c): pedirla, los dos botones, el acuse
y la tarea del dia habil anterior."""

from datetime import date, datetime, time, timedelta

import pytest
from sqlalchemy import select

from app.core.enums import EstadoServicio, MedioAutorizacion, TipoServicio
from app.core.tiempo import ZONA_NEGOCIO, hoy
from app.modules.comunicaciones import service as comunicaciones
from app.modules.comunicaciones.models import Mensaje, PlantillaWhatsApp
from app.modules.institucional.models import DatosTimu
from app.modules.servicios import confirmacion
from app.modules.servicios import service as servicios
from app.modules.servicios.models import Franja, Servicio
from app.modules.tareas.models import Tarea
from app.workers.tasks import servicios as tarea
from scripts.datos_demo import PLANTILLAS_DEMO
from tests import fabricas

pytestmark = pytest.mark.integration

TELEFONO = "+573001112233"
DIA = hoy() + timedelta(days=7)


def _plantilla(db, nombre: str) -> None:
    """La de `datos_demo`, con su texto real: asi se prueba lo que de verdad le llega."""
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


@pytest.fixture
async def clinica(db):
    datos = await db.scalar(select(DatosTimu))
    datos.clinica_ciudad, datos.clinica_direccion = "Medellín", "Calle 35 # 66a 51"
    for dia in range(7):
        db.add(
            Franja(
                ciudad="Medellín",
                modalidad="clinico",
                dia_semana=dia,
                hora_inicio=time(8),
                hora_fin=time(18),
                capacidad=5,
            )
        )
    _plantilla(db, confirmacion.PLANTILLA_CLINICA)
    await db.flush()


async def _cita(db, inicio: datetime | None = None, **extra) -> Servicio:
    """Una consulta en la clinica, programada como la programa el equipo."""
    familia, _ = await fabricas.afiliada(db, hoy(), ciudad="Medellín", telefono=TELEFONO)
    tipo = await db.run_sync(servicios.tipo_servicio, "consulta_clinica")
    return await db.run_sync(
        lambda s: servicios.agendar(
            s,
            familia=familia,
            mascota=familia.mascotas[0],
            tipo=tipo,
            inicio=inicio or datetime.combine(DIA, time(9), ZONA_NEGOCIO),
            **extra,
        )
    )


async def _pedida(db, servicio: Servicio, wamid: str = "wamid.cita") -> Mensaje:
    """Pide la confirmacion y deja el mensaje como lo deja Meta al enviarlo."""
    assert await db.run_sync(confirmacion.pedir_la_de_la_clinica, servicio.id) is True
    mensaje = await db.get(Mensaje, servicio.aviso_confirmacion_mensaje_id)
    mensaje.id_externo, mensaje.estado = wamid, "enviado"
    await db.flush()
    return mensaje


async def _tocar(db, boton: str, n: int = 1, wamid: str = "wamid.cita", de: str = TELEFONO) -> None:
    mensaje = {
        "from": de.lstrip("+"),
        "id": f"wamid.r{n}",
        "type": "button",
        "button": {"payload": boton, "text": boton},
        "context": {"from": "573000000000", "id": wamid},
    }
    evento = {"entry": [{"changes": [{"field": "messages", "value": {"messages": [mensaje]}}]}]}
    await db.run_sync(comunicaciones.procesar_evento_whatsapp, evento, "atencion")


async def _salientes(db) -> list[str]:
    """Los textos libres que la plataforma le contesto, en orden."""
    filas = await db.scalars(
        select(Mensaje)
        .where(Mensaje.direccion == "saliente", Mensaje.plantilla.is_(None))
        .order_by(Mensaje.id)
    )
    return [m.contenido for m in filas]


async def _tareas(db, origen: str) -> list[Tarea]:
    return list(await db.scalars(select(Tarea).where(Tarea.origen == origen).order_by(Tarea.id)))


# --- Pedirla -----------------------------------------------------------------------------------


@pytest.mark.obligacion("6.5-13")
async def test_al_programar_en_la_clinica_sale_el_mensaje_que_pide_confirmar(
    db, clinica, tareas, en_worker
):
    servicio = await _cita(db, indicaciones="Traer el carnet.")
    await db.commit()
    pedidas = await tareas.de(tarea.TAREA_PEDIR)
    assert pedidas == [(str(servicio.id),)]
    assert await en_worker(tarea.pedir_confirmacion, *pedidas[0]) is True
    # El outbox puede repetir el evento: no sale dos veces.
    assert await en_worker(tarea.pedir_confirmacion, *pedidas[0]) is False
    [mensaje] = await db.scalars(
        select(Mensaje).where(Mensaje.plantilla == confirmacion.PLANTILLA_CLINICA)
    )
    dia = confirmacion.dia_en_palabras(servicio.programado_para)
    assert mensaje.contenido == (
        f"Hola Ana Ruiz, la cita de Mascota0 (Consulta clínica) quedó para el {dia} a las 9:00"
        " de la mañana en la clínica de TIMU, Calle 35 # 66a 51. Indicaciones, Traer el carnet."
        " Confírmala con los botones o en el portal."
    )
    await db.refresh(servicio)
    assert servicio.aviso_confirmacion_mensaje_id == mensaje.id


@pytest.mark.obligacion("6.5-13", parte="al programar en la clinica sale el mensaje")
async def test_con_otra_fecha_se_pide_otra_vez(db, clinica):
    servicio = await _cita(db)
    await _pedida(db, servicio)
    otra = datetime.combine(DIA + timedelta(days=1), time(10), ZONA_NEGOCIO)
    await db.run_sync(servicios.reprogramar, servicio, otra, "La familia viaja")
    assert servicio.aviso_confirmacion_en is None
    assert await db.run_sync(confirmacion.pedir_la_de_la_clinica, servicio.id) is True


async def test_sin_la_direccion_de_la_clinica_no_sale_a_medias(db, clinica):
    datos = await db.scalar(select(DatosTimu))
    datos.clinica_direccion = None
    servicio = await _cita(db)
    assert await db.run_sync(confirmacion.pedir_la_de_la_clinica, servicio.id) is False
    assert servicio.aviso_confirmacion_en is None


@pytest.mark.obligacion("6.5-13", parte="lo que no sale no figura como pedido")
async def test_si_el_mensaje_no_sale_la_cita_deja_de_figurar_como_pedida(
    db, clinica, tareas, en_worker, monkeypatch
):
    """Como los demas avisos (IB-40)."""
    monkeypatch.setattr(comunicaciones.settings, "WHATSAPP_API_KEY_ATENCION", "")
    monkeypatch.setattr(comunicaciones.settings, "WHATSAPP_API_KEY_COMERCIAL", "")
    servicio = await _cita(db)
    await db.run_sync(confirmacion.pedir_la_de_la_clinica, servicio.id)
    mensaje_id = servicio.aviso_confirmacion_mensaje_id
    assert await db.run_sync(comunicaciones.procesar_envio, mensaje_id) == "sin_configurar"
    assert (str(mensaje_id),) in await tareas.de(tarea.TAREA_NO_SALIO)
    assert await en_worker(tarea.confirmacion_no_salio, str(mensaje_id)) == 1
    assert servicio.aviso_confirmacion_en is None
    assert await en_worker(tarea.confirmacion_no_salio, str(mensaje_id)) == 0


# --- Los botones -------------------------------------------------------------------------------


@pytest.mark.obligacion("6.5-13", parte="el boton confirma la cita")
async def test_confirmo_confirma_la_cita_y_se_lo_dice(db, clinica):
    servicio = await _cita(db)
    await _pedida(db, servicio)
    await _tocar(db, confirmacion.CONFIRMO)
    assert (servicio.estado, servicio.confirmado_medio, servicio.confirmado_por_id) == (
        "confirmado",
        "whatsapp",
        None,
    )
    dia = confirmacion.dia_en_palabras(servicio.programado_para)
    assert await _salientes(db) == [f"Listo, tu cita del {dia} quedó confirmada."]


@pytest.mark.obligacion("6.5-13", parte="el boton de no puedo deja la tarea")
async def test_no_puedo_no_cancela_y_deja_una_tarea(db, clinica):
    """Decidido con el usuario el 2026-12-19: cancelar suelta el cupo, y muchas veces se quiere otra
    fecha."""
    servicio = await _cita(db)
    await _pedida(db, servicio)
    await _tocar(db, confirmacion.NO_PUEDO)
    await _tocar(db, confirmacion.NO_PUEDO, n=2)
    assert servicio.estado == "agendado"
    [pendiente] = await _tareas(db, confirmacion.NO_PUEDE)
    assert (pendiente.area, pendiente.prioridad, pendiente.servicio_id) == (
        "servicio_cliente",
        "alta",
        servicio.id,
    )
    assert "sigue programada" in pendiente.descripcion
    assert set(await _salientes(db)) == {
        "Gracias por avisar. El equipo de TIMU te escribe para buscar otra fecha."
    }


async def test_con_otra_fecha_la_tarea_de_no_puedo_se_cierra_sola(db, clinica, tareas, en_worker):
    servicio = await _cita(db)
    await _pedida(db, servicio)
    await _tocar(db, confirmacion.NO_PUEDO)
    [pendiente] = await _tareas(db, confirmacion.NO_PUEDE)
    otra = datetime.combine(DIA + timedelta(days=1), time(10), ZONA_NEGOCIO)
    await db.run_sync(servicios.reprogramar, servicio, otra, "La familia viaja")
    await db.commit()
    for args in await tareas.de(tarea.TAREA_CERRAR):
        await en_worker(tarea.cerrar_tareas_de_confirmacion, *args)
    cerrada = await db.get(Tarea, pendiente.id, populate_existing=True)
    assert (cerrada.estado, cerrada.resolucion) == (
        "cerrada",
        "Se cerró sola: la cita cambió de fecha",
    )


@pytest.mark.obligacion("6.5-13", parte="el boton confirma la cita")
@pytest.mark.parametrize("que", ["reprogramada", "cancelada"])
async def test_el_boton_de_un_mensaje_viejo_no_toca_la_cita_de_ahora(db, clinica, que):
    servicio = await _cita(db)
    await _pedida(db, servicio)
    if que == "reprogramada":
        otra = datetime.combine(DIA + timedelta(days=1), time(10), ZONA_NEGOCIO)
        await db.run_sync(servicios.reprogramar, servicio, otra, "La familia viaja")
    else:
        await db.run_sync(servicios.cambiar_estado, servicio, EstadoServicio.CANCELADO, "Viaje")
    estado = servicio.estado
    await _tocar(db, confirmacion.CONFIRMO)
    await _tocar(db, confirmacion.NO_PUEDO, n=2)
    assert servicio.estado == estado
    assert await _tareas(db, confirmacion.NO_PUEDE) == []
    assert set(await _salientes(db)) == {confirmacion.YA_CAMBIO}


@pytest.mark.obligacion("6.5-13", parte="el boton confirma la cita")
async def test_solo_cuenta_el_boton_de_su_propio_mensaje(db, clinica):
    """Un texto libre no confirma nada, y el boton de otro numero tampoco."""
    servicio = await _cita(db)
    await _pedida(db, servicio)
    await _tocar(db, confirmacion.CONFIRMO, de="+573009998877")
    await _tocar(db, confirmacion.CONFIRMO, n=2, wamid="wamid.otro")
    libre = {"from": TELEFONO.lstrip("+"), "id": "wamid.t", "type": "text", "text": {"body": "Sí"}}
    evento = {"entry": [{"changes": [{"field": "messages", "value": {"messages": [libre]}}]}]}
    await db.run_sync(comunicaciones.procesar_evento_whatsapp, evento, "atencion")
    assert servicio.estado == "agendado"


# --- El dia habil anterior ---------------------------------------------------------------------

VIERNES = next(d for n in range(7, 14) if (d := hoy() + timedelta(days=n)).weekday() == 4)


async def _insertar(db, dia: date, tipo=TipoServicio.CLINICO, estado="agendado", **extra):
    """Directo en la tabla: aqui importa el dia, no la agenda."""
    familia, _ = await fabricas.afiliada(
        db, hoy(), telefono=f"+5730{abs(hash((dia, tipo, estado))) % 10**8:08d}"
    )
    codigo = {
        TipoServicio.CLINICO: "consulta_clinica",
        TipoServicio.DOMICILIARIO: "consulta_domiciliaria",
        TipoServicio.ALIADA: "atencion_aliada",
    }[tipo]
    servicio = Servicio(
        familia_id=familia.id,
        mascota_id=familia.mascotas[0].id,
        tipo_codigo=codigo,
        tipo=tipo,
        estado=estado,
        ciudad="Medellín",
        programado_para=datetime.combine(dia, time(9), ZONA_NEGOCIO),
        **extra,
    )
    db.add(servicio)
    await db.flush()
    return servicio


@pytest.fixture
def es_viernes(monkeypatch):
    monkeypatch.setattr(confirmacion, "hoy", lambda: VIERNES)
    # Sin festivos: el lunes siguiente es habil caiga cuando caiga la prueba.
    monkeypatch.setattr(confirmacion, "es_habil", lambda d: d.weekday() < 5)
    monkeypatch.setattr(confirmacion, "habil_siguiente", lambda d: d + timedelta(days=3))


@pytest.mark.obligacion("6.5-13", parte="sin confirmar hay una tarea el dia habil anterior")
async def test_el_viernes_deja_las_del_sabado_al_lunes_una_vez(db, es_viernes, en_worker):
    sabado = await _insertar(db, VIERNES + timedelta(days=1))
    lunes = await _insertar(db, VIERNES + timedelta(days=3))
    await _insertar(db, VIERNES + timedelta(days=4))  # el martes lo mira el lunes
    await _insertar(db, VIERNES)  # la de hoy ya no
    await _insertar(db, VIERNES + timedelta(days=1), tipo=TipoServicio.ALIADA)
    await _insertar(
        db,
        VIERNES + timedelta(days=1),
        estado="confirmado",
        confirmado_en=datetime.now(ZONA_NEGOCIO),
        confirmado_medio=MedioAutorizacion.PORTAL,
    )
    assert await en_worker(tarea.tareas_sin_confirmar) == {"creadas": 2}
    assert await en_worker(tarea.tareas_sin_confirmar) == {"creadas": 0}
    creadas = {t.servicio_id: t for t in await _tareas(db, confirmacion.SIN_CONFIRMAR)}
    assert set(creadas) == {sabado.id, lunes.id}
    assert creadas[sabado.id].titulo == "Confirmar con la familia la cita de mañana"
    assert creadas[lunes.id].titulo.startswith("Confirmar con la familia la cita del lunes")
    assert {t.area for t in creadas.values()} == {"servicio_cliente"}


@pytest.mark.obligacion("6.5-13", parte="sin confirmar hay una tarea el dia habil anterior")
async def test_la_tarea_dice_que_paso_con_el_mensaje(db, es_viernes, en_worker):
    manana = VIERNES + timedelta(days=1)
    pedida = await _insertar(db, manana, aviso_confirmacion_en=datetime.now(ZONA_NEGOCIO))
    no_salio = await _insertar(db, VIERNES + timedelta(days=3))
    sin_ruta = await _insertar(db, manana, tipo=TipoServicio.DOMICILIARIO)
    await en_worker(tarea.tareas_sin_confirmar)
    dicho = {t.servicio_id: t.descripcion for t in await _tareas(db, confirmacion.SIN_CONFIRMAR)}
    assert "no ha respondido" in dicho[pedida.id]
    assert "no salió" in dicho[no_salio.id]
    assert "no tiene ruta" in dicho[sin_ruta.id]


async def test_un_dia_que_no_es_habil_no_deja_tareas(db, es_viernes, en_worker, monkeypatch):
    sabado = VIERNES + timedelta(days=1)
    await _insertar(db, sabado + timedelta(days=1))
    monkeypatch.setattr(confirmacion, "hoy", lambda: sabado)
    assert await en_worker(tarea.tareas_sin_confirmar) == {"creadas": 0}


@pytest.mark.obligacion("6.5-13", parte="sin confirmar hay una tarea el dia habil anterior")
@pytest.mark.parametrize("como", ["confirma", "cancela", "reprograma"])
async def test_la_tarea_se_cierra_sola(db, clinica, tareas, en_worker, monkeypatch, como):
    servicio = await _cita(db)
    monkeypatch.setattr(confirmacion, "hoy", lambda: DIA - timedelta(days=1))
    monkeypatch.setattr(confirmacion, "es_habil", lambda _: True)
    monkeypatch.setattr(confirmacion, "habil_siguiente", lambda d: d + timedelta(days=1))
    await en_worker(tarea.tareas_sin_confirmar)
    [pendiente] = await _tareas(db, confirmacion.SIN_CONFIRMAR)
    if como == "confirma":
        await db.run_sync(
            lambda s: servicios.confirmar(s, servicio, medio=MedioAutorizacion.PORTAL, por_id=None)
        )
    elif como == "cancela":
        await db.run_sync(servicios.cambiar_estado, servicio, EstadoServicio.CANCELADO, "Viaje")
    else:
        otra = datetime.combine(DIA + timedelta(days=3), time(10), ZONA_NEGOCIO)
        await db.run_sync(servicios.reprogramar, servicio, otra, "La familia viaja")
    await db.commit()
    for args in await tareas.de(tarea.TAREA_CERRAR):
        await en_worker(tarea.cerrar_tareas_de_confirmacion, *args)
    cerrada = await db.get(Tarea, pendiente.id, populate_existing=True)
    assert cerrada.estado == "cerrada" and cerrada.resolucion.startswith("Se cerró sola")


async def test_quien_ya_dijo_que_no_puede_no_tiene_otra_tarea(db, clinica, en_worker, monkeypatch):
    servicio = await _cita(db)
    await _pedida(db, servicio)
    await _tocar(db, confirmacion.NO_PUEDO)
    monkeypatch.setattr(confirmacion, "hoy", lambda: DIA - timedelta(days=1))
    monkeypatch.setattr(confirmacion, "es_habil", lambda _: True)
    monkeypatch.setattr(confirmacion, "habil_siguiente", lambda d: d + timedelta(days=1))
    assert await en_worker(tarea.tareas_sin_confirmar) == {"creadas": 0}
