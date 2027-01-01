"""6.12 Contrato de afiliacion en PDF con los datos reales de la familia y la marca de
TIMU (como el carnet).

El texto de las condiciones generales es provisional: TIMU debe entregar el texto legal
aprobado, que se versiona en TERMINOS_VERSION para que cada aceptacion quede atada a una
version concreta.
"""

from datetime import date
from typing import Any

from app.core import marca_pdf as marca
from app.modules.cartera.periodos import formato_cop
from app.modules.planes.models import Plan
from app.modules.planes.service import en_frases, texto_carencia, texto_cubre, texto_cupo

# 2026-12-17: el modelo dice que el plan empieza al aprobarse la afiliacion y que el contrato se
# genera si se aprueba, sin firma (IB-55 e IB-56, unidad 8d-3, decidido con el usuario).
# 2027-01-01: los topes, el copago y el detalle de cada beneficio (unidad 13, parte 4).
TERMINOS_VERSION = "2027-01-01-provisional"

CONDICIONES = [
    "El plan cubre los servicios y beneficios descritos para cada tipo de atención, con los "
    "cupos indicados, durante la vigencia del contrato.",
    # Respuestas 47, 48 y 59 de TIMU (2026-12-02 y 2026-12-04, unidad 64). Los dias de gracia y de
    # la cancelacion los edita Administracion en las reglas: si los cambia, este texto cambia de
    # version (decidido con el usuario el 2026-12-05).
    "La cuota se paga, según la periodicidad elegida, a más tardar en la fecha de corte. Si no "
    "se paga, hay cinco días calendario de gracia con todos los servicios del plan; desde el "
    "sexto, la afiliación se congela y, mientras esté congelada, no hay ningún servicio del plan. "
    "Al confirmarse el pago, la cobertura vuelve 24 horas hábiles después (sábados, domingos y "
    "festivos no son hábiles). A los treinta días calendario sin pago, el plan se cancela.",
    "El contrato tiene vigencia de un año y se renueva previa gestión con la familia.",
    "Cada peludo paga la tarifa de su plan según el número de peludos afiliados. Si se agregan "
    "o se retiran peludos, el valor se recalcula desde la siguiente cuota. El precio por pago "
    "trimestral, semestral o anual aplica solo con un peludo.",
    "Los datos personales se tratan conforme a la política de tratamiento de datos de TIMU "
    "(Ley 1581 de 2012).",
]


def _telefono(e164: str) -> str:
    """«+57 300 111 2233», como lo escribe el panel: un celular colombiano en grupos."""
    if len(e164) == 13 and e164.startswith("+57"):
        return f"+57 {e164[3:6]} {e164[6:9]} {e164[9:]}"
    return e164


def plan_del_contrato(plan: Plan) -> dict[str, Any]:
    """Lo que el contrato dice de un plan: lo mismo que su pagina, con sus palabras y en su orden
    (R3-PUB-04). El detalle de cada beneficio lleva lo que lo limita (topes, dias de espera, quien
    lo presta): sin el, el contrato prometia mas que la pagina (unidad 13, parte 4)."""
    return {
        "nombre": plan.nombre,
        "color": plan.color,
        "carencia": plan.carencia,
        "exclusiones": plan.exclusiones,
        "beneficios": [
            {
                "nombre": b.nombre,
                "cupo": texto_cupo(b),
                "cubre": texto_cubre(b),
                "detalle": en_frases(texto_carencia(b.carencia_dias), b.detalle),
            }
            for b in sorted(plan.beneficios, key=lambda b: b.nombre)
        ],
        "adicionales": [
            {
                "nombre": a.nombre,
                "cubre": a.cubre,
                "detalle": en_frases(
                    "Lo presta un tercero" if a.tercero else None,
                    texto_carencia(a.carencia_dias),
                    a.detalle,
                ),
            }
            for a in plan.adicionales
        ],
    }


def generar_contrato(
    *,
    numero: str,
    fecha: date,
    familia: dict[str, Any],
    mascotas: list[dict[str, Any]],
    planes: list[dict[str, Any]],
    contrato: dict[str, Any],
    atencion_en_casa: str | None = None,
) -> bytes:
    """`mascotas`: nombre, especie, raza, plan y valor_mensual de cada peludo. `planes`: cada plan
    contratado, como lo da `plan_del_contrato`.
    `atencion_en_casa`: como es en el municipio de la familia, si no es a domicilio (unidad 70)."""
    pdf = marca.PdfMarca()
    pdf.set_title(f"Contrato de afiliación {numero}")
    pdf.set_author("TIMU")
    pdf.add_page()
    marca.cabecera(pdf, "Contrato de afiliación", f"N.º {numero} · {fecha:%d/%m/%Y}")

    marca.titulo_seccion(pdf, "Titular")
    marca.datos(
        pdf,
        [
            ("Nombre", familia["titular_nombre"]),
            ("Documento", f"{familia['tipo_documento']} {familia['documento']}"),
            ("Teléfono", _telefono(familia["telefono"])),
            ("Correo", familia.get("email") or "—"),
            ("Dirección", familia.get("direccion") or "—"),
            ("Ciudad", familia["ciudad"]),
        ],
        columnas=3,
    )
    marca.titulo_seccion(pdf, "Afiliación")
    marca.datos(
        pdf,
        [
            ("Forma de pago", str(contrato["periodicidad"]).capitalize()),
            ("Valor de cada cuota", formato_cop(contrato["valor_periodo"])),
            ("Valor mensual", formato_cop(contrato["valor_mensual"])),
            ("Día de corte", str(contrato["dia_corte"])),
            ("Inicio", f"{contrato['fecha_inicio']:%d/%m/%Y}"),
            ("Renovación", f"{contrato['fecha_renovacion']:%d/%m/%Y}"),
        ],
        columnas=3,
    )
    _peludos_planes_y_condiciones(pdf, mascotas, planes, atencion_en_casa)
    return bytes(pdf.output())


