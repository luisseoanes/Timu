"""aliadas: borra las columnas de antes de la 0106

`tipo`, `telefono`, `horario` y `atiende_24h`, que la 0108 dejo sin uso. Va en un despliegue
posterior al suyo: la version que sirve mientras esta corre ya no las lee ni las escribe.
Comprobado en staging antes de borrarlas que ningun dato estaba solo en ellas (2026-12-24).

Al bajar vuelven con lo que se puede sacar de las nuevas. El texto de un horario por dias, no: lo
arma Python (aliadas/horario.py).

Revision ID: 0109
Revises: 0108
Create Date: 2026-12-24 17:00:00
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0109"
down_revision = "0108"
branch_labels = None
depends_on = None


def upgrade() -> None:
    for nombre in ("tipo", "telefono", "horario", "atiende_24h"):
        op.drop_column("clinicas_aliadas", nombre)


def downgrade() -> None:
    tipo = postgresql.ENUM(name="tipo_aliada", create_type=False)
    for columna in (
        sa.Column("tipo", tipo, nullable=False, server_default="clinica"),
        sa.Column("telefono", sa.String(32)),
        sa.Column("horario", sa.String(255)),
        sa.Column("atiende_24h", sa.Boolean(), nullable=False, server_default="false"),
    ):
        op.add_column("clinicas_aliadas", columna)
    op.execute(
        "UPDATE clinicas_aliadas SET tipo = tipos[1], telefono = left(telefonos->0->>'numero', 32),"
        " atiende_24h = coalesce((horario_semanal->>'siempre')::boolean, false),"
        " horario = CASE WHEN (horario_semanal->>'siempre')::boolean THEN '24 horas' END"
    )
