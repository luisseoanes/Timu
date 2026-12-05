"""afiliaciones: Comercial aprueba cada afiliacion en linea antes de activarla

Unidad 66 (2026-12-05). Respuesta 52 de TIMU (2026-12-04): cada afiliacion nueva la revisa y la
aprueba Comercial antes de activarla. El registro en linea con el formulario lleno queda
`por_aprobar` (la familia, con `por_aprobar_desde`, lo ve en su portal), y Comercial la aprueba
(`completada`) o la rechaza con su motivo (`rechazada`). El motivo puede nombrar a la familia:
anonimizar_familia() lo borra; las dos versiones de la funcion salen de la 0072 (la anterior) y
de aqui.

Revision ID: 0073
Revises: 0072
Create Date: 2026-12-05 18:00:00
"""

import runpy
from pathlib import Path

import sqlalchemy as sa

from alembic import op

revision = "0073"
down_revision = "0072"
branch_labels = None
depends_on = None

_ANTERIOR: str = runpy.run_path(str(Path(__file__).with_name("0072_archivos_de_whatsapp.py")))[
    "_ANONIMIZAR"
]
_CAMBIOS = (
    (
        "        contacto_email = NULL\n    WHERE familia_id = p_familia;",
        "        contacto_email = NULL,\n"
        "        rechazo_motivo = CASE WHEN rechazo_motivo IS NULL THEN NULL ELSE v_anonimo END\n"
        "    WHERE familia_id = p_familia;",
    ),
    (
        "'contacto_nombre', 'contacto_telefono', 'contacto_email', 'payload'",
        "'contacto_nombre', 'contacto_telefono', 'contacto_email', 'payload', 'rechazo_motivo'",
    ),
)
_ANONIMIZAR = _ANTERIOR
for _antes, _ahora in _CAMBIOS:
    assert _ANONIMIZAR.count(_antes) == 1, _antes
    _ANONIMIZAR = _ANONIMIZAR.replace(_antes, _ahora)

ARISTAS = [
    ("solicitudes_afiliacion", "estado", "pagada", "por_aprobar"),
    ("solicitudes_afiliacion", "estado", "por_aprobar", "completada"),
    ("solicitudes_afiliacion", "estado", "por_aprobar", "rechazada"),
    ("solicitudes_afiliacion", "estado", "por_aprobar", "error"),
]


def upgrade() -> None:
    # Los valores nuevos solo se comparan como texto en esta migracion: ADD VALUE admite la
    # transaccion. IF NOT EXISTS: el downgrade no los quita (abajo).
    op.execute("ALTER TYPE estado_solicitud ADD VALUE IF NOT EXISTS 'por_aprobar' AFTER 'pagada'")
    op.execute("ALTER TYPE estado_solicitud ADD VALUE IF NOT EXISTS 'rechazada'")
    op.add_column("solicitudes_afiliacion", sa.Column("decidida_en", sa.DateTime(timezone=True)))
    op.add_column("solicitudes_afiliacion", sa.Column("decidida_por_id", sa.Uuid()))
    op.add_column("solicitudes_afiliacion", sa.Column("rechazo_motivo", sa.Text()))
    op.create_foreign_key(
        op.f("fk_solicitudes_afiliacion_decidida_por_id_usuarios"),
        "solicitudes_afiliacion",
        "usuarios",
        ["decidida_por_id"],
        ["id"],
    )
    op.create_index(
        op.f("ix_solicitudes_afiliacion_decidida_por_id"),
        "solicitudes_afiliacion",
        ["decidida_por_id"],
    )
    op.execute(
        "ALTER TABLE solicitudes_afiliacion ADD CONSTRAINT"
        " ck_solicitudes_afiliacion_rechazada_con_motivo CHECK (estado::text <> 'rechazada'"
        " OR (rechazo_motivo IS NOT NULL AND btrim(rechazo_motivo) <> ''"
        " AND decidida_en IS NOT NULL))"
    )
    op.add_column("familias", sa.Column("por_aprobar_desde", sa.DateTime(timezone=True)))
    for tabla, columna, desde, hacia in ARISTAS:
        op.execute(
            "INSERT INTO transiciones_estado (tabla, columna, desde, hacia)"
            f" VALUES ('{tabla}', '{columna}', '{desde}', '{hacia}')"
        )
    op.execute(_ANONIMIZAR)


def downgrade() -> None:
    op.execute(_ANTERIOR)
    for tabla, columna, desde, hacia in ARISTAS:
        op.execute(
            f"DELETE FROM transiciones_estado WHERE tabla = '{tabla}' AND columna = '{columna}'"
            f" AND desde = '{desde}' AND hacia = '{hacia}'"
        )
    op.drop_column("familias", "por_aprobar_desde")
    op.execute(
        "ALTER TABLE solicitudes_afiliacion"
        " DROP CONSTRAINT ck_solicitudes_afiliacion_rechazada_con_motivo"
    )
    op.drop_index(
        op.f("ix_solicitudes_afiliacion_decidida_por_id"), table_name="solicitudes_afiliacion"
    )
    op.drop_constraint(
        op.f("fk_solicitudes_afiliacion_decidida_por_id_usuarios"),
        "solicitudes_afiliacion",
        type_="foreignkey",
    )
    op.drop_column("solicitudes_afiliacion", "rechazo_motivo")
    op.drop_column("solicitudes_afiliacion", "decidida_por_id")
    op.drop_column("solicitudes_afiliacion", "decidida_en")
    # Los valores 'por_aprobar' y 'rechazada' del tipo se quedan, como en la 0072: rehacer el
    # tipo choca con las politicas RLS que leen el estado, y el trigger de transiciones no deja
    # mover a otro estado una solicitud que ya este en ellos.
