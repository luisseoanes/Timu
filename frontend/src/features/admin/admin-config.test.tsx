import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'

import { AdminPage } from './AdminPage'
import { PLAN as PLAN_TIMU } from '@/test/handlers'
import { obligacion } from '@/test/obligacion'
import { server } from '@/test/server'
import { renderizar } from '@/test/utils'

const API = '*/api/v1'

const base = [
  http.get(`${API}/auth/usuarios/recuentos`, () => HttpResponse.json({ equipo: 0, aliadas: 0, familias: 0, inactivos: 0 })),
  http.get(`${API}/auth/usuarios`, () => HttpResponse.json({ items: [], total: 0, limit: 25, offset: 0 })),
]

const PLAN = {
  ...PLAN_TIMU,
  beneficios: [{ id: 'b1', beneficio_codigo: 'consulta_medica', nombre: 'Consulta médica', cupo: 6, periodo_cupo: 'anual', cobertura_pct: 100, copago: '0' }],
  adicionales: [
    { id: 'a1', nombre: 'Servicio fúnebre', cubre: '100 %', detalle: null, carencia_dias: 30, tercero: false },
    { id: 'a2', nombre: 'Baño y peluquería', cubre: '30 %', detalle: 'Con un tercero.', carencia_dias: null, tercero: true },
  ],
}

/** Abre la ficha de un registro desde la URL (`?plan=p1`, `?regla=rg1`), que lleva a su sección, y espera a su título. */
async function abrirFicha(ruta: string, region: string, titulo: string) {
  const user = userEvent.setup()
  renderizar(<AdminPage />, { ruta })
  const ficha = await screen.findByRole('region', { name: region })
  await within(ficha).findByRole('heading', { level: 2, name: titulo })
  return { user, ficha }
}

async function abrirPestana(nombre: string) {
  const user = userEvent.setup()
  renderizar(<AdminPage />)
  await user.click(await screen.findByRole('link', { name: nombre }))
  return user
}

