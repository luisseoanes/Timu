"""6.3 Planes: catalogo de planes y beneficios, y recomendacion.

Lo que vive en el contrato (vigencia, cupo de mascotas, valor, cambio de plan) es de
`cartera.contratos`: planes no conoce los contratos.
"""

from dataclasses import dataclass
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.enums import MESES_PERIODICIDAD, Periodicidad
from app.core.errores import Conflicto, NoEncontrado, ReglaNegocio
from app.modules.catalogos.models import TipoBeneficio, TipoServicioCatalogo
from app.modules.planes.models import (
    Beneficio,
    BeneficioAdicional,
    CiudadPlan,
    Plan,
    TarifaPeriodicidad,
    TarifaPlan,
)
from app.modules.reglas import service as reglas
from app.modules.reglas.contextos import LosPeludos, PlanRecomendacion


def obtener(db: Session, plan_id: UUID) -> Plan:
    plan = db.get(Plan, plan_id)
    if plan is None:
        raise NoEncontrado("Plan no encontrado")
    return plan


DETALLE = ("beneficios", "adicionales", "ciudades", "tarifas", "tarifas_periodicidad")


def con_detalle(db: Session, plan: Plan) -> Plan:
    """Recarga las colecciones que muestra la respuesta. El router serializa fuera de la
    sesion sincrona, donde una coleccion caducada ya no se puede cargar."""
    db.refresh(plan, list(DETALLE))
    return plan


def por_codigo(db: Session, codigo: str) -> Plan:
    plan = db.scalar(select(Plan).where(Plan.codigo == codigo))
    if plan is None:
        raise NoEncontrado(f"Plan {codigo} no encontrado")
    return plan


def crear(db: Session, datos: dict[str, Any]) -> Plan:
    if db.scalar(
        select(Plan.id).where((Plan.codigo == datos["codigo"]) | (Plan.nombre == datos["nombre"]))
    ):
        raise Conflicto("Ya existe un plan con ese codigo o nombre")
    beneficios = datos.pop("beneficios", [])
    tarifas = datos.pop("tarifas")
    periodicidad = datos.pop("tarifas_periodicidad", {})
    ciudades = datos.pop("ciudades")
    # Sin beneficios no cubre nada: nace sin venderse (unidad 13, parte 3).
    plan = Plan(**datos, activo=bool(beneficios))
    plan.beneficios = [Beneficio(**b) for b in beneficios]
    db.add(plan)
    db.flush()
    reemplazar_tarifas(db, plan, tarifas, periodicidad)
    fijar_ciudades(db, plan, ciudades)
    return plan


def actualizar(db: Session, plan: Plan, cambios: dict[str, Any]) -> Plan:
    """Nombre, descripcion, color, condiciones y si se vende. Uno sin beneficios no se activa,
    porque no cubriria nada (unidad 13, decidido con el usuario el 2026-12-25)."""
    if cambios.get("activo") and not _con_turno(db, plan).beneficios:
        raise ReglaNegocio(
            "El plan no tiene beneficios, así que no cubriría nada. Agrégale al menos uno antes de"
            " activarlo."
        )
    for campo, valor in cambios.items():
        setattr(plan, campo, valor)
    db.flush()
    return con_detalle(db, plan)


def _con_turno(db: Session, plan: Plan) -> Plan:
    """El plan bloqueado y como esta ahora: activarlo y quitarle el ultimo beneficio a la vez lo
    dejaban activo y vacio. La base no lo impide, porque son dos tablas."""
    db.flush()  # releerlo descarta lo que no se haya escrito
    db.refresh(plan, ["activo", "beneficios"], with_for_update={"of": Plan})
    return plan


# --- 6.2 / 6.3 Tarifas y disponibilidad -------------------------------------------------------

# Una familia afilia como maximo 10 peludos; desde 4 todos pagan la tarifa de 4.
MAX_PELUDOS = 10
PELUDOS_CON_DESCUENTO = 4


