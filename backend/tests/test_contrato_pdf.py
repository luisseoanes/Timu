"""6.12 Lo que dice el contrato de cada plan, leido de lo que se dibuja en el PDF (unidad 13,
parte 4).

El 2026-12-30 se leyo entero el de los tres planes. Prometia mas que la pagina del plan, porque no
imprimia el detalle de ningun beneficio, que es donde estan los topes: decia «Cirugía, 40 %» y nada
mas, y la pagina, «Hasta $850.000 por episodio»."""

from decimal import Decimal
from types import SimpleNamespace
from typing import Any

import pytest

from app.core.config import settings
from app.core.tiempo import hoy
from app.modules.afiliaciones import documento
from app.modules.afiliaciones import service as afiliaciones
from app.modules.cartera import contratos
from app.modules.planes import service as planes
from scripts.datos_portada import ADICIONALES
from scripts.seed import beneficios_de
from tests import fabricas

NOMBRES = {
    "consulta_medica": "Consulta médica",
    "vacunacion": "Vacunación",
    "desparasitacion": "Desparasitación",
    "control_post": "Control post atención",
    "orientacion_virtual": "Orientación veterinaria virtual",
    "atencion_aliada": "Atención en clínica aliada",
}


def _beneficio(codigo: str, **datos: Any) -> SimpleNamespace:
    base = {"copago": Decimal(0), "tope_episodio": None, "carencia_dias": None, "detalle": None}
    return SimpleNamespace(
        nombre=NOMBRES[codigo],
        beneficio_codigo=codigo,
        **{**base, "cobertura_pct": 100, **datos},
    )


def _plan(codigo: str, **cambios: dict[str, Any]) -> Any:
    """El plan de la siembra, con lo que la prueba le cambie a un beneficio."""
    beneficios = []
    for b in beneficios_de(codigo):
        datos = {k: v for k, v in b.items() if k != "beneficio_codigo"}
        cod = b["beneficio_codigo"]
        beneficios.append(_beneficio(cod, **{**datos, **cambios.get(cod, {})}))
    adicionales = [
        SimpleNamespace(**{"carencia_dias": None, "detalle": None, "tercero": False, **a})
        for a in ADICIONALES[codigo]
    ]
    return SimpleNamespace(
        nombre="Mi Amigo Fiel",
        color="verde",
        carencia=None,
        exclusiones="Excluye preexistencias. Los topes aplican por episodio.",
        beneficios=beneficios,
        adicionales=adicionales,
    )


@pytest.fixture
def escrito(monkeypatch):
    """Lo que se escribe en el PDF, en orden, con su pagina y sin los espacios duros. Medir un texto
    (`dry_run`) tambien pasa por aqui, y no cuenta."""
    textos: list[tuple[str, int]] = []
    midiendo: list[bool] = []
    for metodo in ("cell", "multi_cell"):
        original = getattr(documento.marca.PdfMarca, metodo)

        def anotar(self, *a, _original=original, **kw):
            texto = kw.get("text", a[2] if len(a) > 2 else "")
            midiendo.append(bool(kw.get("dry_run")))
            try:
                resultado = _original(self, *a, **kw)
            finally:
                midiendo.pop()
            if texto and not kw.get("dry_run") and not any(midiendo):
                textos.append((texto.replace("\u00a0", " ").strip(), self.page_no()))
            return resultado

        monkeypatch.setattr(documento.marca.PdfMarca, metodo, anotar)
    return textos


def _modelo(escrito: list[tuple[str, int]], *planes: Any) -> list[str]:
    """Genera el modelo con esos planes y devuelve lo que dice."""
    documento.generar_modelo(
        mascotas=[
            {
                "nombre": "Toby",
                "especie": "Canino",
                "raza": "Criolla",
                "plan": "Mi Amigo Fiel",
                "valor_mensual": Decimal("69000"),
            }
        ],
        planes=[documento.plan_del_contrato(p) for p in planes],
        afiliacion={
            "ciudad": "Medellín",
            "periodicidad": "mensual",
            "valor_periodo": Decimal("69000"),
            "valor_mensual": Decimal("69000"),
        },
    )
    return [texto for texto, _ in escrito]


@pytest.mark.parametrize("codigo", ["colita_feliz", "mi_amigo_fiel", "amigos_por_siempre"])
def test_cada_beneficio_lleva_el_detalle_de_la_pagina_del_plan(escrito, codigo):
    plan = _plan(codigo)
    dibujado = _modelo(escrito, plan)
    todo = "\n".join(dibujado)
    for b in [*plan.beneficios, *plan.adicionales]:
        assert b.nombre in dibujado
        if b.detalle:
            assert b.detalle.rstrip(".") in todo, b.nombre


