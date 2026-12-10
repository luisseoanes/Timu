# Bloque 1: estados y ciclo de vida

Las obligaciones de 6.10, 6.23, 6.1 y 6.12 del [documento de
requerimientos](../documento-requerimientos-funcionales.md), una por fila, con el texto del
documento, en el orden en que se auditan. Método, tipos, veredictos y avance: [README](README.md).
Las rutas de la evidencia son relativas a la raíz del repositorio.

## 6.10. Estados de los servicios

**Auditado el 2026-11-24** (ejemplo del método).

**Lo que hay:**
- El servicio tiene ocho estados (`backend/app/core/enums.py:38`): `solicitado`, `agendado`,
  `en_ruta`, `en_atencion`, `completado`, `pendiente_autorizacion`, `reprogramado` y `cancelado`.
- Su grafo está en `backend/app/modules/servicios/state_machine.py:14` y la base lo hace cumplir
  (`test_la_base_rechaza_una_transicion_fuera_del_grafo`, `backend/tests/test_persistencia.py:614`).
- Aparte, el pendiente de una atención tiene sus propios estados (`pendiente_autorizacion`,
  `autorizado`, `en_gestion`, `resuelto` y `rechazado`, en `backend/app/modules/servicios/models.py:113`),
  y el preventivo tiene `programado`, `aplicado` y `cancelado` (`backend/app/core/enums.py:370`).
- Ninguno de los tres modela el contacto con la familia.

| ID | Pide | Tipo | Veredicto | Evidencia y hallazgo |
| --- | --- | --- | --- | --- |
| 6.10-01 | Estado «Pendiente» | Ejemplo | Parcial | Equivale a `solicitado`: registrado y sin agendar. Probado en `test_flujo_normal` (`backend/tests/test_state_machine.py:8`). Equivalencia aprobada por el usuario el 2026-11-30, pero `solicitado` solo existe un instante dentro de `agendar` (6.5-03): Parcial hasta el problema de diseño 14. |
| 6.10-02 | Estado «Contactado» | Ejemplo | Falta | No existe ni en el servicio, ni en el pendiente, ni en el preventivo. Nada registra que se contactó a la familia; ver también 6.8-12 y 6.8-13. |
| 6.10-03 | Estado «Autorizado» | Ejemplo | Parcial | En el servicio es una marca, no un estado: `autorizado`, `autorizado_por_id` y `autorizado_en` (`backend/app/modules/servicios/models.py:86`). Al autorizar, `pendiente_autorizacion` pasa a `agendado` (`backend/app/modules/servicios/service.py:741`; prueba en `test_ciclo_de_vacunacion`, `backend/tests/test_servicios.py:220`). El pendiente sí tiene el estado `autorizado`. Decidido con el usuario el 2026-11-30: no es una equivalencia, pasa a ser un estado del servicio (problema de diseño 9). |
| 6.10-04 | Estado «Programado» | Ejemplo | Equivalente | Equivale a `agendado`, que tiene fecha y franja (`backend/app/modules/servicios/service.py:523`). Aprobado por el usuario el 2026-11-30; probado en `test_flujo_normal` (`backend/tests/test_state_machine.py:8`). El panel lo dirá «Programado». |
| 6.10-05 | Estado «Confirmado» | Ejemplo | Falta | No hay paso de confirmación. El portal decía «Confirmada» en cuanto la cita estaba `agendado` (Contradice hasta el 2026-11-30); ahora dice «Programada» (`estadoDeCita`, `citas.ts`; prueba «lo agendado está programado, no confirmado…», `citas.test.ts`). El documento pone la confirmación como un paso propio, después de la programación (6.5-02) y como algo que se genera (6.5-13). |
| 6.10-06 | Estado «Realizado» | Ejemplo | Equivalente | Equivale a `completado`, que exige los pasos obligatorios del tipo (`backend/app/modules/servicios/service.py:558`; `test_flujo_normal`). Aprobado por el usuario el 2026-11-30. El panel lo dirá «Realizado». |
| 6.10-07 | Estado «Reprogramado» | Ejemplo | Cumple | Existe, exige motivo y dispara la tarea «Acordar nueva fecha con la familia» (regla `servicio_reprogramado`, `backend/app/modules/reglas/datos.py:151`; `test_reprogramar_dispara_tarea_de_operaciones`, `backend/tests/test_servicios.py:371`). Es de paso: `reprogramar` lo atraviesa y deja el servicio en `agendado` con la fecha nueva (`backend/app/modules/servicios/service.py:527`), así que un listado nunca lo muestra en ese estado. Queda en la auditoría de la fila. |
| 6.10-08 | Estado «Cancelado» | Ejemplo | Cumple | Existe, exige motivo y libera el cupo (`test_cancelar_exige_motivo_y_libera_cupo`, `backend/tests/test_servicios.py:360`). |
| 6.10-09 | Estado «No autorizado» | Ejemplo | Parcial | Tres caminos distintos. El pendiente tiene `rechazado`, probado en `backend/tests/test_servicios.py:433`. El preventivo pasa a `cancelado` con el motivo «La familia no autorizo el preventivo» (`backend/app/modules/preventivos/service.py:341`), sin ninguna prueba. Y el servicio no tiene rechazo: solo se puede cancelar. Por eso no se distingue un «no autorizado» de una cancelación cualquiera, ni para filtrar ni para disparar una regla. |
| 6.10-10 | Estado «Sin respuesta» | Ejemplo | Falta | No existe en ninguno de los tres. Una familia que no contesta no deja rastro ni dispara nada. |
| 6.10-11 | Los estados permiten generar tareas, alertas y acciones posteriores | Exige | Parcial | El mecanismo existe y está probado. Cada cambio de estado evalúa las reglas `servicio.transicion`, con acciones de tarea y de mensaje (`backend/app/modules/servicios/service.py:703`, `backend/app/modules/reglas/acciones.py:109`), y publica el evento `servicio.<estado>` (`backend/app/modules/servicios/state_machine.py:28`). La encuesta se engancha al de `completado` (`backend/app/workers/tasks/encuestas.py:15`; `test_completar_el_servicio_programa_la_encuesta`). Las reglas se editan en Administración (`DEU-8`). Pero los estados que faltan (02, 05, 09, 10) no pueden disparar nada, y la acción «notificar» es un mensaje a la familia, no una alerta al equipo: las alertas, en 7 y 8. |

