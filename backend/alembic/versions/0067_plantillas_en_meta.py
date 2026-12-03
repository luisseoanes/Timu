"""comunicaciones: las plantillas se registran en Meta por la API de 360dialog

Unidad 63 (2026-12-03). Cada plantilla guarda el id de su plantilla en Meta (uno por nombre e
idioma: cada version nueva edita la misma), el motivo con que Meta la rechaza y un ejemplo por
variable, que Meta pide para revisar el texto.

Revision ID: 0067
Revises: 0066
Create Date: 2026-12-03 18:00:00
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0067"
down_revision = "0066"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("plantillas_whatsapp", sa.Column("id_externo", sa.String(64), nullable=True))
    op.add_column("plantillas_whatsapp", sa.Column("motivo_rechazo", sa.Text(), nullable=True))
    op.add_column(
        "plantillas_whatsapp",
        sa.Column(
            "ejemplos",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
    )


def downgrade() -> None:
    op.drop_column("plantillas_whatsapp", "ejemplos")
    op.drop_column("plantillas_whatsapp", "motivo_rechazo")
    op.drop_column("plantillas_whatsapp", "id_externo")
