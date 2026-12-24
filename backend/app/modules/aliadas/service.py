"""6.22 Clinicas aliadas: convenios, remisiones, validacion por la aliada y liquidacion."""

import secrets
from datetime import date, timedelta
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from sqlalchemy import ColumnElement, func, or_, select, true
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.enums import EstadoServicio, TipoAliada, TipoServicio
from app.core.errores import Conflicto, NoEncontrado, ReglaNegocio
from app.core.tiempo import ZONA_NEGOCIO, ahora, con_zona, hoy, momento_en_palabras
from app.modules.aliadas.models import ClinicaAliada, ConvenioAliada, RemisionAliada
from app.modules.archivos import service as archivos
from app.modules.archivos.models import Archivo
from app.modules.auth import service as auth
from app.modules.auth.models import Usuario
from app.modules.cartera import contratos
from app.modules.cartera import service as cartera
from app.modules.cartera.models import Contrato, PeriodoSinCobertura
from app.modules.cartera.periodos import dinero
from app.modules.catalogos import service as catalogos
from app.modules.catalogos.models import Ciudad, Especie
from app.modules.familias.models import Familia, Mascota
from app.modules.planes.models import Plan
from app.modules.servicios import service as servicios
from app.modules.servicios.models import Servicio

# Lo que se atiende en una aliada y no es la consulta (hospitalizacion, imagenes): se cubre segun el
# convenio con la clinica, hasta la unidad 15. En lo demas que se remite manda el plan.
TIPO_SERVICIO_ALIADA = "atencion_aliada"


def guardar(db: Session, clinica: ClinicaAliada, datos: dict[str, Any]) -> ClinicaAliada:
    """Crea o corrige un aliado con lo que se manda; lo demas no se toca."""
    # Solo si cambia: la de un aliado puede haberse desactivado despues en el catalogo.
    if "ciudad" in datos and datos["ciudad"] != clinica.ciudad:
        datos["ciudad"] = catalogos.ciudad_valida(db, datos["ciudad"])
    if datos.get("nit"):
        con_ese_nit = select(ClinicaAliada.nombre).where(
            ClinicaAliada.nit == datos["nit"], ClinicaAliada.eliminada_en.is_(None)
        )
        if clinica.id is not None:
            con_ese_nit = con_ese_nit.where(ClinicaAliada.id != clinica.id)
        de_otro = db.scalar(con_ese_nit)
        if de_otro:
            raise Conflicto(f"Ese NIT ya es el de {de_otro}", codigo="nit_repetido")
    for campo, valor in datos.items():
        setattr(clinica, campo, valor)
    db.add(clinica)
    db.flush()
    return clinica


def obtener_clinica(db: Session, clinica_id: UUID) -> ClinicaAliada:
    clinica = db.get(ClinicaAliada, clinica_id)
    if clinica is None or clinica.eliminada_en is not None:
        raise NoEncontrado("Clinica aliada no encontrada")
    return clinica


# --- Eliminar un aliado --------------------------------------------------------------------------


def al_eliminar(db: Session, clinica: ClinicaAliada) -> dict[str, int]:
    """Lo que hay que saber antes: las remisiones que lo impiden y a cuantas personas se les
    cierra el acceso. Una vencida que la clinica aun puede reportar tambien lo impide: eliminarla
    le quitaria ese cobro."""
    abiertas = db.scalars(
        select(RemisionAliada.vence_en).where(
            RemisionAliada.clinica_id == clinica.id, RemisionAliada.estado == "emitida"
        )
    ).all()
    por_usar = sum(1 for vence_en in abiertas if vence_en >= hoy())
    usuarios = db.scalar(
        select(func.count())
        .select_from(Usuario)
        .where(Usuario.clinica_aliada_id == clinica.id, Usuario.activo.is_(True))
    )
    return {
        "por_usar": por_usar,
        "por_reportar": len(abiertas) - por_usar,
        "usuarios": usuarios or 0,
        "dias_para_reportar": settings.REMISION_GRACIA_REPORTE_DIAS,
    }


def eliminar(db: Session, clinica_id: UUID) -> int:
    """Sale de todas las listas y su usuario deja de entrar. Se conserva con sus remisiones y su
    liquidacion. Devuelve cuantos accesos cerro."""
    # Bloqueada: la remision que se este emitiendo a la vez espera a que termine, o la cuenta.
    clinica = db.get(ClinicaAliada, clinica_id, with_for_update=True, populate_existing=True)
    if clinica is None or clinica.eliminada_en is not None:
        raise NoEncontrado("Clinica aliada no encontrada")
    antes = al_eliminar(db, clinica)
    usar, reportar = antes["por_usar"], antes["por_reportar"]
    if usar or reportar:
        abiertas = [
            f"{n} {que}" for n, que in ((usar, "por usar"), (reportar, "por reportar")) if n
        ]
        numero, que = abiertas[0].split(" ", 1)
        abiertas[0] = f"{numero} {'remisión' if numero == '1' else 'remisiones'} {que}"
        raise Conflicto(
            f"{clinica.nombre} tiene {' y '.join(abiertas)}. Se puede eliminar cuando no le quede "
            "ninguna abierta."
        )
    clinica.activa = False
    clinica.eliminada_en = ahora()
    db.flush()
    # Administracion no escribe usuarios (12-09): la base cierra solo los de una eliminada.
    return db.scalar(select(func.cerrar_acceso_aliada(clinica.id))) or 0


