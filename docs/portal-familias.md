# El portal de familias

Qué ve y qué puede hacer una familia en `/portal`, y de dónde sale cada cosa. Cruza la API
(`backend/app/modules/portal/`) y el panel (`frontend/src/features/portal/`), y ninguno de los
dos lo cuenta entero. Este documento enlaza al código; si el código cambia, manda el código y
este documento se corrige en el mismo commit. Cómo se ve está en
[`frontend/layouts.md`](frontend/layouts.md) y en `DESIGN.md`.

## Quién entra y qué ve

El perfil `familia` entra al portal y solo a él (`ProtectedRoute`). Todo lo que pide pasa por
`FamiliaActual` en el router: la familia de la sesión, sin parámetro que se pueda cambiar. RLS
la acota otra vez en la base.

| Pantalla | Lee | Notas |
| --- | --- | --- |
| Inicio | `GET /portal/linea`, `/plan`, `/estado-cuenta`, `/servicios`, `/mi-familia` | La línea es la misma que la del panel (`afiliaciones/linea.py`), con `mascota_id` en cada estación. Con la afiliación en línea por aprobar (`por_aprobar_desde`, unidad 66), en lugar del plan y la línea dice que está en revisión, con el mismo aviso que Peludos, la ficha del peludo, Citas, Pagos y Agregar peludo (`AvisoSinActivar`, `sinActivar.ts`). A la familia no se le nombra el área: «nuestro equipo». Una cuenta cuya ficha se dio de baja (también la de una afiliación rechazada) no tiene portal: `mi-familia` responde 404 y el marco (`PortalLayout`) dice que la cuenta ya no tiene una afiliación activa, en todas las páginas. |
| Peludos y ficha | `/mi-familia`, `/linea`, `/mascotas/{id}/carnet`, `/mascotas/{id}/historia` | La historia solo trae lo firmado y sin las notas internas del equipo. |
| Citas | `/servicios` y `/servicios?incluir_pasados=true` | Las pasadas las separa el panel (`pasadas` en `citas.ts`). |
| Pagos | `/estado-cuenta`, `/pagos` | Comprobante solo de un pago aprobado. |
| Datos | `/mi-familia`, `/documentos`, `/contrato` | Solo contacto y dirección se editan (`PATCH /mi-familia`). |

`/plan` y `/estado-cuenta` responden 404 sin contrato vigente. No es un error: el panel lo lee
como «sin plan» (`useMiPlan` y `useMiCuenta` devuelven `null`).

## Lo que dice el backend y el panel no copia

El portal no ofrece lo que el backend va a rechazar, y no lo deduce: se lo pregunta (`DEU-2`, el
2026-11-16; antes copiaba cuatro reglas, y una ya no coincidía).

| Qué | Lo dice | Lo usa el panel |
| --- | --- | --- |
| Si la familia puede agendar, y por qué no | `motivo_sin_agendar` de `GET /portal/plan`, con las causas del contrato de `servicios.elegibilidad` (plan vencido, en pausa, cuotas vencidas) | `motivoSinAgendar` en `plan.ts` |
| Si «Tu contrato» se ofrece | `contrato_en_pdf` de `GET /portal/plan`. Uno creado por fuera de la afiliación (la demostración, o lo que llegue de Notarius) no tiene PDF, y `/contrato` responde 404 | `PortalDatos` (`DatosPortal.tsx`) |
| Si puede hablar con un veterinario, y por qué no | `motivo_sin_orientacion` de `GET /portal/plan`: sin cobertura (en pausa, o en las 24 horas hábiles después de pagar) no hay orientación virtual (unidad 64a) | el botón «Hablar con un veterinario» de `InicioPortal.tsx` |
| Qué puede agendar sola | `tipos_agendables` de `GET /portal/plan` (`MODALIDADES_AUTOGESTION`: en casa, preventivos y en la clínica) | `AgendarModal` en `Agenda.tsx` |
| Si la consulta en clínica es en una aliada, y cómo se pide | `consulta_en_aliada` de `GET /portal/plan`, el texto o null (`servicios.consulta_en_aliada`: el municipio no va a la clínica de TIMU y tiene una aliada activa con convenio vigente). Su tipo sale en `tipos_agendables` con modalidad `aliada`, no tiene horarios y se pide sin fecha con `POST /portal/solicitudes` (unidad 72b) | `AgendarModal`, que cambia el calendario por ese texto y «Pedir la consulta» |
| Adónde va con lo remitido a una aliada, y hasta cuándo | `remision` de cada cita en `GET /portal/servicios` (`aliadas.para_la_familia`): `situacion` (vigente, suspendida, vencida, usada o anulada), la clínica, su dirección y su teléfono, `vence_en` y `fecha_atencion`. El `codigo` solo viene mientras la clínica lo acepta, y `programado_para` va vacío, porque lo que guarda es cuándo se emitió | `estadoDe`, `proximas` y `pasadas` en `citas.ts`, y `EnLaAliada` en `CitasPortal.tsx` |
| Si una cita se cambia o se cancela, y por qué no | `puede_cambiar`, `puede_cancelar` y `sin_cambios` de cada cita (`portal.service.que_puede`: estado, ruta y `PORTAL_ANTELACION_HORAS`), lo mismo que comprueban `reprogramar` y `cancelar`. Una solicitud sin fecha se cancela siempre y no se cambia (unidad 8d-1). Lo ya remitido a una aliada ni se cambia ni se cancela, porque el equipo tiene que anular su código (unidad 72b) | `puedeCambiar` y `puedeCancelar` en `citas.ts`, y la nota de la cita |
| Si puede confirmar una cita | `puede_confirmar` de cada cita (`portal.service.puede_confirmar`), en la clínica desde que se programa y en casa cuando ya tiene ruta. `POST /portal/servicios/{id}/confirmacion` lleva la fecha que la familia vio, y si TIMU la movió mientras tanto no confirma la otra (unidad 9b) | «Confirmar cita» en `CitasPortal.tsx` |
| Entre qué horas llega TIMU, quién va y qué tener en cuenta | `llegada_desde`, `llegada_hasta` y `atiende_nombre`, en casa y con ruta, e `indicaciones`, escritas para la familia y aparte de las observaciones del equipo (unidad 9c) | la cita en `CitasPortal.tsx` |
| Si puede agendar lo que eligió, por qué no, desde cuándo sí, y si puede pedir que TIMU lo revise | `GET /portal/elegibilidad`, al elegir peludo y servicio (unidad 8c) y con cada día (`fecha`, unidad 13). Da `elegible`, los motivos con las palabras de la familia, `desde` (el primer día con horarios en que sí, buscado hasta 31 días después de que vuelva a haber cupo o acabe la carencia, o vacío si no lo hay), `puede_pedir` (no con el plan en pausa o vencido, ni en la espera para reactivar, ni en carencia, ni en un preventivo, y también si sí puede en la consulta en una aliada), `si_antes` (solo en carencia, que puede pedirla como servicio particular y, en una aliada, desde qué día la puede pedir) y `ya_pedida` (una solicitud abierta del mismo peludo y servicio) | `AgendarModal` en `Agenda.tsx`. Con `desde`, abre el calendario en ese día y lo dice. En un día que no, cambia los horarios por el porqué y ofrece «Pedir que TIMU lo revise», que manda ese día con la solicitud. Sin `desde`, no hay calendario. «Cambiar la fecha» se abre en el día de la cita, que dentro de su mes se mueve siempre |
| Si puede cambiar su cita a un día, por qué no y desde cuándo sí | `GET /portal/servicios/{id}/reprogramacion`, con el día (unidad 13). A un mes o un año sin cupo no la mueve la familia, y le dice que escriba, porque el equipo sí puede. En carencia no la mueve nadie | `ReprogramarModal` en `CitasPortal.tsx` |

