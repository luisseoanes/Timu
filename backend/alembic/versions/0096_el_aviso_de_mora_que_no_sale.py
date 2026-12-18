"""cartera: el aviso de mora que no sale se vuelve a intentar

Unidad 8d-3, parte 4 (2026-12-18, IB-40 del inventario de promesas). El aviso de mora quedaba
registrado al encolar su mensaje y, si no salia, la revision diaria no lo volvia a enviar. Cada
aviso dice ahora si su ultimo mensaje no salio y cuantos no salieron: el anuncio de que no salio
(`mensaje.no_salio`) lo deja pendiente, y la revision lo reintenta hasta tres veces. Lo
registrado antes se queda como salido.

Revision ID: 0096
Revises: 0095
Create Date: 2026-12-18 13:00:00
"""

import sqlalchemy as sa

from alembic import op

revision = "0096"
down_revision = "0095"
branch_labels = None
depends_on = None

CHECK = "sin_salir >= 0"


def upgrade() -> None:
    op.add_column(
        "avisos_cartera",
        sa.Column("no_salio", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    op.alter_column("avisos_cartera", "no_salio", server_default=None)
    op.add_column(
        "avisos_cartera",
        sa.Column("sin_salir", sa.Integer(), server_default="0", nullable=False),
    )
    op.alter_column("avisos_cartera", "sin_salir", server_default=None)
    op.execute(
        f"ALTER TABLE avisos_cartera ADD CONSTRAINT ck_avisos_cartera_sin_salir_no_negativos"
        f" CHECK ({CHECK})"
    )


def downgrade() -> None:
    op.execute(
        "ALTER TABLE avisos_cartera DROP CONSTRAINT ck_avisos_cartera_sin_salir_no_negativos"
    )
    op.drop_column("avisos_cartera", "sin_salir")
    op.drop_column("avisos_cartera", "no_salio")
