"""Reglas de arranque. Se crean solo si no existen: despues las administra TIMU desde el
panel y una nueva carga no pisa sus cambios. Los dias y cortes son supuestos iniciales
que TIMU debe confirmar."""

from typing import Any


def _desde(campo: str, n: int) -> dict[str, Any]:
    return {"campo": campo, "op": "gte", "valor": n}


# Valor provisional (docs/pendientes-externos.md): las plantillas de WhatsApp que citan los avisos
# de mora aun no estan en el catalogo (esperan su registro en Meta). Hasta que el equipo las
# registre con su titulo, Administracion las nombra asi, no por su codigo. Se muestran tal cual:
# llevan tildes.
PLANTILLAS_DE_LAS_REGLAS = {
    "cuota_vencida": "Cuota vencida",
    "aviso_mora": "Aviso de mora",
    "aviso_congelamiento": "Aviso de congelamiento",
    "aviso_cancelacion": "Aviso de cancelación",
}

REGLAS: list[dict[str, Any]] = [
    # 6.2 Estado de cartera por dias de mora de la cuota mas antigua sin pagar. Valor oficial de
    # TIMU (respuesta 47, 2026-12-02), para todos los planes: cinco dias de gracia despues del
    # corte con acceso a todo, congelada al empezar el dia 6 y cancelada sola a los 30 dias sin
    # pago. Donde ya estaban sembradas las cambia la migracion 0066.
    {
        "codigo": "cartera_cancelada",
        "nombre": "Cancelar a los 30 días sin pago",
        "evento": "cartera.estado",
        "condicion": _desde("dias_mora", 30),
        "accion": {"tipo": "estado", "estado": "cancelada"},
        "prioridad": 5,
        "detener": True,
    },
    {
        "codigo": "cartera_congelada",
        "nombre": "Congelar desde el día 6 de mora",
        "evento": "cartera.estado",
        "condicion": _desde("dias_mora", 6),
        "accion": {"tipo": "estado", "estado": "congelada"},
        "prioridad": 10,
        "detener": True,
    },
    {
        "codigo": "cartera_en_mora",
        "nombre": "En mora desde el día siguiente al corte",
        "evento": "cartera.estado",
        "condicion": _desde("dias_mora", 1),
        "accion": {"tipo": "estado", "estado": "en_mora"},
        "prioridad": 20,
        "detener": True,
    },
    {
        "codigo": "cartera_al_dia",
        "nombre": "Al día",
        "evento": "cartera.estado",
        "condicion": {},
        "accion": {"tipo": "estado", "estado": "activa"},
        "prioridad": 100,
        "detener": True,
    },
    # 6.2 Avisos escalonados. Se envia el mas avanzado que aun no se haya enviado. Dias
    # provisionales (docs/pendientes-externos.md): TIMU no los dio. Van antes de congelar (dia 6)
    # y antes de cancelar (dia 30).
    *[
        {
            "codigo": f"alerta_mora_{dias}",
            "nombre": "Aviso de mora a 1 día" if dias == 1 else f"Aviso de mora a los {dias} días",
            "evento": "cartera.alerta",
            "condicion": _desde("dias_mora", dias),
            "accion": {"tipo": "notificar", "plantilla": plantilla, "clave": f"mora_{dias}"},
            "prioridad": 100 - dias,
        }
        for dias, plantilla in (
            (1, "cuota_vencida"),
            (3, "aviso_mora"),
            (5, "aviso_congelamiento"),
            (25, "aviso_cancelacion"),
        )
    ],
    # 6.4 Renovacion anual.
    {
        "codigo": "renovacion_30_dias",
        "nombre": "Gestionar renovación 30 días antes",
        "evento": "cartera.renovacion",
        "condicion": {"campo": "dias_para_renovacion", "op": "lte", "valor": 30},
        "accion": {
            "tipo": "tarea",
            "titulo": "Gestionar renovación del contrato",
            "area": "comercial",
            "prioridad": "media",
            "vence_en_dias": 7,
        },
    },
    # 6.3 Planes.
    {
        "codigo": "cambio_plan_prorrateo",
        "nombre": "Cambio de plan con prorrateo diario",
        "evento": "plan.cambio",
        "condicion": {},
        "accion": {"tipo": "prorrateo", "modo": "diario"},
        "prioridad": 100,
        "detener": True,
    },
    {
        "codigo": "cambio_plan_en_mora",
        "nombre": "No cambiar de plan con cartera vencida",
        "evento": "plan.cambio",
        "condicion": {"campo": "familia.estado", "op": "in", "valor": ["en_mora", "congelada"]},
        "accion": {
            "tipo": "rechazar",
            "motivo": "La familia debe estar al día para cambiar de plan",
        },
        "prioridad": 10,
        "detener": True,
    },
    # 6.11 Recomendacion.
    # Valor provisional (docs/pendientes-externos.md): TIMU no ha dicho que plan recomendar
    # segun ciudad, especie y numero de peludos. Mientras tanto, el plan principal del manual
    # de marca (seccion 4). Si no aplica en la ciudad, se recomienda el de menor valor.
    {
        "codigo": "recomendar_mi_amigo_fiel",
        "nombre": "Plan principal: Mi Amigo Fiel",
        "evento": "plan.recomendacion",
        "condicion": {},
        "accion": {
            "tipo": "recomendar",
            "plan_codigo": "mi_amigo_fiel",
            "motivo": "Es nuestro plan principal",
        },
        "prioridad": 100,
        "detener": True,
    },
    # 6.10 Disparadores de servicios.
    {
        "codigo": "servicio_requiere_autorizacion",
        "nombre": "Autorizar servicio pendiente",
        "evento": "servicio.transicion",
        # Unidad 7: solo si falta la del profesional (la de la familia, la regla de abajo). Donde
        # ya estaba sembrada, la 0086 le cambia la condicion si no la edito Administracion.
        "condicion": {
            "todas": [
                {"campo": "estado_nuevo", "op": "eq", "valor": "pendiente_autorizacion"},
                {"campo": "falta_autorizacion_profesional", "op": "eq", "valor": True},
            ]
        },
        "accion": {
            "tipo": "tarea",
            "titulo": "Autorizar servicio",
            "area": "medico",
            "prioridad": "alta",
            "vence_en_dias": 1,
        },
    },
    {
        "codigo": "servicio_autorizacion_familia",
        "nombre": "Pedir la autorización de la familia",
        "evento": "servicio.transicion",
        "condicion": {
            "todas": [
                {"campo": "estado_nuevo", "op": "eq", "valor": "pendiente_autorizacion"},
                {"campo": "falta_autorizacion_familia", "op": "eq", "valor": True},
            ]
        },
        "accion": {
            "tipo": "tarea",
            "titulo": "Pedir la autorización de la familia",
            "area": "servicio_cliente",
            "prioridad": "alta",
            "vence_en_dias": 1,
        },
    },
    # 6.5-03 La solicitud (unidad 8a): Atencion la programa o la rechaza.
    {
        "codigo": "servicio_solicitado",
        "nombre": "Resolver la solicitud de un servicio",
        "evento": "servicio.transicion",
        "condicion": {"campo": "estado_nuevo", "op": "eq", "valor": "solicitado"},
        "accion": {
            "tipo": "tarea",
            "titulo": "Programar o rechazar la solicitud",
            "area": "servicio_cliente",
            "prioridad": "media",
            "vence_en_dias": 1,
        },
    },
    {
        "codigo": "servicio_reprogramado",
        "nombre": "Reagendar servicio reprogramado",
        "evento": "servicio.transicion",
        "condicion": {"campo": "estado_nuevo", "op": "eq", "valor": "reprogramado"},
        "accion": {
            "tipo": "tarea",
            "titulo": "Acordar nueva fecha con la familia",
            "area": "operaciones",
            "prioridad": "media",
            "vence_en_dias": 1,
        },
    },
]
