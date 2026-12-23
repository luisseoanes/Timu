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
  `frontend/src/features/admin/reglas.test.tsx:407`), y operan sin desplegar (`test_regla_nueva_opera_sin_desplegar`,
  `backend/tests/test_reglas.py:191`). Cada regla tiene su condición, su acción, su prioridad, una
  vigencia entre fechas y, si se quiere, un plan.
- **Pero solo se cuelgan de siete momentos fijos**, cada uno con los datos que da y las acciones
  que admite (`CONTEXTOS`, `backend/app/modules/reglas/contextos.py:169`; `ACCIONES_POR_EVENTO`,
  `backend/app/modules/reglas/acciones.py:106`):
  - el estado de cartera, cada día y al aplicar un pago: solo cambia el estado del contrato;
  - los avisos de mora: solo un WhatsApp a la familia;
  - la renovación que se acerca: solo una tarea;
  - el cambio de plan de un peludo: cómo se cobra, o no permitirlo;
  - la recomendación de un plan: cuál se recomienda;
  - el cambio de estado de un servicio: una tarea o un WhatsApp a la familia;
  - agendar un servicio: impedirlo con un motivo.

  Un momento, un dato o una acción nuevos los añade un desarrollador.
- **Lo demás que es automático está fijo en el código**, con algunos parámetros que se
  configuran. Lo programa el beat (`backend/app/workers/celery_app.py:54`): cuotas, cobros, mora,
  renovaciones, la agenda preventiva y sus recordatorios, las campañas, las encuestas, los
  reportes y las remisiones. Desde el panel se configuran las horas de la encuesta, los días del
  seguimiento y el puntaje que alerta (6.20 y 6.21), el guion del bot comercial (6.11) y las
  campañas programadas o recurrentes (6.18). Los días de anticipación de las cuotas y de los
  recordatorios preventivos son variables de entorno (`CUOTA_EMISION_DIAS_ANTES` y
  `PREVENTIVO_ANTICIPACION_DIAS`, `backend/app/core/config.py:119` y `:125`).
- **Comprobado el 2026-11-29 contra `db-test`**, con pruebas temporales que no quedaron en el
  repositorio:
  - (a) Una regla nueva, «al completarse un servicio de una familia de Cali, tarea para servicio al
    cliente», crea la tarea para la familia de Cali y no para la de Bogotá.
  - (b) Una regla atada a un plan impide agendar a la familia de ese plan y no a la de otro.
  - (c) Se rechazan al guardarse: una tarea en el estado de cartera o en los avisos de mora, la
    edad de la mascota al agendar, y el plan o el barrio al cambiar de estado un servicio.