def exigir_para_su_usuario(db: Session, clinica_id: UUID) -> None:
    """Un usuario de una aliada eliminada no se crea ni se reactiva. Se le conecta a `auth`, que no
    puede importar este dominio."""
    eliminada = select(ClinicaAliada.id).where(
        ClinicaAliada.id == clinica_id, ClinicaAliada.eliminada_en.is_not(None)
    )
    if db.scalar(eliminada) is not None:
        raise ReglaNegocio("Su aliado se eliminó: ese usuario no puede volver a entrar")


auth.conectar_aliada(exigir_para_su_usuario)


# --- R3-PUB-04 La red de aliadas de la portada -------------------------------------------------

# Lo que es cada aliada, como lo dice la portada.
NOMBRES_TIPO = {
    TipoAliada.CLINICA: "Clínica veterinaria",
    TipoAliada.ESPECIALISTA: "Especialista",
    TipoAliada.PELUQUERIA: "Peluquería y spa",
    TipoAliada.FARMACIA: "Farmacia veterinaria",
    TipoAliada.HOSPEDAJE: "Hotel y guardería",
    TipoAliada.FUNERARIA: "Transporte y funeraria",
    TipoAliada.OTRO: "Aliada",
    TipoAliada.TIENDA: "Tienda veterinaria",
}


def tipo_nombre(clinica: ClinicaAliada) -> str:
    """«Peluquería y spa, tienda veterinaria»: todo lo que es, en una linea."""
    texto = ", ".join(NOMBRES_TIPO[TipoAliada(t)].lower() for t in clinica.tipos)
    return texto[:1].upper() + texto[1:]


def direccion_completa(clinica: ClinicaAliada) -> str | None:
    """La direccion con como llegar, para quien va: las dos se escriben aparte."""
    return ", ".join(p for p in (clinica.direccion, clinica.como_llegar) if p) or None


def subir_logo(
    db: Session, clinica: ClinicaAliada, contenido: bytes, nombre: str | None, usuario_id: UUID
) -> ClinicaAliada:
    archivo = archivos.subir(
        db, contenido, nombre=nombre, proposito="logo_aliada", usuario_id=usuario_id
    )
    clinica.logo_archivo_id = archivo.id
    db.flush()
    return clinica


def quitar_logo(db: Session, clinica: ClinicaAliada) -> ClinicaAliada:
    """La aliada queda sin logo; el fichero se conserva como constancia."""
    clinica.logo_archivo_id = None
    db.flush()
    return clinica


def logo_url(db: Session, clinica: ClinicaAliada) -> str | None:
    if clinica.logo_archivo_id is None:
        return None
    archivo = db.get(Archivo, clinica.logo_archivo_id)
    return archivos.url(archivo) if archivo else None


def de_la_portada(db: Session) -> list[tuple[ClinicaAliada, str | None]]:
    """Las aliadas que muestra la portada, en el orden de la red, con la URL de su logo."""
    clinicas = db.scalars(
        select(ClinicaAliada)
        .where(ClinicaAliada.en_portada.is_(True), ClinicaAliada.activa.is_(True))
        .order_by(ClinicaAliada.orden_portada, ClinicaAliada.nombre)
    )
    return [(c, logo_url(db, c)) for c in clinicas]


# --- 6.22 Convenios ----------------------------------------------------------------------

# Con «vigente» se remite. No se guarda: lo dice el dia de hoy.
EstadoConvenio = Literal["vigente", "futuro", "vencido", "terminado"]


def guardar_convenio(
    db: Session, convenio: ConvenioAliada, datos: dict[str, Any]
) -> ConvenioAliada:
    """Crea o corrige un convenio con lo que se manda. Lo ya remitido conserva su cobertura: la
    remision la copia al emitirse."""
    if convenio.id is not None and not convenio.activo:
        raise ReglaNegocio("Ese convenio ya terminó")
    if datos.get("plan_id") and db.get(Plan, datos["plan_id"]) is None:
        raise NoEncontrado("Plan no encontrado")
    with db.no_autoflush:
        for campo, valor in datos.items():
            setattr(convenio, campo, valor)
        desde, hasta = convenio.vigente_desde, convenio.vigente_hasta
        if hasta and hasta < desde:
            raise ReglaNegocio("La vigencia termina antes de empezar")
        for otro in db.scalars(
            select(ConvenioAliada).where(
                ConvenioAliada.clinica_id == convenio.clinica_id,
                ConvenioAliada.activo.is_(True),
                ConvenioAliada.plan_id.is_not_distinct_from(convenio.plan_id),
                or_(ConvenioAliada.vigente_hasta.is_(None), ConvenioAliada.vigente_hasta >= desde),
                true() if hasta is None else ConvenioAliada.vigente_desde <= hasta,
            )
        ):
            if otro is not convenio and _mismo_beneficio(otro, convenio):
                plan = "ese plan" if convenio.plan_id else "todos los planes"
                raise Conflicto(
                    f"Ya hay un convenio de {otro.beneficio} para {plan} en esas fechas",
                    codigo="convenio_repetido",
                )
    db.add(convenio)
    db.flush()
    return convenio


def _mismo_beneficio(uno: ConvenioAliada, otro: ConvenioAliada) -> bool:
    return uno.beneficio.strip().lower() == otro.beneficio.strip().lower()


