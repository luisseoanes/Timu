"""aliadas: varios telefonos y tipos, el horario por dias y donde atiende

El editor de aliados (decidido con el usuario el 2026-12-21 y el 2026-12-23). Convierte lo que hay
sin perder nada: un telefono, un tipo y un horario como texto. El horario que no se entiende entero
queda en la nota, tal cual, y un telefono que no es de Colombia, como estaba. Donde atiende sale de
su tipo, como lo deducia la portada. «Va a domicilio» no se sabe, y queda sin marcar.

Las columnas de antes (`tipo`, `telefono`, `horario` y `atiende_24h`) se quedan hasta un despliegue
posterior: la version anterior las lee mientras se cambia por esta.

Revision ID: 0106
Revises: 0105
Create Date: 2026-12-23 15:00:00
"""

import json
import re
from typing import Any

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0106"
down_revision = "0105"
branch_labels = None
depends_on = None

# Congelado: lo que la portada tenia por «sin sede» (`SIN_SEDE`, frontend/.../portada.ts).
_SIN_SEDE = ("especialista", "farmacia", "funeraria")
_SEMANA = ("lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo")
_CHECKS = {
    "tipos_al_menos_uno": "cardinality(tipos) > 0",
    "tipos_sin_repetidos": "sin_repetidos(tipos)",
    "tipos_otro_solo": "cardinality(tipos) = 1 OR NOT ('otro' = ANY (tipos::text[]))",
}

_HAY_CLINICA_ALIADA = """
CREATE OR REPLACE FUNCTION hay_clinica_aliada(de_ciudad text, dia date) RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public, pg_temp AS $$
    SELECT EXISTS (
        SELECT 1 FROM clinicas_aliadas c
        JOIN convenios_aliadas v ON v.clinica_id = c.id
        WHERE c.ciudad = de_ciudad AND c.activa AND {es_clinica}
          AND v.activo AND v.vigente_desde <= dia
          AND (v.vigente_hasta IS NULL OR v.vigente_hasta >= dia)
    )
$$
"""


def _numero(texto: str) -> str | None:
    limpio = re.sub(r"[\s\-().]", "", texto).removeprefix("+")
    limpio = f"57{limpio}" if len(limpio) == 10 else limpio
    return f"+{limpio}" if re.fullmatch(r"57(3\d|60)\d{8}", limpio) else None


def _telefonos(texto: str | None) -> list[dict[str, Any]]:
    if not texto or not texto.strip():
        return []
    # Dos en el mismo campo, solo si los dos se entienden.
    partes = [_numero(p) for p in re.split(r"\s+y\s+|[/,;]", texto)]
    numeros = [p for p in partes if p] if all(partes) else [texto.strip()]
    return [{"numero": n, "whatsapp": False, "nota": None} for n in dict.fromkeys(numeros)]


def _dia(texto: str) -> str | None:
    llano = texto.strip().lower().translate(str.maketrans("áéíóú", "aeiou"))
    llano = llano.removesuffix("s") if llano in ("sabados", "domingos") else llano
    return llano if llano in _SEMANA else None


def _hora(hora: str, minutos: str, tramo: str) -> str | None:
    h, m = int(hora), int(minutos)
    if not 1 <= h <= 12 or m > 59:
        return None
    return f"{h % 12 + (12 if tramo == 'p' else 0):02d}:{m:02d}"


_HORA = r"(\d{1,2}):(\d{2}) ([ap])\. m\."
_TRAMO = re.compile(rf"(\S+)(?: a (\S+))? de {_HORA} a {_HORA}", re.I)


def _por_dias(texto: str) -> dict[str, Any] | None:
    """«Lunes a viernes de 8:00 a. m. a 5:00 p. m.; sábados de…», o nada si algo no encaja."""
    dias: dict[str, Any] = {}
    for parte in re.split(r"\s*[;,]\s*", texto.strip()):
        m = _TRAMO.fullmatch(parte)
        if m is None:
            return None
        desde, hasta = _dia(m[1]), _dia(m[2] or m[1])
        abre, cierra = _hora(m[3], m[4], m[5].lower()), _hora(m[6], m[7], m[8].lower())
        if not (desde and hasta and abre and cierra) or abre >= cierra:
            return None
        for d in _SEMANA[_SEMANA.index(desde) : _SEMANA.index(hasta) + 1] or (None,):
            if d is None or d in dias:
                return None
            dias[d] = {"como": "franjas", "franjas": [{"desde": abre, "hasta": cierra}]}
    return dias


