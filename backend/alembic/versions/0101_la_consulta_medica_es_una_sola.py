# ruff: noqa: E501  (politicas congeladas: expresiones SQL largas)
"""planes y catalogos: el beneficio es del plan, y la consulta medica es una sola

Unidad 72b (2026-12-20), problema de diseno 12 (6.5-06, 6.5-10 y 6.22-08). Respuesta 68 de TIMU
(2026-12-10): sea con TIMU, con una aliada o por reembolso, la consulta «aplica como consulta medica
dentro del plan». Hasta ahora el beneficio era de un tipo de servicio, asi que la consulta en casa y
la de la clinica tenian cupos separados. Ahora hay un catalogo de beneficios (`tipos_beneficio`),
cada tipo de servicio dice cual gasta y el plan da beneficios.

Datos: cada tipo de servicio pasa a gastar un beneficio con su codigo y su nombre, salvo los dos de
consulta, que gastan «Consulta médica». Los dos beneficios de consulta de un plan se funden en uno
(reglas decididas con el usuario el 2026-12-20): queda entera la fila que da mas consultas al ano
(sin tope es la que mas; una al mes son doce) y, si dan lo mismo, la de casa; sin sumar cupos ni
mezclar condiciones. La otra pasa a inactiva, como la que se reemplaza en Administracion: nada se
borra. La que queda dice en su detalle donde se presta, que era lo que decian las dos filas, si no
tenia ya un detalle (texto decidido con el usuario ese dia). Los servicios no se tocan: lo ya usado en el periodo, en casa o en la clinica, cuenta para el
cupo que queda.

`beneficios_plan.tipo_servicio_codigo` se queda, opcional, para que la version anterior de la API
siga leyendo los planes mientras se despliega esta; la quita una migracion posterior.

El downgrade devuelve las filas que esta fundio: son las inactivas que cambiaron en su misma
transaccion, la hora con que nacio el catalogo.

Revision ID: 0101
Revises: 0100
Create Date: 2026-12-20 12:00:00
"""

import sqlalchemy as sa

from alembic import op

revision = "0101"
down_revision = "0100"
branch_labels = None
depends_on = None

# (nombre, tabla, comando, rol, USING, WITH CHECK), de politicas(['tipos_beneficio'])
POLITICAS = [
    (
        "p_tipos_beneficio_select",
        "tipos_beneficio",
        "SELECT",
        "timu_app",
        "app_roles() && ARRAY['sistema', 'admin', 'administracion', 'aliada', 'atencion_cliente', 'auxiliar', 'comercial', 'familia', 'gerencia', 'medico', 'publico']",
        None,
    ),
    (
        "p_tipos_beneficio_insert",
        "tipos_beneficio",
        "INSERT",
        "timu_app",
        None,
        "app_roles() && ARRAY['sistema', 'admin']",
    ),
    (
        "p_tipos_beneficio_update",
        "tipos_beneficio",
        "UPDATE",
        "timu_app",
        "app_roles() && ARRAY['sistema', 'admin']",
        "app_roles() && ARRAY['sistema', 'admin']",
    ),
    (
        "p_tipos_beneficio_delete",
        "tipos_beneficio",
        "DELETE",
        "timu_app",
        "app_roles() && ARRAY['sistema']",
        None,
    ),
]

# La de la aliada la crea el catalogo despues de esta migracion: solo esta si se bajo y se vuelve a
# subir.
_CONSULTAS = "('consulta_domiciliaria', 'consulta_clinica', 'consulta_aliada')"
# El beneficio que gasta un tipo de servicio, por su codigo.
_GASTA = "CASE WHEN {0} IN " + _CONSULTAS + " THEN 'consulta_medica' ELSE {0} END"

_FUNDIR = """
UPDATE beneficios_plan SET activo = false, updated_at = now()
WHERE id IN (
    SELECT id FROM (
        SELECT id, row_number() OVER (
            PARTITION BY plan_id
            ORDER BY
                cupo IS NULL DESC,
                cupo * CASE WHEN periodo_cupo::text = 'mensual' THEN 12 ELSE 1 END DESC,
                tipo_servicio_codigo = 'consulta_domiciliaria' DESC
        ) AS puesto
        FROM beneficios_plan
        WHERE activo AND beneficio_codigo = 'consulta_medica'
    ) de_consulta
    WHERE puesto > 1
)
"""

DETALLE = "A domicilio o en nuestra clínica, según tu municipio."

# Solo donde se acaban de fundir dos filas, y sin pisar lo que escribio Administracion.
_DECIR_DONDE = f"""
UPDATE beneficios_plan v SET detalle = '{DETALLE}', updated_at = now()
WHERE v.activo AND v.beneficio_codigo = 'consulta_medica' AND v.detalle IS NULL
  AND EXISTS (
      SELECT 1 FROM beneficios_plan b
      WHERE b.plan_id = v.plan_id AND NOT b.activo AND b.beneficio_codigo = 'consulta_medica'
        AND b.updated_at = now())
"""

# Lo escrito con el beneficio y sin el tipo: el tipo del mismo codigo y, para la consulta, el de casa.
_DEVOLVER_EL_TIPO = """
UPDATE beneficios_plan SET tipo_servicio_codigo =
    CASE WHEN beneficio_codigo = 'consulta_medica' THEN 'consulta_domiciliaria'
         ELSE beneficio_codigo END
WHERE tipo_servicio_codigo IS NULL
"""

