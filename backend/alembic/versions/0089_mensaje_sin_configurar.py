"""comunicaciones: el mensaje que no sale porque falta el numero o el correo

Unidad 8d-3 (2026-12-16, problema de diseno 16, IB-37 e IB-38 del inventario de promesas). Sin la
clave del numero de WhatsApp o sin servidor de correo, el cliente no envia nada, y el mensaje
quedaba «enviado». Ahora queda `sin_configurar` («Sin enviar» en el panel), con su porque.

Revision ID: 0089
Revises: 0088
Create Date: 2026-12-16 12:00:00
"""

from alembic import op

revision = "0089"
down_revision = "0088"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Fuera de la transaccion: alembic corre todas las migraciones pendientes en una sola, y la
    # 0090 usa el valor nuevo, que PostgreSQL no deja usar en la transaccion que lo anade.
    with op.get_context().autocommit_block():
        op.execute("ALTER TYPE estado_mensaje ADD VALUE IF NOT EXISTS 'sin_configurar'")


def downgrade() -> None:
    # PostgreSQL no quita un valor de un enum. Lo que quedo `sin_configurar` vuelve a `fallido`,
    # que tampoco salio, y el valor se queda en el tipo sin usarse (como en la 0072).
    op.execute("UPDATE mensajes SET estado = 'fallido' WHERE estado = 'sin_configurar'")
