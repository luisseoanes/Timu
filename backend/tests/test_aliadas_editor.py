"""El editor de los aliados, los datos y la API (docs/portada-publica.md, «El editor de aliados, lo
decidido»): varios telefonos y tipos, el horario por dias y donde atiende."""

from uuid import UUID

import pytest
from httpx import AsyncClient
from pydantic import ValidationError
from sqlalchemy import text

from app.core.enums import Rol
from app.core.tiempo import hoy
from app.modules.aliadas import horario
from app.modules.aliadas.models import ClinicaAliada
from app.modules.aliadas.router import ClinicaIn
from scripts.datos_demo import portada
from scripts.datos_portada import ALIADAS
from tests.conftest import crear_usuario, login


def _h(*franjas: str) -> dict:
    partes = [f.split("-") for f in franjas]
    return {"como": "franjas", "franjas": [{"desde": d, "hasta": h} for d, h in partes]}


SEMANA = ("lunes", "martes", "miercoles", "jueves", "viernes")
CERRADO = {"como": "cerrado"}
TODO_EL_DIA = {"como": "todo_el_dia"}


# --- El texto se arma solo -----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("dato", "texto"),
    [
        ({"siempre": True}, "24 horas"),
        (
            {"dias": {d: _h("10:00-20:00") for d in (*SEMANA, "sabado")}},
            "Lunes a sábado de 10:00 a. m. a 8:00 p. m.",
        ),
        (
            {
                "dias": {
                    **{d: _h("09:00-20:00") for d in SEMANA},
                    "sabado": _h("09:00-18:00"),
                    "domingo": _h("09:00-15:00"),
                }
            },
            "Lunes a viernes de 9:00 a. m. a 8:00 p. m., sábados de 9:00 a. m. a 6:00 p. m., "
            "domingos de 9:00 a. m. a 3:00 p. m.",
        ),
        # Los mismos horarios en dias sueltos van juntos, y los festivos, con los suyos.
        (
            {
                "dias": {
                    "lunes": _h("08:00-12:00", "14:00-18:30"),
                    "miercoles": _h("08:00-12:00", "14:00-18:30"),
                    "domingo": CERRADO,
                    "festivos": CERRADO,
                }
            },
            "Lunes y miércoles de 8:00 a. m. a 12:00 m. y de 2:00 p. m. a 6:30 p. m., "
            "domingos y festivos cerrado",
        ),
        (
            {"dias": {d: TODO_EL_DIA for d in (*SEMANA, "sabado", "domingo", "festivos")}},
            "Lunes a domingo y festivos las 24 horas",
        ),
        ({"dias": {"sabado": _h("18:00-02:00")}}, "Sábados de 6:00 p. m. a 2:00 a. m."),
        (
            {"dias": {"lunes": _h("08:00-17:00")}, "nota": "Con cita previa"},
            "Lunes de 8:00 a. m. a 5:00 p. m. Con cita previa",
        ),
        ({"siempre": True, "nota": "Urgencias por WhatsApp"}, "24 horas. Urgencias por WhatsApp"),
        ({"nota": "Solo con cita"}, "Solo con cita"),
    ],
)
def test_el_texto_del_horario_se_arma_solo(dato, texto):
    assert horario.en_palabras(dato) == texto


def test_sin_horario_no_hay_texto_ni_24_horas():
    assert horario.en_palabras(None) is None
    assert not horario.es_24_horas(None)
    assert horario.es_24_horas({"siempre": True})
    # Sin los festivos tambien: lo que no se dice de ellos no lo quita.
    todos = {d: TODO_EL_DIA for d in (*SEMANA, "sabado", "domingo")}
    assert horario.es_24_horas({"dias": todos})
    assert not horario.es_24_horas({"dias": {**todos, "festivos": CERRADO}})
    assert not horario.es_24_horas({"dias": {"lunes": TODO_EL_DIA}})