def obtener_convenio(db: Session, clinica_id: UUID, convenio_id: UUID) -> ConvenioAliada:
    obtener_clinica(db, clinica_id)
    convenio = db.get(ConvenioAliada, convenio_id)
    if convenio is None or convenio.clinica_id != clinica_id:
        raise NoEncontrado("Convenio no encontrado")
    return convenio


def terminar_convenio(db: Session, convenio: ConvenioAliada) -> ConvenioAliada:
    """Deja de servir en este momento, tambien hoy, y no se deshace: si vuelve, se registra otro."""
    if not convenio.activo:
        raise ReglaNegocio("Ese convenio ya terminó")
    convenio.activo = False
    # El ultimo dia en que sirvio. Uno que no llego a empezar no tiene ninguno.
    empezo = convenio.vigente_desde <= hoy()
    convenio.vigente_hasta = min(convenio.vigente_hasta or hoy(), hoy()) if empezo else None
    db.flush()
    return convenio


def estado_del_convenio(convenio: ConvenioAliada) -> EstadoConvenio:
    if not convenio.activo:
        return "terminado"
    if convenio.vigente_desde > hoy():
        return "futuro"
    if convenio.vigente_hasta and convenio.vigente_hasta < hoy():
        return "vencido"
    return "vigente"


def ya_remitidos(db: Session, clinica_id: UUID) -> set[UUID]:
    """Los convenios de un aliado con los que ya se emitio alguna remision."""
    con_ellos = select(RemisionAliada.convenio_id).where(RemisionAliada.clinica_id == clinica_id)
    return set(db.scalars(con_ellos.distinct()))


def _vigente(dia: date) -> tuple[ColumnElement[bool], ...]:
    return (
        ConvenioAliada.activo.is_(True),
        ConvenioAliada.vigente_desde <= dia,
        or_(ConvenioAliada.vigente_hasta.is_(None), ConvenioAliada.vigente_hasta >= dia),
    )


def _los_que_valen(convenios: list[ConvenioAliada]) -> list[ConvenioAliada]:
    """Primero los del plan de la familia, despues los generales. El del plan sustituye al general
    del mismo beneficio."""
    del_plan = [c for c in convenios if c.plan_id is not None]
    generales = [
        c
        for c in convenios
        if c.plan_id is None and not any(_mismo_beneficio(c, p) for p in del_plan)
    ]
    return del_plan + generales


def convenios_vigentes(
    db: Session, clinica_id: UUID, plan_id: UUID | None, dia: date
) -> list[ConvenioAliada]:
    stmt = select(ConvenioAliada).where(
        ConvenioAliada.clinica_id == clinica_id,
        *_vigente(dia),
        or_(ConvenioAliada.plan_id.is_(None), ConvenioAliada.plan_id == plan_id),
    )
    return _los_que_valen(list(db.scalars(stmt)))


# --- 6.22 Remision -----------------------------------------------------------------------


def atiende(clinica: ClinicaAliada, tipo_codigo: str) -> bool:
    """6.22-08 La consulta, una clinica (como `hay_clinica_aliada`); lo demas que se remite
    (hospitalizacion, imagenes, un especialista), tambien un especialista. Nunca una peluqueria."""
    quienes_lo_hacen = {TipoAliada.CLINICA}
    if tipo_codigo == TIPO_SERVICIO_ALIADA:
        quienes_lo_hacen.add(TipoAliada.ESPECIALISTA)
    return not quienes_lo_hacen.isdisjoint(clinica.tipos)


def para_remitir(
    db: Session, ciudad: str, tipo_codigo: str, mascota_id: UUID | None = None
) -> list[tuple[ClinicaAliada, list[ConvenioAliada]]]:
    """A quien se le puede remitir algo de una familia de `ciudad`: activo, que lo atienda y con un
    convenio vigente, y cuales. Con el peludo elegido, solo los que valen para su plan, y primero el
    que se aplica si no se elige. Se ofrece todo el departamento, primero su municipio: el Valle de
    Aburra es una sola red (decidido con el usuario el 2026-12-24)."""
    vigentes = select(ConvenioAliada).where(*_vigente(hoy())).order_by(ConvenioAliada.beneficio)
    if mascota_id is not None:
        plan = contratos.plan_de_mascota(db, mascota_id)
        vigentes = vigentes.where(
            or_(ConvenioAliada.plan_id.is_(None), ConvenioAliada.plan_id == (plan and plan.id))
        )
    de_cada_uno: dict[UUID, list[ConvenioAliada]] = {}
    for convenio in db.scalars(vigentes):
        de_cada_uno.setdefault(convenio.clinica_id, []).append(convenio)
    departamento = select(Ciudad.departamento).where(Ciudad.nombre == ciudad).scalar_subquery()
    aliados = db.scalars(
        select(ClinicaAliada)
        .where(
            ClinicaAliada.ciudad.in_(
                select(Ciudad.nombre).where(Ciudad.departamento == departamento)
            ),
            ClinicaAliada.activa.is_(True),
            ClinicaAliada.id.in_(de_cada_uno),
        )
        .order_by(ClinicaAliada.ciudad != ciudad, ClinicaAliada.ciudad, ClinicaAliada.nombre)
    )
    # Sin el peludo aun no se sabe su plan: se dan todos.
    valen = _los_que_valen if mascota_id is not None else list
    return [(a, valen(de_cada_uno[a.id])) for a in aliados if atiende(a, tipo_codigo)]


