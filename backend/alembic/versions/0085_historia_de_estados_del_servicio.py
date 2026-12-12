# ruff: noqa: E501  (politicas congeladas: expresiones SQL largas)
"""servicios: la historia de estados de cada servicio, que escribe la base

Unidad 6b (2026-12-11), problema de diseno 7 (6.5-14 y 8-16). `historial_estados_servicio` guarda
una fila por cambio de estado, desde que el servicio se crea: de donde a donde, quien y cuando.
La escribe `registrar_estado_servicio()` como dueno del esquema, como `auditar()` la bitacora,
asi que ningun cambio se la salta (tampoco uno por SQL o desde un script); `timu_app` solo la lee,
con RLS de app/core/permisos_db.py (escritas aqui, congeladas): la leen los perfiles del equipo que
leen el servicio, no la familia ni la aliada. Las filas no cambian (`inmutable`).

Datos: se llena con lo que ya registro la auditoria de cada servicio (al crearse y en cada cambio
de estado), con su fecha y quien lo hizo.

Revision ID: 0085
Revises: 0084
Create Date: 2026-12-11 10:00:00
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0085"
down_revision = "0084"
branch_labels = None
depends_on = None

# (nombre, tabla, comando, rol, USING, WITH CHECK), de politicas(['historial_estados_servicio'])
POLITICAS = [
    (
        "p_historial_estados_servicio_select",
        "historial_estados_servicio",
        "SELECT",
        "timu_app",
        "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente', 'auxiliar', 'comercial', 'gerencia', 'medico']",
        None,
    ),
    (
        "p_historial_estados_servicio_insert",
        "historial_estados_servicio",
        "INSERT",
        "timu_app",
        None,
        "app_roles() && ARRAY['sistema']",
    ),
    (
        "p_historial_estados_servicio_update",
        "historial_estados_servicio",
        "UPDATE",
        "timu_app",
        "app_roles() && ARRAY['sistema']",
        "app_roles() && ARRAY['sistema']",
    ),
    (
        "p_historial_estados_servicio_delete",
        "historial_estados_servicio",
        "DELETE",
        "timu_app",
        "app_roles() && ARRAY['sistema']",
        None,
    ),
]

REGISTRAR = """
CREATE FUNCTION registrar_estado_servicio() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
BEGIN
    IF TG_OP = 'UPDATE' AND NEW.estado IS NOT DISTINCT FROM OLD.estado THEN
        RETURN NULL;
    END IF;
    INSERT INTO historial_estados_servicio (servicio_id, desde, hacia, usuario_id, en)
    VALUES (
        NEW.id,
        CASE WHEN TG_OP = 'UPDATE' THEN OLD.estado END,
        NEW.estado,
        nullif(current_setting('app.usuario_id', true), '')::uuid,
        clock_timestamp()
    );
    RETURN NULL;
END
$$
"""


def _literal(texto: str) -> str:
    return "'" + texto.replace("'", "''") + "'"


def upgrade() -> None:
    estado = postgresql.ENUM(name="estado_servicio", create_type=False)
    op.create_table(
        "historial_estados_servicio",
        sa.Column("servicio_id", sa.Uuid(), nullable=False),
        sa.Column("desde", estado, nullable=True),
        sa.Column("hacia", estado, nullable=False),
        sa.Column("usuario_id", sa.Uuid(), nullable=True),
        sa.Column(
            "en",
            sa.DateTime(timezone=True),
            server_default=sa.text("clock_timestamp()"),
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.CheckConstraint(
            "uuid_extract_version(id) = 7", name=op.f("ck_historial_estados_servicio_id_uuidv7")
        ),
        sa.ForeignKeyConstraint(
            ["servicio_id"],
            ["servicios.id"],
            name=op.f("fk_historial_estados_servicio_servicio_id_servicios"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_historial_estados_servicio")),
    )
    for columna in ("servicio_id", "usuario_id"):
        op.create_index(
            f"ix_historial_estados_servicio_{columna}", "historial_estados_servicio", [columna]
        )
    op.create_index(
        "ix_historial_estados_servicio_hacia_en", "historial_estados_servicio", ["hacia", "en"]
    )
    op.execute("ALTER TABLE historial_estados_servicio ENABLE ROW LEVEL SECURITY")
    for nombre, tabla, comando, rol, usar, comprobar in POLITICAS:
        sql = f"CREATE POLICY {nombre} ON {tabla} FOR {comando} TO {rol}"
        if usar is not None:
            sql += f" USING ({usar})"
        if comprobar is not None:
            sql += f" WITH CHECK ({comprobar})"
        op.execute(sql)
        texto = f"USING ({usar}) WITH CHECK ({comprobar})"
        op.execute(f"COMMENT ON POLICY {nombre} ON {tabla} IS {_literal(texto)}")
    # Solo la escribe registrar_estado_servicio(), como dueno; y lo escrito no cambia.
    op.execute(
        "REVOKE INSERT, UPDATE, DELETE, TRUNCATE ON historial_estados_servicio FROM timu_app"
    )
    op.execute(
        "CREATE TRIGGER tr_historial_estados_servicio_inmutable BEFORE UPDATE OR DELETE"
        " ON historial_estados_servicio FOR EACH ROW EXECUTE FUNCTION inmutable()"
    )
    # Lo que ya registro la auditoria: el alta de cada servicio y cada cambio de su estado.
    op.execute(
        "INSERT INTO historial_estados_servicio (servicio_id, desde, hacia, usuario_id, en)"
        " SELECT s.id, (a.cambios -> 'estado' ->> 0)::estado_servicio,"
        " (a.cambios -> 'estado' ->> 1)::estado_servicio, a.usuario_id, a.created_at"
        " FROM auditoria a JOIN servicios s ON s.id::text = a.entidad_id"
        " WHERE a.entidad = 'servicios' AND a.accion IN ('crear', 'cambio_estado')"
        " AND a.cambios ? 'estado'"
        " ORDER BY a.created_at, a.id"
    )
    op.execute(REGISTRAR)
    op.execute(
        "CREATE TRIGGER tr_servicios_estado AFTER INSERT OR UPDATE OF estado ON servicios"
        " FOR EACH ROW EXECUTE FUNCTION registrar_estado_servicio()"
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER tr_servicios_estado ON servicios")
    op.execute("DROP FUNCTION registrar_estado_servicio()")
    op.drop_table("historial_estados_servicio")
