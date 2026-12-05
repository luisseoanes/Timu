# ruff: noqa: E501  (politicas congeladas: expresiones SQL largas)
"""aliadas: la clinica aliada ve si la familia que remitio tiene cobertura

Unidad 64a (2026-12-05). Respuesta de TIMU del 2026-12-04: congelado no hay ningun servicio del
plan, y una remision ya emitida deja de servir. La clinica lee los periodos sin cobertura de las
familias que le remitieron (app/core/permisos_db.py) para decir si la remision sirve hoy y para
rechazar una atencion hecha un dia sin cobertura.

Revision ID: 0075
Revises: 0074
Create Date: 2026-12-05 23:30:00
"""

from alembic import op

revision = "0075"
down_revision = "0074"
branch_labels = None
depends_on = None

_ANTES = "app_rol() IN ('sistema', 'admin', 'atencion_cliente', 'comercial', 'gerencia', 'medico', 'operaciones') OR (app_rol() = 'familia' AND (familia_id = app_familia()))"
_AHORA = "app_rol() IN ('sistema', 'admin', 'atencion_cliente', 'comercial', 'gerencia', 'medico', 'operaciones') OR (app_rol() = 'aliada' AND (familia_id IN (SELECT familia_id FROM remisiones_aliadas WHERE clinica_id = app_clinica()))) OR (app_rol() = 'familia' AND (familia_id = app_familia()))"


def _literal(texto: str) -> str:
    return "'" + texto.replace("'", "''") + "'"


def _alterar(usar: str) -> None:
    nombre, tabla = "p_periodos_sin_cobertura_select", "periodos_sin_cobertura"
    op.execute(f"ALTER POLICY {nombre} ON {tabla} USING ({usar})")
    op.execute(
        f"COMMENT ON POLICY {nombre} ON {tabla} IS {_literal(f'USING ({usar}) WITH CHECK (None)')}"
    )


def upgrade() -> None:
    _alterar(_AHORA)


def downgrade() -> None:
    _alterar(_ANTES)