| ID | Pide | Tipo | Veredicto | Evidencia y hallazgo |
| --- | --- | --- | --- | --- |
| 7-01 | Crear automatizaciones basadas en: fechas | Exige | Parcial | Las reglas tienen su vigencia entre fechas (`test_desactivar_y_vigencia`, `backend/tests/test_reglas.py:273`), y hay dos cuentas de días que una regla puede mirar: los de mora (`test_regla_nueva_opera_sin_desplegar`) y los que faltan para la renovación (`test_renovacion_genera_una_tarea`, `backend/tests/test_cartera.py:538`). **Ninguna otra fecha**: ni los días desde la afiliación, desde el último servicio o hasta un preventivo, ni el cumpleaños de la mascota. Lo que va por fechas fuera de eso (cuotas, recordatorios preventivos, encuestas, seguimientos) está fijo en el código, con sus días en el panel o en variables de entorno. |
| 7-02 | … estados | Exige | Parcial | El cambio de estado de un servicio dispara reglas con tarea o WhatsApp (`_disparadores`, `backend/app/modules/servicios/service.py:1375`; `test_ciclo_de_vacunacion`, `backend/tests/test_servicios.py:235`; `test_reprogramar_dispara_tarea_de_operaciones`, `:508`; comprobado, a), y el estado de la afiliación es un dato de cinco momentos. **El cambio de estado de la afiliación no es un momento**: que una familia caiga en mora, se congele o se reactive no deja crear ninguna regla, y el estado de cartera solo admite cambiar el estado (comprobado, c). Tampoco los estados de un pendiente o de un preventivo. Es el problema de diseño 4. |
| 7-03 | … eventos | Exige | Parcial | Los siete momentos del motor, con lo que da cada uno (`test_los_eventos_dicen_campos_opciones_y_acciones`, `backend/tests/test_reglas.py:417`; panel `reglas.test.tsx:148`). TIMU no puede colgar una regla de nada más: una afiliación nueva, un peludo que se añade, un pago aprobado o rechazado, una encuesta respondida o un mensaje que entra no son momentos del motor. |
| 7-04 | … respuestas | Exige | Parcial | Lo que responde la familia mueve tres automatizaciones, todas fijas salvo un parámetro: el guion del bot comercial, que se edita como dato (`test_arbol_editable_y_validado`, `backend/tests/test_comercial.py:278`; panel `ComercialPage.test.tsx:420`); la encuesta, que alerta desde un puntaje que se configura (`test_calificacion_baja_crea_tarea_con_contexto`, `backend/tests/test_encuestas.py:183`); y el seguimiento, que deja una tarea ante una novedad o una duda (`test_el_seguimiento_que_va_bien_no_deja_tarea_y_una_novedad_si`, `:232`). **Ninguna respuesta es un momento del motor**: TIMU no puede crear una automatización nueva sobre lo que contesta la familia. |
| 7-05 | … condiciones del plan | Exige | Parcial | Una regla se puede atar a un plan en cuatro momentos (el estado de cartera, la renovación, el cambio de plan y agendar), y entonces solo aplica a ese plan (comprobado, b; `test_un_plan_que_no_existe_o_en_un_evento_que_no_lo_admite`, `backend/tests/test_reglas.py:534`). Pero **no en los avisos de mora ni en el cambio de estado de un servicio**, que tampoco dan el plan como dato (comprobado, c). Y lo que el plan incluye (sus beneficios, su cobertura, su carencia o su periodicidad) no es un dato de ninguna regla: solo su código. |
| 7-06 | … datos de la mascota | Exige | Parcial | Solo la especie, y solo al agendar (`DeLaMascota`, `backend/app/modules/reglas/contextos.py:79`), más cuántos peludos y de qué especies en la recomendación. **Ni la edad, ni el peso, ni la raza, ni el sexo, ni su estado preventivo**: la edad se rechaza al guardar (comprobado, c). Lo que se calcula con la edad y la especie, el calendario preventivo (6.8), está fijo en sus esquemas. |
| 7-07 | … pagos | Exige | Parcial | Los días de mora, las cuotas vencidas y el saldo deciden el estado del contrato, cada día y al aplicar un pago (`backend/app/modules/cartera/service.py:582`; `test_estados_por_dias_de_mora_y_reactivacion`, `backend/tests/test_cartera.py:154`), y los días de mora deciden el aviso a la familia (`test_avisos_escalonados_sin_repetir`, `:300`). **Pero una regla de cartera no puede crear una tarea ni avisar al equipo** (comprobado, c), y un pago aprobado o rechazado no es un momento del motor. Las tareas de un cobro con tarjeta que falla están fijas en el código. Es el problema de diseño 4. |
| 7-08 | … servicios realizados | Exige | Cumple | Una regla del cambio de estado a «completado» crea una tarea o le escribe a la familia (comprobado, a; `backend/app/modules/servicios/service.py:1375`), y la encuesta y el seguimiento salen solos al completarse (6.20 y 6.21). El WhatsApp de esa regla solo lleva dos variables fijas, el titular y la fecha del servicio (`:1402`): no puede nombrar a la mascota ni al servicio. |
| 7-09 | … ubicación | Exige | Parcial | La ciudad es un dato de cuatro momentos (el cambio de estado de un servicio, agendar, el cambio de plan y la recomendación; comprobado, a). **El barrio no lo es de ninguno** (comprobado, c), y los momentos de cartera y de renovación no dan ni la ciudad. |
| 7-10 | … segmentación | Exige | Parcial | La única automatización sobre un segmento es una campaña recurrente, que repite un WhatsApp al segmento cada día, semana o mes (`test_campana_recurrente_se_repite_sola`, `backend/tests/test_campanas.py:340`; panel `CampanasPage.secciones.test.tsx:183`). Un segmento no es un dato de ninguna regla, y no crea tareas (6.16-13). |
| 7-11 | Las automatizaciones pueden ampliarse posteriormente | Exige | Cumple | TIMU añade reglas a cualquiera de los siete momentos sin desplegar (`test_regla_nueva_opera_sin_desplegar`; panel `reglas.test.tsx:227`). Un momento, un dato o una acción nuevos los añade un desarrollador, y la estructura lo vigila: cada momento declara lo que da y lo que admite, y un campo sin nombre en el editor hace fallar el CI (`test_cada_evento_declara_su_contexto_y_cada_campo_tiene_nombre`, `backend/tests/test_reglas.py:335`); uno retirado deja sus reglas a la vista y dice por qué (`test_una_regla_de_un_evento_retirado_dice_por_que`, `:238`). Lo que hace falta añadir para cumplir 01 a 10 es eso, trabajo de desarrollo. |

**Lo que hay que decidir:**
- 01 a 07, 09 y 10: qué momentos, datos y acciones le faltan al motor para que TIMU pueda crear
  lo que pide el documento. Momentos: más fechas (desde la afiliación, desde el último servicio, el
  cumpleaños), el cambio de estado de la afiliación, un pago aprobado o rechazado y una respuesta.
  Datos: la edad y el peso de la mascota, el barrio, el plan en todos los momentos y un segmento.
  Acciones: una tarea y un aviso al equipo en cualquier momento (problemas de diseño 4 y 10). Qué
  automatizaciones usa hoy TIMU es una pregunta para ella.
