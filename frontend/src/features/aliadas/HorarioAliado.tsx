import * as Menu from '@radix-ui/react-dropdown-menu'
import { useId, useRef } from 'react'

import { Icono } from '@/components/Icono'
import { mensajeError } from '@/lib/errores'
import { horasSinPartir } from '@/lib/formato'
import { useRetrasado } from '@/lib/useRetrasado'
import type { DiaHorario } from '@/types'

import { DIAS, horarioCompleto, horarioDe, type Dia, type HorarioBorrador } from './aliado'
import { useHorarioEnPalabras } from './api'

type DiaEscrito = Required<DiaHorario>

const COMO: { valor: DiaEscrito['como']; nombre: string }[] = [
  { valor: 'franjas', nombre: 'Abierto' },
  { valor: 'todo_el_dia', nombre: '24 horas' },
  { valor: 'cerrado', nombre: 'Cerrado' },
]

const LABORABLES: Dia[] = ['lunes', 'martes', 'miercoles', 'jueves', 'viernes']
const COPIAR: { nombre: string; dias: Dia[] }[] = [
  { nombre: 'De lunes a viernes', dias: LABORABLES },
  { nombre: 'De lunes a sábado', dias: [...LABORABLES, 'sabado'] },
  { nombre: 'Toda la semana', dias: [...LABORABLES, 'sabado', 'domingo'] },
  { nombre: 'Toda la semana y los festivos', dias: DIAS.map((d) => d.clave) },
]
/** Un día con más de tres horarios no es un caso real, y la API admite seis. */
const MAX_FRANJAS = 3

/** El horario de un aliado: una fila por día y otra de festivos, y debajo, cómo se va a leer. */
export function HorarioAliado({ horario, onCambio }: { horario: HorarioBorrador; onCambio: (h: HorarioBorrador) => void }) {
  const id = useId()
  const cambiarDia = (clave: Dia, dia: DiaEscrito | undefined) => {
    const dias = { ...horario.dias, [clave]: dia }
    if (!dia) delete dias[clave]
    onCambio({ ...horario, dias })
  }
  return (
    <>
      <label className="acciones ancho">
        <input type="checkbox" checked={horario.siempre} onChange={(e) => onCambio({ ...horario, siempre: e.target.checked })} />
        <span>Abre las 24 horas, todos los días</span>
      </label>
      {!horario.siempre && (
        <div className="ancho">
          <p className="campo-ayuda aliado-dias-ayuda" id={`${id}-ayuda`}>
            Llena un día y cópialo a los demás desde sus tres puntos. El que quede en «Sin decir» no se nombra.
          </p>
          <ul className="aliado-dias" aria-describedby={`${id}-ayuda`}>
            {DIAS.map(({ clave, nombre }) => (
              <FilaDia
                key={clave}
                nombre={nombre}
                dia={horario.dias[clave]}
                onCambio={(dia) => cambiarDia(clave, dia)}
                onCopiar={(a) => {
                  const dia = horario.dias[clave]
                  if (dia) onCambio({ ...horario, dias: { ...horario.dias, ...Object.fromEntries(a.map((d) => [d, dia])) } })
                }}
              />
            ))}
          </ul>
        </div>
      )}
      <div className="campo ancho">
        <label htmlFor={`${id}-nota`}>Nota del horario</label>
        <input id={`${id}-nota`} className="input" maxLength={300} value={horario.nota} placeholder="Ej.: Con cita previa" onChange={(e) => onCambio({ ...horario, nota: e.target.value })} />
      </div>
      <EnPalabras horario={horario} />
    </>
  )
}

