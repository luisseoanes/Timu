declare module 'vitest' {
  interface TaskMeta {
    obligaciones?: string[]
    parte?: string
  }
}

/**
 * Ata una prueba a la obligación de la auditoría que afirma (docs/auditoria-requisitos, punto 5 del
 * método). Va de opciones de la prueba, entre su título y su función, en Vitest y en Playwright:
 *
 *     …('nombra cada estado con sus palabras', obligacion('6.10-04'), () => { … })
 *     …('filtra por plan', obligacion(['6.16-03', '6.18-08']), () => { … })
 *
 * Con `parte` dice qué parte afirma de una obligación que aún no cumple, y no la ata:
 *
 *     …('no promete un WhatsApp', obligacion('6.5-13', 'no promete lo que no sale'), () => { … })
 *
 * Quien lo comprueba es `backend/tests/test_requisitos.py`, que lee estos ficheros sin ejecutarlos:
 * los ID van escritos, sin variables, y en otro sitio que no sea ese la guarda falla.
 */
export function obligacion(id: string | readonly string[], parte?: string) {
  const ids = typeof id === 'string' ? [id] : [...id]
  return {
    // Vitest lo da a los reporters; Playwright lo enseña en su informe. Cada uno ignora el del otro.
    meta: { obligaciones: ids, parte },
    annotation: ids.map((x) => ({ type: 'obligacion', description: parte ? `${x}: ${parte}` : x })),
  }
}