def test_dice_los_topes_las_esperas_y_lo_que_presta_un_tercero(escrito):
    dibujado = _modelo(escrito, _plan("mi_amigo_fiel"))
    assert "Desde los 30 días. Hasta $850.000 por episodio." in dibujado  # cirugia
    assert "Desde los 30 días. Hasta $350.000 por episodio." in dibujado  # examenes
    assert any(t.endswith("Para peludos de 9 años o más, desde los 90 días.") for t in dibujado)
    assert "Lo presta un tercero. TIMU no garantiza siempre su disponibilidad." in dibujado


def test_dice_el_copago_y_el_tope_como_la_pagina_del_plan(escrito):
    """La pagina del plan decia el copago y el contrato no (reproducido el 2026-12-30 con uno de
    $15.000, porque hoy ningun plan lo tiene)."""
    dibujado = _modelo(
        escrito,
        _plan(
            "mi_amigo_fiel",
            consulta_medica={"cobertura_pct": 50, "copago": Decimal(15000), "carencia_dias": 30},
            atencion_aliada={"tope_episodio": Decimal(850000)},
        ),
    )
    assert "50 %, con copago de $15.000" in dibujado
    assert "40 %, hasta $850.000 por episodio" in dibujado
    assert any(t.startswith("Desde los 30 días. A domicilio, en nuestra clínica") for t in dibujado)


def test_sin_tope_de_usos_no_dice_un_periodo_y_lo_que_no_espera_no_dice_desde_cuando(escrito):
    """«Sin tope de usos al año» ponia un periodo a lo que no lo tiene, y «Desde la afiliación» se
    repetia en los seis servicios, encima de una carencia que TIMU aun no ha dicho."""
    dibujado = _modelo(escrito, _plan("mi_amigo_fiel"))
    assert "Sin tope de usos" in dibujado
    assert not [t for t in dibujado if "Desde la afiliación" in t or "Sin tope de usos al" in t]


def test_lo_que_excluye_va_con_su_titulo_y_no_detras_de_no_cubre(escrito):
    """«No cubre: Excluye preexistencias. Los beneficios no se acumulan…» negaba dos veces y metia
    los topes en lo que no cubre."""
    dibujado = _modelo(escrito, _plan("mi_amigo_fiel"))
    titulo = dibujado.index("Exclusiones y límites")
    assert dibujado[titulo + 1].startswith("Excluye preexistencias.")
    assert not [t for t in dibujado if t.startswith("No cubre")]


def test_los_beneficios_van_en_el_orden_de_la_pagina_y_el_peludo_con_su_especie(escrito):
    dibujado = _modelo(escrito, _plan("mi_amigo_fiel"))
    servicios = [t for t in dibujado if t in NOMBRES.values()]
    assert servicios == sorted(NOMBRES.values())
    assert "Canino, Criolla" in dibujado


@pytest.mark.obligacion("6.5-07", parte="el contrato dice el periodo del cupo")
@pytest.mark.parametrize(
    ("empieza", "ano"),
    [
        ("enero", "Uno al año va de enero a diciembre, empiece cuando empiece la afiliación."),
        (
            "afiliacion",
            "Uno al año se cuenta desde el inicio del contrato, y otra vez en cada aniversario.",
        ),
    ],
)
def test_dice_como_se_cuentan_los_cupos(escrito, monkeypatch, empieza, ano):
    """Decia «1 al mes» y «4 al año», sin decir de que mes ni de que ano. El ano sale de la misma
    configuracion con que se cuenta, asi que la respuesta 11 de TIMU cambia las dos cosas."""
    monkeypatch.setattr(settings, "CUPO_ANUAL_EMPIEZA", empieza)
    dibujado = _modelo(escrito, _plan("mi_amigo_fiel"))
    titulo = dibujado.index("Cómo se cuentan los cupos")
    assert dibujado[titulo + 1 : titulo + 6] == [
        f"• Un cupo al mes es del mes calendario. {ano}",
        "• Cada cita gasta el cupo del mes o del año en que se hace, desde que se programa. Si se"
        " cancela, no lo gasta.",
        "• Lo que no se usa en su mes o en su año no pasa al siguiente.",
        "• La consulta médica es una sola del plan. Gasta el mismo cupo a domicilio, en nuestra"
        " clínica o en una clínica aliada.",
        "• Cuando un beneficio dice desde qué día aplica, los días se cuentan desde que el peludo"
        " entra al plan. Si no lo dice, se puede usar desde que entra.",
    ]


def test_sin_consulta_en_el_plan_no_habla_de_ella(escrito):
    plan = _plan("mi_amigo_fiel")
    plan.beneficios = [b for b in plan.beneficios if b.beneficio_codigo != "consulta_medica"]
    dibujado = _modelo(escrito, plan)
    assert "Cómo se cuentan los cupos" in dibujado
    assert not [t for t in dibujado if "La consulta médica es una sola" in t]


