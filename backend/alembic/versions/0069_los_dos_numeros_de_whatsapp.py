"""comunicaciones: cada mensaje y cada ventana de 24 horas, en uno de los dos numeros de TIMU

Unidad 63f (2026-12-04). TIMU tiene dos numeros de WhatsApp (respuesta 54): Atencion al Afiliado
y Comercial. Cada uno es un canal de 360dialog con su clave, y Meta abre la ventana de 24 horas
por numero de empresa, asi que la conversacion pasa a ser de una persona con un numero.

Lo que ya existe venia de un solo numero, el del bot: pasa al de Comercial, salvo las plantillas,
que desde ahora salen por Atencion. El correo no tiene numero (CHECK). El downgrade deja una
conversacion por telefono, la mas reciente.

Revision ID: 0069
Revises: 0068
Create Date: 2026-12-04 20:00:00
"""

import sqlalchemy as sa

from alembic import op

revision = "0069"
down_revision = "0068"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE TYPE linea_whats_app AS ENUM ('atencion', 'comercial')")
    linea = sa.Enum(name="linea_whats_app", create_type=False)

    op.add_column("mensajes", sa.Column("linea", linea, nullable=True))
    op.execute(
        "UPDATE mensajes SET linea = CASE WHEN plantilla IS NULL"
        " THEN 'comercial' ELSE 'atencion' END::linea_whats_app WHERE canal = 'whatsapp'"
    )
    op.execute(
        "ALTER TABLE mensajes ADD CONSTRAINT ck_mensajes_linea_solo_whatsapp"
        " CHECK ((canal = 'whatsapp') = (linea IS NOT NULL))"
    )

    op.add_column(
        "conversaciones_whatsapp",
        sa.Column("linea", linea, nullable=False, server_default="comercial"),
    )
    op.alter_column("conversaciones_whatsapp", "linea", server_default=None)
    op.drop_constraint(
        "uq_conversaciones_whatsapp_telefono", "conversaciones_whatsapp", type_="unique"
    )
    op.create_index(
        "uq_conversaciones_whatsapp_telefono_linea",
        "conversaciones_whatsapp",
        ["telefono", "linea"],
        unique=True,
    )


def downgrade() -> None:
    op.execute(
        "DELETE FROM conversaciones_whatsapp a USING conversaciones_whatsapp b"
        " WHERE a.telefono = b.telefono AND (a.ultimo_entrante_en, a.id)"
        " < (b.ultimo_entrante_en, b.id)"
    )
    op.drop_index("uq_conversaciones_whatsapp_telefono_linea", "conversaciones_whatsapp")
    op.create_unique_constraint(
        "uq_conversaciones_whatsapp_telefono", "conversaciones_whatsapp", ["telefono"]
    )
    op.drop_column("conversaciones_whatsapp", "linea")
    op.execute("ALTER TABLE mensajes DROP CONSTRAINT ck_mensajes_linea_solo_whatsapp")
    op.drop_column("mensajes", "linea")
    op.execute("DROP TYPE linea_whats_app")
