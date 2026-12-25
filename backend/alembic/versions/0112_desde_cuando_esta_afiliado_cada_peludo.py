"""cartera: desde cuando esta afiliado cada peludo

La carencia de un beneficio se cuenta desde que ese peludo entro al plan (unidad 13, parte 3,
decidido con el usuario el 2026-12-25), y nada guardaba ese dia: `created_at` es el de la fila, que
en un contrato registrado despues o traido de otro sistema es otro.

- El que entro despues que el contrato toma la fecha de su alta (`cambios_plan`), y los demas, el
  inicio del contrato. Si un alta no dejo registro porque no cambio el valor, tambien el inicio,
  que es lo que favorece a la familia.
- El valor por defecto es para la version anterior, que sigue sirviendo mientras corre esta
  migracion y no nombra la columna. Se quita en el despliegue siguiente
  (docs/pendiente-en-el-codigo.md).

Revision ID: 0112
Revises: 0111
Create Date: 2026-12-25 18:00:00
"""

import sqlalchemy as sa

from alembic import op

revision = "0112"
down_revision = "0111"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "afiliaciones_mascota",
        sa.Column(
            "afiliado_desde",
            sa.Date(),
            nullable=False,
            server_default=sa.text("(now() AT TIME ZONE 'America/Bogota')::date"),
        ),
    )
    op.execute(
        "UPDATE afiliaciones_mascota a SET afiliado_desde = coalesce("
        " (SELECT min(k.fecha_efectiva) FROM cambios_plan k WHERE k.tipo = 'mascota_alta'"
        " AND k.contrato_id = a.contrato_id AND k.mascota_id = a.mascota_id), c.fecha_inicio)"
        " FROM contratos c WHERE c.id = a.contrato_id"
    )


def downgrade() -> None:
    op.drop_column("afiliaciones_mascota", "afiliado_desde")
