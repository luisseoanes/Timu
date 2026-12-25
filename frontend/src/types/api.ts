// Generado por backend/scripts/generar_tipos_frontend.py desde el OpenAPI.
// No editar a mano: si cambia un schema de Pydantic, se regenera en el mismo cambio.
// Los decimales llegan como string en JSON; se formatean con lib/formato.ts.

export type Rol = 'admin' | 'gerencia' | 'comercial' | 'atencion_cliente' | 'administracion' | 'medico' | 'auxiliar' | 'familia' | 'aliada'

export type EstadoAfiliacion = 'prospecto' | 'activa' | 'en_mora' | 'congelada' | 'cancelada'

export type LineaWhatsApp = 'atencion' | 'comercial'

export type ModoAtencion = 'a_domicilio' | 'zona_centrica' | 'sin_domicilio'

export type EstadoServicio = 'solicitado' | 'agendado' | 'en_ruta' | 'en_atencion' | 'completado' | 'pendiente_autorizacion' | 'reprogramado' | 'cancelado' | 'autorizado' | 'confirmado' | 'no_autorizado'

export type TipoDocumento = 'CC' | 'CE' | 'TI' | 'PA' | 'PPT' | 'NIT'

export type CategoriaDocumento = 'identificacion' | 'examen_externo' | 'otro'

export interface MascotaRead {
  nombre: string
  especie: string
  raza?: string | null
  sexo?: 'macho' | 'hembra' | null
  fecha_nacimiento?: string | null
  peso_kg?: number | null
  esterilizada?: boolean | null
  id: string
  familia_id: string
  activa: boolean
  motivo_baja?: string | null
  foto_url?: string | null
}

export interface ContactoRead {
  id: string
  posicion: number
  nombre: string
  telefono: string
  relacion?: string | null
  email?: string | null
}

export interface DocumentoRead {
  archivo_id: string
  documento_id?: string | null
  origen: 'subido' | 'contrato' | 'carnet' | 'adjunto_clinico' | 'formula'
  categoria?: CategoriaDocumento | null
  descripcion?: string | null
  mascota_id?: string | null
  nombre: string
  content_type: string
  tamano_bytes: number
  visible_familia: boolean
  creado_en: string
  url?: string | null
}

export interface FamiliaRead {
  titular_nombre: string
  tipo_documento?: TipoDocumento
  documento: string
  email?: string | null
  telefono: string
  ciudad: string
  barrio: string
  direccion?: string | null
  complemento?: string | null
  notas?: string | null
  id: string
  estado: EstadoAfiliacion
  latitud: number | null
  longitud: number | null
  geo_precision: string | null
  origen: string
  dada_de_baja_en: string | null
  motivo_baja: string | null
  por_aprobar_desde?: string | null
  cobertura_vuelve?: string | null
  usuario_portal_id: string | null
  mascotas?: MascotaRead[]
  contactos?: ContactoRead[]
}

export interface FamiliaParaSuprimir {
  id: string
  titular_nombre: string
  mascotas: number
  estado: EstadoAfiliacion
  anonimizada: boolean
  con_contrato_vigente: boolean
}

export interface PlantillaFaltante {
  codigo: string
  titulo: string
  reglas: string[]
  usos: string[]
  registrada: boolean
}

export interface CambioHistorial {
  fecha: string
  accion: string
  usuario_id: string | null
  cambios: Record<string, unknown>
}

export interface UsuarioRead {
  id: string
  email: string | null
  telefono: string | null
  nombre: string
  rol: Rol
  perfiles: Rol[]
  activo: boolean
  clinica_aliada_id?: string | null
}

export interface MiembroEquipo {
  id: string
  nombre: string
  rol: Rol
  perfiles: Rol[]
}

export interface EstadoEnlace {
  estado: 'vigente' | 'usado' | 'vencido' | 'invalido'
  proposito?: 'recuperacion' | 'activacion' | null
  nombre?: string | null
  expira_en?: string | null
}

export interface CiudadRead {
  codigo: string
  nombre: string
  departamento: string
  latitud: number | null
  longitud: number | null
  activa: boolean
  modo_atencion: ModoAtencion
  a_la_clinica: boolean
}

export interface ModoCambiado {
  ciudad: CiudadRead
  visitas_en_casa_agendadas: number
}

export interface AtencionEnCasa {
  ciudad: string
  modo_atencion: ModoAtencion
  texto: string
}

export interface EspecieRead {
  codigo: string
  nombre: string
  activa: boolean
}

export interface CampoOpcional {
  campo: string
  nombre: string
  numerico?: boolean
}

export interface PasoTipoRead {
  codigo: string
  nombre: string
  obligatorio?: boolean
  campos?: string[]
  opcionales?: CampoOpcional[]
  lo_registra_la_consulta: boolean
}

export interface TipoBeneficioRead {
  codigo: string
  nombre: string
}