function FilaDia({
  nombre,
  dia,
  onCambio,
  onCopiar,
}: {
  nombre: string
  dia: DiaEscrito | undefined
  onCambio: (dia: DiaEscrito | undefined) => void
  onCopiar: (a: Dia[]) => void
}) {
  const id = useId()
  const fila = useRef<HTMLLIElement>(null)
  // Tras agregar un horario, el foco va a él y no de vuelta a los tres puntos.
  const agregado = useRef(false)
  const franjas = dia?.como === 'franjas' ? dia.franjas : []
  const escribir = (nuevas: DiaEscrito['franjas']) => onCambio({ como: 'franjas', franjas: nuevas })
  return (
    <li className="aliado-dia" ref={fila}>
      <label htmlFor={id}>{nombre}</label>
      <select
        id={id}
        className="input"
        value={dia?.como ?? ''}
        onChange={(e) => {
          const como = e.target.value as DiaEscrito['como'] | ''
          // Las horas ya escritas vuelven si se cambia de idea.
          const antes = dia?.franjas.length ? dia.franjas : [{ desde: '', hasta: '' }]
          onCambio(como ? { como, franjas: antes } : undefined)
        }}
      >
        <option value="">Sin decir</option>
        {COMO.map((c) => (
          <option key={c.valor} value={c.valor}>
            {c.nombre}
          </option>
        ))}
      </select>
      {franjas.length > 0 && (
        <div className="aliado-franjas">
          {franjas.map((f, i) => {
            const cual = franjas.length > 1 ? `${nombre}, horario ${i + 1}` : nombre
            const cambiar = (c: Partial<typeof f>) => escribir(franjas.map((x, j) => (j === i ? { ...x, ...c } : x)))
            return (
              <div key={i} className="aliado-franja">
                <input className="input" type="time" required aria-label={`${cual}, abre`} value={f.desde} onChange={(e) => cambiar({ desde: e.target.value })} />
                <span aria-hidden="true">a</span>
                <input className="input" type="time" required aria-label={`${cual}, cierra`} value={f.hasta} onChange={(e) => cambiar({ hasta: e.target.value })} />
                {franjas.length > 1 && (
                  <button className="boton-icono" type="button" aria-label={`Quitar ${cual}`} onClick={() => {
                      escribir(franjas.filter((_, j) => j !== i))
                      fila.current?.querySelector('select')?.focus()
                    }}
                  >
                    <Icono nombre="cerrar" size={16} />
                  </button>
                )}
                {f.desde && f.hasta && f.hasta < f.desde && <span className="aliado-franja-nota">Cierra al día siguiente</span>}
              </div>
            )
          })}
        </div>
      )}
      {dia && (
        <Menu.Root modal={false}>
          <Menu.Trigger className="btn btn-plano btn-icono aliado-dia-menu" aria-label={`Más acciones con el horario de ${nombre.toLowerCase()}`}>
            <Icono nombre="puntos" size={18} />
          </Menu.Trigger>
          <Menu.Portal>
            <Menu.Content
              className="menu"
              align="end"
              sideOffset={6}
              onCloseAutoFocus={(e) => {
                if (!agregado.current) return
                agregado.current = false
                e.preventDefault()
                fila.current?.querySelector<HTMLInputElement>('.aliado-franja:last-child input')?.focus()
              }}
            >
              {dia.como === 'franjas' && (
                <>
                  <Menu.Item
                    className="menu-item"
                    disabled={franjas.length >= MAX_FRANJAS}
                    onSelect={() => {
                      agregado.current = true
                      escribir([...franjas, { desde: '', hasta: '' }])
                    }}
                  >
                    Agregar otro horario ese día
                  </Menu.Item>
                  <Menu.Separator className="menu-separador" />
                </>
              )}
              <Menu.Group aria-label="Copiar a otros días">
                <Menu.Label className="menu-etiqueta">
                  <strong>Copiar a otros días</strong>
                </Menu.Label>
                {COPIAR.map((c) => (
                  <Menu.Item key={c.nombre} className="menu-item" onSelect={() => onCopiar(c.dias)}>
                    {c.nombre}
                  </Menu.Item>
                ))}
              </Menu.Group>
            </Menu.Content>
          </Menu.Portal>
        </Menu.Root>
      )}
    </li>
  )
}

/** El horario como lo va a leer la gente: lo arma la API, el mismo que sale en la portada. */
function EnPalabras({ horario }: { horario: HorarioBorrador }) {
  const completo = horarioCompleto(horario)
  const escrito = horarioDe(horario)
  const palabras = useHorarioEnPalabras(useRetrasado(completo ? escrito : null))
  return (
    <section className="ancho aliado-horario-texto" aria-label="Cómo se lee el horario" aria-live="polite">
      {!escrito ? (
        <p className="apagado">Sin horario. La portada no dice ninguno.</p>
      ) : !completo ? (
        <p className="apagado">Completa las horas para ver cómo se lee.</p>
      ) : palabras.isError ? (
        <p className="error">{mensajeError(palabras.error, 'No fue posible leer el horario.')}</p>
      ) : (
        <p>
          <span className="apagado">Se lee así.</span> {palabras.data?.texto ? horasSinPartir(palabras.data.texto) : '…'}
        </p>
      )}
    </section>
  )
}
