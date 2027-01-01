# Bloque 6: clínicas aliadas

Las obligaciones de 6.22 del [documento de
requerimientos](../documento-requerimientos-funcionales.md), una por fila, con el texto del
documento, en el orden en que se auditan. Método, tipos, veredictos y avance: [README](README.md).
Las rutas de la evidencia son relativas a la raíz del repositorio.

## 6.22. Gestión con clínicas aliadas

**Auditado el 2026-11-29.** Lo que ya se decidió en [pendientes
externos](../pendientes-externos.md) («Remisiones a clínicas aliadas») se audita contra lo
decidido: el corte de la vigencia con la baja (provisional desde el 2026-11-16) y la remisión que
vence sin usarse (resuelto el 2026-11-21).

**Lo que hay:**
- **La remisión va de TIMU a la clínica.** Atención la emite en Aliadas (`NuevaRemision`,
  `frontend/src/features/aliadas/EmitirRemision.tsx:25`): elige la familia, el peludo, una aliada de
  su departamento y, si tiene varios, el convenio, y escribe el motivo. La clínica no crea nada: con el código
  que trae la familia ve lo mínimo para atender y reporta la atención
  (`backend/app/modules/aliadas/router.py:729` y `:743`). No ve las remisiones por usar, porque el
  código es la prueba de que la familia se presentó (decidido con el usuario el 2026-11-16).
- **Al emitir se valida lo mismo que al agendar un servicio** (`emitir`,
  `backend/app/modules/aliadas/service.py:370`, que llama a `servicios.elegibilidad`,
  `backend/app/modules/servicios/service.py:346`): la familia sin baja, un contrato vigente y sin
  vencer, ni en mora ni congelado, el peludo activo y en el contrato, y que su plan incluya
  «Atención en clínica aliada» con cupo. Después, que la aliada tenga un convenio vigente para ese
  plan o uno general; el del plan gana (`convenios_vigentes`, `:293`). Si algo falla, la API dice
  todos los motivos y no guarda nada.
- **La remisión crea su servicio**, del tipo que se remite (`atencion_aliada` o, desde el 2026-12-20,
  `consulta_aliada`), autorizado por quien la emite y agendado: ocupa el cupo del beneficio que gasta
  ese tipo. Copia del convenio el nombre del beneficio, el porcentaje y el tope, salvo en la consulta,
  que los copia del plan, y vence a los 30 días (`REMISION_VIGENCIA_DIAS`).
- **La clínica reporta** la fecha, el valor y un resumen clínico. Lo cubierto es el porcentaje del
  valor hasta el tope (`cubre`, `:647`), la misma cuenta que ve antes de reportar, y el servicio
  se completa. Tiene 7 días tras la vigencia para reportar lo atendido dentro de ella
  (`REMISION_GRACIA_REPORTE_DIAS`); pasados, la tarea diaria la pasa a `vencida` y libera el cupo
  (`vencer_sin_uso`, `:622`).
- **La baja de la familia o la cancelación del contrato cortan la vigencia** ese día, sin anularla
  (`cortar_vigencia_al_cancelar`, `:599`), como se decidió de forma provisional. La mora y la
  congelación la dejan servir hasta que vence.
- **Gerencia y Operaciones liquidan por periodo** lo que TIMU le debe a cada aliada, con su CSV
  (`liquidacion`, `:846`), y la aliada ve lo mismo de lo suyo.
