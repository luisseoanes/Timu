# ruff: noqa: E501  (politicas congeladas: expresiones SQL largas)
"""usuarios y RLS: el perfil de Operaciones pasa a ser Administracion, como lo llama TIMU

Unidad 59 (12-09). En TIMU, Administracion ofrece los preventivos, organiza las rutas y vuelve a
meter en ruta lo reprogramado (documento 03, I.1.5, I.1.6 y I.1.8), que aqui hacia Operaciones;
TIMU no tiene un perfil de Operaciones (respuesta 51). El valor del enum se renombra (los
usuarios que lo tenian quedan en Administracion) y cada politica que lo nombra cambia el texto:
la matriz de app/core/permisos_db.py es la misma con la clave nueva. Estan la expresion anterior
y la nueva de cada politica que cambia (congeladas).

Revision ID: 0079
Revises: 0078
Create Date: 2026-12-08 12:00:00
"""

from alembic import op

revision = "0079"
down_revision = "0078"
branch_labels = None
depends_on = None

# (nombre, tabla, (USING, WITH CHECK) anterior, (USING, WITH CHECK) nueva)
CAMBIOS = [
    (
        "p_afiliaciones_mascota_select",
        "afiliaciones_mascota",
        (
            "app_rol() IN ('sistema', 'admin', 'atencion_cliente', 'comercial', 'medico', 'operaciones') OR (app_rol() = 'familia' AND (familia_id = app_familia()))",
            None,
        ),
        (
            "app_rol() IN ('sistema', 'admin', 'administracion', 'atencion_cliente', 'comercial', 'medico') OR (app_rol() = 'familia' AND (familia_id = app_familia()))",
            None,
        ),
    ),
    (
        "p_archivos_insert",
        "archivos",
        (
            None,
            "app_rol() IN ('sistema', 'atencion_cliente', 'comercial', 'medico', 'operaciones') OR (app_rol() = 'familia' AND (subido_por_id = app_usuario() OR id IN (SELECT foto_archivo_id FROM mascotas WHERE familia_id = app_familia()) OR id IN (SELECT documento_archivo_id FROM contratos WHERE familia_id = app_familia()) OR id IN (SELECT archivo_id FROM adjuntos_clinicos WHERE historia_id IN (SELECT id FROM historias_clinicas WHERE familia_id = app_familia() AND estado <> 'borrador')) OR id IN (SELECT archivo_id FROM carnets_emitidos WHERE mascota_id IN (SELECT id FROM mascotas WHERE familia_id = app_familia())) OR id IN (SELECT archivo_id FROM documentos_familia WHERE familia_id = app_familia() AND visible_familia AND activo)))",
        ),
        (
            None,
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'comercial', 'medico') OR (app_rol() = 'familia' AND (subido_por_id = app_usuario() OR id IN (SELECT foto_archivo_id FROM mascotas WHERE familia_id = app_familia()) OR id IN (SELECT documento_archivo_id FROM contratos WHERE familia_id = app_familia()) OR id IN (SELECT archivo_id FROM adjuntos_clinicos WHERE historia_id IN (SELECT id FROM historias_clinicas WHERE familia_id = app_familia() AND estado <> 'borrador')) OR id IN (SELECT archivo_id FROM carnets_emitidos WHERE mascota_id IN (SELECT id FROM mascotas WHERE familia_id = app_familia())) OR id IN (SELECT archivo_id FROM documentos_familia WHERE familia_id = app_familia() AND visible_familia AND activo)))",
        ),
    ),
    (
        "p_archivos_select",
        "archivos",
        (
            "app_rol() IN ('sistema', 'admin', 'atencion_cliente', 'comercial', 'medico', 'operaciones') OR (app_rol() = 'familia' AND (subido_por_id = app_usuario() OR id IN (SELECT foto_archivo_id FROM mascotas WHERE familia_id = app_familia()) OR id IN (SELECT documento_archivo_id FROM contratos WHERE familia_id = app_familia()) OR id IN (SELECT archivo_id FROM adjuntos_clinicos WHERE historia_id IN (SELECT id FROM historias_clinicas WHERE familia_id = app_familia() AND estado <> 'borrador')) OR id IN (SELECT archivo_id FROM carnets_emitidos WHERE mascota_id IN (SELECT id FROM mascotas WHERE familia_id = app_familia())) OR id IN (SELECT archivo_id FROM documentos_familia WHERE familia_id = app_familia() AND visible_familia AND activo))) OR (app_rol() = 'publico' AND (proposito::text = 'logo_aliada' AND id IN (SELECT logo_archivo_id FROM clinicas_aliadas WHERE en_portada AND activa)))",
            None,
        ),
        (
            "app_rol() IN ('sistema', 'admin', 'administracion', 'atencion_cliente', 'comercial', 'medico') OR (app_rol() = 'familia' AND (subido_por_id = app_usuario() OR id IN (SELECT foto_archivo_id FROM mascotas WHERE familia_id = app_familia()) OR id IN (SELECT documento_archivo_id FROM contratos WHERE familia_id = app_familia()) OR id IN (SELECT archivo_id FROM adjuntos_clinicos WHERE historia_id IN (SELECT id FROM historias_clinicas WHERE familia_id = app_familia() AND estado <> 'borrador')) OR id IN (SELECT archivo_id FROM carnets_emitidos WHERE mascota_id IN (SELECT id FROM mascotas WHERE familia_id = app_familia())) OR id IN (SELECT archivo_id FROM documentos_familia WHERE familia_id = app_familia() AND visible_familia AND activo))) OR (app_rol() = 'publico' AND (proposito::text = 'logo_aliada' AND id IN (SELECT logo_archivo_id FROM clinicas_aliadas WHERE en_portada AND activa)))",
            None,
        ),
    ),
    (
        "p_bajas_comunicaciones_insert",
        "bajas_comunicaciones",
        (
            None,
            "app_rol() IN ('sistema', 'atencion_cliente', 'comercial', 'medico', 'operaciones')",
        ),
        (
            None,
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'comercial', 'medico')",
        ),
    ),
    (
        "p_bajas_comunicaciones_select",
        "bajas_comunicaciones",
        (
            "app_rol() IN ('sistema', 'atencion_cliente', 'comercial', 'medico', 'operaciones') OR (app_rol() = 'aliada' AND (destino IN (SELECT telefono FROM familias WHERE id IN (SELECT familia_id FROM remisiones_aliadas WHERE clinica_id = app_clinica()) UNION SELECT email FROM familias WHERE id IN (SELECT familia_id FROM remisiones_aliadas WHERE clinica_id = app_clinica())))) OR (app_rol() = 'familia' AND (destino IN (SELECT telefono FROM familias WHERE id IN (app_familia()) UNION SELECT email FROM familias WHERE id IN (app_familia()))))",
            None,
        ),
        (
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'comercial', 'medico') OR (app_rol() = 'aliada' AND (destino IN (SELECT telefono FROM familias WHERE id IN (SELECT familia_id FROM remisiones_aliadas WHERE clinica_id = app_clinica()) UNION SELECT email FROM familias WHERE id IN (SELECT familia_id FROM remisiones_aliadas WHERE clinica_id = app_clinica())))) OR (app_rol() = 'familia' AND (destino IN (SELECT telefono FROM familias WHERE id IN (app_familia()) UNION SELECT email FROM familias WHERE id IN (app_familia()))))",
            None,
        ),
    ),
    (
        "p_beneficios_adicionales_plan_select",
        "beneficios_adicionales_plan",
        (
            "app_rol() IN ('sistema', 'admin', 'atencion_cliente', 'comercial', 'familia', 'gerencia', 'medico', 'operaciones', 'publico')",
            None,
        ),
        (
            "app_rol() IN ('sistema', 'admin', 'administracion', 'atencion_cliente', 'comercial', 'familia', 'gerencia', 'medico', 'publico')",
            None,
        ),
    ),
    (
        "p_beneficios_plan_select",
        "beneficios_plan",
        (
            "app_rol() IN ('sistema', 'admin', 'atencion_cliente', 'comercial', 'familia', 'gerencia', 'medico', 'operaciones', 'publico')",
            None,
        ),
        (
            "app_rol() IN ('sistema', 'admin', 'administracion', 'atencion_cliente', 'comercial', 'familia', 'gerencia', 'medico', 'publico')",
            None,
        ),
    ),
    (
        "p_bloqueos_agenda_insert",
        "bloqueos_agenda",
        (None, "app_rol() IN ('sistema', 'operaciones')"),
        (None, "app_rol() IN ('sistema', 'administracion')"),
    ),
    (
        "p_bloqueos_agenda_select",
        "bloqueos_agenda",
        ("app_rol() IN ('sistema', 'atencion_cliente', 'familia', 'operaciones')", None),
        ("app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'familia')", None),
    ),
    (
        "p_ciudades_plan_select",
        "ciudades_plan",
        (
            "app_rol() IN ('sistema', 'admin', 'atencion_cliente', 'comercial', 'familia', 'gerencia', 'medico', 'operaciones', 'publico')",
            None,
        ),
        (
            "app_rol() IN ('sistema', 'admin', 'administracion', 'atencion_cliente', 'comercial', 'familia', 'gerencia', 'medico', 'publico')",
            None,
        ),
    ),
    (
        "p_ciudades_select",
        "ciudades",
        (
            "app_rol() IN ('sistema', 'admin', 'atencion_cliente', 'comercial', 'familia', 'gerencia', 'medico', 'operaciones', 'publico')",
            None,
        ),
        (
            "app_rol() IN ('sistema', 'admin', 'administracion', 'atencion_cliente', 'comercial', 'familia', 'gerencia', 'medico', 'publico')",
            None,
        ),
    ),
    (
        "p_clinicas_aliadas_insert",
        "clinicas_aliadas",
        (None, "app_rol() IN ('sistema', 'operaciones')"),
        (None, "app_rol() IN ('sistema', 'administracion')"),
    ),
    (
        "p_clinicas_aliadas_select",
        "clinicas_aliadas",
        (
            "app_rol() IN ('sistema', 'atencion_cliente', 'gerencia', 'operaciones') OR (app_rol() = 'aliada' AND (id = app_clinica())) OR (app_rol() = 'publico' AND (en_portada AND activa))",
            None,
        ),
        (
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'gerencia') OR (app_rol() = 'aliada' AND (id = app_clinica())) OR (app_rol() = 'publico' AND (en_portada AND activa))",
            None,
        ),
    ),
    (
        "p_clinicas_aliadas_update",
        "clinicas_aliadas",
        ("app_rol() IN ('sistema', 'operaciones')", "app_rol() IN ('sistema', 'operaciones')"),
        (
            "app_rol() IN ('sistema', 'administracion')",
            "app_rol() IN ('sistema', 'administracion')",
        ),
    ),
    (
        "p_contactos_familia_select",
        "contactos_familia",
        (
            "app_rol() IN ('sistema', 'admin', 'atencion_cliente', 'comercial', 'medico', 'operaciones') OR (app_rol() = 'familia' AND (familia_id = app_familia()))",
            None,
        ),
        (
            "app_rol() IN ('sistema', 'admin', 'administracion', 'atencion_cliente', 'comercial', 'medico') OR (app_rol() = 'familia' AND (familia_id = app_familia()))",
            None,
        ),
    ),
    (
        "p_contratos_select",
        "contratos",
        (
            "app_rol() IN ('sistema', 'admin', 'atencion_cliente', 'comercial', 'gerencia', 'medico', 'operaciones') OR (app_rol() = 'familia' AND (familia_id = app_familia()))",
            None,
        ),
        (
            "app_rol() IN ('sistema', 'admin', 'administracion', 'atencion_cliente', 'comercial', 'gerencia', 'medico') OR (app_rol() = 'familia' AND (familia_id = app_familia()))",
            None,
        ),
    ),
    (
        "p_convenios_aliadas_insert",
        "convenios_aliadas",
        (None, "app_rol() IN ('sistema', 'operaciones')"),
        (None, "app_rol() IN ('sistema', 'administracion')"),
    ),
    (
        "p_convenios_aliadas_select",
        "convenios_aliadas",
        ("app_rol() IN ('sistema', 'atencion_cliente', 'operaciones')", None),
        ("app_rol() IN ('sistema', 'administracion', 'atencion_cliente')", None),
    ),
    (
        "p_cuotas_select",
        "cuotas",
        (
            "app_rol() IN ('sistema', 'atencion_cliente', 'comercial', 'gerencia', 'operaciones') OR (app_rol() = 'familia' AND (contrato_id IN (SELECT id FROM contratos WHERE familia_id = app_familia())))",
            None,
        ),
        (
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'comercial', 'gerencia') OR (app_rol() = 'familia' AND (contrato_id IN (SELECT id FROM contratos WHERE familia_id = app_familia())))",
            None,
        ),
    ),
    (
        "p_datos_timu_select",
        "datos_timu",
        (
            "app_rol() IN ('sistema', 'admin', 'aliada', 'atencion_cliente', 'comercial', 'familia', 'gerencia', 'medico', 'operaciones', 'publico')",
            None,
        ),
        (
            "app_rol() IN ('sistema', 'admin', 'administracion', 'aliada', 'atencion_cliente', 'comercial', 'familia', 'gerencia', 'medico', 'publico')",
            None,
        ),
    ),
    (
        "p_distancias_cache_select",
        "distancias_cache",
        ("app_rol() IN ('sistema', 'medico', 'operaciones')", None),
        ("app_rol() IN ('sistema', 'administracion', 'medico')", None),
    ),
    (
        "p_encuestas_select",
        "encuestas",
        (
            "app_rol() IN ('sistema', 'atencion_cliente', 'gerencia', 'operaciones') OR (app_rol() = 'publico' AND (token = app_llave('encuesta')))",
            None,
        ),
        (
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'gerencia') OR (app_rol() = 'publico' AND (token = app_llave('encuesta')))",
            None,
        ),
    ),
    (
        "p_especies_select",
        "especies",
        (
            "app_rol() IN ('sistema', 'admin', 'aliada', 'atencion_cliente', 'comercial', 'familia', 'gerencia', 'medico', 'operaciones', 'publico')",
            None,
        ),
        (
            "app_rol() IN ('sistema', 'admin', 'administracion', 'aliada', 'atencion_cliente', 'comercial', 'familia', 'gerencia', 'medico', 'publico')",
            None,
        ),
    ),
    (
        "p_esquemas_preventivos_select",
        "esquemas_preventivos",
        (
            "app_rol() IN ('sistema', 'admin', 'atencion_cliente', 'comercial', 'familia', 'gerencia', 'medico', 'operaciones')",
            None,
        ),
        (
            "app_rol() IN ('sistema', 'admin', 'administracion', 'atencion_cliente', 'comercial', 'familia', 'gerencia', 'medico')",
            None,
        ),
    ),
    (
        "p_eventos_preventivos_insert",
        "eventos_preventivos",
        (
            None,
            "app_rol() IN ('sistema', 'atencion_cliente', 'comercial', 'medico', 'operaciones')",
        ),
        (
            None,
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'comercial', 'medico')",
        ),
    ),
    (
        "p_eventos_preventivos_select",
        "eventos_preventivos",
        (
            "app_rol() IN ('sistema', 'atencion_cliente', 'comercial', 'medico', 'operaciones') OR (app_rol() = 'familia' AND (mascota_id IN (SELECT id FROM mascotas WHERE familia_id = app_familia())))",
            None,
        ),
        (
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'comercial', 'medico') OR (app_rol() = 'familia' AND (mascota_id IN (SELECT id FROM mascotas WHERE familia_id = app_familia())))",
            None,
        ),
    ),
    (
        "p_eventos_preventivos_update",
        "eventos_preventivos",
        (
            "app_rol() IN ('sistema', 'atencion_cliente', 'medico', 'operaciones') OR (app_rol() = 'familia' AND (mascota_id IN (SELECT id FROM mascotas WHERE familia_id = app_familia())))",
            "app_rol() IN ('sistema', 'atencion_cliente', 'medico', 'operaciones') OR (app_rol() = 'familia' AND (mascota_id IN (SELECT id FROM mascotas WHERE familia_id = app_familia())))",
        ),
        (
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'medico') OR (app_rol() = 'familia' AND (mascota_id IN (SELECT id FROM mascotas WHERE familia_id = app_familia())))",
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'medico') OR (app_rol() = 'familia' AND (mascota_id IN (SELECT id FROM mascotas WHERE familia_id = app_familia())))",
        ),
    ),
    (
        "p_eventos_salientes_insert",
        "eventos_salientes",
        (
            None,
            "app_rol() IN ('sistema', 'admin', 'aliada', 'atencion_cliente', 'comercial', 'familia', 'medico', 'operaciones', 'publico')",
        ),
        (
            None,
            "app_rol() IN ('sistema', 'admin', 'administracion', 'aliada', 'atencion_cliente', 'comercial', 'familia', 'medico', 'publico')",
        ),
    ),
    (
        "p_eventos_salientes_select",
        "eventos_salientes",
        (
            "app_rol() IN ('sistema', 'admin', 'aliada', 'atencion_cliente', 'comercial', 'familia', 'medico', 'operaciones', 'publico')",
            None,
        ),
        (
            "app_rol() IN ('sistema', 'admin', 'administracion', 'aliada', 'atencion_cliente', 'comercial', 'familia', 'medico', 'publico')",
            None,
        ),
    ),
    (
        "p_familias_insert",
        "familias",
        (
            None,
            "app_rol() IN ('sistema', 'atencion_cliente', 'comercial', 'medico', 'operaciones')",
        ),
        (
            None,
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'comercial', 'medico')",
        ),
    ),
    (
        "p_familias_select",
        "familias",
        (
            "app_rol() IN ('sistema', 'admin', 'atencion_cliente', 'comercial', 'gerencia', 'medico', 'operaciones') OR (app_rol() = 'aliada' AND (id IN (SELECT familia_id FROM remisiones_aliadas WHERE clinica_id = app_clinica()))) OR (app_rol() = 'familia' AND (id = app_familia() OR usuario_portal_id = app_usuario()))",
            None,
        ),
        (
            "app_rol() IN ('sistema', 'admin', 'administracion', 'atencion_cliente', 'comercial', 'gerencia', 'medico') OR (app_rol() = 'aliada' AND (id IN (SELECT familia_id FROM remisiones_aliadas WHERE clinica_id = app_clinica()))) OR (app_rol() = 'familia' AND (id = app_familia() OR usuario_portal_id = app_usuario()))",
            None,
        ),
    ),
    (
        "p_familias_update",
        "familias",
        (
            "app_rol() IN ('sistema', 'atencion_cliente', 'comercial', 'medico', 'operaciones') OR (app_rol() = 'familia' AND (id = app_familia() OR usuario_portal_id = app_usuario()))",
            "app_rol() IN ('sistema', 'atencion_cliente', 'comercial', 'medico', 'operaciones') OR (app_rol() = 'familia' AND (id = app_familia() OR usuario_portal_id = app_usuario()))",
        ),
        (
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'comercial', 'medico') OR (app_rol() = 'familia' AND (id = app_familia() OR usuario_portal_id = app_usuario()))",
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'comercial', 'medico') OR (app_rol() = 'familia' AND (id = app_familia() OR usuario_portal_id = app_usuario()))",
        ),
    ),
    (
        "p_franjas_agenda_insert",
        "franjas_agenda",
        (None, "app_rol() IN ('sistema', 'operaciones')"),
        (None, "app_rol() IN ('sistema', 'administracion')"),
    ),
    (
        "p_franjas_agenda_select",
        "franjas_agenda",
        ("app_rol() IN ('sistema', 'atencion_cliente', 'familia', 'operaciones')", None),
        ("app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'familia')", None),
    ),
    (
        "p_franjas_agenda_update",
        "franjas_agenda",
        (
            "app_rol() IN ('sistema', 'atencion_cliente', 'familia', 'operaciones')",
            "app_rol() IN ('sistema', 'operaciones')",
        ),
        (
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'familia')",
            "app_rol() IN ('sistema', 'administracion')",
        ),
    ),
    (
        "p_mascotas_select",
        "mascotas",
        (
            "app_rol() IN ('sistema', 'admin', 'atencion_cliente', 'comercial', 'medico', 'operaciones') OR (app_rol() = 'aliada' AND (familia_id IN (SELECT familia_id FROM remisiones_aliadas WHERE clinica_id = app_clinica()))) OR (app_rol() = 'familia' AND (familia_id = app_familia())) OR (app_rol() = 'publico' AND (id IN (SELECT mascota_id FROM servicios WHERE id IN (SELECT servicio_id FROM encuestas WHERE token = app_llave('encuesta')))))",
            None,
        ),
        (
            "app_rol() IN ('sistema', 'admin', 'administracion', 'atencion_cliente', 'comercial', 'medico') OR (app_rol() = 'aliada' AND (familia_id IN (SELECT familia_id FROM remisiones_aliadas WHERE clinica_id = app_clinica()))) OR (app_rol() = 'familia' AND (familia_id = app_familia())) OR (app_rol() = 'publico' AND (id IN (SELECT mascota_id FROM servicios WHERE id IN (SELECT servicio_id FROM encuestas WHERE token = app_llave('encuesta')))))",
            None,
        ),
    ),
    (
        "p_mascotas_update",
        "mascotas",
        (
            "app_rol() IN ('sistema', 'atencion_cliente', 'medico', 'operaciones') OR (app_rol() = 'familia' AND (familia_id = app_familia()))",
            "app_rol() IN ('sistema', 'atencion_cliente', 'medico', 'operaciones') OR (app_rol() = 'familia' AND (familia_id = app_familia()))",
        ),
        (
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'medico') OR (app_rol() = 'familia' AND (familia_id = app_familia()))",
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'medico') OR (app_rol() = 'familia' AND (familia_id = app_familia()))",
        ),
    ),
    (
        "p_mensajes_insert",
        "mensajes",
        (
            None,
            "app_rol() IN ('sistema', 'atencion_cliente', 'comercial', 'medico', 'operaciones') OR (app_rol() = 'aliada' AND (familia_id IN (SELECT familia_id FROM remisiones_aliadas WHERE clinica_id = app_clinica()))) OR (app_rol() = 'familia' AND (familia_id = app_familia())) OR (app_rol() = 'publico' AND (destino IN (SELECT email FROM usuarios WHERE id = app_llave('usuario')::uuid UNION SELECT telefono FROM usuarios WHERE id = app_llave('usuario')::uuid)))",
        ),
        (
            None,
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'comercial', 'medico') OR (app_rol() = 'aliada' AND (familia_id IN (SELECT familia_id FROM remisiones_aliadas WHERE clinica_id = app_clinica()))) OR (app_rol() = 'familia' AND (familia_id = app_familia())) OR (app_rol() = 'publico' AND (destino IN (SELECT email FROM usuarios WHERE id = app_llave('usuario')::uuid UNION SELECT telefono FROM usuarios WHERE id = app_llave('usuario')::uuid)))",
        ),
    ),
    (
        "p_mensajes_select",
        "mensajes",
        (
            "app_rol() IN ('sistema', 'atencion_cliente', 'comercial', 'medico', 'operaciones') OR (app_rol() = 'aliada' AND (familia_id IN (SELECT familia_id FROM remisiones_aliadas WHERE clinica_id = app_clinica()))) OR (app_rol() = 'familia' AND (familia_id = app_familia())) OR (app_rol() = 'publico' AND (destino IN (SELECT email FROM usuarios WHERE id = app_llave('usuario')::uuid UNION SELECT telefono FROM usuarios WHERE id = app_llave('usuario')::uuid)))",
            None,
        ),
        (
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'comercial', 'medico') OR (app_rol() = 'aliada' AND (familia_id IN (SELECT familia_id FROM remisiones_aliadas WHERE clinica_id = app_clinica()))) OR (app_rol() = 'familia' AND (familia_id = app_familia())) OR (app_rol() = 'publico' AND (destino IN (SELECT email FROM usuarios WHERE id = app_llave('usuario')::uuid UNION SELECT telefono FROM usuarios WHERE id = app_llave('usuario')::uuid)))",
            None,
        ),
    ),
    (
        "p_paradas_ruta_insert",
        "paradas_ruta",
        (None, "app_rol() IN ('sistema', 'operaciones')"),
        (None, "app_rol() IN ('sistema', 'administracion')"),
    ),
    (
        "p_paradas_ruta_select",
        "paradas_ruta",
        ("app_rol() IN ('sistema', 'gerencia', 'medico', 'operaciones')", None),
        ("app_rol() IN ('sistema', 'administracion', 'gerencia', 'medico')", None),
    ),
    (
        "p_paradas_ruta_update",
        "paradas_ruta",
        (
            "app_rol() IN ('sistema', 'medico', 'operaciones')",
            "app_rol() IN ('sistema', 'medico', 'operaciones')",
        ),
        (
            "app_rol() IN ('sistema', 'administracion', 'medico')",
            "app_rol() IN ('sistema', 'administracion', 'medico')",
        ),
    ),
    (
        "p_pendientes_select",
        "pendientes",
        ("app_rol() IN ('sistema', 'atencion_cliente', 'medico', 'operaciones')", None),
        ("app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'medico')", None),
    ),
    (
        "p_pendientes_update",
        "pendientes",
        (
            "app_rol() IN ('sistema', 'atencion_cliente', 'operaciones')",
            "app_rol() IN ('sistema', 'atencion_cliente', 'operaciones')",
        ),
        (
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente')",
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente')",
        ),
    ),
    (
        "p_periodos_sin_cobertura_select",
        "periodos_sin_cobertura",
        (
            "app_rol() IN ('sistema', 'admin', 'atencion_cliente', 'comercial', 'gerencia', 'medico', 'operaciones') OR (app_rol() = 'aliada' AND (familia_id IN (SELECT familia_id FROM remisiones_aliadas WHERE clinica_id = app_clinica()))) OR (app_rol() = 'familia' AND (familia_id = app_familia()))",
            None,
        ),
        (
            "app_rol() IN ('sistema', 'admin', 'administracion', 'atencion_cliente', 'comercial', 'gerencia', 'medico') OR (app_rol() = 'aliada' AND (familia_id IN (SELECT familia_id FROM remisiones_aliadas WHERE clinica_id = app_clinica()))) OR (app_rol() = 'familia' AND (familia_id = app_familia()))",
            None,
        ),
    ),
    (
        "p_planes_select",
        "planes",
        (
            "app_rol() IN ('sistema', 'admin', 'atencion_cliente', 'comercial', 'familia', 'gerencia', 'medico', 'operaciones', 'publico')",
            None,
        ),
        (
            "app_rol() IN ('sistema', 'admin', 'administracion', 'atencion_cliente', 'comercial', 'familia', 'gerencia', 'medico', 'publico')",
            None,
        ),
    ),
    (
        "p_planificaciones_ruta_insert",
        "planificaciones_ruta",
        (None, "app_rol() IN ('sistema', 'operaciones')"),
        (None, "app_rol() IN ('sistema', 'administracion')"),
    ),
    (
        "p_planificaciones_ruta_select",
        "planificaciones_ruta",
        ("app_rol() IN ('sistema', 'operaciones')", None),
        ("app_rol() IN ('sistema', 'administracion')", None),
    ),
    (
        "p_plantillas_whatsapp_select",
        "plantillas_whatsapp",
        (
            "app_rol() IN ('sistema', 'admin', 'aliada', 'atencion_cliente', 'comercial', 'familia', 'medico', 'operaciones', 'publico')",
            None,
        ),
        (
            "app_rol() IN ('sistema', 'admin', 'administracion', 'aliada', 'atencion_cliente', 'comercial', 'familia', 'medico', 'publico')",
            None,
        ),
    ),
    (
        "p_reglas_select",
        "reglas",
        (
            "app_rol() IN ('sistema', 'admin', 'aliada', 'atencion_cliente', 'comercial', 'familia', 'medico', 'operaciones')",
            None,
        ),
        (
            "app_rol() IN ('sistema', 'admin', 'administracion', 'aliada', 'atencion_cliente', 'comercial', 'familia', 'medico')",
            None,
        ),
    ),
    (
        "p_remisiones_aliadas_select",
        "remisiones_aliadas",
        (
            "app_rol() IN ('sistema', 'atencion_cliente', 'gerencia', 'operaciones') OR (app_rol() = 'aliada' AND (clinica_id = app_clinica()))",
            None,
        ),
        (
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'gerencia') OR (app_rol() = 'aliada' AND (clinica_id = app_clinica()))",
            None,
        ),
    ),
    (
        "p_rutas_select",
        "rutas",
        ("app_rol() IN ('sistema', 'gerencia', 'medico', 'operaciones')", None),
        ("app_rol() IN ('sistema', 'administracion', 'gerencia', 'medico')", None),
    ),
    (
        "p_rutas_update",
        "rutas",
        (
            "app_rol() IN ('sistema', 'medico', 'operaciones')",
            "app_rol() IN ('sistema', 'medico', 'operaciones')",
        ),
        (
            "app_rol() IN ('sistema', 'administracion', 'medico')",
            "app_rol() IN ('sistema', 'administracion', 'medico')",
        ),
    ),
    (
        "p_servicio_pasos_select",
        "servicio_pasos",
        (
            "app_rol() IN ('sistema', 'atencion_cliente', 'medico', 'operaciones') OR (app_rol() = 'aliada' AND (servicio_id IN (SELECT servicio_id FROM remisiones_aliadas WHERE clinica_id = app_clinica())))",
            None,
        ),
        (
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'medico') OR (app_rol() = 'aliada' AND (servicio_id IN (SELECT servicio_id FROM remisiones_aliadas WHERE clinica_id = app_clinica())))",
            None,
        ),
    ),
    (
        "p_servicios_insert",
        "servicios",
        (
            None,
            "app_rol() IN ('sistema', 'atencion_cliente', 'operaciones') OR (app_rol() = 'familia' AND (familia_id = app_familia()))",
        ),
        (
            None,
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente') OR (app_rol() = 'familia' AND (familia_id = app_familia()))",
        ),
    ),
    (
        "p_servicios_select",
        "servicios",
        (
            "app_rol() IN ('sistema', 'atencion_cliente', 'comercial', 'gerencia', 'medico', 'operaciones') OR (app_rol() = 'aliada' AND (id IN (SELECT servicio_id FROM remisiones_aliadas WHERE clinica_id = app_clinica()))) OR (app_rol() = 'familia' AND (familia_id = app_familia())) OR (app_rol() = 'publico' AND (id IN (SELECT servicio_id FROM encuestas WHERE token = app_llave('encuesta'))))",
            None,
        ),
        (
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'comercial', 'gerencia', 'medico') OR (app_rol() = 'aliada' AND (id IN (SELECT servicio_id FROM remisiones_aliadas WHERE clinica_id = app_clinica()))) OR (app_rol() = 'familia' AND (familia_id = app_familia())) OR (app_rol() = 'publico' AND (id IN (SELECT servicio_id FROM encuestas WHERE token = app_llave('encuesta'))))",
            None,
        ),
    ),
    (
        "p_servicios_update",
        "servicios",
        (
            "app_rol() IN ('sistema', 'atencion_cliente', 'medico', 'operaciones') OR (app_rol() = 'aliada' AND (id IN (SELECT servicio_id FROM remisiones_aliadas WHERE clinica_id = app_clinica()))) OR (app_rol() = 'familia' AND (familia_id = app_familia()))",
            "app_rol() IN ('sistema', 'atencion_cliente', 'medico', 'operaciones') OR (app_rol() = 'aliada' AND (id IN (SELECT servicio_id FROM remisiones_aliadas WHERE clinica_id = app_clinica()))) OR (app_rol() = 'familia' AND (familia_id = app_familia()))",
        ),
        (
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'medico') OR (app_rol() = 'aliada' AND (id IN (SELECT servicio_id FROM remisiones_aliadas WHERE clinica_id = app_clinica()))) OR (app_rol() = 'familia' AND (familia_id = app_familia()))",
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'medico') OR (app_rol() = 'aliada' AND (id IN (SELECT servicio_id FROM remisiones_aliadas WHERE clinica_id = app_clinica()))) OR (app_rol() = 'familia' AND (familia_id = app_familia()))",
        ),
    ),
    (
        "p_sesiones_select",
        "sesiones",
        (
            "app_rol() IN ('sistema', 'admin') OR (app_rol() = 'aliada' AND (usuario_id = app_usuario())) OR (app_rol() = 'atencion_cliente' AND (usuario_id = app_usuario())) OR (app_rol() = 'comercial' AND (usuario_id = app_usuario())) OR (app_rol() = 'familia' AND (usuario_id = app_usuario())) OR (app_rol() = 'gerencia' AND (usuario_id = app_usuario())) OR (app_rol() = 'medico' AND (usuario_id = app_usuario())) OR (app_rol() = 'operaciones' AND (usuario_id = app_usuario())) OR (app_rol() = 'publico' AND (id = app_llave('sesion')::uuid OR refresh_hash = app_llave('renovacion') OR refresh_hash_anterior = app_llave('renovacion') OR usuario_id = app_llave('autenticado')::uuid OR usuario_id = app_llave('revocar')::uuid))",
            None,
        ),
        (
            "app_rol() IN ('sistema', 'admin') OR (app_rol() = 'administracion' AND (usuario_id = app_usuario())) OR (app_rol() = 'aliada' AND (usuario_id = app_usuario())) OR (app_rol() = 'atencion_cliente' AND (usuario_id = app_usuario())) OR (app_rol() = 'comercial' AND (usuario_id = app_usuario())) OR (app_rol() = 'familia' AND (usuario_id = app_usuario())) OR (app_rol() = 'gerencia' AND (usuario_id = app_usuario())) OR (app_rol() = 'medico' AND (usuario_id = app_usuario())) OR (app_rol() = 'publico' AND (id = app_llave('sesion')::uuid OR refresh_hash = app_llave('renovacion') OR refresh_hash_anterior = app_llave('renovacion') OR usuario_id = app_llave('autenticado')::uuid OR usuario_id = app_llave('revocar')::uuid))",
            None,
        ),
    ),
    (
        "p_sesiones_update",
        "sesiones",
        (
            "app_rol() IN ('sistema', 'admin') OR (app_rol() = 'aliada' AND (usuario_id = app_usuario())) OR (app_rol() = 'atencion_cliente' AND (usuario_id = app_usuario())) OR (app_rol() = 'comercial' AND (usuario_id = app_usuario())) OR (app_rol() = 'familia' AND (usuario_id = app_usuario())) OR (app_rol() = 'gerencia' AND (usuario_id = app_usuario())) OR (app_rol() = 'medico' AND (usuario_id = app_usuario())) OR (app_rol() = 'operaciones' AND (usuario_id = app_usuario())) OR (app_rol() = 'publico' AND (id = app_llave('sesion')::uuid OR refresh_hash = app_llave('renovacion') OR refresh_hash_anterior = app_llave('renovacion') OR usuario_id = app_llave('autenticado')::uuid OR usuario_id = app_llave('revocar')::uuid))",
            "app_rol() IN ('sistema', 'admin') OR (app_rol() = 'aliada' AND (usuario_id = app_usuario())) OR (app_rol() = 'atencion_cliente' AND (usuario_id = app_usuario())) OR (app_rol() = 'comercial' AND (usuario_id = app_usuario())) OR (app_rol() = 'familia' AND (usuario_id = app_usuario())) OR (app_rol() = 'gerencia' AND (usuario_id = app_usuario())) OR (app_rol() = 'medico' AND (usuario_id = app_usuario())) OR (app_rol() = 'operaciones' AND (usuario_id = app_usuario())) OR (app_rol() = 'publico' AND (id = app_llave('sesion')::uuid OR refresh_hash = app_llave('renovacion') OR refresh_hash_anterior = app_llave('renovacion') OR usuario_id = app_llave('autenticado')::uuid OR usuario_id = app_llave('revocar')::uuid))",
        ),
        (
            "app_rol() IN ('sistema', 'admin') OR (app_rol() = 'administracion' AND (usuario_id = app_usuario())) OR (app_rol() = 'aliada' AND (usuario_id = app_usuario())) OR (app_rol() = 'atencion_cliente' AND (usuario_id = app_usuario())) OR (app_rol() = 'comercial' AND (usuario_id = app_usuario())) OR (app_rol() = 'familia' AND (usuario_id = app_usuario())) OR (app_rol() = 'gerencia' AND (usuario_id = app_usuario())) OR (app_rol() = 'medico' AND (usuario_id = app_usuario())) OR (app_rol() = 'publico' AND (id = app_llave('sesion')::uuid OR refresh_hash = app_llave('renovacion') OR refresh_hash_anterior = app_llave('renovacion') OR usuario_id = app_llave('autenticado')::uuid OR usuario_id = app_llave('revocar')::uuid))",
            "app_rol() IN ('sistema', 'admin') OR (app_rol() = 'administracion' AND (usuario_id = app_usuario())) OR (app_rol() = 'aliada' AND (usuario_id = app_usuario())) OR (app_rol() = 'atencion_cliente' AND (usuario_id = app_usuario())) OR (app_rol() = 'comercial' AND (usuario_id = app_usuario())) OR (app_rol() = 'familia' AND (usuario_id = app_usuario())) OR (app_rol() = 'gerencia' AND (usuario_id = app_usuario())) OR (app_rol() = 'medico' AND (usuario_id = app_usuario())) OR (app_rol() = 'publico' AND (id = app_llave('sesion')::uuid OR refresh_hash = app_llave('renovacion') OR refresh_hash_anterior = app_llave('renovacion') OR usuario_id = app_llave('autenticado')::uuid OR usuario_id = app_llave('revocar')::uuid))",
        ),
    ),
    (
        "p_tareas_insert",
        "tareas",
        (
            None,
            "app_rol() IN ('sistema', 'atencion_cliente', 'comercial', 'medico', 'operaciones') OR (app_rol() = 'aliada' AND (familia_id IN (SELECT familia_id FROM remisiones_aliadas WHERE clinica_id = app_clinica()))) OR (app_rol() = 'familia' AND (familia_id = app_familia())) OR (app_rol() = 'publico' AND (servicio_id IN (SELECT servicio_id FROM encuestas WHERE token = app_llave('encuesta'))))",
        ),
        (
            None,
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'comercial', 'medico') OR (app_rol() = 'aliada' AND (familia_id IN (SELECT familia_id FROM remisiones_aliadas WHERE clinica_id = app_clinica()))) OR (app_rol() = 'familia' AND (familia_id = app_familia())) OR (app_rol() = 'publico' AND (servicio_id IN (SELECT servicio_id FROM encuestas WHERE token = app_llave('encuesta'))))",
        ),
    ),
    (
        "p_tareas_select",
        "tareas",
        (
            "app_rol() IN ('sistema', 'atencion_cliente', 'comercial', 'medico', 'operaciones') OR (app_rol() = 'aliada' AND (familia_id IN (SELECT familia_id FROM remisiones_aliadas WHERE clinica_id = app_clinica()))) OR (app_rol() = 'familia' AND (familia_id = app_familia())) OR (app_rol() = 'publico' AND (servicio_id IN (SELECT servicio_id FROM encuestas WHERE token = app_llave('encuesta'))))",
            None,
        ),
        (
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'comercial', 'medico') OR (app_rol() = 'aliada' AND (familia_id IN (SELECT familia_id FROM remisiones_aliadas WHERE clinica_id = app_clinica()))) OR (app_rol() = 'familia' AND (familia_id = app_familia())) OR (app_rol() = 'publico' AND (servicio_id IN (SELECT servicio_id FROM encuestas WHERE token = app_llave('encuesta'))))",
            None,
        ),
    ),
    (
        "p_tareas_update",
        "tareas",
        (
            "app_rol() IN ('sistema', 'atencion_cliente', 'comercial', 'medico', 'operaciones')",
            "app_rol() IN ('sistema', 'atencion_cliente', 'comercial', 'medico', 'operaciones')",
        ),
        (
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'comercial', 'medico')",
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'comercial', 'medico')",
        ),
    ),
    (
        "p_tarifas_periodicidad_select",
        "tarifas_periodicidad",
        (
            "app_rol() IN ('sistema', 'admin', 'atencion_cliente', 'comercial', 'familia', 'gerencia', 'medico', 'operaciones', 'publico')",
            None,
        ),
        (
            "app_rol() IN ('sistema', 'admin', 'administracion', 'atencion_cliente', 'comercial', 'familia', 'gerencia', 'medico', 'publico')",
            None,
        ),
    ),
    (
        "p_tarifas_plan_select",
        "tarifas_plan",
        (
            "app_rol() IN ('sistema', 'admin', 'atencion_cliente', 'comercial', 'familia', 'gerencia', 'medico', 'operaciones', 'publico')",
            None,
        ),
        (
            "app_rol() IN ('sistema', 'admin', 'administracion', 'atencion_cliente', 'comercial', 'familia', 'gerencia', 'medico', 'publico')",
            None,
        ),
    ),
    (
        "p_tipos_servicio_select",
        "tipos_servicio",
        (
            "app_rol() IN ('sistema', 'admin', 'aliada', 'atencion_cliente', 'comercial', 'familia', 'gerencia', 'medico', 'operaciones', 'publico')",
            None,
        ),
        (
            "app_rol() IN ('sistema', 'admin', 'administracion', 'aliada', 'atencion_cliente', 'comercial', 'familia', 'gerencia', 'medico', 'publico')",
            None,
        ),
    ),
    (
        "p_usuarios_select",
        "usuarios",
        (
            "app_rol() IN ('sistema', 'admin', 'atencion_cliente', 'comercial', 'gerencia', 'medico', 'operaciones') OR (app_rol() = 'aliada' AND (id = app_usuario())) OR (app_rol() = 'familia' AND (id = app_usuario())) OR (app_rol() = 'publico' AND (id = app_llave('usuario')::uuid OR id = app_llave('autenticado')::uuid OR email = app_llave('ingreso_email') OR telefono = app_llave('ingreso_telefono') OR id IN (SELECT profesional_id FROM servicios WHERE id IN (SELECT servicio_id FROM encuestas WHERE token = app_llave('encuesta')))))",
            None,
        ),
        (
            "app_rol() IN ('sistema', 'admin', 'administracion', 'atencion_cliente', 'comercial', 'gerencia', 'medico') OR (app_rol() = 'aliada' AND (id = app_usuario())) OR (app_rol() = 'familia' AND (id = app_usuario())) OR (app_rol() = 'publico' AND (id = app_llave('usuario')::uuid OR id = app_llave('autenticado')::uuid OR email = app_llave('ingreso_email') OR telefono = app_llave('ingreso_telefono') OR id IN (SELECT profesional_id FROM servicios WHERE id IN (SELECT servicio_id FROM encuestas WHERE token = app_llave('encuesta')))))",
            None,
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
    # Las politicas comparan app_rol() con texto, no con el enum: renombrar el valor no las
    # toca, y cada una se reescribe con el nombre nuevo.
    op.execute("ALTER TYPE rol RENAME VALUE 'operaciones' TO 'administracion'")
    for nombre, tabla, _, (usar, comprobar) in CAMBIOS:
        _alterar(nombre, tabla, usar, comprobar)


def downgrade() -> None:
    for nombre, tabla, (usar, comprobar), _ in CAMBIOS:
        _alterar(nombre, tabla, usar, comprobar)
    op.execute("ALTER TYPE rol RENAME VALUE 'administracion' TO 'operaciones'")