export interface TipoServicioRead {
  codigo: string
  nombre: string
  modalidad: string
  duracion_min: number
  beneficio_codigo: string
  requiere_autorizacion: boolean
  autorizacion_familia: boolean
  activo: boolean
  pasos?: PasoTipoRead[]
}

export interface EsquemaPreventivoRead {
  codigo: string
  especie_codigo: string
  tipo: string
  nombre: string
  edad_minima_semanas: number
  dosis_iniciales: number
  intervalo_inicial_dias: number
  intervalo_refuerzo_dias: number | null
  requiere_autorizacion: boolean
  activo: boolean
}

export type Periodicidad = 'mensual' | 'trimestral' | 'semestral' | 'anual'

export type ColorPlan = 'verde' | 'naranja' | 'azul'

export interface EstacionRead {
  tipo: 'cuota' | 'preventivo' | 'servicio'
  referencia_id: string
  fecha: string
  estado: 'hecha' | 'vencida' | 'proxima' | 'futura'
  titulo: string
  mascota: string | null
  mascota_id: string | null
}

export interface PlanDeFamiliaRead {
  plan_id: string
  nombre: string
  color: ColorPlan
  mascotas: string[]
}

export interface LineaFamiliaRead {
  familia_id: string
  planes: PlanDeFamiliaRead[]
  estaciones: EstacionRead[]
}

export type EstadoPago = 'pendiente' | 'aprobado' | 'rechazado' | 'reversado' | 'anulado'

export interface TarifaRead {
  peludos: number
  valor: string
}

export interface TarifaPeriodicidadRead {
  periodicidad: Periodicidad
  valor: string
}

export interface PlanRead {
  id: string
  codigo: string
  nombre: string
  descripcion: string | null
  ciudades: string[]
  tarifas: TarifaRead[]
  tarifas_periodicidad: TarifaPeriodicidadRead[]
  especies: string[]
  activo: boolean
  color: ColorPlan
  carencia: string | null
  exclusiones: string | null
  terminos_url: string | null
  beneficios: BeneficioRead[]
  adicionales: AdicionalRead[]
}

export interface CotizacionRead {
  periodicidad: Periodicidad
  meses: number
  tarifa_de: number
  peludos: PeludoCotizadoRead[]
  valor_mensual: string
  valor_periodo: string
  descuento: boolean
  ahorro: string
}

export interface PeludoCotizadoRead {
  especie: string
  plan_id: string
  plan_nombre: string
  valor_mensual: string
}

export interface BeneficioRead {
  beneficio_codigo: string
  cupo?: number | null
  periodo_cupo?: 'mensual' | 'anual'
  cobertura_pct?: number
  copago?: string
  tope_episodio?: string | null
  carencia_dias?: number | null
  detalle?: string | null
  id: string
  nombre: string
}

export interface AdicionalRead {
  nombre: string
  cubre: string
  detalle?: string | null
  carencia_dias?: number | null
  tercero?: boolean
  id: string
}

export interface ContratoListado {
  id: string
  numero: string
  familia_id: string
  titular: string
  ciudad: string
  plan: string
  planes: PlanDelContrato[]
  estado: string
  periodicidad: Periodicidad
  valor_mensual: string
  valor_periodo: string
  saldo_vencido: string
  dias_mora: number
  fecha_renovacion: string
  renovable: boolean
}

export interface PlanDelContrato {
  nombre: string
  color: 'verde' | 'naranja' | 'azul'
}

export interface RecuentosCartera {
  en_mora: number
  por_renovar: number
  todos: number
}

export interface ContratoRead {
  id: string
  numero: string
  familia_id: string
  fecha_inicio: string
  fecha_renovacion: string
  fecha_fin: string | null
  dia_corte: number
  periodicidad: Periodicidad
  valor_mensual: string
  valor_periodo: string
  saldo_a_favor: string
  estado: string
  aceptado_en: string | null
  medio_aceptacion: string | null
}

export interface CuotaRead {
  id: string
  periodo: string
  tipo: string
  meses: number
  fecha_vencimiento: string
  valor: string
  valor_pagado: string
  estado: string
  dias_mora: number
  descripcion: string | null
}

export interface PagoRead {
  id: string
  familia_id: string
  cuota_id: string | null
  referencia_externa: string
  proveedor: string
  medio: string | null
  valor: string
  estado: string
  fecha_pago: string | null
  aplicado: boolean
}

export interface PeludoContratoRead {
  mascota_id: string
  nombre: string
  especie: string
  plan_id: string
  plan_nombre: string
  valor_mensual: string
}

export interface ProximoCobro {
  fecha: string
  valor: string
}

export interface EstadoCuenta {
  contrato: ContratoRead
  mascotas: PeludoContratoRead[]
  estado: string
  saldo_pendiente: string
  saldo_vencido: string
  saldo_a_favor: string
  dias_mora: number
  proximo_cobro: ProximoCobro | null
  cuotas: CuotaRead[]
  pagos: PagoRead[]
}

