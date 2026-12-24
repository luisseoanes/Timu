// Superficie pública del dominio: lo único que otros dominios y la composición
// (App, layouts) importan de aquí. Lo demás es interno (ver docs/frontend/conventions.md).
export { AliadasPage } from './AliadasPage'
export { MiClinicaPage } from './MiClinicaPage'
export { useNombresDeAliadas, useRemisiones } from './api'
export { EmitirRemision, type SolicitudPorRemitir } from './EmitirRemision'