@pytest.mark.parametrize(
    "malo",
    [
        {"dias": {"lunes": _h()}},  # abierto sin horas
        {"dias": {"lunes": _h("08:00-08:00")}},  # eso son 24 horas
        {"dias": {"lunes": _h("08:00-12:00", "11:00-15:00")}},  # se pisan
        {
            "dias": {"lunes": _h("20:00-02:00", "21:00-23:00")}
        },  # la que cruza la medianoche, tambien
        {"dias": {"lunes": {**CERRADO, "franjas": [{"desde": "08:00", "hasta": "09:00"}]}}},
        {"dias": {"lunes": _h("8:00-9:00")}},
        {"dias": {"feriado": CERRADO}},
        {"siempre": True, "dias": {"lunes": CERRADO}},
    ],
)
def test_un_horario_que_se_contradice_no_se_guarda(malo):
    with pytest.raises(ValidationError):
        horario.HorarioAliada.model_validate(malo)


# --- La siembra de demostracion ------------------------------------------------------------------


class ClienteFalso:
    def __init__(self, aliadas: list[dict]):
        self.aliadas, self.creadas = aliadas, []

    def get(self, ruta: str, **_):
        return {"/aliadas": self.aliadas, "/planes": []}.get(ruta, {})

    def put(self, *_):
        pass

    def post(self, _ruta: str, datos: dict):
        self.creadas.append(datos)


def test_la_siembra_no_devuelve_un_aliado_que_se_renombro_o_se_elimino():
    vacia = ClienteFalso([{"nombre": "Clínica Veterinaria del Norte", "en_portada": False}])
    portada(vacia)
    assert [a["nombre"] for a in vacia.creadas] == [a["nombre"] for a in ALIADAS]
    assert all(ClinicaIn.model_validate(a) for a in vacia.creadas)
    editada = ClienteFalso([{"nombre": "Catper de Niquía", "en_portada": True}])
    portada(editada)
    assert editada.creadas == []


# --- La API --------------------------------------------------------------------------------------

COMPLETO = {
    "nombre": "Amascotas",
    "nit": " 901635168-2 ",
    "ciudad": "Envigado",
    "tipos": ["peluqueria", "tienda"],
    "tiene_sede": True,
    "a_domicilio": True,
    "barrio": "Alcalá",
    "direccion": "Calle 39a sur # 46-24",
    "como_llegar": "Frente al parque",
    "telefonos": [
        {"numero": "(604) 494 9277", "nota": "Citas"},
        {"numero": "300 407 4393", "whatsapp": True},
    ],
    "email": "hola@amascotas.co",
    "servicios": "Baño y corte",
    "horario_semanal": {"dias": {"lunes": _h("10:00-19:00")}, "nota": "  "},
    "en_portada": True,
}


async def _crear(client: AsyncClient, headers, **extra) -> dict:
    datos = {"nombre": "Vida Animal", "ciudad": "Envigado", **extra}
    resp = await client.post("/api/v1/aliadas", json=datos, headers=headers)
    assert resp.status_code == 201, resp.text
    return resp.json()


async def _editar(client: AsyncClient, headers, aliado: dict, **cambios):
    return await client.patch(f"/api/v1/aliadas/{aliado['id']}", json=cambios, headers=headers)


@pytest.mark.integration
async def test_un_aliado_guarda_todos_sus_datos_y_la_portada_los_da_separados(client, headers):
    aliado = await _crear(client, headers, **COMPLETO)
    assert aliado["nit"] == "901635168-2"
    assert aliado["tipo_nombre"] == "Peluquería y spa, tienda veterinaria"
    assert aliado["telefonos"] == [
        {"numero": "+576044949277", "whatsapp": False, "nota": "Citas"},
        {"numero": "+573004074393", "whatsapp": True, "nota": None},
    ]
    assert aliado["horario"] == "Lunes de 10:00 a. m. a 7:00 p. m."
    assert (aliado["atiende_24h"], aliado["horario_semanal"]["nota"]) == (False, None)

    publica = (await client.get("/api/v1/aliadas/publicas")).json()[0]
    for campo in ("tipos", "tiene_sede", "a_domicilio", "direccion", "como_llegar", "telefonos"):
        assert publica[campo] == aliado[campo], campo
    assert publica["horario_semanal"] == aliado["horario_semanal"]
    assert publica["horario"] == aliado["horario"]
    assert not {"nit", "email", "servicios"} & set(publica)


