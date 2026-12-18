"""encuestas: la encuesta cuyo mensaje no sale se reintenta y no cuenta como enviada

Unidad 8d-3, parte 4 (2026-12-18, IB-40 del inventario de promesas). La encuesta quedaba
«enviada» al encolar su mensaje, saliera o no, y contaba en la tasa de respuesta. Cada encuesta
guarda ahora el mensaje de su ultimo envio y cuantos no salieron: el anuncio de que no salio la
devuelve a pendiente para el dia siguiente o, al tercero, la deja en el estado nuevo
`no_enviada`. El grafo admite esas dos aristas desde `enviada`.

Revision ID: 0094
Revises: 0093
Create Date: 2026-12-18 11:00:00
"""

import sqlalchemy as sa

from alembic import op

revision = "0094"
down_revision = "0093"
branch_labels = None
depends_on = None

ARISTAS = [
    ("encuestas", "estado", "enviada", "pendiente"),
    ("encuestas", "estado", "enviada", "no_enviada"),
]
CHECK = "envios_sin_salir >= 0"


def upgrade() -> None:
    # Fuera de la transaccion, como en la 0089: PostgreSQL no deja usar un valor de enum en la
    # transaccion que lo anade, y alembic corre en una sola las migraciones pendientes.
    with op.get_context().autocommit_block():
        op.execute("ALTER TYPE estado_encuesta ADD VALUE IF NOT EXISTS 'no_enviada'")
    op.add_column("encuestas", sa.Column("mensaje_id", sa.Uuid()))
    op.add_column(
        "encuestas",
        sa.Column("envios_sin_salir", sa.Integer(), server_default="0", nullable=False),
    )
    op.alter_column("encuestas", "envios_sin_salir", server_default=None)
    op.create_foreign_key(
        op.f("fk_encuestas_mensaje_id_mensajes"), "encuestas", "mensajes", ["mensaje_id"], ["id"]
    )
    op.create_index(op.f("ix_encuestas_mensaje_id"), "encuestas", ["mensaje_id"])
    op.execute(
        f"ALTER TABLE encuestas ADD CONSTRAINT ck_encuestas_envios_sin_salir_no_negativos"
        f" CHECK ({CHECK})"
    )
    for tabla, columna, desde, hacia in ARISTAS:
        op.execute(
            "INSERT INTO transiciones_estado (tabla, columna, desde, hacia)"
            f" VALUES ('{tabla}', '{columna}', '{desde}', '{hacia}')"
        )


def downgrade() -> None:
    for tabla, columna, desde, hacia in ARISTAS:
        op.execute(
            f"DELETE FROM transiciones_estado WHERE tabla = '{tabla}' AND columna = '{columna}'"
            f" AND desde = '{desde}' AND hacia = '{hacia}'"
        )
    # PostgreSQL no quita un valor de un enum: lo que quedo `no_enviada` pasa a `omitida`, que
    # tampoco salio ni va a salir, y el valor se queda en el tipo sin usarse (como en la 0089).
    # La arista no existe en el grafo de antes, asi que el trigger se apaga para moverlo (0086).
    op.execute("ALTER TABLE encuestas DISABLE TRIGGER tr_encuestas_transicion_estado")
    op.execute("UPDATE encuestas SET estado = 'omitida' WHERE estado = 'no_enviada'")
    op.execute("ALTER TABLE encuestas ENABLE TRIGGER tr_encuestas_transicion_estado")
    op.execute("ALTER TABLE encuestas DROP CONSTRAINT ck_encuestas_envios_sin_salir_no_negativos")
    op.drop_index(op.f("ix_encuestas_mensaje_id"), table_name="encuestas")
    op.drop_constraint(op.f("fk_encuestas_mensaje_id_mensajes"), "encuestas", type_="foreignkey")
    op.drop_column("encuestas", "envios_sin_salir")
    op.drop_column("encuestas", "mensaje_id")
