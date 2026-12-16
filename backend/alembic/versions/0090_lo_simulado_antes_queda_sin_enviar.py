"""comunicaciones: lo que se simulo antes de la 0089 pasa a sin enviar

Unidad 8d-3 (decidido con el usuario el 2026-12-16). Antes de la 0089, sin la clave del numero de
WhatsApp o sin servidor de correo, el cliente no enviaba nada, guardaba `no_configurado` en
`id_externo` y el mensaje quedaba «enviado». En local y en staging toda la traza lo decia; en
produccion no hay ninguno, porque exige el numero desde siempre. Pasan a `sin_configurar`, sin
fecha de envio ni `id_externo`, con el porque de la 0089 en pasado.

Revision ID: 0090
Revises: 0089
Create Date: 2026-12-16 15:00:00
"""

from alembic import op

revision = "0090"
down_revision = "0089"
branch_labels = None
depends_on = None

_SIN = "La plataforma no tenía con qué enviarlo. "


def upgrade() -> None:
    op.execute(
        "UPDATE mensajes SET estado = 'sin_configurar', id_externo = NULL, enviado_en = NULL,"
        " error = CASE canal"
        f" WHEN 'email' THEN '{_SIN}Faltaba configurar el correo de la plataforma.'"
        f" ELSE '{_SIN}Faltaba conectar el número de WhatsApp.' END"
        " WHERE estado = 'enviado' AND id_externo = 'no_configurado'"
    )


def downgrade() -> None:
    # No se sabe cuales eran simulados y cuales se quedaron sin enviar despues: se quedan como
    # estan, y la 0089 al bajar los pasa todos a `fallido`, que tampoco salio.
    pass