def reemplazar_tarifas(
    db: Session, plan: Plan, tarifas: list[Decimal], periodicidad: dict[str, Decimal | None]
) -> Plan:
    """Las cuatro tarifas por numero de peludos (de 1 a 4) y el precio de cada periodo largo
    para un peludo; `None` retira ese descuento. Se actualiza en su sitio: la bitacora guarda
    el valor anterior y nada se borra."""
    if len(tarifas) != PELUDOS_CON_DESCUENTO:
        raise ReglaNegocio(f"Un plan lleva {PELUDOS_CON_DESCUENTO} tarifas: de 1 a 4 peludos")
    existentes = {
        t.peludos: t for t in db.scalars(select(TarifaPlan).where(TarifaPlan.plan_id == plan.id))
    }
    for peludos, valor in enumerate(tarifas, start=1):
        if peludos in existentes:
            existentes[peludos].valor = valor
        else:
            db.add(TarifaPlan(plan_id=plan.id, peludos=peludos, valor=valor))
    largas = {
        t.periodicidad: t
        for t in db.scalars(select(TarifaPeriodicidad).where(TarifaPeriodicidad.plan_id == plan.id))
    }
    for nombre, precio in periodicidad.items():
        if nombre == Periodicidad.MENSUAL:
            raise ReglaNegocio("El mensual sale de las tarifas por numero de peludos")
        actual = largas.get(nombre)
        if precio is None:
            if actual is not None:
                actual.activa = False
        elif actual is None:
            db.add(TarifaPeriodicidad(plan_id=plan.id, periodicidad=nombre, valor=precio))
        else:
            actual.valor, actual.activa = precio, True
    db.flush()
    con_detalle(db, plan)
    return plan


def fijar_ciudades(db: Session, plan: Plan, ciudades: list[str]) -> Plan:
    """Ciudades donde se vende el plan. La que sale queda inactiva; la que vuelve, activa."""
    if not ciudades:
        raise ReglaNegocio("Un plan se vende al menos en una ciudad")
    actuales = {
        c.ciudad: c for c in db.scalars(select(CiudadPlan).where(CiudadPlan.plan_id == plan.id))
    }
    for nombre, fila in actuales.items():
        fila.activa = nombre in ciudades
    for nombre in set(ciudades) - set(actuales):
        db.add(CiudadPlan(plan_id=plan.id, ciudad=nombre))
    db.flush()
    con_detalle(db, plan)
    return plan


def tarifa(plan: Plan, peludos: int = 1) -> Decimal | None:
    """Lo que paga al mes cada peludo del plan con `peludos` en la afiliacion (desde 4, la
    de 4). Con 1 es el precio de lista del plan."""
    de = min(peludos, PELUDOS_CON_DESCUENTO)
    return next((Decimal(t.valor) for t in plan.tarifas if t.peludos == de), None)


def disponible_en(plan: Plan, ciudad: str) -> bool:
    return any(c.ciudad == ciudad for c in plan.ciudades)


@dataclass
class PeludoCotizado:
    especie: str
    plan: Plan
    valor_mensual: Decimal


@dataclass
class Cotizacion:
    """Lo que paga una afiliacion. `valor_periodo` es lo que cobra cada cuota; con un solo
    peludo y un periodo largo con precio propio, es ese precio (`descuento`)."""

    ciudad: str
    periodicidad: str
    meses: int
    tarifa_de: int  # numero de peludos cuya tarifa se aplica (de 1 a 4)
    peludos: list[PeludoCotizado]
    valor_mensual: Decimal
    valor_periodo: Decimal
    descuento: bool

    @property
    def ahorro(self) -> Decimal:
        return self.valor_mensual * self.meses - self.valor_periodo


def cotizar(
    db: Session,
    ciudad: str,
    peludos: list[tuple[str, UUID]],
    periodicidad: str,
    *,
    validar: set[int] | None = None,
) -> Cotizacion:
    """6.2 / 6.3 Unico calculo del precio de una afiliacion: `peludos` es (especie, plan) de
    cada uno. Cada peludo paga la tarifa de su plan para el numero total de peludos, esten o
    no en el mismo plan (con 4 o mas, la de 4). El descuento por periodo largo solo existe
    con un peludo y no se acumula con el de cantidad: con dos o mas, el mensual por meses.

    `validar` son las posiciones de los peludos cuyo plan debe venderse en la ciudad y
    cubrir su especie (todas si no se dice). Al recalcular un contrato solo se valida el
    peludo que entra o cambia de plan: que un plan deje de venderse en una ciudad no puede
    impedir retirar a otro peludo."""
    if not peludos:
        raise ReglaNegocio("La afiliacion necesita al menos un peludo")
    if len(peludos) > MAX_PELUDOS:
        raise ReglaNegocio(f"Una familia afilia como maximo {MAX_PELUDOS} peludos")
    meses = MESES_PERIODICIDAD[periodicidad]
    tarifa_de = min(len(peludos), PELUDOS_CON_DESCUENTO)
    cotizados: list[PeludoCotizado] = []
    for posicion, (especie, plan_id) in enumerate(peludos):
        plan = obtener(db, plan_id)
        if validar is None or posicion in validar:
            validar_para_familia(plan, ciudad, [especie])
        tarifa = next((t for t in plan.tarifas if t.peludos == tarifa_de), None)
        if tarifa is None:
            raise ReglaNegocio(f"El plan {plan.nombre} no tiene tarifa para {tarifa_de} peludos")
        cotizados.append(PeludoCotizado(especie, plan, Decimal(tarifa.valor)))
    valor_mensual = sum((p.valor_mensual for p in cotizados), Decimal(0))
    valor_periodo = valor_mensual * meses
    descuento = False
    if len(cotizados) == 1 and periodicidad != Periodicidad.MENSUAL:
        largo = next(
            (t for t in cotizados[0].plan.tarifas_periodicidad if t.periodicidad == periodicidad),
            None,
        )
        if largo is not None:
            valor_periodo, descuento = Decimal(largo.valor), True
    return Cotizacion(
        ciudad, periodicidad, meses, tarifa_de, cotizados, valor_mensual, valor_periodo, descuento
    )