export interface EventoPasarelaRead {
  id: string
  proveedor: string
  tipo: string
  referencia: string | null
  estado: string
  intentos: number
  error: string | null
  procesado_en: string | null
  created_at: string
}

export interface TareaRead {
  id: string
  titulo: string
  descripcion: string | null
  area: string
  prioridad: string
  estado: string
  vence_el: string | null
  asignada_a_id: string | null
  familia_id: string | null
  servicio_id: string | null
  contrato_id: string | null
  origen: string | null
  creada_por_id: string | null
  cerrada_en: string | null
  resolucion: string | null
  created_at: string
}

export interface TareaListado {
  id: string
  titulo: string
  descripcion: string | null
  area: string
  prioridad: string
  estado: string
  vence_el: string | null
  asignada_a_id: string | null
  familia_id: string | null
  servicio_id: string | null
  contrato_id: string | null
  origen: string | null
  creada_por_id: string | null
  cerrada_en: string | null
  resolucion: string | null
  created_at: string
  familia: FamiliaDeTarea | null
  servicio: ServicioDeTarea | null
  creada_por: PersonaDeTarea | null
  origen_nombre: string | null
}

export interface PersonaDeTarea {
  id: string
  nombre: string
  rol: Rol
}

export interface FamiliaDeTarea {
  id: string
  titular_nombre: string
}

export interface ServicioDeTarea {
  id: string
  tipo_codigo: string
  mascota_nombre: string | null
}

export interface ServicioRead {
  id: string
  familia_id: string
  mascota_id: string | null
  tipo_codigo: string
  tipo: string
  estado: string
  ciudad: string
  programado_para: string | null
  termina_en: string | null
  requiere_autorizacion: boolean
  autorizado: boolean
  autorizado_en: string | null
  pide_autorizacion_familia: boolean
  familia_autorizo_en: string | null
  familia_autorizo_medio: string | null
  profesional_id: string | null
  pendiente_origen_id: string | null
  observaciones: string | null
  indicaciones?: string | null
  motivo_estado: string | null
  confirmado_en?: string | null
  confirmado_medio?: string | null
  canal?: string | null
  solicitado_por_id?: string | null
  motivos_solicitud?: string[] | null
  created_at: string
}

export interface AvisoAlCancelarRead {
  aplica: boolean
  puede: boolean
  por_que: 'sin_numero' | 'sin_plantilla' | null
  reglas?: string[]
}

export interface AvisoAlReprogramarRead {
  puede: boolean
  sin_cupo: boolean
  aviso: string | null
  desde: string | null
}

export interface ElegibilidadPortal {
  elegible: boolean
  motivos: string[]
  desde: string | null
  puede_pedir: boolean
  ya_pedida: boolean
  si_antes?: string | null
}

export interface CambioPortal {
  puede: boolean
  motivo: string | null
  desde: string | null
}

export interface ServicioListado {
  id: string
  familia_id: string
  mascota_id: string | null
  tipo_codigo: string
  tipo: string
  estado: string
  ciudad: string
  programado_para: string | null
  termina_en: string | null
  requiere_autorizacion: boolean
  autorizado: boolean
  autorizado_en: string | null
  pide_autorizacion_familia: boolean
  familia_autorizo_en: string | null
  familia_autorizo_medio: string | null
  profesional_id: string | null
  pendiente_origen_id: string | null
  observaciones: string | null
  indicaciones?: string | null
  motivo_estado: string | null
  confirmado_en?: string | null
  confirmado_medio?: string | null
  canal?: string | null
  solicitado_por_id?: string | null
  motivos_solicitud?: string[] | null
  created_at: string
  familia: FamiliaDeServicio
  mascota: MascotaDeServicio | null
}

export interface FamiliaDeServicio {
  id: string
  titular_nombre: string
}

export interface MascotaDeServicio {
  id: string
  nombre: string
  especie: string
}

export interface PendienteRead {
  id: string
  servicio_origen_id: string
  descripcion: string
  requiere_autorizacion: boolean
  estado: string
  autorizado_por_id: string | null
  autorizado_en: string | null
  medio_autorizacion: string | null
  resolucion: string | null
}

export interface CupoBeneficioRead {
  beneficio_codigo: string
  nombre: string
  cupo: number | null
  usados: number
  periodo: string
  empieza?: string | null
  mascota_id: string | null
}

export interface ResumenServiciosRead {
  desde: string
  hasta: string
  utilizados: ServicioRead[]
  pendientes: ServicioRead[]
  cancelados: ServicioRead[]
  pendientes_atencion: PendienteRead[]
  cupos: CupoBeneficioRead[]
}

export interface PasoRead {
  paso_codigo: string
  datos: Record<string, unknown>
  completado_por_id: string | null
  created_at: string
}

export interface CupoRead {
  inicio: string
  fin: string
  disponibles: number
}

export interface TipoEnSuLugar {
  codigo: string
  nombre: string
}

