# ruff: noqa: E501  (politicas congeladas: expresiones SQL largas)
"""aliadas: la familia lee su remision y la clinica a la que va

Unidad 72b, parte 4b (2026-12-21). «Tus citas» dice a que clinica aliada va la familia, con que
codigo y hasta cuando. La matriz de app/core/permisos_db.py no le dejaba leer ni las remisiones ni
las clinicas: ahora lee las suyas y solo las clinicas de esas remisiones. Estan la expresion
anterior y la nueva de cada politica (congeladas).

Revision ID: 0105
Revises: 0104
Create Date: 2026-12-21 14:30:00
"""

from alembic import op

revision = "0105"
down_revision = "0104"
branch_labels = None
depends_on = None

# (nombre, tabla, (USING, WITH CHECK) anterior, (USING, WITH CHECK) nueva)
CAMBIOS = [
    (
        "p_clinicas_aliadas_select",
        "clinicas_aliadas",
        (
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente', 'gerencia'] OR ('aliada' = ANY (app_roles()) AND (id = app_clinica())) OR ('publico' = ANY (app_roles()) AND (en_portada AND activa))",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente', 'gerencia'] OR ('aliada' = ANY (app_roles()) AND (id = app_clinica())) OR ('familia' = ANY (app_roles()) AND (id IN (SELECT clinica_id FROM remisiones_aliadas WHERE familia_id = app_familia()))) OR ('publico' = ANY (app_roles()) AND (en_portada AND activa))",
            None,
        ),
    ),
    (
        "p_remisiones_aliadas_select",
        "remisiones_aliadas",
        (
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente', 'gerencia'] OR ('aliada' = ANY (app_roles()) AND (clinica_id = app_clinica()))",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente', 'gerencia'] OR ('aliada' = ANY (app_roles()) AND (clinica_id = app_clinica())) OR ('familia' = ANY (app_roles()) AND (familia_id = app_familia()))",
            None,
        ),
    ),
]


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
    for nombre, tabla, _, (usar, comprobar) in CAMBIOS:
        _alterar(nombre, tabla, usar, comprobar)


def downgrade() -> None:
    for nombre, tabla, (usar, comprobar), _ in CAMBIOS:
        _alterar(nombre, tabla, usar, comprobar)