- **Reproducido el 2026-11-29 contra `db-test`**, con pruebas temporales que no quedaron en el
  repositorio:
  - (a) Un plan cuya «Atención en clínica aliada» cubre el 40 %, con un tope de $ 500.000 por
    episodio y 60 días de carencia, y una aliada con un convenio general del 80 %, con tarifa de
    $ 120.000 y sin tope. La remisión se emite el día de la afiliación y lleva el 80 % sin tope. La
    clínica reporta $ 10.000.000 y TIMU cubre $ 8.000.000.
  - (b) Una aliada con dos convenios generales, «Radiografía» (80 %, tope de $ 200.000) y
    «Hospitalización» (40 %). Una remisión por «Hospitalización por parvovirus», con «El que
    aplique por plan», sale con el de Radiografía. Corregido el 2026-12-24, hay que elegir.
  - (c) Una familia con dos peludos: a uno se le emite una remisión y después se le da de baja. La
    clínica la sigue viendo «Por usar» y reporta su atención, que queda utilizada.
  - (d) La familia se congela después de emitida la remisión: la clínica la ve vigente y reporta.
    Es lo provisional.
  - (e) Una familia en mora: la remisión se rechaza («La familia tiene cartera vencida») y no queda
    nada: ni la remisión, ni el servicio, ni una fila de auditoría. Una emisión aceptada sí deja la
    suya, con el usuario.
  - (f) Emitida la remisión, a la familia no le sale ningún mensaje ni se encola ninguna tarea. El
    resumen que reporta la clínica no lo devuelve ni la bandeja de remisiones ni el servicio, y
    tampoco quién la emitió.
  - (g) Una familia con la cuota vencida hace tres días y sin pagar, con el contrato aún activo: la
    remisión se emite.
  - (h) Un convenio que solo es de otro plan se rechaza, y entre uno general y uno del plan del
    peludo se aplica el del plan. La remisión no guarda el plan.