export interface ElegibilidadRead {
  elegible: boolean
  motivos: string[]
  desde: string | null
  aviso: string
  avisos: string[]
  en_su_lugar: TipoEnSuLugar | null
}

export interface EventoRead {
  id: string
  mascota_id: string
  esquema_codigo: string | null
  tipo: string
  dosis_numero: number
  es_refuerzo: boolean
  estado: string
  fecha_programada: string
  fecha_aplicacion: string | null
  proxima_fecha: string | null
  producto: string | null
  lote: string | null
  peso_kg: number | null
  aplicado_por_nombre: string | null
  requiere_autorizacion: boolean
  autorizado: boolean
  medio_autorizacion: string | null
  autorizado_en: string | null
  notificado_en: string | null
  servicio_id: string | null
  tipo_servicio_codigo: string
}

export interface EventoBandeja {
  id: string
  mascota_id: string
  esquema_codigo: string | null
  tipo: string
  dosis_numero: number
  es_refuerzo: boolean
  estado: string
  fecha_programada: string
  fecha_aplicacion: string | null
  proxima_fecha: string | null
  producto: string | null
  lote: string | null
  peso_kg: number | null
  aplicado_por_nombre: string | null
  requiere_autorizacion: boolean
  autorizado: boolean
  medio_autorizacion: string | null
  autorizado_en: string | null
  notificado_en: string | null
  servicio_id: string | null
  tipo_servicio_codigo: string
  nombre: string
  mascota_nombre: string
  especie: string
  siguiente: 'autorizar' | 'agendar' | 'visita'
  visita: VisitaPreventivo | null
}

export interface FamiliaBandeja {
  familia_id: string
  titular_nombre: string
  ciudad: string
  telefono: string
  eventos: EventoBandeja[]
}

export interface RecuentosBandeja {
  por_autorizar: number
  por_agendar: number
  agendados: number
  todos: number
}

export interface VisitaPreventivo {
  id: string
  programado_para: string
  estado: string
}

export interface CarnetEmitidoRead {
  codigo: string
  url: string
  sha256: string
}

export interface AdjuntoRead {
  id: string
  historia_id: string
  nombre_archivo: string
  content_type: string | null
  descripcion: string | null
  created_at: string
}

export interface FormulaRead {
  id: string
  url: string
}

export interface PlanificacionRead {
  id: string
  fecha: string
  ciudad: string
  responsables: string[]
  estado: string
  resultado: Record<string, unknown>
  error: string | null
  created_at: string
}

export type EstadoRuta = 'planificada' | 'en_curso' | 'finalizada' | 'cancelada'

export type EstadoParada = 'pendiente' | 'en_camino' | 'en_sitio' | 'completada' | 'omitida'

export interface FamiliaDeParada {
  id: string
  titular_nombre: string
  telefono: string
  direccion: string | null
  complemento: string | null
  barrio: string | null
}

export interface MascotaDeParada {
  id: string
  nombre: string
  especie: string
  fecha_nacimiento: string | null
  peso_kg: number | null
}

export interface PorRutearRead {
  id: string
  familia_id: string
  ciudad: string
  programado_para: string | null
  tipo_codigo: string
  observaciones: string | null
  ventana_desde: string | null
  ventana_hasta: string | null
  familia: FamiliaDeParada
  mascota: MascotaDeParada | null
}

export interface ParadaRead {
  id: string
  servicio_id: string
  orden: number
  estado: EstadoParada
  latitud: number | null
  longitud: number | null
  llegada_estimada: string | null
  llegada_en: string | null
  salida_en: string | null
  nota: string | null
  motivo_omision: string | null
  tipo_codigo: string
  observaciones: string | null
  ventana_desde: string | null
  ventana_hasta: string | null
  avisada?: boolean
  familia: FamiliaDeParada
  mascota: MascotaDeParada | null
}

export interface RutaRead {
  id: string
  fecha: string
  ciudad: string
  responsable_id: string | null
  estado: EstadoRuta
  distancia_km: number | null
  duracion_min: number | null
  inicio_real: string | null
  fin_real: string | null
  paradas: ParadaRead[]
}

export interface CampanaRead {
  id: string
  nombre: string
  canal: string
  plantilla: string | null
  variables: string[]
  segmento_id: string | null
  segmento: Record<string, unknown>
  estado: string
  programada_para: string | null
  recurrencia: string
  proxima_ejecucion: string | null
  plantilla_titulo?: string | null
}

export interface SegmentoRead {
  id: string
  nombre: string
  descripcion: string | null
  filtros: Record<string, unknown>
}

export interface EjecucionRead {
  id: string
  iniciada_en: string
  terminada_en: string | null
  estado: string
  audiencia: number
  excluidos: number
}

export interface InteresadoRead {
  id: string
  nombre: string | null
  telefono: string | null
  email: string | null
  ciudad: string | null
  origen: string
  etapa: string
  responsable_id: string | null
  familia_id: string | null
  plan_sugerido: string | null
  datos: Record<string, unknown>
  motivo_perdida: string | null
  ultimo_contacto: string | null
  created_at: string
  siguiente_etapa: 'contactado' | 'cotizado' | 'en_afiliacion' | null
}

