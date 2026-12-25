# Bloque 2: cartera, planes y renovación

Las obligaciones de 6.2, 6.3 y 6.4 del [documento de
requerimientos](../documento-requerimientos-funcionales.md), una por fila, con el texto del
documento, en el orden en que se auditan. Método, tipos, veredictos y avance: [README](README.md).
Las rutas de la evidencia son relativas a la raíz del repositorio.

## 6.2. Gestión de cartera

**Auditado el 2026-11-25.**

Las filas 02 a 06 son los momentos de comunicación del sistema actual de TIMU («por ejemplo»): no
los exige por sí mismos, pero describen el proceso que la plataforma sustituye.

**Lo que hay:**
- Cada contrato emite sus cuotas solo, en su periodicidad: cada día a las 5:00, las que vencen en
  los 5 días siguientes (`generar_cuotas`, `backend/app/modules/cartera/service.py:171`;
  `CUOTA_EMISION_DIAS_ANTES`). Se pagan a mano desde el panel, por la pasarela (Wompi, también
  desde el portal) o con la tarjeta guardada.
- Cada día a las 6:00 (`revisar_mora`) se recalcula el estado con las reglas `cartera.estado`: en
  mora a los 5 días, congelada a los 30 y activa al ponerse al día. También se manda el aviso de
  mora más avanzado de las reglas `cartera.alerta`, a 1, 5, 15 y 25 días
  (`backend/app/modules/reglas/datos.py:37`). Todas se editan en Administración y son provisionales
  («supuestos iniciales que TIMU debe confirmar», `datos.py:1`). **Cambiado el 2026-12-03** (unidad
  17, respuesta 47 de TIMU): en mora desde el día 1, congelada desde el 6 y cancelada a los 30; los
  avisos, provisionales, a 1, 3, 5 y 25 días, y la congelada también recibe el del día 25.
- La bandeja de Cartera (`frontend/src/features/cartera/CarteraPage.tsx:24`) tiene tres vistas:
  Vencidas, Por renovar (6.4) y Todos. El Inicio de Atención y del administrador avisa de los
  contratos con cuotas vencidas.
- Lo que se le dice a la familia sale por WhatsApp con plantillas aprobadas en Meta. Las de mora
  (`cuota_vencida`, `aviso_mora` y `aviso_congelamiento`) aún no están registradas
  ([pendientes externos](../pendientes-externos.md)), así que hoy no sale ningún aviso de mora.
- **Reproducido el 2026-11-25 contra `db-test`**, con pruebas temporales que no quedaron en el
  repositorio:
  - (a) Una regla de `cartera.alerta` con «días de mora al menos −3» se guarda (201), y dos días
    antes del vencimiento no manda nada.
  - (b) Una familia sin tarjeta llega de 1 a 30 días de mora, y a congelada, sin que se cree
    ninguna tarea. Una regla de `cartera.alerta` que crea una tarea se rechaza (422).
  - (c) Una familia congelada desde julio paga lo vencido ($90.000) y vuelve a activa. Al día
    siguiente se emiten de golpe las cuotas de agosto a noviembre, ya vencidas, y la revisión la
    congela otra vez, con $180.000 vencidos y 107 días de mora.
  - (d) Un contrato semestral y uno anual emiten la cuota siguiente a los 6 y a los 12 meses, y
    ninguna en medio.

