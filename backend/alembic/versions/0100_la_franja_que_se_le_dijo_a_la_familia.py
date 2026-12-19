"""servicios: la franja de llegada y quien va, como se le dijeron a la familia

Unidad 9c (2026-12-19), problema de diseno 2 e IB-24 del inventario de promesas. La franja de la
visita se calculaba al avisar y no quedaba en ninguna parte: si la ruta la movia, nadie lo sabia, y
el portal no podia decirla. Ahora queda en la cita con el nombre de quien va, porque la familia no
lee ni las rutas ni los usuarios, y con cuando se le escribio esa franja: si el mensaje no salio, la
familia sabe la anterior.

Columnas opcionales: lo planeado antes se queda sin franja escrita hasta que su ruta cambie.

Revision ID: 0100
Revises: 0099
Create Date: 2026-12-19 12:00:00
"""

import sqlalchemy as sa

from alembic import op

revision = "0100"
down_revision = "0099"
branch_labels = None
depends_on = None

CHECK = (
    "(llegada_desde IS NULL) = (llegada_hasta IS NULL) AND"
    " (llegada_desde IS NULL OR llegada_hasta > llegada_desde)"
)


def upgrade() -> None:
    op.add_column("servicios", sa.Column("llegada_desde", sa.DateTime(timezone=True)))
    op.add_column("servicios", sa.Column("llegada_hasta", sa.DateTime(timezone=True)))
    op.add_column("servicios", sa.Column("atiende_nombre", sa.String(160)))
    op.add_column("servicios", sa.Column("franja_dicha_en", sa.DateTime(timezone=True)))
    op.execute(
        f"ALTER TABLE servicios ADD CONSTRAINT ck_servicios_franja_de_llegada CHECK ({CHECK})"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE servicios DROP CONSTRAINT ck_servicios_franja_de_llegada")
    for columna in ("franja_dicha_en", "atiende_nombre", "llegada_hasta", "llegada_desde"):
        op.drop_column("servicios", columna)
