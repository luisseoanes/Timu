# ruff: noqa: E501  (politicas congeladas: expresiones SQL largas)
"""RLS: una persona con varios perfiles tiene la union de sus permisos

Unidad 59 (12-09). Tres personas de TIMU llevan Administracion y ademas otra funcion cada una
(respuesta 51). El contexto de la transaccion lleva en `app.rol` los perfiles de la persona,
ordenados y separados por comas (con uno solo, su nombre, como antes), y `app_roles()` los
devuelve como lista. Todas las politicas pasan de `app_rol() IN (...)` a `app_roles() && ARRAY[...]`
y de `app_rol() = 'x'` a `'x' = ANY (app_roles())`: basta un perfil de la persona que lo admita.
Estan la expresion anterior y la nueva de cada politica (congeladas, generadas de
app/core/permisos_db.py). `app_rol()` se queda: la usan las politicas del downgrade.

Las funciones que comparan `app.rol` con 'admin' (anonimizar_familia) o 'sistema' (0035) no
cambian: esos perfiles van solos (`SOLOS` en app/core/database.py).

Revision ID: 0082
Revises: 0081
Create Date: 2026-12-09 20:00:00
"""

from alembic import op

revision = "0082"
down_revision = "0081"
branch_labels = None
depends_on = None

_APP_ROLES = (
    "CREATE FUNCTION app_roles() RETURNS text[] LANGUAGE sql STABLE"
    " AS $$ SELECT string_to_array(nullif(current_setting('app.rol', true), ''), ',') $$"
)