- 08: que el WhatsApp de una regla pueda nombrar a la mascota y el servicio.

## 8. Dashboard y gestión gerencial

**Auditado el 2026-11-29.** Cada indicador se busca primero en el dashboard, que es donde
Gerencia decide: con su período, su ciudad, su serie y su exportación. Lo que solo se ve en una
pantalla de trabajo, sin período ni exportación, o lo que Gerencia no puede leer, cuenta como
Parcial.

**Lo que hay:**
- **El dashboard son diez indicadores** (`INDICADORES`, `backend/app/modules/dashboard/service.py:265`,
  definidos en [indicadores](../indicadores.md)): afiliaciones, retiros, afiliados vigentes,
  recaudo, facturado, recaudo sobre lo facturado, mora al cierre, cumplimiento de rutas, servicios
  completados por tipo y satisfacción. Se calculan para un período y, si se quiere, una ciudad,
  con su serie de 12 meses y su comparación con el período anterior. Se descargan en CSV o Excel,
  y Gerencia los recibe además por correo cada día, semana o mes.
- **Cada perfil ve los suyos en su Inicio** (`INDICADORES_POR_ROL`, `:356`): Gerencia, todos;
  Comercial, afiliaciones, retiros y vigentes; Atención al cliente, los de cartera y la
  satisfacción; Operaciones, las rutas, los servicios y la satisfacción. Debajo va la línea de su
  día: lo vencido de su área, la agenda de Operaciones, y para Comercial las conversaciones que
  esperan a un asesor y los contratos por renovar
  (`frontend/src/features/dashboard/DashboardPage.tsx:336`).
- **Fuera del dashboard**, Comercial ve en su lista cuántos interesados entraron este mes y la
  conversión (`frontend/src/features/comercial/InteresadosLista.tsx:69`). La API da también el
  origen de cada uno (`embudo`, `backend/app/modules/comercial/service.py:129`), pero ninguna
  pantalla lo muestra. Encuestas da el resumen del mes y las calificaciones bajas (6.20).
- **Comprobado el 2026-11-29 contra `db-test`**, con una prueba temporal que no quedó en el
  repositorio: con cuatro interesados del mes, dos de la web (uno afiliado) y dos de WhatsApp, el
  embudo le da a Comercial el total, las etapas, el origen y una conversión del 25 %. A Gerencia
  le responde 403. Ninguna prueba del backend lo afirmaba: solo la de permisos.

