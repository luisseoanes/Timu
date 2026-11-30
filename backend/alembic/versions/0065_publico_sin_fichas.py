# ruff: noqa: E501  (politicas congeladas: expresiones SQL largas)
"""publico deja de alcanzar fichas de familias

`POST /formularios/familia` escribia sin identificarse y se retiro (6.1-27, problema de diseno 3
de la auditoria). Era lo unico que fijaba las llaves `documento`, `tipo_documento` y `familia`:
el registro en linea completa la ficha como `sistema`, con el token de quien pago. Sin esta
migracion, la base seguiria dejando que cualquier ruta publica que las fije lea, cree y cambie
familias, sume mascotas y lea contratos y pagos.

Se quitan de las politicas de `publico`; lo demas no cambia. Estan la expresion anterior y la
nueva de cada politica (congeladas).

Revision ID: 0065
Revises: 0064
Create Date: 2026-11-30 18:10:00
"""

from alembic import op

revision = "0065"
down_revision = "0064"
branch_labels = None
depends_on = None

# (nombre, tabla, (USING, WITH CHECK) anterior, (USING, WITH CHECK) nueva)
CAMBIOS: list[tuple[str, str, tuple[str | None, str | None], tuple[str | None, str | None]]] = [
    (
        "p_afiliaciones_mascota_select",
        "afiliaciones_mascota",
        (
            "app_rol() IN ('sistema', 'admin', 'atencion_cliente', 'comercial', 'medico', 'operaciones') OR (app_rol() = 'familia' AND (familia_id = app_familia())) OR (app_rol() = 'publico' AND (familia_id IN (SELECT id FROM familias WHERE id = app_llave('familia')::uuid OR (tipo_documento = app_llave('tipo_documento')::tipo_documento AND documento = app_llave('documento')))))",
            None,
        ),
        (
            "app_rol() IN ('sistema', 'admin', 'atencion_cliente', 'comercial', 'medico', 'operaciones') OR (app_rol() = 'familia' AND (familia_id = app_familia()))",
            None,
        ),
    ),
    (
        "p_contratos_select",
        "contratos",
        (
            "app_rol() IN ('sistema', 'admin', 'atencion_cliente', 'comercial', 'gerencia', 'medico', 'operaciones') OR (app_rol() = 'familia' AND (familia_id = app_familia())) OR (app_rol() = 'publico' AND (familia_id IN (SELECT id FROM familias WHERE id = app_llave('familia')::uuid OR (tipo_documento = app_llave('tipo_documento')::tipo_documento AND documento = app_llave('documento')))))",
            None,
        ),
        (
            "app_rol() IN ('sistema', 'admin', 'atencion_cliente', 'comercial', 'gerencia', 'medico', 'operaciones') OR (app_rol() = 'familia' AND (familia_id = app_familia()))",
            None,
        ),
    ),
    (
        "p_familias_insert",
        "familias",
        (
            None,
            "app_rol() IN ('sistema', 'atencion_cliente', 'comercial', 'medico', 'operaciones') OR (app_rol() = 'publico' AND (id = app_llave('familia')::uuid OR (tipo_documento = app_llave('tipo_documento')::tipo_documento AND documento = app_llave('documento'))))",
        ),
        (
            None,
            "app_rol() IN ('sistema', 'atencion_cliente', 'comercial', 'medico', 'operaciones')",
        ),
    ),
    (
        "p_familias_select",
        "familias",
        (
            "app_rol() IN ('sistema', 'admin', 'atencion_cliente', 'comercial', 'gerencia', 'medico', 'operaciones') OR (app_rol() = 'aliada' AND (id IN (SELECT familia_id FROM remisiones_aliadas WHERE clinica_id = app_clinica()))) OR (app_rol() = 'familia' AND (id = app_familia() OR usuario_portal_id = app_usuario())) OR (app_rol() = 'publico' AND (id = app_llave('familia')::uuid OR (tipo_documento = app_llave('tipo_documento')::tipo_documento AND documento = app_llave('documento'))))",
            None,
        ),
        (
            "app_rol() IN ('sistema', 'admin', 'atencion_cliente', 'comercial', 'gerencia', 'medico', 'operaciones') OR (app_rol() = 'aliada' AND (id IN (SELECT familia_id FROM remisiones_aliadas WHERE clinica_id = app_clinica()))) OR (app_rol() = 'familia' AND (id = app_familia() OR usuario_portal_id = app_usuario()))",
            None,
        ),
    ),
    (
        "p_familias_update",
        "familias",
        (
            "app_rol() IN ('sistema', 'atencion_cliente', 'comercial', 'medico', 'operaciones') OR (app_rol() = 'familia' AND (id = app_familia() OR usuario_portal_id = app_usuario())) OR (app_rol() = 'publico' AND (id = app_llave('familia')::uuid OR (tipo_documento = app_llave('tipo_documento')::tipo_documento AND documento = app_llave('documento'))))",
            "app_rol() IN ('sistema', 'atencion_cliente', 'comercial', 'medico', 'operaciones') OR (app_rol() = 'familia' AND (id = app_familia() OR usuario_portal_id = app_usuario())) OR (app_rol() = 'publico' AND (id = app_llave('familia')::uuid OR (tipo_documento = app_llave('tipo_documento')::tipo_documento AND documento = app_llave('documento'))))",
        ),
        (
            "app_rol() IN ('sistema', 'atencion_cliente', 'comercial', 'medico', 'operaciones') OR (app_rol() = 'familia' AND (id = app_familia() OR usuario_portal_id = app_usuario()))",
            "app_rol() IN ('sistema', 'atencion_cliente', 'comercial', 'medico', 'operaciones') OR (app_rol() = 'familia' AND (id = app_familia() OR usuario_portal_id = app_usuario()))",
        ),
    ),
    (
        "p_interesados_insert",
        "interesados",
        (
            None,
            "app_rol() IN ('sistema', 'comercial') OR (app_rol() = 'publico' AND (telefono = app_llave('contacto_telefono') OR email = app_llave('contacto_email') OR familia_id IN (SELECT id FROM familias WHERE id = app_llave('familia')::uuid OR (tipo_documento = app_llave('tipo_documento')::tipo_documento AND documento = app_llave('documento')))))",
        ),
        (
            None,
            "app_rol() IN ('sistema', 'comercial') OR (app_rol() = 'publico' AND (telefono = app_llave('contacto_telefono') OR email = app_llave('contacto_email')))",
        ),
    ),
    (
        "p_interesados_select",
        "interesados",
        (
            "app_rol() IN ('sistema', 'comercial') OR (app_rol() = 'publico' AND (telefono = app_llave('contacto_telefono') OR email = app_llave('contacto_email') OR familia_id IN (SELECT id FROM familias WHERE id = app_llave('familia')::uuid OR (tipo_documento = app_llave('tipo_documento')::tipo_documento AND documento = app_llave('documento')))))",
            None,
        ),
        (
            "app_rol() IN ('sistema', 'comercial') OR (app_rol() = 'publico' AND (telefono = app_llave('contacto_telefono') OR email = app_llave('contacto_email')))",
            None,
        ),
    ),
    (
        "p_interesados_update",
        "interesados",
        (
            "app_rol() IN ('sistema', 'comercial') OR (app_rol() = 'publico' AND (telefono = app_llave('contacto_telefono') OR email = app_llave('contacto_email') OR familia_id IN (SELECT id FROM familias WHERE id = app_llave('familia')::uuid OR (tipo_documento = app_llave('tipo_documento')::tipo_documento AND documento = app_llave('documento')))))",
            "app_rol() IN ('sistema', 'comercial') OR (app_rol() = 'publico' AND (telefono = app_llave('contacto_telefono') OR email = app_llave('contacto_email') OR familia_id IN (SELECT id FROM familias WHERE id = app_llave('familia')::uuid OR (tipo_documento = app_llave('tipo_documento')::tipo_documento AND documento = app_llave('documento')))))",
        ),
        (
            "app_rol() IN ('sistema', 'comercial') OR (app_rol() = 'publico' AND (telefono = app_llave('contacto_telefono') OR email = app_llave('contacto_email')))",
            "app_rol() IN ('sistema', 'comercial') OR (app_rol() = 'publico' AND (telefono = app_llave('contacto_telefono') OR email = app_llave('contacto_email')))",
        ),
    ),
    (
        "p_mascotas_insert",
        "mascotas",
        (
            None,
            "app_rol() IN ('sistema', 'atencion_cliente', 'comercial') OR (app_rol() = 'publico' AND (familia_id IN (SELECT id FROM familias WHERE id = app_llave('familia')::uuid OR (tipo_documento = app_llave('tipo_documento')::tipo_documento AND documento = app_llave('documento'))) OR id IN (SELECT mascota_id FROM servicios WHERE id IN (SELECT servicio_id FROM encuestas WHERE token = app_llave('encuesta')))))",
        ),
        (None, "app_rol() IN ('sistema', 'atencion_cliente', 'comercial')"),
    ),
    (
        "p_mascotas_select",
        "mascotas",
        (
            "app_rol() IN ('sistema', 'admin', 'atencion_cliente', 'comercial', 'medico', 'operaciones') OR (app_rol() = 'aliada' AND (familia_id IN (SELECT familia_id FROM remisiones_aliadas WHERE clinica_id = app_clinica()))) OR (app_rol() = 'familia' AND (familia_id = app_familia())) OR (app_rol() = 'publico' AND (familia_id IN (SELECT id FROM familias WHERE id = app_llave('familia')::uuid OR (tipo_documento = app_llave('tipo_documento')::tipo_documento AND documento = app_llave('documento'))) OR id IN (SELECT mascota_id FROM servicios WHERE id IN (SELECT servicio_id FROM encuestas WHERE token = app_llave('encuesta')))))",
            None,
        ),
        (
            "app_rol() IN ('sistema', 'admin', 'atencion_cliente', 'comercial', 'medico', 'operaciones') OR (app_rol() = 'aliada' AND (familia_id IN (SELECT familia_id FROM remisiones_aliadas WHERE clinica_id = app_clinica()))) OR (app_rol() = 'familia' AND (familia_id = app_familia())) OR (app_rol() = 'publico' AND (id IN (SELECT mascota_id FROM servicios WHERE id IN (SELECT servicio_id FROM encuestas WHERE token = app_llave('encuesta')))))",
            None,
        ),
    ),
    (
        "p_pagos_insert",
        "pagos",
        (
            None,
            "app_rol() IN ('sistema', 'atencion_cliente', 'comercial') OR (app_rol() = 'familia' AND (familia_id = app_familia())) OR (app_rol() = 'publico' AND (familia_id IN (SELECT id FROM familias WHERE id = app_llave('familia')::uuid OR (tipo_documento = app_llave('tipo_documento')::tipo_documento AND documento = app_llave('documento'))) OR referencia_externa = app_llave('referencia_pago')))",
        ),
        (
            None,
            "app_rol() IN ('sistema', 'atencion_cliente', 'comercial') OR (app_rol() = 'familia' AND (familia_id = app_familia())) OR (app_rol() = 'publico' AND (referencia_externa = app_llave('referencia_pago')))",
        ),
    ),
    (
        "p_pagos_select",
        "pagos",
        (
            "app_rol() IN ('sistema', 'atencion_cliente', 'comercial', 'gerencia') OR (app_rol() = 'familia' AND (familia_id = app_familia())) OR (app_rol() = 'publico' AND (familia_id IN (SELECT id FROM familias WHERE id = app_llave('familia')::uuid OR (tipo_documento = app_llave('tipo_documento')::tipo_documento AND documento = app_llave('documento'))) OR referencia_externa = app_llave('referencia_pago')))",
            None,
        ),
        (
            "app_rol() IN ('sistema', 'atencion_cliente', 'comercial', 'gerencia') OR (app_rol() = 'familia' AND (familia_id = app_familia())) OR (app_rol() = 'publico' AND (referencia_externa = app_llave('referencia_pago')))",
            None,
        ),
    ),
    (
        "p_pagos_update",
        "pagos",
        (
            "app_rol() IN ('sistema', 'atencion_cliente', 'comercial') OR (app_rol() = 'publico' AND (familia_id IN (SELECT id FROM familias WHERE id = app_llave('familia')::uuid OR (tipo_documento = app_llave('tipo_documento')::tipo_documento AND documento = app_llave('documento'))) OR referencia_externa = app_llave('referencia_pago')))",
            "app_rol() IN ('sistema', 'atencion_cliente', 'comercial') OR (app_rol() = 'publico' AND (familia_id IN (SELECT id FROM familias WHERE id = app_llave('familia')::uuid OR (tipo_documento = app_llave('tipo_documento')::tipo_documento AND documento = app_llave('documento'))) OR referencia_externa = app_llave('referencia_pago')))",
        ),
        (
            "app_rol() IN ('sistema', 'atencion_cliente', 'comercial') OR (app_rol() = 'publico' AND (referencia_externa = app_llave('referencia_pago')))",
            "app_rol() IN ('sistema', 'atencion_cliente', 'comercial') OR (app_rol() = 'publico' AND (referencia_externa = app_llave('referencia_pago')))",
        ),
    ),
    (
        "p_peludos_solicitud_insert",
        "peludos_solicitud",
        (
            None,
            "app_rol() IN ('sistema', 'comercial') OR (app_rol() = 'publico' AND (familia_id IN (SELECT id FROM familias WHERE id = app_llave('familia')::uuid OR (tipo_documento = app_llave('tipo_documento')::tipo_documento AND documento = app_llave('documento'))) OR solicitud_id = app_llave('registro')::uuid))",
        ),
        (
            None,
            "app_rol() IN ('sistema', 'comercial') OR (app_rol() = 'publico' AND (solicitud_id = app_llave('registro')::uuid))",
        ),
    ),
    (
        "p_peludos_solicitud_select",
        "peludos_solicitud",
        (
            "app_rol() IN ('sistema', 'comercial') OR (app_rol() = 'publico' AND (familia_id IN (SELECT id FROM familias WHERE id = app_llave('familia')::uuid OR (tipo_documento = app_llave('tipo_documento')::tipo_documento AND documento = app_llave('documento'))) OR solicitud_id = app_llave('registro')::uuid))",
            None,
        ),
        (
            "app_rol() IN ('sistema', 'comercial') OR (app_rol() = 'publico' AND (solicitud_id = app_llave('registro')::uuid))",
            None,
        ),
    ),
    (
        "p_peludos_solicitud_update",
        "peludos_solicitud",
        (
            "app_rol() IN ('sistema', 'comercial') OR (app_rol() = 'publico' AND (familia_id IN (SELECT id FROM familias WHERE id = app_llave('familia')::uuid OR (tipo_documento = app_llave('tipo_documento')::tipo_documento AND documento = app_llave('documento'))) OR solicitud_id = app_llave('registro')::uuid))",
            "app_rol() IN ('sistema', 'comercial') OR (app_rol() = 'publico' AND (familia_id IN (SELECT id FROM familias WHERE id = app_llave('familia')::uuid OR (tipo_documento = app_llave('tipo_documento')::tipo_documento AND documento = app_llave('documento'))) OR solicitud_id = app_llave('registro')::uuid))",
        ),
        (
            "app_rol() IN ('sistema', 'comercial') OR (app_rol() = 'publico' AND (solicitud_id = app_llave('registro')::uuid))",
            "app_rol() IN ('sistema', 'comercial') OR (app_rol() = 'publico' AND (solicitud_id = app_llave('registro')::uuid))",
        ),
    ),
    (
        "p_solicitudes_afiliacion_insert",
        "solicitudes_afiliacion",
        (
            None,
            "app_rol() IN ('sistema', 'comercial') OR (app_rol() = 'publico' AND (familia_id IN (SELECT id FROM familias WHERE id = app_llave('familia')::uuid OR (tipo_documento = app_llave('tipo_documento')::tipo_documento AND documento = app_llave('documento'))) OR id = app_llave('registro')::uuid OR token_hash = app_llave('token_registro') OR token_enlace_hash = app_llave('token_registro')))",
        ),
        (
            None,
            "app_rol() IN ('sistema', 'comercial') OR (app_rol() = 'publico' AND (id = app_llave('registro')::uuid OR token_hash = app_llave('token_registro') OR token_enlace_hash = app_llave('token_registro')))",
        ),
    ),
    (
        "p_solicitudes_afiliacion_select",
        "solicitudes_afiliacion",
        (
            "app_rol() IN ('sistema', 'comercial') OR (app_rol() = 'publico' AND (familia_id IN (SELECT id FROM familias WHERE id = app_llave('familia')::uuid OR (tipo_documento = app_llave('tipo_documento')::tipo_documento AND documento = app_llave('documento'))) OR id = app_llave('registro')::uuid OR token_hash = app_llave('token_registro') OR token_enlace_hash = app_llave('token_registro')))",
            None,
        ),
        (
            "app_rol() IN ('sistema', 'comercial') OR (app_rol() = 'publico' AND (id = app_llave('registro')::uuid OR token_hash = app_llave('token_registro') OR token_enlace_hash = app_llave('token_registro')))",
            None,
        ),
    ),
    (
        "p_solicitudes_afiliacion_update",
        "solicitudes_afiliacion",
        (
            "app_rol() IN ('sistema', 'comercial') OR (app_rol() = 'publico' AND (familia_id IN (SELECT id FROM familias WHERE id = app_llave('familia')::uuid OR (tipo_documento = app_llave('tipo_documento')::tipo_documento AND documento = app_llave('documento'))) OR id = app_llave('registro')::uuid OR token_hash = app_llave('token_registro') OR token_enlace_hash = app_llave('token_registro')))",
            "app_rol() IN ('sistema', 'comercial') OR (app_rol() = 'publico' AND (familia_id IN (SELECT id FROM familias WHERE id = app_llave('familia')::uuid OR (tipo_documento = app_llave('tipo_documento')::tipo_documento AND documento = app_llave('documento'))) OR id = app_llave('registro')::uuid OR token_hash = app_llave('token_registro') OR token_enlace_hash = app_llave('token_registro')))",
        ),
        (
            "app_rol() IN ('sistema', 'comercial') OR (app_rol() = 'publico' AND (id = app_llave('registro')::uuid OR token_hash = app_llave('token_registro') OR token_enlace_hash = app_llave('token_registro')))",
            "app_rol() IN ('sistema', 'comercial') OR (app_rol() = 'publico' AND (id = app_llave('registro')::uuid OR token_hash = app_llave('token_registro') OR token_enlace_hash = app_llave('token_registro')))",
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
