"""DEU-24 Los documentos que recibe la familia llevan la marca de TIMU, como el carnet: las
fuentes de la marca (las base del PDF son latin-1 y estropean las tildes) y lo que dicen en
palabras, nunca un codigo del sistema ni «ilimitado»."""

from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from app.modules.afiliaciones import documento as contrato
from app.modules.cartera.periodos import nombre_cuota, nombre_medio
from app.modules.clinica import documento as formula
from app.modules.portal import documento as comprobante

pytestmark = pytest.mark.unit


def _con_la_marca(pdf: bytes) -> None:
    assert pdf.startswith(b"%PDF")
    assert b"Inter" in pdf and b"GeosansLight" in pdf
    assert b"Helvetica" not in pdf


def test_el_contrato_lleva_la_marca():
    _con_la_marca(
        contrato.generar_contrato(
            numero="AFI-1",
            fecha=date(2026, 11, 15),
            familia={
                "titular_nombre": "Ana Ruiz",
                "tipo_documento": "CC",
                "documento": "1020304050",
                "telefono": "+573001112233",
                "email": "ana@example.com",
                "direccion": "Calle 10 # 20-30",
                "ciudad": "Medellín",
            },
            mascotas=[
                {
                    "nombre": "Luna",
                    "especie": "canino",
                    "raza": "Criolla",
                    "plan": "Mi Amigo Fiel",
                    "valor_mensual": Decimal("69000"),
                }
            ],
            planes=[
                {
                    "nombre": "Mi Amigo Fiel",
                    "color": "verde",
                    "beneficios": [
                        {
                            "tipo_servicio": "Consulta domiciliaria",
                            "cupo": None,
                            "periodo_cupo": "mensual",
                            "cobertura_pct": 100,
                        }
                    ],
                }
            ],
            contrato={
                "periodicidad": "mensual",
                "valor_periodo": Decimal("69000"),
                "valor_mensual": Decimal("69000"),
                "dia_corte": 5,
                "fecha_inicio": date(2026, 11, 15),
                "fecha_renovacion": date(2027, 11, 15),
            },
        )
    )


def test_el_modelo_del_contrato_dice_lo_elegido_y_las_condiciones_del_plan(monkeypatch):
    """R3-PUB-02: antes de pagar, sin datos de la familia; con la carencia y lo que no cubre
    cada plan, como el contrato que se firma."""
    dicho: list[str] = []
    parrafo = contrato.marca.parrafo
    monkeypatch.setattr(
        contrato.marca,
        "parrafo",
        lambda pdf, texto, **kw: (dicho.append(texto), parrafo(pdf, texto, **kw))[1],
    )
    pdf = contrato.generar_modelo(
        mascotas=[
            {
                "nombre": "Toby",
                "especie": "Canino",
                "plan": "Mi Amigo Fiel",
                "valor_mensual": Decimal("69000"),
            }
        ],
        planes=[
            {
                "nombre": "Mi Amigo Fiel",
                "color": "verde",
                "carencia": "Sin periodo de carencia.",
                "exclusiones": "Excluye preexistencias.",
                "beneficios": [
                    {
                        "tipo_servicio": "Consulta domiciliaria",
                        "cupo": 1,
                        "periodo_cupo": "mensual",
                        "cobertura_pct": 100,
                    }
                ],
            }
        ],
        afiliacion={
            "ciudad": "Medellín",
            "periodicidad": "trimestral",
            "valor_periodo": Decimal("207000"),
            "valor_mensual": Decimal("69000"),
        },
    )
    _con_la_marca(pdf)
    assert (
        "Carencia: Sin periodo de carencia." in dicho
        and "No cubre: Excluye preexistencias." in dicho
    )
    assert any(t.startswith("Los datos del titular") for t in dicho)


def test_el_modelo_dice_que_el_plan_empieza_al_aprobarse_la_afiliacion(monkeypatch):
    """IB-55 e IB-56 (unidad 8d-3, textos decididos con el usuario el 2026-12-16). En el registro
    en linea el contrato se crea cuando Comercial aprueba la afiliacion, con inicio ese dia, no al
    aprobarse el pago. Y no hay firma sino una aceptacion registrada: el contrato los lleva si se
    aprueba, y queda en el portal. Los textos cambian, asi que cambia la version de las condiciones
    (decidido con el usuario el 2026-12-17)."""
    dicho: list[str] = []
    pares: list[tuple[str, str]] = []
    parrafo, datos = contrato.marca.parrafo, contrato.marca.datos
    monkeypatch.setattr(
        contrato.marca,
        "parrafo",
        lambda pdf, texto, **kw: (dicho.append(texto), parrafo(pdf, texto, **kw))[1],
    )
    monkeypatch.setattr(
        contrato.marca, "datos", lambda pdf, p, **kw: (pares.extend(p), datos(pdf, p, **kw))[1]
    )
    contrato.generar_modelo(
        mascotas=[],
        planes=[],
        afiliacion={
            "ciudad": "Medellín",
            "periodicidad": "mensual",
            "valor_periodo": Decimal("69000"),
            "valor_mensual": Decimal("69000"),
        },
    )
    assert ("Inicio", "Al aprobarse la afiliación, después del pago y de completar los datos.") in (
        pares
    )
    assert (
        "Los datos del titular y la dirección se completan después del pago; si se aprueba la"
        " afiliación, el contrato los lleva, con su número y sus fechas, y queda en el portal."
    ) in dicho
    assert not any("firmado" in t for t in dicho)
    assert contrato.TERMINOS_VERSION == "2026-12-17-provisional"


