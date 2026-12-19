"""servicios: la familia confirma la cita, con quien, cuando y por que medio, y sus indicaciones

Unidad 9b (2026-12-19), problema de diseno 2 (6.5-13 y 6.10-05). Lo programado pasa a `confirmado`
cuando la familia dice que si, en el portal o al equipo, y la fila guarda cuando, por que medio y
quien lo registro. La base exige ese registro: un servicio confirmado siempre lo tiene. Nada pasaba
aun a `confirmado`, asi que no hay filas que corregir.

Las indicaciones son lo que la familia debe saber de su cita («Traer el carnet»). Van aparte de las
observaciones, que mezclan notas del equipo y de la familia. Como son texto libre,
anonimizar_familia() les quita las menciones: la version anterior de la funcion sale de la 0073.

Revision ID: 0098
Revises: 0097
Create Date: 2026-12-19 09:00:00
"""

import runpy
from pathlib import Path

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0098"
down_revision = "0097"
branch_labels = None
depends_on = None

_ANTERIOR: str = runpy.run_path(str(Path(__file__).with_name("0073_aprobacion_de_comercial.py")))[
    "_ANONIMIZAR"
]
_ANTES = "    SET observaciones = borrar_menciones(observaciones, v_palabras, v_literales),\n"
_AHORA = (
    _ANTES + "        indicaciones = borrar_menciones(indicaciones, v_palabras, v_literales),\n"
)
assert _ANTERIOR.count("UPDATE servicios\n" + _ANTES) == 1
_ANONIMIZAR = _ANTERIOR.replace("UPDATE servicios\n" + _ANTES, "UPDATE servicios\n" + _AHORA)

CHECKS = {
    "confirmado_con_medio": "confirmado_en IS NULL OR confirmado_medio IS NOT NULL",
    "confirmado_registrado": "estado::text <> 'confirmado' OR confirmado_en IS NOT NULL",
}


def upgrade() -> None:
    op.add_column("servicios", sa.Column("indicaciones", sa.String(300)))
    op.add_column("servicios", sa.Column("confirmado_en", sa.DateTime(timezone=True)))
    op.add_column("servicios", sa.Column("confirmado_por_id", sa.Uuid()))
    op.add_column(
        "servicios",
        sa.Column(
            "confirmado_medio", postgresql.ENUM(name="medio_autorizacion", create_type=False)
        ),
    )
    op.create_foreign_key(
        op.f("fk_servicios_confirmado_por_id_usuarios"),
        "servicios",
        "usuarios",
        ["confirmado_por_id"],
        ["id"],
    )
    op.create_index(op.f("ix_servicios_confirmado_por_id"), "servicios", ["confirmado_por_id"])
    for nombre, condicion in CHECKS.items():
        op.execute(
            f"ALTER TABLE servicios ADD CONSTRAINT ck_servicios_{nombre} CHECK ({condicion})"
        )
    op.execute(_ANONIMIZAR)


def downgrade() -> None:
    op.execute(_ANTERIOR)
    for nombre in CHECKS:
        op.execute(f"ALTER TABLE servicios DROP CONSTRAINT ck_servicios_{nombre}")
    op.drop_index(op.f("ix_servicios_confirmado_por_id"), table_name="servicios")
    op.drop_constraint(
        op.f("fk_servicios_confirmado_por_id_usuarios"), "servicios", type_="foreignkey"
    )
    for columna in ("confirmado_medio", "confirmado_por_id", "confirmado_en", "indicaciones"):
        op.drop_column("servicios", columna)