export interface ConversacionRead {
  id: string
  telefono: string
  interesado_id: string | null
  nodo: string
  datos: Record<string, unknown>
  estado: 'automatica' | 'con_asesor'
  asesor_id: string | null
  tarea_id: string | null
  updated_at: string
  interesado_nombre?: string | null
}

export interface ConversacionDelInteresado {
  conversacion: ConversacionRead | null
  mensajes: MensajeRead[]
}

export interface RecuentosEmbudo {
  nuevo: number
  contactado: number
  cotizado: number
  en_afiliacion: number
  afiliado: number
  perdido: number
  abiertos: number
}

export interface RecuentosRemisiones {
  emitida: number
  utilizada: number
  anulada: number
  vencida: number
  todas: number
}

export interface RecuentosUsuarios {
  equipo: number
  aliadas: number
  familias: number
  inactivos: number
}

export interface RecuentosEventosPasarela {
  error: number
  procesado: number
  todos: number
}

export interface EncuestaRead {
  id: string
  servicio_id: string
  familia_id: string
  responsable_id: string | null
  tipo: string
  estado: string
  programada_para: string
  enviada_en: string | null
  respondida_en: string | null
  canal_respuesta: string | null
  puntaje: number | null
  como_sigue: 'bien' | 'duda' | 'novedad' | null
  comentario: string | null
  tarea_id: string | null
}

export interface ContextoEncuestaRead {
  tipo: 'satisfaccion' | 'seguimiento'
  atencion: string | null
  fecha: string | null
  mascota: string | null
  respondida: boolean
}

export interface RespuestaEncuestaRead {
  detail: string
  te_contactamos: boolean
}

export interface ContactoPublico {
  whatsapp: string | null
}

export interface Red {
  nombre: string
  url: string
}

export interface DatosTimuIn {
  razon_social?: string | null
  nit?: string | null
  presentacion?: string | null
  mision?: string | null
  vision?: string | null
  valores?: string[]
  clinica_nombre?: string | null
  clinica_direccion?: string | null
  clinica_barrio?: string | null
  clinica_ciudad?: string | null
  clinica_horario?: string | null
  horario_atencion?: string | null
  telefonos?: string[]
  whatsapp?: string | null
  telefono_urgencias?: string | null
  correo?: string | null
  redes?: Red[]
  politica_datos_url?: string | null
}

export interface DatosTimuRead {
  id: string
  razon_social: string | null
  nit: string | null
  presentacion: string | null
  mision: string | null
  vision: string | null
  valores: string[]
  clinica_nombre: string | null
  clinica_direccion: string | null
  clinica_barrio: string | null
  clinica_ciudad: string | null
  clinica_horario: string | null
  horario_atencion: string | null
  telefonos: string[]
  whatsapp: string | null
  telefono_urgencias: string | null
  correo: string | null
  redes: Red[]
  politica_datos_url: string | null
}

export interface CarnetVerificadoRead {
  codigo: string
  emitido_en: string
  sha256: string
  mascota: MascotaVerificada
  secciones: SeccionVerificada[]
  pendientes: PendienteVerificado[] | null
}

export interface MascotaVerificada {
  nombre: string
  especie: string | null
  raza: string | null
}

export interface SeccionVerificada {
  tipo: 'vacuna' | 'desparasitacion_interna' | 'desparasitacion_externa'
  titulo: string
  aplicados: AplicacionVerificada[]
}

export interface AplicacionVerificada {
  nombre: string
  dosis: string | null
  fecha_aplicacion: string | null
  producto: string | null
  lote: string | null
  peso_kg: number | null
  aplicado_por: string | null
  proxima_fecha: string | null
}

export interface PendienteVerificado {
  nombre: string
  dosis: string | null
  fecha_programada: string
  vencido: boolean
}

export type TipoAliada = 'clinica' | 'especialista' | 'peluqueria' | 'farmacia' | 'hospedaje' | 'funeraria' | 'otro' | 'tienda'

export interface TelefonoAliada {
  numero: string
  whatsapp?: boolean
  nota?: string | null
}

export interface FranjaHorario {
  desde: string
  hasta: string
}

export interface DiaHorario {
  como: 'franjas' | 'cerrado' | 'todo_el_dia'
  franjas?: FranjaHorario[]
}

export interface ClinicaRead {
  id: string
  nombre: string
  nit: string | null
  ciudad: string
  activa: boolean
  tipos: TipoAliada[]
  tipo_nombre?: string
  tiene_sede: boolean
  a_domicilio: boolean
  direccion: string | null
  como_llegar: string | null
  telefonos: TelefonoAliada[]
  email: string | null
  servicios: string | null
  horario_semanal: HorarioAliada | null
  horario?: string | null
  atiende_24h?: boolean
  en_portada: boolean
  barrio: string | null
  presentacion: string | null
  orden_portada: number
  logo_url?: string | null
  recibe_remisiones?: boolean
}