describe('Administración: planes', () => {
  it('abre un plan con sus tarifas por número de peludos, los periodos largos y las ciudades', async () => {
    server.use(...base, http.get(`${API}/planes`, () => HttpResponse.json([PLAN])))
    const user = await abrirPestana('Planes')
    expect(await screen.findByText(/Abre un plan para ver/)).toBeInTheDocument()
    await user.click(await screen.findByRole('link', { name: 'Colita Feliz' }))
    const ficha = screen.getByRole('region', { name: 'Plan abierto' })
    expect(await within(ficha).findByText('Bogotá · Medellín')).toBeInTheDocument()
    const tarifas = within(ficha).getByLabelText('Tarifas de Colita Feliz')
    expect(within(tarifas).getByText('4 o más (c/u)')).toBeInTheDocument()
    expect(within(ficha).getByText('Anual')).toBeInTheDocument()
    // Con la ficha abierta, «Nuevo plan» deja el verde a «Editar plan».
    expect(screen.getByRole('button', { name: /nuevo plan/i })).toHaveClass('btn-suave')
    expect(within(ficha).getByRole('button', { name: 'Editar plan' })).toHaveClass('btn-primario')
  })

  it('dice las condiciones que ve quien se afilia, y que sin escribirlas el registro no las muestra', async () => {
    server.use(
      ...base,
      http.get(`${API}/planes`, () =>
        HttpResponse.json([{ ...PLAN, exclusiones: 'Excluye preexistencias.', terminos_url: 'https://timu.com.co/terminos' }]),
      ),
    )
    const { ficha } = await abrirFicha('/panel/admin?plan=p1', 'Plan abierto', 'Colita Feliz')
    const condiciones = within(ficha).getByRole('region', { name: 'Condiciones que ve quien se afilia' })
    expect(condiciones).toHaveTextContent('Sin escribir: el registro no la muestra.')
    expect(condiciones).toHaveTextContent('Excluye preexistencias.')
    expect(within(condiciones).getByRole('link', { name: 'https://timu.com.co/terminos' })).toBeInTheDocument()
  })

  it('dice la carencia de un beneficio como la leen las familias', async () => {
    // Un día son 24 horas, no «los 1 días»: el mismo texto que la portada y que los adicionales.
    const beneficios = [1, 30, 0, null].map((dias, i) => ({ ...PLAN.beneficios[0]!, id: `b${i}`, beneficio_codigo: `b${i}`, nombre: `Beneficio ${i}`, carencia_dias: dias }))
    server.use(...base, http.get(`${API}/planes`, () => HttpResponse.json([{ ...PLAN, beneficios }])))
    const { ficha } = await abrirFicha('/panel/admin?plan=p1', 'Plan abierto', 'Colita Feliz')
    const fila = (n: number) => within(ficha).getByRole('row', { name: new RegExp(`Beneficio ${n}`) })
    expect(fila(0)).toHaveTextContent('100 % · desde las 24 horas')
    expect(fila(1)).toHaveTextContent('100 % · desde los 30 días')
    expect(fila(2)).toHaveTextContent('100 % · desde el primer día')
    expect(fila(3)).toHaveTextContent(/100 %$/)
  })

  it('un cupo de cero no es «Sin tope»', async () => {
    const beneficios = [{ ...PLAN.beneficios[0]!, cupo: 0 }, { ...PLAN.beneficios[0]!, id: 'b2', beneficio_codigo: 'vacunacion', nombre: 'Vacunación', cupo: null }]
    server.use(...base, http.get(`${API}/planes`, () => HttpResponse.json([{ ...PLAN, beneficios }])))
    const { ficha } = await abrirFicha('/panel/admin?plan=p1', 'Plan abierto', 'Colita Feliz')
    expect(within(ficha).getByRole('row', { name: /Consulta médica/ })).toHaveTextContent('0 al año')
    expect(within(ficha).getByRole('row', { name: /Vacunación/ })).toHaveTextContent('Sin tope al año')
  })

  it('con la misma tarifa para cualquier número de peludos, la dice en una frase', async () => {
    const iguales = PLAN.tarifas.map((t) => ({ ...t, valor: '45000.00' }))
    server.use(...base, http.get(`${API}/planes`, () => HttpResponse.json([{ ...PLAN, tarifas: iguales }])))
    const user = await abrirPestana('Planes')
    await user.click(await screen.findByRole('link', { name: 'Colita Feliz' }))
    const ficha = screen.getByRole('region', { name: 'Plan abierto' })
    expect(await within(ficha).findByText(/por peludo, tenga la afiliación los peludos que tenga/)).toBeInTheDocument()
    expect(within(ficha).queryByLabelText('Tarifas de Colita Feliz')).not.toBeInTheDocument()
  })

  it('edita ciudades, tarifas y beneficios en un solo guardado', async () => {
    const pedidos: [string, unknown][] = []
    const registrar = (ruta: string) => async ({ request }: { request: Request }) => {
      pedidos.push([ruta, await request.json()])
      return HttpResponse.json(PLAN)
    }
    server.use(
      ...base,
      http.get(`${API}/planes`, () => HttpResponse.json([PLAN])),
      http.patch(`${API}/planes/p1`, registrar('plan')),
      http.put(`${API}/planes/p1/ciudades`, registrar('ciudades')),
      http.put(`${API}/planes/p1/tarifas`, registrar('tarifas')),
      http.put(`${API}/planes/p1/beneficios`, registrar('beneficios')),
    )
    const { user, ficha } = await abrirFicha('/panel/admin?plan=p1', 'Plan abierto', 'Colita Feliz')
    await user.click(within(ficha).getByRole('button', { name: 'Editar plan' }))
    const modal = await screen.findByRole('dialog')
    expect(within(modal).getByLabelText('4 o más (c/u)')).toHaveValue(24000)
    const uno = within(modal).getByLabelText('1 peludo')
    await user.clear(uno)
    await user.type(uno, '36000')
    await user.type(within(modal).getByLabelText('Trimestral'), '103800')
    await user.clear(within(modal).getByLabelText('Anual'))
    await user.click(within(modal).getByRole('button', { name: 'Quitar beneficio' }))
    await user.selectOptions(within(modal).getByLabelText('Agregar beneficio'), 'vacunacion')
    await user.type(within(modal).getByLabelText('Cupo (vacío = sin tope de usos)'), '4')
    // R3-PUB-04: hasta cuánto cubre por episodio y desde cuándo aplica.
    await user.type(within(modal).getByLabelText('Tope por episodio (COP, vacío = sin tope)'), '850000')
    await user.type(within(modal).getByLabelText('Aplica desde (días de afiliada)'), '30')
    expect(within(modal).getByLabelText('Color del plan')).toHaveValue('naranja')
    await user.selectOptions(within(modal).getByLabelText('Color del plan'), 'azul')
    // Las condiciones que el registro dice de frente (R3-PUB-02).
    await user.type(within(modal).getByLabelText('Carencia'), 'Sin periodo de carencia.')
    await user.type(within(modal).getByLabelText('Exclusiones'), 'Excluye preexistencias.')
    await user.click(within(modal).getByRole('button', { name: 'Guardar' }))
    await waitFor(() => expect(pedidos).toHaveLength(4))
    expect(pedidos).toEqual([
      [
        'plan',
        {
          nombre: 'Colita Feliz',
          color: 'azul',
          carencia: 'Sin periodo de carencia.',
          exclusiones: 'Excluye preexistencias.',
          terminos_url: '',
        },
      ],
      ['ciudades', ['Bogotá']],
      ['tarifas', { por_peludos: ['36000', '30500', '26000', '24000'], trimestral: '103800', semestral: '202350' }],
      [
        'beneficios',
        [
          {
            beneficio_codigo: 'vacunacion',
            cupo: 4,
            periodo_cupo: 'anual',
            cobertura_pct: 100,
            copago: '0',
            tope_episodio: '850000',
            carencia_dias: 30,
            detalle: null,
          },
        ],
      ],
    ])
  })

  it('no guarda un plan sin ciudades', async () => {
    let llamadas = 0
    server.use(
      ...base,
      http.get(`${API}/planes`, () => HttpResponse.json([PLAN])),
      http.patch(`${API}/planes/p1`, () => {
        llamadas += 1
        return HttpResponse.json(PLAN)
      }),
    )
    const { user, ficha } = await abrirFicha('/panel/admin?plan=p1', 'Plan abierto', 'Colita Feliz')
    await user.click(within(ficha).getByRole('button', { name: 'Editar plan' }))
    const modal = await screen.findByRole('dialog')
    await user.click(within(modal).getByLabelText('Bogotá'))
    await user.click(within(modal).getByRole('button', { name: 'Guardar' }))
    expect(await within(modal).findByText('Elige al menos una ciudad donde se vende el plan.')).toBeInTheDocument()
    expect(llamadas).toBe(0)
  })

  it('no guarda un plan activo al que se le quitan todos los beneficios', obligacion('6.5-06', 'un plan sin beneficios no se vende'), async () => {
    // El editor guarda en cuatro pasos, y los beneficios son el último: los otros tres quedaban guardados.
    let llamadas = 0
    server.use(
      ...base,
      http.get(`${API}/planes`, () => HttpResponse.json([PLAN])),
      http.patch(`${API}/planes/p1`, () => {
        llamadas += 1
        return HttpResponse.json(PLAN)
      }),
    )
    const { user, ficha } = await abrirFicha('/panel/admin?plan=p1', 'Plan abierto', 'Colita Feliz')
    await user.click(within(ficha).getByRole('button', { name: 'Editar plan' }))
    const modal = await screen.findByRole('dialog')
    await user.click(within(modal).getByRole('button', { name: 'Quitar beneficio' }))
    await user.click(within(modal).getByRole('button', { name: 'Guardar' }))
    expect(await within(modal).findByText('Un plan activo necesita al menos un beneficio. Desactívalo antes de quitarle todos.')).toBeInTheDocument()
    expect(llamadas).toBe(0)
  })

  it('un plan sin beneficios dice por qué no se vende y no se deja activar', async () => {
    server.use(...base, http.get(`${API}/planes`, () => HttpResponse.json([{ ...PLAN, activo: false, beneficios: [] }])))
    const { user, ficha } = await abrirFicha('/panel/admin?plan=p1', 'Plan abierto', 'Colita Feliz')
    expect(
      within(ficha).getByText('Inactivo y sin beneficios, así que no cubre nada y no se puede vender. Agrégalos con «Editar plan» y después actívalo.'),
    ).toBeInTheDocument()
    await user.click(within(ficha).getByRole('button', { name: 'Más acciones con Colita Feliz' }))
    expect(await screen.findByRole('menuitem', { name: 'Activar plan' })).toHaveAttribute('aria-disabled', 'true')
  })

  it('un plan apagado con beneficios se activa', async () => {
    let cambio: unknown = null
    server.use(
      ...base,
      http.get(`${API}/planes`, () => HttpResponse.json([{ ...PLAN, activo: false }])),
      http.patch(`${API}/planes/p1`, async ({ request }) => {
        cambio = await request.json()
        return HttpResponse.json(PLAN)
      }),
    )
    const { user, ficha } = await abrirFicha('/panel/admin?plan=p1', 'Plan abierto', 'Colita Feliz')
    expect(within(ficha).getByText('Inactivo: no se ofrece en afiliaciones nuevas.')).toBeInTheDocument()
    await user.click(within(ficha).getByRole('button', { name: 'Más acciones con Colita Feliz' }))
    await user.click(await screen.findByRole('menuitem', { name: 'Activar plan' }))
    await waitFor(() => expect(cambio).toEqual({ activo: true }))
  })

  it('crea un plan con sus tarifas, sus ciudades y sus especies, y abre su ficha', async () => {
    let creado: unknown = null
    server.use(
      ...base,
      http.get(`${API}/planes`, () => HttpResponse.json(creado ? [PLAN] : [])),
      http.post(`${API}/planes`, async ({ request }) => {
        creado = await request.json()
        return HttpResponse.json(PLAN, { status: 201 })
      }),
    )
    const user = await abrirPestana('Planes')
    await user.click(await screen.findByRole('button', { name: /nuevo plan/i }))
    const modal = await screen.findByRole('dialog')
    await user.type(within(modal).getByLabelText('Código'), 'mi_amigo_fiel')
    await user.type(within(modal).getByLabelText('Nombre'), 'Mi Amigo Fiel')
    await user.click(within(modal).getByLabelText('Bogotá'))
    await user.click(within(modal).getByLabelText('Perro'))
    for (const [campo, valor] of [
      ['1 peludo', '69000'],
      ['2 peludos (c/u)', '61000'],
      ['3 peludos (c/u)', '57500'],
      ['4 o más (c/u)', '57000'],
      ['Semestral', '393300'],
    ] as const) {
      await user.type(within(modal).getByLabelText(campo), valor)
    }
    expect(within(modal).getByLabelText('Color del plan')).toHaveValue('verde')
    await user.click(within(modal).getByRole('button', { name: 'Crear plan' }))
    await waitFor(() =>
      expect(creado).toEqual({
        codigo: 'mi_amigo_fiel',
        nombre: 'Mi Amigo Fiel',
        especies: ['perro'],
        color: 'verde',
        carencia: '',
        exclusiones: '',
        terminos_url: '',
        ciudades: ['Bogotá'],
        tarifas: { por_peludos: ['69000', '61000', '57500', '57000'], semestral: '393300' },
      }),
    )
    // Lo siguiente es configurar sus beneficios: se abre su ficha.
    const titulo = await screen.findByRole('heading', { level: 2, name: 'Colita Feliz' }, { timeout: 5000 })
    expect(titulo.closest('section')).toHaveAccessibleName('Plan abierto')
  })

  it('desactiva un plan', async () => {
    let cambio: unknown = null
    server.use(
      ...base,
      http.get(`${API}/planes`, () => HttpResponse.json([PLAN])),
      http.patch(`${API}/planes/p1`, async ({ request }) => {
        cambio = await request.json()
        return HttpResponse.json({ ...PLAN, activo: false })
      }),
    )
    const { user, ficha } = await abrirFicha('/panel/admin?plan=p1', 'Plan abierto', 'Colita Feliz')
    await user.click(within(ficha).getByRole('button', { name: 'Más acciones con Colita Feliz' }))
    await user.click(await screen.findByRole('menuitem', { name: 'Desactivar plan' }))
    await waitFor(() => expect(cambio).toEqual({ activo: false }))
  })
})

