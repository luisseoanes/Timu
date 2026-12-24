"""aliadas: el paso previo a borrar las columnas de antes de la 0106

La version desplegada lee y escribe `tipo`, `telefono`, `horario` y `atiende_24h` en cada aliado, y
la migracion corre con ella aun sirviendo: borrarlas ya dejaria sin aliados al panel y a la portada
mientras cambia. Desde aqui el codigo no las usa, y las dos obligatorias toman un valor por defecto
para que se pueda crear un aliado sin nombrarlas. Se borran en el despliegue siguiente a este
(docs/pendiente-en-el-codigo.md).

Revision ID: 0108
Revises: 0107
Create Date: 2026-12-24 15:00:00
"""

from alembic import op

revision = "0108"
down_revision = "0107"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE clinicas_aliadas ALTER COLUMN tipo SET DEFAULT 'clinica'")
    op.execute("ALTER TABLE clinicas_aliadas ALTER COLUMN atiende_24h SET DEFAULT false")


def downgrade() -> None:
    op.execute("ALTER TABLE clinicas_aliadas ALTER COLUMN tipo DROP DEFAULT")
    op.execute("ALTER TABLE clinicas_aliadas ALTER COLUMN atiende_24h DROP DEFAULT")
    # La version anterior las mantenia al dia. El texto de un horario por dias lo arma Python
    # (aliadas/horario.py): se queda el que habia, hasta que se vuelva a guardar el aliado.
    op.execute(
        "UPDATE clinicas_aliadas SET tipo = tipos[1], telefono = left(telefonos->0->>'numero', 32),"
        " atiende_24h = coalesce((horario_semanal->>'siempre')::boolean, false),"
        " horario = CASE WHEN (horario_semanal->>'siempre')::boolean THEN '24 horas'"
        " ELSE horario END"
    )