@pytest.mark.integration
async def test_un_aliado_nuevo_es_una_clinica_con_sede_y_sin_nada_mas(client, headers):
    aliado = await _crear(client, headers)
    assert (aliado["tipos"], aliado["tiene_sede"], aliado["a_domicilio"]) == (
        ["clinica"],
        True,
        False,
    )
    assert (aliado["telefonos"], aliado["horario_semanal"], aliado["horario"]) == ([], None, None)


@pytest.mark.integration
async def test_se_corrigen_tambien_la_ciudad_y_el_nit(client, headers):
    aliado = await _crear(client, headers, **COMPLETO)
    resp = await _editar(
        client,
        headers,
        aliado,
        nombre="Amascotas Sabaneta",
        ciudad="sabaneta",
        nit="900123456",
        direccion="",
        telefonos=[],
        horario_semanal=None,
    )
    assert resp.status_code == 200, resp.text
    nuevo = resp.json()
    # La ciudad queda con su nombre del catalogo, y un campo borrado queda sin nada.
    assert (nuevo["nombre"], nuevo["ciudad"], nuevo["nit"]) == (
        "Amascotas Sabaneta",
        "Sabaneta",
        "900123456",
    )
    assert (nuevo["direccion"], nuevo["telefonos"], nuevo["horario"]) == (None, [], None)
    # Lo que no se manda no cambia.
    assert (nuevo["tipos"], nuevo["como_llegar"]) == (["peluqueria", "tienda"], "Frente al parque")
    assert (await _editar(client, headers, aliado, ciudad="Narnia")).status_code == 422


@pytest.mark.integration
async def test_dos_aliados_no_comparten_nit_y_se_dice_de_quien_es(client, headers):
    await _crear(client, headers, nombre="Catper", nit="900123456")
    resp = await client.post(
        "/api/v1/aliadas",
        json={"nombre": "Otra", "ciudad": "Bello", "nit": "900123456"},
        headers=headers,
    )
    assert (resp.status_code, resp.json()["detail"]) == (409, "Ese NIT ya es el de Catper")
    assert resp.json()["codigo"] == "nit_repetido"  # con el, la ventana marca el campo
    # Sin NIT, los que haga falta: vacio no es un valor que se repita.
    await _crear(client, headers, nit="")
    otro = await _crear(client, headers, nit=" ")
    assert (await _editar(client, headers, otro, nit="900123456")).status_code == 409


@pytest.mark.integration
@pytest.mark.parametrize(
    "malo",
    [
        {"tipos": []},
        {"tipos": ["clinica", "clinica"]},
        {"tipos": ["clinica", "otro"]},
        {"telefonos": [{"numero": "12345"}]},
        {"telefonos": [{"numero": "3004074393"}, {"numero": "300 407 4393"}]},
        {"horario_semanal": {"dias": {"lunes": _h()}}},
        # Obligatorios: antes un `null` pasaba el schema y daba 500.
        *({c: None} for c in ("nombre", "ciudad", "tipos", "telefonos", "tiene_sede", "activa")),
        *({c: None} for c in ("a_domicilio", "en_portada", "orden_portada")),
    ],
)
async def test_lo_que_no_vale_se_rechaza_con_su_porque(client, headers, malo):
    aliado = await _crear(client, headers)
    resp = await _editar(client, headers, aliado, **malo)
    assert resp.status_code == 422, resp.text


@pytest.mark.integration
async def test_solo_administracion_edita_los_aliados(client, db, headers):
    aliado = await _crear(client, headers)
    for rol, espera in ((Rol.ADMINISTRACION, 200), (Rol.ATENCION_CLIENTE, 403), (Rol.ADMIN, 403)):
        await crear_usuario(db, f"{rol}@editor.co", rol)
        sesion = await login(client, f"{rol}@editor.co")
        resp = await _editar(client, sesion, aliado, tipos=["farmacia"], tiene_sede=False)
        assert resp.status_code == espera, rol


