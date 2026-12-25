"""Portal de familias (F3-POR): todo parte de la familia del usuario conectado
(Seccion 14), asi que una familia nunca puede pedir datos de otra."""

from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, File, Response, UploadFile, status
from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator

from app.api.deps import CurrentUser, DbSession, FamiliaActual
from app.core.enums import EstadoAltaPeludo, EstadoPago, Periodicidad, TipoServicio
from app.core.errores import NoEncontrado, ReglaNegocio
from app.core.validaciones import TelefonoCO
from app.modules.afiliaciones import altas, linea, registro
from app.modules.afiliaciones.schemas import LineaFamiliaRead
from app.modules.aliadas import service as aliadas
from app.modules.archivos import service as archivos
from app.modules.archivos.models import Archivo
from app.modules.cartera import contratos
from app.modules.cartera import service as cartera
from app.modules.cartera.schemas import EstadoCuenta
from app.modules.clinica import service as clinica
from app.modules.documentos import service as documentos
from app.modules.documentos.service import DocumentoRead
from app.modules.familias import service as familias
from app.modules.familias.models import Familia
from app.modules.familias.schemas import FamiliaRead, MascotaAlta, MascotaRead
from app.modules.planes import service as planes
from app.modules.planes.schemas import PlanPublico
from app.modules.portal import service
from app.modules.preventivos import service as preventivos
from app.modules.servicios.models import Servicio
from app.modules.servicios.service import NoElegible, faltan_autorizaciones

router = APIRouter(prefix="/portal", tags=["portal"])


class DatosFamiliaIn(BaseModel):
    """Lo que la familia puede actualizar sola. Documento, estado y plan, no."""

    email: EmailStr | None = None
    telefono: TelefonoCO | None = None
    direccion: str | None = Field(default=None, max_length=255)
    barrio: str | None = Field(default=None, min_length=2, max_length=120)
    complemento: str | None = Field(default=None, max_length=255)
    ciudad: str | None = Field(default=None, max_length=80)


class ServicioPortalIn(BaseModel):
    mascota_id: UUID
    tipo_codigo: str
    inicio: datetime
    observaciones: str | None = Field(default=None, max_length=1000)


class SolicitudPortalIn(BaseModel):
    mascota_id: UUID
    tipo_codigo: str
    observaciones: str | None = Field(default=None, max_length=1000)
    fecha: date | None = Field(
        default=None, description="El dia que eligio, si ese dia no se podia agendar"
    )


class ElegibilidadPortal(BaseModel):
    """Si la familia puede agendar ese servicio para ese peludo ese dia y, si no, por que, con sus
    palabras, y si puede pedir que TIMU lo revise (unidad 8c)."""

    elegible: bool
    motivos: list[str]
    desde: date | None = Field(
        description="El primer dia con horarios en que si se podria; vacio si no lo hay"
    )
    puede_pedir: bool
    # Ya hay una solicitud abierta del mismo peludo y servicio: no se pide otra.
    ya_pedida: bool
    si_antes: str | None = Field(
        default=None, description="En carencia, lo que puede hacer si no puede esperar"
    )


class CambioPortal(BaseModel):
    """Si la familia puede cambiar su cita a un dia y, si no, por que y desde cual si."""

    puede: bool
    motivo: str | None
    desde: date | None


class ReprogramacionIn(BaseModel):
    inicio: datetime
    motivo: str = Field(min_length=3, max_length=255)


class CancelacionIn(BaseModel):
    motivo: str = Field(min_length=3, max_length=255)
    # El estado que vio la familia: si TIMU agendo su solicitud con el modal abierto, el boton de
    # cancelar la solicitud no cancela la cita (unidad 8d-3, IF-6).
    estado: str = Field(min_length=1, max_length=40)


class ConfirmacionIn(BaseModel):
    # La fecha que vio la familia: si TIMU la movio con la pagina abierta, no confirma la otra.
    programado_para: datetime