**Lo que hay que decidir:**
- Las equivalencias de 01, 03, 04 y 06.
- Si «Contactado», «Confirmado», «No autorizado» y «Sin respuesta» se añaden como estados del
  servicio o como registro de contacto aparte. Los dos primeros y el último describen la gestión
  con la familia, que hoy no se modela en ningún sitio. Es la misma pregunta que 6.8-12 y 6.8-13,
  y conviene decidirla junto con 6.5 y 6.8.
- Que el portal deje de decir «Confirmada» sin confirmación, sea cual sea la decisión anterior. Hecho el
  2026-11-30.

## 6.23. Estados de afiliación

**Auditado el 2026-11-24.**

**Lo que hay:**
- El estado de afiliación tiene cinco valores (`backend/app/core/enums.py:28`): `prospecto`,
  `activa`, `en_mora`, `congelada` y `cancelada`. Vive en el contrato y la familia lo copia de su
  contrato vigente (`_sincronizar_familia`, `backend/app/modules/cartera/service.py:260`).
- Los tres primeros cambios los deciden las reglas `cartera.estado`, con días editables en
  Administración: en mora a los 5 días, congelada a los 30 y activa al ponerse al día
  (`backend/app/modules/reglas/datos.py:40`; `reevaluar_estado`, `backend/app/modules/cartera/service.py:269`).
- La cancelación la hace `cartera.cancelar` (`backend/app/modules/cartera/service.py:676`), sola o
  dentro de la baja de la familia.
- **Reproducido el 2026-11-24 contra `db-test`**, con una prueba temporal que no quedó en el
  repositorio. Una familia con una visita a domicilio agendada y su calendario preventivo, tras
  cancelar su contrato, conserva el servicio en `agendado`, que sigue saliendo en `por_rutear` (lo
  que se propone al planear la ruta del día), y sus preventivos siguen en la bandeja.

