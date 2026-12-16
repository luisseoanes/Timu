"""comunicaciones: la plantilla del codigo de ingreso, con el texto fijo de Meta

Unidad 8d-3 (2026-12-16, IB-30 del inventario de promesas). Meta da a las plantillas de
autenticacion un texto fijo con el codigo como unica variable y un boton para copiarlo. La que
sembro datos_demo en local y en staging llevaba el nombre y el codigo, asi que Meta no la tenia y
el codigo no llegaba. Se pone al dia la que conserva el texto sembrado; una editada no se toca.

Revision ID: 0091
Revises: 0090
Create Date: 2026-12-16 18:00:00
"""

import json

import sqlalchemy as sa

from alembic import op

revision = "0091"
down_revision = "0090"
branch_labels = None
depends_on = None

ANTES = (
    "Hola {{1}}, tu código para entrar a TIMU es {{2}}. No lo compartas.",
    ["nombre", "codigo"],
)
AHORA = ("Tu código de verificación es *{{1}}*. Por tu seguridad, no lo compartas.", ["codigo"])


def _cambiar(de: tuple[str, list[str]], a: tuple[str, list[str]]) -> None:
    op.execute(
        sa.text(
            "UPDATE plantillas_whatsapp SET cuerpo = :nuevo, variables = CAST(:variables AS jsonb)"
            " WHERE nombre = 'codigo_ingreso' AND cuerpo = :cuerpo"
        ).bindparams(cuerpo=de[0], nuevo=a[0], variables=json.dumps(a[1]))
    )


def upgrade() -> None:
    _cambiar(ANTES, AHORA)


def downgrade() -> None:
    _cambiar(AHORA, ANTES)