def reemplazar_beneficios(db: Session, plan: Plan, beneficios: list[dict[str, Any]]) -> Plan:
    """Los beneficios vigentes pasan a inactivos y se crean los nuevos: nada se borra. Un plan
    activo no se queda sin ninguno."""
    _con_turno(db, plan)
    if plan.activo and not beneficios:
        raise ReglaNegocio(
            "Un plan activo necesita al menos un beneficio. Desactívalo antes de quitarle todos."
        )
    for anterior in plan.beneficios:
        anterior.activo = False
    # Antes de crear los nuevos: el indice unico parcial solo admite uno vigente de cada.
    db.flush()
    db.add_all(Beneficio(plan_id=plan.id, **b) for b in beneficios)
    db.flush()
    con_detalle(db, plan)
    return plan


def reemplazar_adicionales(db: Session, plan: Plan, adicionales: list[dict[str, Any]]) -> Plan:
    """Como los beneficios: los vigentes pasan a inactivos y se crean los nuevos en su orden."""
    for anterior in plan.adicionales:
        anterior.activo = False
    db.add_all(BeneficioAdicional(plan_id=plan.id, orden=i, **a) for i, a in enumerate(adicionales))
    db.flush()
    return con_detalle(db, plan)


def validar_para_familia(plan: Plan, ciudad: str, especies: list[str]) -> None:
    if not plan.activo:
        raise ReglaNegocio(f"El plan {plan.nombre} no esta activo")
    if not disponible_en(plan, ciudad):
        raise ReglaNegocio(f"El plan {plan.nombre} no esta disponible en {ciudad}")
    if plan.especies:
        fuera = sorted(set(especies) - set(plan.especies))
        if fuera:
            raise ReglaNegocio(f"El plan {plan.nombre} no cubre: {', '.join(fuera)}")


# --- 6.11 Recomendacion ------------------------------------------------------------------


def recomendar(db: Session, ciudad: str, especies: list[str]) -> tuple[Plan, str, str]:
    """Devuelve (plan, motivo, regla). Si el plan recomendado no aplica en la ciudad o para
    las especies, se prueba la siguiente regla que se cumpla."""
    contexto = PlanRecomendacion(
        ciudad=ciudad,
        mascotas=LosPeludos(
            total=len(especies),
            caninos=especies.count("canino"),
            felinos=especies.count("felino"),
            especies=sorted(set(especies)),
        ),
    )
    for resultado in reglas.evaluar(db, contexto):
        plan = db.scalar(select(Plan).where(Plan.codigo == resultado.accion["plan_codigo"]))
        if plan is None:
            continue
        try:
            validar_para_familia(plan, ciudad, especies)
        except ReglaNegocio:
            continue
        return plan, resultado.accion["motivo"], resultado.regla
    # Sin regla aplicable: el plan activo mas economico que cubra a la familia.
    activos = db.scalars(select(Plan).where(Plan.activo.is_(True)))
    con_tarifa = [p for p in activos if tarifa(p, len(especies)) is not None]
    for plan in sorted(con_tarifa, key=lambda p: (tarifa(p, len(especies)), p.codigo)):
        try:
            validar_para_familia(plan, ciudad, especies)
        except ReglaNegocio:
            continue
        return plan, "Plan de menor valor que cubre a todas las mascotas", "por_defecto"
    raise NoEncontrado("No hay un plan disponible para esa ciudad y esas mascotas")


# --- R3-PUB-02 Lo que ve quien se afilia ------------------------------------------------------


def _pesos(valor: Decimal) -> str:
    """«$10.000», como los escribe cartera (`cartera.periodos.formato_cop`, que no se importa
    aqui: cartera depende de planes)."""
    return "$" + f"{valor:,.0f}".replace(",", ".")


# El beneficio de la consulta: una sola del plan, en casa, en la clinica o en una aliada (respuesta
# 68 de TIMU).
CONSULTA_MEDICA = "consulta_medica"


def da_consulta(plan: Plan) -> bool:
    return any(b.beneficio_codigo == CONSULTA_MEDICA for b in plan.beneficios)


