import { http, HttpResponse } from 'msw'

import type { ClinicaRead, ConvenioRead, CiudadRead, EspecieRead, FamiliaRead, PlanRead, Rol, TipoBeneficioRead, TipoServicioRead, Usuario } from '@/types'

/** Un aliado recién creado: una clínica con sede y nada más escrito. */
export const ALIADO: ClinicaRead = {
  id: 'cl1',
  nombre: 'Clínica Norte',
  nit: null,
  ciudad: 'Bogotá',
  activa: true,
  tipos: ['clinica'],
  tipo_nombre: 'Clínica veterinaria',
  tiene_sede: true,
  a_domicilio: false,
  direccion: null,
  como_llegar: null,
  telefonos: [],
  email: null,
  servicios: null,
  horario_semanal: null,
  horario: null,
  atiende_24h: false,
  en_portada: false,
  barrio: null,
  presentacion: null,
  orden_portada: 0,
  logo_url: null,
  recibe_remisiones: true,
}

export const CONVENIO: ConvenioRead = {
  id: 'cv1',
  clinica_id: 'cl1',
  plan_id: null,
  beneficio: 'Radiografía',
  cobertura_pct: 80,
  tarifa: '120000.00',
  tope_cubierto: '200000.00',
  vigente_desde: '2026-01-01',
  vigente_hasta: null,
  estado: 'vigente',
  con_remisiones: false,
}

export const USUARIO_ADMIN: Usuario = {
  id: '11111111-1111-1111-1111-111111111111',
  email: 'admin@timu.co',
  nombre: 'Admin',
  rol: 'admin',
  perfiles: ['admin'],
  activo: true,
}

/** Un usuario de cada perfil del equipo (Sección 12, docs/perfiles-y-permisos.md): cada pantalla se
 * prueba con el perfil que la usa. */
export function usuarioDe(rol: Rol, nombre = 'Admin', perfiles: Rol[] = [rol]): Usuario {
  return { ...USUARIO_ADMIN, email: `${rol}@timu.co`, nombre, rol, perfiles }
}

/** La sesión de un perfil: `server.use(sesionDe('atencion_cliente'))` en el `beforeEach` del fichero.
 * Con `perfiles`, la de una persona con varios (12-09): `sesionDe('administracion', 'Laura',
 * ['administracion', 'comercial'])`. */
export const sesionDe = (rol: Rol, nombre?: string, perfiles?: Rol[]) =>
  http.get(`${API}/auth/me`, () => HttpResponse.json(usuarioDe(rol, nombre, perfiles)))

export const CUBIERTO = 'El plan de Luna lo cubre. Le queda 1 de 1 este mes.'

export const FAMILIA: FamiliaRead = {
  id: '22222222-2222-2222-2222-222222222222',
  titular_nombre: 'Ana Ruiz',
  tipo_documento: 'CC',
  documento: '1020304050',
  email: null,
  telefono: '573001112233',
  ciudad: 'Bogotá',
  barrio: 'Chapinero',
  direccion: null,
  latitud: null,
  longitud: null,
  geo_precision: null,
  origen: 'manual',
  estado: 'activa',
  notas: null,
  dada_de_baja_en: null,
  motivo_baja: null,
  usuario_portal_id: null,
  mascotas: [
    {
      id: '33333333-3333-3333-3333-333333333333',
      familia_id: '22222222-2222-2222-2222-222222222222',
      nombre: 'Luna',
      especie: 'perro',
      raza: 'Criolla',
      sexo: 'hembra',
      fecha_nacimiento: '2021-03-10',
      activa: true,
    },
  ],
}

/** Un plan como lo publica TIMU: tarifa por peludo de 1 a 4+, periodos largos y ciudades. */
export const PLAN: PlanRead = {
  id: 'p1',
  codigo: 'colita_feliz',
  nombre: 'Colita Feliz',
  descripcion: null,
  ciudades: ['Bogotá', 'Medellín'],
  tarifas: [
    { peludos: 1, valor: '35500.00' },
    { peludos: 2, valor: '30500.00' },
    { peludos: 3, valor: '26000.00' },
    { peludos: 4, valor: '24000.00' },
  ],
  tarifas_periodicidad: [
    { periodicidad: 'semestral', valor: '202350.00' },
    { periodicidad: 'anual', valor: '378000.00' },
  ],
  especies: ['perro', 'gato'],
  activo: true,
  color: 'naranja',
  carencia: null,
  exclusiones: null,
  terminos_url: null,
  beneficios: [],
  adicionales: [],
}

