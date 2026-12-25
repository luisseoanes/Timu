import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render } from '@testing-library/react'
import type { ReactElement, ReactNode } from 'react'
import { MemoryRouter, type InitialEntry } from 'react-router-dom'

import { AuthProvider } from '@/features/auth'

/** Cliente nuevo por prueba y sin reintentos: una prueba no debe esperar backoff. Sin memoria entre pantallas,
 * salvo `conMemoria`, como el del panel: para lo que se vería un instante al volver a abrir algo. */
export function crearQueryClient(conMemoria = false) {
  return new QueryClient({
    defaultOptions: { queries: { retry: false, ...(conMemoria ? {} : { gcTime: 0 }) }, mutations: { retry: false } },
  })
}

export function envolver(ui: ReactNode, { ruta = '/' as InitialEntry, conMemoria = false } = {}) {
  return (
    <QueryClientProvider client={crearQueryClient(conMemoria)}>
      <MemoryRouter initialEntries={[ruta]}>
        <AuthProvider>{ui}</AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>
  )
}

export function renderizar(ui: ReactElement, opciones?: { ruta?: InitialEntry; conMemoria?: boolean }) {
  return render(envolver(ui, opciones))
}
