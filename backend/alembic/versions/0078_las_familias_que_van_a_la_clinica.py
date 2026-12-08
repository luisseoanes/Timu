"""ciudades: si las familias del municipio van a la clinica de TIMU

Requisito 6.5 (2026-12-08). La consulta en la clinica se agendaba con las franjas de la ciudad de
la familia: una de Envigado no veia los cupos de la clinica de Laureles, en Medellin, y crear
franjas de la clinica en cada municipio repartia su capacidad en varios contadores. Ahora la
agenda de la clinica es la de su ciudad (Datos de TIMU), y la usan las familias de los municipios
marcados. Van los diez del Valle de Aburra donde TIMU afilia (respuesta 53); Bogota no, porque
TIMU no ha dicho que tenga clinica alli. Provisional hasta que TIMU lo confirme; lo edita
Administracion. Se buscan por el codigo DANE.

Revision ID: 0078
Revises: 0077
Create Date: 2026-12-08 12:00:00
"""

import sqlalchemy as sa

from alembic import op

revision = "0078"
down_revision = "0077"
branch_labels = None
depends_on = None

# Medellin, Envigado, Itagui, Sabaneta, Bello, La Estrella, Caldas, Copacabana, Girardota, Barbosa.
VALLE_DE_ABURRA = (
    "05001",
    "05266",
    "05360",
    "05631",
    "05088",
    "05380",
    "05129",
    "05212",
    "05308",
    "05079",
)


def upgrade() -> None:
    op.add_column(
        "ciudades",
        sa.Column("a_la_clinica", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.alter_column("ciudades", "a_la_clinica", server_default=None)
    op.execute(
        sa.text("UPDATE ciudades SET a_la_clinica = true WHERE codigo IN :codigos").bindparams(
            sa.bindparam("codigos", expanding=True, value=list(VALLE_DE_ABURRA))
        )
    )


def downgrade() -> None:
    op.drop_column("ciudades", "a_la_clinica")
