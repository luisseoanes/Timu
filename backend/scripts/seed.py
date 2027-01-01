"""Seed inicial: crea el usuario administrador y, en local, los planes de TIMU.

En un ambiente desplegado no hay clave de desarrollo ni planes de ejemplo: el administrador
se crea con ADMIN_PASSWORD_INICIAL, y sin ella el script se niega. Una cuenta de
administrador con una clave publicada en el repositorio es una puerta abierta.

Uso: docker compose exec api python -m scripts.seed (despues de scripts.cargar_catalogos)
"""

import asyncio
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, settings
from app.core.database import CLAVE_CONTEXTO, SISTEMA, SessionLocal
from app.core.enums import ColorPlan, Rol
from app.core.security import hash_password
from app.models import Plan, Usuario
from app.modules.catalogos.datos import CIUDADES
from app.modules.planes import service as planes

ADMIN_EMAIL = "admin@timu.co"
ADMIN_PASSWORD = "cambiar123"  # noqa: S105  solo en local
MIN_CLAVE_DESPLEGADA = 12

# Donde se afilia una familia: Bogota y los diez municipios del Valle de Aburra (respuesta 53 de
# TIMU, 2026-12-04), que son las ciudades que el catalogo crea activas.
MUNICIPIOS: list[str] = [c["nombre"] for c in CIUDADES if c["activa"]]
VALLE_DE_ABURRA = [m for m in MUNICIPIOS if m != "Bogotá"]

# Los planes que publica TIMU: (codigo, nombre, color del manual de marca, ciudades, tarifa
# por peludo con 1 a 4 peludos, precio de cada periodo largo para un peludo). El trimestral
# es tentativo. Que Amigos por Siempre no se venda en Bogota es provisional y no sale de nada que
# haya dicho TIMU (docs/pendientes-externos.md). En un ambiente desplegado los da de alta el
# administrador desde el panel.
PLANES_TIMU = [
    (
        "colita_feliz",
        "Colita Feliz",
        "naranja",
        MUNICIPIOS,
        ["35500", "30500", "26000", "24000"],
        {"trimestral": "103800", "semestral": "202350", "anual": "378000"},
    ),
    (
        "mi_amigo_fiel",
        "Mi Amigo Fiel",
        "verde",
        MUNICIPIOS,
        ["69000", "61000", "57500", "57000"],
        {"trimestral": "201800", "semestral": "393300", "anual": "745200"},
    ),
    (
        "amigos_por_siempre",
        "Amigos por Siempre",
        "azul",
        VALLE_DE_ABURRA,
        ["98000", "88000", "83500", "82000"],
        {"trimestral": "286650", "semestral": "558600", "anual": "1058400"},
    ),
]


# Coberturas provisionales (docs/pendientes-externos.md, «Valores provisionales»): PENDIENTES
# hasta que TIMU confirme las oficiales. Donde el plegable 2026 dice algo, lo del plegable (las
# consultas al mes y la hospitalizacion, que se cubre como atencion en clinica aliada); lo que
# no dice, estos cupos de prueba. La consulta medica es una sola, en casa, en la clinica o en una
# aliada (respuesta 68).
BENEFICIOS: list[dict[str, Any]] = [
    {
        "beneficio_codigo": "consulta_medica",
        "cupo": 6,
        "periodo_cupo": "anual",
        "detalle": ("A domicilio, en nuestra clínica o en una clínica aliada, según tu municipio."),
    },
    {"beneficio_codigo": "vacunacion", "cupo": 4, "periodo_cupo": "anual"},
    {"beneficio_codigo": "desparasitacion", "cupo": 4, "periodo_cupo": "anual"},
    {"beneficio_codigo": "control_post", "cupo": 4, "periodo_cupo": "anual"},
    {"beneficio_codigo": "orientacion_virtual", "cupo": None, "periodo_cupo": "anual"},
    {
        "beneficio_codigo": "atencion_aliada",
        "cupo": 2,
        "periodo_cupo": "anual",
        "detalle": "La consulta médica en una clínica aliada no va aquí, tiene su propio cupo.",
    },
]
# En Colita Feliz el plegable pone al 30 % las consultas, las vacunas y la hospitalizacion.
DEL_PLEGABLE: dict[str, dict[str, dict[str, Any]]] = {
    "colita_feliz": {
        "consulta_medica": {"cupo": 2, "periodo_cupo": "mensual", "cobertura_pct": 30},
        "vacunacion": {"cobertura_pct": 30},
        "atencion_aliada": {
            "cobertura_pct": 30,
            "detalle": (
                "Hospitalización hasta el segundo día. La consulta médica en una clínica aliada no"
                " va aquí, tiene su propio cupo."
            ),
        },
    },
    "mi_amigo_fiel": {
        "consulta_medica": {"cupo": 1, "periodo_cupo": "mensual"},
        "atencion_aliada": {"cobertura_pct": 40},
    },
    "amigos_por_siempre": {
        "consulta_medica": {"cupo": 2, "periodo_cupo": "mensual"},
        "atencion_aliada": {"cobertura_pct": 80},
    },
}