class PreventivoPorAgendar(BaseModel):
    """DEU-3 Un preventivo de la familia que espera su visita, dicho como en la bandeja."""

    id: UUID
    mascota_id: UUID
    mascota_nombre: str
    nombre: str = Field(description="«Antirrabica canina, refuerzo»")
    fecha_programada: date
    vencido: bool
    tipo_servicio_codigo: str


class VisitaPreventivoIn(BaseModel):
    inicio: datetime
    observaciones: str | None = Field(default=None, max_length=1000)


class RemisionPortal(BaseModel):
    """La cita en una clinica aliada (unidad 72b): adonde va la familia y hasta cuando."""

    # Suspendida: el plan esta sin cobertura y la clinica no la recibe hasta que vuelva.
    situacion: Literal["vigente", "suspendida", "vencida", "usada", "anulada"]
    clinica: str
    direccion: str | None
    telefono: str | None
    # Solo mientras la clinica lo acepta.
    codigo: str | None
    emitida_en: date
    vence_en: date
    fecha_atencion: date | None


class ServicioPortalRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    mascota_id: UUID | None
    tipo_codigo: str
    estado: str
    programado_para: datetime | None
    termina_en: datetime | None
    # Lo que la familia puede hacer sola con la cita (`service.que_puede`): el portal no copia
    # las reglas del backend.
    puede_cambiar: bool = False
    puede_cancelar: bool = False
    # 6.5-13 Si puede confirmarla: en la clinica desde que se programa, en casa con su ruta.
    puede_confirmar: bool = False
    # Entre que horas llega TIMU y quien va, en casa y con ruta (unidad 9c).
    llegada_desde: datetime | None = None
    llegada_hasta: datetime | None = None
    atiende_nombre: str | None = None
    # Lo que TIMU le pide para su cita, escrito para ella (no son las observaciones).
    indicaciones: str | None = None
    sin_cambios: str | None = Field(default=None, description="Por que no se puede, en palabras")
    # Las autorizaciones que le faltan (unidad 7c): la de la familia se la pide el portal.
    falta_autorizacion: list[Literal["profesional", "familia"]] = []
    # Solo en el listado: lo remitido a una clinica aliada, que no tiene fecha de TIMU.
    remision: RemisionPortal | None = None

    @model_validator(mode="before")
    @classmethod
    def _que_puede(cls, servicio: Any) -> Any:
        if isinstance(servicio, Servicio):
            campos = {c: getattr(servicio, c) for c in _CAMPOS_CITA}
            if servicio.tipo == TipoServicio.ALIADA:
                # Guarda cuando se emitio la remision, que no es cuando atienden a la familia.
                campos["programado_para"] = campos["termina_en"] = None
            return {
                **campos,
                **service.que_puede(servicio),
                "puede_confirmar": service.puede_confirmar(servicio),
                **service.su_visita(servicio),
                "falta_autorizacion": faltan_autorizaciones(servicio),
            }
        return servicio


_CAMPOS_CITA = (
    "id",
    "mascota_id",
    "tipo_codigo",
    "estado",
    "programado_para",
    "termina_en",
    "indicaciones",
)


class PagoIn(BaseModel):
    cuota_id: UUID | None = None


class PagoPortalRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    referencia_externa: str
    valor: Decimal
    estado: str
    fecha_pago: datetime | None
    created_at: datetime


class InicioPago(BaseModel):
    pago: PagoPortalRead
    enlace_pago: str


class SolicitudVirtualIn(BaseModel):
    mascota_id: UUID
    motivo: str = Field(min_length=5, max_length=4000)


# --- Seccion 14 Datos, plan y estado de cuenta -------------------------------------------------


@router.get("/mi-familia", response_model=FamiliaRead)
async def mi_familia(familia: FamiliaActual) -> Familia:
    return familia


@router.patch("/mi-familia", response_model=FamiliaRead)
async def actualizar_datos(db: DbSession, familia: FamiliaActual, data: DatosFamiliaIn) -> Familia:
    """6.1 Contacto y direccion, validados y auditados."""
    return await db.run_sync(service.actualizar_datos, familia, data.model_dump(exclude_unset=True))


