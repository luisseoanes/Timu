import { Link } from 'react-router-dom'

import { Consulta } from '@/components/Consulta'
import { Icono, type NombreIcono } from '@/components/Icono'
import { fechaHora } from '@/lib/formato'
import { NOMBRE_LINEA } from '@/lib/whatsapp'
import type { DatosTimuRead, PlantillaFaltante } from '@/types'

import { useLoQueFalta } from './api'
import { Saludo } from './Saludo'

/** Lo que la portada y los documentos necesitan de los Datos de TIMU, en palabras. */
const DATOS_NECESARIOS: [keyof DatosTimuRead, string][] = [
  ['presentacion', 'la presentación'],
  ['mision', 'la misión'],
  ['whatsapp', 'el WhatsApp'],
  ['correo', 'el correo'],
  ['clinica_direccion', 'la dirección de la clínica'],
  // Su agenda es la de esa ciudad: sin ella, nadie agenda la consulta en la clínica (2026-12-08).
  ['clinica_ciudad', 'la ciudad de la clínica'],
  ['horario_atencion', 'el horario de atención'],
  ['politica_datos_url', 'la política de datos'],
]

interface Pendiente {
  clave: string
  bloquea: boolean
  /** El de lo que no bloquea: lo que solo informa va con «info» (un número sin conectar con el
   * otro ya conectado), y los usuarios inactivos, con el suyo. Lo que bloquea lleva la alerta. */
  icono?: NombreIcono
  titulo: string
  detalle?: string
  /** A dónde lleva, dentro de Administración (`pestana` y lo que la pestaña necesita). Sin ella,
   * se resuelve fuera de la plataforma. */
  accion?: { texto: string; destino: Record<string, string> }
}

function lista(cosas: string[]): string {
  return cosas.length > 1 ? `${cosas.slice(0, -1).join(', ')} y ${cosas.at(-1)}` : (cosas[0] ?? '')
}

/** Lo que no sale por WhatsApp sin la plantilla: lo que envía la plataforma y las reglas que la citan. */
function queDejaDeSalir(p: PlantillaFaltante): string {
  return `Sin ella no sale por WhatsApp ${lista([...p.usos, ...p.reglas.map((r) => `«${r}»`)])}.`
}

/** El Inicio del administrador: lo que falta configurar, lo que impide que algo funcione primero
 * (decidido con el usuario el 2026-11-19, docs/perfiles-y-permisos.md). Configura y no opera. */