| ID | Pide | Tipo | Veredicto | Evidencia y hallazgo |
| --- | --- | --- | --- | --- |
| 6.22-01 | Registrar solicitudes provenientes de clínicas aliadas | Exige | Parcial | **La solicitud no nace en la clínica**: la clínica solo valida un código que ya emitió TIMU y reporta lo atendido (`backend/app/modules/aliadas/router.py:729` y `:743`; `test_aliada_ve_lo_minimo_y_reporta`, `backend/tests/test_aliadas.py:342`; `test_aliada_no_entra_al_resto_del_sistema`, `:1060`; e2e-stack `recorridos.spec.ts:538`). Lo que una clínica pide, por ejemplo por teléfono, lo puede registrar Atención como una remisión (`test_remision_valida_y_consume_el_cupo`, `:103`; panel `AliadasPage.secciones.test.tsx:177`), pero **solo si se aprueba**: la que no pasa la validación no deja rastro (reproducido, e). La remisión tampoco dice quién la pidió, salvo lo que diga el motivo. Es el veredicto con la lectura menos exigente, la de que el equipo registre lo que pide la clínica: si TIMU quiere que la clínica la registre ella misma, es Falta. |
| 6.22-02 | Flujo: la clínica pide (hospitalización) → TIMU valida plan → beneficio disponible → estado de pago → calcula o indica el descuento → registra la solicitud | Ejemplo | Parcial | Las validaciones están, en una sola llamada (`servicios.elegibilidad`), y el descuento se calcula (`test_la_cobertura_se_ve_antes_de_reportar_y_es_la_que_se_reporta`, `backend/tests/test_aliadas.py:400`). Pero el flujo empieza en TIMU, no en la clínica (01), y la solicitud solo se registra si se aprueba (e). **A quien emite no se le indica nada antes de emitir**: el formulario muestra el titular, el documento y la ciudad (`frontend/src/features/familias/SelectorFamilia.tsx:38`), no el plan, el estado, lo disponible ni el descuento, mientras que el alta de un servicio sí dice si el plan lo cubre (`frontend/src/features/servicios/NuevoServicioModal.tsx:269`). El porcentaje se ve después, en la bandeja. Y el descuento que se calcula es el del convenio, no el del plan (10). La hospitalización no es un beneficio propio: es la misma «Atención en clínica aliada» que una radiografía, con un cupo común, y se reporta como una atención con un solo valor aunque dure varios días. |
| 6.22-03 | Identificar la familia | Exige | Cumple | La de la mascota (`emitir`, `backend/app/modules/aliadas/service.py:395`). La bandeja dice el titular y lleva a su ficha, y la clínica ve su nombre y los cuatro últimos dígitos de su documento, sin su contacto (`test_la_bandeja_dice_de_quien_es_cada_remision_y_cuantas_hay`, `backend/tests/test_aliadas.py:267`; `test_aliada_ve_lo_minimo_y_reporta`; panel `MiClinicaPage.test.tsx:104`). |
| 6.22-04 | … la mascota | Exige | Cumple | Con su propio plan y su cupo (`test_la_elegibilidad_y_el_cupo_son_los_del_plan_de_cada_peludo`, `backend/tests/test_servicios.py:1551`). El formulario solo ofrece los peludos activos (panel `AliadasPage.secciones.test.tsx:177`), y la clínica ve su nombre, la especie en palabras y la raza (`test_la_vista_dice_si_sirve_entre_que_fechas_y_la_especie_en_palabras`, `backend/tests/test_aliadas.py:376`; e2e-stack `recorridos.spec.ts:558`). |
| 6.22-05 | … el plan | Exige | Cumple | El del peludo (`contratos.plan_de_mascota`, `backend/app/modules/aliadas/service.py:410`), que decide el convenio: el de su plan gana al general, y uno de otro plan no sirve (comprobado, h; `test_sin_convenio_vigente_no_se_remite`, `backend/tests/test_aliadas.py:328`). **Lo identifica y no lo guarda**: la remisión no lleva el plan ni se lo muestra al equipo ni a la clínica, y con un convenio general ya no se sabe con qué plan se emitió (11). Lo que el plan dice que cubre no se usa (10). |
| 6.22-06 | … el estado de afiliación | Exige | Cumple | Al emitir no se remite a una familia dada de baja, sin contrato vigente, con el plan vencido o congelada; en mora sí, porque conserva los servicios (respuesta 47) (`backend/app/modules/servicios/service.py:368` a `:381`; `test_en_mora_se_remite_y_congelada_no`, `backend/tests/test_aliadas.py:309`; `test_elegibilidad_explica_los_motivos`, `backend/tests/test_servicios.py:147`). Después se cumple lo decidido de forma provisional: la baja o la cancelación del contrato cortan la vigencia ese día y lo atendido hasta entonces se reporta (`test_cancelar_el_contrato_corta_la_vigencia_de_las_remisiones_por_usar`, `backend/tests/test_aliadas.py:884`; `test_la_baja_no_toca_las_remisiones_ya_usadas`, `:1020`), y la mora la deja servir, y la congelación la suspende hasta que vuelve la cobertura (unidad 64; `test_sin_cobertura_la_remision_queda_suspendida_y_vuelve_con_ella`, `backend/tests/test_aliadas.py:512`). **Y el retiro de un solo peludo la corta** desde el 2026-12-10 (unidad 5, problema de diseño 1; antes seguía «Por usar» y TIMU pagaba lo que la clínica reportara, reproducido, c): su remisión deja de servir ese día y la de los demás peludos sigue (`cortar_vigencia_al_retirar`, `backend/app/modules/aliadas/service.py:606`, conectado a `contratos.retirar_mascota`; `test_retirar_un_peludo_corta_la_vigencia_de_su_remision`, `backend/tests/test_aliadas.py:853`). Provisional hasta la pregunta 6.22-06. |
| 6.22-07 | … el estado de pago | Exige | Parcial | No se mira el pago, sino el estado de la afiliación, que lo resume tarde: pasa a «en mora» al quinto día de una cuota vencida, cuando corre el proceso diario (la política de mora provisional). **Antes, una familia con una cuota vencida y sin pagar recibe la remisión** (reproducido, g), que compromete a TIMU hasta 30 días después aunque la familia se congele entretanto (d). Al emitir, el formulario no dice si la familia debe algo. |
| 6.22-08 | … el beneficio disponible | Exige | Parcial | Se valida que el plan del peludo incluya «Atención en clínica aliada», que le quede cupo y que la aliada tenga convenio vigente (`test_remision_valida_y_consume_el_cupo`; `test_sin_convenio_vigente_no_se_remite`). **La carencia se valida** desde el 2026-12-25 (unidad 13, parte 3; `test_en_carencia_no_se_remite`, `backend/tests/test_aliadas.py`). Antes, con 60 días, se remitía el día de la afiliación (reproducido, a). Con un plan sin beneficios no se remite nada desde el 2026-12-25 (`test_con_un_plan_sin_beneficios_no_se_remite_nada`, `backend/tests/test_aliadas.py`). Antes lo cubría todo. El beneficio del plan es uno solo para todo lo que se atiende en una aliada, salvo la consulta, y el del convenio es un texto que no se ata ni a él ni al motivo: con dos convenios se aplicaba el primero, aunque el motivo fuera el del otro (reproducido, b). **Desde el 2026-12-24 hay que elegir** (editor de aliados, parte 5), el del plan sustituye al general del mismo beneficio y no puede haber dos iguales a la vez (`emitir` y `guardar_convenio`, `backend/app/modules/aliadas/service.py`; `test_con_varios_convenios_hay_que_elegir`, `test_el_de_su_plan_sustituye_al_general_del_mismo_beneficio` y `test_no_hay_dos_convenios_iguales_a_la_vez`, `backend/tests/test_aliadas_convenios.py`). Quien emite no ve lo disponible antes de emitir (02). **En Bogotá la consulta en la clínica es en una aliada** (respuesta 67, 2026-12-10), que se pide a TIMU y gasta la consulta médica del plan (respuesta 68). Desde el 2026-12-20 (unidad 72b, parte 3) quien emite dice qué se remite, y la consulta valida y gasta el cupo de la consulta médica (`emitir`, `backend/app/modules/aliadas/service.py`; `test_la_consulta_en_una_aliada_gasta_la_consulta_medica_y_la_cubre_el_plan`, `backend/tests/test_aliadas.py`). Desde el 2026-12-21 (parte 4) la remisión se emite sobre lo que pidió la familia. Desde el 2026-12-24 (editor de aliados, parte 2) solo se remite a quien lo atiende, la consulta a una clínica y lo demás a una clínica o a un especialista (`atiende`, `backend/app/modules/aliadas/service.py`; `test_solo_se_remite_a_quien_lo_atiende`, `backend/tests/test_aliadas_eliminar.py`), y la API da la lista de los que tienen convenio vigente para el plan del peludo, con esos convenios y en todo el departamento, primero su municipio (`para_remitir`; `test_todo_el_valle_de_aburra_ve_los_aliados_del_valle` y `test_solo_se_ofrecen_los_convenios_que_valen_para_el_plan`), y es la única que ofrece la ventana desde la parte 4 (panel `AliadasPage.secciones.test.tsx`; e2e-stack `recorridos.spec.ts`). Lo demás de una aliada sigue esperando la pregunta 6.22-08. |
| 6.22-09 | … la utilización previa del beneficio | Exige | Cumple | Cada remisión es un servicio del peludo que cuenta para el cupo desde que se emite, y la anulada o la vencida lo liberan (`_usos`, `backend/app/modules/servicios/cobertura.py`; `test_remision_valida_y_consume_el_cupo`; `test_la_remision_sin_usar_vence_pasado_el_plazo_y_libera_el_cupo`, `backend/tests/test_aliadas.py:935`). La ficha de la familia dice cuántos lleva cada peludo (panel `FamiliaDetallePage.test.tsx:509`), y el portal lo cuenta igual (`backend/app/modules/portal/service.py:141`). El periodo es el de la fecha en que se emite, y el año, el calendario (provisional, 6.5-07). Se cuentan usos, no dinero: no hay un tope en pesos al año que se vaya gastando. El formulario de la remisión no lo muestra. |
| 6.22-10 | … el descuento o condición aplicable | Exige | **Contradice** | La cuenta es correcta y es la misma antes y al reportar (`test_la_cobertura_se_ve_antes_de_reportar_y_es_la_que_se_reporta`; `test_liquidacion_por_periodo`, `backend/tests/test_aliadas.py:1082`). Pero **la condición que se aplica es la del convenio, no la del plan de la familia**. El beneficio del plan tiene su porcentaje, su copago y su tope por episodio, y es lo que la familia lee en el contrato, en el portal y en la página del plan (`texto_beneficio` y `texto_cubre`, `backend/app/modules/planes/service.py`; en el contrato, con su copago, su tope y su detalle desde el 2027-01-01, `test_dice_el_copago_y_el_tope_como_la_pagina_del_plan`, `backend/tests/test_contrato_pdf.py`). **La consulta sí se cubre con el porcentaje y el tope del plan** desde el 2026-12-20 (unidad 72b, parte 3), sin su copago, que con el resto sigue en la unidad 15. La remisión copia el del convenio (`backend/app/modules/aliadas/service.py:457`) y nadie compara los dos: el plan dice 40 % y la clínica aplica 80 % (reproducido, a). En los datos de demostración, el convenio de hospitalización de Integral Vet es general, del 60 %, y se le aplica igual a un peludo de Mi Amigo Fiel, cuyo plan dice 40 %, que a uno de Amigos por Siempre, que dice 80 % (`backend/scripts/seed.py:105` y `:109`; `backend/scripts/operacion_demo.py:1429`). **La tarifa del convenio no limita nada**: sin tope, TIMU cubre el porcentaje de lo que la clínica reporte, $ 8.000.000 de una atención pactada en $ 120.000 (reproducido, a). Y con varios convenios, la condición es la del primero (b). |
| 6.22-11 | Todo el proceso queda registrado | Exige | Parcial | Queda la remisión con quién la emitió, su servicio con quién lo autorizó, el reporte con quién, cuándo, el valor, lo cubierto y el resumen, la anulación con su motivo y el vencimiento, y la base audita cada cambio con su usuario (`backend/app/modules/aliadas/models.py:104`; comprobado, e). Pero **la solicitud rechazada no queda** (e), y **lo que se validó al emitir no se guarda**: el plan, el estado y el pago de ese día. **Lo registrado no se lee**: ninguna ruta devuelve el resumen de la clínica, quién emitió, quién reportó ni el motivo de la anulación (`RemisionRead`, `backend/app/modules/aliadas/router.py:310`; reproducido, f); a la clínica se le decía que sí, y desde el 2026-11-30 se le dice que queda guardado con la remisión (`ValidarRemision.tsx`). No llega a la historia clínica del peludo. **Y a la familia no le llega nada**: emitir no le escribe (reproducido, f) y el portal no muestra sus remisiones; desde el 2026-11-30 el panel le dice a quien emite que la plataforma no se lo envía (`Remisiones.tsx`). Por dónde le llega el código lo tiene que decidir TIMU ([pendientes externos](../pendientes-externos.md), punto 1); mientras tanto se lo dice el equipo por fuera, sin registro. |

**Lo que hay que decidir:**
- 10: quién manda, el plan o el convenio (pregunta para TIMU), y que la tarifa o un tope limiten lo
  que TIMU cubre. Con 08, que el convenio se ate al beneficio del plan y a lo que se remite.
- 01, 02 y 11: que la solicitud de la clínica exista antes de aprobarse, con su origen y su
  resultado, también si se rechaza (problema de diseño 14), y si la registra la clínica (pregunta
  para TIMU).
- 06: que la baja de un peludo corte su remisión como la de la familia (problema de diseño 1).
- 07: si una cuota vencida que aún no pasa a mora impide remitir (con la política de mora de la
  segunda tanda).
- 11: que se vean el resumen de la clínica, quién emitió y quién reportó (problema de diseño 7), y
  que lo atendido en la aliada llegue a la historia clínica. Por dónde le llega el código a la
  familia ya está en pendientes externos; mientras se decide, el panel no puede seguir diciendo que
  le llega por WhatsApp.
