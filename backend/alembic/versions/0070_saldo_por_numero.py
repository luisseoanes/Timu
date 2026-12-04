"""comunicaciones: el saldo de 360dialog agotado, por numero de TIMU

Unidad 63f (2026-12-04). Cada numero es un canal de 360dialog con su propio saldo (Funds): que
salga un mensaje por el de Comercial no dice que se recargo el de Atencion. La funcion de la 0068
pasa a contar por numero (`linea`); sigue siendo SECURITY DEFINER porque Administracion, que es
quien recarga, no lee `mensajes`.

Revision ID: 0070
Revises: 0069
Create Date: 2026-12-04 21:00:00
"""

import runpy
from pathlib import Path

from alembic import op

revision = "0070"
down_revision = "0069"
branch_labels = None
depends_on = None

WHATSAPP_SIN_SALDO = """
CREATE FUNCTION whatsapp_sin_saldo(prefijo text, desde timestamptz, numero linea_whats_app)
RETURNS TABLE (primero timestamptz, cuantos integer)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public, pg_temp AS $$
    WITH ultimo_enviado AS (
        SELECT id FROM mensajes
        WHERE canal = 'whatsapp' AND linea = numero AND direccion = 'saliente'
          AND created_at >= desde AND intentos > 0 AND estado IN ('enviado', 'entregado', 'leido')
        ORDER BY id DESC
        LIMIT 1
    )
    SELECT min(m.created_at), count(*)::integer
    FROM mensajes m
    WHERE m.canal = 'whatsapp' AND m.linea = numero AND m.direccion = 'saliente'
      AND m.created_at >= desde AND m.estado = 'fallido' AND m.error LIKE prefijo || '%'
      AND (NOT EXISTS (SELECT 1 FROM ultimo_enviado)
           OR m.id > (SELECT id FROM ultimo_enviado))
$$
"""
_FIRMA = "whatsapp_sin_saldo(text, timestamptz, linea_whats_app)"
_FIRMA_ANTERIOR = "whatsapp_sin_saldo(text, timestamptz)"


def upgrade() -> None:
    op.execute(f"DROP FUNCTION {_FIRMA_ANTERIOR}")
    op.execute(WHATSAPP_SIN_SALDO)
    op.execute(f"REVOKE ALL ON FUNCTION {_FIRMA} FROM PUBLIC")
    op.execute(f"GRANT EXECUTE ON FUNCTION {_FIRMA} TO timu_app")


def downgrade() -> None:
    anterior = runpy.run_path(str(Path(__file__).with_name("0068_saldo_de_whatsapp.py")))
    op.execute(f"DROP FUNCTION {_FIRMA}")
    op.execute(anterior["WHATSAPP_SIN_SALDO"])
    op.execute(f"REVOKE ALL ON FUNCTION {_FIRMA_ANTERIOR} FROM PUBLIC")
    op.execute(f"GRANT EXECUTE ON FUNCTION {_FIRMA_ANTERIOR} TO timu_app")
