"""servicios: la solicitud se queda en `solicitado`, con su canal, quien la pidio y sus motivos

Unidad 8a (2026-12-14), problema de diseno 14 (6.5-03 y 6.10-01). Lo que la familia pide sin fecha
o sin ser elegible ya no se pierde: el servicio nace en `solicitado` y se queda ahi hasta que el
equipo lo programa o lo rechaza. Guarda por donde llego (`canal`, los medios de la autorizacion),
quien lo registro y los motivos por los que no era elegible ese dia. La que TIMU no cubre se cierra
en `no_autorizado`, con su motivo: es la arista nueva del grafo.

Columnas opcionales: lo que ya existe no fue una solicitud. El downgrade quita las columnas y la
arista; lo que ya se rechazo se queda en `no_autorizado`.

Revision ID: 0087
Revises: 0086
Create Date: 2026-12-14 18:00:00
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0087"
down_revision = "0086"
branch_labels = None
depends_on = None

ARISTA = ("servicios", "estado", "solicitado", "no_autorizado")
CHECK = "canal IS NULL OR solicitado_por_id IS NOT NULL"


def upgrade() -> None:
    op.add_column(
        "servicios",
        sa.Column("canal", postgresql.ENUM(name="medio_autorizacion", create_type=False)),
    )
    op.add_column("servicios", sa.Column("solicitado_por_id", sa.Uuid()))
    op.add_column(
        "servicios",
        sa.Column("motivos_solicitud", postgresql.JSONB(astext_type=sa.Text())),
    )
    op.create_foreign_key(
        op.f("fk_servicios_solicitado_por_id_usuarios"),
        "servicios",
        "usuarios",
        ["solicitado_por_id"],
        ["id"],
    )
    op.create_index(op.f("ix_servicios_solicitado_por_id"), "servicios", ["solicitado_por_id"])
    op.execute(
        f"ALTER TABLE servicios ADD CONSTRAINT ck_servicios_solicitud_con_quien CHECK ({CHECK})"
    )
    tabla, columna, desde, hacia = ARISTA
    op.execute(
        "INSERT INTO transiciones_estado (tabla, columna, desde, hacia)"
        f" VALUES ('{tabla}', '{columna}', '{desde}', '{hacia}')"
    )


def downgrade() -> None:
    tabla, columna, desde, hacia = ARISTA
    op.execute(
        f"DELETE FROM transiciones_estado WHERE tabla = '{tabla}' AND columna = '{columna}'"
        f" AND desde = '{desde}' AND hacia = '{hacia}'"
    )
    op.execute("ALTER TABLE servicios DROP CONSTRAINT ck_servicios_solicitud_con_quien")
    op.drop_index(op.f("ix_servicios_solicitado_por_id"), table_name="servicios")
    op.drop_constraint(
        op.f("fk_servicios_solicitado_por_id_usuarios"), "servicios", type_="foreignkey"
    )
    for columna_ in ("motivos_solicitud", "solicitado_por_id", "canal"):
        op.drop_column("servicios", columna_)