def test_los_datos_de_un_pdf_van_a_la_izquierda(monkeypatch):
    """Justificado, un valor largo en una columna estrecha abria huecos entre las palabras (el
    «Inicio» del modelo del contrato, unidad 8d-3, 2026-12-17)."""
    pdf = contrato.marca.PdfMarca()
    pdf.add_page()
    alineados: list[str] = []
    multi_cell = pdf.multi_cell
    monkeypatch.setattr(
        pdf,
        "multi_cell",
        lambda *a, **kw: (alineados.append(kw.get("align", "J")), multi_cell(*a, **kw))[1],
    )
    contrato.marca.datos(pdf, [("Inicio", "Al aprobarse la afiliación, después del pago")], 3)
    assert alineados == ["L"]


def test_el_telefono_del_contrato_va_en_grupos():
    assert contrato._telefono("+573001112233") == "+57 300 111 2233"
    assert contrato._telefono("+12025550123") == "+12025550123"


def test_el_cupo_se_dice_de_frente_sin_ilimitado():
    assert contrato._cupo({"cupo": None, "periodo_cupo": "mensual"}) == "Sin tope de usos al mes"
    assert contrato._cupo({"cupo": 2, "periodo_cupo": "anual"}) == "2 al año"


def test_la_formula_lleva_la_marca():
    _con_la_marca(
        formula.generar_formula(
            fecha=date(2026, 11, 15),
            mascota={"nombre": "Luna", "especie": "canino", "peso_kg": 12.5},
            titular="Ana Ruiz",
            profesional="Valentina Gómez",
            diagnostico="Otitis externa",
            items=[{"medicamento": "Otomax", "dosis": "5 gotas", "frecuencia": "cada 12 horas"}],
            indicaciones="Limpiar el oído antes de aplicar.",
        )
    )


def test_el_comprobante_lleva_la_marca():
    _con_la_marca(
        comprobante.generar_comprobante(
            familia={"titular": "Ana Ruiz", "documento": "1020304050"},
            pago={
                "referencia": "WEB-1",
                "fecha": datetime(2026, 11, 15, 15, 30, tzinfo=UTC),
                "medio": "CARD",
                "valor": Decimal("69000"),
            },
            aplicaciones=[("Cuota de noviembre de 2026", Decimal("69000"))],
        )
    )


def test_el_comprobante_nombra_la_cuota_por_su_mes_y_el_medio_en_palabras():
    assert nombre_cuota("2026-10", 1) == "Cuota de octubre de 2026"
    assert nombre_cuota("2027-01", 3) == "Cuota de enero a marzo de 2027"
    assert nombre_cuota("2026-11", 3) == "Cuota de noviembre de 2026 a enero de 2027"
    assert nombre_cuota("2026-10", 1, "ajuste", "Ajuste por cambio de plan") == (
        "Ajuste por cambio de plan"
    )
    assert nombre_medio("CARD") == "Tarjeta"
    assert nombre_medio("consignacion") == "Consignación"
    assert nombre_medio("algo_nuevo") == "algo_nuevo"


