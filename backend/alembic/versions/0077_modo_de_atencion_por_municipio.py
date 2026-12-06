"""ciudades: el modo de atencion de cada municipio, y cuantas visitas en casa quedan agendadas

Unidad 70 (2026-12-06), requisito 6.5. Respuesta 63 de TIMU, oficial desde el 2026-12-05: en
Girardota y Barbosa no hay personal domiciliario, y en Copacabana solo la zona centrica y con cita
programada. `ciudades.modo_atencion` lo dice y lo edita Administracion; se buscan por el codigo
DANE, que no cambia aunque se corrija el nombre.

`visitas_en_casa_agendadas(ciudad)` cuenta lo que sigue pendiente de ir a casa en un municipio,
para decirselo a Administracion al cambiar su modo (decidido con el usuario el 2026-12-06): el
cambio no cancela nada. Administracion no lee los servicios (RLS), asi que lo cuenta la base y
devuelve solo el numero. Sus modalidades son `MODALIDADES_EN_CASA` y sus estados, `PENDIENTES`
(lo vigila test_al_cambiar_el_modo_dice_cuantas_visitas_en_casa_quedan_agendadas).

Revision ID: 0077
Revises: 0076
Create Date: 2026-12-06 12:00:00
"""

import sqlalchemy as sa

from alembic import op

revision = "0077"
down_revision = "0076"
branch_labels = None
depends_on = None

VISITAS_EN_CASA = """
CREATE FUNCTION visitas_en_casa_agendadas(municipio text)
RETURNS integer
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public, pg_temp AS $$
    SELECT count(*)::integer FROM servicios
    WHERE ciudad = municipio
      AND tipo::text IN ('domiciliario', 'preventivo')
      AND estado::text IN ('solicitado', 'pendiente_autorizacion', 'agendado', 'en_ruta',
                           'en_atencion', 'reprogramado')
$$
"""


def upgrade() -> None:
    op.execute(
        "CREATE TYPE modo_atencion AS ENUM ('a_domicilio', 'zona_centrica', 'sin_domicilio')"
    )
    op.add_column(
        "ciudades",
        sa.Column(
            "modo_atencion",
            sa.Enum(name="modo_atencion", create_type=False),
            nullable=False,
            server_default="a_domicilio",
        ),
    )
    op.alter_column("ciudades", "modo_atencion", server_default=None)
    op.execute("UPDATE ciudades SET modo_atencion = 'zona_centrica' WHERE codigo = '05212'")
    op.execute(
        "UPDATE ciudades SET modo_atencion = 'sin_domicilio' WHERE codigo IN ('05308', '05079')"
    )
    op.execute(VISITAS_EN_CASA)
    op.execute("REVOKE ALL ON FUNCTION visitas_en_casa_agendadas(text) FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION visitas_en_casa_agendadas(text) TO timu_app")


def downgrade() -> None:
    op.execute("DROP FUNCTION visitas_en_casa_agendadas(text)")
    op.drop_column("ciudades", "modo_atencion")
    op.execute("DROP TYPE modo_atencion")