def test_los_cupos_se_explican_una_vez_aunque_haya_dos_planes(escrito):
    dibujado = _modelo(escrito, _plan("mi_amigo_fiel"), _plan("colita_feliz"))
    assert dibujado.count("Cómo se cuentan los cupos") == 1


def test_las_condiciones_dicen_lo_que_se_cobra_al_agregar_y_al_cambiar_de_plan():
    """Decia que el valor se recalcula «desde la siguiente cuota» y nada mas. Agregar un peludo
    desde el portal pidio $27.145 en el momento, y un cambio de plan cargo $53.790 (reproducido el
    2026-12-30; `test_cotiza_el_valor_nuevo_y_lo_que_queda_del_periodo`, test_altas.py, y
    `test_subir_de_plan_cobra_prorrateo` y `test_bajar_de_plan_deja_saldo_a_favor`,
    test_planes.py)."""
    [condicion] = [c for c in documento.CONDICIONES if c.startswith("Cada peludo paga")]
    assert condicion == (
        "Cada peludo paga la tarifa de su plan según el número de peludos afiliados. Si se agrega o"
        " se retira uno, el valor de todos se recalcula desde la siguiente cuota. Al agregarlo"
        " desde el portal se paga además, en ese momento, la diferencia de lo que queda del periodo"
        " en curso. Al cambiar uno de plan, se cobra o se abona la diferencia de lo que queda del"
        " periodo. El precio por pago trimestral, semestral o anual aplica solo con un peludo."
    )


def test_el_contrato_dice_que_no_se_actualiza_y_donde_esta_lo_vigente(escrito):
    dibujado = _modelo(escrito, _plan("mi_amigo_fiel"))
    assert (
        "6. El contrato dice cómo queda la afiliación el día de su fecha. Si después entra o sale"
        " un peludo, o uno cambia de plan, el contrato no se actualiza. El plan y el valor de cada"
        " peludo al día están en el portal."
    ) in dibujado


def test_de_la_aceptacion_dice_lo_que_siempre_se_guarda(escrito):
    """IB-54. Decia que queda con «los datos de la sesión», y una afiliacion asistida no los tiene:
    guarda su fecha y su medio, como la de la web."""
    dibujado = _modelo(escrito, _plan("mi_amigo_fiel"))
    assert (
        f"Versión {documento.TERMINOS_VERSION} de las condiciones. La aceptación queda registrada"
        " en la plataforma con su fecha y su medio."
    ) in dibujado


def test_un_nombre_largo_baja_de_linea_y_no_pisa_la_columna_de_al_lado():
    """Administracion escribe el nombre de un beneficio adicional, de hasta 160 caracteres."""
    marca = documento.marca
    alturas = []
    for nombre in ("Cirugía", "Desparasitante externo para perros de razas grandes " * 3):
        pdf = marca.PdfMarca()
        pdf.add_page()
        marca.tabla_con_detalle(
            pdf, "B", ("Beneficio", "Cubre"), [((nombre, "40 %"), None)], (60, 40)
        )
        alturas.append(pdf.get_y())
    assert alturas[1] > alturas[0] + 5


def test_un_titulo_no_se_queda_solo_al_final_de_la_pagina(escrito):
    """El titulo, la cabecera y la primera fila van juntos. En el boceto, «Beneficios adicionales»
    se quedaba al pie de la primera pagina y su primera fila empezaba la segunda."""
    marca = documento.marca
    for usado in range(40, 250, 3):
        escrito.clear()
        pdf = marca.PdfMarca()
        pdf.add_page()
        pdf.set_y(usado)
        detalle = "Desde los 30 días. " * 12
        marca.tabla_con_detalle(
            pdf, "Beneficios", ("Servicio", "Cubre"), [(("Cirugía", "40 %"), detalle)], (66, 34)
        )
        paginas = dict(escrito)
        juntos = {paginas[t] for t in ("Beneficios", "Servicio", "Cirugía", detalle.strip())}
        assert len(juntos) == 1, usado


async def test_el_contrato_de_una_familia_dice_la_especie_por_su_nombre(
    db, escrito, almacenamiento
):
    """Decia «canino Criolla», con el codigo del catalogo. Un documento de la familia dice las cosas
    en palabras, y el modelo ya lo hacia."""
    familia, contrato = await fabricas.afiliada(db, hoy())
    familia.mascotas[0].raza = "Criolla"
    await db.flush()
    linea = (await db.run_sync(contratos.lineas, contrato))[0]
    plan = await db.run_sync(planes.obtener, linea.plan_id)
    await db.run_sync(lambda s: afiliaciones._documento(s, contrato, familia, [plan]))
    dicho = [texto for texto, _ in escrito]
    assert "Canino, Criolla" in dicho and not [t for t in dicho if t.startswith("canino")]
    assert contrato.documento_archivo_id is not None