export interface AliadoNombre {
  id: string
  nombre: string
  ciudad: string
}

export interface HorarioEnPalabras {
  texto: string | null
}

export interface ConvenioVigente {
  id: string
  beneficio: string
  cobertura_pct: number
  tope_cubierto: string | null
}

export interface AliadoParaRemitir {
  id: string
  nombre: string
  tipo_nombre: string
  ciudad: string
  convenios: ConvenioVigente[]
}

export interface AntesDeEliminar {
  por_usar: number
  por_reportar: number
  usuarios: number
  dias_para_reportar: number
}

export interface Eliminado {
  usuarios_cerrados: number
}

export interface AliadaPublica {
  id: string
  nombre: string
  tipos: TipoAliada[]
  tipo_nombre?: string
  tiene_sede: boolean
  a_domicilio: boolean
  ciudad: string
  barrio: string | null
  direccion: string | null
  como_llegar: string | null
  telefonos: TelefonoAliada[]
  horario_semanal: HorarioAliada | null
  horario?: string | null
  atiende_24h?: boolean
  presentacion: string | null
  logo_url?: string | null
}

export interface ContactoWeb {
  nombre: string
  telefono?: string | null
  email?: string | null
  ciudad?: string | null
  mascota?: string | null
  especie?: 'canino' | 'felino' | null
  mensaje: string
  acepta_datos: 'True'
  sitio_web?: string
}

export interface ContactoRecibido {
  recibido: boolean
}

export interface ConvenioRead {
  id: string
  clinica_id: string
  plan_id: string | null
  beneficio: string
  cobertura_pct: number
  tarifa: string | null
  tope_cubierto: string | null
  vigente_desde: string
  vigente_hasta: string | null
  estado: 'vigente' | 'futuro' | 'vencido' | 'terminado'
  con_remisiones: boolean
}

export interface RemisionRead {
  id: string
  codigo: string
  clinica_id: string
  familia_id: string
  mascota_id: string
  servicio_id: string
  motivo: string
  beneficio_aplicado: string | null
  cobertura_pct: number
  tope_cubierto: string | null
  vence_en: string
  estado: string
  fecha_atencion: string | null
  valor_atencion: string | null
  valor_cubierto: string | null
  created_at: string
  titular?: string | null
  mascota?: string | null
  clinica?: string | null
  familia_en_portal?: boolean | null
  vencida: boolean
}

export interface MascotaRemitida {
  nombre: string
  especie: string
  especie_nombre: string
  raza: string | null
}

export interface RemisionVistaAliada {
  codigo: string
  estado: string
  vigente: boolean
  vencida: boolean
  sin_cobertura: string | null
  vence_en: string
  emitida_en: string
  atencion_desde: string | null
  atencion_hasta: string | null
  reportar_hasta: string | null
  titular: string
  documento_ultimos: string
  mascota: MascotaRemitida
  motivo: string
  beneficio: string | null
  cobertura_pct: number
  tope_cubierto: string | null
  fecha_atencion: string | null
  valor_atencion: string | null
  valor_cubierto: string | null
  valor_familia: string | null
}

export interface MascotaClinica {
  id: string
  nombre: string
  especie: string
  raza: string | null
  activa: boolean
  familia_id: string
  titular_nombre: string
  ciudad: string
}

export interface CoberturaAliada {
  valor_atencion: string
  valor_cubierto: string
  valor_familia: string
  con_tope: boolean
}

export interface MiClinica {
  nombre: string
  ciudad: string
}

export interface AtendidaAliada {
  codigo: string
  fecha_atencion: string
  titular: string
  mascota: string
  motivo: string
  beneficio: string | null
  valor_atencion: string
  valor_cubierto: string
  valor_familia: string
}

export interface AtendidasAliada {
  desde: string
  hasta: string
  atenciones: number
  valor_atenciones: string
  valor_cubierto: string
  valor_familias: string
  items: AtendidaAliada[]
}

export interface ReporteRead {
  id: string
  nombre: string
  periodicidad: string
  destinatarios: string[]
  indicadores: string[]
  ciudad: string | null
  activo: boolean
  ultimo_envio: string | null
  ultimo_error: string | null
}

export interface PromptRead {
  id: string
  codigo: string
  version: number
  sistema: string
  estado: string
  nota: string | null
  evaluado_en: string | null
  evaluacion: Record<string, unknown>
}

export interface CasoRead {
  prompt_codigo: 'comercial_guion' | 'veterinario_borrador'
  nombre: string
  entrada: string
  esperado: Record<string, unknown>
  id: string
  esperado_texto: string
}

export interface ConsultaRead {
  id: string
  created_at: string
  prompt_codigo: string
  prompt_version: number | null
  modelo: string | null
  estado: string
  contexto: string | null
  tokens_entrada: number
  tokens_salida: number
  tokens_cache_lectura: number
  costo_usd: number
  latencia_ms: number | null
  error: string | null
}

