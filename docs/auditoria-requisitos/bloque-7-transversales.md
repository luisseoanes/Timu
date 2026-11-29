# Bloque 7: transversales

Las obligaciones de las Secciones 7, 8, 12 y 13 del [documento de
requerimientos](../documento-requerimientos-funcionales.md), una por fila, con el texto del
documento, en el orden en que se auditan. Método, tipos, veredictos y avance: [README](README.md);
cómo se extrajeron, en su apartado «Cómo se extraen los bloques 7, 8 y el anexo». Las rutas de la
evidencia son relativas a la raíz del repositorio.

## 7. Automatizaciones transversales

**Auditado el 2026-11-29.** «La plataforma deberá permitir crear automatizaciones» se lee como que
TIMU las cree, no como que el proveedor las programe, igual que piden las Secciones 3 y 4 (reglas
que se modifican sin reconstruir la plataforma). Lo que está fijo en el código cuenta como lo que
hay, no como algo que TIMU pueda crear.

**Lo que hay:**
- **Lo que TIMU puede crear son las reglas del motor** (`backend/app/modules/reglas/`).
  Administración las escribe en el panel por campos, las lee en palabras y las prueba antes de
  guardarlas (`frontend/src/features/admin/EditorRegla.tsx`; panel `reglas.test.tsx:227` y
  `:407`), y operan sin desplegar (`test_regla_nueva_opera_sin_desplegar`,
  `backend/tests/test_reglas.py:176`). Cada regla tiene su condición, su acción, su prioridad, una
  vigencia entre fechas y, si se quiere, un plan.
- **Pero solo se cuelgan de siete momentos fijos**, cada uno con los datos que da y las acciones
  que admite (`CONTEXTOS`, `backend/app/modules/reglas/contextos.py:165`; `ACCIONES_POR_EVENTO`,
  `backend/app/modules/reglas/acciones.py:92`):
  - el estado de cartera, cada día y al aplicar un pago: solo cambia el estado del contrato;
  - los avisos de mora: solo un WhatsApp a la familia;
  - la renovación que se acerca: solo una tarea;
  - el cambio de plan de un peludo: cómo se cobra, o no permitirlo;
  - la recomendación de un plan: cuál se recomienda;
  - el cambio de estado de un servicio: una tarea o un WhatsApp a la familia;
  - agendar un servicio: impedirlo con un motivo.

  Un momento, un dato o una acción nuevos los añade un desarrollador.
- **Lo demás que es automático está fijo en el código**, con algunos parámetros que se
  configuran. Lo programa el beat (`backend/app/workers/celery_app.py:53`): cuotas, cobros, mora,
  renovaciones, la agenda preventiva y sus recordatorios, las campañas, las encuestas, los
  reportes y las remisiones. Desde el panel se configuran las horas de la encuesta, los días del
  seguimiento y el puntaje que alerta (6.20 y 6.21), el guion del bot comercial (6.11) y las
  campañas programadas o recurrentes (6.18). Los días de anticipación de las cuotas y de los
  recordatorios preventivos son variables de entorno (`CUOTA_EMISION_DIAS_ANTES` y
  `PREVENTIVO_ANTICIPACION_DIAS`, `backend/app/core/config.py:111` y `:117`).
- **Comprobado el 2026-11-29 contra `db-test`**, con pruebas temporales que no quedaron en el
  repositorio:
  - (a) Una regla nueva, «al completarse un servicio de una familia de Cali, tarea para servicio al
    cliente», crea la tarea para la familia de Cali y no para la de Bogotá.
  - (b) Una regla atada a un plan impide agendar a la familia de ese plan y no a la de otro.
  - (c) Se rechazan al guardarse: una tarea en el estado de cartera o en los avisos de mora, la
    edad de la mascota al agendar, y el plan o el barrio al cambiar de estado un servicio.