export function InicioAdmin() {
  const falta = useLoQueFalta()
  return (
    <div className="inicio">
      <Saludo resumen="lo que falta configurar" />
      <section className="inicio-panel" aria-labelledby="inicio-config-titulo">
        <h2 id="inicio-config-titulo" className="inicio-panel-titulo">
          Lo que falta configurar
        </h2>
        <Consulta consulta={falta} cargando="Revisando la configuración…" error="No fue posible revisar la configuración.">
          {({ plantillas, datos, usuarios, whatsapp, correo }) => {
            // La que falta del todo se registra (la ventana sale con su código y su nombre); la que
            // ya está espera a que Meta la apruebe.
            const pendientes: Pendiente[] = []
            // Unidad 8d-3 (IP-11): sin el número o sin el correo no sale nada por ese canal, y antes
            // decía «Todo está configurado». Se conectan fuera del panel: sin botón.
            if (!whatsapp.conectado) {
              pendientes.push({
                clave: 'whatsapp',
                bloquea: true,
                titulo: 'Falta conectar el número de WhatsApp',
                detalle: 'Sin él no sale nada por WhatsApp, ni los avisos ni las respuestas. Lo conecta el equipo técnico con la clave de 360dialog.',
              })
            } else {
              // Con uno solo no se pierde nada: los avisos y el bot van por el conectado (respuesta 61
              // de TIMU: empieza solo con el de Atención). Se dice, sin bloquear.
              const conectado = whatsapp.lineas.find((n) => n.conectado)
              for (const numero of whatsapp.lineas) {
                if (numero.conectado || !conectado) continue
                pendientes.push({
                  clave: `whatsapp-${numero.linea}`,
                  bloquea: false,
                  titulo: `Falta conectar el número de WhatsApp de ${NOMBRE_LINEA[numero.linea]}`,
                  detalle: `Mientras tanto, los avisos y el bot comercial van por el de ${NOMBRE_LINEA[conectado.linea]}. Lo conecta el equipo técnico con su clave de 360dialog.`,
                })
              }
            }
            if (whatsapp.conectado && whatsapp.pruebas) {
              pendientes.push({
                clave: 'whatsapp-pruebas',
                bloquea: true,
                titulo: 'El WhatsApp está en el entorno de pruebas de 360dialog',
                detalle: 'Solo le llega al número de prueba, no a las familias.',
              })
            }
            if (!correo.configurado) {
              pendientes.push({
                clave: 'correo',
                bloquea: true,
                titulo: 'Falta configurar el correo de la plataforma',
                detalle: 'Sin él no sale ningún correo. Quien tiene correo en su cuenta no recibe el enlace para activarla o recuperarla, el de completar la afiliación solo llega por WhatsApp y los reportes programados no salen. Lo configura el equipo técnico.',
              })
            }
            // A cero, 360dialog detiene todo lo que sale por ese número, también los avisos de la
            // operación (unidad 63); cada número tiene su saldo (63f). Se recarga en su cuenta, no
            // aquí: sin botón.
            for (const numero of whatsapp.lineas) {
              if (!numero.sin_saldo_desde) continue
              pendientes.push({
                clave: `saldo-whatsapp-${numero.linea}`,
                bloquea: true,
                titulo: `Se acabó el saldo del WhatsApp de ${NOMBRE_LINEA[numero.linea]}: ${numero.sin_enviar === 1 ? '1 mensaje no salió' : `${numero.sin_enviar} mensajes no salieron`}`,
                detalle: `Desde el ${fechaHora(numero.sin_saldo_desde)} no sale ningún mensaje por ese número, tampoco los avisos. El saldo se recarga en la cuenta de 360dialog (Funds) de ese número; conviene dejar activa la recarga automática.`,
              })
            }
            pendientes.push(...plantillas.map((p): Pendiente => ({
              clave: p.codigo,
              bloquea: true,
              titulo: p.registrada
                ? `La plantilla «${p.titulo}» no está aprobada en Meta`
                : `La plantilla «${p.titulo}» no está registrada`,
              detalle: queDejaDeSalir(p),
              accion: p.registrada
                ? { texto: 'Ver las plantillas', destino: { pestana: 'plantillas' } }
                : { texto: 'Registrarla', destino: { pestana: 'plantillas', nueva: p.codigo, titulo: p.titulo } },
            })))
            const vacios = DATOS_NECESARIOS.filter(([campo]) => !datos[campo]).map(([, nombre]) => nombre)
            if (vacios.length > 0) {
              pendientes.push({
                clave: 'datos',
                bloquea: true,
                titulo: `Datos de TIMU: falta ${lista(vacios)}`,
                detalle: 'La portada y los documentos los dicen tal como estén aquí.',
                accion: { texto: 'Completar los datos', destino: { pestana: 'timu' } },
              })
            }
            if (usuarios.inactivos > 0) {
              pendientes.push({
                clave: 'inactivos',
                bloquea: false,
                icono: 'usuario',
                titulo: usuarios.inactivos === 1 ? '1 usuario inactivo' : `${usuarios.inactivos} usuarios inactivos`,
                detalle: 'No pueden entrar. Se vuelven a activar desde Usuarios.',
                accion: { texto: 'Ver los usuarios', destino: { pestana: 'usuarios' } },
              })
            }
            if (pendientes.length === 0) return <p className="apagado">Todo está configurado.</p>
            // Lo que bloquea, primero (contrato del Inicio); el orden de cada grupo se conserva.
            pendientes.sort((a, b) => Number(b.bloquea) - Number(a.bloquea))
            // Todas las acciones iguales (decidido con el usuario el 2026-11-20): son cosas del mismo
            // peso y ninguna va antes que otra; lo que bloquea lo dice su icono.
            return (
              <ul className="inicio-config">
                {pendientes.map((p) => (
                  <li key={p.clave} className="fila">
                    <span className="fila-icono" data-bloquea={p.bloquea || undefined}>
                      <Icono nombre={p.bloquea ? 'alerta' : (p.icono ?? 'info')} size={16} />
                    </span>
                    <div className="fila-cuerpo">
                      <strong>{p.titulo}</strong>
                      {p.detalle && <span>{p.detalle}</span>}
                    </div>
                    {p.accion && (
                      <Link className="btn btn-suave" to={`/panel/admin?${new URLSearchParams(p.accion.destino)}`}>
                        {p.accion.texto}
                      </Link>
                    )}
                  </li>
                ))}
              </ul>
            )
          }}
        </Consulta>
      </section>
    </div>
  )
}
