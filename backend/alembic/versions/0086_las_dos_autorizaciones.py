# ruff: noqa: E501  (politicas congeladas: expresiones SQL largas)
"""servicios: la autorizacion del profesional y la de la familia, antes de programar

Unidad 7 (2026-12-11), problema de diseno 9 (6.5-02, 6.5-11 y 6.6-09). Cada tipo de servicio dice
si pide la autorizacion de la familia (`autorizacion_familia`), ademas de la del profesional
(`requiere_autorizacion`); el servicio la copia al crearse y guarda quien la registro, cuando y por
que medio. Mientras espera, su fecha es una propuesta y no ocupa cupo.

Datos, decidido con el usuario el 2026-12-11. Lo agendado sin la autorizacion que pedia (entro por
el atajo que cerro la 0084) vuelve a esperarla y sale de su ruta si esta no ha arrancado (la parada
queda omitida, al final); lo que ya tenia su autorizacion se queda como estaba, y lo de una ruta en
curso no se toca. Lo que ya existe no pide la de la familia. El downgrade no devuelve esos
servicios a la agenda: ya no tienen su cupo.

La regla sembrada `servicio_requiere_autorizacion` mandaba toda espera al medico: pasa a mirar si
falta la del profesional, si Administracion no la edito. La de la familia la siembra `inicializar`.

El medico lee la agenda y bloquea la franja (RLS, congeladas aqui): si su autorizacion es la
ultima, el servicio toma su cupo en ese momento.

Revision ID: 0086
Revises: 0085
Create Date: 2026-12-11 18:00:00
"""

import json

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0086"
down_revision = "0085"
branch_labels = None
depends_on = None

# (nombre, tabla, (USING, WITH CHECK) anterior, (USING, WITH CHECK) nueva)
CAMBIOS = [
    (
        "p_bloqueos_agenda_select",
        "bloqueos_agenda",
        ("app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente', 'familia']", None),
        (
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente', 'familia', 'medico']",
            None,
        ),
    ),
    (
        "p_franjas_agenda_select",
        "franjas_agenda",
        ("app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente', 'familia']", None),
        (
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente', 'familia', 'medico']",
            None,
        ),
    ),
    (
        "p_franjas_agenda_update",
        "franjas_agenda",
        (
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente', 'familia']",
            "app_roles() && ARRAY['sistema', 'administracion']",
        ),
        (
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente', 'familia', 'medico']",
            "app_roles() && ARRAY['sistema', 'administracion']",
        ),
    ),
]

_ESPERA = {"campo": "estado_nuevo", "op": "eq", "valor": "pendiente_autorizacion"}
CONDICION_ANTERIOR = _ESPERA
CONDICION_NUEVA = {
    "todas": [_ESPERA, {"campo": "falta_autorizacion_profesional", "op": "eq", "valor": True}]
}

CHECKS = {
    "no_autorizado_con_motivo": "estado::text <> 'no_autorizado' OR motivo_estado IS NOT NULL",
    "familia_autorizo_con_medio": "familia_autorizo_en IS NULL OR familia_autorizo_medio IS NOT NULL",
}

MOTIVO_PARADA = "Espera su autorización: la ruta no la visita hasta que se autorice y se programe"


def _literal(texto: str) -> str:
    return "'" + texto.replace("'", "''") + "'"


def _alterar(nombre: str, tabla: str, usar: str | None, comprobar: str | None) -> None:
    sql = f"ALTER POLICY {nombre} ON {tabla}"
    if usar is not None:
        sql += f" USING ({usar})"
    if comprobar is not None:
        sql += f" WITH CHECK ({comprobar})"
    op.execute(sql)
    texto = f"USING ({usar}) WITH CHECK ({comprobar})"
    op.execute(f"COMMENT ON POLICY {nombre} ON {tabla} IS {_literal(texto)}")


def _regla(de: dict, a: dict) -> None:
    op.execute(
        sa.text(
            "UPDATE reglas SET condicion = CAST(:a AS jsonb)"
            " WHERE codigo = 'servicio_requiere_autorizacion' AND condicion = CAST(:de AS jsonb)"
        ).bindparams(de=json.dumps(de), a=json.dumps(a))
    )