@router.get("/plan")
async def plan(db: DbSession, familia: FamiliaActual) -> dict[str, Any]:
    return await db.run_sync(service.plan, familia)


@router.get("/linea", response_model=LineaFamiliaRead)
async def linea_propia(db: DbSession, familia: FamiliaActual) -> LineaFamiliaRead:
    """R3-POR-01 La linea de la familia, la misma que ve el equipo: el inicio del portal la
    abre en hoy."""
    return (await db.run_sync(linea.leer, [familia.id]))[0]


@router.get("/contrato")
async def contrato(db: DbSession, familia: FamiliaActual) -> dict[str, str]:
    """6.12 PDF del contrato vigente de la familia."""

    vigente = await db.run_sync(contratos.contrato_vigente, familia.id)
    if vigente is None:
        raise NoEncontrado("La familia no tiene contrato vigente")
    return await db.run_sync(cartera.url_documento, vigente)


@router.get("/documentos", response_model=list[DocumentoRead])
async def mis_documentos(
    db: DbSession, familia: FamiliaActual, mascota_id: UUID | None = None
) -> Any:
    """6.1 Sus contratos, sus carnets y los documentos que el equipo marco visibles."""
    return await db.run_sync(
        lambda s: documentos.listar(s, familia, mascota_id=mascota_id, para_familia=True)
    )


@router.get("/estado-cuenta", response_model=EstadoCuenta)
async def estado_cuenta(db: DbSession, familia: FamiliaActual) -> Any:
    """6.2 La misma consulta del panel, siempre sobre la familia conectada."""
    return await db.run_sync(cartera.estado_cuenta, familia.id)


# --- 6.1 Fotos de sus mascotas ----------------------------------------------------------------


@router.put("/mascotas/{mascota_id}/foto", response_model=MascotaRead)
async def subir_foto(
    db: DbSession,
    familia: FamiliaActual,
    usuario: CurrentUser,
    mascota_id: UUID,
    foto: Annotated[UploadFile, File(description="JPG, PNG o WEBP de hasta 5 MB")],
) -> MascotaRead:
    """Lo unico de sus mascotas que la familia cambia: la foto."""
    mascota = await db.run_sync(familias.mascota_de_la_familia, familia, mascota_id)
    contenido = await archivos.leer(foto, "foto_mascota")
    mascota = await db.run_sync(familias.subir_foto, mascota, contenido, foto.filename, usuario.id)
    return await db.run_sync(familias.mascota_read, mascota)


@router.delete("/mascotas/{mascota_id}/foto", response_model=MascotaRead)
async def quitar_foto(db: DbSession, familia: FamiliaActual, mascota_id: UUID) -> MascotaRead:
    mascota = await db.run_sync(familias.mascota_de_la_familia, familia, mascota_id)
    mascota = await db.run_sync(familias.quitar_foto, mascota)
    return await db.run_sync(familias.mascota_read, mascota)


# --- Seccion 14 Historia clinica y carnet -------------------------------------------------


@router.get("/mascotas/{mascota_id}/historia")
async def historia(db: DbSession, familia: FamiliaActual, mascota_id: UUID) -> list[dict[str, Any]]:
    """Solo lectura, solo lo firmado y sin las notas internas del equipo medico."""
    return await db.run_sync(service.historia, familia, mascota_id)


@router.get("/historias/{historia_id}/adjuntos")
async def adjuntos(
    db: DbSession, familia: FamiliaActual, historia_id: UUID
) -> list[dict[str, Any]]:
    filas = await db.run_sync(service.adjuntos, familia, historia_id)
    return [{"id": a.id, "nombre": a.nombre_archivo, "descripcion": a.descripcion} for a in filas]


@router.get("/adjuntos/{adjunto_id}/url")
async def url_adjunto(db: DbSession, familia: FamiliaActual, adjunto_id: UUID) -> dict[str, str]:
    return await db.run_sync(service.url_adjunto, familia, adjunto_id)