@pytest.mark.integration
async def test_la_base_tampoco_deja_un_aliado_sin_tipo_ni_con_otro_y_uno_mas(db):
    for tipos in ([], ["clinica", "clinica"], ["clinica", "otro"]):
        with pytest.raises(Exception, match="ck_clinicas_aliadas_tipos"):
            async with db.begin_nested():
                await db.execute(
                    text(
                        "INSERT INTO clinicas_aliadas (nombre, ciudad, activa, tipos, tiene_sede,"
                        " a_domicilio, telefonos, en_portada, orden_portada, tipo, atiende_24h)"
                        " VALUES ('X', 'Cali', true, CAST(CAST(:t AS text[]) AS tipo_aliada[]),"
                        " true, false, '[]', false, 0, 'clinica', false)"
                    ),
                    {"t": tipos},
                )


@pytest.mark.integration
@pytest.mark.parametrize(
    ("tipos", "hay"), [(["peluqueria", "clinica"], True), (["peluqueria", "farmacia"], False)]
)
async def test_la_consulta_en_la_aliada_mira_todos_sus_tipos(client, db, headers, tipos, hay):
    """Una peluqueria que ademas es clinica atiende consultas (6.5-10): contaba solo un tipo."""
    aliado = await _crear(client, headers, tipos=tipos)
    await client.post(
        f"/api/v1/aliadas/{aliado['id']}/convenios",
        json={"beneficio": "Consulta", "tarifa": "50000", "vigente_desde": str(hoy())},
        headers=headers,
    )
    assert (await db.scalar(text("SELECT hay_clinica_aliada('Envigado', :d)"), {"d": hoy()})) is hay


@pytest.mark.integration
async def test_las_columnas_de_antes_siguen_al_dia_hasta_que_se_borren(client, db, headers):
    """Durante el despliegue la version anterior aun las lee (migracion 0106)."""
    aliado = await _crear(client, headers, **COMPLETO)
    fila = await db.get(ClinicaAliada, UUID(aliado["id"]))
    assert (fila.tipo, fila.telefono, fila.horario, fila.atiende_24h) == (
        "peluqueria",
        "+576044949277",
        "Lunes de 10:00 a. m. a 7:00 p. m.",
        False,
    )


@pytest.mark.integration
async def test_la_ventana_lee_el_horario_mientras_se_escribe(client, db, headers):
    """El texto lo arma la API, el mismo que sale en la portada: el panel no lo copia."""
    url = "/api/v1/aliadas/horario/describir"
    dato = {"dias": {d: _h("08:00-17:00") for d in SEMANA}, "nota": "Con cita"}
    resp = await client.post(url, json=dato, headers=headers)
    assert (resp.status_code, resp.json()) == (
        200,
        {"texto": "Lunes a viernes de 8:00 a. m. a 5:00 p. m. Con cita"},
    )
    assert (await client.post(url, json={}, headers=headers)).json() == {"texto": None}
    cruzado = {"dias": {"sabado": _h("08:00-12:00", "11:00-15:00")}}
    malo = await client.post(url, json=cruzado, headers=headers)
    assert malo.status_code == 422
    # Dice que dia y que pasa, como se lee en la ventana.
    assert [e["mensaje"] for e in malo.json()["errores"]] == ["Dos horarios se cruzan el sábado"]
    await crear_usuario(db, "atencion@editor.co", Rol.ATENCION_CLIENTE)
    ajena = await login(client, "atencion@editor.co")
    assert (await client.post(url, json=dato, headers=ajena)).status_code == 403


@pytest.mark.integration
async def test_un_dato_que_no_vale_se_dice_en_espanol(client, headers):
    """El panel muestra el mensaje tal cual: salia «Value error, …» y el del correo, en ingles."""
    for malo, dice in (
        ({"telefonos": [{"numero": "123"}]}, "Teléfono no válido, debe tener 10 dígitos"),
        ({"email": "hola@"}, "El correo no es válido"),
        (
            {"tipos": ["clinica", "otro"]},
            "«Otro» va solo, es para lo que no es ninguno de los demás",
        ),
    ):
        datos = {"nombre": "Catper", "ciudad": "Bello", **malo}
        resp = await client.post("/api/v1/aliadas", json=datos, headers=headers)
        assert resp.status_code == 422
        assert resp.json()["errores"][0]["mensaje"].startswith(dice)