def _horario(texto: str | None, todo_el_dia: bool) -> dict[str, Any] | None:
    texto = (texto or "").strip()
    if todo_el_dia or texto.lower() == "24 horas":
        nota = None if texto.lower() in ("", "24 horas") else texto
        return {"siempre": True, "dias": {}, "nota": nota}
    if not texto:
        return None
    dias = _por_dias(texto)
    return {"siempre": False, "dias": dias or {}, "nota": None if dias else texto}


def upgrade() -> None:
    op.execute("ALTER TYPE tipo_aliada ADD VALUE IF NOT EXISTS 'tienda'")
    tipos = postgresql.ARRAY(postgresql.ENUM(name="tipo_aliada", create_type=False))
    jsonb = postgresql.JSONB()
    op.add_column("clinicas_aliadas", sa.Column("como_llegar", sa.String(255)))
    op.add_column("clinicas_aliadas", sa.Column("horario_semanal", jsonb))
    for nombre, tipo, valor in (
        ("tipos", tipos, "{clinica}"),
        ("telefonos", jsonb, "[]"),
        ("tiene_sede", sa.Boolean(), "true"),
        ("a_domicilio", sa.Boolean(), "false"),
    ):
        op.add_column(
            "clinicas_aliadas", sa.Column(nombre, tipo, nullable=False, server_default=valor)
        )
    conexion = op.get_bind()
    filas = conexion.execute(
        sa.text("SELECT id, tipo::text, telefono, horario, atiende_24h FROM clinicas_aliadas")
    ).all()
    for id_, tipo, telefono, horario, todo_el_dia in filas:
        semanal = _horario(horario, todo_el_dia)
        conexion.execute(
            sa.text(
                "UPDATE clinicas_aliadas SET tipos = ARRAY[tipo], tiene_sede = :sede,"
                " telefonos = CAST(:telefonos AS jsonb), horario_semanal = CAST(:h AS jsonb)"
                " WHERE id = :id"
            ),
            {
                "id": id_,
                "sede": tipo not in _SIN_SEDE,
                "telefonos": json.dumps(_telefonos(telefono), ensure_ascii=False),
                "h": json.dumps(semanal, ensure_ascii=False) if semanal else None,
            },
        )
    for nombre in ("tipos", "telefonos", "tiene_sede", "a_domicilio"):
        op.alter_column("clinicas_aliadas", nombre, server_default=None)
    for nombre, condicion in _CHECKS.items():
        op.execute(
            f"ALTER TABLE clinicas_aliadas ADD CONSTRAINT ck_clinicas_aliadas_{nombre}"
            f" CHECK ({condicion})"
        )
    op.execute(_HAY_CLINICA_ALIADA.format(es_clinica="'clinica' = ANY (c.tipos::text[])"))


def downgrade() -> None:
    op.execute(_HAY_CLINICA_ALIADA.format(es_clinica="c.tipo::text = 'clinica'"))
    for nombre in _CHECKS:
        op.execute(f"ALTER TABLE clinicas_aliadas DROP CONSTRAINT ck_clinicas_aliadas_{nombre}")
    # Las de antes siguen al dia. PostgreSQL no quita un valor de un enum: `tienda` se queda en el
    # tipo, y quien lo lleve de principal pasa a «Aliada», que la version anterior si conoce.
    op.execute("UPDATE clinicas_aliadas SET tipo = 'otro' WHERE tipo::text = 'tienda'")
    for nombre in (
        *("a_domicilio", "tiene_sede", "telefonos", "tipos", "horario_semanal", "como_llegar"),
    ):
        op.drop_column("clinicas_aliadas", nombre)
