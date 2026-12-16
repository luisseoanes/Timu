import { useQuery } from '@tanstack/react-query'

import { api } from '@/api/client'
import type { CanalesPublicos, DatosTimuRead, EstadoEnlace, MiembroEquipo } from '@/types'

/** Personas del equipo interno para asignar (GET /auth/equipo, abierto a todo perfil interno). */
export function useEquipo(rol?: string) {
  return useQuery({
    queryKey: ['equipo', rol ?? null],
    staleTime: 5 * 60 * 1000,
    queryFn: async () => (await api.get<MiembroEquipo[]>('/auth/equipo', { params: { rol } })).data,
  })
}

/**
 * Si el enlace de recuperación o de activación sirve, sin gastarlo (POST /auth/enlace: el
 * token va en el cuerpo, no en la URL). Comparte el límite estricto del ingreso, así que no
 * se reintenta solo: la pantalla ofrece «Reintentar».
 */
export function useEstadoEnlace(token: string) {
  return useQuery({
    queryKey: ['enlace', token],
    enabled: token !== '',
    retry: false,
    staleTime: Infinity,
    queryFn: async () => (await api.post<EstadoEnlace>('/auth/enlace', { token })).data,
  })
}

/**
 * Qué sale hoy (GET /comunicaciones/canales, sin sesión): si hay correo y si sale cada plantilla
 * que prometen el ingreso, la recuperación y el registro en línea. Solo sí o no, sin el porqué
 * (unidad 8d-3). Si no se pudo saber, no se promete nada.
 */
export function useCanales() {
  return useQuery({
    queryKey: ['canales'],
    staleTime: 60 * 1000,
    queryFn: async () => (await api.get<CanalesPublicos>('/comunicaciones/canales')).data,
  })
}

/** El WhatsApp de TIMU de los Datos de TIMU (GET /institucional, público), para quien no puede
 * recibir el enlace. La misma consulta que la portada. */
export function useWhatsAppTimu() {
  return useQuery({
    queryKey: ['portada', 'institucional'],
    staleTime: 5 * 60_000,
    queryFn: async () => (await api.get<DatosTimuRead>('/institucional')).data,
  })
}
