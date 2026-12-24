# ruff: noqa: E501  (politicas congeladas: expresiones SQL largas)
"""aliadas: eliminar un aliado, y que el Administrador vea a quien dar acceso

El editor de aliados, parte 2 (2026-12-24). Eliminar es definitivo: sale de todas las listas, se
conserva con sus remisiones y su liquidacion, y su usuario deja de entrar. Lo elimina
Administracion, que no escribe usuarios (12-09), asi que los cierra una funcion que solo actua
sobre un aliado ya eliminado. Su NIT queda libre para registrarlo de nuevo.

El Administrador de la plataforma crea los usuarios y no podia leer las aliadas: la lista de
clinicas de «Nuevo usuario» le salia vacia.

Revision ID: 0107
Revises: 0106
Create Date: 2026-12-24 09:00:00
"""

import sqlalchemy as sa

from alembic import op

revision = "0107"
down_revision = "0106"
branch_labels = None
depends_on = None

# (nombre, tabla, (USING, WITH CHECK) anterior, (USING, WITH CHECK) nueva)
CAMBIOS = [
    (
        "p_clinicas_aliadas_select",
        "clinicas_aliadas",
        (
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente', 'gerencia'] OR ('aliada' = ANY (app_roles()) AND (id = app_clinica())) OR ('familia' = ANY (app_roles()) AND (id IN (SELECT clinica_id FROM remisiones_aliadas WHERE familia_id = app_familia()))) OR ('publico' = ANY (app_roles()) AND (en_portada AND activa))",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'admin', 'administracion', 'atencion_cliente', 'gerencia'] OR ('aliada' = ANY (app_roles()) AND (id = app_clinica())) OR ('familia' = ANY (app_roles()) AND (id IN (SELECT clinica_id FROM remisiones_aliadas WHERE familia_id = app_familia()))) OR ('publico' = ANY (app_roles()) AND (en_portada AND activa))",
            None,
        ),
    ),
]

CERRAR_ACCESO = """
CREATE FUNCTION cerrar_acceso_aliada(aliada uuid) RETURNS integer
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
DECLARE
    cerrados integer;
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM clinicas_aliadas WHERE id = aliada AND eliminada_en IS NOT NULL
    ) THEN
        RETURN 0;
    END IF;
    UPDATE sesiones SET revocada_en = now()
     WHERE revocada_en IS NULL
       AND usuario_id IN (SELECT id FROM usuarios WHERE clinica_aliada_id = aliada);
    UPDATE usuarios SET activo = false, updated_at = now()
     WHERE clinica_aliada_id = aliada AND activo;
    GET DIAGNOSTICS cerrados = ROW_COUNT;
    RETURN cerrados;
END
$$
"""


def _literal(texto: str) -> str:
    return "'" + texto.replace("'", "''") + "'"


def _alterar(nombre: str, tabla: str, usar: str | None, comprobar: str | None) -> None:
    sql = f"ALTER POLICY {nombre} ON {tabla}"
    if usar is not None:
        sql += f" USING ({usar})"
    if comprobar is not None:
        sql += f" WITH CHECK ({comprobar})"
    op.execute(sql)
    texto = f"USING ({usar}) WITH CHECK ({comprobar})"
    op.execute(f"COMMENT ON POLICY {nombre} ON {tabla} IS {_literal(texto)}")


def upgrade() -> None:
    op.add_column("clinicas_aliadas", sa.Column("eliminada_en", sa.DateTime(timezone=True)))
    op.execute(
        "ALTER TABLE clinicas_aliadas ADD CONSTRAINT ck_clinicas_aliadas_eliminada_inactiva"
        " CHECK (eliminada_en IS NULL OR NOT activa)"
    )
    op.execute("ALTER TABLE clinicas_aliadas DROP CONSTRAINT uq_clinicas_aliadas_nit")
    op.create_index(
        "uq_clinicas_aliadas_nit",
        "clinicas_aliadas",
        ["nit"],
        unique=True,
        postgresql_where=sa.text("eliminada_en IS NULL"),
    )
    op.execute(CERRAR_ACCESO)
    op.execute("REVOKE ALL ON FUNCTION cerrar_acceso_aliada(uuid) FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION cerrar_acceso_aliada(uuid) TO timu_app")
    for nombre, tabla, _, (usar, comprobar) in CAMBIOS:
        _alterar(nombre, tabla, usar, comprobar)


def downgrade() -> None:
    for nombre, tabla, (usar, comprobar), _ in CAMBIOS:
        _alterar(nombre, tabla, usar, comprobar)
    op.execute("DROP FUNCTION cerrar_acceso_aliada(uuid)")
    op.drop_index("uq_clinicas_aliadas_nit", table_name="clinicas_aliadas")
    # Las eliminadas vuelven a ser inactivas. El NIT que ya lleva otra se queda en esa.
    op.execute(
        "UPDATE clinicas_aliadas e SET nit = NULL WHERE e.eliminada_en IS NOT NULL AND EXISTS"
        " (SELECT 1 FROM clinicas_aliadas o WHERE o.nit = e.nit AND o.id <> e.id"
        " AND (o.eliminada_en IS NULL OR o.id > e.id))"
    )
    op.create_unique_constraint(op.f("uq_clinicas_aliadas_nit"), "clinicas_aliadas", ["nit"])
    op.execute(
        "ALTER TABLE clinicas_aliadas DROP CONSTRAINT ck_clinicas_aliadas_eliminada_inactiva"
    )
    op.drop_column("clinicas_aliadas", "eliminada_en")