describe('Administración: catálogos', () => {
  it('desactiva una ciudad sin borrarla', async () => {
    let cambio: unknown = null
    server.use(
      ...base,
      http.get(`${API}/catalogos/ciudades`, () => HttpResponse.json([{ codigo: '11001', nombre: 'Bogotá', departamento: 'Bogotá D.C.', activa: true, modo_atencion: 'a_domicilio' }])),
      http.get(`${API}/catalogos/esquemas-preventivos`, () =>
        HttpResponse.json([{ codigo: 'rabia', especie_codigo: 'canino', tipo: 'vacuna', nombre: 'Rabia', edad_minima_semanas: 12, dosis_iniciales: 1, intervalo_inicial_dias: 0, intervalo_refuerzo_dias: 365, requiere_autorizacion: true, activo: true }]),
      ),
      http.patch(`${API}/catalogos/ciudades/11001/activo`, async ({ request }) => {
        cambio = await request.json()
        return HttpResponse.json({})
      }),
    )
    const user = await abrirPestana('Catálogos')
    // Una sola dosis no tiene intervalo inicial: nada de «1 dosis cada 0 días».
    expect(await screen.findByText(/1 dosis · refuerzo cada 365 días/)).toBeInTheDocument()
    // Apagar dice qué deja de pasar y se confirma en rojo.
    await user.click(await screen.findByRole('button', { name: 'Apagar Bogotá' }))
    const ventana = await screen.findByRole('dialog', { name: 'Apagar Bogotá' })
    expect(cambio).toBeNull()
    const confirmar = within(ventana).getByRole('button', { name: 'Apagar' })
    expect(confirmar).toHaveClass('btn-peligro')
    await user.click(confirmar)
    await waitFor(() => expect(cambio).toEqual({ activo: false }))
  })
})

