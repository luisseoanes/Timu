import { useEffect, useRef } from 'react'

/** El alto de la barra fija de arriba: lo que queda debajo de ella tampoco se ve. */
const BARRA = 64

/** Abrir una fila del final de un listado deja su ficha arriba, fuera de la vista o tapada por la barra: se trae. */
export function useTraerALaVista<T extends HTMLElement>() {
  const ref = useRef<T>(null)
  useEffect(() => {
    const ficha = ref.current
    if (ficha && ficha.getBoundingClientRect().top < BARRA) ficha.scrollIntoView?.({ block: 'start' })
  }, [])
  return ref
}
