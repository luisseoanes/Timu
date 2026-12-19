"""servicios: lo confirmado cuenta entre las visitas en casa que quedan en un municipio

Unidad 9a (2026-12-19), problema de diseno 2. `visitas_en_casa_agendadas(municipio)` (0077) le dice
a Administracion cuantas visitas en casa quedan al cambiar el modo de un municipio, con los estados
de `PENDIENTES`. Como las listas del codigo, olvidaba `confirmado`: al confirmarse, la visita dejaba
de contar. Nada pasaba aun a `confirmado`, asi que ningun numero dado hasta hoy estaba mal.

Lo vigila test_al_cambiar_el_modo_dice_cuantas_visitas_en_casa_quedan_agendadas. CREATE OR REPLACE
conserva los permisos de la funcion.

Revision ID: 0097
Revises: 0096
Create Date: 2026-12-19 08:30:00
"""

from alembic import op

revision = "0097"
down_revision = "0096"
branch_labels = None
depends_on = None

VISITAS_EN_CASA = """
CREATE OR REPLACE FUNCTION visitas_en_casa_agendadas(municipio text)
RETURNS integer
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public, pg_temp AS $$
    SELECT count(*)::integer FROM servicios
    WHERE ciudad = municipio
      AND tipo::text IN ('domiciliario', 'preventivo')
      AND estado::text IN ('solicitado', 'pendiente_autorizacion', 'agendado', {confirmado}
                           'en_ruta', 'en_atencion', 'reprogramado')
$$
"""


def upgrade() -> None:
    op.execute(VISITAS_EN_CASA.replace("{confirmado}", "'confirmado',"))


def downgrade() -> None:
    op.execute(VISITAS_EN_CASA.replace("{confirmado}", ""))
