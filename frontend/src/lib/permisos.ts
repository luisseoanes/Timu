import type { Rol, Usuario } from '@/types'

/**
 * Qué perfiles pueden cada cosa del panel (Sección 12: «cada perfil deberá contar con permisos
 * diferenciados de acuerdo con sus funciones»; docs/perfiles-y-permisos.md). Es el mismo reparto
 * que aplica la API (`requiere(...)` en cada router, congelado en `tests/test_permisos.py`):
 * aquí solo decide qué se muestra; el servidor sigue siendo quien autoriza. Si cambia un permiso
 * allá, se cambia aquí en el mismo commit.
 */
export const PERMISOS = {
  /** Usuarios, planes, reglas, catálogos, plantillas de WhatsApp, IA, Datos de TIMU y supresión. */
  administrar: ['admin'],
  /** El tablero de la Sección 8, sus exportables y los reportes programados. */
  verIndicadores: ['gerencia'],
  /** La ficha de familia, con lo que cada perfil ve de ella. */
  verFamilias: ['comercial', 'atencion_cliente', 'administracion'],
  /** Interesados, conversaciones, afiliación asistida, campañas y segmentos. */
  mercadeo: ['comercial'],
  /** Dar de alta una familia (la afilia Comercial o la registra Atención al cliente). */
  altaFamilia: ['comercial', 'atencion_cliente'],
  /** Afiliar a un plan: el contrato (6.12). */
  afiliar: ['comercial'],
  /** Renovar un contrato (6.4). */
  renovar: ['comercial'],
  /** Contratos y renovaciones en Cartera: Atención los lee para informar a la familia. */
  verCartera: ['comercial', 'atencion_cliente', 'administracion'],
  /** El cobro y los estados (6.2, 6.23): pagos, devoluciones, la pasarela, el cambio de plan, el
   * estado de la afiliación y las bajas de la familia y de sus peludos. Es de Administración, como en
   * TIMU (respuesta 51; documento 03, I.1.4, I.1.10 y I.1.11; unidad 59). */
  cartera: ['administracion'],
  /** Lo que lleva quien atiende la ficha: los datos del peludo y su foto, los contactos, los
   * documentos y el acceso al portal. */
  atenderFamilia: ['atencion_cliente'],
  /** Servicios: solicitudes, agenda y los suyos (el médico y el auxiliar veterinario). */
  servicios: ['atencion_cliente', 'administracion', 'medico', 'auxiliar'],
  /** Agendar, registrar la autorización de la familia y programar lo autorizado (unidad 7): lo
   * que la API admite de Atención y Administración. */
  agendar: ['atencion_cliente', 'administracion'],
  /** Franjas, bloqueos y programación de la agenda. */
  gestionarAgenda: ['administracion'],
  /** La bandeja de preventivos. */
  preventivos: ['atencion_cliente', 'administracion', 'medico', 'auxiliar'],
  /** Autorizar con la familia (6.6, 6.9). */
  autorizarConLaFamilia: ['atencion_cliente'],
  /** Historia clínica, atención virtual, respuestas aprobadas y plantillas de consulta. */
  clinico: ['medico'],
  /** El carnet de vacunas de una mascota (6.15): lo emite Atención a la familia y lo consulta el
   * médico. Administración agenda desde la bandeja (decidido con el usuario el 2026-11-20). */
  verCarnet: ['atencion_cliente', 'medico', 'auxiliar'],
  /** Lo que firma un profesional. */
  medico: ['medico'],
  /** Planear, iniciar y cancelar rutas. */
  planearRutas: ['administracion'],
  /** El módulo de Rutas: Administración las planea y quien sale a campo recorre la suya. */
  verRutas: ['administracion', 'medico', 'auxiliar'],
  /** Avanzar paradas en campo: el médico y el auxiliar veterinario (respuesta 50; unidad 59). */
  campo: ['medico', 'auxiliar'],
  /** La bandeja de tareas, cada perfil con las de su área. */
  tareas: ['comercial', 'atencion_cliente', 'administracion', 'medico'],
  /** El módulo de Aliadas, con lo que cada perfil ve de él. */
  aliadas: ['gerencia', 'atencion_cliente', 'administracion'],
  /** Emitir y anular remisiones (6.22). */
  remisiones: ['atencion_cliente'],
  /** Clínicas aliadas y sus convenios. */
  redAliadas: ['administracion'],
  /** La liquidación de los convenios: Administración la gestiona y Gerencia la ve como informe. */
  liquidacion: ['gerencia', 'administracion'],
  /** Los mensajes de WhatsApp y las bajas (6.19): Comercial, Atención y Administración, que cobra por
   * WhatsApp (documento 03, I.1.9 y I.1.10). */
  mensajes: ['comercial', 'atencion_cliente', 'administracion'],
  /** Dar de baja un celular de las campañas: Comercial y Atención, a pedido de la familia. */
  darDeBaja: ['comercial', 'atencion_cliente'],
  /** Quitar una baja: lo pide la familia y lo registra Atención; Comercial da de baja, no reactiva. */
  reactivarEnvios: ['atencion_cliente'],
  /** Las respuestas de las encuestas: Atención las trabaja y Gerencia las analiza (6.20). */
  encuestas: ['gerencia', 'atencion_cliente'],
  /** La satisfacción del mes y por tipo de servicio: el análisis es de Gerencia (Sección 8). */
  analizarEncuestas: ['gerencia'],
} as const satisfies Record<string, readonly Rol[]>

