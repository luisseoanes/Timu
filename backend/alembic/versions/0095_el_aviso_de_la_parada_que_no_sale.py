"""rutas: el aviso de la parada que no sale deja de figurar como dado

Unidad 8d-3, parte 4 (2026-12-18, IB-40 del inventario de promesas). La ventana de llegada y «en
camino» quedaban avisadas al encolar su mensaje, saliera o no. Cada parada guarda ahora el
mensaje de cada aviso, y el anuncio de que no salio (`mensaje.no_salio`) quita su marca, sin
reintento: los dos avisos son del momento.

Revision ID: 0095
Revises: 0094
Create Date: 2026-12-18 12:00:00
"""

import sqlalchemy as sa

from alembic import op

revision = "0095"
down_revision = "0094"
branch_labels = None
depends_on = None

COLUMNAS = ("aviso_ventana_mensaje_id", "aviso_en_camino_mensaje_id")


def upgrade() -> None:
    for columna in COLUMNAS:
        op.add_column("paradas_ruta", sa.Column(columna, sa.Uuid()))
        op.create_foreign_key(
            op.f(f"fk_paradas_ruta_{columna}_mensajes"),
            "paradas_ruta",
            "mensajes",
            [columna],
            ["id"],
        )
        op.create_index(op.f(f"ix_paradas_ruta_{columna}"), "paradas_ruta", [columna])


def downgrade() -> None:
    for columna in COLUMNAS:
        op.drop_index(op.f(f"ix_paradas_ruta_{columna}"), table_name="paradas_ruta")
        op.drop_constraint(
            op.f(f"fk_paradas_ruta_{columna}_mensajes"), "paradas_ruta", type_="foreignkey"
        )
        op.drop_column("paradas_ruta", columna)