| ID | Pide | Tipo | Veredicto | Evidencia y hallazgo |
| --- | --- | --- | --- | --- |
| 6.2-01 | Identificar y hacer seguimiento a usuarios con novedades de pago | Exige | Parcial | **Identifica**: «Vencidas» lista cada contrato con cuotas vencidas, su saldo y desde cuándo, los más atrasados primero (`listar_contratos`, `backend/app/modules/cartera/service.py:865`; `test_listado_de_cartera_los_mas_atrasados_primero`, `backend/tests/test_cartera.py:1017`; `test_la_bandeja_separa_la_mora_de_lo_que_esta_por_renovar`, `:1059`; panel `CarteraPage.test.tsx:71`). **El seguimiento se queda en los avisos automáticos a la familia**: la mora no crea tareas (10), la gestión del equipo no se registra (20) y a los que están por pagar no se les identifica (07). |
| 6.2-02 | Momento: recordatorio previo al vencimiento | Ejemplo | Falta | No existe y no se puede configurar. La cuota se emite 5 días antes de vencer (`backend/app/modules/cartera/service.py:175`) sin avisar a nadie, y no hay plantilla declarada para un recordatorio. Las reglas `cartera.alerta` solo se evalúan con una cuota ya vencida (`avisar_mora`, `:421`). **El editor acepta una regla «antes del vencimiento» y la guarda, pero nunca se dispara** (reproducido, a). El motor rechaza al guardarla una condición sobre un dato que el evento no da (`backend/app/modules/reglas/contextos.py:6`), pero no una que no puede cumplirse nunca. Es el primer momento del proceso que TIMU tiene hoy. |
| 6.2-03 | Momento: seguimiento al vencimiento | Ejemplo | Cumple | El día siguiente al vencimiento sale el aviso «Cuota vencida» (regla `alerta_mora_1`, `backend/app/modules/reglas/datos.py:67`), que no se repite (`test_avisos_escalonados_sin_repetir`, `backend/tests/test_cartera.py:325`). Sale cuando la plantilla esté aprobada en Meta (Externo); mientras falta, se reintenta cada día (`test_sin_plantilla_el_aviso_se_reintenta`, `:464`). Con tarjeta guardada, además, se cobra al vencer (`test_cobro_recurrente_con_reintentos`, `:798`), aunque ninguna pantalla registra la tarjeta (10). |
| 6.2-04 | Momento: seguimiento a usuarios con varios días de mora | Ejemplo | Cumple | Avisos a los 3, 5 y 25 días: el del día 5, «Aviso de congelamiento», antes de congelar el 6; el del 25, «Aviso de cancelación», que recibe ya congelada, antes de cancelar el 30 (`test_los_avisos_llegan_antes_de_congelar_y_de_cancelar`, `backend/tests/test_cartera.py`). Si el proceso no corrió algún día, sale el más avanzado y los anteriores quedan como omitidos (`test_avisos_escalonados_sin_repetir`). Desde el día siguiente al corte el contrato pasa a «en mora» (`test_estados_por_dias_de_mora_y_reactivacion`). Los días de los avisos se editan y son provisionales: TIMU no los dio (respuesta 47). Lo que no hay es una tarea para que el equipo llame (10). |
| 6.2-05 | Momento: congelamiento del servicio según las políticas establecidas | Ejemplo | Parcial | Desde el 2026-12-03 (unidad 17, respuesta 47) se congela el día 6 y se cancela sola el 30, por reglas editables (`cartera_congelada` y `cartera_cancelada`, `backend/app/modules/reglas/datos.py`); se le avisa a la familia al congelar, antes de cancelar y al cancelar (`test_a_los_30_dias_sin_pago_se_cancela_sola` y `test_los_avisos_llegan_antes_de_congelar_y_de_cancelar`). Desde el 2026-12-03 (unidad 17) sigue emitiendo cuotas, como pide la respuesta 49 (`test_congelada_sigue_generando_cuotas`, `backend/tests/test_cartera.py`). Pero lo que se suspende está fijo en el código y lo ya agendado no se suspende (6.23-08). Lo que falta es la unidad 18. |
| 6.2-06 | Momento: reactivación una vez realizado el pago | Ejemplo | Cumple | Al pagar lo vencido, el contrato vuelve a «activa» y la familia recibe «Afiliación reactivada» (`aplicar_pago`, que llama a `reevaluar_estado`, `backend/app/modules/cartera/service.py`; `test_estados_por_dias_de_mora_y_reactivacion`). **Hasta el 2026-12-03 la reactivación duraba una noche** (reproducido, c): congelada no se emitían cuotas, y al reactivarse salían de golpe los meses congelados, ya vencidos. **Arreglado en la unidad 17** con la respuesta 49 de TIMU: congelada sigue emitiendo, lo que se pide al pagar es todo lo vencido, y al día siguiente no aparece ninguna cuota vencida (`test_al_reactivarse_no_aparecen_cuotas_vencidas_de_golpe`, `backend/tests/test_cartera.py`). Queda abierto cuándo vuelve la cobertura: «dentro de las siguientes 24 horas hábiles» (respuesta 48, sin los tramos de 1, 3 o 5 días del documento 03); si es un plazo máximo, reactivar al confirmar el pago ya lo cumple, y si es una espera obligatoria falta (unidad 64). Se le preguntó el 2026-12-03. **Respondido el 2026-12-04** ([lo que respondió el 2026-12-04](respuestas-de-timu.md#lo-que-respondió-el-2026-12-04)): es una espera obligatoria, de 24 horas hábiles desde la confirmación del pago; hoy la cobertura vuelve al instante, y por eso sigue Parcial (unidad 64b). La 59 (2026-12-04, [las respuestas 59 a 65](respuestas-de-timu.md#las-respuestas-59-a-65-recibidas-el-2026-12-04)) confirma que se cuentan en días hábiles (el sábado no lo es, como dijo la 48). **La espera, desde el 2026-12-05** (unidad 64b): al congelarse se abre un periodo sin cobertura y, al salir de congelada, la cobertura vuelve 24 horas hábiles después, contadas con el calendario de festivos (`_cerrar_periodo_sin_cobertura`, `backend/app/modules/cartera/service.py`; `app/core/calendario.py`); el aviso dice desde cuándo, y en la espera solo se agenda para después (`test_la_cobertura_vuelve_24_horas_habiles_despues_de_pagar`, `backend/tests/test_cartera.py`; `test_en_la_espera_para_reactivar_se_agenda_despues_de_que_vuelve`, `backend/tests/test_servicios.py`). La miran también la orientación y las remisiones desde el 2026-12-05 (unidad 64a). **Cumple desde el 2026-12-05** (unidad 64): el portal dice la hora en que vuelve y ya nada promete que al pagar se reactiva al instante, tampoco las condiciones del contrato, que pasan a la versión `2026-12-provisional` (`test_las_condiciones_dicen_la_espera_para_reactivar_y_que_en_pausa_no_hay_nada`, `backend/tests/test_documentos.py`). Lo provisional (que vuelva a la misma hora, y desde un día no hábil a las 00:00 del día siguiente al primer hábil) está en los pendientes externos. |
| 6.2-07 | Identificar automáticamente usuarios próximos al vencimiento | Exige | Falta | Ninguna vista, filtro ni segmento dice a quién le vence la cuota en los próximos días. La bandeja tiene Vencidas, Por renovar (la renovación del contrato, 6.4) y Todos (`CarteraPage.tsx:24`), y los segmentos de campañas filtran por días de mora y por renovación, no por el vencimiento de la cuota (`backend/app/modules/campanas/segmentos.py:36`). El dato existe (la cuota se emite 5 días antes) y se ve en cada familia, con el próximo cobro en su pestaña Cartera (`frontend/src/features/familias/CarteraFamilia.tsx:74`) y en su línea, pero hay que abrirlas una a una. |
| 6.2-08 | Identificar usuarios morosos | Exige | Cumple | La vista «Vencidas» con su recuento (01) y el estado «en mora» (6.23-02). El Inicio avisa con el más atrasado (`frontend/src/features/dashboard/DashboardPage.tsx:379`; `DashboardPage.test.tsx:230`). Además, el listado de familias se ordena por urgencia (`backend/app/modules/cartera/service.py:1005`) y las campañas segmentan por días de mora (`test_filtros_combinables`, `backend/tests/test_campanas.py:59`). |
| 6.2-09 | Generar alertas | Exige | Parcial | La única alerta para el equipo es el aviso del Inicio de los contratos con cuotas vencidas (08), que se ve al entrar. Al equipo no le avisa nada de un congelamiento (solo se le escribe a la familia, `_notificar_transicion`, `backend/app/modules/cartera/service.py:385`), de una cuota por vencer (07) ni de un cobro rechazado antes de agotar los reintentos (10). Las reglas de cartera no tienen una acción de alerta al equipo: `cartera.estado` solo cambia el estado y `cartera.alerta` solo le escribe a la familia (`backend/app/modules/reglas/acciones.py:106`). Las alertas transversales, en 7 y 8. |
| 6.2-10 | Crear tareas de seguimiento | Exige | Parcial | Hay dos tareas automáticas, y las dos son del cobro con tarjeta: cuando se agotan los reintentos (`planear_cobros`, `backend/app/modules/cartera/pasarela.py:256`; `test_cobro_recurrente_agotado_crea_tarea`, `backend/tests/test_cartera.py:825`) y cuando un cobro queda sin confirmar (`:884`). **Ninguna pantalla registra una tarjeta** (`POST /cartera/medios-pago` solo lo usan las pruebas), así que en la práctica ninguna de las dos se crea. **Reproducido (b)**: una familia sin tarjeta llega a congelada sin ninguna tarea, y el motor no deja configurar una. Una tarea se puede crear a mano y atarla a la familia (`frontend/src/features/tareas/TareasPage.tsx:332`). Es justo lo que TIMU tiene hoy («una plataforma externa que genera tareas programadas según las fechas de pago»). |
| 6.2-11 | Automatizar o facilitar comunicaciones | Exige | Cumple | **Se automatizan** con reglas editables los avisos de mora (03 y 04) y los de congelamiento y reactivación (`test_estados_por_dias_de_mora_y_reactivacion`). **Se facilitan** las masivas, con campañas por días de mora o por renovación (`test_filtros_combinables`). Huecos: no hay recordatorio previo (02), y el equipo no puede escribirle a una familia desde su ficha ni desde la bandeja de cartera (solo Comercial contesta, desde su bandeja de conversaciones, a quien escribió y pidió un asesor: problema de diseño 8). `POST /comunicaciones/mensajes/plantilla` y `/texto` existen (`backend/app/modules/comunicaciones/router.py:192`), pero ninguna pantalla los usa (la fila de 6.17 y 6.19 de [lo que falta](../pendiente-en-el-codigo.md)). Nada sale sin las plantillas aprobadas en Meta. |
| 6.2-12 | Registrar pagos | Exige | Cumple | **A mano** desde la bandeja y desde la ficha, con referencia única: se aplica de la cuota más antigua a la más reciente y lo que sobra queda como saldo a favor (`registrar_pago_manual`, `backend/app/modules/cartera/service.py:615`; `test_pago_se_aplica_de_la_cuota_mas_antigua_y_sobra_saldo`, `backend/tests/test_cartera.py:485`; panel `CarteraPage.test.tsx:95` y `FamiliaDetallePage.test.tsx:226`). **Por la pasarela**, también desde el portal, con un webhook idempotente y la conciliación (`test_webhook_idempotente_y_conciliacion`, `:617`; `test_pago_en_linea_actualiza_y_da_comprobante`, `backend/tests/test_portal.py:673`). **Con la tarjeta guardada** (`:765`), que ninguna pantalla registra (10). La prueba contra el sandbox de Wompi es Externo. **Lo que se debe de un contrato cancelado** se sigue cobrando (unidad 61, 2026-12-02; antes el panel lo rechazaba, reproducido el 2026-12-01): sin contrato vigente, el pago va al cancelado que aún debe, que sigue cancelado (`aplicar_pago`; `test_lo_que_se_debe_de_un_contrato_cancelado_se_registra_desde_el_panel`, `backend/tests/test_cartera.py`). Si llega sin que nadie del equipo lo registre (por la pasarela o la tarjeta), deja una tarea alta a Cartera (`test_un_pago_que_llega_despues_de_cancelar_deja_tarea_a_cartera`). Qué se hace con lo que sobra a quien paga después de cancelado no lo dijo la respuesta 47 ([lo que falta](../pendiente-en-el-codigo.md)). |
| 6.2-13 | Actualizar el estado del usuario | Exige | Cumple | `reevaluar_estado` (`backend/app/modules/cartera/service.py:269`) corre cada mañana y tras cada pago, venga de donde venga (todos pasan por `aplicar_pago`), con las reglas `cartera.estado`; la familia copia el estado de su contrato (`test_estados_por_dias_de_mora_y_reactivacion`; `test_revision_diaria`, `backend/tests/test_cartera.py:471`). Que la reactivación no dure, en 06. |
| 6.2-14 | Programar automáticamente la próxima fecha de cobro | Exige | Cumple | El día de corte es el del inicio (hasta el 28) y las cuotas se emiten sin duplicar (`generar_cuotas`, `backend/app/modules/cartera/service.py:171`; `test_contrato_con_corte_renovacion_y_primera_cuota`, `backend/tests/test_cartera.py:49`; `test_generacion_de_cuotas_es_idempotente`, `:109`). El estado de cuenta dice el próximo cobro (`test_estado_de_cuenta`, `:545`). Hasta el 2026-12-03, con la afiliación congelada no se programaba nada y el «Próximo cobro» quedaba en una fecha ya pasada (la causa de 06). Desde la unidad 17, congelada sigue emitiendo (respuesta 49) y el próximo cobro es el corte siguiente (`test_al_reactivarse_no_aparecen_cuotas_vencidas_de_golpe`). **Corregido el 2026-11-29, después de la auditoría**: un contrato que empezaba el 29, el 30 o el 31 tenía su primera cuota vencida antes de empezar, y la familia en mora a los pocos días; ahora vence el día del inicio (`vencimiento_de`, `backend/app/modules/cartera/contratos.py:410`; `test_la_primera_cuota_no_vence_antes_de_empezar`, `backend/tests/test_cartera.py:63`). |
| 6.2-15 | Periodicidad de pago mensual | Exige | Cumple | Es la que va por defecto (`backend/app/core/enums.py:347`), con una cuota al mes (`test_generacion_de_cuotas_es_idempotente`). Se elige al afiliar desde el panel (`FamiliaDetallePage.test.tsx:159`) y en el registro en línea (`frontend/src/features/publico/registro.test.tsx:162`). |
| 6.2-16 | Periodicidad de pago trimestral | Exige | Cumple | La cuota cubre 3 meses y la siguiente sale a los 3 meses; con un solo peludo tiene su precio propio, y con dos o más se paga el mensual por los meses (`test_trimestral_con_un_peludo_y_sin_descuento_al_sumar_otro`, `backend/tests/test_planes.py:760`; `test_un_solo_peludo_tiene_el_descuento_de_cada_periodo`, `:405`). El precio trimestral es tentativo ([pendientes externos](../pendientes-externos.md), «Precios de los planes»). |
| 6.2-17 | Periodicidad de pago semestral | Exige | Cumple | El precio se prueba en `test_un_solo_peludo_tiene_el_descuento_de_cada_periodo`, y en el panel en `FamiliaDetallePage.test.tsx:159`. La emisión cada 6 meses no tiene una prueba propia: se comprobó el 2026-11-25 contra `db-test` (d). Es el mismo código que la trimestral (`MESES_PERIODICIDAD`, `backend/app/core/enums.py:357`, y el `CHECK` `meses_periodicidad` de `cuotas`). |
| 6.2-18 | Periodicidad de pago anual | Exige | Cumple | Como 17, con su prueba de precio, en la que el anual de Colita Feliz es un precio especial que se respeta tal cual, y la emisión a los 12 meses comprobada (d). La cuota del segundo año sale aunque nadie haya renovado el contrato, y con el mismo valor (6.4). |
| 6.2-19 | Mantener historial de pagos | Exige | Cumple | Cada pago queda con su medio, referencia, estado y quién lo registró, y su aplicación a las cuotas no cambia una vez escrita (`aplicaciones_pago` en `INMUTABLES`, `backend/app/core/auditoria.py:50`). La familia ve los suyos en el portal (`test_lista_sus_pagos_y_no_paga_lo_que_no_debe`, `backend/tests/test_portal.py:862`). El panel (`CarteraFamilia.tsx:149`) tiene tres huecos. Muestra solo los 24 últimos, sin paginar (`estado_cuenta`, `backend/app/modules/cartera/service.py:943`). Ninguna prueba del panel ni del backend afirma esa lista. Y recorta el instante con `.slice(0, 10)` (`:174`), que da el día en UTC (la trampa del `CLAUDE.md` del panel): un pago hecho después de las 19:00 saldría con el día siguiente (no se comprobó). |
| 6.2-20 | Mantener historial de gestiones de cartera | Exige | Parcial | **Queda**: los mensajes enviados y recibidos, en la pestaña Comunicaciones (`test_traza_por_familia`, `backend/tests/test_comunicaciones.py:734`); los cambios de estado con su motivo, en Historial (`test_historial_de_estados`, `backend/tests/test_familias.py:190`); y cada aviso de mora con su regla, enviado u omitido (`AvisoCartera`, `backend/app/modules/cartera/models.py:221`), que ninguna pantalla muestra. **No queda la gestión del equipo**: que llamó, qué le dijo la familia, que prometió pagar el viernes. Una tarea manual atada a la familia y cerrada con su resolución es lo más parecido, pero la ficha no muestra las tareas de la familia ni la bandeja de tareas filtra por ella. Es el problema de diseño 2. |

**Lo que hay que decidir:**
- 06 y 05: qué pasa con el periodo congelado (si se cobra, si se perdona, si corre la renovación) y,
  con eso, cómo se emite durante el congelamiento. Es una pregunta para TIMU y un cambio, sea cual
  sea la respuesta.
- 02 y 07: el recordatorio previo (cuántos días antes y con qué plantilla) y la vista de los que
  están por pagar. Además, que el editor no guarde una regla que no puede dispararse nunca.
- 09 y 10: qué tareas y alertas genera la cartera para el equipo, y si una regla de cartera puede
  crearlas. Junto con eso, si el cobro con tarjeta guardada tendrá pantalla o se retira.
- 20: el registro de la gestión, junto con 6.10 y 6.8 (problema de diseño 2).

## 6.3. Cambios en planes grupales

**Auditado el 2026-11-25, con dos lecturas.**

**El documento no dice qué es un «plan grupal», y el veredicto depende de eso.** El usuario decidió
el 2026-11-25 auditarlo con las dos lecturas y pedirle a TIMU que lo aclare
([preguntas para TIMU](preguntas-para-timu.md)):

- **Lectura A, la del código: una familia con varios peludos.** Cada peludo tiene su plan, y todos
  pagan la tarifa de su plan para el número total de peludos, aunque estén en planes distintos. Hay
  tarifa de 1 a 4; desde 4, la de 4; como máximo, 10 (`planes.cotizar`,
  `backend/app/modules/planes/service.py:191`). El «integrante» es un peludo: retirarlo
  (`contratos.retirar_mascota`, `backend/app/modules/cartera/contratos.py:338`) pasa a los demás a
  la tarifa del nuevo número desde la siguiente cuota. Los precios por número de peludos son los de
  TIMU ([pendientes externos](../pendientes-externos.md), «Precios de los planes»).
- **Lectura B, la del texto: varias personas o familias bajo un mismo plan** (un plan de empresa,
  un grupo familiar con varios titulares). El documento llama «usuario» a la persona, nunca a la
  mascota: «identificar usuario y mascota» (6.5), «segmentar usuarios y mascotas» y «Grupo
  familiar» (6.16). No existe: un contrato es de una sola familia (`familia_vigente`,
  `backend/app/modules/cartera/models.py:59`), y los contactos adicionales no tienen plan ni acceso
  (6.1-03).

Con la lectura B todas las filas son Falta. Por eso cada fila es **Por decidir**, salvo donde las
dos lecturas dan lo mismo, y la evidencia es la de la lectura A.

**Lo que hay (lectura A):**
- El alta y la baja de un peludo con el contrato vigente las orquesta
  `backend/app/modules/afiliaciones/ciclo.py` (`dar_de_baja_mascota`, `:74`). La baja la hace el equipo desde la ficha, con un motivo; el portal
  no deja retirar un peludo.
- Cada cambio de valor queda en `cambios_plan` (`CambioPlan`, `backend/app/modules/planes/models.py:203`),
  con su tipo (`cambio_plan`, `mascota_alta` o `mascota_baja`), el valor anterior y el nuevo, la
  fecha, quién lo hizo y la regla, si la hubo. La tabla no cambia una vez escrita, salvo `aplicado`
  (`INMUTABLES`, `backend/app/core/auditoria.py:53`).
- **Reproducido el 2026-11-25 contra `db-test`**, con una prueba temporal que no quedó en el
  repositorio. En un contrato anual de dos peludos ($840.000 al año), 40 días después se retira uno
  por la API. El contrato pasa a $480.000 desde la siguiente cuota anual; la ya emitida sigue en
  $840.000, sin ajuste ni saldo a favor. Queda el registro `mascota_baja` (valores, fecha y quién,
  sin regla), y no se crea ninguna tarea ni sale ningún mensaje.

| ID | Pide | Tipo | Veredicto | Evidencia y hallazgo |
| --- | --- | --- | --- | --- |
| 6.3-01 | Gestionar usuarios vinculados a planes grupales | Exige | Por decidir | **A: Cumple.** Se agregan y se retiran peludos, cada uno con su plan, y la composición se ve en la pestaña Cartera, con lo que paga cada uno (`frontend/src/features/familias/CarteraFamilia.tsx:85`). Pruebas: `test_con_dos_peludos_cada_uno_paga_la_tarifa_de_dos_aunque_esten_en_planes_distintos` (`backend/tests/test_planes.py:423`), `test_desde_cuatro_peludos_todos_pagan_la_tarifa_de_cuatro_y_el_maximo_es_diez` (`:446`), `test_el_cambio_de_plan_de_un_peludo_no_cambia_el_de_los_demas` (`:664`), y en el panel `FamiliaDetallePage.test.tsx:719`, `:1226` y `:1253`. **B: Falta.** |
| 6.3-02 | Al retirarse un integrante: identificar el cambio | Exige | Por decidir | **A: Cumple.** El retiro es una acción explícita del equipo, con su motivo (`POST /mascotas/{id}/baja`, `backend/app/modules/afiliaciones/router.py:266`), y queda como `mascota_baja` (reproducido, arriba). No hay otro camino: si la familia avisa por WhatsApp o en el portal, alguien del equipo tiene que hacerlo. **B: Falta.** |
| 6.3-03 | … actualizar la composición del grupo | Exige | Por decidir | **A: Cumple.** La línea del peludo queda inactiva, con su fecha de baja (`AfiliacionMascota`, `backend/app/modules/cartera/models.py:95`, con `CHECK baja_coherente`), y el contrato solo cuenta los vigentes (`contratos.lineas`, `backend/app/modules/cartera/contratos.py:118`). Prueba: `test_un_peludo_mas_baja_la_tarifa_de_todos_desde_la_siguiente_cuota` (`backend/tests/test_planes.py:706`). No se puede retirar el último peludo sin cancelar el contrato (`test_el_unico_peludo_no_se_retira_sin_cancelar_el_contrato`, `:739`). **B: Falta.** |
| 6.3-04 | … aplicar la regla correspondiente | Exige | Por decidir | **A: Parcial.** La regla de precio se aplica sola: la tarifa del nuevo número de peludos, que edita el administrador (09). **Cómo se aplica el retiro, en cambio, está fijo en el código y no consulta ninguna regla**: siempre «desde la siguiente cuota», sin devolver nada del periodo en curso (`_recalcular`, `backend/app/modules/cartera/contratos.py:250`, con `modo="proxima_cuota"`). En un contrato anual, la familia paga hasta casi un año por el peludo que ya salió (reproducido). El cambio de plan sí tiene regla (`plan.cambio`, con prorrateo o desde el periodo siguiente), y el alta desde el portal cobra el ajuste prorrateado (`backend/app/modules/afiliaciones/altas.py:104`). El alta desde el panel, según el código, no cobra nada hasta la siguiente cuota (`contratos.agregar_mascota`, `:309`): **la misma regla no se aplica igual según quién haga el cambio.** **B: Falta.** |
| 6.3-05 | … actualizar el valor a pagar | Exige | Por decidir | **A: Cumple.** El contrato y cada peludo pasan a la tarifa del nuevo número, y el valor por periodo se recalcula, también con el descuento de periodo largo cuando queda un solo peludo (`test_un_peludo_mas_baja_la_tarifa_de_todos_desde_la_siguiente_cuota`, que retira y vuelve a $35.500; `test_trimestral_con_un_peludo_y_sin_descuento_al_sumar_otro`, `backend/tests/test_planes.py:760`). Las cuotas ya emitidas no cambian (04). **B: Falta.** |
| 6.3-06 | … generar alerta o tarea | Exige | Falta | **A y B: Falta.** El retiro no crea ninguna tarea ni alerta (reproducido). Tampoco se puede configurar: no hay evento de reglas para el retiro (el de `plan.mascota` se retiró en la migración 0033, `backend/app/modules/reglas/motor.py:157`). Es el problema de diseño 4. |
| 6.3-07 | … registrar la modificación | Exige | Por decidir | **A: Parcial.** Queda registrado: el `mascota_baja` de `cambios_plan` (valores, fecha y quién, y no cambia una vez escrito), la línea inactiva del peludo con su auditoría, y su baja con el motivo (reproducido). **Pero nadie lo puede ver**: ninguna ruta lee `cambios_plan`, y el Historial de la familia solo muestra los cambios de su ficha (`familias.historial`, `backend/app/modules/familias/service.py:208`). Y ninguna prueba afirma el registro de un retiro; la que hay es la del alta (`test_un_peludo_mas_baja_la_tarifa_de_todos_desde_la_siguiente_cuota`). **B: Falta.** |
| 6.3-08 | … facilitar la comunicación al usuario | Exige | Falta | **A y B: Falta.** El retiro no le dice nada a la familia (no hay plantilla para él; reproducido), y el equipo no puede escribirle desde su ficha (6.2-11). Lo que paga desde ahora solo lo ve si entra al portal (lo de cada peludo al mes, `frontend/src/features/portal/PeludosPortal.tsx:360`). |
| 6.3-09 | Las reglas se pueden modificar después sin reconstruir la plataforma | Exige | Por decidir | **A: Parcial.** **Se cambian sin desplegar**: las tarifas por número de peludos, por periodo y por ciudad (`test_el_administrador_cambia_tarifas_y_ciudades_sin_borrar_nada`, `backend/tests/test_planes.py:490`) y la regla del cambio de plan (`test_cambio_al_proximo_ciclo_por_regla`, `:642`). **Fijo en el código**: cómo se aplica un retiro (04); el máximo de 10 peludos (`MAX_PELUDOS`, `backend/app/modules/planes/service.py:98`); y que el descuento de periodo largo no se acumule con el de cantidad (`:226`). **Fijo en la base**: los cuatro tramos (`PELUDOS_CON_DESCUENTO`, `:99`, y el `CHECK peludos_rango`, `backend/app/modules/planes/models.py:104`), así que un quinto tramo necesita una migración. La propuesta respondió «Cumple» con el motor de reglas, pero el retiro no pasa por él. **B: Falta.** |

**Lo que hay que decidir:**
- Qué es un plan grupal (pregunta para TIMU). Con la lectura B hay que construirlo entero.
- Con la lectura A: qué regla aplica al retirar un peludo (¿desde cuándo, se devuelve lo pagado del
  periodo en curso?) y que la decida una regla editable, como el cambio de plan. Y que el alta cobre
  igual desde el panel que desde el portal.
- Qué tarea, alerta o mensaje deja un retiro, y dónde se ve lo que queda en `cambios_plan`.

## 6.4. Renovación anual

**Auditado el 2026-11-25.**

**Lo que hay:**
- El contrato nace con su fecha de renovación, un año después del inicio
  (`backend/app/modules/cartera/service.py:103`). Cada día a las 6:30, `detectar_renovaciones`
  (`backend/app/modules/cartera/service.py:658`) evalúa las reglas `cartera.renovacion` de los contratos vigentes a los que les faltan 90
  días o menos (`VENTANA_RENOVACION_DIAS`, `:655`, fija en el código). La regla sembrada crea a 30
  días la tarea comercial «Gestionar renovación del contrato» (`renovacion_30_dias`,
  `backend/app/modules/reglas/datos.py:85`).
- La vista «Por renovar» de la bandeja y el Inicio de Comercial muestran esos contratos; Comercial
  los renueva con un botón.
- **Renovar solo mueve la fecha un año** (`renovar`, `backend/app/modules/cartera/service.py:690`).
  La ventana se lo dice así a Comercial: «se extiende un año con el mismo plan y la misma cuota»
  (`frontend/src/features/cartera/CarteraPage.tsx:291`).
- **No renovar tampoco cambia nada, salvo agendar.** Con la fecha vencida, la familia no puede
  pedir servicios («El plan venció… y no se renovó», `backend/app/modules/servicios/service.py:339`;
  en el portal, `test_el_plan_dice_por_que_no_se_puede_agendar`, `backend/tests/test_portal.py:1141`).
  Pero el contrato sigue vigente: las cuotas solo miran el estado (`GENERAN_CUOTAS`,
  `backend/app/modules/cartera/service.py:59`), así que se le siguen emitiendo (la del segundo año de
  un anual sale sin renovar, 6.2, d), cobrando y avisando de mora. Ningún proceso mira la fecha
  vencida.
- **Reproducido el 2026-11-25 contra `db-test`**, con una prueba temporal que no quedó en el
  repositorio. Un contrato de $40.000 al mes a 25 días de su renovación genera la tarea. El
  administrador sube la tarifa a $50.000 y Comercial renueva por la API. La fecha pasa al año
  siguiente y el valor sigue en $40.000. La tarea sigue abierta, no sale ningún mensaje, y el único
  rastro es la fila de auditoría del contrato (`fecha_renovacion`, antes y después), que el
  Historial de la familia no muestra. Después se agrega un peludo, y el contrato entero pasa a la
  lista nueva: $90.000 (2 × $45.000), no $70.000.

| ID | Pide | Tipo | Veredicto | Evidencia y hallazgo |
| --- | --- | --- | --- | --- |
| 6.4-01 | Identificar automáticamente usuarios que cumplen un año en el plan | Exige | Cumple | El proceso diario, la vista «Por renovar», con los que vencen antes primero, y el Inicio de Comercial (`test_renovacion_genera_una_tarea`, `backend/tests/test_cartera.py:563`; `test_la_bandeja_separa_la_mora_de_lo_que_esta_por_renovar`, `:1059`; panel `CarteraPage.test.tsx:122` y `DashboardPage.test.tsx:387`). Va por contrato, no por peludo: uno que entró después cumple el año en la fecha del contrato. |
| 6.4-02 | Generar alerta | Exige | Cumple | El Inicio de Comercial dice cuántos contratos están por renovar y cuál es el primero (`frontend/src/features/dashboard/DashboardPage.tsx:368`; `DashboardPage.test.tsx:387`), y la vista «Por renovar» lleva su recuento. La ventana de 90 días es fija en el código. Al equipo no le llega ninguna alerta cuando la fecha pasa sin renovar, ni la familia recibe ningún aviso. |
| 6.4-03 | Aplicar la regla de actualización correspondiente | Exige | Falta | No hay ninguna regla de actualización. `cartera.renovacion` solo admite crear una tarea (`backend/app/modules/reglas/acciones.py:112`), y `renovar` no consulta ninguna regla (`backend/app/modules/cartera/service.py:690`). |
| 6.4-04 | Actualizar condiciones económicas | Exige | **Contradice** | **La renovación conserva a propósito las condiciones**: «con el mismo plan y la misma cuota» (`CarteraPage.tsx:291`; reproducido, el valor sigue en $40.000 con la tarifa ya en $50.000). **La lista de precios nueva sí llega al contrato, pero cuando no toca**: cada vez que entra o sale un peludo o uno cambia de plan, el contrato entero se vuelve a cotizar con las tarifas de ese día (`_recalcular`, `backend/app/modules/cartera/contratos.py:250`, que llama a `planes.cotizar`; reproducido, el peludo que ya estaba pasa a la tarifa nueva). Dos familias con el mismo plan pagan distinto según si tocaron su contrato después de un cambio de precios, y al retirar un peludo el que queda pasa a la tarifa nueva aunque nadie le cambió nada. No basta con añadir una actualización al renovar: hay que decidir también qué precio conserva cada peludo al entrar o salir otro (6.3-04). |
| 6.4-05 | Generar tarea de comunicación | Exige | Cumple | La tarea «Gestionar renovación del contrato» para Comercial, a 30 días, una por cada fecha de renovación (`clave`, `backend/app/modules/cartera/service.py:684`), con sus días, su área y su prioridad editables (`test_renovacion_genera_una_tarea`). Renovar no la cierra (reproducido): Comercial puede llamar a una familia que ya renovó. No hay mensaje para la familia, que no tiene plantilla. |
| 6.4-06 | Registrar la renovación | Exige | Parcial | **Lo que queda es la fecha nueva** (`test_renovacion_genera_una_tarea`; `test_contrato_por_api_se_crea_renueva_y_cancela`, `backend/tests/test_cartera.py:1093`) y la fila genérica de auditoría del contrato (reproducido). No hay un registro de la renovación con sus condiciones, quién la hizo y cuándo que se pueda ver: ninguna ruta lee la auditoría del contrato. **Y la renovación no la lee nadie más que la agenda**: renovado o no, el contrato se cobra igual (arriba). |
| 6.4-07 | Mantener trazabilidad | Exige | Parcial | La base audita cada cambio del contrato, con quién, cuándo, la petición y el antes y el después (`Auditable`; `test_cada_tabla_auditable_e_inmutable_tiene_su_trigger`, `backend/tests/test_persistencia.py:680`), y la renovación deja su fila (reproducido). Pero esa traza solo la lee quien consulte la base: el Historial de la familia muestra los cambios de su ficha y nada del contrato (`familias.historial`, `backend/app/modules/familias/service.py:208`). Es el problema de diseño 7. |

**Lo que hay que decidir:**
- Qué es renovar para TIMU: con qué regla se actualiza el precio (¿la lista vigente, un porcentaje,
  el IPC?), si cambia algo más (los beneficios, la carencia) y qué pasa si la familia no renueva
  (¿se cancela, se congela, sigue igual?).
- Qué precio conserva cada peludo cuando la lista cambia y entra o sale otro (con 6.3-04).
- Que renovar cierre su tarea y deje un registro que se vea, y que avisar a la familia sea parte de
  la renovación.