| ID | Pide | Tipo | Veredicto | Evidencia y hallazgo |
| --- | --- | --- | --- | --- |
| 8-01 | Generar información para la toma de decisiones | Exige | Cumple | Los diez indicadores con su fórmula a la vista, por período y ciudad, con su serie y su comparación, exportables y por correo (`test_indicadores_del_periodo`, `backend/tests/test_dashboard.py:110`; `test_evolucion_por_la_api`, `:299`; `test_exporta_csv_y_excel`, `:243`; `test_reporte_semanal_por_correo`, `:409`; `test_definiciones_documentadas`, `:223`; panel `DashboardPage.test.tsx:98`, `:121` y `:134`; `ReportesProgramados.test.tsx:29`). Lo que cubren es una parte de lo que pide la sección: las filas siguientes. |
| 8-02 | Comercial: leads | Exige | Parcial | Cuántos interesados entraron, solo en la lista de Comercial y solo del mes en curso (comprobado; panel `ComercialPage.test.tsx:94`). **No está en el dashboard**: Gerencia no lo ve (403), no tiene serie ni otro período, y no se exporta. |
| 8-03 | Comercial: conversión | Exige | Parcial | Los afiliados entre los interesados que entraron en el período, con el mismo alcance que 02: solo Comercial y solo este mes (comprobado; panel `ComercialPage.test.tsx:94`). |
| 8-04 | Comercial: ventas | Exige | Por decidir | Depende de qué es una venta para TIMU. **Si es un contrato nuevo: Cumple**, con las afiliaciones del período (`afiliaciones`, `backend/app/modules/dashboard/service.py:70`; `test_indicadores_del_periodo`), que es la misma cifra de 09. **Si es cada peludo afiliado, el valor vendido o incluye las renovaciones y los cambios a un plan mayor: Falta**, porque no se cuenta. |
| 8-05 | Comercial: fuente del lead | Exige | Parcial | Cada interesado guarda su origen, y la API cuenta los del período por origen con sus afiliados (comprobado). Pero **ninguna pantalla lo muestra**, y Gerencia no lo puede leer. |
| 8-06 | Comercial: plan adquirido | Exige | Falta | Ningún indicador se parte por plan, y el dashboard solo filtra por ciudad. Cuántas familias o peludos compraron cada plan no se ve en ninguna parte. |
| 8-07 | Comercial: seguimientos pendientes | Exige | Parcial | En el Inicio de Comercial, las tareas vencidas de su área, las conversaciones que esperan a un asesor y los contratos por renovar (panel `DashboardPage.test.tsx:387`), y en su lista, los interesados abiertos por etapa (`test_los_recuentos_siguen_el_embudo`, `backend/tests/test_comercial.py:519`). Es su trabajo del día, no un indicador: sin período, sin las tareas que aún no vencen y sin nada para Gerencia. |
| 8-08 | Usuarios: usuarios activos | Exige | Por decidir | Depende de qué es «activo». **Si es una afiliación vigente: Cumple**, con los afiliados vigentes al cierre (`vigentes`, `backend/app/modules/dashboard/service.py:94`; `test_indicadores_del_periodo`). **Si es el estado «Activo» de 6.23, al día: Parcial**: esa cifra cuenta también las afiliaciones en mora y las congeladas, y ninguna dice cuántas están al día. |
| 8-09 | Usuarios: nuevos usuarios | Exige | Cumple | Las afiliaciones del período (`test_indicadores_del_periodo`; `test_filtro_por_ciudad`, `backend/tests/test_dashboard.py:153`). Cuenta contratos, no peludos: un peludo que se suma a un contrato no es una afiliación nueva. |
| 8-10 | Usuarios: cancelaciones | Exige | Cumple | Los retiros: contratos cancelados en el período (`retiros`, `backend/app/modules/dashboard/service.py:77`; `test_indicadores_del_periodo`). El retiro de un solo peludo no cuenta. |
| 8-11 | Usuarios: renovaciones | Exige | Parcial | Lo que está por renovar sí se ve, en el Inicio de Comercial y en la vista «Por renovar» de Cartera (panel `DashboardPage.test.tsx:387`). **Las renovaciones hechas no se cuentan en ninguna parte**: renovar solo mueve la fecha del contrato y no deja un registro que un indicador pueda leer (problema de diseño 6). |
| 8-12 | Usuarios: morosidad | Exige | Cumple | La mora al cierre: contratos con una cuota vencida, su porcentaje y el saldo, histórica para que un mes pasado no cambie al pagarse después (`test_mora_al_cierre`, `backend/tests/test_dashboard.py:159`; `test_la_mora_de_un_cierre_pasado_no_cambia_al_pagar_despues`, `:167`). |
| 8-13 | Servicios: servicios realizados | Exige | Cumple | Los completados del período por tipo (`servicios_por_tipo`, `backend/app/modules/dashboard/service.py:214`; `test_indicadores_del_periodo`; panel `DashboardPage.test.tsx:218`). La orientación virtual no es un servicio y no cuenta (6.17). |
| 8-14 | Servicios: servicios pendientes | Exige | Parcial | La agenda de Operaciones en su Inicio, con lo de hoy sin atender (panel `DashboardPage.test.tsx:282`), y los listados de Servicios por estado. **No es un indicador**: no hay cuántos quedan por hacer, ni por autorizar, ni por tipo, en el dashboard. |
| 8-15 | Servicios: servicios preventivos | Exige | Cumple | Cada preventivo se atiende en su propio servicio de vacunación o desparasitación, que entra en los completados por tipo (`backend/app/modules/preventivos/service.py:565`; misma prueba de 13). Lo vencido y lo que falta autorizar está en la bandeja de Preventivos y en el Inicio (panel `DashboardPage.test.tsx:257`), no en el dashboard. |
| 8-16 | Servicios: servicios reprogramados | Exige | Cumple | No se cuentan. Un servicio pasa por «reprogramado» y vuelve a «agendado», y esa historia solo queda en la auditoría, que ningún indicador lee (problema de diseño 7). **Desde el 2026-12-11 se cuentan en la API** (unidad 6b): los servicios distintos que se reprogramaron al menos una vez en el período, de la historia de estados (`reprogramados`, `backend/app/modules/dashboard/service.py:245`; `test_reprogramados_cuenta_cada_servicio_una_vez`, `backend/tests/test_dashboard.py:122`), para Gerencia y Administración (decidido con el usuario ese día). Y desde el mismo día el panel lo muestra como una cifra más, en el Tablero de Administración y en Gerencia (panel `DashboardPage.test.tsx`, «…con los reprogramados»; las filas llenas, `e2e/inicio.spec.ts`). Antes no se contaban: la historia solo quedaba en la auditoría. |
| 8-17 | Experiencia: satisfacción | Exige | Cumple | El promedio de las encuestas de satisfacción respondidas del período (`satisfaccion`, `backend/app/modules/dashboard/service.py:245`; `test_indicadores_del_periodo`), y en Encuestas, por responsable y por tipo de atención (`test_resumen_por_responsable`, `backend/tests/test_encuestas.py:318`). |
| 8-18 | Experiencia: encuestas respondidas | Exige | Cumple | Enviadas, respondidas y su tasa (misma prueba). Solo las de satisfacción: las respuestas al seguimiento no cuentan. |
| 8-19 | Experiencia: inconformidades | Exige | Parcial | Las calificaciones bajas se ven una a una en Encuestas, y cada una deja su tarea (6.20-14). **No se cuentan**: ni en el dashboard ni en el resumen. Y el filtro de Encuestas corta en 3 (`frontend/src/features/campanas/Encuestas.tsx:37`), aunque el puntaje que alerta se configura. |
| 8-20 | Experiencia: seguimientos pendientes | Exige | Parcial | Las tareas que deja un seguimiento con una novedad o una duda están en Tareas, y las vencidas en el Inicio de Atención. **No se cuentan**: ni los seguimientos por enviar, ni los que nadie respondió, ni las tareas abiertas que dejaron. |
| 8-21 | Indicar qué dashboards están incluidos en la propuesta inicial | Propuesta | Falta | La propuesta no lo indica: solo nombra un «dashboard gerencial» en la fase 4 (`docs/propuesta-timu-puntos-15-19.md:99`). Lo que hay está en [indicadores](../indicadores.md), que la propuesta no cita. |

