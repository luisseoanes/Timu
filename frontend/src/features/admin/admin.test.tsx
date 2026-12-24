import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { beforeEach, describe, expect, it } from 'vitest'

import { AdminPage } from './AdminPage'
import { PLAN, USUARIO_ADMIN } from '@/test/handlers'
import { obligacion } from '@/test/obligacion'
import { server } from '@/test/server'
import { renderizar } from '@/test/utils'

const API = '*/api/v1'

const OPERADOR = { id: 'u2', email: 'op@timu.co', telefono: null, nombre: 'Carlos Peña', rol: 'administracion', perfiles: ['administracion'], activo: true }
const RECUENTOS = { equipo: 2, aliadas: 0, familias: 5, inactivos: 1 }

beforeEach(() => {
  server.use(
    http.get(`${API}/auth/usuarios/recuentos`, () => HttpResponse.json(RECUENTOS)),
    http.get(`${API}/auth/usuarios`, () => HttpResponse.json({ items: [], total: 0, limit: 25, offset: 0 })),
  )
})

describe('AdminPage', () => {
  it('el índice agrupa las diez secciones en cuatro apartados y marca la abierta (DEU-76)', async () => {
    renderizar(<AdminPage />, { ruta: '/panel/admin' })
    const indice = await screen.findByRole('navigation', { name: 'Secciones de administración' })
    const apartado = (titulo: string) => within(indice).getByRole('list', { name: titulo })
    const nombres = (titulo: string) => within(apartado(titulo)).getAllByRole('link').map((l) => l.textContent)
    expect(nombres('Equipo')).toEqual(['Usuarios'])
    expect(nombres('Planes y catálogos')).toEqual(['Planes', 'Catálogos'])
    expect(nombres('Automatizaciones')).toEqual(['Reglas', 'Plantillas de WhatsApp', 'Guion del asistente', 'Encuestas', 'Inteligencia artificial'])
    expect(nombres('TIMU y privacidad')).toEqual(['Datos de TIMU', 'Supresión de datos'])
    expect(within(indice).getByRole('link', { name: 'Usuarios' })).toHaveAttribute('aria-current', 'page')
    expect(within(indice).getByRole('link', { name: 'Supresión de datos' })).toHaveAttribute('href', '/panel/admin?pestana=supresion')
  })

  it('en el celular el índice es un selector que abre la sección (DEU-76)', async () => {
    const user = userEvent.setup()
    renderizar(<AdminPage />, { ruta: '/panel/admin' })
    await user.selectOptions(await screen.findByRole('combobox', { name: 'Sección' }), 'Supresión de datos')
    expect(await screen.findByLabelText('Documento del titular')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Supresión de datos' })).toHaveAttribute('aria-current', 'page')
  })

  it('cambia el perfil de un usuario, y no deja cambiarse ni desactivarse a sí mismo', async () => {
    let cambio: unknown = null
    server.use(
      http.get(`${API}/auth/usuarios`, () => HttpResponse.json({ items: [{ ...USUARIO_ADMIN, telefono: null }, OPERADOR], total: 2, limit: 25, offset: 0 })),
      http.patch(`${API}/auth/usuarios/u2`, async ({ request }) => {
        cambio = await request.json()
        return HttpResponse.json({ ...OPERADOR, rol: 'medico', perfiles: ['medico'] })
      }),
    )
    const user = userEvent.setup()
    renderizar(<AdminPage />)
    await user.click(await screen.findByRole('button', { name: 'Cambiar perfiles de Carlos Peña' }))
    const ventana = await screen.findByRole('dialog', { name: 'Perfiles de Carlos Peña' })
    // Una cuenta de clínica aliada necesita su clínica: no se ofrece aquí, solo al crearla.
    expect(within(ventana).queryByRole('checkbox', { name: 'Clínica aliada' })).not.toBeInTheDocument()
    const guardar = within(ventana).getByRole('button', { name: 'Guardar' })
    expect(guardar).toBeDisabled()
    // Sin ningún perfil no entraría a nada: el último no se desmarca.
    expect(within(ventana).getByRole('checkbox', { name: 'Administración' })).toBeDisabled()
    await user.click(within(ventana).getByRole('checkbox', { name: 'Médico veterinario' }))
    await user.click(within(ventana).getByRole('checkbox', { name: 'Administración' }))
    // Cambiarlo cierra sus sesiones: nada se envía hasta guardarlo.
    expect(cambio).toBeNull()
    await user.click(guardar)
    await waitFor(() => expect(cambio).toEqual({ rol: 'medico', perfiles: ['medico'] }))
    const yo = screen.getByText('Tú').closest('tr')!
    expect(within(yo).queryByRole('button', { name: /cambiar perfiles/i })).not.toBeInTheDocument()
    expect(within(yo).queryByRole('button', { name: /desactivar/i })).not.toBeInTheDocument()
  })

  it('da a una persona varios perfiles y elige el principal', obligacion('12-09'), async () => {
    // Respuesta 51: tres personas de TIMU llevan Administración y además otra función.
    let cambio: unknown = null
    const LAURA = { ...OPERADOR, id: 'u4', nombre: 'Laura Gómez', rol: 'comercial', perfiles: ['comercial', 'administracion'] }
    server.use(
      http.get(`${API}/auth/usuarios`, () => HttpResponse.json({ items: [OPERADOR, LAURA], total: 2, limit: 25, offset: 0 })),
      http.patch(`${API}/auth/usuarios/u2`, async ({ request }) => {
        cambio = await request.json()
        return HttpResponse.json(OPERADOR)
      }),
    )
    const user = userEvent.setup()
    renderizar(<AdminPage />)
    // La fila dice el principal y los demás.
    const fila = (await screen.findByText('Laura Gómez')).closest('tr')!
    expect(within(fila).getByText(/Comercial/)).toHaveTextContent('Comercial · también Administración')

    await user.click(screen.getByRole('button', { name: 'Cambiar perfiles de Carlos Peña' }))
    const ventana = await screen.findByRole('dialog', { name: 'Perfiles de Carlos Peña' })
    // Con un solo perfil no hay principal que elegir.
    expect(within(ventana).queryByRole('radio')).not.toBeInTheDocument()
    await user.click(within(ventana).getByRole('checkbox', { name: 'Atención al Afiliado' }))
    expect(within(ventana).getByRole('radio', { name: 'Administración como perfil principal' })).toBeChecked()
    await user.click(within(ventana).getByRole('radio', { name: 'Atención al Afiliado como perfil principal' }))
    // El Administrador de la plataforma va solo: marcarlo deja solo ese, y marcar otro lo quita.
    await user.click(within(ventana).getByRole('checkbox', { name: 'Administrador de la plataforma' }))
    expect(within(ventana).getByRole('checkbox', { name: 'Administración' })).not.toBeChecked()
    await user.click(within(ventana).getByRole('checkbox', { name: 'Administración' }))
    expect(within(ventana).getByRole('checkbox', { name: 'Administrador de la plataforma' })).not.toBeChecked()
    await user.click(within(ventana).getByRole('checkbox', { name: 'Atención al Afiliado' }))
    await user.click(within(ventana).getByRole('radio', { name: 'Atención al Afiliado como perfil principal' }))
    await user.click(within(ventana).getByRole('button', { name: 'Guardar' }))
    await waitFor(() => expect(cambio).toEqual({ rol: 'atencion_cliente', perfiles: ['administracion', 'atencion_cliente'] }))
  })

  it('las vistas llevan su recuento y piden su grupo, con la búsqueda', async () => {
    const pedidas: string[] = []
    server.use(
      http.get(`${API}/auth/usuarios`, ({ request }) => {
        const p = new URL(request.url).searchParams
        pedidas.push(`${p.get('grupo')}|${p.get('q') ?? ''}`)
        return HttpResponse.json({ items: [], total: 0, limit: 25, offset: 0 })
      }),
    )
    const user = userEvent.setup()
    renderizar(<AdminPage />)
    expect(await screen.findByText('No hay nadie activo en el equipo.')).toBeInTheDocument()
    await user.click(await screen.findByRole('button', { name: 'Familias 5' }))
    expect(await screen.findByText('Ninguna familia tiene acceso al portal todavía.')).toBeInTheDocument()
    await user.type(screen.getByLabelText('Buscar usuarios'), 'ana')
    await waitFor(() => expect(pedidas).toContain('familias|ana'))
    expect(pedidas[0]).toBe('equipo|')
    expect(await screen.findByText('Nadie de esta vista coincide con la búsqueda.')).toBeInTheDocument()
  })

  it('desactiva tras confirmarlo en rojo y reactiva desde inactivos', async () => {
    const cambios: unknown[] = []
    server.use(
      http.get(`${API}/auth/usuarios`, ({ request }) =>
        HttpResponse.json({
          items: [new URL(request.url).searchParams.get('grupo') === 'inactivos' ? { ...OPERADOR, activo: false } : OPERADOR],
          total: 1,
          limit: 25,
          offset: 0,
        }),
      ),
      http.patch(`${API}/auth/usuarios/u2`, async ({ request }) => {
        cambios.push(await request.json())
        return HttpResponse.json(OPERADOR)
      }),
    )
    const user = userEvent.setup()
    renderizar(<AdminPage />)
    await user.click(await screen.findByRole('button', { name: 'Desactivar a Carlos Peña' }))
    const ventana = await screen.findByRole('dialog', { name: 'Desactivar a Carlos Peña' })
    expect(cambios).toEqual([])
    const confirmar = within(ventana).getByRole('button', { name: 'Desactivar' })
    expect(confirmar).toHaveClass('btn-peligro')
    await user.click(confirmar)
    await waitFor(() => expect(cambios).toEqual([{ activo: false }]))
    await user.click(screen.getByRole('button', { name: 'Inactivos 1' }))
    await user.click(await screen.findByRole('button', { name: 'Activar a Carlos Peña' }))
    await waitFor(() => expect(cambios).toEqual([{ activo: false }, { activo: true }]))
  })

  it('gestiona a todo el equipo: en la fila y al crear se ofrecen los siete perfiles', obligacion('12-07'), async () => {
    // Sección 12: Gerencia y Atención también se crean y se cambian desde aquí, y el auxiliar
    // veterinario (unidad 59).
    const PERFILES = [
      'Administrador de la plataforma',
      'Gerencia',
      'Comercial',
      'Atención al Afiliado',
      'Administración',
      'Médico veterinario',
      'Auxiliar veterinario',
    ]
    const ATENCION = { ...OPERADOR, id: 'u3', nombre: 'Mariana Ortiz', rol: 'atencion_cliente', perfiles: ['atencion_cliente'] }
    let cambio: unknown = null
    server.use(
      http.get(`${API}/auth/usuarios`, () => HttpResponse.json({ items: [ATENCION], total: 1, limit: 25, offset: 0 })),
      http.patch(`${API}/auth/usuarios/u3`, async ({ request }) => {
        cambio = await request.json()
        return HttpResponse.json({ ...ATENCION, rol: 'gerencia', perfiles: ['gerencia'] })
      }),
    )
    const user = userEvent.setup()
    renderizar(<AdminPage />)
    await user.click(await screen.findByRole('button', { name: 'Cambiar perfiles de Mariana Ortiz' }))
    const ventana = await screen.findByRole('dialog', { name: 'Perfiles de Mariana Ortiz' })
    expect(within(ventana).getAllByRole('checkbox').map((c) => c.closest('label')!.textContent)).toEqual(PERFILES)
    await user.click(within(ventana).getByRole('checkbox', { name: 'Gerencia' }))
    await user.click(within(ventana).getByRole('checkbox', { name: 'Atención al Afiliado' }))
    await user.click(within(ventana).getByRole('button', { name: 'Guardar' }))
    await waitFor(() => expect(cambio).toEqual({ rol: 'gerencia', perfiles: ['gerencia'] }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    await user.click(screen.getByRole('button', { name: /nuevo usuario/i }))
    const modal = await screen.findByRole('dialog')
    expect(within(modal).getAllByRole('checkbox').map((c) => c.closest('label')!.textContent)).toEqual([...PERFILES, 'Clínica aliada'])
  })

  it('al crear un usuario dice si «¿Olvidaste tu contraseña?» le enviaría el enlace', async () => {
    // Unidad 8d-3 (IP-31): remitía a la recuperación aunque no saliera por ningún canal.
    const canales = { correo: true, codigo_ingreso: true, recuperar_clave: true, completar_afiliacion: true }
    for (const [cambio, texto] of [
      [{}, /la persona puede cambiarla con «¿Olvidaste tu contraseña\?»/],
      [{ correo: false }, /Si la cuenta no tiene celular, «¿Olvidaste tu contraseña\?» no le enviará el enlace hasta que se configure el correo de la plataforma\./],
      [{ recuperar_clave: false }, /Si la cuenta no tiene correo, «¿Olvidaste tu contraseña\?» no le enviará el enlace hasta que se apruebe la plantilla «Recuperar la contraseña»\./],
      [{ correo: false, recuperar_clave: false }, /Hoy «¿Olvidaste tu contraseña\?» no le enviaría el enlace por ningún canal\./],
    ] as const) {
      server.use(
        http.get(`${API}/auth/usuarios`, () => HttpResponse.json({ items: [], total: 0, limit: 200, offset: 0 })),
        http.get(`${API}/comunicaciones/canales`, () => HttpResponse.json({ ...canales, ...cambio })),
      )
      const user = userEvent.setup()
      const { unmount } = renderizar(<AdminPage />)
      await user.click(await screen.findByRole('button', { name: /nuevo usuario/i }))
      expect(await within(await screen.findByRole('dialog')).findByText(texto)).toBeInTheDocument()
      unmount()
    }
    // Si no se pudo saber qué sale, no promete la recuperación.
    server.use(http.get(`${API}/comunicaciones/canales`, () => new HttpResponse(null, { status: 503 })))
    const user = userEvent.setup()
    renderizar(<AdminPage />)
    await user.click(await screen.findByRole('button', { name: /nuevo usuario/i }))
    const modal = await screen.findByRole('dialog')
    expect(await within(modal).findByText('Comparte la contraseña inicial por un canal seguro.')).toBeInTheDocument()
    expect(within(modal).queryByText(/¿Olvidaste tu contraseña\?/)).not.toBeInTheDocument()
  })

  it('crea un usuario de clínica aliada con su clínica', async () => {
    let creado: unknown = null
    server.use(
      http.get(`${API}/auth/usuarios`, () => HttpResponse.json({ items: [], total: 0, limit: 200, offset: 0 })),
      // La ruta del Administrador: la lista entera de la red le responde 403, y no podía dar acceso a ninguna.
      http.get(`${API}/aliadas/nombres`, () => HttpResponse.json([{ id: 'cl1', nombre: 'Clínica Norte', ciudad: 'Bogotá' }])),
      http.post(`${API}/auth/usuarios`, async ({ request }) => {
        creado = await request.json()
        return HttpResponse.json({}, { status: 201 })
      }),
    )
    const user = userEvent.setup()
    renderizar(<AdminPage />)
    await user.click(await screen.findByRole('button', { name: /nuevo usuario/i }))
    const modal = await screen.findByRole('dialog')
    await user.type(within(modal).getByLabelText('Nombre'), 'Recepción Norte')
    await user.type(within(modal).getByLabelText('Correo'), 'norte@aliada.co')
    // La clínica aliada va sola: marcarla quita Administración, que viene marcada.
    await user.click(within(modal).getByRole('checkbox', { name: 'Clínica aliada' }))
    expect(within(modal).getByRole('checkbox', { name: 'Administración' })).not.toBeChecked()
    await user.type(within(modal).getByLabelText('Contraseña inicial'), 'segura1234')
    await waitFor(() => expect(within(modal).getByRole('option', { name: 'Clínica Norte' })).toBeInTheDocument())
    await user.selectOptions(within(modal).getByRole('combobox', { name: 'Clínica aliada' }), 'cl1')
    await user.click(within(modal).getByRole('button', { name: 'Crear usuario' }))
    await waitFor(() =>
      expect(creado).toEqual({
        nombre: 'Recepción Norte',
        email: 'norte@aliada.co',
        rol: 'aliada',
        perfiles: ['aliada'],
        password: 'segura1234',
        clinica_aliada_id: 'cl1',
      }),
    )
  })

  it('crea un usuario con dos perfiles', obligacion('12-09'), async () => {
    let creado: unknown = null
    server.use(
      http.post(`${API}/auth/usuarios`, async ({ request }) => {
        creado = await request.json()
        return HttpResponse.json({}, { status: 201 })
      }),
    )
    const user = userEvent.setup()
    renderizar(<AdminPage />)
    await user.click(await screen.findByRole('button', { name: /nuevo usuario/i }))
    const modal = await screen.findByRole('dialog')
    await user.type(within(modal).getByLabelText('Nombre'), 'Laura Gómez')
    await user.type(within(modal).getByLabelText('Correo'), 'laura@timu.co')
    await user.type(within(modal).getByLabelText('Contraseña inicial'), 'segura1234')
    await user.click(within(modal).getByRole('checkbox', { name: 'Comercial' }))
    await user.click(within(modal).getByRole('radio', { name: 'Comercial como perfil principal' }))
    await user.click(within(modal).getByRole('button', { name: 'Crear usuario' }))
    await waitFor(() =>
      expect(creado).toEqual({ nombre: 'Laura Gómez', email: 'laura@timu.co', rol: 'comercial', perfiles: ['administracion', 'comercial'], password: 'segura1234' }),
    )
  })

  it('muestra los planes con sus beneficios', async () => {
    server.use(
      http.get(`${API}/auth/usuarios`, () => HttpResponse.json({ items: [], total: 0, limit: 200, offset: 0 })),
      http.get(`${API}/planes`, () =>
        HttpResponse.json([
          {
            ...PLAN,
            beneficios: [{ id: 'b1', beneficio_codigo: 'consulta_medica', nombre: 'Consulta médica', cupo: 6, periodo_cupo: 'anual', cobertura_pct: 100, copago: '0' }],
          },
        ]),
      ),
    )
    const user = userEvent.setup()
    renderizar(<AdminPage />)
    await user.click(await screen.findByRole('link', { name: 'Planes' }))
    await user.click(await screen.findByRole('link', { name: 'Colita Feliz' }))
    const ficha = screen.getByRole('region', { name: 'Plan abierto' })
    const beneficio = (await within(ficha).findByText('6 al año')).closest('tr')!
    expect(within(beneficio).getByRole('cell', { name: /consulta/i })).toBeInTheDocument()
  })

  it('una versión de prompt sólo se activa si pasa todos sus casos', async () => {
    server.use(
      http.get(`${API}/auth/usuarios`, () => HttpResponse.json({ items: [], total: 0, limit: 200, offset: 0 })),
      http.get(`${API}/ia/consumo`, () => HttpResponse.json({ mes: '2026-10', gasto_usd: 12.5, presupuesto_usd: 50, disponible_usd: 37.5, por_prompt: [] })),
      http.get(`${API}/ia/prompts`, () =>
        HttpResponse.json([{ id: 'pr1', codigo: 'comercial_guion', version: 2, sistema: 'Eres el asesor…', estado: 'borrador', nota: null, evaluado_en: null, evaluacion: {} }]),
      ),
      http.get(`${API}/ia/casos`, () => HttpResponse.json([])),
      http.get(`${API}/ia/consultas`, () => HttpResponse.json([])),
      http.post(`${API}/ia/prompts/pr1/evaluacion`, () =>
        HttpResponse.json({ total: 2, aprobados: 1, detalle: [{ caso: 'Precio', aprobado: false, motivo: 'alcance distinto' }], en: '' }),
      ),
    )
    const user = userEvent.setup()
    renderizar(<AdminPage />)
    await user.click(await screen.findByRole('link', { name: 'Inteligencia artificial' }))
    expect(await screen.findByText(/^US\$\s12,50$/)).toBeInTheDocument()
    const activar = await screen.findByRole('button', { name: 'Activar' })
    expect(activar).toBeDisabled()
    await user.click(screen.getByRole('button', { name: 'Correr casos' }))
    const aviso = await screen.findByRole('status')
    expect(aviso).toHaveTextContent('1 de 2 casos aprobados')
    expect(within(aviso).getByRole('listitem')).toHaveTextContent('alcance distinto · Precio')
    expect(activar).toBeDisabled()
  })
})