export interface MensajeRead {
  id: string
  familia_id: string | null
  canal: string
  direccion: string
  destino: string | null
  plantilla: string | null
  contenido: string | null
  estado: string
  intentos: number
  error: string | null
  masivo: boolean
  enviado_en: string | null
  entregado_en: string | null
  leido_en: string | null
  created_at: string
  archivo_tipo?: string | null
  archivo_url?: string | null
}

export interface FranjaRead {
  ciudad: string
  modalidad: 'domiciliario' | 'preventivo' | 'clinico' | 'virtual' | 'aliada'
  dia_semana: number
  hora_inicio: string
  hora_fin: string
  capacidad?: number
  id: string
  activa: boolean
}

export interface RespuestaRead {
  codigo: string
  titulo: string
  cuerpo: string
  variables: string[]
  estado: string
}

export interface CampoCondicion {
  campo: string
  nombre: string
  numerico: boolean
}

export interface ReglaRead {
  id: string
  codigo: string
  nombre: string
  descripcion: string | null
  evento: string
  condicion: Record<string, unknown>
  accion: Record<string, unknown>
  prioridad: number
  detener: boolean
  plan_id: string | null
  vigente_desde: string | null
  vigente_hasta: string | null
  activa: boolean
  condicion_texto?: string
  accion_texto?: string
  evento_nombre: string
  retirada: string | null
  campos_condicion: CampoCondicion[]
}

export interface OpcionRegla {
  valor: string
  nombre: string
}

export interface CampoEvento {
  campo: string
  nombre: string
  tipo: 'numero' | 'opcion' | 'lista' | 'si_no'
  operadores: OpcionRegla[]
  opciones: OpcionRegla[] | null
}

export interface ParametroAccion {
  nombre: string
  etiqueta: string
  tipo: 'texto' | 'numero' | 'opcion'
  requerido: boolean
  por_defecto: string | number | null
  opciones: OpcionRegla[] | null
}

export interface AccionEvento {
  tipo: string
  nombre: string
  parametros: ParametroAccion[]
}

export interface PlanDeRegla {
  id: string
  nombre: string
}

export interface EventoDeReglas {
  evento: string
  nombre: string
  cuando: string
  admite_plan: boolean
  campos: CampoEvento[]
  acciones: AccionEvento[]
  planes: PlanDeRegla[]
}

export interface BorradorRegla {
  evento: string
  condicion?: Record<string, unknown>
  accion?: Record<string, unknown> | null
}

export interface EnPalabras {
  condicion_texto: string
  accion_texto: string | null
}

export interface BajaRead {
  id: string
  destino: string
  canal: string
  motivo: string | null
  created_at: string
}

export interface ConfiguracionRead {
  tipo_servicio_codigo?: string | null
  encuesta_activa?: boolean
  demora_horas?: number
  plantilla_encuesta?: string
  seguimiento_dias?: number | null
  plantilla_seguimiento?: string
  umbral_alerta?: number
  comentario?: string | null
  id: string
}

export interface RemisionPortal {
  situacion: 'vigente' | 'suspendida' | 'vencida' | 'usada' | 'anulada'
  clinica: string
  direccion: string | null
  telefono: string | null
  codigo: string | null
  emitida_en: string
  vence_en: string
  fecha_atencion: string | null
}

export interface ServicioPortalRead {
  id: string
  mascota_id: string | null
  tipo_codigo: string
  estado: string
  programado_para: string | null
  termina_en: string | null
  puede_cambiar?: boolean
  puede_cancelar?: boolean
  puede_confirmar?: boolean
  llegada_desde?: string | null
  llegada_hasta?: string | null
  atiende_nombre?: string | null
  indicaciones?: string | null
  sin_cambios?: string | null
  falta_autorizacion?: ('profesional' | 'familia')[]
  remision?: RemisionPortal | null
}

export interface PreventivoPorAgendar {
  id: string
  mascota_id: string
  mascota_nombre: string
  nombre: string
  fecha_programada: string
  vencido: boolean
  tipo_servicio_codigo: string
}

export interface PagoPortalRead {
  id: string
  referencia_externa: string
  valor: string
  estado: string
  fecha_pago: string | null
  created_at: string
}

export interface InicioPago {
  pago: PagoPortalRead
  enlace_pago: string
}

export interface MedioPagoRead {
  id: string
  familia_id: string
  proveedor: string
  marca: string | null
  ultimos4: string | null
  autorizado_en: string
  activo: boolean
}

export interface Recomendacion {
  plan: PlanRead
  motivo: string
  regla: string
}

export interface CambioPlanRead {
  id: string
  contrato_id: string
  mascota_id: string | null
  tipo: string
  plan_anterior_id: string | null
  plan_nuevo_id: string | null
  valor_anterior: string
  valor_nuevo: string
  ajuste: string
  modo: string | null
  regla_codigo: string | null
  fecha_efectiva: unknown
  aplicado: boolean
}