Cada motivo de `servicios.elegibilidad` tiene su texto para el equipo y su texto para la familia
(`Motivo`), y el portal solo ve el de la familia. Lo que depende de la fecha (la cobertura que vuelve, la
carencia que acaba y el cupo de ese mes o ese año) se pregunta con cada día, y del día en que vuelve la cobertura solo se
ofrecen las horas que ya cubre. El error de agendar también sale con el texto para la familia
(`NoElegible`, en `portal/router.py`).

## Pagar

- `POST /portal/pagos` con `cuota_id` paga esa cuota; sin él, todo lo abierto
  (`portal.service.iniciar_pago`). El verde de la pantalla paga todo; «Pagar esta» paga una.
- Devuelve el enlace de Wompi y la familia sale del portal. Vuelve a `/portal/pagos/:pagoId`, y
  esa pantalla pregunta por el pago cada pocos segundos mientras siga `pendiente`
  (`useMisPagos(esperando)`): el estado real llega por el webhook de la pasarela, que aplica el
  pago y pone al día a la familia. Un plan en pausa sale de ella, pero la cobertura vuelve 24 horas
  hábiles después de confirmado el pago (respuestas 48 y 59 de TIMU; `periodos_sin_cobertura`, unidad
  64b): mientras tanto `aviso_pausa` de `GET /portal/plan` dice la hora en que vuelve, y se puede
  agendar para después de ella.
- El próximo cobro del estado de cuenta puede no tener cuota todavía (un plan en pausa no las
  genera). El inicio lo enseña como estación, sin botón de pago.

## Cómo se le dice a la familia

Las palabras para la familia no son las del equipo. Viven en el portal, no en `lib/estados.ts`
(que comparte el panel):

- **El plan**: `estadoDelPlan` y `frase` en `plan.ts`. «Congelada» es «En pausa», con tono de
  aviso y una frase que dice por qué y qué hacer. En la espera de 24 horas hábiles tras pagar el
  contrato ya está activo, pero la insignia no dice «Activo» sino cuándo vuelve la cobertura
  («Vuelve el 8 dic», de `cobertura_vuelve`), y el aviso da la hora.
- **Las citas**: `estadoDeCita` en `citas.ts` («Programada», «Confirmada», «Por autorizar», «En camino»…).
  Una visita en camino o en atención es de ahora, aunque su hora ya haya pasado.
- **Las cuotas**: `nombreCuota` en `pagos.ts`, por su mes. La `descripcion` del backend es
  técnica («Cuota 2026-08»); solo manda en los ajustes, que los escribe el equipo.
- **Los cupos**: `cupo` en `plan.ts`, siempre con el número («le quedan 4 de 6 este año» o
  «sin tope de usos este mes»). Nunca «ilimitado» (manual de marca, voz). En carencia dice lo que da y desde
  qué día («1 al mes desde el 9 de enero», `empieza` de `GET /portal/plan`), sin el visto verde.

## Datos de demostración

`datos_demo` crea tres familias con portal, con la clave `demo12345`. Ana Ruiz
(`ana@example.com`) tiene el plan **en pausa** por cuotas vencidas, el estado más difícil, y Jorge
(`jorge@example.com`) está al día. Beatriz (`beatriz@example.com`) está recién afiliada y es la única con su
contrato en PDF. Otros estados se capturan interceptando la API ([`frontend/capturas-revisor.md`](frontend/capturas-revisor.md)).

## Lo que queda abierto

- ~~**La consulta en la clínica no se agenda desde el portal**~~ y ~~**las cuatro reglas
  copiadas**~~: resueltas el 2026-11-16 (`DEU-2`, tabla de arriba).