| ID | Pide | Tipo | Veredicto | Evidencia y hallazgo |
| --- | --- | --- | --- | --- |
| 6.23-01 | Estado «Activo» (como mínimo) | Exige | Cumple | `activa`. Se vuelve a él al ponerse al día (`test_estados_por_dias_de_mora_y_reactivacion`, `backend/tests/test_cartera.py:152`). |
| 6.23-02 | Estado «Moroso» | Exige | Cumple | `en_mora`, por regla desde el día siguiente al corte (`test_estados_por_dias_de_mora_y_reactivacion`), con los cinco días de gracia que define TIMU el 2026-12-02 ([respuesta 47](respuestas-de-timu.md#respuestas-47-a-51-recibidas-el-2026-12-02)): **desde el 2026-12-03 (unidad 17) conserva el acceso a todo el plan**. Se agenda en el panel y en el portal, se remite a una clínica aliada, y el portal no lo dice en pausa (`test_en_los_dias_de_gracia_se_agenda`, `backend/tests/test_servicios.py`; `test_en_mora_se_remite_y_congelada_no`, `backend/tests/test_aliadas.py`; `test_en_mora_el_portal_deja_agendar`, `backend/tests/test_portal.py`). Agregar un peludo en esos días sigue sin poderse: TIMU no lo dijo, y es provisional ([pendientes externos](../pendientes-externos.md)). Congelada al empezar el día 6 (6.23-03). |
| 6.23-03 | Estado «Congelado» | Exige | Cumple | `congelada`, por una regla que se edita en Administración (misma prueba; `test_congelada_sigue_generando_cuotas`, `backend/tests/test_cartera.py`). **Valor oficial de TIMU desde el 2026-12-02** ([respuesta 47](respuestas-de-timu.md#respuestas-47-a-51-recibidas-el-2026-12-02)): se congela al empezar el día 6, no a los 30, y sin dejar de generar cuotas (respuesta 49, hecho el 2026-12-03). Desde el 2026-12-03 (unidad 17) la regla sembrada congela el día 6, y la migración `0066` la cambia donde ya estaba sembrada sin pisar lo que editó Administración (`test_0066_pone_la_mora_de_timu_sin_pisar_lo_editado`, `backend/tests/test_migraciones.py`). |
| 6.23-04 | Estado «Cancelado» | Exige | Cumple | `cancelada`: anula las cuotas futuras, apaga la tarjeta, corta las remisiones por usar y, desde el 2026-12-02, propaga a los servicios, la ruta, las bandejas y las tareas (6.23-07; `test_baja_de_familia_cancela_contrato_y_tarjeta` y `test_contrato_por_api_se_crea_renueva_y_cancela`, `backend/tests/test_cartera.py`). **Desde el 2026-12-03 (unidad 17) la plataforma cancela sola a los 30 días calendario sin pago**, como pide TIMU ([respuesta 47](respuestas-de-timu.md#respuestas-47-a-51-recibidas-el-2026-12-02)): la regla `cartera_cancelada` (que Administración edita) pasa por `cartera.cancelar`, con toda su propagación, y se le avisa a la familia («Afiliación cancelada»; `test_a_los_30_dias_sin_pago_se_cancela_sola`, `backend/tests/test_cartera.py`). Un pago no cancela: quien abona y sigue debiendo 30 días o más lo decide la revisión diaria (`test_un_pago_no_cancela_aunque_quede_deuda_de_30_dias`). |
| 6.23-05 | Estado «Retirado» | Exige | Falta | No existe. El indicador «Retiros» del dashboard cuenta los contratos `cancelada` (`backend/app/modules/dashboard/service.py:77`), y «retirar» solo existe para un peludo que sale de un plan de varios (`contratos.retirar_mascota`, 6.3). El documento no dice en qué se diferencia de «Cancelado»: pregunta para TIMU (en el [README](preguntas-para-timu.md)). TIMU lo responde en parte ([documento 03](respuestas-de-timu.md), I.1.10, I.1.11 y II.4): cancela TIMU por mora y se retira la familia, pero un cancelado también se anota como retirado, y hay «Fallecidos». **Respuesta 55 (2026-12-04)**: Retirado es quien decide irse; Fallecido, de la mascota o del afiliado. Unidad 60. **Respuesta 62 (2026-12-04**, [las respuestas 59 a 65](respuestas-de-timu.md#las-respuestas-59-a-65-recibidas-el-2026-12-04)): si fallece el titular el plan se cancela, y un familiar puede retomarlo dentro de 30 días calendario con un contrato nuevo; lo provisional, en la unidad 60. **La 66 (2026-12-05)** lo precisa: dentro de los 30 días conserva el plan, el precio y el tiempo de afiliación, sin carencia, y continúa a paz y salvo; pasados los 30, es una afiliación nueva. |
| 6.23-06 | Los cambios de estado afectan automáticamente los procesos relacionados | Exige | Parcial | **Cancelar y dar de baja ya se propagan** (unidad 4, 2026-12-02; problema de diseño 1), en la misma transacción que la cancelación (`cartera.cancelar`, con lo que le conectan aliadas y servicios en `SIGUEN_A_LA_CANCELACION`): las cuotas futuras, la tarjeta, las remisiones por usar, los servicios que no han empezado y su ruta, las tareas abiertas, y la bandeja de preventivos y el listado de pendientes, que dejan fuera a la familia (07, con sus pruebas). **Retirar un peludo se propaga igual, solo con lo suyo** (unidad 5, 2026-12-10), en la misma transacción que lo saca del contrato (`contratos.retirar_mascota`, `backend/app/modules/cartera/contratos.py:325`, con lo que le conectan aliadas y servicios en `SIGUEN_AL_RETIRO`): su remisión por usar, sus servicios sin empezar y su ruta, las tareas de esos servicios (las demás de la familia siguen), sus pendientes y sus preventivos en la bandeja y el recordatorio (`_seguir_retiro`, `backend/app/modules/servicios/service.py:678`; `test_el_peludo_retirado_no_deja_visitas_ni_tareas_por_hacer` y `test_los_pendientes_del_peludo_retirado_salen_del_listado`, `backend/tests/test_servicios.py:1038` y `:1083`; 6.22-06 y 6.8-01). Cada cambio de estado del contrato publica `contrato.estado_cambiado` (`test_cada_cambio_de_estado_del_contrato_se_publica`, `backend/tests/test_cartera.py`). **Ya estaba**: los avisos de mora, que el proceso diario no manda a una afiliación cancelada ni congelada (`backend/app/modules/cartera/service.py:471` y `:488`); agendar, que se rechaza congelada o sin contrato, y en mora ya no, porque conserva los servicios (respuesta 47; `backend/app/modules/servicios/service.py:172`); los recordatorios de preventivos, que solo reciben los contratos vigentes (`backend/app/modules/preventivos/service.py:443`); y los segmentos de campañas (`backend/app/modules/campanas/segmentos.py:27`). **Lo que no**: congelar no suspende lo ya agendado (08, unidad 18; con la mora de TIMU del 2026-12-02, se congela el día 6). Las familias canceladas antes del 2026-12-02 conservan lo que tenían: la propagación ocurre al cancelar, sin migración. |
| 6.23-07 | Un usuario cancelado deja de aparecer en tareas preventivas y procesos activos | Ejemplo | Cumple | Contradecía hasta el 2026-12-02 (reproducido, arriba); arreglado en la unidad 4 (problema de diseño 1). Al cancelar el contrato, también dentro de la baja (`cartera.cancelar`), en la misma transacción: los servicios que no han empezado se cancelan con su motivo y salen de su ruta, y los que están en ruta o en atención dejan una tarea a Operaciones (`servicios._seguir_cancelacion` y `rutas._seguir_servicio`; `test_quien_se_va_no_deja_visitas_ni_tareas_por_hacer`, `backend/tests/test_servicios.py`; `test_cancelar_el_contrato_saca_sus_visitas_de_la_ruta`, `backend/tests/test_rutas.py`). Los de una clínica aliada los sigue su remisión, que corta su vigencia ese día. Las tareas abiertas se cierran solas, salvo las de Cartera si queda deuda (`tareas.cerrar_las_de_la_familia`; `test_cancelar_cierra_las_tareas_salvo_las_de_cartera_con_deuda`, `backend/tests/test_cartera.py`). Sus preventivos no se cancelan, porque acabaría su serie: la bandeja deja fuera a la familia y al peludo retirado (`_de_la_bandeja`; `test_la_bandeja_deja_fuera_a_quien_se_va_y_al_peludo_retirado`, `backend/tests/test_preventivos.py`), y el recordatorio ya lo hacía. Los pendientes de una atención, igual: salen del listado y siguen en la ficha de su servicio (decidido con el usuario el 2026-12-01; `servicios.pendientes`; `test_los_pendientes_de_quien_se_va_salen_del_listado`). |
| 6.23-08 | Un usuario congelado tiene los servicios suspendidos según las reglas configuradas | Ejemplo | Parcial | Cuándo se congela lo dice una regla editable (6.23-03), y no se le agenda nada nuevo, ni en el panel ni en el portal (`test_elegibilidad_explica_los_motivos`, `backend/tests/test_servicios.py:132`; `test_el_plan_dice_por_que_no_se_puede_agendar`, `backend/tests/test_portal.py:822`). Pero lo ya agendado no se suspende: sigue en `por_rutear`, por el mismo camino que 07, y no se reprodujo con una congelada porque el código no mira el estado. Además, qué se suspende está fijo en el código y no sale de ninguna regla. Desde el 2026-12-02 TIMU congela el día 6 y, al pagar, la cobertura vuelve «dentro de las siguientes 24 horas hábiles»; una visita en esa espera la reprograma la familia o la paga como particular (respuesta 48). Si la orientación virtual sigue con el plan congelado se le preguntó el 2026-12-03 ([pendientes externos](../pendientes-externos.md), «Qué sigue disponible con el plan en pausa o en mora»). Unidad 18. **TIMU respondió el 2026-12-04** ([lo que respondió el 2026-12-04](respuestas-de-timu.md#lo-que-respondió-el-2026-12-04)): congelado no hay ningún servicio del plan, tampoco la orientación virtual; hoy la orientación se admite congelada (`clinica.solicitar_virtual`), el portal dice que sí y una remisión emitida sirve hasta que vence (unidad 64a). Es el valor inicial de lo que se suspende, que sigue eligiendo Administración (unidad 18). **La 60 (2026-12-04**, [las respuestas 59 a 65](respuestas-de-timu.md#las-respuestas-59-a-65-recibidas-el-2026-12-04)): la congelada sí recibe los recordatorios de preventivos, que el código ya le envía, pero no programa, y el panel y el portal ya no la dejan. **Hecho el 2026-12-05** (unidad 64a): sin cobertura (congelada o en la espera para reactivar) no se pide ni se toma de la cola la orientación virtual (`_exigir_cobertura`, `backend/app/modules/clinica/service.py`; `test_sin_cobertura_no_hay_orientacion_virtual`, `backend/tests/test_clinica.py`), y una remisión ya emitida queda suspendida, no cortada: la clínica la ve «Sin cobertura», no se cubre lo atendido un día sin cobertura y vuelve a servir con ella (`vista_aliada` y `reportar_atencion`, `backend/app/modules/aliadas/service.py`; `test_sin_cobertura_la_remision_queda_suspendida_y_vuelve_con_ella`, `backend/tests/test_aliadas.py`). Sigue Parcial: lo ya agendado no se suspende y qué se suspende no lo elige Administración (unidad 18), y el portal aún dice que sí puede hablar con un veterinario. |

**Lo que hay que decidir:**
- Qué es «Retirado» frente a «Cancelado» (pregunta para TIMU).
- Al cancelar o congelar, qué pasa con lo que ya está en marcha: las visitas agendadas (¿se
  cancelan, se suspenden o se avisa al equipo?), los preventivos programados y las tareas abiertas.
  Junto con 6.10 y 6.8, es la misma pregunta: los cambios de estado no se propagan a los procesos.

## 6.1. Gestión de familias, usuarios y mascotas

**Auditado el 2026-11-24.**

**Lo que hay:**
- La ficha de la familia del panel (`frontend/src/features/familias/FamiliaDetallePage.tsx:47`)
  tiene una cabecera con el plan de cada peludo, el estado y la ciudad; la línea de la familia; un
  resumen de mascotas y de cartera; y las pestañas Datos, Mascotas, Cartera, Servicios, Documentos,
  Comunicaciones e Historial, cada una según el perfil (Sección 12).
- La mascota tiene su ficha en una ventana (`frontend/src/features/familias/FichaMascota.tsx:29`)
  con sus datos, su foto, su plan, sus servicios del mes y los enlaces a su historia clínica (solo el
  médico) y a su carnet.
- Las pruebas del panel están en `frontend/src/features/familias/FamiliaDetallePage.test.tsx`
  (citadas por la línea de su `it`); las del backend, donde se indica.

| ID | Pide | Tipo | Veredicto | Evidencia y hallazgo |
| --- | --- | --- | --- | --- |
| 6.1-01 | Crear y administrar un perfil integral de cada familia | Exige | Cumple | La ficha de arriba; se crea, edita, cambia de estado y da de baja (`test_crear_y_listar_familia`, `backend/tests/test_familias.py:55`; `test_baja_logica_oculta_pero_conserva`, `:169`; panel `:95`, `:368`, `:389` y `:617`). |
| 6.1-02 | Familia: datos de contacto | Exige | Cumple | Titular, documento, celular en E.164 y correo (`backend/app/modules/familias/models.py:47`), y hasta tres contactos adicionales (`ContactoFamilia`, `:142`; `test_contactos_adicionales_como_mucho_tres_y_la_baja_libera_su_lugar`, `backend/tests/test_familias.py:961`; panel `:726`). |
| 6.1-03 | Familia: usuarios asociados | Exige | Por decidir | Lo que hay: el titular, que es el único con cuenta en el portal (`usuario_portal_id`, `backend/app/modules/familias/models.py:82`), y hasta tres contactos adicionales sin acceso. El documento llama «usuarios» a los integrantes de la familia (6.2, 6.3), y aquí solo uno puede entrar. Hay que decidir si los contactos cuentan como usuarios asociados o si cada integrante necesita su propio acceso. |
| 6.1-04 | Familia: mascotas asociadas | Exige | Cumple | `Familia.mascotas`; alta y baja (`test_ciclo_de_mascota`, `backend/tests/test_familias.py:234`; panel `:661`). |
| 6.1-05 | Familia: dirección | Exige | Cumple | Dirección, complemento y coordenadas, geocodificadas al guardar (`backend/app/modules/familias/models.py:58`; `test_guardar_direccion_programa_geocodificacion` y siguientes, `backend/tests/test_familias.py:419` a `:452`; panel `:406`). |
| 6.1-06 | Familia: zona/sector | Exige | Cumple | El barrio, obligatorio (`backend/app/modules/familias/models.py:57`, `CHECK barrio_no_vacio`; panel `:406`). Es **texto libre**: la misma zona puede quedar escrita de varias formas. Se revisa en 6.7 (rutas por zona) y en 6.16 (segmentar por zona). |
| 6.1-07 | Familia: plan contratado | Exige | Cumple | El plan de cada peludo en la cabecera y en el estado de cuenta (panel `:158` y `:1170`; «bajo la línea quedan a la vista las mascotas con su plan y la cartera», `LineaFamilia.test.tsx`). |
| 6.1-08 | Familia: estado de afiliación | Exige | Cumple | `Familia.estado` en la cabecera, con su historial (`test_historial_de_estados`, `backend/tests/test_familias.py:190`; panel `:617`). Los estados en sí, en 6.23. |
| 6.1-09 | Familia: estado de pagos | Exige | Cumple | El resumen de cartera (cuota, próximo cobro y vencido) y la pestaña Cartera (`test_estado_de_cuenta`; panel `:151` y `:225`). |
| 6.1-10 | Familia: servicios utilizados mensualmente | Exige | Cumple | La pestaña Servicios abre en el mes en curso, con lo utilizado aparte y el cupo consumido de cada peludo (`GET /servicios/resumen`, `backend/app/modules/servicios/router.py:383`; `test_el_resumen_separa_utilizados_y_pendientes_en_el_rango`, `backend/tests/test_servicios.py:1231`, y `:1267`; panel `:490` y `:529`). |
| 6.1-11 | Familia: servicios pendientes mensualmente | Exige | Cumple | Igual que 10, con lo pendiente aparte y lo abierto de una atención (mismas pruebas). |
| 6.1-12 | Familia: historial de comunicaciones | Exige | Cumple | La pestaña Comunicaciones, enviado y recibido (`test_traza_por_familia`, `backend/tests/test_comunicaciones.py:487`; panel `:803` y `:835`). |
| 6.1-13 | Familia: historial de atención | Exige | Parcial | Lo atendido en casa, en la clínica y en las clínicas aliadas (las remisiones crean su servicio) sale en Servicios → Utilizados, en cualquier rango (6.1-10). **Las orientaciones virtuales (6.17) no salen en ninguna parte de la ficha**, aunque se guardan con la familia (`backend/app/modules/clinica/models.py:146`). La pestaña «Historial» no es esto: dice qué datos de la ficha cambiaron (`FamiliaDetallePage.tsx:271`). |
| 6.1-14 | Familia: documentos asociados | Exige | Parcial | La pestaña Documentos, con lo subido y lo generado (contrato, comprobantes), y con lo que la familia ve en el portal (panel `:1052`, `:1065` y `:1103`). Pero **ninguna prueba del backend sube ni lista un documento**: el panel se prueba con la API simulada, y el backend solo aparece en las matrices de permisos y rendimiento (`backend/tests/test_permisos.py:261`, `backend/tests/test_persistencia.py:1379`). |
| 6.1-15 | Cada mascota con un perfil individual asociado a su familia | Exige | Cumple | La ficha de la mascota (arriba); la base no deja que cambie de familia (`test_mascota_no_cambia_de_familia`, `backend/tests/test_familias.py:268`; panel `:888`). |
| 6.1-16 | Mascota: nombre | Exige | Cumple | `test_ciclo_de_mascota`; panel `:940`. |
| 6.1-17 | Mascota: especie | Exige | Cumple | Del catálogo, con llave foránea (`test_especie_fuera_del_catalogo`, `backend/tests/test_familias.py:146`; panel `:141`). |
| 6.1-18 | Mascota: sexo | Exige | Cumple | Enum de la base (`backend/app/modules/familias/models.py:122`); panel `:940`. El listado de Mascotas enseña el valor crudo («hembra») en vez de «Hembra», un detalle de presentación. |
| 6.1-19 | Mascota: edad/fecha de nacimiento | Exige | Cumple | Fecha de nacimiento, que no puede ser futura (`test_fecha_de_nacimiento_futura`, `backend/tests/test_familias.py:280`; `:290`). No hay forma de dar solo una edad aproximada cuando la familia no sabe la fecha. |
| 6.1-20 | Mascota: raza | Exige | Cumple | `backend/tests/test_familias.py:308`; panel `:940`. |
| 6.1-21 | Mascota: peso | Exige | Cumple | `test_ciclo_de_mascota` (edita el peso); `backend/tests/test_familias.py:308`. |
| 6.1-22 | Mascota: información preventiva | Exige | Cumple | Desde su ficha se abre su carnet, con los perfiles que lo ven (panel `:888` y `:911`). El carnet en sí, en 6.15. |
| 6.1-23 | Mascota: plan asociado | Exige | Cumple | Su plan y lo que paga, y el cambio de plan desde la ficha (panel `:888` y `:1170`). |
| 6.1-24 | Mascota: historial de servicios | Exige | Cumple | Sus servicios del mes en la ficha y la pestaña Servicios filtrada por ella, en cualquier rango (panel `:888` y `:553`). |
| 6.1-25 | Mascota: historia clínica | Exige | Cumple | Enlace a su historia, solo para el médico (panel `:888` y `:911`). La historia en sí, en 6.14. |
| 6.1-26 | Mascota: documentos y archivos | Exige | Parcial | Un documento se ata a una mascota de la familia (clave compuesta, `backend/app/modules/documentos/models.py:27`) y la pestaña Documentos filtra por ella (panel `:1052`). No están en la ficha de la mascota, y les falta la prueba del backend, como a 14. |
| 6.1-27 | **Requerimiento crítico**: lo obtenido por formularios se registra automáticamente en el perfil correspondiente, sin volver a digitar lo que el usuario ya dio | Exige | Parcial | **Sí**: el registro en línea crea o completa la ficha, sus peludos, sus contactos y su afiliación con lo que la familia escribe (`test_el_formulario_deja_la_afiliacion_por_aprobar_con_el_portal_abierto`, `backend/tests/test_registro.py:291`; `test_un_documento_existente_completa_su_ficha`, `:562`), y el formulario que sigue al pago trae lo que dio antes de pagar (`frontend/src/features/publico/CompletarRegistroPage.tsx:193`). **No**: (a) el bot comercial pregunta la ciudad y los peludos y manda el enlace `/afiliacion` sin ellos (`backend/app/modules/comercial/conversacion.py:366`), así que la familia los vuelve a escribir, aunque la portada ya abre la afiliación con lo elegido; (b) Comercial no tiene cómo convertir un interesado en familia, y el equipo vuelve a digitar su nombre, celular, correo y ciudad en «Nueva familia». La entrada pública `POST /formularios/familia`, que nadie usaba y escribía en una ficha sin identificarse, se retiró el 2026-11-30 (`test_sin_identificarse_no_se_crea_ni_se_completa_una_ficha`). Los otros formularios del documento (la autorización de 6.9 y la encuesta de 6.20) se auditan allí. |

**Lo que hay que decidir:**
- 6.1-03: qué es un «usuario asociado» (¿basta con los contactos o cada integrante necesita
  acceso?).
- 6.1-27: cómo pasa a la ficha lo que la familia le dijo al bot o al asesor. `POST
  /formularios/familia` se retiró el 2026-11-30.

## 6.12. Afiliación y creación automática de usuarios

**Auditado el 2026-11-24.**

**Lo que hay:**
- El registro en línea (`backend/app/modules/afiliaciones/registro.py`) va así: la familia elige la
  ciudad, sus peludos y el plan de cada uno, deja su contacto y paga; con el pago aprobado recibe el
  enlace del formulario, y al completarlo se crean o completan la ficha, sus peludos y contactos,
  el contrato con su evidencia de aceptación, la cuota pagada, el calendario preventivo y el acceso
  al portal.
- Lo prueba de punta a punta, con la pasarela simulada,
  `test_el_formulario_crea_la_familia_la_afiliacion_y_abre_la_sesion`
  (`backend/tests/test_registro.py:291`).
- Desde el panel, Comercial afilia a una familia que ya existe (`AfiliarModal`), con enlace de
  pago o pago manual (`POST /afiliaciones/{id}/pago-manual`).

| ID | Pide | Tipo | Veredicto | Evidencia y hallazgo |
| --- | --- | --- | --- | --- |
| 6.12-01 | Conectar formulario → pago → afiliación → contrato → creación de perfil | Exige | Parcial | La cadena está hecha y probada contra la pasarela simulada (arriba). Falta la prueba contra el sandbox de Wompi de TIMU (Externo: [pendientes externos](../pendientes-externos.md#requisito-61-con-el-612)). Y **el equipo no ve los registros en línea**: la API los lista (`GET /afiliaciones`; `test_comercial_lista_los_registros_que_aun_no_tienen_familia`, `backend/tests/test_registro.py:522`), pero ninguna pantalla los usa. Un registro que paga fuera de la pasarela o que no completa el formulario no lo puede terminar nadie desde el panel; solo llega una tarea comercial a las 48 horas (`:764`). Es la fila 6.12 de [lo que falta](../pendiente-en-el-codigo.md), que habla del pago manual: el panel sí tiene pago manual, pero solo para afiliar una familia que ya existe (`frontend/src/features/familias/AfiliarModal.tsx:33`). **Desde el 2026-12-04** (respuesta 52, [lo que respondió el 2026-12-04](respuestas-de-timu.md#lo-que-respondió-el-2026-12-04)) cada afiliación nueva la aprueba Comercial antes de activarse; el registro en línea la activaba sola (`service._completar`). **Desde el 2026-12-05 (unidad 66)** queda por aprobar con la ficha y el portal creados, y Comercial la aprueba o la rechaza con motivo desde la ficha (`test_el_formulario_deja_la_afiliacion_por_aprobar_con_el_portal_abierto` y siguientes, `backend/tests/test_registro.py`; panel `aprobacion.test.tsx`). Sigue Parcial por el sandbox de Wompi y porque el panel no lista los registros que no llegan a la aprobación. |
| 6.12-02 | El formulario alimenta automáticamente el perfil de familia | Exige | Cumple | Titular, documento, barrio, dirección y complemento (misma prueba); un documento que ya existe completa su ficha sin sobrescribirla (`test_un_documento_existente_completa_su_ficha`, `backend/tests/test_registro.py:562`). |
| 6.12-03 | … el perfil de mascota | Exige | Cumple | Nombre (que se corrige en el formulario), especie, sexo, fecha de nacimiento y peso de cada peludo (misma prueba). |
| 6.12-04 | … el plan | Exige | Cumple | El plan de cada peludo, elegido antes de pagar, entra al contrato con el valor que calcula el backend (misma prueba; `test_el_valor_lo_calcula_el_backend_y_no_hay_familia_hasta_el_formulario`, `:192`). |
| 6.12-05 | … los datos de contacto | Exige | Cumple | Celular, correo y contactos adicionales (misma prueba), con lo dado antes de pagar ya puesto en el formulario (`frontend/src/features/publico/CompletarRegistroPage.tsx:193`). |
| 6.12-06 | … la información preventiva | Exige | Falta | El formulario no pregunta nada preventivo (`frontend/src/features/publico/CompletarRegistroPage.tsx`: titular, dirección, contactos, clave y, por peludo, nombre, raza, sexo, nacimiento y peso). El calendario que se crea sale solo del esquema de la especie y de la fecha de nacimiento (`calendario_inicial`, `backend/app/modules/preventivos/service.py:66`), sin saber qué recibió ya la mascota: a una perra vacunada el mes pasado se le programa la vacuna igual. La prueba solo afirma que hay preventivos (`preventivos > 0`). Lo mismo en 6.13. TIMU ya dijo qué pregunta hoy ([documento 03](respuestas-de-timu.md), I.1.2): fechas de la última desparasitación interna y externa, producto, última vacuna y cuál. |
| 6.12-07 | … la información necesaria para programación | Exige | Cumple | Barrio, dirección y complemento (misma prueba), y la dirección se geocodifica para la ruta por el camino del formulario (`backend/app/modules/familias/service.py:456`). Ese camino no tiene una prueba propia de la geocodificación; la del panel, sí (6.1-05). |

**Lo que hay que decidir:**
- 6.12-01: dónde ve y termina el equipo un registro en línea.
- 6.12-06: qué datos preventivos pide la afiliación y cómo ajustan el calendario (junto con 6.13).