export const CIUDADES: CiudadRead[] = [
  { codigo: '11001', nombre: 'Bogotá', departamento: 'Bogotá D.C.', latitud: null, longitud: null, activa: true, modo_atencion: 'a_domicilio', a_la_clinica: false },
]

export const ESPECIES: EspecieRead[] = [
  { codigo: 'perro', nombre: 'Perro', activa: true },
  { codigo: 'gato', nombre: 'Gato', activa: true },
]

export const TIPOS_SERVICIO: TipoServicioRead[] = [
  {
    codigo: 'consulta_domiciliaria',
    nombre: 'Consulta domiciliaria',
    modalidad: 'domiciliario',
    duracion_min: 45,
    beneficio_codigo: 'consulta_medica',
    requiere_autorizacion: false,
    autorizacion_familia: false,
    activo: true,
    pasos: [
      { codigo: 'valoracion', nombre: 'Valoracion clinica', obligatorio: true, campos: ['hallazgos'], lo_registra_la_consulta: true },
      { codigo: 'plan', nombre: 'Plan y recomendaciones', obligatorio: true, campos: ['recomendaciones'], lo_registra_la_consulta: true },
    ],
  },
  {
    codigo: 'vacunacion',
    nombre: 'Vacunación',
    modalidad: 'preventivo',
    duracion_min: 30,
    beneficio_codigo: 'vacunacion',
    // Como el catálogo desde la unidad 7: solo la autorización de la familia.
    requiere_autorizacion: false,
    autorizacion_familia: true,
    activo: true,
    pasos: [],
  },
]

export const BENEFICIOS: TipoBeneficioRead[] = [
  { codigo: 'consulta_medica', nombre: 'Consulta médica' },
  { codigo: 'vacunacion', nombre: 'Vacunación' },
]

const API = '*/api/v1'
const vacia = { items: [], total: 0, limit: 50, offset: 0 }


/** La conexión con 360dialog por número de TIMU (unidad 63f). Sin cambios, ninguno conectado y
 * los dos con saldo. */
export function conexionWhatsApp(cambios: { atencion?: object; comercial?: object; conectado?: boolean; linea_de_avisos?: string } = {}) {
  const numero = (linea: 'atencion' | 'comercial') => ({ linea, conectado: false, sin_saldo_desde: null, sin_enviar: 0, ...cambios[linea] })
  return {
    conectado: cambios.conectado ?? false,
    pruebas: false,
    linea_de_avisos: cambios.linea_de_avisos ?? 'atencion',
    lineas: [numero('atencion'), numero('comercial')],
  }
}

