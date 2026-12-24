import { useEffect, useState } from 'react'

/** El valor tras una pausa sin cambios: lo que se consulta mientras se escribe no se pide a cada tecla. */
export function useRetrasado<T>(valor: T, ms = 300): T {
  const clave = JSON.stringify(valor)
  const [retrasado, setRetrasado] = useState(valor)
  useEffect(() => {
    const t = setTimeout(() => setRetrasado(JSON.parse(clave) as T), ms)
    return () => clearTimeout(t)
  }, [clave, ms])
  return retrasado
}