**Lo que hay que decidir:**
- 02, 03, 05 a 07, 11, 14, 16, 19 y 20: qué indicadores se añaden al dashboard, para que Gerencia
  vea lo comercial, lo pendiente y la experiencia con su período, su serie y su exportación.
  Contar las renovaciones hechas y los reprogramados necesita antes que se registren (problemas
  de diseño 6 y 7).
- 04 y 08: qué es una venta y qué es un usuario activo (preguntas para TIMU).
- 21: decirle a TIMU qué dashboards incluye la plataforma.

## 12. Usuarios y permisos

**Auditado el 2026-11-29.**

**Lo que hay:**
- **Ocho perfiles** (`Rol`, `backend/app/core/enums.py:4`): los seis del equipo que nombra el
  documento, más la familia (el portal) y la clínica aliada. Lo que hace cada uno lo decidió el
  usuario el 2026-11-19 ([perfiles y permisos](../perfiles-y-permisos.md)): **cada perfil hace lo
  suyo y nada más**. El administrador configura y no ve nada operativo; Gerencia mide, con cifras
  agregadas y sin fichas; Comercial capta, afilia y renueva; Atención al cliente lleva a la familia
  afiliada, su cartera y sus remisiones; Operaciones, la agenda, las rutas y la red de aliadas; el
  médico atiende y es el único que lee la historia clínica.
- **Se hace cumplir en tres capas**: cada ruta de la API declara sus perfiles y una prueba compara
  la matriz ruta por ruta; la base da a cada perfil solo las tablas que tocan sus rutas (RLS); y
  el menú, las pestañas y las acciones del panel salen del mismo mapa. Además se filtra por fila:
  el médico solo ve sus servicios y su ruta, y cada perfil solo las tareas de su área.
- **Una persona puede tener varios perfiles** (desde el 2026-12-09, unidad 59; hasta entonces, uno
  solo): tiene la unión de sus permisos, y uno es el principal, que abre su Inicio. La
  administración los da al crearla y los cambia, y sus sesiones se cierran al cambiarlos. El
  Administrador de la plataforma, la familia y la clínica aliada van solos.
- **Los perfiles y sus permisos están en el código**: un perfil nuevo, o un permiso que se mueve
  de uno a otro, es un valor del enum, una migración con sus políticas y su fila en la matriz.

