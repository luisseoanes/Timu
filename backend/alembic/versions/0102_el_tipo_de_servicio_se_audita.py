"""catalogos: el tipo de servicio se audita

Unidad 72b, parte 2 (2026-12-20, decidido con el usuario ese dia). El Administrador de la
plataforma elige que beneficio del plan gasta cada tipo de servicio, y el cambio mueve desde ya el
cupo de todas las familias (6.5 «Mantener trazabilidad», Seccion 4). La tabla gana el trigger de
auditoria, como todo modelo `Auditable`: cada cambio queda con quien y cuando. Lo anterior no tiene
rastro.

Revision ID: 0102
Revises: 0101
Create Date: 2026-12-20 18:00:00
"""

from alembic import op

revision = "0102"
down_revision = "0101"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "CREATE TRIGGER tr_tipos_servicio_auditoria AFTER INSERT OR UPDATE OR DELETE"
        " ON tipos_servicio FOR EACH ROW EXECUTE FUNCTION auditar()"
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER tr_tipos_servicio_auditoria ON tipos_servicio")