@router.get("/mascotas/{mascota_id}/carnet")
async def carnet(db: DbSession, familia: FamiliaActual, mascota_id: UUID) -> dict[str, Any]:
    mascota = await db.run_sync(service.mascota_propia, familia, mascota_id)
    return await db.run_sync(preventivos.carnet, mascota.id)


@router.post("/mascotas/{mascota_id}/carnet/pdf", status_code=status.HTTP_201_CREATED)
async def carnet_pdf(db: DbSession, familia: FamiliaActual, mascota_id: UUID) -> dict[str, str]:
    mascota = await db.run_sync(service.mascota_propia, familia, mascota_id)
    registro = await db.run_sync(preventivos.emitir_carnet, mascota.id, familia.usuario_portal_id)
    archivo = await db.get(Archivo, registro.archivo_id)
    assert archivo is not None
    return {"codigo": registro.codigo, "url": archivos.url(archivo)}


# --- Seccion 14 Autogestion de servicios -------------------------------------------------------


@router.get("/disponibilidad")
async def disponibilidad(
    db: DbSession, familia: FamiliaActual, fecha: date, tipo_codigo: str
) -> list[dict[str, Any]]:
    cupos = await db.run_sync(service.disponibilidad, familia, fecha, tipo_codigo)
    return [
        {"inicio": c.inicio, "fin": c.fin, "disponibles": c.disponibles}
        for c in cupos
        if c.disponibles > 0
    ]


@router.get("/elegibilidad", response_model=ElegibilidadPortal)
async def elegibilidad(
    db: DbSession,
    familia: FamiliaActual,
    mascota_id: UUID,
    tipo_codigo: str,
    fecha: date | None = None,
) -> dict[str, Any]:
    """6.5-03 Al elegir peludo y servicio, y con cada dia (problemas de diseno 12 y 14)."""
    return await db.run_sync(service.elegibilidad, familia, mascota_id, tipo_codigo, fecha)


@router.get("/servicios", response_model=list[ServicioPortalRead])
async def servicios(
    db: DbSession, familia: FamiliaActual, incluir_pasados: bool = False
) -> list[ServicioPortalRead]:
    lista = await db.run_sync(service.servicios_de, familia, incluir_pasados)
    remitidos = [s.id for s in lista if s.tipo == TipoServicio.ALIADA]
    remisiones = await db.run_sync(aliadas.para_la_familia, remitidos)
    return [
        ServicioPortalRead.model_validate(
            {**ServicioPortalRead.model_validate(s).model_dump(), "remision": remisiones.get(s.id)}
        )
        for s in lista
    ]


@router.post("/servicios", response_model=ServicioPortalRead, status_code=status.HTTP_201_CREATED)
async def agendar(db: DbSession, familia: FamiliaActual, data: ServicioPortalIn) -> Servicio:
    try:
        return await db.run_sync(
            lambda s: service.agendar(
                s,
                familia,
                mascota_id=data.mascota_id,
                tipo_codigo=data.tipo_codigo,
                inicio=data.inicio,
                observaciones=data.observaciones,
            )
        )
    except NoElegible as e:
        # La familia lee el porque con sus palabras, no con las del equipo (unidad 8c).
        raise ReglaNegocio(e.para_la_familia) from e


@router.post("/solicitudes", response_model=ServicioPortalRead, status_code=status.HTTP_201_CREATED)
async def solicitar(db: DbSession, familia: FamiliaActual, data: SolicitudPortalIn) -> Servicio:
    """6.5-03 «Pedir que TIMU lo revise»: la solicitud sin fecha (problema de diseno 14)."""
    return await db.run_sync(
        lambda s: service.solicitar(
            s,
            familia,
            mascota_id=data.mascota_id,
            tipo_codigo=data.tipo_codigo,
            observaciones=data.observaciones,
            fecha=data.fecha,
        )
    )