def _codigo(db: Session) -> str:
    alfabeto = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"
    while True:
        codigo = "".join(secrets.choice(alfabeto) for _ in range(8))
        if not db.scalar(select(RemisionAliada.id).where(RemisionAliada.codigo == codigo)):
            return codigo


def _la_solicitud(db: Session, servicio_id: UUID, mascota: Mascota, tipo_codigo: str) -> Servicio:
    """La solicitud que se remite, bloqueada: dos personas con la misma ficha abierta no emiten dos
    remisiones, ni se emite una que la familia acaba de cancelar."""
    solicitud = db.get(Servicio, servicio_id, with_for_update=True, populate_existing=True)
    if solicitud is None:
        raise NoEncontrado("Solicitud no encontrada")
    if solicitud.estado != EstadoServicio.SOLICITADO:
        raise Conflicto("La solicitud cambió mientras la mirabas. Revisa cómo quedó.")
    if solicitud.mascota_id != mascota.id or solicitud.tipo_codigo != tipo_codigo:
        raise ReglaNegocio("La mascota o el servicio no es la de la solicitud")
    return solicitud


def emitir(
    db: Session,
    *,
    clinica_id: UUID,
    mascota_id: UUID,
    tipo_codigo: str,
    motivo: str,
    usuario_id: UUID,
    convenio_id: UUID | None = None,
    servicio_id: UUID | None = None,
    indicaciones: str | None = None,
) -> RemisionAliada:
    """Valida plan vigente, cartera al dia y beneficio disponible (las mismas reglas de
    elegibilidad que el agendamiento) y que la aliada tenga convenio vigente para el plan.
    La remision consume el cupo del beneficio como cualquier servicio: el que gasta lo que se
    remite (`tipo_codigo`). La consulta gasta la consulta medica y la cubre el plan, no el convenio
    (respuesta 68 de TIMU, unidad 72b). Con `servicio_id` se emite sobre esa solicitud, que
    conserva lo que pidio la familia y por donde; sin ella, nace el servicio (parte 4)."""

    clinica = obtener_clinica(db, clinica_id)
    if not clinica.activa:
        raise ReglaNegocio("La clinica aliada no esta activa")
    mascota = db.get(Mascota, mascota_id)
    if mascota is None:
        raise NoEncontrado("Mascota no encontrada")
    familia = db.get(Familia, mascota.familia_id)
    assert familia is not None
    tipo = servicios.tipo_servicio(db, tipo_codigo)
    if tipo.modalidad != TipoServicio.ALIADA:
        raise ReglaNegocio(f"{tipo.nombre} no se remite a una clinica aliada")
    if not atiende(clinica, tipo.codigo):
        raise ReglaNegocio(
            f"{clinica.nombre} no atiende lo que se remite: es {tipo_nombre(clinica).lower()}"
        )
    solicitud = _la_solicitud(db, servicio_id, mascota, tipo.codigo) if servicio_id else None
    elegibilidad = servicios.elegibilidad(db, familia, mascota, tipo)
    if not elegibilidad.elegible:
        raise ReglaNegocio("No se puede remitir: " + "; ".join(elegibilidad.motivos))
    # La elegibilidad ya exige que la mascota este afiliada: su plan decide el convenio.
    plan = contratos.plan_de_mascota(db, mascota.id)
    assert plan is not None

    vigentes = convenios_vigentes(db, clinica.id, plan.id, hoy())
    if convenio_id is not None:
        vigentes = [c for c in vigentes if c.id == convenio_id]
    if not vigentes:
        raise ReglaNegocio(f"{clinica.nombre} no tiene convenio vigente para el plan {plan.nombre}")
    # Tomar el primero le daba a una hospitalizacion la cobertura de la radiografia (6.22-08).
    if len(vigentes) > 1 and tipo.codigo == TIPO_SERVICIO_ALIADA:
        raise ReglaNegocio(
            f"{clinica.nombre} tiene {len(vigentes)} convenios que valen para ese plan: elige con "
            "cuál se remite"
        )
    convenio = vigentes[0]
    # Quien cubre: el convenio, lo que no es la consulta; el plan, la consulta. Un plan sin ningun
    # beneficio cargado pasa la elegibilidad (hasta la unidad 13), y no la cubre el convenio por el.
    del_plan = None
    if tipo.codigo != TIPO_SERVICIO_ALIADA:
        del_plan = next(
            (b for b in plan.beneficios if b.beneficio_codigo == tipo.beneficio_codigo), None
        )
        if del_plan is None:
            raise ReglaNegocio(
                f"No se puede remitir: el plan {plan.nombre} no incluye {tipo.nombre}"
            )

    servicio = solicitud or Servicio(
        familia_id=familia.id,
        mascota_id=mascota.id,
        tipo_codigo=tipo.codigo,
        tipo=TipoServicio.ALIADA,
        observaciones=f"Remision a {clinica.nombre}: {motivo}",
        estado=EstadoServicio.SOLICITADO,
    )
    servicio.ciudad = clinica.ciudad
    # La fecha de emision cuenta para el cupo del beneficio del periodo.
    servicio.programado_para = ahora()
    # Emitir la remision ES la autorizacion: queda registrada quien la dio.
    servicio.requiere_autorizacion = servicio.autorizado = True
    servicio.autorizado_por_id = usuario_id
    servicio.autorizado_en = ahora()
    servicio.indicaciones = indicaciones
    db.add(servicio)
    db.flush()
    servicios.cambiar_estado(db, servicio, EstadoServicio.AGENDADO, actor_id=usuario_id)

    remision = RemisionAliada(
        codigo=_codigo(db),
        clinica_id=clinica.id,
        convenio_id=convenio.id,
        familia_id=familia.id,
        mascota_id=mascota.id,
        servicio_id=servicio.id,
        motivo=motivo,
        beneficio_aplicado=del_plan.nombre if del_plan else convenio.beneficio,
        cobertura_pct=del_plan.cobertura_pct if del_plan else convenio.cobertura_pct,
        tope_cubierto=del_plan.tope_episodio if del_plan else convenio.tope_cubierto,
        vence_en=hoy() + timedelta(days=settings.REMISION_VIGENCIA_DIAS),
        emitida_por_id=usuario_id,
    )
    db.add(remision)
    db.flush()
    # Guardarla bloquea a la clinica hasta el final: si otra persona la acaba de eliminar o de
    # desactivar, aqui ya se ve, y si lo intenta ahora, espera y cuenta esta (`eliminar`).
    db.refresh(clinica)
    if not clinica.activa:
        raise ReglaNegocio("La clinica aliada no esta activa")
    return remision