def beneficios_de(plan: str) -> list[dict[str, Any]]:
    """Los beneficios de un plan: los de prueba con lo que dice el plegable encima."""
    propios = DEL_PLEGABLE.get(plan, {})
    return [
        {"cobertura_pct": 100, **b, **propios.get(b["beneficio_codigo"], {})} for b in BENEFICIOS
    ]


def clave_inicial(ajustes: Settings) -> str:
    """Clave del administrador que crea el seed. Desplegado, solo la que se configure."""
    if not ajustes.es_desplegado:
        return ajustes.ADMIN_PASSWORD_INICIAL or ADMIN_PASSWORD
    if len(ajustes.ADMIN_PASSWORD_INICIAL) < MIN_CLAVE_DESPLEGADA:
        raise SystemExit(
            f"En {ajustes.ENVIRONMENT} el administrador inicial necesita ADMIN_PASSWORD_INICIAL "
            f"de {MIN_CLAVE_DESPLEGADA} caracteres o mas"
        )
    return ajustes.ADMIN_PASSWORD_INICIAL


async def main() -> None:
    clave = clave_inicial(settings)
    async with SessionLocal(info={CLAVE_CONTEXTO: SISTEMA}) as db:
        existente = await db.scalar(select(Usuario).where(Usuario.email == ADMIN_EMAIL))
        if existente is None:
            db.add(
                Usuario(
                    email=ADMIN_EMAIL,
                    nombre="Administrador TIMU",
                    rol=Rol.ADMIN,
                    hashed_password=hash_password(clave),
                )
            )
            print(
                f"Usuario admin creado: {ADMIN_EMAIL}"
                + ("" if settings.es_desplegado else f" / {clave}")
            )

        if not settings.es_desplegado:
            await db.run_sync(preparar_planes_timu)

        await db.commit()


def preparar_planes_timu(db: Session) -> None:
    """Sin ningun plan, crea los de TIMU. Si alguno de los suyos esta vacio (los creaba asi hasta la
    unidad 13, y la 0111 los apaga), le pone sus beneficios y lo activa."""
    if not db.scalar(select(Plan).limit(1)):
        crear_planes_timu(db)
        print("Planes de TIMU creados")
        return
    codigos = [p[0] for p in PLANES_TIMU]
    for plan in db.scalars(select(Plan).where(Plan.codigo.in_(codigos))):
        if not plan.beneficios:
            planes.reemplazar_beneficios(db, plan, beneficios_de(plan.codigo))
            planes.actualizar(db, plan, {"activo": True})
            print(f"Plan {plan.nombre} completado con sus beneficios")


def crear_planes_timu(db: Session) -> list[Plan]:
    """Por el mismo servicio que usa la API: con sus tarifas, sus ciudades y sus beneficios, listos
    para cotizar y afiliar."""
    return [
        planes.crear(
            db,
            {
                "codigo": codigo,
                "nombre": nombre,
                "color": ColorPlan(color),
                "especies": ["canino", "felino"],
                "tarifas": [Decimal(v) for v in por_peludos],
                "tarifas_periodicidad": {k: Decimal(v) for k, v in largos.items()},
                "ciudades": ciudades,
                "beneficios": beneficios_de(codigo),
            },
        )
        for codigo, nombre, color, ciudades, por_peludos, largos in PLANES_TIMU
    ]


if __name__ == "__main__":
    asyncio.run(main())
