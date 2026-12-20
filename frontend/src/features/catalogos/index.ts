// Superficie pública del dominio: lo único que otros dominios y la composición
// (App, layouts) importan de aquí. Lo demás es interno (ver docs/frontend/conventions.md).
export { useBeneficios, useCiudades, useEspecies, useNombreTipoServicio, usePlanes, useTiposServicio } from './api'
export { MODALIDADES, NOMBRE_MODALIDAD, nombreModalidad, type Modalidad } from './modalidades'
export { MODO_EN_FRASE, MODOS_ATENCION, NOMBRE_MODO_ATENCION } from './atencion'
