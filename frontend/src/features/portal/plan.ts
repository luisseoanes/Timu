import type { Tono } from '@/lib/estados'
import { diaISO, fechaCompacta, fechaEnPalabras } from '@/lib/formato'
import type { ColorPlan } from '@/types'

import type { BeneficioPortal, PlanPortal } from './api'

// Cómo se le dice a la familia en qué está su plan y qué le cubre: las condiciones se dicen de
// frente (PRODUCT.md), nunca con «ilimitado».

/** Los peludos del plan, como se nombran en una frase: «Luna y Michi». */
function peludos(p: PlanPortal): string {
  const nombres = p.mascotas.map((m) => m.mascota)
  return nombres.length <= 1 ? (nombres[0] ?? 'tus peludos') : `${nombres.slice(0, -1).join(', ')} y ${nombres[nombres.length - 1]}`
}

/** «21 de enero de 2027»: la fecha dicha como se dice, igual que en el resto del portal. */
const FECHA_CON_ANIO = new Intl.DateTimeFormat('es-CO', { day: 'numeric', month: 'long', year: 'numeric' })
function fechaDicha(iso: string): string {
  const [anio, mes, dia] = iso.slice(0, 10).split('-').map(Number)
  return FECHA_CON_ANIO.format(new Date(anio, mes - 1, dia))
}

/** El estado del plan dicho en una frase, con qué hacer (las condiciones se dicen de frente).
 * `cuotasVencidas` es null mientras no se sabe (la línea no llegó o falló): la frase no
 * inventa un número ni dice que no hay ninguna. */
export function frase(p: PlanPortal | null, cuotasVencidas: number | null): string {
  if (p === null) return 'Aún no tienes un plan activo. Escríbenos por WhatsApp para afiliarte.'
  const cuotas = cuotasVencidas === 1 ? 'Tu cuota vencida' : `Tus ${cuotasVencidas} cuotas vencidas`
  switch (p.estado) {
    case 'activa':
      // En la espera para reactivar ya salió de la pausa, pero aún no cubre: la hora la dice el aviso.
      if (p.cobertura_vuelve) return 'Tu plan salió de la pausa.'
      return `Tu plan está al día. Se renueva el ${fechaDicha(p.fecha_renovacion)}.`
    case 'en_mora':
      // Respuesta 47 de TIMU: en los días de gracia la familia conserva todo el plan.
      return 'Tienes cuotas vencidas. Mientras tanto sigues con todos los servicios del plan; págalas para que no se pause.'
    case 'congelada':
      // Respuestas 48 y 59 de TIMU: la cobertura no vuelve al pagar, sino 24 horas hábiles después.
      if (cuotasVencidas === null) {
        return `Tus cuotas vencidas pausaron el plan. Al pagar, la cobertura de ${peludos(p)} vuelve 24 horas hábiles después.`
      }
      return cuotasVencidas > 0
        ? `${cuotas} ${cuotasVencidas === 1 ? 'pausó' : 'pausaron'} el plan. Al pagar, la cobertura de ${peludos(p)} vuelve 24 horas hábiles después.`
        : 'Tu plan está en pausa. Escríbenos por WhatsApp para reactivarlo.'
    case 'cancelada':
      return 'Tu plan está cancelado. Escríbenos por WhatsApp si quieres volver.'
    default:
      // No se llega desde el Inicio: con la afiliación por aprobar, antes sale el aviso de que está en
      // revisión (`afiliacionSinActivar`). No promete un WhatsApp que nada envía (unidad 8d-3, IF-29).
      return 'Tu afiliación está en proceso.'
  }
}

/** Por qué no se puede agendar desde el portal ahora, o null si se puede. Lo dice el backend
 * (`motivo_sin_agendar`, DEU-2); aquí solo lo que no es del plan: que aún carga o que no hay. */
export function motivoSinAgendar(p: PlanPortal | null | undefined): string | null {
  if (p === undefined) return 'Cargando tu plan…'
  if (p === null) return 'Necesitas un plan activo para agendar.'
  return p.motivo_sin_agendar
}