# Solo donde el plan conserva la consulta y nadie ha vuelto a dar ese tipo.
_SEPARAR = """
UPDATE beneficios_plan b SET activo = true, updated_at = now()
WHERE NOT b.activo AND b.beneficio_codigo = 'consulta_medica'
  AND b.updated_at = (SELECT created_at FROM tipos_beneficio WHERE codigo = 'consulta_medica')
  AND EXISTS (
      SELECT 1 FROM beneficios_plan v
      WHERE v.plan_id = b.plan_id AND v.activo AND v.beneficio_codigo = 'consulta_medica')
  AND NOT EXISTS (
      SELECT 1 FROM beneficios_plan v
      WHERE v.plan_id = b.plan_id AND v.activo
        AND v.tipo_servicio_codigo = b.tipo_servicio_codigo)
"""


def _literal(texto: str) -> str:
    return "'" + texto.replace("'", "''") + "'"


def upgrade() -> None:
    op.create_table(
        "tipos_beneficio",
        sa.Column("codigo", sa.String(length=40), nullable=False),
        sa.Column("nombre", sa.String(length=120), nullable=False),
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
        sa.CheckConstraint("btrim(nombre) <> ''", name=op.f("ck_tipos_beneficio_nombre_no_vacio")),
        sa.CheckConstraint(
            "uuid_extract_version(id) = 7", name=op.f("ck_tipos_beneficio_id_uuidv7")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_tipos_beneficio")),
        sa.UniqueConstraint("codigo", name=op.f("uq_tipos_beneficio_codigo")),
    )
    op.execute("ALTER TABLE tipos_beneficio ENABLE ROW LEVEL SECURITY")
    for nombre, tabla, comando, rol, usar, comprobar in POLITICAS:
        sql = f"CREATE POLICY {nombre} ON {tabla} FOR {comando} TO {rol}"
        if usar is not None:
            sql += f" USING ({usar})"
        if comprobar is not None:
            sql += f" WITH CHECK ({comprobar})"
        op.execute(sql)
        texto = f"USING ({usar}) WITH CHECK ({comprobar})"
        op.execute(f"COMMENT ON POLICY {nombre} ON {tabla} IS {_literal(texto)}")

    # Sobre una base vacia no hay tipos: los beneficios los carga el catalogo, como los tipos.
    op.execute(
        "INSERT INTO tipos_beneficio (codigo, nombre)"
        f" SELECT codigo, nombre FROM tipos_servicio WHERE codigo NOT IN {_CONSULTAS}"
        " UNION ALL SELECT 'consulta_medica', 'Consulta médica'"
        f" WHERE EXISTS (SELECT 1 FROM tipos_servicio WHERE codigo IN {_CONSULTAS})"
    )

    op.add_column("tipos_servicio", sa.Column("beneficio_codigo", sa.String(40)))
    op.execute(f"UPDATE tipos_servicio SET beneficio_codigo = {_GASTA.format('codigo')}")
    op.add_column("beneficios_plan", sa.Column("beneficio_codigo", sa.String(40)))
    op.execute(
        f"UPDATE beneficios_plan SET beneficio_codigo = {_GASTA.format('tipo_servicio_codigo')}"
    )
    op.execute(_FUNDIR)
    op.execute(_DECIR_DONDE)

    for tabla in ("tipos_servicio", "beneficios_plan"):
        op.alter_column(tabla, "beneficio_codigo", nullable=False)
        op.create_foreign_key(
            op.f(f"fk_{tabla}_beneficio_codigo_tipos_beneficio"),
            tabla,
            "tipos_beneficio",
            ["beneficio_codigo"],
            ["codigo"],
            onupdate="CASCADE",
        )
        op.create_index(op.f(f"ix_{tabla}_beneficio_codigo"), tabla, ["beneficio_codigo"])
    op.drop_index("uq_beneficios_plan_tipo_vigente", table_name="beneficios_plan")
    op.create_index(
        "uq_beneficios_plan_vigente",
        "beneficios_plan",
        ["plan_id", "beneficio_codigo"],
        unique=True,
        postgresql_where=sa.text("activo"),
    )
    op.alter_column("beneficios_plan", "tipo_servicio_codigo", nullable=True)


def downgrade() -> None:
    op.drop_index("uq_beneficios_plan_vigente", table_name="beneficios_plan")
    op.execute(_DEVOLVER_EL_TIPO)
    op.execute(_SEPARAR)
    op.execute(f"UPDATE beneficios_plan SET detalle = NULL WHERE detalle = '{DETALLE}'")
    op.alter_column("beneficios_plan", "tipo_servicio_codigo", nullable=False)
    op.create_index(
        "uq_beneficios_plan_tipo_vigente",
        "beneficios_plan",
        ["plan_id", "tipo_servicio_codigo"],
        unique=True,
        postgresql_where=sa.text("activo"),
    )
    for tabla in ("beneficios_plan", "tipos_servicio"):
        op.drop_column(tabla, "beneficio_codigo")
    op.drop_table("tipos_beneficio")