describe('Administración: dónde va TIMU a casa', () => {
  const GIRARDOTA = { codigo: '05308', nombre: 'Girardota', departamento: 'Antioquia', latitud: null, longitud: null, activa: true, modo_atencion: 'a_domicilio' }

  it('cambia el modo de un municipio y dice cuántas visitas en casa siguen agendadas', obligacion('6.5-06', 'la atención según el municipio'), async () => {
    let cambio: unknown = null
    server.use(
      ...base,
      http.get(`${API}/catalogos/ciudades`, () => HttpResponse.json([GIRARDOTA])),
      http.get(`${API}/catalogos/esquemas-preventivos`, () => HttpResponse.json([])),
      http.patch(`${API}/catalogos/ciudades/05308/modo`, async ({ request }) => {
        cambio = await request.json()
        return HttpResponse.json({ ciudad: { ...GIRARDOTA, modo_atencion: 'sin_domicilio' }, visitas_en_casa_agendadas: 3 })
      }),
    )
    const user = await abrirPestana('Catálogos')
    const selector = await screen.findByRole('combobox', { name: 'Atención en casa en Girardota' })
    expect(selector).toHaveValue('a_domicilio')
    await user.selectOptions(selector, 'Sin domicilio')
    await waitFor(() => expect(cambio).toEqual({ modo_atencion: 'sin_domicilio' }))
    expect(await screen.findByRole('status')).toHaveTextContent(
      'Girardota queda sin domicilio. Siguen programadas 3 visitas en casa: Administración decide si las reprograma.',
    )
  })

  it('sin visitas agendadas no habla de reprogramar', async () => {
    server.use(
      ...base,
      http.get(`${API}/catalogos/ciudades`, () => HttpResponse.json([GIRARDOTA])),
      http.get(`${API}/catalogos/esquemas-preventivos`, () => HttpResponse.json([])),
      http.patch(`${API}/catalogos/ciudades/05308/modo`, () =>
        HttpResponse.json({ ciudad: { ...GIRARDOTA, modo_atencion: 'zona_centrica' }, visitas_en_casa_agendadas: 0 }),
      ),
    )
    const user = await abrirPestana('Catálogos')
    await user.selectOptions(await screen.findByRole('combobox', { name: 'Atención en casa en Girardota' }), 'Solo zona céntrica')
    expect(await screen.findByRole('status')).toHaveTextContent('Girardota queda solo en la zona céntrica. No hay visitas en casa programadas allí.')
  })
})