export const handlers = [
  http.get(`${API}/auth/me`, () => HttpResponse.json(USUARIO_ADMIN)),
  http.post(`${API}/auth/login`, () => HttpResponse.json({ usuario: USUARIO_ADMIN })),
  http.post(`${API}/auth/logout`, () => HttpResponse.json({ detail: 'Sesion cerrada' })),
  // Sin cookie de renovación: cuando /auth/me responde 401, el cliente intenta renovar y
  // esto es lo que contestaría el backend a un navegador sin sesión.
  http.post(`${API}/auth/refresh`, () => HttpResponse.json({ detail: 'Sesion invalida' }, { status: 401 })),
  // Catálogos que cargan los selectores de varios formularios aunque la prueba no los mire.
  http.get(`${API}/auth/equipo`, () => HttpResponse.json([])),
  http.get(`${API}/planes`, () => HttpResponse.json([])),
  http.get(`${API}/aliadas`, () => HttpResponse.json([])),
  http.get(`${API}/clinica/plantillas`, () => HttpResponse.json([])),
  http.get(`${API}/clinica/plantillas/uso`, () => HttpResponse.json({})),
  // Lo que carga Clínica al abrirla un médico: su ruta de hoy y sus consultas sin firmar.
  http.get(`${API}/clinica/borradores`, () => HttpResponse.json([])),
  http.get(`${API}/rutas`, () => HttpResponse.json([])),
  http.get(`${API}/catalogos/ciudades`, () => HttpResponse.json(CIUDADES)),
  http.get(`${API}/catalogos/especies`, () => HttpResponse.json(ESPECIES)),
  http.get(`${API}/catalogos/beneficios`, () => HttpResponse.json(BENEFICIOS)),
  http.get(`${API}/catalogos/tipos-servicio`, () => HttpResponse.json(TIPOS_SERVICIO)),
  http.get(`${API}/agenda/franjas`, () => HttpResponse.json([])),
  // Sin conexión con 360dialog: la aprobación de las plantillas la marca una persona.
  http.get(`${API}/comunicaciones/whatsapp`, () => HttpResponse.json(conexionWhatsApp())),
  // Lo que prometen las pantallas sin sesión (unidad 8d-3): por defecto todo sale.
  http.get(`${API}/comunicaciones/canales`, () =>
    HttpResponse.json({ correo: true, codigo_ingreso: true, recuperar_clave: true, completar_afiliacion: true }),
  ),
  // Sin servidor de correo, como en local (unidad 8d-3).
  http.get(`${API}/comunicaciones/correo`, () => HttpResponse.json({ configurado: false })),
  http.get(`${API}/pendientes`, () => HttpResponse.json([])),
  http.get(`${API}/servicios/:id/pasos`, () => HttpResponse.json([])),
  // Al cancelar, si se le puede avisar a la familia (unidad 8b-2): por defecto no aplica.
  // Unidad 13: por defecto el plan lo cubre, y mover una cita no gasta otro cupo.
  http.get(`${API}/servicios/elegibilidad`, () => HttpResponse.json({ elegible: true, motivos: [], desde: null, aviso: CUBIERTO, avisos: [], en_su_lugar: null })),
  http.get(`${API}/servicios/:id/aviso-al-reprogramar`, () => HttpResponse.json({ puede: true, sin_cupo: false, aviso: null, desde: null })),
  http.get(`${API}/servicios/:id/aviso-al-cancelar`, () => HttpResponse.json({ aplica: false, puede: false, por_que: null })),
  http.get(`${API}/familias`, () =>
    HttpResponse.json({ items: [FAMILIA], total: 1, limit: 50, offset: 0 }),
  ),
  http.get(`${API}/familias/:id`, () => HttpResponse.json(FAMILIA)),
  // Cómo se llega a TIMU (Datos de TIMU, público): el portal enlaza el WhatsApp y el teléfono (R4-CIE-02).
  http.get(`${API}/institucional`, () =>
    HttpResponse.json({
      id: 'dt1', razon_social: 'TIMU S.A.S.', nit: null, presentacion: null, mision: null, vision: null, valores: [],
      clinica_nombre: null, clinica_direccion: null, clinica_barrio: null, clinica_ciudad: null, clinica_horario: null,
      horario_atencion: null, telefonos: ['+576044440000'], whatsapp: '+573001234567', telefono_urgencias: '+573184140551', correo: null, redes: [], politica_datos_url: null,
    }),
  ),
  // 6.14 El buscador y el titular de la historia clínica del médico (R4-CIE-02): la mascota pedida, de FAMILIA.
  http.get(`${API}/clinica/mascotas/:id`, ({ params }) => {
    const m = FAMILIA.mascotas?.find((x) => x.id === params.id) ?? FAMILIA.mascotas![0]
    return HttpResponse.json({ id: params.id, nombre: m.nombre, especie: m.especie, raza: m.raza, activa: m.activa, familia_id: FAMILIA.id, titular_nombre: FAMILIA.titular_nombre, ciudad: FAMILIA.ciudad })
  }),
  http.get(`${API}/familias/:id/historial`, () => HttpResponse.json([])),
  // La línea y los planes de cada familia (R2-PAN-02): vacíos salvo que la prueba los defina.
  http.get(`${API}/afiliaciones/lineas`, ({ request }) =>
    HttpResponse.json(
      new URL(request.url).searchParams.getAll('familia_id').map((familia_id) => ({ familia_id, planes: [], estaciones: [] })),
    ),
  ),
  http.get(`${API}/familias/:id/linea`, ({ params }) =>
    HttpResponse.json({ familia_id: params.id, planes: [], estaciones: [] }),
  ),
  // Sin contrato por defecto; las pruebas de cartera lo reemplazan.
  http.get(`${API}/cartera/familias/:id/estado-cuenta`, () =>
    HttpResponse.json({ detail: 'La familia no tiene contrato' }, { status: 404 }),
  ),
  // Unidad 66: lo que pagó una familia sin contrato y hay que devolver; por defecto, nada.
  http.get(`${API}/cartera/familias/:id/pagos-por-devolver`, () => HttpResponse.json([])),
  http.get(`${API}/servicios`, () => HttpResponse.json(vacia)),
  http.get(`${API}/servicios/resumen`, ({ request }) => {
    const params = new URL(request.url).searchParams
    return HttpResponse.json({
      desde: params.get('desde'),
      hasta: params.get('hasta'),
      utilizados: [],
      pendientes: [],
      cancelados: [],
      pendientes_atencion: [],
      cupos: [],
    })
  }),
  http.get(`${API}/comunicaciones/mensajes`, () => HttpResponse.json(vacia)),
  http.get(`${API}/portal/documentos`, () => HttpResponse.json([])),
  // El portal por defecto: sin plan ni contrato, sin citas y con la línea vacía. Las pruebas
  // del inicio y de cada peludo los reemplazan.
  http.get(`${API}/portal/linea`, () => HttpResponse.json({ familia_id: FAMILIA.id, planes: [], estaciones: [] })),
  http.get(`${API}/portal/plan`, () => HttpResponse.json({ detail: 'Sin plan' }, { status: 404 })),
  http.get(`${API}/portal/estado-cuenta`, () => HttpResponse.json({ detail: 'Sin contrato' }, { status: 404 })),
  http.get(`${API}/portal/servicios`, () => HttpResponse.json([])),
  // Unidad 8c: por defecto, lo que se elige se puede agendar.
  http.get(`${API}/portal/elegibilidad`, () => HttpResponse.json({ elegible: true, motivos: [], desde: null, puede_pedir: false, ya_pedida: false })),
  http.get(`${API}/portal/servicios/:id/reprogramacion`, () => HttpResponse.json({ puede: true, motivo: null, desde: null })),
  http.get(`${API}/tareas`, () => HttpResponse.json(vacia)),
  http.get(`${API}/preventivos`, () => HttpResponse.json(vacia)),
  http.get(`${API}/preventivos/bandeja/recuentos`, () =>
    HttpResponse.json({ por_autorizar: 0, por_agendar: 0, agendados: 0, todos: 0 }),
  ),
  http.get(`${API}/cartera/contratos`, () => HttpResponse.json(vacia)),
  http.get(`${API}/dashboard/definiciones`, () => HttpResponse.json([])),
  // Sin historia: la franja no dice variación ni dibuja series. Las pruebas del Inicio la dan.
  http.get(`${API}/dashboard/evolucion`, () =>
    HttpResponse.json({
      anterior: { periodo: { desde: '2026-09-01', hasta: '2026-09-24', ciudad: null }, indicadores: {} },
      meses: [],
    }),
  ),
  http.get(`${API}/dashboard/indicadores`, () =>
    HttpResponse.json({
      periodo: { desde: '2026-10-01', hasta: '2026-10-24', ciudad: null },
      indicadores: {
        afiliaciones: 0,
        retiros: 0,
        vigentes: 0,
        recaudo: 0,
        facturado: 0,
        recaudo_del_facturado: null,
        mora: { contratos_en_mora: 0, saldo_vencido: 0, porcentaje: null },
        cumplimiento_rutas: { paradas_planeadas: 0, paradas_completadas: 0, cumplimiento: null, puntualidad: null },
        servicios_por_tipo: {},
        reprogramados: 0,
        satisfaccion: { enviadas: 0, respondidas: 0, promedio: null, tasa_respuesta: null },
      },
    }),
  ),
]

/** Respuesta de sesión ausente, para probar la rama de no autenticado. */
export const sinSesion = http.get(`${API}/auth/me`, () => new HttpResponse(null, { status: 401 }))