| ID | Pide | Tipo | Veredicto | Evidencia y hallazgo |
| --- | --- | --- | --- | --- |
| 7-01 | Crear automatizaciones basadas en: fechas | Exige | Parcial | Las reglas tienen su vigencia entre fechas (`test_desactivar_y_vigencia`, `backend/tests/test_reglas.py:257`), y hay dos cuentas de días que una regla puede mirar: los de mora (`test_regla_nueva_opera_sin_desplegar`) y los que faltan para la renovación (`test_renovacion_genera_una_tarea`, `backend/tests/test_cartera.py:238`). **Ninguna otra fecha**: ni los días desde la afiliación, desde el último servicio o hasta un preventivo, ni el cumpleaños de la mascota. Lo que va por fechas fuera de eso (cuotas, recordatorios preventivos, encuestas, seguimientos) está fijo en el código, con sus días en el panel o en variables de entorno. |
| 7-02 | … estados | Exige | Parcial | El cambio de estado de un servicio dispara reglas con tarea o WhatsApp (`_disparadores`, `backend/app/modules/servicios/service.py:488`; `test_ciclo_de_vacunacion`, `backend/tests/test_servicios.py:161`; `test_reprogramar_dispara_tarea_de_operaciones`, `:255`; comprobado, a), y el estado de la afiliación es un dato de cinco momentos. **El cambio de estado de la afiliación no es un momento**: que una familia caiga en mora, se congele o se reactive no deja crear ninguna regla, y el estado de cartera solo admite cambiar el estado (comprobado, c). Tampoco los estados de un pendiente o de un preventivo. Es el problema de diseño 4. |
| 7-03 | … eventos | Exige | Parcial | Los siete momentos del motor, con lo que da cada uno (`test_los_eventos_dicen_campos_opciones_y_acciones`, `backend/tests/test_reglas.py:400`; panel `reglas.test.tsx:148`). TIMU no puede colgar una regla de nada más: una afiliación nueva, un peludo que se añade, un pago aprobado o rechazado, una encuesta respondida o un mensaje que entra no son momentos del motor. |
| 7-04 | … respuestas | Exige | Parcial | Lo que responde la familia mueve tres automatizaciones, todas fijas salvo un parámetro: el guion del bot comercial, que se edita como dato (`test_arbol_editable_y_validado`, `backend/tests/test_comercial.py:185`; panel `ComercialPage.test.tsx:420`); la encuesta, que alerta desde un puntaje que se configura (`test_calificacion_baja_crea_tarea_con_contexto`, `backend/tests/test_encuestas.py:145`); y el seguimiento, que deja una tarea ante una novedad o una duda (`test_el_seguimiento_que_va_bien_no_deja_tarea_y_una_novedad_si`, `:192`). **Ninguna respuesta es un momento del motor**: TIMU no puede crear una automatización nueva sobre lo que contesta la familia. |
| 7-05 | … condiciones del plan | Exige | Parcial | Una regla se puede atar a un plan en cuatro momentos (el estado de cartera, la renovación, el cambio de plan y agendar), y entonces solo aplica a ese plan (comprobado, b; `test_un_plan_que_no_existe_o_en_un_evento_que_no_lo_admite`, `backend/tests/test_reglas.py:513`). Pero **no en los avisos de mora ni en el cambio de estado de un servicio**, que tampoco dan el plan como dato (comprobado, c). Y lo que el plan incluye (sus beneficios, su cobertura, su carencia o su periodicidad) no es un dato de ninguna regla: solo su código. |
| 7-06 | … datos de la mascota | Exige | Parcial | Solo la especie, y solo al agendar (`DeLaMascota`, `backend/app/modules/reglas/contextos.py:79`), más cuántos peludos y de qué especies en la recomendación. **Ni la edad, ni el peso, ni la raza, ni el sexo, ni su estado preventivo**: la edad se rechaza al guardar (comprobado, c). Lo que se calcula con la edad y la especie, el calendario preventivo (6.8), está fijo en sus esquemas. |
| 7-07 | … pagos | Exige | Parcial | Los días de mora, las cuotas vencidas y el saldo deciden el estado del contrato, cada día y al aplicar un pago (`backend/app/modules/cartera/service.py:436`; `test_estados_por_dias_de_mora_y_reactivacion`, `backend/tests/test_cartera.py:87`), y los días de mora deciden el aviso a la familia (`test_avisos_escalonados_sin_repetir`, `:130`). **Pero una regla de cartera no puede crear una tarea ni avisar al equipo** (comprobado, c), y un pago aprobado o rechazado no es un momento del motor. Las tareas de un cobro con tarjeta que falla están fijas en el código. Es el problema de diseño 4. |
| 7-08 | … servicios realizados | Exige | Cumple | Una regla del cambio de estado a «completado» crea una tarea o le escribe a la familia (comprobado, a; `backend/app/modules/servicios/service.py:488`), y la encuesta y el seguimiento salen solos al completarse (6.20 y 6.21). El WhatsApp de esa regla solo lleva dos variables fijas, el titular y la fecha del servicio (`:519`): no puede nombrar a la mascota ni al servicio. |
| 7-09 | … ubicación | Exige | Parcial | La ciudad es un dato de cuatro momentos (el cambio de estado de un servicio, agendar, el cambio de plan y la recomendación; comprobado, a). **El barrio no lo es de ninguno** (comprobado, c), y los momentos de cartera y de renovación no dan ni la ciudad. |
| 7-10 | … segmentación | Exige | Parcial | La única automatización sobre un segmento es una campaña recurrente, que repite un WhatsApp al segmento cada día, semana o mes (`test_campana_recurrente_se_repite_sola`, `backend/tests/test_campanas.py:307`; panel `CampanasPage.secciones.test.tsx:180`). Un segmento no es un dato de ninguna regla, y no crea tareas (6.16-13). |
| 7-11 | Las automatizaciones pueden ampliarse posteriormente | Exige | Cumple | TIMU añade reglas a cualquiera de los siete momentos sin desplegar (`test_regla_nueva_opera_sin_desplegar`; panel `reglas.test.tsx:227`). Un momento, un dato o una acción nuevos los añade un desarrollador, y la estructura lo vigila: cada momento declara lo que da y lo que admite, y un campo sin nombre en el editor hace fallar el CI (`test_cada_evento_declara_su_contexto_y_cada_campo_tiene_nombre`, `backend/tests/test_reglas.py:318`); uno retirado deja sus reglas a la vista y dice por qué (`test_una_regla_de_un_evento_retirado_dice_por_que`, `:222`). Lo que hace falta añadir para cumplir 01 a 10 es eso, trabajo de desarrollo. |

