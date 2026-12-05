"""comunicaciones: la foto, el audio, el video o el PDF que llega con un mensaje de WhatsApp

Unidad 63e-1 (2026-12-05). El worker descarga de 360dialog lo que llega (y lo que el equipo
manda desde la app) y lo guarda como `archivo`, unido a su mensaje. Decidido con el usuario el
2026-11-30 (problema 13) y el 2026-12-05: el archivo sigue a su mensaje, asi que
anonimizar_familia() lo purga con los demas ficheros de la familia; las dos versiones de la
funcion salen de la 0037 (la anterior) y de aqui.

Revision ID: 0072
Revises: 0071
Create Date: 2026-12-05 14:00:00
"""

import runpy
from pathlib import Path

import sqlalchemy as sa

from alembic import op

revision = "0072"
down_revision = "0071"
branch_labels = None
depends_on = None

_ANTERIOR: str = runpy.run_path(
    str(Path(__file__).with_name("0037_alta_de_peludos_desde_el_portal.py"))
)["_ANONIMIZAR"]

_PURGADOS_ANTES = """                UNION SELECT archivo_id FROM documentos_familia
                      WHERE familia_id = p_familia AND categoria <> 'examen_externo'
            )"""
_PURGADOS_AHORA = """                UNION SELECT archivo_id FROM documentos_familia
                      WHERE familia_id = p_familia AND categoria <> 'examen_externo'
                -- Lo que llego o salio por WhatsApp con sus mensajes (unidad 63e).
                UNION SELECT archivo_id FROM mensajes WHERE id = ANY (v_mensajes)
            )"""
assert _ANTERIOR.count(_PURGADOS_ANTES) == 1
_ANONIMIZAR = _ANTERIOR.replace(_PURGADOS_ANTES, _PURGADOS_AHORA)


def upgrade() -> None:
    # El valor nuevo no se usa en esta migracion: ADD VALUE admite la transaccion.
    # IF NOT EXISTS: el downgrade no lo quita (abajo), y se puede volver a aplicar.
    op.execute("ALTER TYPE proposito_archivo ADD VALUE IF NOT EXISTS 'whatsapp'")
    op.add_column("mensajes", sa.Column("archivo_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        op.f("fk_mensajes_archivo_id_archivos"), "mensajes", "archivos", ["archivo_id"], ["id"]
    )
    op.create_index(op.f("ix_mensajes_archivo_id"), "mensajes", ["archivo_id"])
    op.execute(_ANONIMIZAR)


def downgrade() -> None:
    op.execute(_ANTERIOR)
    op.drop_index(op.f("ix_mensajes_archivo_id"), table_name="mensajes")
    op.drop_constraint(op.f("fk_mensajes_archivo_id_archivos"), "mensajes", type_="foreignkey")
    op.drop_column("mensajes", "archivo_id")
    # El valor 'whatsapp' del tipo se queda: rehacer el tipo choca con la politica RLS de
    # `archivos`, que lee `proposito`. Sus archivos quedan como constancia, sin mensaje.