# (nombre, tabla, (USING, WITH CHECK) anterior, (USING, WITH CHECK) nueva)
CAMBIOS = [
    (
        "p_adjuntos_clinicos_delete",
        "adjuntos_clinicos",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_adjuntos_clinicos_insert",
        "adjuntos_clinicos",
        (
            None,
            "app_rol() IN ('sistema', 'medico')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'medico']",
        ),
    ),
    (
        "p_adjuntos_clinicos_select",
        "adjuntos_clinicos",
        (
            "app_rol() IN ('sistema', 'atencion_cliente', 'medico') OR (app_rol() = 'familia' AND (historia_id IN (SELECT id FROM historias_clinicas WHERE familia_id = app_familia() AND estado <> 'borrador')))",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'atencion_cliente', 'medico'] OR ('familia' = ANY (app_roles()) AND (historia_id IN (SELECT id FROM historias_clinicas WHERE familia_id = app_familia() AND estado <> 'borrador')))",
            None,
        ),
    ),
    (
        "p_adjuntos_clinicos_update",
        "adjuntos_clinicos",
        (
            "app_rol() IN ('sistema')",
            "app_rol() IN ('sistema')",
        ),
        (
            "app_roles() && ARRAY['sistema']",
            "app_roles() && ARRAY['sistema']",
        ),
    ),
    (
        "p_afiliaciones_mascota_delete",
        "afiliaciones_mascota",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_afiliaciones_mascota_insert",
        "afiliaciones_mascota",
        (
            None,
            "app_rol() IN ('sistema', 'atencion_cliente', 'comercial')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'atencion_cliente', 'comercial']",
        ),
    ),
    (
        "p_afiliaciones_mascota_select",
        "afiliaciones_mascota",
        (
            "app_rol() IN ('sistema', 'admin', 'administracion', 'atencion_cliente', 'auxiliar', 'comercial', 'medico') OR (app_rol() = 'familia' AND (familia_id = app_familia()))",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'admin', 'administracion', 'atencion_cliente', 'auxiliar', 'comercial', 'medico'] OR ('familia' = ANY (app_roles()) AND (familia_id = app_familia()))",
            None,
        ),
    ),
    (
        "p_afiliaciones_mascota_update",
        "afiliaciones_mascota",
        (
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'comercial')",
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'comercial')",
        ),
        (
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente', 'comercial']",
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente', 'comercial']",
        ),
    ),
    (
        "p_altas_peludo_delete",
        "altas_peludo",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_altas_peludo_insert",
        "altas_peludo",
        (
            None,
            "app_rol() IN ('sistema', 'atencion_cliente', 'comercial') OR (app_rol() = 'familia' AND (familia_id = app_familia()))",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'atencion_cliente', 'comercial'] OR ('familia' = ANY (app_roles()) AND (familia_id = app_familia()))",
        ),
    ),
    (
        "p_altas_peludo_select",
        "altas_peludo",
        (
            "app_rol() IN ('sistema', 'atencion_cliente', 'comercial') OR (app_rol() = 'familia' AND (familia_id = app_familia()))",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'atencion_cliente', 'comercial'] OR ('familia' = ANY (app_roles()) AND (familia_id = app_familia()))",
            None,
        ),
    ),
    (
        "p_altas_peludo_update",
        "altas_peludo",
        (
            "app_rol() IN ('sistema', 'atencion_cliente', 'comercial') OR (app_rol() = 'familia' AND (familia_id = app_familia()))",
            "app_rol() IN ('sistema', 'atencion_cliente', 'comercial') OR (app_rol() = 'familia' AND (familia_id = app_familia()))",
        ),
        (
            "app_roles() && ARRAY['sistema', 'atencion_cliente', 'comercial'] OR ('familia' = ANY (app_roles()) AND (familia_id = app_familia()))",
            "app_roles() && ARRAY['sistema', 'atencion_cliente', 'comercial'] OR ('familia' = ANY (app_roles()) AND (familia_id = app_familia()))",
        ),
    ),
    (
        "p_aplicaciones_pago_delete",
        "aplicaciones_pago",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_aplicaciones_pago_insert",
        "aplicaciones_pago",
        (
            None,
            "app_rol() IN ('sistema', 'administracion', 'comercial')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'administracion', 'comercial']",
        ),
    ),
    (
        "p_aplicaciones_pago_select",
        "aplicaciones_pago",
        (
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'comercial', 'gerencia') OR (app_rol() = 'familia' AND (pago_id IN (SELECT id FROM pagos WHERE familia_id = app_familia())))",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente', 'comercial', 'gerencia'] OR ('familia' = ANY (app_roles()) AND (pago_id IN (SELECT id FROM pagos WHERE familia_id = app_familia())))",
            None,
        ),
    ),
    (
        "p_aplicaciones_pago_update",
        "aplicaciones_pago",
        (
            "app_rol() IN ('sistema')",
            "app_rol() IN ('sistema')",
        ),
        (
            "app_roles() && ARRAY['sistema']",
            "app_roles() && ARRAY['sistema']",
        ),
    ),
    (
        "p_arboles_conversacion_delete",
        "arboles_conversacion",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_arboles_conversacion_insert",
        "arboles_conversacion",
        (
            None,
            "app_rol() IN ('sistema', 'admin')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'admin']",
        ),
    ),
    (
        "p_arboles_conversacion_select",
        "arboles_conversacion",
        (
            "app_rol() IN ('sistema', 'admin', 'comercial')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'admin', 'comercial']",
            None,
        ),
    ),
    (
        "p_arboles_conversacion_update",
        "arboles_conversacion",
        (
            "app_rol() IN ('sistema', 'admin')",
            "app_rol() IN ('sistema', 'admin')",
        ),
        (
            "app_roles() && ARRAY['sistema', 'admin']",
            "app_roles() && ARRAY['sistema', 'admin']",
        ),
    ),
    (
        "p_archivos_delete",
        "archivos",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_archivos_insert",
        "archivos",
        (
            None,
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'auxiliar', 'comercial', 'medico') OR (app_rol() = 'familia' AND (subido_por_id = app_usuario() OR id IN (SELECT foto_archivo_id FROM mascotas WHERE familia_id = app_familia()) OR id IN (SELECT documento_archivo_id FROM contratos WHERE familia_id = app_familia()) OR id IN (SELECT archivo_id FROM adjuntos_clinicos WHERE historia_id IN (SELECT id FROM historias_clinicas WHERE familia_id = app_familia() AND estado <> 'borrador')) OR id IN (SELECT archivo_id FROM carnets_emitidos WHERE mascota_id IN (SELECT id FROM mascotas WHERE familia_id = app_familia())) OR id IN (SELECT archivo_id FROM documentos_familia WHERE familia_id = app_familia() AND visible_familia AND activo)))",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente', 'auxiliar', 'comercial', 'medico'] OR ('familia' = ANY (app_roles()) AND (subido_por_id = app_usuario() OR id IN (SELECT foto_archivo_id FROM mascotas WHERE familia_id = app_familia()) OR id IN (SELECT documento_archivo_id FROM contratos WHERE familia_id = app_familia()) OR id IN (SELECT archivo_id FROM adjuntos_clinicos WHERE historia_id IN (SELECT id FROM historias_clinicas WHERE familia_id = app_familia() AND estado <> 'borrador')) OR id IN (SELECT archivo_id FROM carnets_emitidos WHERE mascota_id IN (SELECT id FROM mascotas WHERE familia_id = app_familia())) OR id IN (SELECT archivo_id FROM documentos_familia WHERE familia_id = app_familia() AND visible_familia AND activo)))",
        ),
    ),
    (
        "p_archivos_select",
        "archivos",
        (
            "app_rol() IN ('sistema', 'admin', 'administracion', 'atencion_cliente', 'auxiliar', 'comercial', 'medico') OR (app_rol() = 'familia' AND (subido_por_id = app_usuario() OR id IN (SELECT foto_archivo_id FROM mascotas WHERE familia_id = app_familia()) OR id IN (SELECT documento_archivo_id FROM contratos WHERE familia_id = app_familia()) OR id IN (SELECT archivo_id FROM adjuntos_clinicos WHERE historia_id IN (SELECT id FROM historias_clinicas WHERE familia_id = app_familia() AND estado <> 'borrador')) OR id IN (SELECT archivo_id FROM carnets_emitidos WHERE mascota_id IN (SELECT id FROM mascotas WHERE familia_id = app_familia())) OR id IN (SELECT archivo_id FROM documentos_familia WHERE familia_id = app_familia() AND visible_familia AND activo))) OR (app_rol() = 'publico' AND (proposito::text = 'logo_aliada' AND id IN (SELECT logo_archivo_id FROM clinicas_aliadas WHERE en_portada AND activa)))",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'admin', 'administracion', 'atencion_cliente', 'auxiliar', 'comercial', 'medico'] OR ('familia' = ANY (app_roles()) AND (subido_por_id = app_usuario() OR id IN (SELECT foto_archivo_id FROM mascotas WHERE familia_id = app_familia()) OR id IN (SELECT documento_archivo_id FROM contratos WHERE familia_id = app_familia()) OR id IN (SELECT archivo_id FROM adjuntos_clinicos WHERE historia_id IN (SELECT id FROM historias_clinicas WHERE familia_id = app_familia() AND estado <> 'borrador')) OR id IN (SELECT archivo_id FROM carnets_emitidos WHERE mascota_id IN (SELECT id FROM mascotas WHERE familia_id = app_familia())) OR id IN (SELECT archivo_id FROM documentos_familia WHERE familia_id = app_familia() AND visible_familia AND activo))) OR ('publico' = ANY (app_roles()) AND (proposito::text = 'logo_aliada' AND id IN (SELECT logo_archivo_id FROM clinicas_aliadas WHERE en_portada AND activa)))",
            None,
        ),
    ),
    (
        "p_archivos_update",
        "archivos",
        (
            "app_rol() IN ('sistema')",
            "app_rol() IN ('sistema')",
        ),
        (
            "app_roles() && ARRAY['sistema']",
            "app_roles() && ARRAY['sistema']",
        ),
    ),
    (
        "p_auditoria_delete",
        "auditoria",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_auditoria_insert",
        "auditoria",
        (
            None,
            "app_rol() IN ('sistema')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema']",
        ),
    ),
    (
        "p_auditoria_select",
        "auditoria",
        (
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'comercial')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente', 'comercial']",
            None,
        ),
    ),
    (
        "p_auditoria_update",
        "auditoria",
        (
            "app_rol() IN ('sistema')",
            "app_rol() IN ('sistema')",
        ),
        (
            "app_roles() && ARRAY['sistema']",
            "app_roles() && ARRAY['sistema']",
        ),
    ),
    (
        "p_avisos_cartera_delete",
        "avisos_cartera",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_avisos_cartera_insert",
        "avisos_cartera",
        (
            None,
            "app_rol() IN ('sistema')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema']",
        ),
    ),
    (
        "p_avisos_cartera_select",
        "avisos_cartera",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_avisos_cartera_update",
        "avisos_cartera",
        (
            "app_rol() IN ('sistema')",
            "app_rol() IN ('sistema')",
        ),
        (
            "app_roles() && ARRAY['sistema']",
            "app_roles() && ARRAY['sistema']",
        ),
    ),
    (
        "p_bajas_comunicaciones_delete",
        "bajas_comunicaciones",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_bajas_comunicaciones_insert",
        "bajas_comunicaciones",
        (
            None,
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'auxiliar', 'comercial', 'medico')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente', 'auxiliar', 'comercial', 'medico']",
        ),
    ),
    (
        "p_bajas_comunicaciones_select",
        "bajas_comunicaciones",
        (
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'auxiliar', 'comercial', 'medico') OR (app_rol() = 'aliada' AND (destino IN (SELECT telefono FROM familias WHERE id IN (SELECT familia_id FROM remisiones_aliadas WHERE clinica_id = app_clinica()) UNION SELECT email FROM familias WHERE id IN (SELECT familia_id FROM remisiones_aliadas WHERE clinica_id = app_clinica())))) OR (app_rol() = 'familia' AND (destino IN (SELECT telefono FROM familias WHERE id IN (app_familia()) UNION SELECT email FROM familias WHERE id IN (app_familia()))))",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente', 'auxiliar', 'comercial', 'medico'] OR ('aliada' = ANY (app_roles()) AND (destino IN (SELECT telefono FROM familias WHERE id IN (SELECT familia_id FROM remisiones_aliadas WHERE clinica_id = app_clinica()) UNION SELECT email FROM familias WHERE id IN (SELECT familia_id FROM remisiones_aliadas WHERE clinica_id = app_clinica())))) OR ('familia' = ANY (app_roles()) AND (destino IN (SELECT telefono FROM familias WHERE id IN (app_familia()) UNION SELECT email FROM familias WHERE id IN (app_familia()))))",
            None,
        ),
    ),
    (
        "p_bajas_comunicaciones_update",
        "bajas_comunicaciones",
        (
            "app_rol() IN ('sistema', 'atencion_cliente', 'comercial')",
            "app_rol() IN ('sistema', 'atencion_cliente', 'comercial')",
        ),
        (
            "app_roles() && ARRAY['sistema', 'atencion_cliente', 'comercial']",
            "app_roles() && ARRAY['sistema', 'atencion_cliente', 'comercial']",
        ),
    ),
    (
        "p_beneficios_adicionales_plan_delete",
        "beneficios_adicionales_plan",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_beneficios_adicionales_plan_insert",
        "beneficios_adicionales_plan",
        (
            None,
            "app_rol() IN ('sistema', 'admin')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'admin']",
        ),
    ),
    (
        "p_beneficios_adicionales_plan_select",
        "beneficios_adicionales_plan",
        (
            "app_rol() IN ('sistema', 'admin', 'administracion', 'atencion_cliente', 'auxiliar', 'comercial', 'familia', 'gerencia', 'medico', 'publico')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'admin', 'administracion', 'atencion_cliente', 'auxiliar', 'comercial', 'familia', 'gerencia', 'medico', 'publico']",
            None,
        ),
    ),
    (
        "p_beneficios_adicionales_plan_update",
        "beneficios_adicionales_plan",
        (
            "app_rol() IN ('sistema', 'admin')",
            "app_rol() IN ('sistema', 'admin')",
        ),
        (
            "app_roles() && ARRAY['sistema', 'admin']",
            "app_roles() && ARRAY['sistema', 'admin']",
        ),
    ),
    (
        "p_beneficios_plan_delete",
        "beneficios_plan",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_beneficios_plan_insert",
        "beneficios_plan",
        (
            None,
            "app_rol() IN ('sistema', 'admin')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'admin']",
        ),
    ),
    (
        "p_beneficios_plan_select",
        "beneficios_plan",
        (
            "app_rol() IN ('sistema', 'admin', 'administracion', 'atencion_cliente', 'auxiliar', 'comercial', 'familia', 'gerencia', 'medico', 'publico')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'admin', 'administracion', 'atencion_cliente', 'auxiliar', 'comercial', 'familia', 'gerencia', 'medico', 'publico']",
            None,
        ),
    ),
    (
        "p_beneficios_plan_update",
        "beneficios_plan",
        (
            "app_rol() IN ('sistema', 'admin')",
            "app_rol() IN ('sistema', 'admin')",
        ),
        (
            "app_roles() && ARRAY['sistema', 'admin']",
            "app_roles() && ARRAY['sistema', 'admin']",
        ),
    ),
    (
        "p_bloqueos_agenda_delete",
        "bloqueos_agenda",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_bloqueos_agenda_insert",
        "bloqueos_agenda",
        (
            None,
            "app_rol() IN ('sistema', 'administracion')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'administracion']",
        ),
    ),
    (
        "p_bloqueos_agenda_select",
        "bloqueos_agenda",
        (
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'familia')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente', 'familia']",
            None,
        ),
    ),
    (
        "p_bloqueos_agenda_update",
        "bloqueos_agenda",
        (
            "app_rol() IN ('sistema')",
            "app_rol() IN ('sistema')",
        ),
        (
            "app_roles() && ARRAY['sistema']",
            "app_roles() && ARRAY['sistema']",
        ),
    ),
    (
        "p_cambios_plan_delete",
        "cambios_plan",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_cambios_plan_insert",
        "cambios_plan",
        (
            None,
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'comercial')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente', 'comercial']",
        ),
    ),
    (
        "p_cambios_plan_select",
        "cambios_plan",
        (
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'comercial')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente', 'comercial']",
            None,
        ),
    ),
    (
        "p_cambios_plan_update",
        "cambios_plan",
        (
            "app_rol() IN ('sistema')",
            "app_rol() IN ('sistema')",
        ),
        (
            "app_roles() && ARRAY['sistema']",
            "app_roles() && ARRAY['sistema']",
        ),
    ),
    (
        "p_campanas_delete",
        "campanas",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_campanas_insert",
        "campanas",
        (
            None,
            "app_rol() IN ('sistema', 'comercial')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'comercial']",
        ),
    ),
    (
        "p_campanas_select",
        "campanas",
        (
            "app_rol() IN ('sistema', 'comercial')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'comercial']",
            None,
        ),
    ),
    (
        "p_campanas_update",
        "campanas",
        (
            "app_rol() IN ('sistema', 'comercial')",
            "app_rol() IN ('sistema', 'comercial')",
        ),
        (
            "app_roles() && ARRAY['sistema', 'comercial']",
            "app_roles() && ARRAY['sistema', 'comercial']",
        ),
    ),
    (
        "p_carnets_emitidos_delete",
        "carnets_emitidos",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_carnets_emitidos_insert",
        "carnets_emitidos",
        (
            None,
            "app_rol() IN ('sistema', 'atencion_cliente', 'medico') OR (app_rol() = 'familia' AND (mascota_id IN (SELECT id FROM mascotas WHERE familia_id = app_familia())))",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'atencion_cliente', 'medico'] OR ('familia' = ANY (app_roles()) AND (mascota_id IN (SELECT id FROM mascotas WHERE familia_id = app_familia())))",
        ),
    ),
    (
        "p_carnets_emitidos_select",
        "carnets_emitidos",
        (
            "app_rol() IN ('sistema', 'atencion_cliente', 'auxiliar', 'medico') OR (app_rol() = 'familia' AND (mascota_id IN (SELECT id FROM mascotas WHERE familia_id = app_familia()))) OR (app_rol() = 'publico' AND (codigo = app_llave('carnet')))",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'atencion_cliente', 'auxiliar', 'medico'] OR ('familia' = ANY (app_roles()) AND (mascota_id IN (SELECT id FROM mascotas WHERE familia_id = app_familia()))) OR ('publico' = ANY (app_roles()) AND (codigo = app_llave('carnet')))",
            None,
        ),
    ),
    (
        "p_carnets_emitidos_update",
        "carnets_emitidos",
        (
            "app_rol() IN ('sistema')",
            "app_rol() IN ('sistema')",
        ),
        (
            "app_roles() && ARRAY['sistema']",
            "app_roles() && ARRAY['sistema']",
        ),
    ),
    (
        "p_casos_prueba_ia_delete",
        "casos_prueba_ia",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_casos_prueba_ia_insert",
        "casos_prueba_ia",
        (
            None,
            "app_rol() IN ('sistema', 'admin')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'admin']",
        ),
    ),
    (
        "p_casos_prueba_ia_select",
        "casos_prueba_ia",
        (
            "app_rol() IN ('sistema', 'admin')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'admin']",
            None,
        ),
    ),
    (
        "p_casos_prueba_ia_update",
        "casos_prueba_ia",
        (
            "app_rol() IN ('sistema')",
            "app_rol() IN ('sistema')",
        ),
        (
            "app_roles() && ARRAY['sistema']",
            "app_roles() && ARRAY['sistema']",
        ),
    ),
    (
        "p_ciudades_delete",
        "ciudades",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_ciudades_insert",
        "ciudades",
        (
            None,
            "app_rol() IN ('sistema', 'admin')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'admin']",
        ),
    ),
    (
        "p_ciudades_plan_delete",
        "ciudades_plan",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_ciudades_plan_insert",
        "ciudades_plan",
        (
            None,
            "app_rol() IN ('sistema', 'admin')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'admin']",
        ),
    ),
    (
        "p_ciudades_plan_select",
        "ciudades_plan",
        (
            "app_rol() IN ('sistema', 'admin', 'administracion', 'atencion_cliente', 'auxiliar', 'comercial', 'familia', 'gerencia', 'medico', 'publico')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'admin', 'administracion', 'atencion_cliente', 'auxiliar', 'comercial', 'familia', 'gerencia', 'medico', 'publico']",
            None,
        ),
    ),
    (
        "p_ciudades_plan_update",
        "ciudades_plan",
        (
            "app_rol() IN ('sistema', 'admin')",
            "app_rol() IN ('sistema', 'admin')",
        ),
        (
            "app_roles() && ARRAY['sistema', 'admin']",
            "app_roles() && ARRAY['sistema', 'admin']",
        ),
    ),
    (
        "p_ciudades_select",
        "ciudades",
        (
            "app_rol() IN ('sistema', 'admin', 'administracion', 'atencion_cliente', 'auxiliar', 'comercial', 'familia', 'gerencia', 'medico', 'publico')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'admin', 'administracion', 'atencion_cliente', 'auxiliar', 'comercial', 'familia', 'gerencia', 'medico', 'publico']",
            None,
        ),
    ),
    (
        "p_ciudades_update",
        "ciudades",
        (
            "app_rol() IN ('sistema', 'admin')",
            "app_rol() IN ('sistema', 'admin')",
        ),
        (
            "app_roles() && ARRAY['sistema', 'admin']",
            "app_roles() && ARRAY['sistema', 'admin']",
        ),
    ),
    (
        "p_clinicas_aliadas_delete",
        "clinicas_aliadas",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_clinicas_aliadas_insert",
        "clinicas_aliadas",
        (
            None,
            "app_rol() IN ('sistema', 'administracion')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'administracion']",
        ),
    ),
    (
        "p_clinicas_aliadas_select",
        "clinicas_aliadas",
        (
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'gerencia') OR (app_rol() = 'aliada' AND (id = app_clinica())) OR (app_rol() = 'publico' AND (en_portada AND activa))",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente', 'gerencia'] OR ('aliada' = ANY (app_roles()) AND (id = app_clinica())) OR ('publico' = ANY (app_roles()) AND (en_portada AND activa))",
            None,
        ),
    ),
    (
        "p_clinicas_aliadas_update",
        "clinicas_aliadas",
        (
            "app_rol() IN ('sistema', 'administracion')",
            "app_rol() IN ('sistema', 'administracion')",
        ),
        (
            "app_roles() && ARRAY['sistema', 'administracion']",
            "app_roles() && ARRAY['sistema', 'administracion']",
        ),
    ),
    (
        "p_configuracion_ia_delete",
        "configuracion_ia",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_configuracion_ia_insert",
        "configuracion_ia",
        (
            None,
            "app_rol() IN ('sistema')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema']",
        ),
    ),
    (
        "p_configuracion_ia_select",
        "configuracion_ia",
        (
            "app_rol() IN ('sistema', 'admin')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'admin']",
            None,
        ),
    ),
    (
        "p_configuracion_ia_update",
        "configuracion_ia",
        (
            "app_rol() IN ('sistema', 'admin')",
            "app_rol() IN ('sistema', 'admin')",
        ),
        (
            "app_roles() && ARRAY['sistema', 'admin']",
            "app_roles() && ARRAY['sistema', 'admin']",
        ),
    ),
    (
        "p_configuraciones_encuesta_delete",
        "configuraciones_encuesta",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_configuraciones_encuesta_insert",
        "configuraciones_encuesta",
        (
            None,
            "app_rol() IN ('sistema', 'admin')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'admin']",
        ),
    ),
    (
        "p_configuraciones_encuesta_select",
        "configuraciones_encuesta",
        (
            "app_rol() IN ('sistema', 'admin', 'publico')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'admin', 'publico']",
            None,
        ),
    ),
    (
        "p_configuraciones_encuesta_update",
        "configuraciones_encuesta",
        (
            "app_rol() IN ('sistema', 'admin')",
            "app_rol() IN ('sistema', 'admin')",
        ),
        (
            "app_roles() && ARRAY['sistema', 'admin']",
            "app_roles() && ARRAY['sistema', 'admin']",
        ),
    ),
    (
        "p_consultas_ia_delete",
        "consultas_ia",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_consultas_ia_insert",
        "consultas_ia",
        (
            None,
            "app_rol() IN ('sistema')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema']",
        ),
    ),
    (
        "p_consultas_ia_select",
        "consultas_ia",
        (
            "app_rol() IN ('sistema', 'admin')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'admin']",
            None,
        ),
    ),
    (
        "p_consultas_ia_update",
        "consultas_ia",
        (
            "app_rol() IN ('sistema')",
            "app_rol() IN ('sistema')",
        ),
        (
            "app_roles() && ARRAY['sistema']",
            "app_roles() && ARRAY['sistema']",
        ),
    ),
    (
        "p_consumo_mapas_delete",
        "consumo_mapas",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_consumo_mapas_insert",
        "consumo_mapas",
        (
            None,
            "app_rol() IN ('sistema')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema']",
        ),
    ),
    (
        "p_consumo_mapas_select",
        "consumo_mapas",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_consumo_mapas_update",
        "consumo_mapas",
        (
            "app_rol() IN ('sistema')",
            "app_rol() IN ('sistema')",
        ),
        (
            "app_roles() && ARRAY['sistema']",
            "app_roles() && ARRAY['sistema']",
        ),
    ),
    (
        "p_contactos_familia_delete",
        "contactos_familia",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_contactos_familia_insert",
        "contactos_familia",
        (
            None,
            "app_rol() IN ('sistema', 'atencion_cliente')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'atencion_cliente']",
        ),
    ),
    (
        "p_contactos_familia_select",
        "contactos_familia",
        (
            "app_rol() IN ('sistema', 'admin', 'administracion', 'atencion_cliente', 'auxiliar', 'comercial', 'medico') OR (app_rol() = 'familia' AND (familia_id = app_familia()))",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'admin', 'administracion', 'atencion_cliente', 'auxiliar', 'comercial', 'medico'] OR ('familia' = ANY (app_roles()) AND (familia_id = app_familia()))",
            None,
        ),
    ),
    (
        "p_contactos_familia_update",
        "contactos_familia",
        (
            "app_rol() IN ('sistema', 'atencion_cliente')",
            "app_rol() IN ('sistema', 'atencion_cliente')",
        ),
        (
            "app_roles() && ARRAY['sistema', 'atencion_cliente']",
            "app_roles() && ARRAY['sistema', 'atencion_cliente']",
        ),
    ),
    (
        "p_contratos_delete",
        "contratos",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_contratos_insert",
        "contratos",
        (
            None,
            "app_rol() IN ('sistema', 'comercial')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'comercial']",
        ),
    ),
    (
        "p_contratos_select",
        "contratos",
        (
            "app_rol() IN ('sistema', 'admin', 'administracion', 'atencion_cliente', 'auxiliar', 'comercial', 'gerencia', 'medico') OR (app_rol() = 'familia' AND (familia_id = app_familia()))",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'admin', 'administracion', 'atencion_cliente', 'auxiliar', 'comercial', 'gerencia', 'medico'] OR ('familia' = ANY (app_roles()) AND (familia_id = app_familia()))",
            None,
        ),
    ),
    (
        "p_contratos_update",
        "contratos",
        (
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'comercial')",
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'comercial')",
        ),
        (
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente', 'comercial']",
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente', 'comercial']",
        ),
    ),
    (
        "p_convenios_aliadas_delete",
        "convenios_aliadas",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_convenios_aliadas_insert",
        "convenios_aliadas",
        (
            None,
            "app_rol() IN ('sistema', 'administracion')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'administracion']",
        ),
    ),
    (
        "p_convenios_aliadas_select",
        "convenios_aliadas",
        (
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente']",
            None,
        ),
    ),
    (
        "p_convenios_aliadas_update",
        "convenios_aliadas",
        (
            "app_rol() IN ('sistema')",
            "app_rol() IN ('sistema')",
        ),
        (
            "app_roles() && ARRAY['sistema']",
            "app_roles() && ARRAY['sistema']",
        ),
    ),
    (
        "p_conversaciones_comerciales_delete",
        "conversaciones_comerciales",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_conversaciones_comerciales_insert",
        "conversaciones_comerciales",
        (
            None,
            "app_rol() IN ('sistema')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema']",
        ),
    ),
    (
        "p_conversaciones_comerciales_select",
        "conversaciones_comerciales",
        (
            "app_rol() IN ('sistema', 'comercial')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'comercial']",
            None,
        ),
    ),
    (
        "p_conversaciones_comerciales_update",
        "conversaciones_comerciales",
        (
            "app_rol() IN ('sistema', 'comercial')",
            "app_rol() IN ('sistema', 'comercial')",
        ),
        (
            "app_roles() && ARRAY['sistema', 'comercial']",
            "app_roles() && ARRAY['sistema', 'comercial']",
        ),
    ),
    (
        "p_conversaciones_whatsapp_delete",
        "conversaciones_whatsapp",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_conversaciones_whatsapp_insert",
        "conversaciones_whatsapp",
        (
            None,
            "app_rol() IN ('sistema')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema']",
        ),
    ),
    (
        "p_conversaciones_whatsapp_select",
        "conversaciones_whatsapp",
        (
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'comercial', 'medico')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente', 'comercial', 'medico']",
            None,
        ),
    ),
    (
        "p_conversaciones_whatsapp_update",
        "conversaciones_whatsapp",
        (
            "app_rol() IN ('sistema')",
            "app_rol() IN ('sistema')",
        ),
        (
            "app_roles() && ARRAY['sistema']",
            "app_roles() && ARRAY['sistema']",
        ),
    ),
    (
        "p_cuotas_delete",
        "cuotas",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_cuotas_insert",
        "cuotas",
        (
            None,
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'comercial')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente', 'comercial']",
        ),
    ),
    (
        "p_cuotas_select",
        "cuotas",
        (
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'comercial', 'gerencia') OR (app_rol() = 'familia' AND (contrato_id IN (SELECT id FROM contratos WHERE familia_id = app_familia())))",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente', 'comercial', 'gerencia'] OR ('familia' = ANY (app_roles()) AND (contrato_id IN (SELECT id FROM contratos WHERE familia_id = app_familia())))",
            None,
        ),
    ),
    (
        "p_cuotas_update",
        "cuotas",
        (
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'comercial')",
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'comercial')",
        ),
        (
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente', 'comercial']",
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente', 'comercial']",
        ),
    ),
    (
        "p_datos_timu_delete",
        "datos_timu",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_datos_timu_insert",
        "datos_timu",
        (
            None,
            "app_rol() IN ('sistema')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema']",
        ),
    ),
    (
        "p_datos_timu_select",
        "datos_timu",
        (
            "app_rol() IN ('sistema', 'admin', 'administracion', 'aliada', 'atencion_cliente', 'auxiliar', 'comercial', 'familia', 'gerencia', 'medico', 'publico')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'admin', 'administracion', 'aliada', 'atencion_cliente', 'auxiliar', 'comercial', 'familia', 'gerencia', 'medico', 'publico']",
            None,
        ),
    ),
    (
        "p_datos_timu_update",
        "datos_timu",
        (
            "app_rol() IN ('sistema', 'admin')",
            "app_rol() IN ('sistema', 'admin')",
        ),
        (
            "app_roles() && ARRAY['sistema', 'admin']",
            "app_roles() && ARRAY['sistema', 'admin']",
        ),
    ),
    (
        "p_destinatarios_campana_delete",
        "destinatarios_campana",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_destinatarios_campana_insert",
        "destinatarios_campana",
        (
            None,
            "app_rol() IN ('sistema')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema']",
        ),
    ),
    (
        "p_destinatarios_campana_select",
        "destinatarios_campana",
        (
            "app_rol() IN ('sistema', 'comercial')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'comercial']",
            None,
        ),
    ),
    (
        "p_destinatarios_campana_update",
        "destinatarios_campana",
        (
            "app_rol() IN ('sistema', 'comercial')",
            "app_rol() IN ('sistema', 'comercial')",
        ),
        (
            "app_roles() && ARRAY['sistema', 'comercial']",
            "app_roles() && ARRAY['sistema', 'comercial']",
        ),
    ),
    (
        "p_distancias_cache_delete",
        "distancias_cache",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_distancias_cache_insert",
        "distancias_cache",
        (
            None,
            "app_rol() IN ('sistema')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema']",
        ),
    ),
    (
        "p_distancias_cache_select",
        "distancias_cache",
        (
            "app_rol() IN ('sistema', 'administracion', 'auxiliar', 'medico')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'administracion', 'auxiliar', 'medico']",
            None,
        ),
    ),
    (
        "p_distancias_cache_update",
        "distancias_cache",
        (
            "app_rol() IN ('sistema')",
            "app_rol() IN ('sistema')",
        ),
        (
            "app_roles() && ARRAY['sistema']",
            "app_roles() && ARRAY['sistema']",
        ),
    ),
    (
        "p_documentos_familia_delete",
        "documentos_familia",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_documentos_familia_insert",
        "documentos_familia",
        (
            None,
            "app_rol() IN ('sistema', 'atencion_cliente')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'atencion_cliente']",
        ),
    ),
    (
        "p_documentos_familia_select",
        "documentos_familia",
        (
            "app_rol() IN ('sistema', 'atencion_cliente') OR (app_rol() = 'familia' AND (familia_id = app_familia() AND visible_familia AND activo))",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'atencion_cliente'] OR ('familia' = ANY (app_roles()) AND (familia_id = app_familia() AND visible_familia AND activo))",
            None,
        ),
    ),
    (
        "p_documentos_familia_update",
        "documentos_familia",
        (
            "app_rol() IN ('sistema', 'atencion_cliente')",
            "app_rol() IN ('sistema', 'atencion_cliente')",
        ),
        (
            "app_roles() && ARRAY['sistema', 'atencion_cliente']",
            "app_roles() && ARRAY['sistema', 'atencion_cliente']",
        ),
    ),
    (
        "p_ejecuciones_campana_delete",
        "ejecuciones_campana",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_ejecuciones_campana_insert",
        "ejecuciones_campana",
        (
            None,
            "app_rol() IN ('sistema')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema']",
        ),
    ),
    (
        "p_ejecuciones_campana_select",
        "ejecuciones_campana",
        (
            "app_rol() IN ('sistema', 'comercial')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'comercial']",
            None,
        ),
    ),
    (
        "p_ejecuciones_campana_update",
        "ejecuciones_campana",
        (
            "app_rol() IN ('sistema', 'comercial')",
            "app_rol() IN ('sistema', 'comercial')",
        ),
        (
            "app_roles() && ARRAY['sistema', 'comercial']",
            "app_roles() && ARRAY['sistema', 'comercial']",
        ),
    ),
    (
        "p_encuestas_delete",
        "encuestas",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_encuestas_insert",
        "encuestas",
        (
            None,
            "app_rol() IN ('sistema')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema']",
        ),
    ),
    (
        "p_encuestas_select",
        "encuestas",
        (
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'gerencia') OR (app_rol() = 'publico' AND (token = app_llave('encuesta')))",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente', 'gerencia'] OR ('publico' = ANY (app_roles()) AND (token = app_llave('encuesta')))",
            None,
        ),
    ),
    (
        "p_encuestas_update",
        "encuestas",
        (
            "app_rol() IN ('sistema') OR (app_rol() = 'publico' AND (token = app_llave('encuesta')))",
            "app_rol() IN ('sistema') OR (app_rol() = 'publico' AND (token = app_llave('encuesta')))",
        ),
        (
            "app_roles() && ARRAY['sistema'] OR ('publico' = ANY (app_roles()) AND (token = app_llave('encuesta')))",
            "app_roles() && ARRAY['sistema'] OR ('publico' = ANY (app_roles()) AND (token = app_llave('encuesta')))",
        ),
    ),
    (
        "p_especies_delete",
        "especies",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_especies_insert",
        "especies",
        (
            None,
            "app_rol() IN ('sistema', 'admin')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'admin']",
        ),
    ),
    (
        "p_especies_select",
        "especies",
        (
            "app_rol() IN ('sistema', 'admin', 'administracion', 'aliada', 'atencion_cliente', 'auxiliar', 'comercial', 'familia', 'gerencia', 'medico', 'publico')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'admin', 'administracion', 'aliada', 'atencion_cliente', 'auxiliar', 'comercial', 'familia', 'gerencia', 'medico', 'publico']",
            None,
        ),
    ),
    (
        "p_especies_update",
        "especies",
        (
            "app_rol() IN ('sistema', 'admin')",
            "app_rol() IN ('sistema', 'admin')",
        ),
        (
            "app_roles() && ARRAY['sistema', 'admin']",
            "app_roles() && ARRAY['sistema', 'admin']",
        ),
    ),
    (
        "p_esquemas_preventivos_delete",
        "esquemas_preventivos",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_esquemas_preventivos_insert",
        "esquemas_preventivos",
        (
            None,
            "app_rol() IN ('sistema', 'admin')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'admin']",
        ),
    ),
    (
        "p_esquemas_preventivos_select",
        "esquemas_preventivos",
        (
            "app_rol() IN ('sistema', 'admin', 'administracion', 'atencion_cliente', 'auxiliar', 'comercial', 'familia', 'gerencia', 'medico')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'admin', 'administracion', 'atencion_cliente', 'auxiliar', 'comercial', 'familia', 'gerencia', 'medico']",
            None,
        ),
    ),
    (
        "p_esquemas_preventivos_update",
        "esquemas_preventivos",
        (
            "app_rol() IN ('sistema', 'admin')",
            "app_rol() IN ('sistema', 'admin')",
        ),
        (
            "app_roles() && ARRAY['sistema', 'admin']",
            "app_roles() && ARRAY['sistema', 'admin']",
        ),
    ),
    (
        "p_eventos_pasarela_delete",
        "eventos_pasarela",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_eventos_pasarela_insert",
        "eventos_pasarela",
        (
            None,
            "app_rol() IN ('sistema', 'administracion')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'administracion']",
        ),
    ),
    (
        "p_eventos_pasarela_select",
        "eventos_pasarela",
        (
            "app_rol() IN ('sistema', 'administracion')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'administracion']",
            None,
        ),
    ),
    (
        "p_eventos_pasarela_update",
        "eventos_pasarela",
        (
            "app_rol() IN ('sistema', 'administracion')",
            "app_rol() IN ('sistema', 'administracion')",
        ),
        (
            "app_roles() && ARRAY['sistema', 'administracion']",
            "app_roles() && ARRAY['sistema', 'administracion']",
        ),
    ),
    (
        "p_eventos_preventivos_delete",
        "eventos_preventivos",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_eventos_preventivos_insert",
        "eventos_preventivos",
        (
            None,
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'auxiliar', 'comercial', 'medico')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente', 'auxiliar', 'comercial', 'medico']",
        ),
    ),
    (
        "p_eventos_preventivos_select",
        "eventos_preventivos",
        (
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'auxiliar', 'comercial', 'medico') OR (app_rol() = 'familia' AND (mascota_id IN (SELECT id FROM mascotas WHERE familia_id = app_familia())))",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente', 'auxiliar', 'comercial', 'medico'] OR ('familia' = ANY (app_roles()) AND (mascota_id IN (SELECT id FROM mascotas WHERE familia_id = app_familia())))",
            None,
        ),
    ),
    (
        "p_eventos_preventivos_update",
        "eventos_preventivos",
        (
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'auxiliar', 'medico') OR (app_rol() = 'familia' AND (mascota_id IN (SELECT id FROM mascotas WHERE familia_id = app_familia())))",
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'auxiliar', 'medico') OR (app_rol() = 'familia' AND (mascota_id IN (SELECT id FROM mascotas WHERE familia_id = app_familia())))",
        ),
        (
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente', 'auxiliar', 'medico'] OR ('familia' = ANY (app_roles()) AND (mascota_id IN (SELECT id FROM mascotas WHERE familia_id = app_familia())))",
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente', 'auxiliar', 'medico'] OR ('familia' = ANY (app_roles()) AND (mascota_id IN (SELECT id FROM mascotas WHERE familia_id = app_familia())))",
        ),
    ),
    (
        "p_eventos_salientes_delete",
        "eventos_salientes",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_eventos_salientes_insert",
        "eventos_salientes",
        (
            None,
            "app_rol() IN ('sistema', 'admin', 'administracion', 'aliada', 'atencion_cliente', 'auxiliar', 'comercial', 'familia', 'medico', 'publico')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'admin', 'administracion', 'aliada', 'atencion_cliente', 'auxiliar', 'comercial', 'familia', 'medico', 'publico']",
        ),
    ),
    (
        "p_eventos_salientes_select",
        "eventos_salientes",
        (
            "app_rol() IN ('sistema', 'admin', 'administracion', 'aliada', 'atencion_cliente', 'auxiliar', 'comercial', 'familia', 'medico', 'publico')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'admin', 'administracion', 'aliada', 'atencion_cliente', 'auxiliar', 'comercial', 'familia', 'medico', 'publico']",
            None,
        ),
    ),
    (
        "p_eventos_salientes_update",
        "eventos_salientes",
        (
            "app_rol() IN ('sistema')",
            "app_rol() IN ('sistema')",
        ),
        (
            "app_roles() && ARRAY['sistema']",
            "app_roles() && ARRAY['sistema']",
        ),
    ),
    (
        "p_familias_delete",
        "familias",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_familias_insert",
        "familias",
        (
            None,
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'auxiliar', 'comercial', 'medico')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente', 'auxiliar', 'comercial', 'medico']",
        ),
    ),
    (
        "p_familias_select",
        "familias",
        (
            "app_rol() IN ('sistema', 'admin', 'administracion', 'atencion_cliente', 'auxiliar', 'comercial', 'gerencia', 'medico') OR (app_rol() = 'aliada' AND (id IN (SELECT familia_id FROM remisiones_aliadas WHERE clinica_id = app_clinica()))) OR (app_rol() = 'familia' AND (id = app_familia() OR usuario_portal_id = app_usuario()))",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'admin', 'administracion', 'atencion_cliente', 'auxiliar', 'comercial', 'gerencia', 'medico'] OR ('aliada' = ANY (app_roles()) AND (id IN (SELECT familia_id FROM remisiones_aliadas WHERE clinica_id = app_clinica()))) OR ('familia' = ANY (app_roles()) AND (id = app_familia() OR usuario_portal_id = app_usuario()))",
            None,
        ),
    ),
    (
        "p_familias_update",
        "familias",
        (
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'auxiliar', 'comercial', 'medico') OR (app_rol() = 'familia' AND (id = app_familia() OR usuario_portal_id = app_usuario()))",
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'auxiliar', 'comercial', 'medico') OR (app_rol() = 'familia' AND (id = app_familia() OR usuario_portal_id = app_usuario()))",
        ),
        (
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente', 'auxiliar', 'comercial', 'medico'] OR ('familia' = ANY (app_roles()) AND (id = app_familia() OR usuario_portal_id = app_usuario()))",
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente', 'auxiliar', 'comercial', 'medico'] OR ('familia' = ANY (app_roles()) AND (id = app_familia() OR usuario_portal_id = app_usuario()))",
        ),
    ),
    (
        "p_formulas_delete",
        "formulas",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_formulas_insert",
        "formulas",
        (
            None,
            "app_rol() IN ('sistema', 'medico')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'medico']",
        ),
    ),
    (
        "p_formulas_select",
        "formulas",
        (
            "app_rol() IN ('sistema', 'atencion_cliente', 'medico')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'atencion_cliente', 'medico']",
            None,
        ),
    ),
    (
        "p_formulas_update",
        "formulas",
        (
            "app_rol() IN ('sistema')",
            "app_rol() IN ('sistema')",
        ),
        (
            "app_roles() && ARRAY['sistema']",
            "app_roles() && ARRAY['sistema']",
        ),
    ),
    (
        "p_franjas_agenda_delete",
        "franjas_agenda",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_franjas_agenda_insert",
        "franjas_agenda",
        (
            None,
            "app_rol() IN ('sistema', 'administracion')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'administracion']",
        ),
    ),
    (
        "p_franjas_agenda_select",
        "franjas_agenda",
        (
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'familia')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente', 'familia']",
            None,
        ),
    ),
    (
        "p_franjas_agenda_update",
        "franjas_agenda",
        (
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'familia')",
            "app_rol() IN ('sistema', 'administracion')",
        ),
        (
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente', 'familia']",
            "app_roles() && ARRAY['sistema', 'administracion']",
        ),
    ),
    (
        "p_historias_clinicas_delete",
        "historias_clinicas",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_historias_clinicas_insert",
        "historias_clinicas",
        (
            None,
            "app_rol() IN ('sistema', 'medico')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'medico']",
        ),
    ),
    (
        "p_historias_clinicas_select",
        "historias_clinicas",
        (
            "app_rol() IN ('sistema', 'atencion_cliente', 'medico') OR (app_rol() = 'familia' AND (familia_id = app_familia() AND estado <> 'borrador'))",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'atencion_cliente', 'medico'] OR ('familia' = ANY (app_roles()) AND (familia_id = app_familia() AND estado <> 'borrador'))",
            None,
        ),
    ),
    (
        "p_historias_clinicas_update",
        "historias_clinicas",
        (
            "app_rol() IN ('sistema', 'medico')",
            "app_rol() IN ('sistema', 'medico')",
        ),
        (
            "app_roles() && ARRAY['sistema', 'medico']",
            "app_roles() && ARRAY['sistema', 'medico']",
        ),
    ),
    (
        "p_intentos_cobro_delete",
        "intentos_cobro",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_intentos_cobro_insert",
        "intentos_cobro",
        (
            None,
            "app_rol() IN ('sistema')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema']",
        ),
    ),
    (
        "p_intentos_cobro_select",
        "intentos_cobro",
        (
            "app_rol() IN ('sistema', 'administracion')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'administracion']",
            None,
        ),
    ),
    (
        "p_intentos_cobro_update",
        "intentos_cobro",
        (
            "app_rol() IN ('sistema')",
            "app_rol() IN ('sistema')",
        ),
        (
            "app_roles() && ARRAY['sistema']",
            "app_roles() && ARRAY['sistema']",
        ),
    ),
    (
        "p_interesados_delete",
        "interesados",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_interesados_insert",
        "interesados",
        (
            None,
            "app_rol() IN ('sistema', 'comercial') OR (app_rol() = 'publico' AND (telefono = app_llave('contacto_telefono') OR email = app_llave('contacto_email')))",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'comercial'] OR ('publico' = ANY (app_roles()) AND (telefono = app_llave('contacto_telefono') OR email = app_llave('contacto_email')))",
        ),
    ),
    (
        "p_interesados_select",
        "interesados",
        (
            "app_rol() IN ('sistema', 'comercial') OR (app_rol() = 'publico' AND (telefono = app_llave('contacto_telefono') OR email = app_llave('contacto_email')))",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'comercial'] OR ('publico' = ANY (app_roles()) AND (telefono = app_llave('contacto_telefono') OR email = app_llave('contacto_email')))",
            None,
        ),
    ),
    (
        "p_interesados_update",
        "interesados",
        (
            "app_rol() IN ('sistema', 'comercial') OR (app_rol() = 'publico' AND (telefono = app_llave('contacto_telefono') OR email = app_llave('contacto_email')))",
            "app_rol() IN ('sistema', 'comercial') OR (app_rol() = 'publico' AND (telefono = app_llave('contacto_telefono') OR email = app_llave('contacto_email')))",
        ),
        (
            "app_roles() && ARRAY['sistema', 'comercial'] OR ('publico' = ANY (app_roles()) AND (telefono = app_llave('contacto_telefono') OR email = app_llave('contacto_email')))",
            "app_roles() && ARRAY['sistema', 'comercial'] OR ('publico' = ANY (app_roles()) AND (telefono = app_llave('contacto_telefono') OR email = app_llave('contacto_email')))",
        ),
    ),
    (
        "p_mascotas_delete",
        "mascotas",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_mascotas_insert",
        "mascotas",
        (
            None,
            "app_rol() IN ('sistema', 'atencion_cliente', 'comercial')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'atencion_cliente', 'comercial']",
        ),
    ),
    (
        "p_mascotas_select",
        "mascotas",
        (
            "app_rol() IN ('sistema', 'admin', 'administracion', 'atencion_cliente', 'auxiliar', 'comercial', 'medico') OR (app_rol() = 'aliada' AND (familia_id IN (SELECT familia_id FROM remisiones_aliadas WHERE clinica_id = app_clinica()))) OR (app_rol() = 'familia' AND (familia_id = app_familia())) OR (app_rol() = 'publico' AND (id IN (SELECT mascota_id FROM servicios WHERE id IN (SELECT servicio_id FROM encuestas WHERE token = app_llave('encuesta')))))",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'admin', 'administracion', 'atencion_cliente', 'auxiliar', 'comercial', 'medico'] OR ('aliada' = ANY (app_roles()) AND (familia_id IN (SELECT familia_id FROM remisiones_aliadas WHERE clinica_id = app_clinica()))) OR ('familia' = ANY (app_roles()) AND (familia_id = app_familia())) OR ('publico' = ANY (app_roles()) AND (id IN (SELECT mascota_id FROM servicios WHERE id IN (SELECT servicio_id FROM encuestas WHERE token = app_llave('encuesta')))))",
            None,
        ),
    ),
    (
        "p_mascotas_update",
        "mascotas",
        (
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'auxiliar', 'medico') OR (app_rol() = 'familia' AND (familia_id = app_familia()))",
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'auxiliar', 'medico') OR (app_rol() = 'familia' AND (familia_id = app_familia()))",
        ),
        (
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente', 'auxiliar', 'medico'] OR ('familia' = ANY (app_roles()) AND (familia_id = app_familia()))",
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente', 'auxiliar', 'medico'] OR ('familia' = ANY (app_roles()) AND (familia_id = app_familia()))",
        ),
    ),
    (
        "p_medios_pago_recurrente_delete",
        "medios_pago_recurrente",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_medios_pago_recurrente_insert",
        "medios_pago_recurrente",
        (
            None,
            "app_rol() IN ('sistema', 'administracion')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'administracion']",
        ),
    ),
    (
        "p_medios_pago_recurrente_select",
        "medios_pago_recurrente",
        (
            "app_rol() IN ('sistema', 'administracion')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'administracion']",
            None,
        ),
    ),
    (
        "p_medios_pago_recurrente_update",
        "medios_pago_recurrente",
        (
            "app_rol() IN ('sistema', 'administracion')",
            "app_rol() IN ('sistema', 'administracion')",
        ),
        (
            "app_roles() && ARRAY['sistema', 'administracion']",
            "app_roles() && ARRAY['sistema', 'administracion']",
        ),
    ),
    (
        "p_mensajes_delete",
        "mensajes",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_mensajes_insert",
        "mensajes",
        (
            None,
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'auxiliar', 'comercial', 'medico') OR (app_rol() = 'aliada' AND (familia_id IN (SELECT familia_id FROM remisiones_aliadas WHERE clinica_id = app_clinica()))) OR (app_rol() = 'familia' AND (familia_id = app_familia())) OR (app_rol() = 'publico' AND (destino IN (SELECT email FROM usuarios WHERE id = app_llave('usuario')::uuid UNION SELECT telefono FROM usuarios WHERE id = app_llave('usuario')::uuid)))",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente', 'auxiliar', 'comercial', 'medico'] OR ('aliada' = ANY (app_roles()) AND (familia_id IN (SELECT familia_id FROM remisiones_aliadas WHERE clinica_id = app_clinica()))) OR ('familia' = ANY (app_roles()) AND (familia_id = app_familia())) OR ('publico' = ANY (app_roles()) AND (destino IN (SELECT email FROM usuarios WHERE id = app_llave('usuario')::uuid UNION SELECT telefono FROM usuarios WHERE id = app_llave('usuario')::uuid)))",
        ),
    ),
    (
        "p_mensajes_select",
        "mensajes",
        (
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'auxiliar', 'comercial', 'medico') OR (app_rol() = 'aliada' AND (familia_id IN (SELECT familia_id FROM remisiones_aliadas WHERE clinica_id = app_clinica()))) OR (app_rol() = 'familia' AND (familia_id = app_familia())) OR (app_rol() = 'publico' AND (destino IN (SELECT email FROM usuarios WHERE id = app_llave('usuario')::uuid UNION SELECT telefono FROM usuarios WHERE id = app_llave('usuario')::uuid)))",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente', 'auxiliar', 'comercial', 'medico'] OR ('aliada' = ANY (app_roles()) AND (familia_id IN (SELECT familia_id FROM remisiones_aliadas WHERE clinica_id = app_clinica()))) OR ('familia' = ANY (app_roles()) AND (familia_id = app_familia())) OR ('publico' = ANY (app_roles()) AND (destino IN (SELECT email FROM usuarios WHERE id = app_llave('usuario')::uuid UNION SELECT telefono FROM usuarios WHERE id = app_llave('usuario')::uuid)))",
            None,
        ),
    ),
    (
        "p_mensajes_update",
        "mensajes",
        (
            "app_rol() IN ('sistema')",
            "app_rol() IN ('sistema')",
        ),
        (
            "app_roles() && ARRAY['sistema']",
            "app_roles() && ARRAY['sistema']",
        ),
    ),
    (
        "p_pagos_delete",
        "pagos",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_pagos_insert",
        "pagos",
        (
            None,
            "app_rol() IN ('sistema', 'administracion', 'comercial') OR (app_rol() = 'familia' AND (familia_id = app_familia())) OR (app_rol() = 'publico' AND (referencia_externa = app_llave('referencia_pago')))",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'administracion', 'comercial'] OR ('familia' = ANY (app_roles()) AND (familia_id = app_familia())) OR ('publico' = ANY (app_roles()) AND (referencia_externa = app_llave('referencia_pago')))",
        ),
    ),
    (
        "p_pagos_select",
        "pagos",
        (
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'comercial', 'gerencia') OR (app_rol() = 'familia' AND (familia_id = app_familia())) OR (app_rol() = 'publico' AND (referencia_externa = app_llave('referencia_pago')))",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente', 'comercial', 'gerencia'] OR ('familia' = ANY (app_roles()) AND (familia_id = app_familia())) OR ('publico' = ANY (app_roles()) AND (referencia_externa = app_llave('referencia_pago')))",
            None,
        ),
    ),
    (
        "p_pagos_update",
        "pagos",
        (
            "app_rol() IN ('sistema', 'administracion', 'comercial') OR (app_rol() = 'publico' AND (referencia_externa = app_llave('referencia_pago')))",
            "app_rol() IN ('sistema', 'administracion', 'comercial') OR (app_rol() = 'publico' AND (referencia_externa = app_llave('referencia_pago')))",
        ),
        (
            "app_roles() && ARRAY['sistema', 'administracion', 'comercial'] OR ('publico' = ANY (app_roles()) AND (referencia_externa = app_llave('referencia_pago')))",
            "app_roles() && ARRAY['sistema', 'administracion', 'comercial'] OR ('publico' = ANY (app_roles()) AND (referencia_externa = app_llave('referencia_pago')))",
        ),
    ),
    (
        "p_paradas_ruta_delete",
        "paradas_ruta",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_paradas_ruta_insert",
        "paradas_ruta",
        (
            None,
            "app_rol() IN ('sistema', 'administracion')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'administracion']",
        ),
    ),
    (
        "p_paradas_ruta_select",
        "paradas_ruta",
        (
            "app_rol() IN ('sistema', 'administracion', 'auxiliar', 'gerencia', 'medico')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'administracion', 'auxiliar', 'gerencia', 'medico']",
            None,
        ),
    ),
    (
        "p_paradas_ruta_update",
        "paradas_ruta",
        (
            "app_rol() IN ('sistema', 'administracion', 'auxiliar', 'medico')",
            "app_rol() IN ('sistema', 'administracion', 'auxiliar', 'medico')",
        ),
        (
            "app_roles() && ARRAY['sistema', 'administracion', 'auxiliar', 'medico']",
            "app_roles() && ARRAY['sistema', 'administracion', 'auxiliar', 'medico']",
        ),
    ),
    (
        "p_peludos_solicitud_delete",
        "peludos_solicitud",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_peludos_solicitud_insert",
        "peludos_solicitud",
        (
            None,
            "app_rol() IN ('sistema', 'comercial') OR (app_rol() = 'publico' AND (solicitud_id = app_llave('registro')::uuid))",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'comercial'] OR ('publico' = ANY (app_roles()) AND (solicitud_id = app_llave('registro')::uuid))",
        ),
    ),
    (
        "p_peludos_solicitud_select",
        "peludos_solicitud",
        (
            "app_rol() IN ('sistema', 'comercial') OR (app_rol() = 'publico' AND (solicitud_id = app_llave('registro')::uuid))",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'comercial'] OR ('publico' = ANY (app_roles()) AND (solicitud_id = app_llave('registro')::uuid))",
            None,
        ),
    ),
    (
        "p_peludos_solicitud_update",
        "peludos_solicitud",
        (
            "app_rol() IN ('sistema', 'comercial') OR (app_rol() = 'publico' AND (solicitud_id = app_llave('registro')::uuid))",
            "app_rol() IN ('sistema', 'comercial') OR (app_rol() = 'publico' AND (solicitud_id = app_llave('registro')::uuid))",
        ),
        (
            "app_roles() && ARRAY['sistema', 'comercial'] OR ('publico' = ANY (app_roles()) AND (solicitud_id = app_llave('registro')::uuid))",
            "app_roles() && ARRAY['sistema', 'comercial'] OR ('publico' = ANY (app_roles()) AND (solicitud_id = app_llave('registro')::uuid))",
        ),
    ),
    (
        "p_pendientes_delete",
        "pendientes",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_pendientes_insert",
        "pendientes",
        (
            None,
            "app_rol() IN ('sistema', 'medico')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'medico']",
        ),
    ),
    (
        "p_pendientes_select",
        "pendientes",
        (
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'auxiliar', 'medico')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente', 'auxiliar', 'medico']",
            None,
        ),
    ),
    (
        "p_pendientes_update",
        "pendientes",
        (
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente')",
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente')",
        ),
        (
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente']",
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente']",
        ),
    ),
    (
        "p_periodos_sin_cobertura_delete",
        "periodos_sin_cobertura",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_periodos_sin_cobertura_insert",
        "periodos_sin_cobertura",
        (
            None,
            "app_rol() IN ('sistema', 'administracion', 'comercial')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'administracion', 'comercial']",
        ),
    ),
    (
        "p_periodos_sin_cobertura_select",
        "periodos_sin_cobertura",
        (
            "app_rol() IN ('sistema', 'admin', 'administracion', 'atencion_cliente', 'comercial', 'gerencia', 'medico') OR (app_rol() = 'aliada' AND (familia_id IN (SELECT familia_id FROM remisiones_aliadas WHERE clinica_id = app_clinica()))) OR (app_rol() = 'familia' AND (familia_id = app_familia()))",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'admin', 'administracion', 'atencion_cliente', 'comercial', 'gerencia', 'medico'] OR ('aliada' = ANY (app_roles()) AND (familia_id IN (SELECT familia_id FROM remisiones_aliadas WHERE clinica_id = app_clinica()))) OR ('familia' = ANY (app_roles()) AND (familia_id = app_familia()))",
            None,
        ),
    ),
    (
        "p_periodos_sin_cobertura_update",
        "periodos_sin_cobertura",
        (
            "app_rol() IN ('sistema', 'administracion', 'comercial')",
            "app_rol() IN ('sistema', 'administracion', 'comercial')",
        ),
        (
            "app_roles() && ARRAY['sistema', 'administracion', 'comercial']",
            "app_roles() && ARRAY['sistema', 'administracion', 'comercial']",
        ),
    ),
    (
        "p_planes_delete",
        "planes",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_planes_insert",
        "planes",
        (
            None,
            "app_rol() IN ('sistema', 'admin')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'admin']",
        ),
    ),
    (
        "p_planes_select",
        "planes",
        (
            "app_rol() IN ('sistema', 'admin', 'administracion', 'atencion_cliente', 'auxiliar', 'comercial', 'familia', 'gerencia', 'medico', 'publico')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'admin', 'administracion', 'atencion_cliente', 'auxiliar', 'comercial', 'familia', 'gerencia', 'medico', 'publico']",
            None,
        ),
    ),
    (
        "p_planes_update",
        "planes",
        (
            "app_rol() IN ('sistema', 'admin')",
            "app_rol() IN ('sistema', 'admin')",
        ),
        (
            "app_roles() && ARRAY['sistema', 'admin']",
            "app_roles() && ARRAY['sistema', 'admin']",
        ),
    ),
    (
        "p_planificaciones_ruta_delete",
        "planificaciones_ruta",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_planificaciones_ruta_insert",
        "planificaciones_ruta",
        (
            None,
            "app_rol() IN ('sistema', 'administracion')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'administracion']",
        ),
    ),
    (
        "p_planificaciones_ruta_select",
        "planificaciones_ruta",
        (
            "app_rol() IN ('sistema', 'administracion')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'administracion']",
            None,
        ),
    ),
    (
        "p_planificaciones_ruta_update",
        "planificaciones_ruta",
        (
            "app_rol() IN ('sistema')",
            "app_rol() IN ('sistema')",
        ),
        (
            "app_roles() && ARRAY['sistema']",
            "app_roles() && ARRAY['sistema']",
        ),
    ),
    (
        "p_plantillas_consulta_delete",
        "plantillas_consulta",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_plantillas_consulta_insert",
        "plantillas_consulta",
        (
            None,
            "app_rol() IN ('sistema', 'medico')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'medico']",
        ),
    ),
    (
        "p_plantillas_consulta_select",
        "plantillas_consulta",
        (
            "app_rol() IN ('sistema', 'medico')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'medico']",
            None,
        ),
    ),
    (
        "p_plantillas_consulta_update",
        "plantillas_consulta",
        (
            "app_rol() IN ('sistema', 'medico')",
            "app_rol() IN ('sistema', 'medico')",
        ),
        (
            "app_roles() && ARRAY['sistema', 'medico']",
            "app_roles() && ARRAY['sistema', 'medico']",
        ),
    ),
    (
        "p_plantillas_whatsapp_delete",
        "plantillas_whatsapp",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_plantillas_whatsapp_insert",
        "plantillas_whatsapp",
        (
            None,
            "app_rol() IN ('sistema', 'admin')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'admin']",
        ),
    ),
    (
        "p_plantillas_whatsapp_select",
        "plantillas_whatsapp",
        (
            "app_rol() IN ('sistema', 'admin', 'administracion', 'aliada', 'atencion_cliente', 'auxiliar', 'comercial', 'familia', 'medico', 'publico')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'admin', 'administracion', 'aliada', 'atencion_cliente', 'auxiliar', 'comercial', 'familia', 'medico', 'publico']",
            None,
        ),
    ),
    (
        "p_plantillas_whatsapp_update",
        "plantillas_whatsapp",
        (
            "app_rol() IN ('sistema', 'admin')",
            "app_rol() IN ('sistema', 'admin')",
        ),
        (
            "app_roles() && ARRAY['sistema', 'admin']",
            "app_roles() && ARRAY['sistema', 'admin']",
        ),
    ),
    (
        "p_prompts_ia_delete",
        "prompts_ia",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_prompts_ia_insert",
        "prompts_ia",
        (
            None,
            "app_rol() IN ('sistema', 'admin')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'admin']",
        ),
    ),
    (
        "p_prompts_ia_select",
        "prompts_ia",
        (
            "app_rol() IN ('sistema', 'admin')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'admin']",
            None,
        ),
    ),
    (
        "p_prompts_ia_update",
        "prompts_ia",
        (
            "app_rol() IN ('sistema', 'admin')",
            "app_rol() IN ('sistema', 'admin')",
        ),
        (
            "app_roles() && ARRAY['sistema', 'admin']",
            "app_roles() && ARRAY['sistema', 'admin']",
        ),
    ),
    (
        "p_reglas_delete",
        "reglas",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_reglas_insert",
        "reglas",
        (
            None,
            "app_rol() IN ('sistema', 'admin')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'admin']",
        ),
    ),
    (
        "p_reglas_select",
        "reglas",
        (
            "app_rol() IN ('sistema', 'admin', 'administracion', 'aliada', 'atencion_cliente', 'auxiliar', 'comercial', 'familia', 'medico')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'admin', 'administracion', 'aliada', 'atencion_cliente', 'auxiliar', 'comercial', 'familia', 'medico']",
            None,
        ),
    ),
    (
        "p_reglas_update",
        "reglas",
        (
            "app_rol() IN ('sistema', 'admin')",
            "app_rol() IN ('sistema', 'admin')",
        ),
        (
            "app_roles() && ARRAY['sistema', 'admin']",
            "app_roles() && ARRAY['sistema', 'admin']",
        ),
    ),
    (
        "p_remisiones_aliadas_delete",
        "remisiones_aliadas",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_remisiones_aliadas_insert",
        "remisiones_aliadas",
        (
            None,
            "app_rol() IN ('sistema', 'atencion_cliente')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'atencion_cliente']",
        ),
    ),
    (
        "p_remisiones_aliadas_select",
        "remisiones_aliadas",
        (
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'gerencia') OR (app_rol() = 'aliada' AND (clinica_id = app_clinica()))",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente', 'gerencia'] OR ('aliada' = ANY (app_roles()) AND (clinica_id = app_clinica()))",
            None,
        ),
    ),
    (
        "p_remisiones_aliadas_update",
        "remisiones_aliadas",
        (
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente') OR (app_rol() = 'aliada' AND (clinica_id = app_clinica()))",
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente') OR (app_rol() = 'aliada' AND (clinica_id = app_clinica()))",
        ),
        (
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente'] OR ('aliada' = ANY (app_roles()) AND (clinica_id = app_clinica()))",
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente'] OR ('aliada' = ANY (app_roles()) AND (clinica_id = app_clinica()))",
        ),
    ),
    (
        "p_reportes_programados_delete",
        "reportes_programados",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_reportes_programados_insert",
        "reportes_programados",
        (
            None,
            "app_rol() IN ('sistema', 'gerencia')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'gerencia']",
        ),
    ),
    (
        "p_reportes_programados_select",
        "reportes_programados",
        (
            "app_rol() IN ('sistema', 'gerencia')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'gerencia']",
            None,
        ),
    ),
    (
        "p_reportes_programados_update",
        "reportes_programados",
        (
            "app_rol() IN ('sistema', 'gerencia')",
            "app_rol() IN ('sistema', 'gerencia')",
        ),
        (
            "app_roles() && ARRAY['sistema', 'gerencia']",
            "app_roles() && ARRAY['sistema', 'gerencia']",
        ),
    ),
    (
        "p_respuestas_virtuales_delete",
        "respuestas_virtuales",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_respuestas_virtuales_insert",
        "respuestas_virtuales",
        (
            None,
            "app_rol() IN ('sistema', 'medico')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'medico']",
        ),
    ),
    (
        "p_respuestas_virtuales_select",
        "respuestas_virtuales",
        (
            "app_rol() IN ('sistema', 'medico')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'medico']",
            None,
        ),
    ),
    (
        "p_respuestas_virtuales_update",
        "respuestas_virtuales",
        (
            "app_rol() IN ('sistema', 'medico')",
            "app_rol() IN ('sistema', 'medico')",
        ),
        (
            "app_roles() && ARRAY['sistema', 'medico']",
            "app_roles() && ARRAY['sistema', 'medico']",
        ),
    ),
    (
        "p_rutas_delete",
        "rutas",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_rutas_insert",
        "rutas",
        (
            None,
            "app_rol() IN ('sistema')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema']",
        ),
    ),
    (
        "p_rutas_select",
        "rutas",
        (
            "app_rol() IN ('sistema', 'administracion', 'auxiliar', 'gerencia', 'medico')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'administracion', 'auxiliar', 'gerencia', 'medico']",
            None,
        ),
    ),
    (
        "p_rutas_update",
        "rutas",
        (
            "app_rol() IN ('sistema', 'administracion', 'auxiliar', 'medico')",
            "app_rol() IN ('sistema', 'administracion', 'auxiliar', 'medico')",
        ),
        (
            "app_roles() && ARRAY['sistema', 'administracion', 'auxiliar', 'medico']",
            "app_roles() && ARRAY['sistema', 'administracion', 'auxiliar', 'medico']",
        ),
    ),
    (
        "p_segmentos_delete",
        "segmentos",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_segmentos_insert",
        "segmentos",
        (
            None,
            "app_rol() IN ('sistema', 'comercial')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'comercial']",
        ),
    ),
    (
        "p_segmentos_select",
        "segmentos",
        (
            "app_rol() IN ('sistema', 'comercial')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'comercial']",
            None,
        ),
    ),
    (
        "p_segmentos_update",
        "segmentos",
        (
            "app_rol() IN ('sistema')",
            "app_rol() IN ('sistema')",
        ),
        (
            "app_roles() && ARRAY['sistema']",
            "app_roles() && ARRAY['sistema']",
        ),
    ),
    (
        "p_servicio_pasos_delete",
        "servicio_pasos",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_servicio_pasos_insert",
        "servicio_pasos",
        (
            None,
            "app_rol() IN ('sistema', 'auxiliar', 'medico')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'auxiliar', 'medico']",
        ),
    ),
    (
        "p_servicio_pasos_select",
        "servicio_pasos",
        (
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'auxiliar', 'medico') OR (app_rol() = 'aliada' AND (servicio_id IN (SELECT servicio_id FROM remisiones_aliadas WHERE clinica_id = app_clinica())))",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente', 'auxiliar', 'medico'] OR ('aliada' = ANY (app_roles()) AND (servicio_id IN (SELECT servicio_id FROM remisiones_aliadas WHERE clinica_id = app_clinica())))",
            None,
        ),
    ),
    (
        "p_servicio_pasos_update",
        "servicio_pasos",
        (
            "app_rol() IN ('sistema', 'auxiliar', 'medico')",
            "app_rol() IN ('sistema', 'auxiliar', 'medico')",
        ),
        (
            "app_roles() && ARRAY['sistema', 'auxiliar', 'medico']",
            "app_roles() && ARRAY['sistema', 'auxiliar', 'medico']",
        ),
    ),
    (
        "p_servicios_delete",
        "servicios",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_servicios_insert",
        "servicios",
        (
            None,
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente') OR (app_rol() = 'familia' AND (familia_id = app_familia()))",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente'] OR ('familia' = ANY (app_roles()) AND (familia_id = app_familia()))",
        ),
    ),
    (
        "p_servicios_select",
        "servicios",
        (
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'auxiliar', 'comercial', 'gerencia', 'medico') OR (app_rol() = 'aliada' AND (id IN (SELECT servicio_id FROM remisiones_aliadas WHERE clinica_id = app_clinica()))) OR (app_rol() = 'familia' AND (familia_id = app_familia())) OR (app_rol() = 'publico' AND (id IN (SELECT servicio_id FROM encuestas WHERE token = app_llave('encuesta'))))",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente', 'auxiliar', 'comercial', 'gerencia', 'medico'] OR ('aliada' = ANY (app_roles()) AND (id IN (SELECT servicio_id FROM remisiones_aliadas WHERE clinica_id = app_clinica()))) OR ('familia' = ANY (app_roles()) AND (familia_id = app_familia())) OR ('publico' = ANY (app_roles()) AND (id IN (SELECT servicio_id FROM encuestas WHERE token = app_llave('encuesta'))))",
            None,
        ),
    ),
    (
        "p_servicios_update",
        "servicios",
        (
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'auxiliar', 'medico') OR (app_rol() = 'aliada' AND (id IN (SELECT servicio_id FROM remisiones_aliadas WHERE clinica_id = app_clinica()))) OR (app_rol() = 'familia' AND (familia_id = app_familia()))",
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'auxiliar', 'medico') OR (app_rol() = 'aliada' AND (id IN (SELECT servicio_id FROM remisiones_aliadas WHERE clinica_id = app_clinica()))) OR (app_rol() = 'familia' AND (familia_id = app_familia()))",
        ),
        (
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente', 'auxiliar', 'medico'] OR ('aliada' = ANY (app_roles()) AND (id IN (SELECT servicio_id FROM remisiones_aliadas WHERE clinica_id = app_clinica()))) OR ('familia' = ANY (app_roles()) AND (familia_id = app_familia()))",
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente', 'auxiliar', 'medico'] OR ('aliada' = ANY (app_roles()) AND (id IN (SELECT servicio_id FROM remisiones_aliadas WHERE clinica_id = app_clinica()))) OR ('familia' = ANY (app_roles()) AND (familia_id = app_familia()))",
        ),
    ),
    (
        "p_sesiones_delete",
        "sesiones",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_sesiones_insert",
        "sesiones",
        (
            None,
            "app_rol() IN ('sistema') OR (app_rol() = 'publico' AND (usuario_id = app_llave('autenticado')::uuid))",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema'] OR ('publico' = ANY (app_roles()) AND (usuario_id = app_llave('autenticado')::uuid))",
        ),
    ),
    (
        "p_sesiones_select",
        "sesiones",
        (
            "app_rol() IN ('sistema', 'admin') OR (app_rol() = 'administracion' AND (usuario_id = app_usuario())) OR (app_rol() = 'aliada' AND (usuario_id = app_usuario())) OR (app_rol() = 'atencion_cliente' AND (usuario_id = app_usuario())) OR (app_rol() = 'auxiliar' AND (usuario_id = app_usuario())) OR (app_rol() = 'comercial' AND (usuario_id = app_usuario())) OR (app_rol() = 'familia' AND (usuario_id = app_usuario())) OR (app_rol() = 'gerencia' AND (usuario_id = app_usuario())) OR (app_rol() = 'medico' AND (usuario_id = app_usuario())) OR (app_rol() = 'publico' AND (id = app_llave('sesion')::uuid OR refresh_hash = app_llave('renovacion') OR refresh_hash_anterior = app_llave('renovacion') OR usuario_id = app_llave('autenticado')::uuid OR usuario_id = app_llave('revocar')::uuid))",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'admin'] OR ('administracion' = ANY (app_roles()) AND (usuario_id = app_usuario())) OR ('aliada' = ANY (app_roles()) AND (usuario_id = app_usuario())) OR ('atencion_cliente' = ANY (app_roles()) AND (usuario_id = app_usuario())) OR ('auxiliar' = ANY (app_roles()) AND (usuario_id = app_usuario())) OR ('comercial' = ANY (app_roles()) AND (usuario_id = app_usuario())) OR ('familia' = ANY (app_roles()) AND (usuario_id = app_usuario())) OR ('gerencia' = ANY (app_roles()) AND (usuario_id = app_usuario())) OR ('medico' = ANY (app_roles()) AND (usuario_id = app_usuario())) OR ('publico' = ANY (app_roles()) AND (id = app_llave('sesion')::uuid OR refresh_hash = app_llave('renovacion') OR refresh_hash_anterior = app_llave('renovacion') OR usuario_id = app_llave('autenticado')::uuid OR usuario_id = app_llave('revocar')::uuid))",
            None,
        ),
    ),
    (
        "p_sesiones_update",
        "sesiones",
        (
            "app_rol() IN ('sistema', 'admin') OR (app_rol() = 'administracion' AND (usuario_id = app_usuario())) OR (app_rol() = 'aliada' AND (usuario_id = app_usuario())) OR (app_rol() = 'atencion_cliente' AND (usuario_id = app_usuario())) OR (app_rol() = 'auxiliar' AND (usuario_id = app_usuario())) OR (app_rol() = 'comercial' AND (usuario_id = app_usuario())) OR (app_rol() = 'familia' AND (usuario_id = app_usuario())) OR (app_rol() = 'gerencia' AND (usuario_id = app_usuario())) OR (app_rol() = 'medico' AND (usuario_id = app_usuario())) OR (app_rol() = 'publico' AND (id = app_llave('sesion')::uuid OR refresh_hash = app_llave('renovacion') OR refresh_hash_anterior = app_llave('renovacion') OR usuario_id = app_llave('autenticado')::uuid OR usuario_id = app_llave('revocar')::uuid))",
            "app_rol() IN ('sistema', 'admin') OR (app_rol() = 'administracion' AND (usuario_id = app_usuario())) OR (app_rol() = 'aliada' AND (usuario_id = app_usuario())) OR (app_rol() = 'atencion_cliente' AND (usuario_id = app_usuario())) OR (app_rol() = 'auxiliar' AND (usuario_id = app_usuario())) OR (app_rol() = 'comercial' AND (usuario_id = app_usuario())) OR (app_rol() = 'familia' AND (usuario_id = app_usuario())) OR (app_rol() = 'gerencia' AND (usuario_id = app_usuario())) OR (app_rol() = 'medico' AND (usuario_id = app_usuario())) OR (app_rol() = 'publico' AND (id = app_llave('sesion')::uuid OR refresh_hash = app_llave('renovacion') OR refresh_hash_anterior = app_llave('renovacion') OR usuario_id = app_llave('autenticado')::uuid OR usuario_id = app_llave('revocar')::uuid))",
        ),
        (
            "app_roles() && ARRAY['sistema', 'admin'] OR ('administracion' = ANY (app_roles()) AND (usuario_id = app_usuario())) OR ('aliada' = ANY (app_roles()) AND (usuario_id = app_usuario())) OR ('atencion_cliente' = ANY (app_roles()) AND (usuario_id = app_usuario())) OR ('auxiliar' = ANY (app_roles()) AND (usuario_id = app_usuario())) OR ('comercial' = ANY (app_roles()) AND (usuario_id = app_usuario())) OR ('familia' = ANY (app_roles()) AND (usuario_id = app_usuario())) OR ('gerencia' = ANY (app_roles()) AND (usuario_id = app_usuario())) OR ('medico' = ANY (app_roles()) AND (usuario_id = app_usuario())) OR ('publico' = ANY (app_roles()) AND (id = app_llave('sesion')::uuid OR refresh_hash = app_llave('renovacion') OR refresh_hash_anterior = app_llave('renovacion') OR usuario_id = app_llave('autenticado')::uuid OR usuario_id = app_llave('revocar')::uuid))",
            "app_roles() && ARRAY['sistema', 'admin'] OR ('administracion' = ANY (app_roles()) AND (usuario_id = app_usuario())) OR ('aliada' = ANY (app_roles()) AND (usuario_id = app_usuario())) OR ('atencion_cliente' = ANY (app_roles()) AND (usuario_id = app_usuario())) OR ('auxiliar' = ANY (app_roles()) AND (usuario_id = app_usuario())) OR ('comercial' = ANY (app_roles()) AND (usuario_id = app_usuario())) OR ('familia' = ANY (app_roles()) AND (usuario_id = app_usuario())) OR ('gerencia' = ANY (app_roles()) AND (usuario_id = app_usuario())) OR ('medico' = ANY (app_roles()) AND (usuario_id = app_usuario())) OR ('publico' = ANY (app_roles()) AND (id = app_llave('sesion')::uuid OR refresh_hash = app_llave('renovacion') OR refresh_hash_anterior = app_llave('renovacion') OR usuario_id = app_llave('autenticado')::uuid OR usuario_id = app_llave('revocar')::uuid))",
        ),
    ),
    (
        "p_solicitudes_afiliacion_delete",
        "solicitudes_afiliacion",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_solicitudes_afiliacion_insert",
        "solicitudes_afiliacion",
        (
            None,
            "app_rol() IN ('sistema', 'comercial') OR (app_rol() = 'publico' AND (id = app_llave('registro')::uuid OR token_hash = app_llave('token_registro') OR token_enlace_hash = app_llave('token_registro')))",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'comercial'] OR ('publico' = ANY (app_roles()) AND (id = app_llave('registro')::uuid OR token_hash = app_llave('token_registro') OR token_enlace_hash = app_llave('token_registro')))",
        ),
    ),
    (
        "p_solicitudes_afiliacion_select",
        "solicitudes_afiliacion",
        (
            "app_rol() IN ('sistema', 'comercial') OR (app_rol() = 'publico' AND (id = app_llave('registro')::uuid OR token_hash = app_llave('token_registro') OR token_enlace_hash = app_llave('token_registro')))",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'comercial'] OR ('publico' = ANY (app_roles()) AND (id = app_llave('registro')::uuid OR token_hash = app_llave('token_registro') OR token_enlace_hash = app_llave('token_registro')))",
            None,
        ),
    ),
    (
        "p_solicitudes_afiliacion_update",
        "solicitudes_afiliacion",
        (
            "app_rol() IN ('sistema', 'comercial') OR (app_rol() = 'publico' AND (id = app_llave('registro')::uuid OR token_hash = app_llave('token_registro') OR token_enlace_hash = app_llave('token_registro')))",
            "app_rol() IN ('sistema', 'comercial') OR (app_rol() = 'publico' AND (id = app_llave('registro')::uuid OR token_hash = app_llave('token_registro') OR token_enlace_hash = app_llave('token_registro')))",
        ),
        (
            "app_roles() && ARRAY['sistema', 'comercial'] OR ('publico' = ANY (app_roles()) AND (id = app_llave('registro')::uuid OR token_hash = app_llave('token_registro') OR token_enlace_hash = app_llave('token_registro')))",
            "app_roles() && ARRAY['sistema', 'comercial'] OR ('publico' = ANY (app_roles()) AND (id = app_llave('registro')::uuid OR token_hash = app_llave('token_registro') OR token_enlace_hash = app_llave('token_registro')))",
        ),
    ),
    (
        "p_solicitudes_virtuales_delete",
        "solicitudes_virtuales",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_solicitudes_virtuales_insert",
        "solicitudes_virtuales",
        (
            None,
            "app_rol() IN ('sistema', 'medico') OR (app_rol() = 'familia' AND (familia_id = app_familia()))",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'medico'] OR ('familia' = ANY (app_roles()) AND (familia_id = app_familia()))",
        ),
    ),
    (
        "p_solicitudes_virtuales_select",
        "solicitudes_virtuales",
        (
            "app_rol() IN ('sistema', 'medico') OR (app_rol() = 'familia' AND (familia_id = app_familia()))",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'medico'] OR ('familia' = ANY (app_roles()) AND (familia_id = app_familia()))",
            None,
        ),
    ),
    (
        "p_solicitudes_virtuales_update",
        "solicitudes_virtuales",
        (
            "app_rol() IN ('sistema', 'medico')",
            "app_rol() IN ('sistema', 'medico')",
        ),
        (
            "app_roles() && ARRAY['sistema', 'medico']",
            "app_roles() && ARRAY['sistema', 'medico']",
        ),
    ),
    (
        "p_tareas_delete",
        "tareas",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_tareas_insert",
        "tareas",
        (
            None,
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'auxiliar', 'comercial', 'medico') OR (app_rol() = 'aliada' AND (familia_id IN (SELECT familia_id FROM remisiones_aliadas WHERE clinica_id = app_clinica()))) OR (app_rol() = 'familia' AND (familia_id = app_familia())) OR (app_rol() = 'publico' AND (servicio_id IN (SELECT servicio_id FROM encuestas WHERE token = app_llave('encuesta'))))",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente', 'auxiliar', 'comercial', 'medico'] OR ('aliada' = ANY (app_roles()) AND (familia_id IN (SELECT familia_id FROM remisiones_aliadas WHERE clinica_id = app_clinica()))) OR ('familia' = ANY (app_roles()) AND (familia_id = app_familia())) OR ('publico' = ANY (app_roles()) AND (servicio_id IN (SELECT servicio_id FROM encuestas WHERE token = app_llave('encuesta'))))",
        ),
    ),
    (
        "p_tareas_select",
        "tareas",
        (
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'auxiliar', 'comercial', 'medico') OR (app_rol() = 'aliada' AND (familia_id IN (SELECT familia_id FROM remisiones_aliadas WHERE clinica_id = app_clinica()))) OR (app_rol() = 'familia' AND (familia_id = app_familia())) OR (app_rol() = 'publico' AND (servicio_id IN (SELECT servicio_id FROM encuestas WHERE token = app_llave('encuesta'))))",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente', 'auxiliar', 'comercial', 'medico'] OR ('aliada' = ANY (app_roles()) AND (familia_id IN (SELECT familia_id FROM remisiones_aliadas WHERE clinica_id = app_clinica()))) OR ('familia' = ANY (app_roles()) AND (familia_id = app_familia())) OR ('publico' = ANY (app_roles()) AND (servicio_id IN (SELECT servicio_id FROM encuestas WHERE token = app_llave('encuesta'))))",
            None,
        ),
    ),
    (
        "p_tareas_update",
        "tareas",
        (
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'comercial', 'medico')",
            "app_rol() IN ('sistema', 'administracion', 'atencion_cliente', 'comercial', 'medico')",
        ),
        (
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente', 'comercial', 'medico']",
            "app_roles() && ARRAY['sistema', 'administracion', 'atencion_cliente', 'comercial', 'medico']",
        ),
    ),
    (
        "p_tarifas_periodicidad_delete",
        "tarifas_periodicidad",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_tarifas_periodicidad_insert",
        "tarifas_periodicidad",
        (
            None,
            "app_rol() IN ('sistema', 'admin')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'admin']",
        ),
    ),
    (
        "p_tarifas_periodicidad_select",
        "tarifas_periodicidad",
        (
            "app_rol() IN ('sistema', 'admin', 'administracion', 'atencion_cliente', 'auxiliar', 'comercial', 'familia', 'gerencia', 'medico', 'publico')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'admin', 'administracion', 'atencion_cliente', 'auxiliar', 'comercial', 'familia', 'gerencia', 'medico', 'publico']",
            None,
        ),
    ),
    (
        "p_tarifas_periodicidad_update",
        "tarifas_periodicidad",
        (
            "app_rol() IN ('sistema', 'admin')",
            "app_rol() IN ('sistema', 'admin')",
        ),
        (
            "app_roles() && ARRAY['sistema', 'admin']",
            "app_roles() && ARRAY['sistema', 'admin']",
        ),
    ),
    (
        "p_tarifas_plan_delete",
        "tarifas_plan",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_tarifas_plan_insert",
        "tarifas_plan",
        (
            None,
            "app_rol() IN ('sistema', 'admin')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'admin']",
        ),
    ),
    (
        "p_tarifas_plan_select",
        "tarifas_plan",
        (
            "app_rol() IN ('sistema', 'admin', 'administracion', 'atencion_cliente', 'auxiliar', 'comercial', 'familia', 'gerencia', 'medico', 'publico')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'admin', 'administracion', 'atencion_cliente', 'auxiliar', 'comercial', 'familia', 'gerencia', 'medico', 'publico']",
            None,
        ),
    ),
    (
        "p_tarifas_plan_update",
        "tarifas_plan",
        (
            "app_rol() IN ('sistema', 'admin')",
            "app_rol() IN ('sistema', 'admin')",
        ),
        (
            "app_roles() && ARRAY['sistema', 'admin']",
            "app_roles() && ARRAY['sistema', 'admin']",
        ),
    ),
    (
        "p_tipos_servicio_delete",
        "tipos_servicio",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_tipos_servicio_insert",
        "tipos_servicio",
        (
            None,
            "app_rol() IN ('sistema', 'admin')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'admin']",
        ),
    ),
    (
        "p_tipos_servicio_select",
        "tipos_servicio",
        (
            "app_rol() IN ('sistema', 'admin', 'administracion', 'aliada', 'atencion_cliente', 'auxiliar', 'comercial', 'familia', 'gerencia', 'medico', 'publico')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'admin', 'administracion', 'aliada', 'atencion_cliente', 'auxiliar', 'comercial', 'familia', 'gerencia', 'medico', 'publico']",
            None,
        ),
    ),
    (
        "p_tipos_servicio_update",
        "tipos_servicio",
        (
            "app_rol() IN ('sistema', 'admin')",
            "app_rol() IN ('sistema', 'admin')",
        ),
        (
            "app_roles() && ARRAY['sistema', 'admin']",
            "app_roles() && ARRAY['sistema', 'admin']",
        ),
    ),
    (
        "p_tokens_uso_unico_delete",
        "tokens_uso_unico",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_tokens_uso_unico_insert",
        "tokens_uso_unico",
        (
            None,
            "app_rol() IN ('sistema', 'atencion_cliente', 'comercial') OR (app_rol() = 'publico' AND (token_hash = app_llave('token') OR usuario_id = app_llave('usuario')::uuid))",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'atencion_cliente', 'comercial'] OR ('publico' = ANY (app_roles()) AND (token_hash = app_llave('token') OR usuario_id = app_llave('usuario')::uuid))",
        ),
    ),
    (
        "p_tokens_uso_unico_select",
        "tokens_uso_unico",
        (
            "app_rol() IN ('sistema', 'atencion_cliente', 'comercial') OR (app_rol() = 'publico' AND (token_hash = app_llave('token') OR usuario_id = app_llave('usuario')::uuid))",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'atencion_cliente', 'comercial'] OR ('publico' = ANY (app_roles()) AND (token_hash = app_llave('token') OR usuario_id = app_llave('usuario')::uuid))",
            None,
        ),
    ),
    (
        "p_tokens_uso_unico_update",
        "tokens_uso_unico",
        (
            "app_rol() IN ('sistema', 'atencion_cliente', 'comercial') OR (app_rol() = 'publico' AND (token_hash = app_llave('token') OR usuario_id = app_llave('usuario')::uuid))",
            "app_rol() IN ('sistema', 'atencion_cliente', 'comercial') OR (app_rol() = 'publico' AND (token_hash = app_llave('token') OR usuario_id = app_llave('usuario')::uuid))",
        ),
        (
            "app_roles() && ARRAY['sistema', 'atencion_cliente', 'comercial'] OR ('publico' = ANY (app_roles()) AND (token_hash = app_llave('token') OR usuario_id = app_llave('usuario')::uuid))",
            "app_roles() && ARRAY['sistema', 'atencion_cliente', 'comercial'] OR ('publico' = ANY (app_roles()) AND (token_hash = app_llave('token') OR usuario_id = app_llave('usuario')::uuid))",
        ),
    ),
    (
        "p_transiciones_estado_delete",
        "transiciones_estado",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_transiciones_estado_insert",
        "transiciones_estado",
        (
            None,
            "app_rol() IN ('sistema')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema']",
        ),
    ),
    (
        "p_transiciones_estado_select",
        "transiciones_estado",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_transiciones_estado_update",
        "transiciones_estado",
        (
            "app_rol() IN ('sistema')",
            "app_rol() IN ('sistema')",
        ),
        (
            "app_roles() && ARRAY['sistema']",
            "app_roles() && ARRAY['sistema']",
        ),
    ),
    (
        "p_usuarios_delete",
        "usuarios",
        (
            "app_rol() IN ('sistema')",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema']",
            None,
        ),
    ),
    (
        "p_usuarios_insert",
        "usuarios",
        (
            None,
            "app_rol() IN ('sistema', 'admin', 'atencion_cliente', 'comercial')",
        ),
        (
            None,
            "app_roles() && ARRAY['sistema', 'admin', 'atencion_cliente', 'comercial']",
        ),
    ),
    (
        "p_usuarios_select",
        "usuarios",
        (
            "app_rol() IN ('sistema', 'admin', 'administracion', 'atencion_cliente', 'auxiliar', 'comercial', 'gerencia', 'medico') OR (app_rol() = 'aliada' AND (id = app_usuario())) OR (app_rol() = 'familia' AND (id = app_usuario())) OR (app_rol() = 'publico' AND (id = app_llave('usuario')::uuid OR id = app_llave('autenticado')::uuid OR email = app_llave('ingreso_email') OR telefono = app_llave('ingreso_telefono') OR id IN (SELECT profesional_id FROM servicios WHERE id IN (SELECT servicio_id FROM encuestas WHERE token = app_llave('encuesta')))))",
            None,
        ),
        (
            "app_roles() && ARRAY['sistema', 'admin', 'administracion', 'atencion_cliente', 'auxiliar', 'comercial', 'gerencia', 'medico'] OR ('aliada' = ANY (app_roles()) AND (id = app_usuario())) OR ('familia' = ANY (app_roles()) AND (id = app_usuario())) OR ('publico' = ANY (app_roles()) AND (id = app_llave('usuario')::uuid OR id = app_llave('autenticado')::uuid OR email = app_llave('ingreso_email') OR telefono = app_llave('ingreso_telefono') OR id IN (SELECT profesional_id FROM servicios WHERE id IN (SELECT servicio_id FROM encuestas WHERE token = app_llave('encuesta')))))",
            None,
        ),
    ),
    (
        "p_usuarios_update",
        "usuarios",
        (
            "app_rol() IN ('sistema', 'admin') OR (app_rol() = 'publico' AND (id = app_llave('autenticado')::uuid))",
            "app_rol() IN ('sistema', 'admin') OR (app_rol() = 'publico' AND (id = app_llave('autenticado')::uuid))",
        ),
        (
            "app_roles() && ARRAY['sistema', 'admin'] OR ('publico' = ANY (app_roles()) AND (id = app_llave('autenticado')::uuid))",
            "app_roles() && ARRAY['sistema', 'admin'] OR ('publico' = ANY (app_roles()) AND (id = app_llave('autenticado')::uuid))",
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
    op.execute(_APP_ROLES)
    for nombre, tabla, _, (usar, comprobar) in CAMBIOS:
        _alterar(nombre, tabla, usar, comprobar)


def downgrade() -> None:
    for nombre, tabla, (usar, comprobar), _ in CAMBIOS:
        _alterar(nombre, tabla, usar, comprobar)
    op.execute("DROP FUNCTION app_roles()")