def upgrade() -> None:
    op.add_column(
        "tipos_servicio",
        sa.Column("autorizacion_familia", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    op.alter_column("tipos_servicio", "autorizacion_familia", server_default=None)
    op.add_column(
        "servicios",
        sa.Column(
            "pide_autorizacion_familia", sa.Boolean(), server_default=sa.false(), nullable=False
        ),
    )
    op.alter_column("servicios", "pide_autorizacion_familia", server_default=None)
    op.add_column("servicios", sa.Column("familia_autorizo_en", sa.DateTime(timezone=True)))
    op.add_column("servicios", sa.Column("familia_autorizo_por_id", sa.Uuid()))
    op.add_column(
        "servicios",
        sa.Column(
            "familia_autorizo_medio",
            postgresql.ENUM(name="medio_autorizacion", create_type=False),
        ),
    )
    op.create_foreign_key(
        op.f("fk_servicios_familia_autorizo_por_id_usuarios"),
        "servicios",
        "usuarios",
        ["familia_autorizo_por_id"],
        ["id"],
    )
    op.create_index(
        op.f("ix_servicios_familia_autorizo_por_id"), "servicios", ["familia_autorizo_por_id"]
    )
    for nombre, condicion in CHECKS.items():
        op.execute(
            f"ALTER TABLE servicios ADD CONSTRAINT ck_servicios_{nombre} CHECK ({condicion})"
        )
    for nombre, tabla, _, (usar, comprobar) in CAMBIOS:
        _alterar(nombre, tabla, usar, comprobar)
    _regla(CONDICION_ANTERIOR, CONDICION_NUEVA)

    # Lo agendado sin su autorizacion, fuera de una ruta en curso, vuelve a esperarla. Agendado a
    # la espera no es una transicion del grafo (la aplicacion no la hace): solo esta migracion.
    op.execute(
        "CREATE TEMP TABLE _vuelven ON COMMIT DROP AS"
        " SELECT s.id, s.ruta_id FROM servicios s LEFT JOIN rutas r ON r.id = s.ruta_id"
        " WHERE s.estado = 'agendado' AND s.requiere_autorizacion AND NOT s.autorizado"
        " AND (s.ruta_id IS NULL OR r.estado = 'planificada')"
    )
    op.execute(
        "UPDATE paradas_ruta p SET estado = 'omitida', motivo_omision = "
        f"{_literal(MOTIVO_PARADA)} FROM _vuelven v"
        " WHERE p.servicio_id = v.id AND p.ruta_id = v.ruta_id AND p.estado = 'pendiente'"
    )
    # Lo pendiente sigue, lo omitido va al final (como `rutas._renumerar`).
    op.execute(
        "UPDATE paradas_ruta p SET orden = n.orden FROM ("
        " SELECT id, row_number() OVER (PARTITION BY ruta_id"
        " ORDER BY (estado = 'omitida'), orden) AS orden"
        " FROM paradas_ruta WHERE ruta_id IN (SELECT ruta_id FROM _vuelven)) n"
        " WHERE p.id = n.id AND p.orden <> n.orden"
    )
    op.execute("ALTER TABLE servicios DISABLE TRIGGER tr_servicios_transicion_estado")
    op.execute(
        "UPDATE servicios s SET estado = 'pendiente_autorizacion', ruta_id = NULL,"
        " profesional_id = NULL FROM _vuelven v WHERE s.id = v.id"
    )
    op.execute("ALTER TABLE servicios ENABLE TRIGGER tr_servicios_transicion_estado")


def downgrade() -> None:
    _regla(CONDICION_NUEVA, CONDICION_ANTERIOR)
    for nombre, tabla, (usar, comprobar), _ in CAMBIOS:
        _alterar(nombre, tabla, usar, comprobar)
    for nombre in CHECKS:
        op.execute(f"ALTER TABLE servicios DROP CONSTRAINT ck_servicios_{nombre}")
    op.drop_index(op.f("ix_servicios_familia_autorizo_por_id"), table_name="servicios")
    op.drop_constraint(
        op.f("fk_servicios_familia_autorizo_por_id_usuarios"), "servicios", type_="foreignkey"
    )
    for columna in (
        "familia_autorizo_medio",
        "familia_autorizo_por_id",
        "familia_autorizo_en",
        "pide_autorizacion_familia",
    ):
        op.drop_column("servicios", columna)
    op.drop_column("tipos_servicio", "autorizacion_familia")
