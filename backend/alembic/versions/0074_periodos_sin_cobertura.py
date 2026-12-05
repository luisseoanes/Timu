# ruff: noqa: E501  (politicas congeladas: expresiones SQL largas)
"""cartera: los periodos sin cobertura y la espera de 24 horas habiles para reactivar

Unidad 64b (2026-12-05). Respuestas 48 y 59 de TIMU: la cobertura vuelve 24 horas habiles
despues de confirmado el pago. `periodos_sin_cobertura` guarda desde que se congela un contrato
hasta que vuelve a cubrir, con RLS de app/core/permisos_db.py (escritas aqui, congeladas): la
familia ve solo los suyos.

Datos: cada contrato que ya esta congelado abre su periodo desde que se congelo (la auditoria
del cambio de estado o, sin ella, su ultima modificacion). Y las dos plantillas que sembro
`datos_demo` con el texto de antes («se reactiva enseguida» y la reactivacion sin fecha) pasan
al de ahora, con la fecha como segunda variable; las que edito Administracion no se tocan.

Revision ID: 0074
Revises: 0073
Create Date: 2026-12-05 22:00:00
"""

import json

import sqlalchemy as sa

from alembic import op

revision = "0074"
down_revision = "0073"
branch_labels = None
depends_on = None

# (nombre, tabla, comando, rol, USING, WITH CHECK), de politicas(['periodos_sin_cobertura'])
POLITICAS = [
    (
        "p_periodos_sin_cobertura_select",
        "periodos_sin_cobertura",
        "SELECT",
        "timu_app",
        "app_rol() IN ('sistema', 'admin', 'atencion_cliente', 'comercial', 'gerencia', 'medico', 'operaciones') OR (app_rol() = 'familia' AND (familia_id = app_familia()))",
        None,
    ),
    (
        "p_periodos_sin_cobertura_insert",
        "periodos_sin_cobertura",
        "INSERT",
        "timu_app",
        None,
        "app_rol() IN ('sistema', 'atencion_cliente', 'comercial')",
    ),
    (
        "p_periodos_sin_cobertura_update",
        "periodos_sin_cobertura",
        "UPDATE",
        "timu_app",
        "app_rol() IN ('sistema', 'atencion_cliente', 'comercial')",
        "app_rol() IN ('sistema', 'atencion_cliente', 'comercial')",
    ),
    (
        "p_periodos_sin_cobertura_delete",
        "periodos_sin_cobertura",
        "DELETE",
        "timu_app",
        "app_rol() IN ('sistema')",
        None,
    ),
]

# (nombre, cuerpo y variables de antes, cuerpo y variables de ahora)
PLANTILLAS = [
    (
        "afiliacion_congelada",
        (
            "Hola {{1}}, tu plan TIMU quedó congelado por el saldo pendiente. Al pagar se reactiva "
            "enseguida.",
            ["titular"],
        ),
        (
            "Hola {{1}}, tu plan TIMU quedó congelado por el saldo pendiente. Al pagar, la "
            "cobertura vuelve 24 horas hábiles después.",
            ["titular"],
        ),
    ),
    (
        "afiliacion_reactivada",
        (
            "Hola {{1}}, recibimos tu pago: tu plan TIMU está activo otra vez. ¡Gracias!",
            ["titular"],
        ),
        (
            "Hola {{1}}, recibimos tu pago: la cobertura de tu plan TIMU vuelve {{2}}. ¡Gracias!",
            ["titular", "desde"],
        ),
    ),
]


def _literal(texto: str) -> str:
    return "'" + texto.replace("'", "''") + "'"


def _cambiar_plantillas(de: int, a: int) -> None:
    for nombre, *versiones in PLANTILLAS:
        cuerpo, _ = versiones[de]
        nuevo, variables = versiones[a]
        op.execute(
            sa.text(
                "UPDATE plantillas_whatsapp SET cuerpo = :nuevo, variables = CAST(:variables AS jsonb)"
                " WHERE nombre = :nombre AND cuerpo = :cuerpo"
            ).bindparams(nombre=nombre, cuerpo=cuerpo, nuevo=nuevo, variables=json.dumps(variables))
        )


def upgrade() -> None:
    op.create_table(
        "periodos_sin_cobertura",
        sa.Column("contrato_id", sa.Uuid(), nullable=False),
        sa.Column("familia_id", sa.Uuid(), nullable=False),
        sa.Column("desde", sa.DateTime(timezone=True), nullable=False),
        sa.Column("hasta", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "hasta IS NULL OR hasta > desde", name=op.f("ck_periodos_sin_cobertura_hasta_posterior")
        ),
        sa.CheckConstraint(
            "uuid_extract_version(id) = 7", name=op.f("ck_periodos_sin_cobertura_id_uuidv7")
        ),
        sa.ForeignKeyConstraint(
            ["contrato_id"],
            ["contratos.id"],
            name=op.f("fk_periodos_sin_cobertura_contrato_id_contratos"),
        ),
        sa.ForeignKeyConstraint(
            ["familia_id"],
            ["familias.id"],
            name=op.f("fk_periodos_sin_cobertura_familia_id_familias"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_periodos_sin_cobertura")),
    )
    for columna in ("contrato_id", "familia_id"):
        op.create_index(f"ix_periodos_sin_cobertura_{columna}", "periodos_sin_cobertura", [columna])
    op.create_index(
        "uq_periodos_sin_cobertura_uno_abierto",
        "periodos_sin_cobertura",
        ["contrato_id"],
        unique=True,
        postgresql_where=sa.text("hasta IS NULL"),
    )
    op.execute("ALTER TABLE periodos_sin_cobertura ENABLE ROW LEVEL SECURITY")
    for nombre, tabla, comando, rol, usar, comprobar in POLITICAS:
        sql = f"CREATE POLICY {nombre} ON {tabla} FOR {comando} TO {rol}"
        if usar is not None:
            sql += f" USING ({usar})"
        if comprobar is not None:
            sql += f" WITH CHECK ({comprobar})"
        op.execute(sql)
        texto = f"USING ({usar}) WITH CHECK ({comprobar})"
        op.execute(f"COMMENT ON POLICY {nombre} ON {tabla} IS {_literal(texto)}")
    # Los ya congelados: desde el ultimo cambio a congelada que registro la auditoria.
    op.execute(
        "INSERT INTO periodos_sin_cobertura (contrato_id, familia_id, desde)"
        " SELECT c.id, c.familia_id, COALESCE(("
        "   SELECT max(a.created_at) FROM auditoria a"
        "   WHERE a.entidad = 'contratos' AND a.entidad_id = c.id::text"
        "   AND a.accion = 'cambio_estado'"
        "   AND a.cambios -> 'estado' ->> 1 = 'congelada'"
        " ), c.updated_at)"
        " FROM contratos c WHERE c.estado = 'congelada'"
    )
    _cambiar_plantillas(0, 1)


def downgrade() -> None:
    _cambiar_plantillas(1, 0)
    op.drop_table("periodos_sin_cobertura")
