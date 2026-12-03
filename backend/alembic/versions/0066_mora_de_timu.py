"""reglas: la mora de TIMU donde ya estaba sembrada

Respuesta 47 de TIMU (2026-12-02), para todos los planes: en mora desde el dia siguiente al
corte, con cinco dias de gracia; congelada al empezar el dia 6; cancelada sola a los 30 dias sin
pago. `reglas.sembrar` solo crea las que faltan (la regla nueva de cancelar y el aviso del dia 3
los crea `inicializar` despues de esta migracion), asi que las ya sembradas se cambian aqui.

Solo se cambia una regla que sigue exactamente como se sembro: si Administracion la edito, es
suya, se deja como esta y se anota en el registro de la migracion. Los avisos se reordenan con
dias provisionales (TIMU no los dio): el de congelamiento el dia 5, el de cancelacion el 25, y el
del dia 15 se desactiva (nada de negocio se borra).

Revision ID: 0066
Revises: 0065
Create Date: 2026-12-03 10:00:00
"""

import json
import logging
from typing import Any

import sqlalchemy as sa

from alembic import op

revision = "0066"
down_revision = "0065"
branch_labels = None
depends_on = None

logger = logging.getLogger("alembic.runtime.migration")


def _desde(n: int) -> dict[str, Any]:
    return {"campo": "dias_mora", "op": "gte", "valor": n}


def _aviso(dias: int, plantilla: str) -> dict[str, Any]:
    return {"tipo": "notificar", "plantilla": plantilla, "clave": f"mora_{dias}"}


# codigo: (como se sembro, como queda). Cada uno: nombre, condicion, accion, prioridad, detener,
# activa.
CAMBIOS: dict[str, tuple[tuple[Any, ...], tuple[Any, ...]]] = {
    "cartera_congelada": (
        (
            "Congelar a los 30 días de mora",
            _desde(30),
            {"tipo": "estado", "estado": "congelada"},
            10,
            True,
            True,
        ),
        (
            "Congelar desde el día 6 de mora",
            _desde(6),
            {"tipo": "estado", "estado": "congelada"},
            10,
            True,
            True,
        ),
    ),
    "cartera_en_mora": (
        (
            "En mora desde 5 días de vencida la cuota",
            _desde(5),
            {"tipo": "estado", "estado": "en_mora"},
            20,
            True,
            True,
        ),
        (
            "En mora desde el día siguiente al corte",
            _desde(1),
            {"tipo": "estado", "estado": "en_mora"},
            20,
            True,
            True,
        ),
    ),
    "alerta_mora_5": (
        ("Aviso de mora a los 5 días", _desde(5), _aviso(5, "aviso_mora"), 95, False, True),
        (
            "Aviso de mora a los 5 días",
            _desde(5),
            _aviso(5, "aviso_congelamiento"),
            95,
            False,
            True,
        ),
    ),
    "alerta_mora_15": (
        ("Aviso de mora a los 15 días", _desde(15), _aviso(15, "aviso_mora"), 85, False, True),
        ("Aviso de mora a los 15 días", _desde(15), _aviso(15, "aviso_mora"), 85, False, False),
    ),
    "alerta_mora_25": (
        (
            "Aviso de mora a los 25 días",
            _desde(25),
            _aviso(25, "aviso_congelamiento"),
            75,
            False,
            True,
        ),
        (
            "Aviso de mora a los 25 días",
            _desde(25),
            _aviso(25, "aviso_cancelacion"),
            75,
            False,
            True,
        ),
    ),
}

# Las que crea `sembrar` con esta version. Al deshacer, se desactivan: el codigo anterior no sabe
# cancelar por regla ni conoce la plantilla del dia 3.
NUEVAS = ("cartera_cancelada", "alerta_mora_3")

_COLUMNAS = ("nombre", "condicion", "accion", "prioridad", "detener", "activa")


def _pasar(desde: int, hacia: int) -> None:
    conn = op.get_bind()
    for codigo, versiones in CAMBIOS.items():
        fila = conn.execute(
            sa.text(
                "SELECT nombre, condicion, accion, prioridad, detener, activa FROM reglas"
                " WHERE codigo = :codigo"
            ),
            {"codigo": codigo},
        ).first()
        if fila is None:
            continue
        if tuple(fila) != versiones[desde]:
            logger.warning("Regla %s editada por Administracion: no se cambia", codigo)
            continue
        valores = dict(zip(_COLUMNAS, versiones[hacia], strict=True))
        conn.execute(
            sa.text(
                "UPDATE reglas SET nombre = :nombre, condicion = CAST(:condicion AS jsonb),"
                " accion = CAST(:accion AS jsonb), prioridad = :prioridad, detener = :detener,"
                " activa = :activa WHERE codigo = :codigo"
            ),
            {
                **valores,
                "condicion": json.dumps(valores["condicion"]),
                "accion": json.dumps(valores["accion"]),
                "codigo": codigo,
            },
        )


def upgrade() -> None:
    _pasar(0, 1)


def downgrade() -> None:
    _pasar(1, 0)
    op.execute(
        sa.text("UPDATE reglas SET activa = false WHERE codigo IN :codigos").bindparams(
            sa.bindparam("codigos", NUEVAS, expanding=True)
        )
    )