**Lo que hay que decidir:**
- 01 a 07, 09 y 10: qué momentos, datos y acciones le faltan al motor para que TIMU pueda crear
  lo que pide el documento. Momentos: más fechas (desde la afiliación, desde el último servicio, el
  cumpleaños), el cambio de estado de la afiliación, un pago aprobado o rechazado y una respuesta.
  Datos: la edad y el peso de la mascota, el barrio, el plan en todos los momentos y un segmento.
  Acciones: una tarea y un aviso al equipo en cualquier momento (problemas de diseño 4 y 10). Qué
  automatizaciones usa hoy TIMU es una pregunta para ella.
- 08: que el WhatsApp de una regla pueda nombrar a la mascota y el servicio.

## 8. Dashboard y gestión gerencial

| ID | Pide | Tipo | Veredicto | Evidencia y hallazgo |
| --- | --- | --- | --- | --- |
| 8-01 | Generar información para la toma de decisiones | Exige | Sin auditar | |
| 8-02 | Comercial: leads | Exige | Sin auditar | |
| 8-03 | Comercial: conversión | Exige | Sin auditar | |
| 8-04 | Comercial: ventas | Exige | Sin auditar | |
| 8-05 | Comercial: fuente del lead | Exige | Sin auditar | |
| 8-06 | Comercial: plan adquirido | Exige | Sin auditar | |
| 8-07 | Comercial: seguimientos pendientes | Exige | Sin auditar | |
| 8-08 | Usuarios: usuarios activos | Exige | Sin auditar | |
| 8-09 | Usuarios: nuevos usuarios | Exige | Sin auditar | |
| 8-10 | Usuarios: cancelaciones | Exige | Sin auditar | |
| 8-11 | Usuarios: renovaciones | Exige | Sin auditar | |
| 8-12 | Usuarios: morosidad | Exige | Sin auditar | |
| 8-13 | Servicios: servicios realizados | Exige | Sin auditar | |
| 8-14 | Servicios: servicios pendientes | Exige | Sin auditar | |
| 8-15 | Servicios: servicios preventivos | Exige | Sin auditar | |
| 8-16 | Servicios: servicios reprogramados | Exige | Sin auditar | |
| 8-17 | Experiencia: satisfacción | Exige | Sin auditar | |
| 8-18 | Experiencia: encuestas respondidas | Exige | Sin auditar | |
| 8-19 | Experiencia: inconformidades | Exige | Sin auditar | |
| 8-20 | Experiencia: seguimientos pendientes | Exige | Sin auditar | |
| 8-21 | Indicar qué dashboards están incluidos en la propuesta inicial | Propuesta | Sin auditar | |

## 12. Usuarios y permisos

| ID | Pide | Tipo | Veredicto | Evidencia y hallazgo |
| --- | --- | --- | --- | --- |
| 12-01 | Manejar diferentes perfiles | Exige | Sin auditar | |
| 12-02 | Perfil: administrador | Ejemplo | Sin auditar | |
| 12-03 | Perfil: gerencia | Ejemplo | Sin auditar | |
| 12-04 | Perfil: comercial | Ejemplo | Sin auditar | |
| 12-05 | Perfil: atención al cliente | Ejemplo | Sin auditar | |
| 12-06 | Perfil: operaciones | Ejemplo | Sin auditar | |
| 12-07 | Perfil: personal médico | Ejemplo | Sin auditar | |
| 12-08 | Perfil: otros que puedan incorporarse posteriormente | Ejemplo | Sin auditar | |
| 12-09 | Cada perfil con permisos diferenciados de acuerdo con sus funciones | Exige | Sin auditar | |

## 13. Experiencia de usuario

| ID | Pide | Tipo | Veredicto | Evidencia y hallazgo |
| --- | --- | --- | --- | --- |
| 13-01 | Procurar una interfaz: intuitiva | Exige | Sin auditar | |
| 13-02 | … fácil de aprender | Exige | Sin auditar | |
| 13-03 | … adaptable a dispositivos móviles | Exige | Sin auditar | |
| 13-04 | … adecuada para personal no técnico | Exige | Sin auditar | |
| 13-05 | … que reduzca pasos innecesarios | Exige | Sin auditar | |
| 13-06 | Indicar si la solución es: web | Propuesta | Sin auditar | |
| 13-07 | … responsive | Propuesta | Sin auditar | |
| 13-08 | … PWA | Propuesta | Sin auditar | |
| 13-09 | … aplicación móvil | Propuesta | Sin auditar | |
| 13-10 | … SaaS | Propuesta | Sin auditar | |
| 13-11 | … desarrollo a medida | Propuesta | Sin auditar | |