export interface PeludoSolicitudRead {
  mascota_id: string | null
  nombre: string
  especie: string
  plan_id: string
  valor_mensual: string
}

export interface BeneficioPublico {
  beneficio_codigo: string
  nombre: string
  modalidades: string[]
  cupo: number | null
  periodo_cupo: string
  cobertura_pct: number
  copago: string
  tope_episodio: string | null
  texto: string
  carencia: string | null
  detalle: string | null
}

export interface AdicionalPublico {
  nombre: string
  cubre: string
  detalle: string | null
  carencia: string | null
  tercero: boolean
}

export interface PlanPublico {
  id: string
  codigo: string
  nombre: string
  descripcion: string | null
  especies: string[]
  color: ColorPlan
  tarifas: TarifaRead[]
  tarifas_periodicidad: TarifaPeriodicidadRead[]
  beneficios: BeneficioPublico[]
  adicionales: AdicionalPublico[]
  carencia: string | null
  exclusiones: string | null
  terminos_url: string | null
}

export interface InicioRegistro {
  referencia: string
  valor: string
  enlace_pago: string
  token: string
}

export interface ReintentoRegistro {
  referencia: string
  enlace_pago: string
}

export type EstadoAltaPeludo = 'pendiente_pago' | 'completada' | 'cancelada' | 'error'

export interface CotizacionAltaRead {
  periodicidad: Periodicidad
  valor_periodo_actual: string
  valor_periodo_nuevo: string
  valor_ajuste: string
  hasta: string
  cuotas_adelantadas: number
}

export interface PeludoNuevoIn {
  nombre: string
  especie: string
  raza?: string | null
  sexo?: 'macho' | 'hembra' | null
  fecha_nacimiento: string
  peso_kg: number
  esterilizada?: boolean | null
  plan_id: string
}

export interface AltaIniciada {
  alta_id: string
  valor: string
  enlace_pago: string
}

export interface AltaPeludoRead {
  id: string
  nombre: string
  especie: string
  plan_id: string
  valor_ajuste: string
  valor_periodo_nuevo: string
  estado: EstadoAltaPeludo
  estado_pago: EstadoPago | null
  created_at: string
}

export interface PeludoRegistroRead {
  posicion: number
  nombre: string
  especie: string
  plan_id: string
  valor_mensual: string
  plan_nombre?: string
  plan_color?: ColorPlan | null
}

export interface RegistroRead {
  estado: string
  ciudad: string
  periodicidad: Periodicidad
  valor_inicial: string
  contacto_nombre: string | null
  contacto_telefono: string | null
  contacto_email: string | null
  peludos: PeludoRegistroRead[]
  estado_pago?: EstadoPago | null
}

export interface ResultadoRegistro {
  estado: 'completada' | 'por_aprobar' | 'revision'
  mensaje: string
}

export interface CanalesPublicos {
  correo: boolean
  codigo_ingreso: boolean
  recuperar_clave: boolean
  completar_afiliacion: boolean
}

export interface ConexionCorreo {
  configurado: boolean
}

export interface ConexionWhatsApp {
  conectado: boolean
  pruebas: boolean
  linea_de_avisos: LineaWhatsApp
  lineas: LineaConexion[]
}

export interface LineaConexion {
  linea: LineaWhatsApp
  conectado: boolean
  sin_saldo_desde: string | null
  sin_enviar: number
}

export interface HorarioAliada {
  siempre?: boolean
  dias?: Record<string, DiaHorario>
  nota?: string | null
}

export interface SolicitudVirtualRead {
  id: string
  familia_id: string
  mascota_id: string
  canal: string
  motivo: string
  estado: string
  prioridad: string
  asignada_a_id: string | null
  respuesta: string | null
  historia_id: string | null
  borrador_ia?: Record<string, unknown> | null
  borrador_en?: string | null
  created_at: string
}

export interface PlantillaConsultaRead {
  codigo: string
  nombre: string
  tipo_servicio_codigo: string | null
  campos: Record<string, string>
  activa: boolean
}

export interface SolicitudAfiliacionRead {
  id: string
  familia_id: string | null
  ciudad: string
  contacto_nombre: string | null
  periodicidad: Periodicidad
  peludos: PeludoSolicitudRead[]
  valor_inicial: string
  referencia_pago: string
  estado: string
  origen: string
  contrato_id: string | null
  aceptacion: Record<string, unknown>
  completada_en: string | null
  error: string | null
  decidida_en?: string | null
  rechazo_motivo?: string | null
  created_at: string
}

export interface PlantillaWhatsAppRead {
  id: string
  nombre: string
  titulo: string | null
  idioma: string
  version: number
  categoria: string
  cuerpo: string
  variables: string[]
  estado_aprobacion: string
  activa: boolean
  ejemplos: string[]
  motivo_rechazo: string | null
  botones?: string[]
}
