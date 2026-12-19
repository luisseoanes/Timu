"""servicios: el mensaje que le pide a la familia que confirme su cita

Unidad 9c (2026-12-19), problema de diseno 2 (6.5-13). La cita guarda cuando se le pidio a la
familia que la confirmara y con que mensaje. Por el mensaje se sabe de que cita es el boton que
toca, y si no sale (`mensaje.no_salio`) la marca se quita, como los demas avisos (IB-40).

Columnas opcionales: a lo programado antes nadie se lo pidio.

Revision ID: 0099
Revises: 0098
Create Date: 2026-12-19 11:00:00
"""

import sqlalchemy as sa

from alembic import op

revision = "0099"
down_revision = "0098"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("servicios", sa.Column("aviso_confirmacion_en", sa.DateTime(timezone=True)))
    op.add_column("servicios", sa.Column("aviso_confirmacion_mensaje_id", sa.Uuid()))
    op.create_foreign_key(
        op.f("fk_servicios_aviso_confirmacion_mensaje_id_mensajes"),
        "servicios",
        "mensajes",
        ["aviso_confirmacion_mensaje_id"],
        ["id"],
    )
    op.create_index(
        op.f("ix_servicios_aviso_confirmacion_mensaje_id"),
        "servicios",
        ["aviso_confirmacion_mensaje_id"],
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_servicios_aviso_confirmacion_mensaje_id"), table_name="servicios")
    op.drop_constraint(
        op.f("fk_servicios_aviso_confirmacion_mensaje_id_mensajes"), "servicios", type_="foreignkey"
    )
    op.drop_column("servicios", "aviso_confirmacion_mensaje_id")
    op.drop_column("servicios", "aviso_confirmacion_en")