describe('Administración: qué gasta cada tipo de servicio', () => {
  // Unidad 72b, parte 2 (decidido con el usuario el 2026-12-20): se elige en una ventana que dice,
  // antes de guardar, qué cambia para los planes.
  const TIPO = { codigo: 'consulta_clinica', nombre: 'Consulta clínica', modalidad: 'clinico', duracion_min: 30, beneficio_codigo: 'consulta_medica', requiere_autorizacion: false, autorizacion_familia: false, activo: true, pasos: [] }
  const OTRO = { ...TIPO, codigo: 'consulta_domiciliaria', nombre: 'Consulta domiciliaria', modalidad: 'domiciliario' }
  const BENEFICIOS = [
    { codigo: 'consulta_medica', nombre: 'Consulta médica' },
    { codigo: 'control_post', nombre: 'Control post atención' },
  ]
  const plan = (id: string, nombre: string, codigos: string[]) => ({ ...PLAN, id, nombre, beneficios: codigos.map((c, i) => ({ ...PLAN.beneficios[0], id: `${id}-${i}`, beneficio_codigo: c })) })

  function conCatalogo(tipos: { codigo: string; beneficio_codigo: string }[], cambio: (cuerpo: unknown) => void) {
    // La API guarda el cambio: la lista que se vuelve a pedir ya lo trae.
    const guardados = tipos.map((x) => ({ ...x }))
    server.use(
      ...base,
      http.get(`${API}/catalogos/ciudades`, () => HttpResponse.json([])),
      http.get(`${API}/catalogos/esquemas-preventivos`, () => HttpResponse.json([])),
      http.get(`${API}/catalogos/tipos-servicio`, () => HttpResponse.json(guardados)),
      http.get(`${API}/catalogos/beneficios`, () => HttpResponse.json(BENEFICIOS)),
      // Un plan sin beneficios no entra: sin ninguno cargado, hoy lo cubre todo (unidad 13).
      http.get(`${API}/planes`, () => HttpResponse.json([plan('p1', 'Colita Feliz', ['consulta_medica']), plan('p2', 'Mi Amigo Fiel', ['consulta_medica', 'control_post']), plan('p3', 'Sin cargar', [])])),
      http.patch(`${API}/catalogos/tipos-servicio/consulta_clinica/beneficio`, async ({ request }) => {
        const cuerpo = (await request.json()) as { beneficio_codigo: string }
        cambio(cuerpo)
        guardados.find((x) => x.codigo === 'consulta_clinica')!.beneficio_codigo = cuerpo.beneficio_codigo
        return HttpResponse.json({ ...TIPO, beneficio_codigo: cuerpo.beneficio_codigo })
      }),
    )
  }

  it('dice lo que gasta cada tipo y, antes de guardar otro, qué deja de cubrir', obligacion('6.5-06', 'qué beneficio gasta cada tipo'), async () => {
    let cambio: unknown = null
    conCatalogo([TIPO, OTRO], (c) => (cambio = c))
    const user = await abrirPestana('Catálogos')
    expect(await screen.findByText(/En la clínica · 30 min · gasta Consulta médica/)).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Cambiar lo que gasta Consulta clínica' }))
    const ventana = await screen.findByRole('dialog', { name: 'Qué gasta Consulta clínica' })
    const guardar = within(ventana).getByRole('button', { name: 'Guardar' })
    expect(guardar).toBeDisabled()
    await user.selectOptions(within(ventana).getByLabelText('Beneficio del plan'), 'Control post atención')
    expect(ventana).toHaveTextContent('El cupo se cuenta así desde que guardes, también con lo ya agendado este periodo.')
    expect(ventana).toHaveTextContent('Colita Feliz no da Control post atención, así que deja de cubrir Consulta clínica.')
    expect(ventana).not.toHaveTextContent('Sin cargar')
    // Consulta domiciliaria sigue gastando la consulta médica: no se queda sin uso.
    expect(ventana).not.toHaveTextContent('Ningún otro tipo')
    await user.click(guardar)
    await waitFor(() => expect(cambio).toEqual({ beneficio_codigo: 'control_post' }))
    expect(await screen.findByRole('status')).toHaveTextContent('Consulta clínica gasta ahora Control post atención.')
    // La fila se vuelve a leer y dice lo guardado.
    expect(await screen.findByText(/En la clínica · 30 min · gasta Control post atención/)).toBeInTheDocument()
  })

  it('avisa si el beneficio que gastaba se queda sin ningún tipo que lo use', async () => {
    conCatalogo([TIPO], () => {})
    const user = await abrirPestana('Catálogos')
    await user.click(await screen.findByRole('button', { name: 'Cambiar lo que gasta Consulta clínica' }))
    const ventana = await screen.findByRole('dialog', { name: 'Qué gasta Consulta clínica' })
    await user.selectOptions(within(ventana).getByLabelText('Beneficio del plan'), 'Control post atención')
    expect(ventana).toHaveTextContent('Colita Feliz no da Control post atención, así que deja de cubrir Consulta clínica.')
    expect(ventana).toHaveTextContent('Ningún otro tipo gasta Consulta médica: los planes que lo dan lo siguen mostrando a las familias, pero nada lo usa.')
  })

  it('dice cuáles de los planes que dejan de cubrir no se venden', obligacion('6.5-06', 'qué beneficio gasta cada tipo'), async () => {
    // Sus familias también pierden la cobertura, así que se nombra. Inactivo puede ser uno que se dejó de
    // vender o uno nuevo, que nace así (unidad 13, parte 3).
    conCatalogo([TIPO, OTRO], () => {})
    server.use(
      http.get(`${API}/planes`, () =>
        HttpResponse.json([plan('p1', 'Colita Feliz', ['consulta_medica']), { ...plan('p9', 'Familiar 2024', ['consulta_medica']), activo: false }]),
      ),
    )
    const user = await abrirPestana('Catálogos')
    await user.click(await screen.findByRole('button', { name: 'Cambiar lo que gasta Consulta clínica' }))
    const ventana = await screen.findByRole('dialog', { name: 'Qué gasta Consulta clínica' })
    await user.selectOptions(within(ventana).getByLabelText('Beneficio del plan'), 'Control post atención')
    expect(await within(ventana).findByRole('status')).toHaveTextContent(
      'Colita Feliz y Familiar 2024 (no se vende) no dan Control post atención, así que dejan de cubrir Consulta clínica.',
    )
  })

  it('no nombra un plan que ya no cubría el tipo, ni da por sin uso un beneficio que gasta un tipo apagado', async () => {
    // Revisor de diseño de la 72b, parte 2: el plan que no da ni el beneficio actual ni el elegido ya
    // no cubría el tipo; y lo programado de un tipo apagado sigue contando en el cupo.
    const apagado = { ...OTRO, activo: false }
    conCatalogo([TIPO, apagado], () => {})
    server.use(http.get(`${API}/planes`, () => HttpResponse.json([plan('p1', 'Colita Feliz', ['consulta_medica']), plan('p4', 'Solo vacunas', ['vacunacion'])])))
    const user = await abrirPestana('Catálogos')
    await user.click(await screen.findByRole('button', { name: 'Cambiar lo que gasta Consulta clínica' }))
    const ventana = await screen.findByRole('dialog', { name: 'Qué gasta Consulta clínica' })
    await user.selectOptions(within(ventana).getByLabelText('Beneficio del plan'), 'Control post atención')
    expect(within(ventana).getByRole('status')).toHaveTextContent('Colita Feliz no da Control post atención, así que deja de cubrir Consulta clínica.')
    expect(ventana).not.toHaveTextContent('Solo vacunas')
    expect(ventana).not.toHaveTextContent('Ningún otro tipo')
  })
})

