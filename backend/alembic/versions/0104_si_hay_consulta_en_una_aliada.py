"""aliadas: si en una ciudad hay una clinica aliada a la que remitir una consulta

Unidad 72b, parte 4 (2026-12-21). En Bogota la consulta en la clinica es en una aliada (respuesta 67
de TIMU), y el panel y el portal solo la proponen donde hay una clinica activa con convenio vigente:
sin ella no habria a quien remitir. La familia y varios perfiles no leen las clinicas ni sus
convenios, asi que esta funcion, SECURITY DEFINER como comercial_con_menos_carga(), solo responde si
o no. El dia lo da la aplicacion, en hora de Colombia.

Revision ID: 0104
Revises: 0103
Create Date: 2026-12-21 12:30:00
"""

from alembic import op

revision = "0104"
down_revision = "0103"
branch_labels = None
depends_on = None

HAY_CLINICA_ALIADA = """
CREATE FUNCTION hay_clinica_aliada(de_ciudad text, dia date) RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public, pg_temp AS $$
    SELECT EXISTS (
        SELECT 1 FROM clinicas_aliadas c
        JOIN convenios_aliadas v ON v.clinica_id = c.id
        WHERE c.ciudad = de_ciudad AND c.activa AND c.tipo::text = 'clinica'
          AND v.activo AND v.vigente_desde <= dia
          AND (v.vigente_hasta IS NULL OR v.vigente_hasta >= dia)
    )
$$
"""


def upgrade() -> None:
    op.execute(HAY_CLINICA_ALIADA)
    op.execute("REVOKE ALL ON FUNCTION hay_clinica_aliada(text, date) FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION hay_clinica_aliada(text, date) TO timu_app")


def downgrade() -> None:
    op.execute("DROP FUNCTION hay_clinica_aliada(text, date)")
