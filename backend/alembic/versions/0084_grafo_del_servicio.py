"""servicios: la autorizacion va antes de programar, y Confirmado y No autorizado son estados

Unidad 6a (2026-12-10), problemas de diseno 9 y 2. El servicio gana `autorizado`, `confirmado` y
`no_autorizado`; se cierra el atajo de `pendiente_autorizacion` a `agendado` (6.6-09), que deja
ir por `autorizado` o cerrarse en `no_autorizado`; y de `confirmado` se sigue como de `agendado`.
El pendiente que no se autoriza pasa de `rechazado` a `no_autorizado`, el mismo nombre que el
servicio (6.10-09), con lo que ya estaba en la base. Los datos de los servicios no se migran
aqui: lo que cada uno espera depende de las autorizaciones por tipo, que llegan con la unidad 7.

Revision ID: 0084
Revises: 0083
Create Date: 2026-12-10 19:00:00
"""

from alembic import op

revision = "0084"
down_revision = "0083"
branch_labels = None
depends_on = None

QUITADAS = [("servicios", "estado", "pendiente_autorizacion", "agendado")]
NUEVAS = [
    ("servicios", "estado", "pendiente_autorizacion", "autorizado"),
    ("servicios", "estado", "pendiente_autorizacion", "no_autorizado"),
    ("servicios", "estado", "autorizado", "agendado"),
    ("servicios", "estado", "autorizado", "cancelado"),
    ("servicios", "estado", "agendado", "confirmado"),
    ("servicios", "estado", "confirmado", "en_ruta"),
    ("servicios", "estado", "confirmado", "en_atencion"),
    ("servicios", "estado", "confirmado", "reprogramado"),
    ("servicios", "estado", "confirmado", "cancelado"),
]


def _insertar(aristas: list[tuple[str, str, str, str]]) -> None:
    for tabla, columna, desde, hacia in aristas:
        op.execute(
            "INSERT INTO transiciones_estado (tabla, columna, desde, hacia)"
            f" VALUES ('{tabla}', '{columna}', '{desde}', '{hacia}')"
        )


def _borrar(aristas: list[tuple[str, str, str, str]]) -> None:
    for tabla, columna, desde, hacia in aristas:
        op.execute(
            f"DELETE FROM transiciones_estado WHERE tabla = '{tabla}' AND columna = '{columna}'"
            f" AND desde = '{desde}' AND hacia = '{hacia}'"
        )


def _renombrar_pendiente(antes: str, ahora: str) -> None:
    # El valor cambia de nombre en el tipo, y con el todas las filas que lo tienen; la arista
    # del trigger guarda el texto, asi que se cambia aparte.
    op.execute(f"ALTER TYPE estado_pendiente RENAME VALUE '{antes}' TO '{ahora}'")
    op.execute(
        f"UPDATE transiciones_estado SET hacia = '{ahora}'"
        f" WHERE tabla = 'pendientes' AND columna = 'estado' AND hacia = '{antes}'"
    )


def upgrade() -> None:
    # Los valores nuevos solo se comparan como texto en esta migracion: ADD VALUE admite la
    # transaccion. IF NOT EXISTS: el downgrade no los quita (abajo).
    for valor in ("autorizado", "confirmado", "no_autorizado"):
        op.execute(f"ALTER TYPE estado_servicio ADD VALUE IF NOT EXISTS '{valor}'")
    _borrar(QUITADAS)
    _insertar(NUEVAS)
    _renombrar_pendiente("rechazado", "no_autorizado")


def downgrade() -> None:
    _renombrar_pendiente("no_autorizado", "rechazado")
    _borrar(NUEVAS)
    _insertar(QUITADAS)
    # Los valores nuevos de estado_servicio se quedan, como en la 0073: rehacer el tipo choca con
    # las politicas RLS que leen el estado, y el trigger no deja mover a otro estado un servicio
    # que ya este en ellos.
