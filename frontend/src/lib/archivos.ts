/** «[image]», «[audio]»…: lo que anota un mensaje de WhatsApp sin texto. Con el archivo a la vista
 * (unidad 63e), sobra. */
export const esAnotacionDeArchivo = (contenido: string | null) => !!contenido && /^\[[a-z_]+\]$/.test(contenido)