@router.get("/servicios/{servicio_id}/reprogramacion", response_model=CambioPortal)
async def al_reprogramar(
    db: DbSession, familia: FamiliaActual, servicio_id: UUID, fecha: date
) -> dict[str, Any]:
    """6.5-06 Antes de cambiar la fecha, si ese dia se puede."""
    return await db.run_sync(service.al_reprogramar, familia, servicio_id, fecha)


@router.post("/servicios/{servicio_id}/reprogramacion", response_model=ServicioPortalRead)
async def reprogramar(
    db: DbSession, familia: FamiliaActual, servicio_id: UUID, data: ReprogramacionIn
) -> Servicio:
    try:
        return await db.run_sync(
            service.reprogramar, familia, servicio_id, data.inicio, data.motivo
        )
    except NoElegible as e:
        raise ReglaNegocio(e.para_la_familia) from e


@router.post("/servicios/{servicio_id}/confirmacion", response_model=ServicioPortalRead)
async def confirmar(
    db: DbSession, familia: FamiliaActual, servicio_id: UUID, data: ConfirmacionIn
) -> Servicio:
    """6.5-13 «Confirmar cita» (unidad 9b)."""
    return await db.run_sync(service.confirmar, familia, servicio_id, data.programado_para)


@router.post("/servicios/{servicio_id}/cancelacion", response_model=ServicioPortalRead)
async def cancelar(
    db: DbSession, familia: FamiliaActual, servicio_id: UUID, data: CancelacionIn
) -> Servicio:
    return await db.run_sync(service.cancelar, familia, servicio_id, data.motivo, data.estado)


@router.get("/preventivos", response_model=list[PreventivoPorAgendar])
async def preventivos_por_agendar(db: DbSession, familia: FamiliaActual) -> list[dict[str, Any]]:
    """DEU-3 Lo que la familia puede agendar de sus preventivos: uno por visita."""
    return await db.run_sync(preventivos.por_agendar_de_familia, familia.id)


@router.post(
    "/preventivos/{evento_id}/visita",
    response_model=ServicioPortalRead,
    status_code=status.HTTP_201_CREATED,
)
async def agendar_preventivo(
    db: DbSession,
    familia: FamiliaActual,
    usuario: CurrentUser,
    evento_id: UUID,
    data: VisitaPreventivoIn,
) -> Servicio:
    """DEU-3 La visita de un preventivo concreto: al completarse, lo aplica."""
    try:
        evento = await db.run_sync(
            preventivos.agendar_desde_el_portal,
            familia.id,
            evento_id,
            data.inicio,
            data.observaciones,
            usuario.id,
        )
    except NoElegible as e:
        raise ReglaNegocio(e.para_la_familia) from e
    servicio = await db.get(Servicio, evento.servicio_id)
    if servicio is None:
        raise NoEncontrado("Visita no encontrada")
    return servicio


@router.post("/orientacion-virtual", status_code=status.HTTP_201_CREATED)
async def orientacion_virtual(
    db: DbSession, familia: FamiliaActual, data: SolicitudVirtualIn
) -> dict[str, Any]:
    """6.17 La consulta entra a la cola del equipo medico."""

    mascota = await db.run_sync(service.mascota_propia, familia, data.mascota_id)
    solicitud = await db.run_sync(
        lambda s: clinica.solicitar_virtual(s, mascota.id, data.motivo, canal="portal")
    )
    return {"id": solicitud.id, "estado": solicitud.estado}


# --- Seccion 14 Pagos en linea -----------------------------------------------------------------


@router.get("/pagos", response_model=list[PagoPortalRead])
async def pagos(db: DbSession, familia: FamiliaActual) -> list[Any]:
    return await db.run_sync(service.pagos, familia)


@router.post("/pagos", response_model=InicioPago, status_code=status.HTTP_201_CREATED)
async def pagar(db: DbSession, familia: FamiliaActual, data: PagoIn) -> InicioPago:
    """Devuelve el enlace de pago; al aprobarse, el webhook aplica el pago y actualiza el
    estado de la familia."""
    pago, enlace = await db.run_sync(service.iniciar_pago, familia, data.cuota_id)
    return InicioPago(pago=PagoPortalRead.model_validate(pago), enlace_pago=enlace)