def obtener_remision(db: Session, remision_id: UUID) -> RemisionAliada:
    remision = db.get(RemisionAliada, remision_id)
    if remision is None:
        raise NoEncontrado("Remision no encontrada")
    return remision


def quienes(db: Session, remisiones: list[RemisionAliada]) -> dict[UUID, dict[str, str]]:
    """El titular, la mascota y la clinica de cada remision, en tres consultas: la bandeja dice de
    quien es cada una sin pedir una familia por fila."""

    def nombres(columna_id: Any, columna: Any, ids: set[UUID]) -> dict[UUID, str]:
        if not ids:
            return {}
        return dict(
            db.execute(select(columna_id, columna).where(columna_id.in_(ids))).tuples().all()
        )

    titulares = nombres(Familia.id, Familia.titular_nombre, {r.familia_id for r in remisiones})
    mascotas = nombres(Mascota.id, Mascota.nombre, {r.mascota_id for r in remisiones})
    clinicas = nombres(ClinicaAliada.id, ClinicaAliada.nombre, {r.clinica_id for r in remisiones})
    return {
        r.id: {
            "titular": titulares.get(r.familia_id, ""),
            "mascota": mascotas.get(r.mascota_id, ""),
            "clinica": clinicas.get(r.clinica_id, ""),
        }
        for r in remisiones
    }


def para_la_familia(db: Session, servicio_ids: list[UUID]) -> dict[UUID, dict[str, Any]]:
    """6.5-10 Lo que la familia lee de su cita en una aliada, por servicio (unidad 72b, parte 4b): a
    que clinica va y hasta cuando sirve. El codigo, solo mientras la clinica lo acepta: con el plan
    en pausa queda suspendido (6.23-08), como lo ve ella (`vista_aliada`)."""
    if not servicio_ids:
        return {}
    filas = db.execute(
        select(RemisionAliada, ClinicaAliada, Servicio.estado)
        .join(ClinicaAliada, ClinicaAliada.id == RemisionAliada.clinica_id)
        .join(Servicio, Servicio.id == RemisionAliada.servicio_id)
        .where(RemisionAliada.servicio_id.in_(servicio_ids))
    ).tuples()
    salida = {}
    for r, c, estado in filas:
        if r.estado != "emitida":
            situacion = {"utilizada": "usada"}.get(r.estado, str(r.estado))
        elif estado == EstadoServicio.CANCELADO:
            # Hasta el 2026-12-21 se cancelaba sin anularla, y la clinica ya no puede reportarla.
            situacion = "anulada"
        elif r.vence_en < hoy():
            situacion = "vencida"
        elif contratos.periodo_sin_cobertura(db, r.familia_id) is not None:
            situacion = "suspendida"
        else:
            situacion = "vigente"
        salida[r.servicio_id] = {
            "situacion": situacion,
            "clinica": c.nombre,
            "direccion": direccion_completa(c),
            "telefono": c.telefonos[0]["numero"] if c.telefonos else None,
            "codigo": r.codigo if situacion == "vigente" else None,
            "emitida_en": con_zona(r.created_at).astimezone(ZONA_NEGOCIO).date(),
            "vence_en": r.vence_en,
            "fecha_atencion": r.fecha_atencion,
        }
    return salida


def tiene_portal(db: Session, remision: RemisionAliada) -> bool:
    """Si la familia vera el codigo en «Tus citas» o hay que darselo."""
    de_la_familia = select(Familia.usuario_portal_id).where(Familia.id == remision.familia_id)
    return db.scalar(de_la_familia) is not None


def recuentos(db: Session, clinica_id: UUID | None = None) -> dict[str, int]:
    """Cuantas remisiones hay en cada estado (las vistas de la bandeja) y en total."""

    stmt = select(RemisionAliada.estado, func.count()).group_by(RemisionAliada.estado)
    if clinica_id:
        stmt = stmt.where(RemisionAliada.clinica_id == clinica_id)
    por_estado = dict(db.execute(stmt).tuples().all())
    conteo = {e: por_estado.get(e, 0) for e in ("emitida", "utilizada", "anulada", "vencida")}
    return {**conteo, "todas": sum(conteo.values())}


