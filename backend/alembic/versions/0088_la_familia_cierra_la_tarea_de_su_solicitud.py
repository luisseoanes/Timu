# ruff: noqa: E501  (politicas congeladas: expresiones SQL largas)
"""tareas: la familia cierra la tarea de la solicitud que cancela

Unidad 8d-1 (2026-12-15, problema de diseno 14). La familia cancela su solicitud desde el portal, y
la tarea de Atencion «Programar o rechazar la solicitud» se cierra sola, como cuando cancela el
equipo. El perfil familia leia y creaba las tareas de su familia, pero no las actualizaba, y cerrar
la tarea daba 500. Decidido con el usuario ese dia: la familia actualiza las tareas de su familia,
con la misma condicion con que ya las lee (congelada aqui).

Revision ID: 0088
Revises: 0087
Create Date: 2026-12-15 17:00:00
"""

from alembic import op

revision = "0088"
down_revision = "0087"
branch_labels = None
depends_on = None

_EQUIPO = (
    "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente', 'comercial', 'medico']"
)
_LA_SUYA = f"{_EQUIPO} OR ('familia' = ANY (app_roles()) AND (familia_id = app_familia()))"

# (nombre, tabla, (USING, WITH CHECK) anterior, (USING, WITH CHECK) nueva)
CAMBIOS = [("p_tareas_update", "tareas", (_EQUIPO, _EQUIPO), (_LA_SUYA, _LA_SUYA))]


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
