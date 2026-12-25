"""planes: apaga el que se vende sin ningun beneficio

Un plan sin beneficios ya no cubre nada (unidad 13, parte 3, decidido con el usuario el 2026-12-25),
y desde esta version nace inactivo y no se activa vacio. El que ya estuviera activo y vacio deja de
venderse hasta que el administrador le ponga beneficios. Los contratos que lo tengan lo conservan.
En local y en staging no habia ninguno el dia que se escribio.

El downgrade no lo devuelve: no se sabe cuales apago esta migracion y cuales el administrador.

Revision ID: 0111
Revises: 0110
Create Date: 2026-12-25 17:00:00
"""

from alembic import op

revision = "0111"
down_revision = "0110"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "UPDATE planes p SET activo = false WHERE p.activo AND NOT EXISTS ("
        " SELECT 1 FROM beneficios_plan b WHERE b.plan_id = p.id AND b.activo)"
    )


def downgrade() -> None:
    pass
