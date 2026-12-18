"""comercial: el saludo del bot publicado deja de prometer la atencion en casa

Unidad 8d-3 (2026-12-16, IB-1 del inventario de promesas). El saludo del bot decia «Cuidamos a tus
mascotas en casa», y en los municipios sin domicilio no se va a casa. El codigo ya tiene el saludo
nuevo, pero un arbol publicado por Administracion manda sobre el del codigo, y el editor del panel
parte del arbol vigente, asi que uno publicado arrastra el saludo de antes. Se pone al dia el arbol
activo que conserva ese saludo literal; uno editado no se toca.

Revision ID: 0092
Revises: 0091
Create Date: 2026-12-17 18:00:00
"""

import sqlalchemy as sa

from alembic import op

revision = "0092"
down_revision = "0091"
branch_labels = None
depends_on = None

MENU = (
    "\n1. Conocer el plan ideal para mi familia\n2. Ciudades donde atendemos\n3. Hablar con un"
    " asesor"
)
ANTES = (
    "Hola, soy el asistente de TIMU. Cuidamos a tus mascotas en casa con planes mensuales." + MENU
)
AHORA = (
    "Hola, soy el asistente de TIMU. Tenemos planes de salud para perros y gatos, con atención a"
    " domicilio, en nuestra clínica o en clínicas aliadas, según tu municipio." + MENU
)


def _cambiar(de: str, a: str) -> None:
    op.execute(
        sa.text(
            "UPDATE arboles_conversacion"
            " SET nodos = jsonb_set(nodos, '{inicio,mensaje}', to_jsonb(CAST(:nuevo AS text)))"
            " WHERE activo AND nodos #>> '{inicio,mensaje}' = :antes"
        ).bindparams(antes=de, nuevo=a)
    )


def upgrade() -> None:
    _cambiar(ANTES, AHORA)


def downgrade() -> None:
    _cambiar(AHORA, ANTES)