describe('Administración: quién va a la clínica', () => {
  it('marca si las familias de un municipio agendan en la clínica de TIMU', obligacion(['6.5-10', '6.5-12'], 'qué municipios van a la clínica'), async () => {
    let cambio: unknown = null
    const bogota = { codigo: '11001', nombre: 'Bogotá', departamento: 'Bogotá D.C.', latitud: null, longitud: null, activa: true, modo_atencion: 'a_domicilio', a_la_clinica: false }
    server.use(
      ...base,
      http.get(`${API}/catalogos/ciudades`, () => HttpResponse.json([bogota])),
      http.get(`${API}/catalogos/esquemas-preventivos`, () => HttpResponse.json([])),
      http.patch(`${API}/catalogos/ciudades/11001/clinica`, async ({ request }) => {
        cambio = await request.json()
        return HttpResponse.json({ ...bogota, a_la_clinica: true })
      }),
    )
    const user = await abrirPestana('Catálogos')
    const casilla = await screen.findByRole('checkbox', { name: 'Las familias de Bogotá van a la clínica' })
    expect(casilla).not.toBeChecked()
    await user.click(casilla)
    await waitFor(() => expect(cambio).toEqual({ a_la_clinica: true }))
  })
})

describe('Administración: catálogos apagados', () => {
  it('encender es directo y el estado se lee escrito', async () => {
    let cambio: unknown = null
    server.use(
      ...base,
      http.get(`${API}/catalogos/ciudades`, () => HttpResponse.json([{ codigo: '05001', nombre: 'Medellín', departamento: 'Antioquia', activa: false, modo_atencion: 'a_domicilio' }])),
      http.get(`${API}/catalogos/esquemas-preventivos`, () => HttpResponse.json([])),
      http.patch(`${API}/catalogos/ciudades/05001/activo`, async ({ request }) => {
        cambio = await request.json()
        return HttpResponse.json({})
      }),
    )
    const user = await abrirPestana('Catálogos')
    const fila = (await screen.findByText('Medellín')).closest('.fila') as HTMLElement
    expect(within(fila).getByText('Apagado')).toBeInTheDocument()
    await user.click(within(fila).getByRole('button', { name: 'Encender Medellín' }))
    await waitFor(() => expect(cambio).toEqual({ activo: true }))
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })
})

