"""planes y cartera: borra lo que la unidad 13 dejo para el despliegue siguiente

- `beneficios_plan.tipo_servicio_codigo`, con su indice y su llave. Un beneficio es de un catalogo
  propio desde la 0101, y el modelo no la lee desde la version que trajo la 0112.
- El valor por defecto de `afiliaciones_mascota.afiliado_desde`, que solo servia a la version que
  aun no nombraba la columna mientras corria la 0112. Con el puesto, una linea creada sin su fecha
  entraria en carencia en silencio.

La version que sirve mientras esta corre ya no usa ninguna de las dos (comprobado en staging el
2027-01-01, con bc83a7b desplegado).

Al bajar, la columna vuelve vacia. La 0101 la rellena desde el beneficio, pero los dos de consulta
que fundio ya no se pueden separar.

Revision ID: 0113
Revises: 0112
Create Date: 2027-01-01 14:00:00
"""

import sqlalchemy as sa

from alembic import op

revision = "0113"
down_revision = "0112"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_column("beneficios_plan", "tipo_servicio_codigo")
    op.alter_column("afiliaciones_mascota", "afiliado_desde", server_default=None)


def downgrade() -> None:
    op.alter_column(
        "afiliaciones_mascota",
        "afiliado_desde",
        server_default=sa.text("(now() AT TIME ZONE 'America/Bogota')::date"),
    )
    op.add_column("beneficios_plan", sa.Column("tipo_servicio_codigo", sa.String(40)))
    op.create_foreign_key(
        op.f("fk_beneficios_plan_tipo_servicio_codigo_tipos_servicio"),
        "beneficios_plan",
        "tipos_servicio",
        ["tipo_servicio_codigo"],
        ["codigo"],
    )
    op.create_index(
        op.f("ix_beneficios_plan_tipo_servicio_codigo"), "beneficios_plan", ["tipo_servicio_codigo"]
    )