def anular(db: Session, remision: RemisionAliada, motivo: str, usuario_id: UUID) -> RemisionAliada:
    """Libera el cupo: el servicio se cancela."""

    if remision.estado != "emitida":
        raise ReglaNegocio("Solo se anula una remision emitida y no utilizada")
    remision.estado = "anulada"
    remision.motivo_anulacion = motivo
    servicio = db.get(Servicio, remision.servicio_id)
    assert servicio is not None
    servicios.cambiar_estado(
        db, servicio, EstadoServicio.CANCELADO, f"Remision anulada: {motivo}", actor_id=usuario_id
    )
    db.flush()
    return remision


# --- 6.22 Acceso de la aliada ------------------------------------------------------------


def _de_la_clinica(db: Session, codigo: str, clinica_id: UUID) -> RemisionAliada:
    """Una remision de otra clinica da el mismo 404 que una inexistente."""
    remision = db.scalar(
        select(RemisionAliada).where(RemisionAliada.codigo == codigo.strip().upper())
    )
    if remision is None or remision.clinica_id != clinica_id:
        raise NoEncontrado("Remision no encontrada")
    return remision


def _cortar_vigencia(db: Session, de: ColumnElement[bool]) -> None:
    """Las remisiones por usar que cumplen `de` dejan de servir hoy. No se anulan: una atencion
    hecha hasta hoy y aun sin reportar se sigue pudiendo reportar y cobrar."""
    for remision in db.scalars(
        select(RemisionAliada).where(
            de, RemisionAliada.estado == "emitida", RemisionAliada.vence_en > hoy()
        )
    ):
        remision.vence_en = hoy()
    db.flush()


def cortar_vigencia_al_cancelar(db: Session, contrato: Contrato, motivo: str) -> None:
    """Sin contrato no hay cobertura: las remisiones por usar de la familia dejan de servir el
    dia en que se cancela (decidido con el usuario el 2026-11-16). Que pasa con la mora o la
    congelacion lo decide TIMU (docs/pendientes-externos.md)."""
    _cortar_vigencia(db, RemisionAliada.familia_id == contrato.familia_id)


def cortar_vigencia_al_retirar(db: Session, mascota_id: UUID, motivo: str) -> None:
    """6.22-06 El peludo que sale del contrato ya no tiene cobertura: su remision por usar deja
    de servir ese dia, como la de una familia que cancela (problema de diseno 1, unidad 5;
    provisional hasta la pregunta 6.22-06). La de los demas peludos sigue."""
    _cortar_vigencia(db, RemisionAliada.mascota_id == mascota_id)


cartera.conectar_al_cancelar("aliadas", cortar_vigencia_al_cancelar)
contratos.conectar_al_retirar("aliadas", cortar_vigencia_al_retirar)


def reportar_hasta(remision: RemisionAliada) -> date:
    """Ultimo dia en que la clinica puede reportar una atencion hecha dentro de la vigencia."""
    return remision.vence_en + timedelta(days=settings.REMISION_GRACIA_REPORTE_DIAS)


def vencer_sin_uso(db: Session) -> int:
    """6.22 Una remision sin usar pasado el plazo para reportar vence: su servicio se cancela y
    libera el cupo del beneficio. Antes quedaba agendado para siempre (encontrado el
    2026-11-16). Cada remision en su savepoint: una rara no revierte el lote."""
    limite = hoy() - timedelta(days=settings.REMISION_GRACIA_REPORTE_DIAS)
    vencidas = 0
    for remision in db.scalars(
        select(RemisionAliada).where(
            RemisionAliada.estado == "emitida", RemisionAliada.vence_en < limite
        )
    ):
        with db.begin_nested():
            remision.estado = "vencida"
            servicio = db.get(Servicio, remision.servicio_id)
            assert servicio is not None
            # Si alguien ya cerro el servicio desde Servicios, no hay nada que liberar.
            if servicio.estado not in (EstadoServicio.CANCELADO, EstadoServicio.COMPLETADO):
                servicios.cambiar_estado(
                    db, servicio, EstadoServicio.CANCELADO, "Remisión vencida sin usar"
                )
            vencidas += 1
    db.flush()
    return vencidas


def cubre(remision: RemisionAliada, valor_atencion: Decimal) -> tuple[Decimal, Decimal]:
    """Lo que cubre TIMU de una atencion (porcentaje y tope de la remision) y lo que asume la
    familia. La misma cuenta al reportar y al mostrarla antes, para que no se digan dos cifras."""
    valor = dinero(valor_atencion)
    cubierto = dinero(valor * remision.cobertura_pct / 100)
    if remision.tope_cubierto is not None:
        cubierto = min(cubierto, dinero(remision.tope_cubierto))
    return cubierto, valor - cubierto