describe('Administración: lo que abre la URL', () => {
  const conPlanes = () => server.use(...base, http.get(`${API}/planes`, () => HttpResponse.json([PLAN])))

  it('un plan en la URL abre su pestaña, y «Volver» se queda en ella', async () => {
    conPlanes()
    const user = userEvent.setup()
    renderizar(<AdminPage />, { ruta: '/panel/admin?plan=p1' })
    expect(await screen.findByRole('heading', { level: 2, name: 'Colita Feliz' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Planes' })).toHaveAttribute('aria-current', 'page')
    await user.click(screen.getByRole('link', { name: 'Volver a los planes' }))
    expect(await screen.findByText(/Abre un plan para ver/)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Planes' })).toHaveAttribute('aria-current', 'page')
  })

  it('al dejar la pestaña, la URL deja de pedir su ficha', async () => {
    conPlanes()
    const user = userEvent.setup()
    renderizar(<AdminPage />, { ruta: '/panel/admin?plan=p1' })
    await screen.findByRole('heading', { level: 2, name: 'Colita Feliz' })
    await user.click(screen.getByRole('link', { name: 'Usuarios' }))
    expect(screen.getByRole('link', { name: 'Usuarios' })).toHaveAttribute('aria-current', 'page')
    await user.click(screen.getByRole('link', { name: 'Planes' }))
    expect(await screen.findByText(/Abre un plan para ver/)).toBeInTheDocument()
  })
})
