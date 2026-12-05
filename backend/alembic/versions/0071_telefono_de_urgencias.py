"""institucional: el telefono de urgencias, con su propio campo en los datos de TIMU

Unidad 63f-3 (2026-12-05). Respuesta 54 de TIMU (2026-12-04): las urgencias las atiende el numero
de Comercial, y el portal mostraba el primero de los telefonos, que es el de Atencion al Afiliado.
Empieza vacio: lo escribe Administracion.

Revision ID: 0071
Revises: 0070
Create Date: 2026-12-05 10:00:00
"""

import sqlalchemy as sa

from alembic import op

revision = "0071"
down_revision = "0070"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("datos_timu", sa.Column("telefono_urgencias", sa.String(length=32)))
    op.execute(
        "ALTER TABLE datos_timu ADD CONSTRAINT ck_datos_timu_telefono_urgencias_formato "
        r"CHECK (telefono_urgencias IS NULL OR telefono_urgencias ~ '^\+[1-9][0-9]{7,14}$')"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE datos_timu DROP CONSTRAINT ck_datos_timu_telefono_urgencias_formato")
    op.drop_column("datos_timu", "telefono_urgencias")
