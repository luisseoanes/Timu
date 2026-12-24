"""aliadas: Administracion corrige y termina los convenios, y no hay dos iguales a la vez

El editor de aliados, parte 5 (decidido con el usuario el 2026-12-24). Un convenio se creaba y ya no
se podia tocar: a Administracion la base solo le dejaba leerlos y crearlos.

- La tarifa pasa a opcional. No limita lo que la clinica reporta, y TIMU aun no ha dicho si hay una
  tarifa maxima por atencion (pregunta 6.22-10).
- Dos con el mismo beneficio, el mismo plan y fechas que se cruzan dejaban al azar cual se aplicaba.
  De los que ya hubiera queda el ultimo que se registro, y los demas, terminados: lo ya remitido
  conserva su cobertura. `btree_gist` es una extension de confianza: la crea el dueno del esquema,
  como `pg_trgm` en la 0059.

Revision ID: 0110
Revises: 0109
Create Date: 2026-12-24 18:00:00
"""

from alembic import op

revision = "0110"
down_revision = "0109"
branch_labels = None
depends_on = None

# (nombre, tabla, (USING, WITH CHECK) anterior, (USING, WITH CHECK) nueva)
CAMBIOS = [
    (
        "p_convenios_aliadas_update",
        "convenios_aliadas",
        ("app_roles() && ARRAY['sistema']", "app_roles() && ARRAY['sistema']"),
        (
            "app_roles() && ARRAY['sistema', 'administracion']",
            "app_roles() && ARRAY['sistema', 'administracion']",
        ),
    ),
]


def _alterar(nombre: str, tabla: str, usar: str, comprobar: str) -> None:
    op.execute(f"ALTER POLICY {nombre} ON {tabla} USING ({usar}) WITH CHECK ({comprobar})")
    texto = f"USING ({usar}) WITH CHECK ({comprobar})".replace("'", "''")
    op.execute(f"COMMENT ON POLICY {nombre} ON {tabla} IS '{texto}'")


def upgrade() -> None:
    for nombre, tabla, _, nueva in CAMBIOS:
        _alterar(nombre, tabla, *nueva)
    op.execute("ALTER TABLE convenios_aliadas ALTER COLUMN tarifa DROP NOT NULL")
    op.execute(
        # Con el ultimo dia en que sirvio, o sin el si no habia empezado (`terminar_convenio`).
        "UPDATE convenios_aliadas a SET activo = false, vigente_hasta ="
        " CASE WHEN a.vigente_desde <= (now() AT TIME ZONE 'America/Bogota')::date"
        " THEN least(a.vigente_hasta, (now() AT TIME ZONE 'America/Bogota')::date) END"
        " WHERE a.activo AND EXISTS ("
        " SELECT 1 FROM convenios_aliadas b WHERE b.activo AND b.id > a.id"
        " AND b.clinica_id = a.clinica_id AND b.plan_id IS NOT DISTINCT FROM a.plan_id"
        " AND lower(btrim(b.beneficio)) = lower(btrim(a.beneficio))"
        " AND daterange(b.vigente_desde, b.vigente_hasta, '[]')"
        " && daterange(a.vigente_desde, a.vigente_hasta, '[]'))"
    )
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")
    op.execute(
        "ALTER TABLE convenios_aliadas ADD CONSTRAINT ex_convenios_aliadas_sin_repetir"
        " EXCLUDE USING gist (clinica_id WITH =,"
        " coalesce(plan_id, '00000000-0000-0000-0000-000000000000'::uuid) WITH =,"
        " lower(btrim(beneficio)) WITH =,"
        " daterange(vigente_desde, vigente_hasta, '[]') WITH &&) WHERE (activo)"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE convenios_aliadas DROP CONSTRAINT ex_convenios_aliadas_sin_repetir")
    op.execute("DROP EXTENSION IF EXISTS btree_gist")
    # La version anterior la exige: 1 dice que no se sabe mejor que un cero, que no admite su API.
    op.execute("UPDATE convenios_aliadas SET tarifa = 1 WHERE tarifa IS NULL")
    op.execute("ALTER TABLE convenios_aliadas ALTER COLUMN tarifa SET NOT NULL")
    for nombre, tabla, anterior, _ in CAMBIOS:
        _alterar(nombre, tabla, *anterior)