@router.get("/pagos/{pago_id}/comprobante", response_class=Response)
async def comprobante(db: DbSession, familia: FamiliaActual, pago_id: UUID) -> Response:
    """PDF del pago aprobado, para descargar."""
    contenido = await db.run_sync(service.comprobante, familia, pago_id)
    return Response(
        contenido,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="comprobante-{pago_id}.pdf"',
            "Cache-Control": "private, no-store",
        },
    )


# --- 6.1 Agregar un peludo con el contrato vigente --------------------------------------------


class CotizacionAltaIn(BaseModel):
    especie: str = Field(max_length=40)
    plan_id: UUID


class CotizacionAltaRead(BaseModel):
    """Lo que cobra el contrato desde la siguiente cuota y lo que se paga hoy por lo que queda
    del periodo en curso con esa tarifa."""

    periodicidad: Periodicidad
    valor_periodo_actual: Decimal
    valor_periodo_nuevo: Decimal
    valor_ajuste: Decimal
    hasta: date
    cuotas_adelantadas: int = Field(
        description="Cuotas siguientes ya emitidas con el valor anterior: el ajuste las incluye"
    )


class PeludoNuevoIn(MascotaAlta):
    plan_id: UUID


class AltaIniciada(BaseModel):
    alta_id: UUID
    valor: Decimal
    enlace_pago: str


class AltaPeludoRead(BaseModel):
    id: UUID
    nombre: str
    especie: str
    plan_id: UUID
    valor_ajuste: Decimal
    valor_periodo_nuevo: Decimal
    estado: EstadoAltaPeludo
    estado_pago: EstadoPago | None
    created_at: datetime


@router.get("/peludos/planes", response_model=list[PlanPublico])
async def planes_para_alta(db: DbSession, familia: FamiliaActual) -> Any:
    """Los planes que se venden en la ciudad de la familia."""
    return await db.run_sync(lambda s: planes.publicos(s, registro.planes_en(s, familia.ciudad)))


@router.post("/peludos/cotizacion", response_model=CotizacionAltaRead)
async def cotizar_alta(
    db: DbSession, familia: FamiliaActual, data: CotizacionAltaIn
) -> altas.Cotizacion:
    return await db.run_sync(altas.cotizar, familia, data.especie, data.plan_id)


@router.post("/peludos", response_model=AltaIniciada, status_code=status.HTTP_201_CREATED)
async def agregar_peludo(
    db: DbSession, familia: FamiliaActual, data: PeludoNuevoIn
) -> AltaIniciada:
    """Guarda la ficha y el plan y devuelve el enlace para pagar lo que queda del periodo en
    curso. El peludo entra al contrato cuando la pasarela aprueba el pago."""
    datos = MascotaAlta.model_validate(data.model_dump(exclude={"plan_id"}))
    alta, enlace = await db.run_sync(altas.iniciar, familia, datos, data.plan_id)
    return AltaIniciada(alta_id=alta.id, valor=alta.valor_ajuste, enlace_pago=enlace)


@router.get("/peludos/altas", response_model=list[AltaPeludoRead])
async def altas_de_peludos(db: DbSession, familia: FamiliaActual) -> list[AltaPeludoRead]:
    filas = await db.run_sync(altas.listar, familia.id)
    return [
        AltaPeludoRead(
            id=alta.id,
            nombre=alta.nombre,
            especie=alta.especie,
            plan_id=alta.plan_id,
            valor_ajuste=alta.valor_ajuste,
            valor_periodo_nuevo=alta.valor_periodo_nuevo,
            estado=EstadoAltaPeludo(alta.estado),
            estado_pago=EstadoPago(estado_pago) if estado_pago else None,
            created_at=alta.created_at,
        )
        for alta, estado_pago in filas
    ]