def vista_aliada(db: Session, codigo: str, clinica_id: UUID) -> dict[str, Any]:
    """Lo minimo para atender: a quien (nombre del titular y ultimos digitos del documento
    para verificar identidad), que mascota y que cubre. Nada de contacto, direccion,
    cartera ni historia clinica. Dice si sirve y entre que fechas se puede reportar la
    atencion (sin usar, tambien vencida); si ya se uso, cuando y cuanto."""
    remision = _de_la_clinica(db, codigo, clinica_id)
    familia = db.get(Familia, remision.familia_id)
    mascota = db.get(Mascota, remision.mascota_id)
    assert familia is not None and mascota is not None
    especie = db.scalar(select(Especie.nombre).where(Especie.codigo == mascota.especie))
    emitida = con_zona(remision.created_at).astimezone(ZONA_NEGOCIO).date()
    por_vencer = remision.estado == "emitida" and remision.vence_en >= hoy()
    # Sin usar, tambien vencida (hasta `reportar_hasta`): una atencion hecha dentro de su
    # vigencia se reporta despues.
    hasta = min(remision.vence_en, hoy())
    # 6.23-08 Con el plan congelado, o en la espera para reactivar, no sirve: queda suspendida,
    # no cortada, y vuelve a servir con la cobertura hasta su vencimiento (decidido con el
    # usuario el 2026-12-05). Lo atendido antes de congelarse se sigue reportando.
    periodo = (
        contratos.periodo_sin_cobertura(db, familia.id) if remision.estado == "emitida" else None
    )
    if periodo is not None:
        hasta = min(hasta, con_zona(periodo.desde).astimezone(ZONA_NEGOCIO).date() - timedelta(1))
    vigente = por_vencer and periodo is None
    reportable = (
        remision.estado == "emitida" and hasta >= emitida and hoy() <= reportar_hasta(remision)
    )
    familia_asume = (
        remision.valor_atencion - remision.valor_cubierto
        if remision.valor_atencion is not None and remision.valor_cubierto is not None
        else None
    )
    return {
        "codigo": remision.codigo,
        "estado": remision.estado,
        "vigente": vigente,
        "vencida": remision.estado == "vencida"
        or (remision.estado == "emitida" and not por_vencer),
        "sin_cobertura": _sin_cobertura_para_la_aliada(periodo) if por_vencer else None,
        "vence_en": remision.vence_en,
        "reportar_hasta": reportar_hasta(remision) if reportable else None,
        "emitida_en": emitida,
        "atencion_desde": emitida if reportable else None,
        "atencion_hasta": hasta if reportable else None,
        "titular": familia.titular_nombre,
        "documento_ultimos": familia.documento[-4:],
        "mascota": {
            "nombre": mascota.nombre,
            "especie": mascota.especie,
            "especie_nombre": especie or mascota.especie,
            "raza": mascota.raza,
        },
        "motivo": remision.motivo,
        "beneficio": remision.beneficio_aplicado,
        "cobertura_pct": remision.cobertura_pct,
        "tope_cubierto": remision.tope_cubierto,
        "fecha_atencion": remision.fecha_atencion,
        "valor_atencion": remision.valor_atencion,
        "valor_cubierto": remision.valor_cubierto,
        "valor_familia": familia_asume,
    }


def _sin_cobertura_para_la_aliada(periodo: PeriodoSinCobertura | None) -> str | None:
    """Por que la remision no sirve ahora, dicho a la clinica sin hablar de la cartera de la
    familia (solo lo minimo para atender)."""
    if periodo is None:
        return None
    if periodo.hasta is None:
        return "El plan de la familia está en pausa: TIMU no cubre la atención mientras tanto."
    return (
        f"El plan de la familia vuelve a tener cobertura {momento_en_palabras(periodo.hasta)}: "
        "TIMU no cubre lo que se atienda hasta entonces."
    )


def cobertura_de(
    db: Session, codigo: str, clinica_id: UUID, valor_atencion: Decimal
) -> dict[str, Any]:
    """Lo que cubriria TIMU de `valor_atencion` con esta remision, antes de reportarla."""
    remision = _de_la_clinica(db, codigo, clinica_id)
    cubierto, familia = cubre(remision, valor_atencion)
    return {
        "valor_atencion": dinero(valor_atencion),
        "valor_cubierto": cubierto,
        "valor_familia": familia,
        "con_tope": remision.tope_cubierto is not None
        and cubierto == dinero(remision.tope_cubierto),
    }


def reportar_atencion(
    db: Session,
    codigo: str,
    clinica_id: UUID,
    *,
    fecha: date,
    valor_atencion: Decimal,
    resumen: str,
    usuario_id: UUID,
) -> RemisionAliada:
    """La aliada reporta la atencion: se calcula lo cubierto (el porcentaje y el tope con que se
    emitio la remision) y el servicio se completa."""

    remision = _de_la_clinica(db, codigo, clinica_id)
    if remision.estado == "vencida":
        raise ReglaNegocio("La remision vencio sin usarse: paso el plazo para reportar la atencion")
    if remision.estado != "emitida":
        raise ReglaNegocio("La remision ya fue utilizada o anulada")
    # El plazo vale aunque el proceso diario aun no la haya pasado a vencida.
    if hoy() > reportar_hasta(remision):
        raise ReglaNegocio("La remision vencio sin usarse: paso el plazo para reportar la atencion")
    if fecha > hoy():
        raise ReglaNegocio("La fecha de atencion no puede ser futura")
    emitida = con_zona(remision.created_at).astimezone(ZONA_NEGOCIO).date()
    if fecha > remision.vence_en or fecha < emitida:
        raise ReglaNegocio("La atencion esta fuera de la vigencia de la remision")
    if contratos.dia_sin_cobertura(db, remision.familia_id, fecha):
        raise ReglaNegocio(
            "El plan de la familia no tenia cobertura ese dia: TIMU no cubre esa atencion"
        )
    cubierto, _ = cubre(remision, valor_atencion)
    remision.estado = "utilizada"
    remision.fecha_atencion = fecha
    remision.valor_atencion = dinero(valor_atencion)
    remision.valor_cubierto = cubierto
    remision.resumen_atencion = resumen
    remision.reportada_por_id = usuario_id
    remision.reportada_en = ahora()
    servicio = db.get(Servicio, remision.servicio_id)
    assert servicio is not None
    servicios.cambiar_estado(db, servicio, EstadoServicio.EN_ATENCION, actor_id=usuario_id)
    servicios.cambiar_estado(db, servicio, EstadoServicio.COMPLETADO, actor_id=usuario_id)
    db.flush()
    return remision