def texto_cupo(b: Beneficio) -> str:
    """«1 al mes», «4 al año» o «Sin tope de usos», nunca «ilimitado» (manual de marca, voz)."""
    if b.cupo is None:
        return "Sin tope de usos"
    return f"{b.cupo} {'al mes' if b.periodo_cupo == 'mensual' else 'al año'}"


def texto_cubre(b: Beneficio) -> str:
    """Cuanto cubre, como lo dice el contrato, que da el porcentaje tambien cuando es todo:
    «100 %», «50 %, con copago de $15.000», «40 %, hasta $850.000 por episodio»."""
    partes = [f"{b.cobertura_pct}\u00a0%"]
    if b.copago > 0:
        partes.append(f"con copago de {_pesos(b.copago)}")
    if b.tope_episodio is not None:
        partes.append(f"hasta {_pesos(b.tope_episodio)} por episodio")
    return ", ".join(partes)


def en_frases(*partes: str | None) -> str | None:
    """«Desde los 30 días. Hasta $850.000 por episodio.»: cada parte, una frase con su punto, como
    en la pagina del plan (`detalleDe`, registro.ts)."""
    limpias = [p.strip().rstrip(".") for p in partes if p and p.strip()]
    return " ".join(f"{p}." for p in limpias) or None


def texto_beneficio(b: Beneficio) -> str:
    """El beneficio en palabras, de frente, como lo dice la pagina del plan: el cupo y su periodo
    y, si no cubre todo, el porcentaje, el copago y hasta cuanto cubre por episodio."""
    partes = [texto_cupo(b)]
    if b.cobertura_pct < 100:
        # Espacio duro: el porcentaje no se separa de su signo al partirse la linea.
        partes.append(f"cubre el {b.cobertura_pct}\u00a0%")
    if b.copago > 0:
        partes.append(f"copago de {_pesos(b.copago)}")
    if b.tope_episodio is not None:
        partes.append(f"hasta {_pesos(b.tope_episodio)} por episodio")
    return " · ".join(partes)


def texto_carencia(dias: int | None) -> str | None:
    """Desde cuando aplica, como lo dice la web de TIMU: «Desde las 24 horas», «Desde los 30
    dias». Sin carencia escrita no se dice nada."""
    if dias is None:
        return None
    if dias == 0:
        return "Desde el primer día"
    if dias == 1:
        return "Desde las 24 horas"
    return f"Desde los {dias} días"


def publicos(db: Session, planes: list[Plan]) -> list[dict[str, Any]]:
    """Los planes con cada beneficio nombrado y dicho en palabras, por nombre en el orden del
    catalogo: el registro alinea las filas de los tres planes por ese orden."""
    codigos = db.scalars(select(TipoBeneficio.codigo).order_by(TipoBeneficio.nombre))
    orden = {codigo: i for i, codigo in enumerate(codigos)}
    modalidades: dict[str, set[str]] = {}
    for beneficio, modalidad in db.execute(
        select(TipoServicioCatalogo.beneficio_codigo, TipoServicioCatalogo.modalidad).where(
            TipoServicioCatalogo.activo.is_(True)
        )
    ).tuples():
        modalidades.setdefault(beneficio, set()).add(modalidad)
    return [
        {
            **{
                campo: getattr(plan, campo)
                for campo in (
                    "id",
                    "codigo",
                    "nombre",
                    "descripcion",
                    "especies",
                    "color",
                    "tarifas",
                    "tarifas_periodicidad",
                    "carencia",
                    "exclusiones",
                    "terminos_url",
                )
            },
            "beneficios": [
                {
                    "beneficio_codigo": b.beneficio_codigo,
                    "nombre": b.nombre,
                    "modalidades": sorted(modalidades.get(b.beneficio_codigo, ())),
                    "cupo": b.cupo,
                    "periodo_cupo": b.periodo_cupo,
                    "cobertura_pct": b.cobertura_pct,
                    "copago": b.copago,
                    "tope_episodio": b.tope_episodio,
                    "texto": texto_beneficio(b),
                    "carencia": texto_carencia(b.carencia_dias),
                    "detalle": b.detalle,
                }
                for b in sorted(plan.beneficios, key=lambda b: orden[b.beneficio_codigo])
            ],
            "adicionales": [
                {
                    "nombre": a.nombre,
                    "cubre": a.cubre,
                    "detalle": a.detalle,
                    "carencia": texto_carencia(a.carencia_dias),
                    "tercero": a.tercero,
                }
                for a in plan.adicionales
            ],
        }
        for plan in planes
    ]


def _planes_para_reglas(db: Session) -> list[tuple[UUID, str, str]]:
    """Los planes que ofrece el editor de reglas: (id, codigo, nombre), por nombre."""
    consulta = select(Plan.id, Plan.codigo, Plan.nombre).order_by(Plan.nombre)
    return list(db.execute(consulta).tuples().all())


reglas.conectar_planes(_planes_para_reglas)
