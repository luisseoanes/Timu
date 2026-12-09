"""usuarios: los perfiles de la persona, con el principal

Unidad 59 (12-09). Tres personas de TIMU llevan Administracion y ademas otra funcion cada una
(respuesta 51). `perfiles` son todos los de la persona; `rol` sigue siendo el principal, que
abre su pestana del Inicio. La base exige que el principal este entre ellos, sin repetidos, y
que el Administrador de la plataforma, la familia y la aliada vayan solos (como SOLOS en
app/core/database.py). Cada usuario que ya existe queda con su perfil de siempre.

El reparto comercial por carga cuenta tambien a quien lleva Comercial sin ser su principal.

Revision ID: 0083
Revises: 0082
Create Date: 2026-12-09 21:00:00
"""

import runpy
from pathlib import Path

from alembic import op

revision = "0083"
down_revision = "0082"
branch_labels = None
depends_on = None

_ANTERIOR = Path(__file__).with_name("0026_rls_publico_acotado_por_llaves.py")

_SIN_REPETIDOS = (
    "CREATE FUNCTION sin_repetidos(anyarray) RETURNS boolean LANGUAGE sql IMMUTABLE"
    " AS $$ SELECT count(*) = count(DISTINCT x) FROM unnest($1) AS x $$"
)

_CHECKS = {
    "perfiles_con_principal": "rol = ANY (perfiles)",
    "perfiles_sin_repetidos": "sin_repetidos(perfiles)",
    "perfiles_solos": (
        "cardinality(perfiles) = 1"
        " OR NOT (perfiles && ARRAY['admin', 'familia', 'aliada']::rol[])"
    ),
}

COMERCIAL_CON_MENOS_CARGA = """
CREATE OR REPLACE FUNCTION comercial_con_menos_carga(etapas text[]) RETURNS uuid
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public, pg_temp AS $$
    SELECT u.id
    FROM usuarios u
    LEFT JOIN (
        SELECT responsable_id, count(*) AS n FROM interesados
        WHERE etapa::text = ANY (etapas) GROUP BY responsable_id
    ) carga ON carga.responsable_id = u.id
    WHERE u.perfiles @> ARRAY['comercial']::rol[] AND u.activo
    ORDER BY coalesce(carga.n, 0), u.created_at
    LIMIT 1
$$
"""


def upgrade() -> None:
    op.execute("ALTER TABLE usuarios ADD COLUMN perfiles rol[]")
    op.execute("UPDATE usuarios SET perfiles = ARRAY[rol]")
    op.execute("ALTER TABLE usuarios ALTER COLUMN perfiles SET NOT NULL")
    op.execute(_SIN_REPETIDOS)
    for nombre, condicion in _CHECKS.items():
        op.execute(f"ALTER TABLE usuarios ADD CONSTRAINT ck_usuarios_{nombre} CHECK ({condicion})")
    op.execute("CREATE INDEX ix_usuarios_perfiles ON usuarios USING gin (perfiles)")
    op.execute(COMERCIAL_CON_MENOS_CARGA)


def downgrade() -> None:
    anterior = runpy.run_path(str(_ANTERIOR))["COMERCIAL_CON_MENOS_CARGA"]
    op.execute(anterior.replace("CREATE FUNCTION", "CREATE OR REPLACE FUNCTION", 1))
    op.execute("DROP INDEX ix_usuarios_perfiles")
    for nombre in _CHECKS:
        op.execute(f"ALTER TABLE usuarios DROP CONSTRAINT ck_usuarios_{nombre}")
    op.execute("DROP FUNCTION sin_repetidos(anyarray)")
    op.execute("ALTER TABLE usuarios DROP COLUMN perfiles")
