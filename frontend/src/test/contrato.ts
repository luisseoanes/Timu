import contratoApi from './contrato-api.json'

/**
 * Lo que la API admite en cada ruta, generado desde su OpenAPI por
 * `backend/scripts/generar_tipos_frontend.py` (como `types/api.ts`; que esté al día lo vigila
 * `test_los_tipos_y_el_contrato_del_panel_estan_al_dia` en el backend).
 *
 * Las pruebas simulan la API con MSW: una petición que la API real rechaza (un valor fuera de
 * los que admite) o ignora sin decir nada (un parámetro o un campo que no conoce, una lista con
 * corchetes) pasaba igual. Así se escapó el Inicio de Comercial, que pedía `orden=fecha_renovacion`
 * a la cartera y en el stack daba «No fue posible revisar el día» (2026-12-09). `setup.ts` valida
 * aquí cada petición de cada prueba, y la que no encaja hace fallar la prueba.
 */
interface Valor {
  valores?: string[]
  tipo?: string
  lista?: boolean
  nulo?: boolean
}
interface Operacion {
  consulta: Record<string, Valor>
  cuerpo?: { campos?: Record<string, Valor>; obligatorios?: string[]; abierto?: boolean; formulario?: boolean }
}
type Contrato = Record<string, Record<string, Operacion>>

const CONTRATO = contratoApi as Contrato
const PREFIJO = '/api/v1'

/** Rutas que existen solo en pruebas de piezas genéricas (`Consulta`, `descargar`): no son de la API. */
export const RUTAS_DE_PRUEBA = new Set(['/api/v1/prueba', '/api/v1/reporte'])

// La plantilla más concreta primero: `/familias/supresion` antes que `/familias/{familia_id}`.
const RUTAS = Object.keys(CONTRATO)
  .map((plantilla) => ({ plantilla, patron: new RegExp(`^${plantilla.replace(/\{[^}]+\}/g, '[^/]+')}$`) }))
  .sort((a, b) => (a.plantilla.match(/\{/g)?.length ?? 0) - (b.plantilla.match(/\{/g)?.length ?? 0))

function revisarValor(dondeEsta: string, valor: unknown, esperado: Valor): string[] {
  if (valor === null || valor === undefined) return []
  if (Array.isArray(valor)) return esperado.lista ? valor.flatMap((v) => revisarValor(dondeEsta, v, { ...esperado, lista: false })) : []
  const texto = String(valor)
  if (esperado.valores && !esperado.valores.includes(texto)) {
    return [`${dondeEsta}=${texto}: la API solo admite ${esperado.valores.join(', ')}`]
  }
  if (typeof valor === 'string' && esperado.tipo === 'boolean' && !['true', 'false', '1', '0'].includes(texto)) {
    return [`${dondeEsta}=${texto}: la API espera un booleano`]
  }
  if (typeof valor === 'string' && esperado.tipo === 'integer' && !/^-?\d+$/.test(texto)) {
    return [`${dondeEsta}=${texto}: la API espera un entero`]
  }
  return []
}

/** Lo que no encaja de una petición con el contrato de la API; vacío si encaja. */
export function revisarPeticion(metodo: string, url: string, cuerpo: string | null): string[] {
  const { pathname, searchParams } = new URL(url, 'http://localhost')
  if (!pathname.startsWith(PREFIJO) || RUTAS_DE_PRUEBA.has(pathname)) return []
  const ruta = RUTAS.find((r) => r.patron.test(pathname))
  if (!ruta) return [`${metodo} ${pathname}: la API no tiene esta ruta`]
  const operacion = CONTRATO[ruta.plantilla][metodo.toUpperCase()]
  if (!operacion) return [`${metodo} ${ruta.plantilla}: la ruta no admite ${metodo}`]
  const fallos: string[] = []
  for (const [nombre, valor] of searchParams) {
    if (nombre.endsWith('[]')) {
      fallos.push(`${nombre}: FastAPI no lee una lista con corchetes (paramsSerializer: { indexes: null })`)
    } else if (!(nombre in operacion.consulta)) {
      fallos.push(`${nombre}: la API no tiene este parámetro y lo ignora`)
    } else {
      fallos.push(...revisarValor(nombre, valor, operacion.consulta[nombre]))
    }
  }
  const esquema = operacion.cuerpo
  if (cuerpo && esquema && !esquema.formulario && !esquema.abierto && esquema.campos) {
    let datos: unknown
    try {
      datos = JSON.parse(cuerpo)
    } catch {
      return fallos
    }
    if (datos && typeof datos === 'object' && !Array.isArray(datos)) {
      const campos = datos as Record<string, unknown>
      for (const [campo, valor] of Object.entries(campos)) {
        if (!(campo in esquema.campos)) fallos.push(`campo ${campo}: la API no lo tiene y lo ignora`)
        else fallos.push(...revisarValor(`campo ${campo}`, valor, esquema.campos[campo]))
      }
      for (const obligatorio of esquema.obligatorios ?? []) {
        if (!(obligatorio in campos)) fallos.push(`falta el campo obligatorio ${obligatorio}`)
      }
    }
  }
  return fallos.map((f) => `${metodo} ${ruta.plantilla}: ${f}`)
}
