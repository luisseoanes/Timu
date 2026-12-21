"""planes: la consulta medica dice la aliada, y la atencion en aliada aclara que no la incluye

Unidad 72b, parte 3 (2026-12-20, textos decididos con el usuario ese dia). La remision de una
consulta ya gasta la consulta medica con la cobertura del plan (respuesta 68 de TIMU), asi que el
detalle de la consulta suma la clinica aliada, y la fila de al lado, que la familia podia confundir
con ella, lo aclara.

Datos: solo donde la consulta conserva el texto de la 0101 y donde la atencion en aliada no tiene
detalle, en los planes que dan la consulta medica. Lo que escribio Administracion no se toca.

Revision ID: 0103
Revises: 0102
Create Date: 2026-12-20 21:30:00
"""

from alembic import op

revision = "0103"
down_revision = "0102"
branch_labels = None
depends_on = None

CONSULTA_ANTES = "A domicilio o en nuestra clínica, según tu municipio."
CONSULTA = "A domicilio, en nuestra clínica o en una clínica aliada, según tu municipio."
ALIADA = "La consulta médica en una clínica aliada no va aquí, tiene su propio cupo."


def _cambiar(beneficio: str, antes: str | None, despues: str | None, y: str = "") -> None:
    def valor(texto: str | None) -> str:
        return "NULL" if texto is None else f"'{texto}'"

    op.execute(
        f"UPDATE beneficios_plan b SET detalle = {valor(despues)}, updated_at = now()"
        f" WHERE b.activo AND b.beneficio_codigo = '{beneficio}'"
        f" AND b.detalle IS NOT DISTINCT FROM {valor(antes)} {y}"
    )


def upgrade() -> None:
    _cambiar("consulta_medica", CONSULTA_ANTES, CONSULTA)
    _cambiar(
        "atencion_aliada",
        None,
        ALIADA,
        "AND EXISTS (SELECT 1 FROM beneficios_plan c WHERE c.plan_id = b.plan_id AND c.activo"
        " AND c.beneficio_codigo = 'consulta_medica')",
    )


def downgrade() -> None:
    _cambiar("consulta_medica", CONSULTA, CONSULTA_ANTES)
    _cambiar("atencion_aliada", ALIADA, None)