| ID | Pide | Tipo | Veredicto | Evidencia y hallazgo |
| --- | --- | --- | --- | --- |
| 12-01 | Manejar diferentes perfiles | Exige | Cumple | Los ocho, con la matriz de cada ruta (`test_cada_ruta_del_equipo_admite_exactamente_sus_perfiles`, `backend/tests/test_permisos.py:365`; `test_toda_ruta_declara_permisos`, `:38`; `test_la_guarda_recorre_todas_las_rutas_de_la_api`, `:24`). La administración crea y cambia el perfil de cada usuario (`test_la_administracion_da_de_alta_usuarios_sin_duplicar`, `backend/tests/test_auth.py:482`; panel `admin.test.tsx:46` y `:161`). |
| 12-02 | Perfil: administrador | Ejemplo | Cumple | Se muestra como «Administrador de la plataforma», y su módulo como «Configuración», para no confundirse con la Administración de TIMU (unidad 59). Configura: usuarios, planes, reglas, catálogos, plantillas, IA, datos de TIMU y supresión de datos, y no ve nada operativo (`test_el_administrador_no_ve_nada_operativo`, `backend/tests/test_permisos.py:387`; panel `AppLayout.test.tsx:95`). Que no vea las familias ni la cartera lo decidió el usuario: si para TIMU el administrador lo ve todo, es una pregunta para ella. |
| 12-03 | Perfil: gerencia | Ejemplo | Cumple | El tablero, sus exportables y reportes, las encuestas y la liquidación de aliadas como informe (`test_cada_perfil_ve_las_cifras_de_su_funcion`, `backend/tests/test_dashboard.py:326`; panel `DashboardPage.test.tsx:115`). Sin fichas, y sin el embudo comercial (8-02). |
| 12-04 | Perfil: comercial | Ejemplo | Cumple | Interesados, conversaciones, afiliación asistida, renovaciones, campañas y segmentos, y las tareas de su área (matriz de `test_permisos.py`; `test_solo_comercial_o_admin_crean_campanas`, `backend/tests/test_campanas.py:179`; panel `DashboardPage.test.tsx:387`). |
| 12-05 | Perfil: atención al cliente | Ejemplo | Cumple | Atención al Afiliado, como la llama TIMU: la ficha de la familia sin la historia clínica (con sus documentos, contactos y portal), el contrato y el estado de cuenta en lectura, las solicitudes y autorizaciones, las remisiones y las encuestas con novedad (`test_cada_ruta_del_equipo_admite_exactamente_sus_perfiles`; panel `aliadas-en-portada.test.tsx:136`). Desde la unidad 59 (2026-12-08) ya no cobra: la cartera es de Administración (`test_administracion_cobra_cancela_y_da_de_baja_y_atencion_ya_no`, `backend/tests/test_cartera.py:1124`). |
| 12-06 | Perfil: operaciones | Ejemplo | Cumple | Lo lleva **Administración** (`administracion`), que es como TIMU llama a quien organiza las rutas y ofrece los preventivos ([respuesta 51](respuestas-de-timu.md#respuestas-47-a-51-recibidas-el-2026-12-02); documento 03, I.1.5 y I.1.6); hasta el 2026-12-08 el perfil se llamaba Operaciones (unidad 59). Agenda, franjas, rutas, la bandeja de preventivos para agendar y la red de aliadas con su liquidación, y desde el 2026-12-08 la cartera, el cobro y los estados de los afiliados (matriz de `test_permisos.py`; panel `DashboardPage.test.tsx:341`). |
| 12-07 | Perfil: personal médico | Ejemplo | Cumple | Dos perfiles, como en la ruta de TIMU ([respuesta 50](respuestas-de-timu.md#respuestas-47-a-51-recibidas-el-2026-12-02)). **El médico**: su ruta y sus servicios, la historia clínica, la atención virtual y la aplicación de preventivos, filtrado por fila a lo suyo (matriz de `test_permisos.py`; panel `AppLayout.test.tsx:65`; `DashboardPage.test.tsx:676`). **El auxiliar veterinario** (unidad 59, 2026-12-08): recorre su ruta, atiende sus vacunas y desparasitaciones y registra en el carné lo que aplica, sin historia clínica ni consultas; al planear, una consulta solo va a la ruta de un médico (`test_el_auxiliar_sale_con_los_preventivos_y_la_consulta_espera_a_un_medico`, `backend/tests/test_rutas.py:710`; `test_una_consulta_no_se_agrega_a_la_ruta_de_un_auxiliar`, `:734`; `test_el_auxiliar_atiende_su_vacunacion_y_no_una_consulta`, `backend/tests/test_servicios.py:315`; `test_el_auxiliar_aplica_y_el_carne_dice_que_lo_hizo_el`, `backend/tests/test_preventivos.py:197`; panel `AppLayout.test.tsx:73`, `DashboardPage.test.tsx:637` y `RutasPage.test.tsx:593`). La toma de muestras no tiene dónde registrarse, ni para el médico: queda en [lo que falta](../pendiente-en-el-codigo.md), fuera del perfil. Parcial del 2026-12-03 al 2026-12-08. |
| 12-08 | Perfil: otros que puedan incorporarse posteriormente | Ejemplo | Cumple | Se leyó como 7-11: que se puedan añadir, no que TIMU los cree. La clínica aliada entró así, después de los seis (`backend/app/core/enums.py:19`), con su fila en la matriz y sus políticas, y las guardas fallan si un perfil nuevo deja una ruta o una tabla sin declarar (`test_toda_ruta_declara_permisos`; `test_toda_tabla_tiene_rls_y_las_politicas_de_la_matriz`, `backend/tests/test_persistencia.py:838`). **TIMU no puede crear un perfil ni ajustar los permisos de uno**: es trabajo de desarrollo, con una migración. |
| 12-09 | Cada perfil con permisos diferenciados de acuerdo con sus funciones | Exige | Cumple | Cerrado en la API, en la base y en el panel (12-01; `test_perfil_no_autorizado_recibe_403`, `backend/tests/test_permisos.py:427`; `test_toda_tabla_tiene_rls_y_las_politicas_de_la_matriz`, `backend/tests/test_persistencia.py:838`; panel `AppLayout.test.tsx:65` y `:73`), y por fila en el médico y en las tareas. **Las funciones ya son las de TIMU en Administración** (unidad 59, 2026-12-08; [respuestas 50 y 51](respuestas-de-timu.md#respuestas-47-a-51-recibidas-el-2026-12-02) y documento 03, I.1.4 a I.1.11): Operaciones pasó a ser Administración, que lleva la cartera, el cobro (también por WhatsApp), el cambio de plan, los estados y las bajas de familias y peludos, y las tareas de cartera; Atención al Afiliado ya no cobra (`test_administracion_cobra_cancela_y_da_de_baja_y_atencion_ya_no`, `backend/tests/test_cartera.py:1124`; `test_el_estado_de_afiliacion_lo_cambia_administracion_y_no_atencion`; panel `FamiliaDetallePage.test.tsx:106`, `DashboardPage.test.tsx:341` y `CampanasPage.secciones.test.tsx:696`). **Y está el auxiliar veterinario** (12-07). **Una persona con varios perfiles** (unidad 59, 2026-12-09; tres comparten Administración y llevan además otra función cada una, respuesta 51) tiene la unión de los suyos: en la base, con `app_roles()` (`test_comercial_y_administracion_escriben_lo_de_los_dos_por_sql`, `backend/tests/test_persistencia.py:998`; `test_administracion_con_otro_perfil_lee_lo_del_otro_por_sql`, `:1016`), que exige el principal entre ellos y que el Administrador de la plataforma, la familia y la aliada vayan solos (`:1042` y `:1208`); en la API (`test_una_persona_con_dos_perfiles_usa_las_rutas_de_los_dos_y_no_otras`, `backend/tests/test_auth.py:640`; `test_cambiar_los_perfiles_cierra_las_sesiones_y_da_los_nuevos`, `:680`); en lo que se filtra por fila: lo suyo de quien sale a campo, las áreas de tareas, las cifras y el reparto comercial (`test_quien_sale_a_campo_y_lleva_administracion_ve_la_agenda_y_atiende_lo_suyo`, `backend/tests/test_servicios.py:620`; `test_quien_lleva_comercial_y_administracion_trabaja_las_tareas_de_las_dos_areas`, `:677`; `test_el_medico_que_lleva_administracion_ve_todas_las_rutas_y_recorre_la_suya`, `backend/tests/test_rutas.py:781`; `test_quien_lleva_comercial_y_administracion_ve_las_cifras_de_las_dos`, `backend/tests/test_dashboard.py:352`; `backend/tests/test_persistencia.py:1182`), con una guarda que impide volver a autorizar por el principal (`test_los_permisos_miran_todos_los_perfiles_y_no_solo_el_principal`, `backend/tests/test_arquitectura.py:209`); y en el panel, que los asigna en Usuarios y muestra lo de todos (`admin.test.tsx:76` y `:261`; `AppLayout.test.tsx:82`; `permisos.test.ts:8`). Parcial del 2026-12-03 al 2026-12-09. |

**Lo que hay que decidir:**
- 02 a 07 y 09: que TIMU revise qué hace cada perfil, si el administrador debe verlo todo y si
  alguien de su equipo tiene dos funciones (preguntas para TIMU). Lo que salga se mueve en el
  código y en la matriz.

## 13. Experiencia de usuario

**Auditado el 2026-11-29.** «Intuitiva», «fácil de aprender», «para personal no técnico» y «que
reduzca pasos» no tienen una prueba directa. Para cada una se fija un criterio que se pueda
comprobar, escrito en su fila antes del veredicto. Lo que la propuesta debía indicar (06 a 11) se
audita contra lo que dijo, en sus secciones A y C y en la tabla B.

**Lo que hay:**
- **El panel, el portal y el espacio de la clínica aliada son una aplicación web** en React,
  compilada y servida por Caddy (`frontend/Dockerfile.despliegue`), que se adapta al ancho. Una
  guarda la mide en cada ruta a 375, 768, 900 y 1280 px, con cada pestaña y cada ficha que abre:
  falla si algo desborda en horizontal, si hay un fallo de WCAG 2.2 A o AA o si un encabezado salta
  un nivel (`frontend/e2e-stack/responsive.spec.ts:39`). El médico tiene su barra inferior en el
  celular.
- **El sistema visual es uno solo** ([`DESIGN.md`](../../DESIGN.md)): los mismos componentes y
  palabras en todas las pantallas, una sola acción verde por vista, la ayuda bajo los campos que la
  necesitan, y cada pantalla con su carga, su error y su vacío dichos en palabras.
- **No hay PWA** (ni manifiesto ni service worker) **ni aplicación móvil**, y no hay un manual ni
  una guía de uso para el equipo.
- **Dos pantallas de la administración piden escribir JSON**: el guion del bot comercial
  (`frontend/src/features/comercial/GuionBot.tsx:40`) y lo esperado de cada caso de evaluación de la
  IA (`frontend/src/features/admin/InteligenciaArtificial.tsx:442`).

| ID | Pide | Tipo | Veredicto | Evidencia y hallazgo |
| --- | --- | --- | --- | --- |
| 13-01 | Procurar una interfaz: intuitiva | Exige | Parcial | **Criterio**: cada pantalla dice en palabras qué muestra y qué hacer, con una sola acción principal, y una prueba con el equipo de TIMU confirma que encuentran lo que buscan. **Lo primero se cumple y lo vigilan pruebas**: los nombres accesibles son el texto visible (WCAG, `frontend/e2e-stack/responsive.spec.ts:286`), y una sola acción verde por pestaña en la ficha de familia (`frontend/e2e-stack/recorridos.spec.ts:80`) y en el Inicio (panel `DashboardPage.test.tsx:230`). **Lo segundo no se hizo**: nadie de TIMU ha usado la plataforma con una tarea por delante. La revisión de staging que viene puede serlo. |
| 13-02 | … fácil de aprender | Exige | Parcial | **Criterio**: los mismos componentes y palabras en todas las pantallas, ayuda donde un campo la necesita, y un material para aprender. Lo primero lo da el sistema visual ([`DESIGN.md`](../../DESIGN.md)) y lo segundo, la ayuda de los campos (en 14 pantallas, como «El que trae la familia» al validar una remisión). **No hay ningún material para aprender**: ni un manual, ni una guía, ni ayuda dentro de la plataforma. La capacitación que prometió la propuesta (su sección E) se audita en el anexo. |
| 13-03 | … adaptable a dispositivos móviles | Exige | Cumple | Cada ruta, cada pestaña y cada ficha a 375, 768, 900 y 1280 px, sin desbordar ni fallar WCAG 2.2 AA, en el CI del stack (`frontend/e2e-stack/responsive.spec.ts:39`); las públicas, con la API interceptada (`frontend/e2e/publicas.spec.ts`). Las tablas se apilan en el celular, y el médico tiene su barra inferior (panel `AppLayout.test.tsx:155`). |
| 13-04 | … adecuada para personal no técnico | Exige | Parcial | **Criterio**: ninguna tarea del equipo pide escribir código, JSON ni identificadores. Las reglas se escriben por campos y se leen en palabras (7), y los códigos internos no se muestran. **Pero el guion del bot comercial solo se edita como JSON** (`frontend/src/features/comercial/GuionBot.tsx:40`; panel `ComercialPage.test.tsx:420`), igual que lo esperado de un caso de la IA (`frontend/src/features/admin/InteligenciaArtificial.tsx:442`): un error de una coma lo deja sin publicar. Son de la administración, que en TIMU no tiene por qué ser técnica. |
| 13-05 | … que reduzca pasos innecesarios | Exige | Parcial | **Criterio**: lo que la plataforma ya sabe no se vuelve a pedir, y lo que se hace en lote se hace en lote. **Se cumple en buena parte**: el registro en línea crea la familia, el contrato y el acceso sin redigitar (6.12), los preventivos se autorizan varios a la vez, el selector de familia es el mismo en todos los formularios y la remisión elige sola su convenio. **Pero hay pasos de más ya auditados**: lo que el bot capturó no pasa al registro (6.1-27, problema de diseño 3), quien emite una remisión tiene que abrir la ficha aparte para ver el plan y el cupo (6.22-02), y lo que el equipo le escribe a la familia lo escribe fuera de la plataforma (problema de diseño 8). |
| 13-06 | Indicar si la solución es: web | Propuesta | Cumple | La propuesta dice React para el panel y el portal (`docs/propuesta-timu-puntos-15-19.md:81`), sin la palabra «web», y es una aplicación web (`frontend/Dockerfile.despliegue`). |
| 13-07 | … responsive | Propuesta | Falta | La propuesta no lo dice. La plataforma sí lo es (13-03): basta con decirlo. |
| 13-08 | … PWA | Propuesta | Cumple | La tabla B dice «Cumple parcialmente: el empaquetado PWA es una fase posterior» (`docs/propuesta-timu-puntos-15-19.md:73`), y es verdad: no hay manifiesto ni service worker. |
| 13-09 | … aplicación móvil | Propuesta | Falta | La propuesta no lo dice. No hay aplicación móvil: el equipo y las familias entran desde el navegador del celular. |
| 13-10 | … SaaS | Propuesta | Cumple | La propuesta dice que no lo es: «una plataforma a la medida, propiedad exclusiva de TIMU [...], no una configuración de un CRM genérico de terceros», con el código y la base bajo su control (`docs/propuesta-timu-puntos-15-19.md:33` y `:88`). Lo demás de la sección C (dónde corre, el respaldo) se audita en el anexo. |
| 13-11 | … desarrollo a medida | Propuesta | Cumple | «Proponemos el desarrollo de una plataforma a la medida» (`docs/propuesta-timu-puntos-15-19.md:33`), y es lo que hay. |

**Lo que hay que decidir:**
- 01 a 05: si los criterios sirven. Con ellos, lo que falta es una prueba con el equipo de TIMU
  (la revisión de staging puede serlo), un material para aprender, editar el guion del bot por
  campos y no como JSON, y lo ya anotado en los problemas de diseño 3 y 8.
- 07 y 09: decirle a TIMU que es responsive y que no hay aplicación móvil.
