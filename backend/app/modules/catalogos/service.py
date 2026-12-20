"""Carga repetible de catalogos: inserta lo nuevo y actualiza lo existente por codigo."""

import unicodedata
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.enums import ModoAtencion
from app.core.errores import NoEncontrado, ReglaNegocio
from app.modules.catalogos import datos
from app.modules.catalogos.models import (
    Ciudad,
    Especie,
    EsquemaPreventivo,
    TipoBeneficio,
    TipoServicioCatalogo,
)

# Orden de carga: los esquemas referencian especies, y los tipos de servicio, su beneficio.
CATALOGOS: list[tuple[type[Any], list[dict[str, Any]]]] = [
    (Ciudad, datos.CIUDADES),
    (Especie, datos.ESPECIES),
    (TipoBeneficio, datos.TIPOS_BENEFICIO),
    (TipoServicioCatalogo, datos.TIPOS_SERVICIO),
    (EsquemaPreventivo, datos.ESQUEMAS_PREVENTIVOS),
]


# Campos de los datos de arranque que solo valen al crear la fila: despues los decide el
# administrador desde el panel, y volver a cargar los catalogos no los pisa.
SOLO_AL_CREAR = {"activa", "modo_atencion", "a_la_clinica", "beneficio_codigo"}


def _upsert(db: Session, modelo: type[Any], filas: list[dict[str, Any]]) -> dict[str, int]:
    existentes = {o.codigo: o for o in db.scalars(select(modelo))}
    creados = actualizados = 0
    for fila in filas:
        obj = existentes.get(fila["codigo"])
        if obj is None:
            db.add(modelo(**fila))
            creados += 1
            continue
        cambio = False
        for campo, valor in fila.items():
            if campo in SOLO_AL_CREAR:
                continue
            if getattr(obj, campo) != valor:
                setattr(obj, campo, valor)
                cambio = True
        actualizados += cambio
    db.flush()
    return {"creados": creados, "actualizados": actualizados}


def cambiar_modo(db: Session, codigo: str, modo: ModoAtencion) -> tuple[Ciudad, int]:
    """El modo de atencion del municipio y cuantas visitas en casa siguen agendadas en el. Las
    cuenta `visitas_en_casa_agendadas()` (0077): Administracion no lee los servicios."""
    ciudad = db.scalar(select(Ciudad).where(Ciudad.codigo == codigo))
    if ciudad is None:
        raise NoEncontrado("Ciudad no encontrada")
    ciudad.modo_atencion = modo
    db.flush()
    quedan = db.scalar(text("SELECT visitas_en_casa_agendadas(:c)"), {"c": ciudad.nombre})
    return ciudad, int(quedan or 0)


def cambiar_clinica(db: Session, codigo: str, a_la_clinica: bool) -> Ciudad:
    """Si las familias del municipio van a la clinica de TIMU (6.5)."""
    ciudad = db.scalar(select(Ciudad).where(Ciudad.codigo == codigo))
    if ciudad is None:
        raise NoEncontrado("Ciudad no encontrada")
    ciudad.a_la_clinica = a_la_clinica
    db.flush()
    return ciudad


def cambiar_beneficio(db: Session, codigo: str, beneficio_codigo: str) -> TipoServicioCatalogo:
    """6.5-06 Que beneficio del plan gasta el tipo (unidad 72b, parte 2). Vale desde ya, tambien
    para lo agendado en el periodo: el cupo se cuenta por beneficio al consultarlo."""
    tipo = db.scalar(select(TipoServicioCatalogo).where(TipoServicioCatalogo.codigo == codigo))
    if tipo is None:
        raise NoEncontrado("Tipo de servicio no encontrado")
    if not db.scalar(select(TipoBeneficio.id).where(TipoBeneficio.codigo == beneficio_codigo)):
        raise NoEncontrado(f"El beneficio '{beneficio_codigo}' no esta en el catalogo")
    tipo.beneficio_codigo = beneficio_codigo
    db.flush()
    return tipo


def modo_atencion(db: Session, ciudad: str) -> ModoAtencion:
    """El modo del municipio. La ciudad de una familia siempre esta en el catalogo (clave
    foranea); si no estuviera, se lee como la elegibilidad: a domicilio."""
    modo = db.scalar(select(Ciudad.modo_atencion).where(Ciudad.nombre == ciudad))
    return ModoAtencion(modo) if modo else ModoAtencion.A_DOMICILIO


