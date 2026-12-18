"""preventivos: el recordatorio que no sale se vuelve a intentar

Unidad 8d-3, parte 4 (2026-12-18, IB-40 del inventario de promesas). `notificado_en` se ponia al
encolar el recordatorio y, si el mensaje no salia, el preventivo quedaba avisado para siempre.
Cada evento guarda ahora el mensaje de su aviso y cuantos avisos no salieron: el anuncio de que
no salio (`mensaje.no_salio`) quita la marca y la agenda lo vuelve a intentar, hasta tres veces.
Lo ya avisado antes no tiene mensaje y se queda como esta.

Revision ID: 0093
Revises: 0092
Create Date: 2026-12-18 10:00:00
"""

import sqlalchemy as sa

from alembic import op

revision = "0093"
down_revision = "0092"
branch_labels = None
depends_on = None

CHECK = "avisos_sin_salir >= 0"


def upgrade() -> None:
    op.add_column("eventos_preventivos", sa.Column("aviso_mensaje_id", sa.Uuid()))
    op.add_column(
        "eventos_preventivos",
        sa.Column("avisos_sin_salir", sa.Integer(), server_default="0", nullable=False),
    )
    op.alter_column("eventos_preventivos", "avisos_sin_salir", server_default=None)
    op.create_foreign_key(
        op.f("fk_eventos_preventivos_aviso_mensaje_id_mensajes"),
        "eventos_preventivos",
        "mensajes",
        ["aviso_mensaje_id"],
        ["id"],
    )
    op.create_index(
        op.f("ix_eventos_preventivos_aviso_mensaje_id"),
        "eventos_preventivos",
        ["aviso_mensaje_id"],
    )
    op.execute(
        "ALTER TABLE eventos_preventivos"
        f" ADD CONSTRAINT ck_eventos_preventivos_avisos_sin_salir_no_negativos CHECK ({CHECK})"
    )


def downgrade() -> None:
    op.execute(
        "ALTER TABLE eventos_preventivos"
        " DROP CONSTRAINT ck_eventos_preventivos_avisos_sin_salir_no_negativos"
    )
    op.drop_index(op.f("ix_eventos_preventivos_aviso_mensaje_id"), table_name="eventos_preventivos")
    op.drop_constraint(
        op.f("fk_eventos_preventivos_aviso_mensaje_id_mensajes"),
        "eventos_preventivos",
        type_="foreignkey",
    )
    op.drop_column("eventos_preventivos", "avisos_sin_salir")
    op.drop_column("eventos_preventivos", "aviso_mensaje_id")