def test_el_contrato_dice_tope_carencia_y_adicionales_como_el_catalogo(monkeypatch):
    """R3-PUB-04: lo que el contrato dice de cada beneficio es lo que lee la portada."""
    filas: list[tuple[str, ...]] = []
    tabla = contrato.marca.tabla
    monkeypatch.setattr(
        contrato.marca,
        "tabla",
        lambda pdf, cabeza, datos, anchos: (filas.extend(datos), tabla(pdf, cabeza, datos, anchos))[
            1
        ],
    )
    pdf = contrato.generar_modelo(
        mascotas=[
            {
                "nombre": "Luna",
                "especie": "Canino",
                "plan": "Mi Amigo Fiel",
                "valor_mensual": Decimal("69000"),
            }
        ],
        planes=[
            {
                "nombre": "Mi Amigo Fiel",
                "color": "naranja",
                "beneficios": [
                    {
                        "tipo_servicio": "Cirugía",
                        "cupo": None,
                        "periodo_cupo": "anual",
                        "cobertura_pct": 40,
                        "tope_episodio": Decimal("850000"),
                        "carencia_dias": 30,
                    }
                ],
                "adicionales": [
                    {
                        "nombre": "Servicio fúnebre",
                        "cubre": "100 %",
                        "carencia_dias": None,
                        "tercero": False,
                    },
                    {"nombre": "Peluquería", "cubre": "30 %", "carencia_dias": 1, "tercero": True},
                ],
            }
        ],
        afiliacion={
            "ciudad": "Medellín",
            "periodicidad": "mensual",
            "valor_periodo": Decimal("69000"),
            "valor_mensual": Decimal("69000"),
        },
    )
    _con_la_marca(pdf)
    assert (
        "Cirugía",
        "Sin tope de usos al año",
        "40 % · hasta $850.000 por episodio",
        "Desde los 30 días",
    ) in filas
    assert ("Servicio fúnebre", "100 %", "Desde la afiliación") in filas
    assert ("Peluquería (lo presta un tercero)", "30 %", "Desde las 24 horas") in filas


@pytest.mark.obligacion("6.2-06")
@pytest.mark.obligacion("6.23-08", parte="congelada, sin orientacion ni remisiones")
def test_las_condiciones_dicen_la_espera_para_reactivar_y_que_en_pausa_no_hay_nada():
    """Respuestas 47, 48 y 59 de TIMU: cinco dias de gracia con todo el plan, congelada sin ningun
    servicio, la cobertura 24 horas habiles despues de confirmado el pago y la cancelacion a los
    treinta dias. Las condiciones decian que al pagar la afiliacion se reactivaba sola; la version
    cambia para que cada aceptacion quede atada al texto que leyo."""
    texto = " ".join(contrato.CONDICIONES)
    assert "se reactiva automáticamente" not in texto
    assert "cinco días calendario de gracia con todos los servicios del plan" in texto
    assert "no hay ningún servicio del plan" in texto
    assert "la cobertura vuelve 24 horas hábiles después" in texto
    assert "A los treinta días calendario sin pago, el plan se cancela." in texto
    assert contrato.TERMINOS_VERSION == "2026-12-17-provisional"


_ATENCION = (
    "En Girardota no tenemos atención a domicilio: lo que tu plan da en casa se atien"
    "de en una veterinaria cerca de ti, por reembolso. Antes de ir, escríbenos para autorizarlo."
)


@pytest.mark.obligacion("6.5-06", parte="la atención según el municipio")
def test_el_contrato_y_su_modelo_dicen_como_es_la_atencion_en_casa(monkeypatch):
    """Decidido con el usuario el 2026-12-06 (D6): el contrato es la promesa mas fuerte, y a una
    familia de Girardota le listaba «Consulta domiciliaria» sin mas. Dice, con el texto del
    portal, como es la atencion en casa en su municipio; donde se va a domicilio, nada."""
    dicho: list[str] = []
    parrafo = contrato.marca.parrafo
    monkeypatch.setattr(
        contrato.marca,
        "parrafo",
        lambda pdf, texto, **kw: (dicho.append(texto), parrafo(pdf, texto, **kw))[1],
    )
    peludos = [
        {"nombre": "Toby", "especie": "Canino", "plan": "Fiel", "valor_mensual": Decimal("1")}
    ]
    planes = [{"nombre": "Fiel", "color": "verde", "beneficios": []}]
    contrato.generar_modelo(
        mascotas=peludos,
        planes=planes,
        afiliacion={
            "ciudad": "Girardota",
            "periodicidad": "mensual",
            "valor_periodo": Decimal("1"),
            "valor_mensual": Decimal("1"),
        },
        atencion_en_casa=_ATENCION,
    )
    assert _ATENCION in dicho
    dicho.clear()
    contrato.generar_contrato(
        numero="AFI-2",
        fecha=date(2026, 12, 6),
        familia={
            "titular_nombre": "Ana Ruiz",
            "tipo_documento": "CC",
            "documento": "1",
            "telefono": "+573001112233",
            "ciudad": "Girardota",
        },
        mascotas=peludos,
        planes=planes,
        contrato={
            "periodicidad": "mensual",
            "valor_periodo": Decimal("1"),
            "valor_mensual": Decimal("1"),
            "dia_corte": 5,
            "fecha_inicio": date(2026, 12, 6),
            "fecha_renovacion": date(2027, 12, 6),
        },
        atencion_en_casa=_ATENCION,
    )
    assert _ATENCION in dicho