def mi_clinica(db: Session, clinica_id: UUID) -> ClinicaAliada:
    """La clinica de quien ingresa: el espacio de la aliada dice en cual esta."""
    return obtener_clinica(db, clinica_id)


def atendidas(db: Session, clinica_id: UUID, desde: date, hasta: date) -> dict[str, Any]:
    """Lo que la clinica reporto en el periodo, de lo mas reciente a lo mas antiguo, con lo
    que cubrio TIMU y lo que asumieron las familias: lo mismo que suma la liquidacion."""
    if hasta < desde:
        raise ReglaNegocio("El periodo termina antes de empezar")
    filas = db.execute(
        select(RemisionAliada, Familia.titular_nombre, Mascota.nombre)
        .join(Familia, Familia.id == RemisionAliada.familia_id)
        .join(Mascota, Mascota.id == RemisionAliada.mascota_id)
        .where(
            RemisionAliada.clinica_id == clinica_id,
            RemisionAliada.estado == "utilizada",
            RemisionAliada.fecha_atencion >= desde,
            RemisionAliada.fecha_atencion <= hasta,
        )
        .order_by(RemisionAliada.fecha_atencion.desc(), RemisionAliada.id.desc())
    ).tuples()
    items = []
    for remision, titular, mascota in filas:
        assert remision.valor_atencion is not None and remision.valor_cubierto is not None
        items.append(
            {
                "codigo": remision.codigo,
                "fecha_atencion": remision.fecha_atencion,
                "titular": titular,
                "mascota": mascota,
                "motivo": remision.motivo,
                "beneficio": remision.beneficio_aplicado,
                "valor_atencion": remision.valor_atencion,
                "valor_cubierto": remision.valor_cubierto,
                "valor_familia": remision.valor_atencion - remision.valor_cubierto,
            }
        )
    return {
        "desde": desde,
        "hasta": hasta,
        "atenciones": len(items),
        "valor_atenciones": dinero(sum((i["valor_atencion"] for i in items), Decimal(0))),
        "valor_cubierto": dinero(sum((i["valor_cubierto"] for i in items), Decimal(0))),
        "valor_familias": dinero(sum((i["valor_familia"] for i in items), Decimal(0))),
        "items": items,
    }


# --- 6.22 Liquidacion --------------------------------------------------------------------


def liquidacion(
    db: Session, desde: date, hasta: date, clinica_id: UUID | None = None
) -> list[dict[str, Any]]:
    """Por aliada: atenciones del periodo, valor facturado, valor cubierto por TIMU (el
    saldo a pagar) y lo que asume la familia."""
    if hasta < desde:
        raise ReglaNegocio("El periodo termina antes de empezar")
    stmt = (
        select(RemisionAliada, ClinicaAliada)
        .join(ClinicaAliada, ClinicaAliada.id == RemisionAliada.clinica_id)
        .where(
            RemisionAliada.estado == "utilizada",
            RemisionAliada.fecha_atencion >= desde,
            RemisionAliada.fecha_atencion <= hasta,
        )
        .order_by(ClinicaAliada.nombre, RemisionAliada.fecha_atencion)
    )
    if clinica_id:
        stmt = stmt.where(RemisionAliada.clinica_id == clinica_id)
    resumen: dict[UUID, dict[str, Any]] = {}
    for remision, clinica in db.execute(stmt).tuples():
        fila = resumen.setdefault(
            clinica.id,
            {
                "clinica_id": clinica.id,
                "clinica": clinica.nombre,
                "nit": clinica.nit,
                "atenciones": 0,
                "valor_atenciones": dinero(0),
                "valor_cubierto": dinero(0),
                "valor_familias": dinero(0),
                "detalle": [],
            },
        )
        valor = dinero(remision.valor_atencion)
        cubierto = dinero(remision.valor_cubierto)
        fila["atenciones"] += 1
        fila["valor_atenciones"] += valor
        fila["valor_cubierto"] += cubierto
        fila["valor_familias"] += valor - cubierto
        fila["detalle"].append(
            {
                "codigo": remision.codigo,
                "fecha_atencion": remision.fecha_atencion,
                "beneficio": remision.beneficio_aplicado,
                "valor_atencion": valor,
                "valor_cubierto": cubierto,
            }
        )
    for fila in resumen.values():
        fila["saldo_a_pagar"] = fila["valor_cubierto"]
    return list(resumen.values())