def atencion_en_casa(ciudad: str, modo: ModoAtencion, *, clinica: str | None) -> str | None:
    """6.5 Lo que se le dice a una familia de como es la atencion en casa en su municipio (unidad
    70, texto decidido con el usuario el 2026-12-06). Un solo texto para el portal, la web
    publica, el bot y el contrato; None donde se va a domicilio. Lo de sin domicilio es lo que
    TIMU confirmo el 2026-12-05 y su documento 03 (2.2): se avisa antes y Atencion lo autoriza.
    Si su municipio va a la clinica (`clinica`, su ciudad), tambien puede ir a consulta alli
    (respuesta 67, unidad 72a, texto decidido con el usuario el 2026-12-10); si no, no se nombra
    (problema de diseno 16)."""
    if modo == ModoAtencion.SIN_DOMICILIO and clinica:
        return (
            f"En {ciudad} no tenemos atención a domicilio, lo que tu plan da en casa se atiende en"
            " una veterinaria cerca de ti, por reembolso (antes de ir, escríbenos para"
            " autorizarlo). Si prefieres, puedes agendar la consulta en nuestra clínica de"
            f" {clinica}."
        )
    if modo == ModoAtencion.SIN_DOMICILIO:
        return (
            f"En {ciudad} no tenemos atención a domicilio: lo que tu plan da en casa se atiende en"
            " una veterinaria cerca de ti, por reembolso. Antes de ir, escríbenos para autorizarlo."
        )
    if modo == ModoAtencion.ZONA_CENTRICA:
        return (
            f"En {ciudad} vamos a domicilio solo en la zona céntrica, con cita programada. Si vives"
            " fuera de ella, escríbenos antes de agendar."
        )
    return None


def atencion_en_casa_de(db: Session, ciudad: str, clinica_ciudad: str | None) -> str | None:
    """`atencion_en_casa` del municipio `ciudad` (nombre canonico), con su modo. `clinica_ciudad`
    es donde esta la clinica de TIMU (`institucional.ciudad_de_la_clinica`, que este dominio no
    lee: institucional valida esa ciudad con el catalogo); solo se nombra si el municipio va a
    ella."""
    va = db.scalar(select(Ciudad.a_la_clinica).where(Ciudad.nombre == ciudad))
    return atencion_en_casa(
        ciudad, modo_atencion(db, ciudad), clinica=clinica_ciudad if va else None
    )


def donde_no_se_va_a_domicilio(
    db: Session, clinica_ciudad: str | None
) -> list[tuple[str, ModoAtencion, str]]:
    """Las ciudades activas que no son a domicilio, con su modo y el texto para la familia: la web
    publica lo dice al elegir la ciudad (unidad 70)."""
    ciudades = db.scalars(
        select(Ciudad)
        .where(Ciudad.activa.is_(True), Ciudad.modo_atencion != ModoAtencion.A_DOMICILIO)
        .order_by(Ciudad.nombre)
    )
    return [
        (c.nombre, c.modo_atencion, texto)
        for c in ciudades
        if (
            texto := atencion_en_casa(
                c.nombre, c.modo_atencion, clinica=clinica_ciudad if c.a_la_clinica else None
            )
        )
    ]


def cargar(db: Session) -> dict[str, dict[str, int]]:
    return {m.__tablename__: _upsert(db, m, filas) for m, filas in CATALOGOS}


def _sin_tildes(texto: str) -> str:
    return "".join(
        c
        for c in unicodedata.normalize("NFD", texto.strip().lower())
        if not unicodedata.combining(c)
    )


def ciudad_valida(db: Session, nombre: str) -> str:
    """6.1 Devuelve el nombre canonico de la ciudad activa, sin distinguir mayusculas ni
    tildes: quien escribe «bogota» (en un formulario o por WhatsApp) llega a «Bogotá». Las
    ciudades activas son unas decenas: se comparan en Python."""
    buscada = _sin_tildes(nombre)
    ciudad = next(
        (
            n
            for n in db.scalars(select(Ciudad.nombre).where(Ciudad.activa.is_(True)))
            if _sin_tildes(n) == buscada
        ),
        None,
    )
    if ciudad is None:
        raise ReglaNegocio(f"La ciudad '{nombre}' no esta en el catalogo de ciudades activas")
    return ciudad


def especie_valida(db: Session, codigo: str) -> str:
    codigo = codigo.strip().lower()
    if not db.scalar(select(Especie.id).where(Especie.codigo == codigo, Especie.activa.is_(True))):
        raise ReglaNegocio(f"La especie '{codigo}' no esta en el catalogo")
    return codigo


# --- Que pasos registra la consulta clinica ---------------------------------------------------
# clinica importa catalogos, asi que catalogos no puede importar clinica: clinica le conecta, al
# importar clinica/service.py (que la API carga siempre), los campos de un paso que la consulta
# firmada sabe llenar. Asi el catalogo dice a quien lo lee (el panel, para decidir adonde lleva
# «Registrar la atencion») que pasos registra la consulta, sin que nadie copie la tabla.
_campos_de_la_consulta: frozenset[str] | None = None


def conectar_campos_de_la_consulta(campos: frozenset[str]) -> None:
    global _campos_de_la_consulta
    _campos_de_la_consulta = campos


def lo_registra_la_consulta(campos: list[str]) -> bool:
    """Un paso lo registra la consulta si tiene campos y la consulta los llena todos."""
    if _campos_de_la_consulta is None:
        # Sin conectar, el panel mandaria a registrar en el servicio lo que llena la consulta.
        raise RuntimeError("catalogos sin conectar: falta conectar_campos_de_la_consulta()")
    return bool(campos) and set(campos) <= _campos_de_la_consulta
