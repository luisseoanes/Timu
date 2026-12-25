# Los aliados

La red de TIMU (6.22): clínicas, especialistas, peluquerías, tiendas, farmacias, guarderías y una funeraria.
Aquí está cómo se administran en el panel (`/panel/aliadas`), qué decidió el usuario y dónde vive cada regla.
Cómo salen en la web pública, y la ficha de los dieciocho, en [la portada](portada-publica.md#los-18-aliados-de-la-página-nueva).
La composición está en [`DESIGN.md`](../DESIGN.md) y su contrato en
`.impeccable/surfaces/frontend-src-features-aliadas-aliadaspage-tsx.md`.

En el panel se llaman «Aliados», porque no todos son clínicas. A la familia se le dice «clínica aliada».

## El editor de aliados, lo decidido

Pedido por el usuario el 2026-12-21, para que TIMU administre su red sin pasar por nosotros, y construido en cinco
partes hasta el 2026-12-24.

| Qué | Lo decidido |
| --- | --- |
| Quién | Administración, que lleva la red y los convenios (`redAliadas`). Las remisiones las emite y las anula Atención al Afiliado. El Administrador de la plataforma solo ve los nombres, para dar acceso |
| La ventana | Una sola para crear y editar, con apartados que se recorren hacia abajo (Qué es, Dónde atiende, Contacto, Horario y En la portada). Pregunta antes de perder lo escrito |
| Qué es | Varios tipos a la vez, lo principal primero. «Otro» va solo |
| Dónde atiende | Dos casillas, «Tiene sede» y «Va a domicilio», porque una clínica puede hacer las dos. El barrio y cómo llegar, aparte de la dirección |
| Teléfonos | Varios, con la marca de WhatsApp y una nota. Si es fijo o celular lo dice el número |
| Horario | Una fila por día y otra de festivos, con varias franjas, cerrado, 24 horas y una nota. Un día sin horario no se nombra, y uno cerrado sí. El texto lo arma la API |
| Logo | Subir, cambiar y quitar. Avisa si su lado mayor mide menos de 400 px, y deja guardar |

## Desactivar y eliminar

- **Desactivar es por un tiempo.** No recibe remisiones ni sale en la portada, y sus personas siguen entrando,
  porque pueden tener atenciones por reportar.
- **Eliminar es definitivo.** Sale de todas las listas, se cierra el acceso de su usuario, que no se puede
  reactivar, y se conserva con sus remisiones y su liquidación. Su NIT queda libre.
- **Con remisiones abiertas no se elimina**, tampoco con una vencida que la clínica aún puede reportar. La
  ventana dice cuántas y quién las anula, porque Administración no las ve.

`GET /aliadas/{id}/eliminacion` dice antes lo que lo impide (`por_usar`, `por_reportar`), a cuántas personas se les
cierra el acceso y los días que tarda en cerrarse sola una vencida. `POST` a la misma ruta la elimina. Como
Administración no escribe usuarios, los cierra una función de la base (`cerrar_acceso_aliada`), que solo actúa sobre
un aliado ya eliminado. Quien remite a la vez que otra persona elimina no deja una remisión suelta, porque una de las
dos espera a la otra.

## A quién se remite

- **La consulta, a una clínica. Lo demás, a una clínica o a un especialista** (`atiende`, 6.22-08). A una peluquería
  o una farmacia, nunca, y su ficha no ofrece «Nuevo convenio» (`recibe_remisiones`).
- **Con un convenio vigente que valga para el plan del peludo.** Sin él no se ofrece, y la API también lo exige.
- **En todo el departamento, primero su municipio.** El Valle de Aburrá es una sola red, y Bogotá, otra (decidido
  con el usuario el 2026-12-24). TIMU no lo dijo expresamente. Afilia en los diez municipios (respuesta 53) y los
  atiende como una zona (respuesta 67). La consulta que el portal ofrece en una aliada (`hay_clinica_aliada`)
  sigue mirando solo la ciudad de la familia.

La lista la da `GET /aliadas/para-remitir`, con los convenios que valen.

## Los convenios

- **Se corrige todo**, y lo ya remitido conserva la cobertura con que salió, porque la remisión la copia.
- **Terminar es inmediato y no se deshace.** Para un fin futuro está «Vigente hasta», opcional. Si vuelve, se
  registra otro.
- **No hay dos iguales a la vez** (mismo beneficio, mismo plan y fechas que se cruzan). Lo impide la base.
- **Con varios que valgan hay que elegir al remitir**, y con uno solo se dice cuál es. El del plan sustituye al
  general del mismo beneficio. Tomar el primero le daba a una hospitalización la cobertura de la radiografía.
- **La tarifa es opcional e informativa**, hasta que TIMU diga si hay una máxima por atención (6.22-10).
- **En una consulta el convenio no decide la cobertura**, manda el plan de la familia (respuesta 68).

## Dónde vive cada cosa

| Qué | Dónde |
| --- | --- |
| Reglas y consultas | `backend/app/modules/aliadas/service.py`, y el horario en `horario.py` |
| Rutas y sus perfiles | `backend/app/modules/aliadas/router.py` |
| Pantallas | `frontend/src/features/aliadas/`, con `EditorAliado`, `EliminarAliado`, `Convenios` y `EmitirRemision` |
| Pruebas del backend | `test_aliadas.py`, `test_aliadas_editor.py`, `test_aliadas_eliminar.py` y `test_aliadas_convenios.py` |
| Pruebas del panel | Las de esa carpeta, y «la red de aliados» en `e2e-stack/recorridos.spec.ts` |
| Migraciones | De la 0106 a la 0110 |
