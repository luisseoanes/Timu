"""comunicaciones: Administracion ve si se acabo el saldo de 360dialog sin leer los mensajes

Unidad 63 (2026-12-03). A cero, 360dialog detiene todo lo que sale, tambien los avisos de la
operacion, y quien lo resuelve es Administracion, que no lee `mensajes` (su contenido es de la
conversacion con las familias). Esta funcion, SECURITY DEFINER como comercial_con_menos_carga(),
devuelve solo desde cuando no sale nada por falta de saldo y cuantos mensajes no salieron, contando
desde el ultimo que si salio (enviado por la plataforma: las copias de la app no gastan saldo). La
logica que marca un fallo de saldo sigue en Python (comunicaciones.SIN_SALDO).

Revision ID: 0068
Revises: 0067
Create Date: 2026-12-03 19:00:00
"""

from alembic import op

revision = "0068"
down_revision = "0067"
branch_labels = None
depends_on = None

WHATSAPP_SIN_SALDO = """
CREATE FUNCTION whatsapp_sin_saldo(prefijo text, desde timestamptz)
RETURNS TABLE (primero timestamptz, cuantos integer)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public, pg_temp AS $$
    WITH ultimo_enviado AS (
        SELECT id FROM mensajes
        WHERE canal = 'whatsapp' AND direccion = 'saliente' AND created_at >= desde
          AND intentos > 0 AND estado IN ('enviado', 'entregado', 'leido')
        ORDER BY id DESC
        LIMIT 1
    )
    SELECT min(m.created_at), count(*)::integer
    FROM mensajes m
    WHERE m.canal = 'whatsapp' AND m.direccion = 'saliente' AND m.created_at >= desde
      AND m.estado = 'fallido' AND m.error LIKE prefijo || '%'
      AND (NOT EXISTS (SELECT 1 FROM ultimo_enviado)
           OR m.id > (SELECT id FROM ultimo_enviado))
$$
"""


def upgrade() -> None:
    op.execute(WHATSAPP_SIN_SALDO)
    op.execute("REVOKE ALL ON FUNCTION whatsapp_sin_saldo(text, timestamptz) FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION whatsapp_sin_saldo(text, timestamptz) TO timu_app")


def downgrade() -> None:
    op.execute("DROP FUNCTION whatsapp_sin_saldo(text, timestamptz)")
