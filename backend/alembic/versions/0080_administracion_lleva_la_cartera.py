# ruff: noqa: E501  (politicas congeladas: expresiones SQL largas)
"""RLS: Administracion lleva la cartera, el cobro y los estados de los afiliados

Unidad 59 (12-09). En TIMU, Administracion factura y cobra las cuotas, lleva los estados de los
afiliados y registra los retiros y los fallecidos (respuesta 51; documento 03, I.1.4, I.1.10 y
I.1.11), y cobra por WhatsApp. Atencion al Afiliado sigue leyendo el contrato y el estado de
cuenta para informar a la familia, pero ya no registra pagos ni toca la pasarela. La matriz de
app/core/permisos_db.py cambia con lo que tocan esas rutas (TIMU_REGISTRO_ACCESOS). Estan la
expresion anterior y la nueva de cada politica que cambia (congeladas).

Revision ID: 0080
Revises: 0079
Create Date: 2026-12-08 18:00:00
"""

from alembic import op

revision = "0080"
down_revision = "0079"
branch_labels = None
depends_on = None

# (nombre, tabla, (USING, WITH CHECK) anterior, (USING, WITH CHECK) nueva)
CAMBIOS = [
    (
        "p_afiliaciones_mascota_update",
        "afiliaciones_mascota",
        (
            "app_rol() IN ('sistema', 'atencion_cliente', 'comercial')",
            "app_rol() IN ('sistema', 'atencion_cliente', 'comercial')",
        ),
        (
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'comercial')",
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'comercial')",
        ),
    ),
    (
        "p_aplicaciones_pago_insert",
        "aplicaciones_pago",
        (None, "app_rol() IN ('sistema', 'atencion_cliente', 'comercial')"),
        (None, "app_rol() IN ('sistema', 'administracion', 'comercial')"),
    ),
    (
        "p_aplicaciones_pago_select",
        "aplicaciones_pago",
        (
            "app_rol() IN ('sistema', 'atencion_cliente', 'comercial', 'gerencia') OR (app_rol() = 'familia' AND (pago_id IN (SELECT id FROM pagos WHERE familia_id = app_familia())))",
            None,
        ),
        (
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'comercial', 'gerencia') OR (app_rol() = 'familia' AND (pago_id IN (SELECT id FROM pagos WHERE familia_id = app_familia())))",
            None,
        ),
    ),
    (
        "p_auditoria_select",
        "auditoria",
        ("app_rol() IN ('sistema', 'atencion_cliente', 'comercial')", None),
        ("app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'comercial')", None),
    ),
    (
        "p_cambios_plan_insert",
        "cambios_plan",
        (None, "app_rol() IN ('sistema', 'atencion_cliente', 'comercial')"),
        (None, "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'comercial')"),
    ),
    (
        "p_cambios_plan_select",
        "cambios_plan",
        ("app_rol() IN ('sistema', 'atencion_cliente', 'comercial')", None),
        ("app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'comercial')", None),
    ),
    (
        "p_contratos_update",
        "contratos",
        (
            "app_rol() IN ('sistema', 'atencion_cliente', 'comercial')",
            "app_rol() IN ('sistema', 'atencion_cliente', 'comercial')",
        ),
        (
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'comercial')",
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'comercial')",
        ),
    ),
    (
        "p_conversaciones_whatsapp_select",
        "conversaciones_whatsapp",
        ("app_rol() IN ('sistema', 'atencion_cliente', 'comercial', 'medico')", None),
        (
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'comercial', 'medico')",
            None,
        ),
    ),
    (
        "p_cuotas_insert",
        "cuotas",
        (None, "app_rol() IN ('sistema', 'atencion_cliente', 'comercial')"),
        (None, "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'comercial')"),
    ),
    (
        "p_cuotas_update",
        "cuotas",
        (
            "app_rol() IN ('sistema', 'atencion_cliente', 'comercial')",
            "app_rol() IN ('sistema', 'atencion_cliente', 'comercial')",
        ),
        (
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'comercial')",
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'comercial')",
        ),
    ),
    (
        "p_eventos_pasarela_insert",
        "eventos_pasarela",
        (None, "app_rol() IN ('sistema', 'atencion_cliente')"),
        (None, "app_rol() IN ('sistema', 'administracion')"),
    ),
    (
        "p_eventos_pasarela_select",
        "eventos_pasarela",
        ("app_rol() IN ('sistema', 'atencion_cliente')", None),
        ("app_rol() IN ('sistema', 'administracion')", None),
    ),
    (
        "p_eventos_pasarela_update",
        "eventos_pasarela",
        (
            "app_rol() IN ('sistema', 'atencion_cliente')",
            "app_rol() IN ('sistema', 'atencion_cliente')",
        ),
        (
            "app_rol() IN ('sistema', 'administracion')",
            "app_rol() IN ('sistema', 'administracion')",
        ),
    ),
    (
        "p_intentos_cobro_select",
        "intentos_cobro",
        ("app_rol() IN ('sistema', 'atencion_cliente')", None),
        ("app_rol() IN ('sistema', 'administracion')", None),
    ),
    (
        "p_medios_pago_recurrente_insert",
        "medios_pago_recurrente",
        (None, "app_rol() IN ('sistema', 'atencion_cliente')"),
        (None, "app_rol() IN ('sistema', 'administracion')"),
    ),
    (
        "p_medios_pago_recurrente_select",
        "medios_pago_recurrente",
        ("app_rol() IN ('sistema', 'atencion_cliente')", None),
        ("app_rol() IN ('sistema', 'administracion')", None),
    ),
    (
        "p_medios_pago_recurrente_update",
        "medios_pago_recurrente",
        (
            "app_rol() IN ('sistema', 'atencion_cliente')",
            "app_rol() IN ('sistema', 'atencion_cliente')",
        ),
        (
            "app_rol() IN ('sistema', 'administracion')",
            "app_rol() IN ('sistema', 'administracion')",
        ),
    ),
    (
        "p_pagos_insert",
        "pagos",
        (
            None,
            "app_rol() IN ('sistema', 'atencion_cliente', 'comercial') OR (app_rol() = 'familia' AND (familia_id = app_familia())) OR (app_rol() = 'publico' AND (referencia_externa = app_llave('referencia_pago')))",
        ),
        (
            None,
            "app_rol() IN ('sistema', 'administracion', 'comercial') OR (app_rol() = 'familia' AND (familia_id = app_familia())) OR (app_rol() = 'publico' AND (referencia_externa = app_llave('referencia_pago')))",
        ),
    ),
    (
        "p_pagos_select",
        "pagos",
        (
            "app_rol() IN ('sistema', 'atencion_cliente', 'comercial', 'gerencia') OR (app_rol() = 'familia' AND (familia_id = app_familia())) OR (app_rol() = 'publico' AND (referencia_externa = app_llave('referencia_pago')))",
            None,
        ),
        (
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'comercial', 'gerencia') OR (app_rol() = 'familia' AND (familia_id = app_familia())) OR (app_rol() = 'publico' AND (referencia_externa = app_llave('referencia_pago')))",
            None,
        ),
    ),
    (
        "p_pagos_update",
        "pagos",
        (
            "app_rol() IN ('sistema', 'atencion_cliente', 'comercial') OR (app_rol() = 'publico' AND (referencia_externa = app_llave('referencia_pago')))",
            "app_rol() IN ('sistema', 'atencion_cliente', 'comercial') OR (app_rol() = 'publico' AND (referencia_externa = app_llave('referencia_pago')))",
        ),
        (
            "app_rol() IN ('sistema', 'administracion', 'comercial') OR (app_rol() = 'publico' AND (referencia_externa = app_llave('referencia_pago')))",
            "app_rol() IN ('sistema', 'administracion', 'comercial') OR (app_rol() = 'publico' AND (referencia_externa = app_llave('referencia_pago')))",
        ),
    ),
    (
        "p_periodos_sin_cobertura_insert",
        "periodos_sin_cobertura",
        (None, "app_rol() IN ('sistema', 'atencion_cliente', 'comercial')"),
        (None, "app_rol() IN ('sistema', 'administracion', 'comercial')"),
    ),
    (
        "p_periodos_sin_cobertura_update",
        "periodos_sin_cobertura",
        (
            "app_rol() IN ('sistema', 'atencion_cliente', 'comercial')",
            "app_rol() IN ('sistema', 'atencion_cliente', 'comercial')",
        ),
        (
            "app_rol() IN ('sistema', 'administracion', 'comercial')",
            "app_rol() IN ('sistema', 'administracion', 'comercial')",
        ),
    ),
    (
        "p_remisiones_aliadas_update",
        "remisiones_aliadas",
        (
            "app_rol() IN ('sistema', 'atencion_cliente') OR (app_rol() = 'aliada' AND (clinica_id = app_clinica()))",
            "app_rol() IN ('sistema', 'atencion_cliente') OR (app_rol() = 'aliada' AND (clinica_id = app_clinica()))",
        ),
        (
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente') OR (app_rol() = 'aliada' AND (clinica_id = app_clinica()))",
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente') OR (app_rol() = 'aliada' AND (clinica_id = app_clinica()))",
        ),
    ),
]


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


def upgrade() -> None:
    for nombre, tabla, _, (usar, comprobar) in CAMBIOS:
        _alterar(nombre, tabla, usar, comprobar)


def downgrade() -> None:
    for nombre, tabla, (usar, comprobar), _ in CAMBIOS:
        _alterar(nombre, tabla, usar, comprobar)
