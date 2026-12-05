import { isAxiosError } from 'axios'
import { Suspense, useEffect, useState } from 'react'
import { NavLink, Outlet } from 'react-router-dom'

import { CargandoPantalla } from '@/components/CargandoPantalla'
import { Icono, type NombreIcono } from '@/components/Icono'
import { MarcaTimu } from '@/components/MarcaTimu'
import { MenuCuenta } from '@/components/MenuCuenta'
import { ID_CONTENIDO, SaltarAlContenido } from '@/components/SaltarAlContenido'
import { useAuth } from '@/features/auth'

import { useMiFamilia } from './api'
import { ConWhatsApp } from './Contacto'

const NAV: { to: string; label: string; icono: NombreIcono; end?: boolean }[] = [
  { to: '/portal', label: 'Inicio', icono: 'portal', end: true },
  { to: '/portal/mascotas', label: 'Peludos', icono: 'huella' },
  { to: '/portal/citas', label: 'Citas', icono: 'calendario' },
  { to: '/portal/pagos', label: 'Pagos', icono: 'pago' },
  { to: '/portal/datos', label: 'Mis datos', icono: 'usuario' },
]

const MOVIL = '(max-width: 899px)'

function esMovil(): boolean {
  return typeof window.matchMedia === 'function' && window.matchMedia(MOVIL).matches
}

function useMovil(): boolean {
  const [movil, setMovil] = useState(esMovil)
  useEffect(() => {
    if (typeof window.matchMedia !== 'function') return
    const consulta = window.matchMedia(MOVIL)
    const cambiar = () => setMovil(consulta.matches)
    consulta.addEventListener('change', cambiar)
    return () => consulta.removeEventListener('change', cambiar)
  }, [])
  return movil
}

/**
 * Portal de las familias afiliadas (R3-POR-01). La misma estructura que el panel: barra marina
 * con los destinos y la cuenta y, por debajo de 900 px, los destinos en una barra inferior al
 * alcance del pulgar. Los cinco caben siempre: no hay «Más».
 */
export function PortalLayout() {
  const { usuario, logout } = useAuth()
  const movil = useMovil()
  // Una cuenta cuya familia se dio de baja (también la de una afiliación rechazada, unidad 66) no
  // tiene portal: `mi-familia` responde 404 y cada página fallaría por su lado.
  const familia = useMiFamilia()
  const sinFamilia = isAxiosError(familia.error) && familia.error.response?.status === 404

  const destinos = NAV.map((n) => (
    <NavLink key={n.to} to={n.to} end={n.end}>
      {movil && <Icono nombre={n.icono} size={22} />}
      {n.label}
    </NavLink>
  ))

  return (
    <div className="shell portal" data-movil={movil}>
      <SaltarAlContenido />
      <header className="barra-marca">
        <MarcaTimu claro compacta />
        {!movil && (
          <nav className="modulos" aria-label="Portal">
            {destinos}
          </nav>
        )}
        <MenuCuenta nombre={usuario?.nombre} detalle="Portal de familias" alSalir={logout} />
      </header>
      <main id={ID_CONTENIDO} className="contenido portal-contenido" tabIndex={-1}>
        {sinFamilia ? (
          <section className="pila portal-sin-familia" aria-labelledby="portal-sin-familia">
            <h1 id="portal-sin-familia">Tu cuenta ya no tiene una afiliación activa</h1>
            <p className="portal-aviso">
              <ConWhatsApp texto="Si tienes dudas, escríbenos por WhatsApp." />
            </p>
          </section>
        ) : (
          <Suspense fallback={<CargandoPantalla />}>
            <Outlet />
          </Suspense>
        )}
      </main>
      {movil && (
        <nav className="barra-inferior" aria-label="Portal">
          {destinos}
        </nav>
      )}
    </div>
  )
}
