"""familias: cuando vuelve la cobertura, para que la ficha del panel lo diga

Unidad 64 (2026-12-05). En la espera de 24 horas habiles tras pagar estando congelada la familia
figura activa, y el equipo solo se enteraba al agendar. `familias.cobertura_vuelve` lo escribe
cartera al salir de congelada (la historia sigue en `periodos_sin_cobertura`). Las que estan hoy
en la espera lo toman de su periodo.

Revision ID: 0076
Revises: 0075
Create Date: 2026-12-06 00:30:00
"""

import sqlalchemy as sa

from alembic import op

revision = "0076"
down_revision = "0075"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "familias", sa.Column("cobertura_vuelve", sa.DateTime(timezone=True), nullable=True)
    )
    op.execute(
        "UPDATE familias f SET cobertura_vuelve = p.hasta FROM periodos_sin_cobertura p"
        " JOIN contratos c ON c.id = p.contrato_id"
        " WHERE p.familia_id = f.id AND p.hasta > now()"
        " AND c.estado IN ('activa', 'en_mora')"
    )


def downgrade() -> None:
    op.drop_column("familias", "cobertura_vuelve")