/** Lo que le queda de un beneficio: «le quedan 4 de 6 este año» o «sin tope de usos este mes». En carencia
 * aún no le queda nada que usar: lo que da y desde qué día, «1 al mes desde el 9 de enero». */
export function cupo(b: BeneficioPortal): string {
  if (b.empieza) {
    const da = b.cupo === null ? 'sin tope de usos' : `${b.cupo} al ${b.periodo === 'anual' ? 'año' : 'mes'}`
    return `${da} desde el ${fechaEnPalabras(b.empieza)}`
  }
  const periodo = b.periodo === 'anual' ? 'este año' : 'este mes'
  if (b.disponibles === null) return `sin tope de usos ${periodo}`
  return `le ${b.disponibles === 1 ? 'queda' : 'quedan'} ${b.disponibles} de ${b.cupo} ${periodo}`
}

/**
 * El estado del plan con las palabras de la frase: para la familia, «congelada» es «en pausa»
 * (la misma palabra en la pastilla y en la frase), con tono de aviso. El panel conserva el
 * término del equipo en `lib/estados.ts`.
 */
const ESTADOS: Record<string, { label: string; tono: Tono }> = {
  activa: { label: 'Activo', tono: 'ok' },
  en_mora: { label: 'Cuotas vencidas', tono: 'alerta' },
  congelada: { label: 'En pausa', tono: 'alerta' },
  cancelada: { label: 'Cancelado', tono: 'peligro' },
}
/** `coberturaVuelve`: en la espera de 24 horas hábiles tras pagar (respuestas 48 y 59 de TIMU) el
 * contrato ya está activo pero aún no cubre; la insignia dice cuándo vuelve, no «Activo». */
export function estadoDelPlan(estado: string, coberturaVuelve?: string | null): { label: string; tono: Tono } {
  if (estado === 'activa' && coberturaVuelve) return { label: `Vuelve el ${fechaCompacta(diaISO(coberturaVuelve))}`, tono: 'info' }
  return ESTADOS[estado] ?? { label: 'En proceso', tono: 'info' }
}

/** Los planes de la familia, una vez cada uno, con su color y sus peludos. */
export function planesDe(p: PlanPortal): { nombre: string; color: ColorPlan; mascotas: string[] }[] {
  const planes = new Map<string, { nombre: string; color: ColorPlan; mascotas: string[] }>()
  for (const m of p.mascotas) {
    const actual = planes.get(m.plan) ?? { nombre: m.plan, color: m.color, mascotas: [] }
    planes.set(m.plan, { ...actual, mascotas: [...actual.mascotas, m.mascota] })
  }
  return [...planes.values()]
}

/** Lo que dice la línea cuando no hay nada después de hoy. */
export function finDeLinea(p: PlanPortal | null | undefined, peludo?: string): string {
  const pausado = p?.estado === 'congelada'
  // La línea de un peludo no lleva cuotas (son de la familia): no se le prometen.
  if (peludo) {
    return pausado
      ? `Al ponerte al día, aquí aparecen las vacunas, desparasitaciones y visitas que agendes para ${peludo}.`
      : `Nada más programado. Cuando agendes una visita para ${peludo}, aparece aquí.`
  }
  return pausado
    ? 'Al ponerte al día, aquí aparecen tus próximas cuotas y las visitas que agendes para tus peludos.'
    : 'Nada más programado. Cuando agendes una visita para tus peludos, aparece aquí.'
}

/** Junto al saldo: qué cambia al pagar lo vencido. */
export function alPagar(p: PlanPortal | null | undefined): string | null {
  if (p?.estado === 'congelada') return 'Al pagar lo vencido, tu plan sale de la pausa y la cobertura vuelve 24 horas hábiles después.'
  if (p?.estado === 'en_mora') return 'Al pagar lo vencido, tu plan no se pausa.'
  return null
}