export type Accion = keyof typeof PERMISOS

/** Pantalla de inicio de cada perfil: las familias y las aliadas tienen su propio espacio. */
export function inicioDeRol(rol: Rol): string {
  if (rol === 'familia') return '/portal'
  if (rol === 'aliada') return '/aliada'
  // La raíz es la portada pública (R3-PUB-04): el panel del equipo vive en /panel.
  return '/panel'
}

/** Todos los perfiles de la persona, con el principal (12-09: tres personas de TIMU llevan
 * Administración y además otra función, respuesta 51). */
export function perfilesDe(usuario: Pick<Usuario, 'rol' | 'perfiles'>): readonly Rol[] {
  return usuario.perfiles?.length ? usuario.perfiles : [usuario.rol]
}

/** Si la persona lleva alguno de esos perfiles: tiene la unión de los suyos, como en la API. */
export function tienePerfil(usuario: Pick<Usuario, 'rol' | 'perfiles'> | null | undefined, roles: readonly Rol[]): boolean {
  return Boolean(usuario && perfilesDe(usuario).some((r) => roles.includes(r)))
}

export function puede(usuario: Usuario | null | undefined, accion: Accion): boolean {
  return tienePerfil(usuario, PERMISOS[accion])
}

/** Los perfiles del equipo (Sección 12), en el orden en que se ofrecen: entran al panel y el
 * administrador los crea y los cambia en Usuarios. Un perfil nuevo se añade aquí. */
export const PERFILES_EQUIPO: readonly Rol[] = ['admin', 'gerencia', 'comercial', 'atencion_cliente', 'administracion', 'medico', 'auxiliar']

/** Los que no se combinan con otro (la base lo exige, `ck_usuarios_perfiles_solos`): el
 * Administrador de la plataforma no ve nada operativo, y la clínica aliada solo sus remisiones. */
export const PERFILES_SOLOS: readonly Rol[] = ['admin', 'familia', 'aliada']

export const NOMBRE_ROL: Record<Rol, string> = {
  admin: 'Administrador de la plataforma',
  gerencia: 'Gerencia',
  comercial: 'Comercial',
  atencion_cliente: 'Atención al Afiliado',
  administracion: 'Administración',
  medico: 'Médico veterinario',
  auxiliar: 'Auxiliar veterinario',
  familia: 'Familia afiliada',
  aliada: 'Clínica aliada',
}