def _peludos_planes_y_condiciones(
    pdf: marca.PdfMarca,
    mascotas: list[dict[str, Any]],
    planes: list[dict[str, Any]],
    atencion_en_casa: str | None = None,
) -> None:
    """Lo que comparten el contrato y su modelo: los peludos, lo que cubre cada plan con sus
    condiciones y las condiciones generales con su version."""
    marca.titulo_seccion(pdf, "Peludos afiliados")
    marca.tabla(
        pdf,
        ("Peludo", "Especie y raza", "Plan", "Valor mensual"),
        [
            (
                m["nombre"],
                ", ".join(filter(None, (m["especie"], m.get("raza")))),
                m["plan"],
                formato_cop(m["valor_mensual"]),
            )
            for m in mascotas
        ],
        (25, 30, 25, 20),
    )
    for plan in planes:
        if plan["beneficios"]:
            marca.tabla_con_detalle(
                pdf,
                f"Beneficios de {plan['nombre']}",
                ("Servicio", "Cupo", "Cubre"),
                [((b["nombre"], b["cupo"], b["cubre"]), b["detalle"]) for b in plan["beneficios"]],
                (38, 22, 40),
                marca.COLOR_PLAN.get(plan["color"], marca.MARINO),
            )
        if plan["adicionales"]:
            marca.tabla_con_detalle(
                pdf,
                f"Beneficios adicionales de {plan['nombre']}",
                ("Beneficio", "Cubre"),
                [((a["nombre"], a["cubre"]), a["detalle"]) for a in plan["adicionales"]],
                (60, 40),
            )
        # Las condiciones del plan que el registro dijo de frente (R3-PUB-02), si TIMU las escribio.
        for titulo, texto in (
            ("Carencia", plan["carencia"]),
            ("Exclusiones y límites", plan["exclusiones"]),
        ):
            if texto:
                marca.nota(pdf, titulo, texto)
    # 6.5 Respuesta 63 (unidad 70, D6): donde no se va a domicilio, lo que el plan da en casa no
    # se presta alli; se dice con el texto del portal.
    if atencion_en_casa:
        marca.titulo_seccion(pdf, "Atención en casa")
        marca.parrafo(pdf, atencion_en_casa)
    marca.titulo_seccion(pdf, "Condiciones generales")
    for i, condicion in enumerate(CONDICIONES, start=1):
        marca.parrafo(pdf, f"{i}. {condicion}")
    pdf.ln(2)
    marca.parrafo(
        pdf,
        f"Versión de las condiciones: {TERMINOS_VERSION}. La aceptación queda registrada en la "
        "plataforma con su fecha, el medio y los datos de la sesión.",
        tamano=8,
        color=marca.SUAVE,
    )


def generar_modelo(
    *,
    mascotas: list[dict[str, Any]],
    planes: list[dict[str, Any]],
    afiliacion: dict[str, Any],
    atencion_en_casa: str | None = None,
) -> bytes:
    """El contrato antes de pagar (R3-PUB-02): lo que la familia eligio, con las mismas
    condiciones que firmara, y sin sus datos, que se piden despues del pago. Asi acepta un
    documento que puede leer."""
    pdf = marca.PdfMarca()
    pdf.set_title("Modelo del contrato de afiliación")
    pdf.set_author("TIMU")
    pdf.add_page()
    marca.cabecera(pdf, "Modelo del contrato de afiliación", "Con los planes que elegiste")
    marca.titulo_seccion(pdf, "Titular")
    marca.parrafo(
        pdf,
        "Los datos del titular y la dirección se completan después del pago; si se aprueba la "
        "afiliación, el contrato los lleva, con su número y sus fechas, y queda en el portal.",
    )
    marca.titulo_seccion(pdf, "Afiliación")
    marca.datos(
        pdf,
        [
            ("Ciudad", afiliacion["ciudad"]),
            ("Forma de pago", str(afiliacion["periodicidad"]).capitalize()),
            ("Valor de cada cuota", formato_cop(afiliacion["valor_periodo"])),
            ("Valor mensual", formato_cop(afiliacion["valor_mensual"])),
            ("Inicio", "Al aprobarse la afiliación, después del pago y de completar los datos."),
            ("Vigencia", "Un año"),
        ],
        columnas=3,
    )
    _peludos_planes_y_condiciones(pdf, mascotas, planes, atencion_en_casa)
    return bytes(pdf.output())
