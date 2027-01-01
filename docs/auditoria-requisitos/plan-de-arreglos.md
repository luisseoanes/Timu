# Plan de arreglos de la auditoría

Las decisiones del 2026-11-30 (en cada [problema de diseño](problemas-de-diseno.md)) convertidas en unidades que
caben en una sesión. El detalle de cada una está en su fila de
[lo que falta en el código](../pendiente-en-el-codigo.md). Las sesiones son una estimación, no un
compromiso, y ninguna se ha probado construyendo.

**Cómo se hace una unidad**: la reproducción de la auditoría es la prueba que falla antes del arreglo;
la prueba lleva el ID de su obligación (guarda del punto 5 del método); la fila cambia de veredicto en
el mismo commit. Lo provisional se deja en un dato o un solo sitio, para que una respuesta de TIMU lo
cambie sin rehacerlo.

**Hechas**: 1 y 2 (2026-11-30), 4 y 61 (2026-12-02), 17 (2026-12-03), 63, 66 y 64 (2026-12-05), y 70 (2026-12-06). Las demás, en el orden.

**Los documentos 03 y 04 de TIMU** (2026-11-30) tocan parte del plan; qué, y por qué, en [lo que
respondió TIMU](respuestas-de-timu.md). Aceptado por el usuario y aplicado el 2026-12-01: parar la 17,
la 18 y la parte de cartera de la 22 hasta que TIMU confirme la mora; adelantar la 4; usar ya los datos
de 9, 29 y 31; y la unidad 59, los perfiles, antes de 10, 11, 22, 23 y 35. **Las respuestas 47 a 51 y la de
360dialog** (2026-12-02) reanudan la 17, la 18, la 22 y la 59, cambian el contenido de la 17 y la 59 y
añaden la 63, la 64 y la 65. **Las respuestas del 2026-12-04** (41 a 46, 52 a 58 y las dos dudas de la 48)
confirman la 64 y la parten, añaden la 63f, la 66, la 67, la 68 y la 69, y cambian el contenido de la 10,
la 11, la 18, la 45, la 55 a la 57 y la 60; el orden de abajo es el aprobado por el usuario ese día. **Las
respuestas 59 a 65** (2026-12-04, aprobado el 2026-12-05) añaden la 63f-4, la 70 y la 71, amplían la 60 y
quitan de la 64a los recordatorios. **La respuesta 67** (2026-12-10, aprobado ese día) añade la 72, y **la 68** (el mismo día) la parte en 72a y 72b. Lo que
TIMU pide y no está en el documento de requerimientos se hace sin costo y entra aquí cuando se acuerde
qué incluye ([alcance adicional](../alcance-adicional.md)).

## Unidades

| N.º | Unidad | Obligaciones | Depende de |
| ---: | --- | --- | --- |
| 1 | La guarda: marca de obligación, recuento, huérfanas e ID citados | Método, punto 5 | — |
| 2 | Retirar `POST /formularios/familia` y corregir los textos falsos de la interfaz | 6.1-27, 6.5-13, 6.10-05, 6.22-11 | 1 |
| 3 | La respuesta del asesor en la ficha | 6.19-08, I-04 | 1 |
| 4 | Cancelar y dar de baja se propagan, con `contrato.estado_cambiado` | 6.23-06, 6.23-07 | 1 |
| 5 | Retirar un peludo corta lo suyo; la bandeja de preventivos sin cancelados (**hecha el 2026-12-10**) | 6.22-06, 6.8-01 | 4 |
| 6 | El grafo del servicio, una migración: `autorizado`, `confirmado`, `no_autorizado`, `solicitado` que dura y la tabla de estados (**6a, el grafo, hecha el 2026-12-10**; **6b, la tabla de estados y el indicador de reprogramados, hecha el 2026-12-11**) | 6.6-09, 6.10-01, 6.10-03, 6.10-09, 8-16 | 1 |
| 7 | Las dos autorizaciones por tipo y la fecha que no ocupa cupo (**7a, la API y la migración, 7b, el panel, y 7c, el portal, hechas el 2026-12-12**) | 6.5-02, 6.5-11, 6.6-09 | 6 |
| 8 | La solicitud en el panel y el portal, en cinco partes (decidido con el usuario el 2026-12-14 y el 2026-12-15), **en este orden**, 8a, la API y la migración (**hecha el 2026-12-14**), 8b, el panel (**hecha el 2026-12-15**, ship del revisor de diseño), **8b-2**, la pista del motivo y el aviso a la familia al cancelar (**hecha el 2026-12-15**), **8c**, el portal (**hecha el 2026-12-15**), **8d**, que la familia cancele su solicitud desde el portal (8d-1, **hecha el 2026-12-15**) y el barrido de promesas (8d-2, el inventario, **hecho el 2026-12-15**, en [inventario de promesas](../inventario-de-promesas.md), con su guarda). **8d-3**, la tanda 1 del inventario (el envío que dice la verdad) y lo falso que leen las familias, va justo después y antes de la 9 (**hecha el 2026-12-18**, en cuatro partes). Lo demás del inventario va en la unidad que toca cada pantalla, y cada una lo lleva anotado. La 8d va después de la 8c porque el botón de cancelar vive en la tarjeta «Recibida» que trae la 8c, y así el barrido cubre también los textos de la 8c. Qué hay que hacer en cada una, en [lo que falta en el código](../pendiente-en-el-codigo.md) (fila 6.5-03 y 6.10-01 y las de 8b-2 y 8d) | 6.5-03, 6.10-01, 6.10-08, 6.10-11 | 6 |
| 9 | La confirmación, y los estados con las palabras del documento, en cuatro partes (decidido con el usuario el 2026-12-19, en el [problema 2](problemas-de-diseno.md)), **9a**, lo confirmado cuenta como lo programado en el cupo, las bajas, las rutas, el portal y el Inicio, **9b**, confirmar desde el portal y desde el panel, **9c**, los avisos con sus botones y la tarea del día anterior, y **9d**, las palabras de los estados y las promesas (**hechas las cuatro el 2026-12-19**). Llevó también, del [inventario de promesas](../inventario-de-promesas.md), IP-17, IP-18, IP-27, IP-32, IP-34, IB-24, IB-31. | 6.10-05, 6.5-13, 6.10-01, 6.10-04, 6.10-06 | 6 |
| 10 | El registro de gestiones: modelo, API y evento; lo autorizado sin hacer, con los cuatro estados de TIMU (No contactado, En espera de usuario, Gestionado y Pendiente; respuesta 57) | 6.2-20, 6.10-02, 6.10-10, 6.10-11 | 1, 59 |
| 11 | Las gestiones en la ficha, cartera, servicio y preventivos, con los estados de lo autorizado | 6.8-12, 6.8-13, 6.2-20 | 10 |
| 12 | «Ahora no» en un preventivo | 6.8-14 | 1 |
| 13 | Una sola respuesta de cobertura, con el cupo y la carencia, en cuatro partes (decididas el 2026-12-25, en el [problema 12](problemas-de-diseno.md)). **1**, la función y el cupo en su fecha (**hecha el 2026-12-25**). **2**, el portal y el panel con la fecha (**hecha el 2026-12-25**). **3**, la carencia, el plan sin beneficios, «Qué gasta» y sacar `beneficios_plan.tipo_servicio_codigo` del modelo (**hecha el 2026-12-25**; los preventivos y la orientación en carencia pasan a la 14, y quien retoma el plan, a la 60). **4**, el contrato, con sus topes, cómo se cuentan los cupos, dónde se atiende y lo que se cobra al cambiarlo (**hecha el 2027-01-01**). Cómo queda todo, en [cobertura](../cobertura.md) | 6.5-06, 6.5-07, 6.22-08 | 1 |
| 14 | El plan en preventivos y en la orientación. **Recibe de la 13** (decidido con el usuario el 2026-12-25) que la carencia llegue también a los dos. Mientras un preventivo está en carencia, el calendario, la bandeja y el recordatorio no invitan a agendarlo y dicen desde qué día lo cubre el plan, y la orientación mira la carencia de su beneficio, sin rechazar nunca una urgencia. **No se carga ningún valor de carencia antes de cerrarla** | 6.8-01, 6.17-01 | 13 |
| 15 | La aliada: el porcentaje del plan y la solicitud con su negación | 6.22-01, 6.22-02, 6.22-10 | 6, 13 |
| 16 | La remisión que se lee, y el código a la familia | 6.22-11 | 15 |
| 17 | La mora de TIMU: en mora del día 1 al 5 con acceso a todo, congelada el día 6 sin dejar de emitir, cancelada sola el día 30, las reglas sembradas, los avisos y la demostración | 6.23-02, 6.23-04, 6.2-05, 6.2-06, 6.2-14 | 4 |
| 18 | Suspender lo agendado al congelar (de entrada, todo: respuesta del 2026-12-04), y la visita que cae en la espera. Lleva también el aviso a la familia cuando solo cambia quien va a su casa (decidido con el usuario el 2026-12-19, [problema 2](problemas-de-diseno.md)) y, del [inventario de promesas](../inventario-de-promesas.md), IB-13, IB-16, IB-51. | 6.23-08, 6.2-05, 6.5-13 | 6, 17, 64 |
| 19 | La lista de precios con vigencia, **y los beneficios con ella** (decidido con el usuario el 2027-01-01). Cada contrato conserva hasta renovar lo que su plan daba al firmarlo, porque hoy editar un plan cambia enseguida lo que cubre a quien ya firmó, y el contrato dice «durante la vigencia». Qué cambia al renovar es la respuesta 6 | 6.4-04 | 1 |
| 20 | La renovación con su regla y su registro. Lleva también, del [inventario de promesas](../inventario-de-promesas.md), IF-13, IB-33. | 6.4-03, 6.4-04, 6.4-06, 8-11 | 19 |
| 21 | Quien no renueva y el retiro por regla | 6.4, 6.3-04 | 19 |
| 22 | El motor, tanda (a), y las alertas en el panel. Lleva también, del [inventario de promesas](../inventario-de-promesas.md), IG-1. | 7-02, 7-07, 6.2-09 | 4, 59 |
| 23 | Las seis tareas como reglas | 6.2-10, 6.3-06, 6.6-04, 6.17-06 | 22, 59 |
| 24 | El recordatorio antes de vencer y la vista «Por vencer». Lleva también, del [inventario de promesas](../inventario-de-promesas.md), IB-15. | 6.2-02, 6.2-07 | 22 |
| 25 | Los tipos de servicio en Administración, **y con ellos la toma de muestras** (respuesta 50, que no tenía unidad), que hacen en la ruta el auxiliar y el médico. Lleva también, del [inventario de promesas](../inventario-de-promesas.md), IP-6. | 6.5-15, 6.7-12 | 7 |
| 26 | Los valores fijos en Administración. Lleva también, del [inventario de promesas](../inventario-de-promesas.md), IP-12. | 6.3-09, 6.4-02, 6.7-06 | 19 |
| 27 | El motor, tanda (b): momentos y datos | 7-01 a 7-06, 7-09, 7-10 | 22 |
| 28 | El motor, tanda (b): el diario por fechas, su tope y su vista previa | 7-01 | 27 |
| 29 | El pendiente con tipo, cobertura y programación | 6.6-01, 6.6-02, 6.6-03, 6.6-07 | 13, 25 |
| 30 | Lo aplicado fuera | 6.8-06, 6.15-06 | 1 |
| 31 | Lo preventivo en la afiliación | 6.12-06, 6.13-01 a 6.13-07 | 30 |
| 32 | El formulario de autorización | 6.9-01 | 12 |
| 33 | La revisión del equipo | 6.9-02 | 32 |
| 34 | Del interesado a la familia. Lleva también, del [inventario de promesas](../inventario-de-promesas.md), IP-1, IP-2, IP-16, IF-26, IF-36, IB-43. | 6.1-27, 13-05 | 2 |
| 35 | La bandeja de conversaciones con colas. Lleva también, del [inventario de promesas](../inventario-de-promesas.md), IP-21, IP-22, IP-23, IF-43, IB-2, IB-20, IB-23, IB-28, IB-32. | 6.19 | 3, 59 |
| 36 | La puerta del afiliado | 6.11-02 | 35 |
| 37 | La orientación por WhatsApp y su seguimiento. Lleva también, del [inventario de promesas](../inventario-de-promesas.md), IP-4, IP-19, IP-20, IF-2, IF-3. | 6.17-01, 6.17-02, 6.17-06, 6.20-02 | 13, 36 |
| 38 | «Escribir» desde donde se trabaja | 6.3-08, 6.6-05, 6.8-12 | 10, 35 |
| 39 | Los episodios y la nota de la familia. Lleva también, del [inventario de promesas](../inventario-de-promesas.md), IP-5, IF-30. | 6.14-07, 6.14-09, 6.14-04 | 1 |
| 40 | Los procedimientos | 6.14-08 | 39 |
| 41 | Las órdenes con su PDF. Lleva también, del [inventario de promesas](../inventario-de-promesas.md), IP-3. | 6.14-11 | 29, 40 |
| 42 | El kardex | 6.14-12 | 39 |
| 43 | La línea de tiempo: contrato y servicio | 6.3-07, 6.4-07, 6.5-14, 6.2-20 | 10, 20 |
| 44 | La línea de tiempo: pendiente y remisión; el visor de auditoría | 6.6-08, 6.22-11, 4-05, 11-07 | 43 |
| 45 | El dashboard comercial y por plan; el origen del interesado con Instagram, Facebook y la web (respuesta 46) | 8-02, 8-03, 8-05, 8-06, 8-07 | 20 |
| 46 | El dashboard de servicios y experiencia | 8-14, 8-19, 8-20 | 6 |
| 47 | Los segmentos y los interesados. Lleva también, del [inventario de promesas](../inventario-de-promesas.md), IP-8, IP-9, IP-15, IP-24, IP-25. | 6.16-08, 6.16-13 a 6.16-15, 6.18-04 | 27 |
| 48 | Las encuestas: profesional, preguntas y exportación. Lleva también, del [inventario de promesas](../inventario-de-promesas.md), IP-26. | 6.20-08, 6.20-10, 6.20-12, 6.20-13, 6.20-15 | 1 |
| 49 | El seguimiento por tipo en el panel y la ficha | 6.21-01, 6.1-13, 6.1-14, 6.1-26 | 1 |
| 50 | Exportar los listados | 11-13, 11-14 | 1 |
| 51 | El guion del bot y la IA sin JSON. Lleva también, del [inventario de promesas](../inventario-de-promesas.md), IB-3, IB-4, IB-10, IB-11, IB-12. | 13-04 | 1 |
| 52 | Los días bloqueados y el pago manual de un registro | 6.5, 6.12 | 1 |
| 53 | La Routes API y los topes de Maps en Administración | I-20 a I-22, P-01 a P-03 | 26 |
| 54 | El mapa de las rutas | 6.7-10, I-26 | 53 |
| 55 | El respaldo de la base y de los archivos, para perder como máximo un día (respuesta 45). Decidido con el usuario el 2026-12-06: listo en código, desacoplado del proveedor (cualquier almacenamiento S3: Railway o Google Cloud); la base y los archivos una vez al día, con 30 días de retención y su restauración en el CI; y la constancia del último respaldo correcto en `/health` y el Inicio del administrador, para que la 56 solo vigile `/health`. **Aplazada el mismo día hasta tener acceso a Google Cloud** (ver el orden) | 11-04, 11-05, 11-17 | El acceso a Google Cloud; antes del primer dato real |
| 56 | Las alertas de caída y Sentry en staging, para volver en 2 a 3 horas (respuesta 45) | 4-03 | — |
| 57 | Producción preparada en Google Cloud (respuesta 42): lista de seguridad, reversa y traspaso | 11-08, 11-12 | — |
| 58 | «Estado de la plataforma» para TIMU y su guarda | 3-08, 3-10, 4-10, 8-21, 11-01 a 11-03, 13-07, 13-09 | 1 |
| 59 | Los perfiles con la organización real de TIMU: Administración con la cartera, Atención al Afiliado, el auxiliar veterinario y varios perfiles por persona. **Partida** (2026-12-08): 59a, Operaciones pasa a ser Administración y lleva la cartera (hecha); 59b, el auxiliar veterinario (hecha; 12-07 cumple); 59c, una persona con varios perfiles, con el Inicio por pestañas, el tablero de Administración y la franja de cifras (hecha el 2026-12-09; 12-09 cumple) | 12-07, 12-09 | 1 |
| 60 | «Retirado» y «Fallecido» (de la mascota o del titular), con motivos cerrados; si fallece el titular, el plan se cancela y un familiar lo retoma dentro de 30 días con un contrato nuevo que conserva el tiempo de afiliación, la carencia y el precio, a paz y salvo (respuestas 62 y 66). **Recibe de la 13** (decidido con el usuario el 2026-12-25) copiar el `afiliado_desde` de cada peludo del contrato cancelado al nuevo, que hoy nace con la fecha del nuevo, como corresponde a quien vuelve en cualquier otro caso (documento 03, I.1.10). **No se carga ningún valor de carencia antes de cerrarla**, porque quien retoma el plan entraría en carencia | 6.23-05, 8-10 | 4, 66 |
| 61 | Cobrar lo que se debe de un contrato cancelado | 6.2-12 | 4 |
| 62 | La bienvenida con lo que dice TIMU. Lleva también, del [inventario de promesas](../inventario-de-promesas.md), IB-21. | I-01 | El texto, con TIMU |
| 63 | El conector de 360dialog (hechas 63a a 63d el 2026-12-03; hechas el 2026-12-05 la 63e, los archivos (63e-1, la descarga y el guardado, y 63e-2, verlos en el panel), y la 63f, los dos números de TIMU con su clave y su cola cada uno, respuesta 54: hechas el 2026-12-04 la 63f-1, el backend, y la 63f-2, el saldo y la conexión por número; hechas el 2026-12-05 la 63f-3, el teléfono de urgencias, y la 63f-4, el bot en el único número conectado, por la respuesta 61): envío, webhook con cabecera secreta, plantillas por su API, copias de la app y el bot que calla, historial, archivos y saldo agotado | I-08, I-10, I-11, I-12, 6.17, 6.19 | 1 |
| 64 | Sin cobertura (confirmado por TIMU el 2026-12-04): 64a, congelada sin orientación ni remisiones, y los textos que dicen lo contrario (los recordatorios le siguen llegando: respuesta 60); 64b, la espera de 24 horas hábiles para reactivar, con la fecha desde la que vuelve la cobertura y el calendario de días hábiles | 6.2-06, 6.2-13, 6.23-08 | 17 |
| 65 | El tope mensual de las campañas (US$ 15, que cambia Administración) | 6.18, 6.19 | 63 |
| 66 | Comercial aprueba cada afiliación antes de activarla (respuesta 52; **hecha el 2026-12-05**): qué queda entre el pago y la aprobación, desde cuándo hay cobertura, qué ve la familia y el rechazo con su devolución | 6.12-01 | 1 |
| 67 | El calendario (respuesta 46, A y C): cada persona del equipo se suscribe a su agenda, y la familia recibe la invitación con la confirmación de su cita | 9-04, M-01 | 9 |
| 68 | Los formularios de anuncios de Facebook e Instagram, que entran al embudo con su origen (respuesta 46, C) | 9-08, 8-05 | 45; la app de Meta y el acceso a la página de TIMU |
| 69 | La conexión estándar para otras herramientas: claves para terceros y avisos salientes (respuesta 46, A) | 9-09, 9-10 | 1 |
| 70 | La atención según el municipio (respuesta 63; **hecha el 2026-12-06**): un modo por municipio que edita Administración (a domicilio, solo programada en la zona céntrica, o sin domicilio); Girardota y Barbosa sin domicilio y Copacabana con aviso a quien agenda, y el registro y el portal lo dicen de frente | 6.5-06 | 1 |
| 71 | Los sectores de ruta (respuesta 65): un catálogo que edita Administración (al empezar norte, sur, oriente y occidente), el sector en la dirección de la familia, y la ruta que se planea y se filtra por sector. **El sector no es de una ciudad** (corregido el 2027-01-01). TIMU habla de «varias comunas», y con los municipios de la respuesta 53 el sur junta Medellín con Envigado, Sabaneta o Itagüí. Hoy una ruta solo admite servicios de su misma ciudad y el cupo de las visitas en casa es de cada municipio, así que la unidad cambia las dos cosas. Se abre diciéndole a TIMU cómo queda, sin preguntarle otra vez qué es un sector. Lleva también, del [inventario de promesas](../inventario-de-promesas.md), IP-7. | 6.7-03 | 1 |
| 72 | La consulta según las respuestas 67 y 68, en dos: **72a** (**hecha el 2026-12-10**), el aviso de sin domicilio de Girardota y Barbosa dice también que pueden agendar la consulta en la clínica de Laureles; **72b**, un solo cupo de consultas médicas por plan que gasta cada consulta por cualquier canal (cada tipo de servicio dice qué beneficio gasta, con una «Consulta en clínica aliada», y una migración funde los dos beneficios de consulta), la remisión de una consulta gasta la consulta médica, y a la familia de Bogotá se le propone pedirla a Atención, en cuatro partes (decididas el 2026-12-20, en el [problema 12](problemas-de-diseno.md)): **1**, el cupo único y su migración (**hecha el 2026-12-20**), **2**, qué gasta cada tipo en Configuración (**hecha el 2026-12-20**), **3**, la remisión de una consulta (**hecha el 2026-12-20**), y **4**, Bogotá, el panel y el portal (**hecha el 2026-12-21**) | 6.5-10, 6.5-06, 6.22-08 | 1; la 72b, justo antes de la 13 |
| 73 | Anonimizar también el nombre de la mascota en los textos libres (Ley 1581, decidido con el usuario el 2026-12-19, [problema 15](problemas-de-diseno.md)). Lleva, del [inventario de promesas](../inventario-de-promesas.md), IP-74. | 4-02 | 1, y antes del primer dato real |
| 74 | La migración de la información de TIMU (respuestas 41 y 56), con el mapeo campo a campo, dos corridas de prueba con los conteos cuadrados y el plan de reversa. No tenía unidad | Sección 10 | Las exportaciones de TIMU; 30, 55 y 57 |
| 75 | La política de tratamiento de datos alojada en la plataforma (opción A del 2026-12-14). No tenía unidad | Sección 11 | 1, y antes del cambio de dominio |
| 76 | El documento de cada cambio de la afiliación, cuando entra o sale un peludo o uno cambia de plan (decidido con el usuario el 2027-01-01). Hoy el contrato dice que no se actualiza y que lo vigente está en el portal. Lleva también que la familia acepte las condiciones del plan al agregar un peludo desde el portal, que hoy no se le piden | 6.3-07, 6.12-01 | El contrato real de TIMU, que dice si es un anexo, un contrato nuevo o una constancia |

**El orden** (aprobado por el usuario el 2026-12-03). Hechas la 4 y la 61, que la cancelación
automática de TIMU necesitaba, y la 17, la mora que TIMU confirmó (2026-12-03, en tres partes: congelada
sigue emitiendo; las reglas y la cancelación automática; los días de gracia con acceso). **Hecha la 63**,
el conector de 360dialog, antes de que TIMU conecte su número (360dialog cobra desde la activación): 63a a
63d el 2026-12-03 (el envío y el webhook, las plantillas, las copias de la app y el saldo), y la 63f (los
dos números, el saldo por número, el teléfono de urgencias y el bot en el único número conectado) y la 63e
(los archivos) del 2026-12-04 al 2026-12-05. Falta probar los archivos con la cuenta de TIMU, al conectar.
**Hecha la 66** (2026-12-05): la afiliación en línea espera a que Comercial la apruebe. **Hecha la 64**
(2026-12-05): sin cobertura (congelada o en la espera de 24 horas hábiles al reactivar) no hay orientación ni sirve una remisión, y el portal y las condiciones dicen cuándo vuelve. **Hecha la 70** (2026-12-06): donde TIMU no tiene personal ya no se
agenda a domicilio, y lo dicen el panel, el portal, la web, el bot y el contrato. **Hecha la 59** (la 59a y la 59b el 2026-12-08, la 59c el 2026-12-09): los perfiles de TIMU y una persona con varios, antes de las que reparten trabajo (10, 11, 22, 23 y 35) y lo
que cuelga de ellas (24, 27, 28, 36 a 38, 43, 44 y 47). **Hecha la 5** (2026-12-10): retirar un peludo cancela sus citas sin empezar y corta su remisión, y el aviso de baja lo dice. **Hecha la 72a** (2026-12-10): sin domicilio, el aviso ofrece también la consulta en la clínica. Las 6 a 9 se abrieron el 2026-12-10 (decidido con el usuario): la 6 en 6a (el grafo) y 6b (la tabla de estados); la migración de los datos, en la 7; la confirmación de una visita en ruta va con el aviso de la ruta, y la de la clínica al programarla; la plantilla nueva, declarada aparte; vacunación y desparasitación, solo con la autorización de la familia; y el «No autorizado» del preventivo, con la 12. **Hecha la 6a** (2026-12-10), **la 6b** (2026-12-11) y **la 7** (2026-12-12). **Hechas la 8** (2026-12-18) **y la 9** (2026-12-19). **Hecha la 72b** (partes 1 a 3 el 2026-12-20 y la 4 el 2026-12-21). **Hecho el [editor de aliados](../aliados.md)** (pedido por el usuario el 2026-12-21, sin unidad, del 2026-12-23 al 2026-12-24). **Hecha la 13** (partes 1 a 3 el 2026-12-25 y la 4 el 2027-01-01). **Ahora**, la 18 (que
depende de la 6, la 17 y la 64), la 73 (corta, y siempre antes del primer dato real) y después la 10, la 11, la 22, la 23 y la 35. La 65, después de la 63; la 71, con la 53 y la 54; la 72a se hizo el 2026-12-10;
la 67 después de la 9, y la 68 y la 69 después de lo que pide el documento. **La 55 espera al acceso a Google Cloud** (decidido con el usuario el 2026-12-06): Cloud SQL y Cloud Storage traen copias, recuperación a un punto en el tiempo, versionado, ciclo de vida y bloqueo de retención que Railway no tiene, y el proyecto de Railway desaparece. Tres condiciones: ningún dato real entra en staging ni en producción antes de la 55; la 55 va antes de salir a producción, con la 57; y al abrirla se revisan las decisiones 1 y 3 del 2026-12-06, tomadas para un job propio. La 56 no espera: vigila `/health`, y la 55 le añadirá los respaldos sin cambiar el monitor. 58 se
entrega antes de la validación de staging. **El 2027-01-01** se repasó todo lo que ha respondido TIMU contra el código y este plan ([el
repaso](respuestas-de-timu.md#el-repaso-de-todo-lo-que-ha-respondido-timu-2027-01-01)). Cambian la 19, la 25 y la 71, entran la 74, la 75
y la 76, y se propone que la 15 pase delante de la 18, por aprobar. Una unidad que resulte grande al abrirla se parte, y lo dice.

## Lo que espera a TIMU o a un tercero

| Qué | De quién | Qué bloquea |
| --- | --- | --- |
| Respuestas 2 y 4 (el recordatorio antes de vencer y las tareas de cobro) y los días de los avisos de mora | TIMU | Los valores de 17, 22, 23 y 24; no impide construirlas |
| Pregunta 64 (enviada el 2026-12-04; TIMU respondió las demás de la 59 a la 65 ese día): el horario de respuesta ante una caída | TIMU | El valor de 56 |
| Respuestas 6 y 7 (renovación), 8 y 9 (plan grupal, retiro) | TIMU | Los valores de 20 y 21; 6.3 sigue «Por decidir» por la 8 |
| Qué incluye cada proceso del [alcance adicional](../alcance-adicional.md) (toda la parte III entra, respuesta 57) | TIMU | Sus unidades |
| Respuestas 11 a 15, 17 y 18 (cupos, carencia, aliadas; la 16 la respondió la 47) | TIMU | Los valores de 13, 15 y 16; la 14 decide si la clínica pide desde su espacio |
| Respuestas 19 a 24, 25 a 27 | TIMU | Los valores de 12, 31, 33, 36, 37 y 42; 6.5-09, 6.8-05, 6.11-14 y 6.11-15 no tienen unidad hasta ellas (6.7-03 la tiene desde la respuesta 65: la 71) |
| Respuestas 28 a 39 | TIMU | Validación, 8-04, 8-08, 6.1-03, 6.18-11 y los valores de 47 y 48 |
| Respuesta 44 (si los datos pueden ir a Estados Unidos), las exportaciones de Notarius y Excel, el inventario de formularios, la cuenta de GitHub y el acceso a Google Cloud (respuestas 41 a 46) (TIMU dijo el 2026-12-05 que entrega la 44, la 58, el inventario y la muestra de Notarius la semana siguiente. La cuenta de GitHub y el acceso a Google Cloud se le volvieron a pedir el 2026-12-14. Ese día dio la 58 por cerrada, dijo que el proyecto de Google existe y que la cuenta de GitHub está por confirmar o crear, y se le volvió a pedir el rol Editor. El 2026-12-16 preguntó si basta Escritor en lugar de Editor, y se le pidió Escritor y, de una vez, el Administrador de IAM de proyecto para montar producción. La cuenta de GitHub va en una organización. El 2026-12-23 dijo que su política no admite un correo de fuera de `timu.com.co`, se le pide una cuenta en ese dominio y se le recuerda la 44. En el mensaje recibido el 2026-12-24 acepta la cuenta, y todo sigue por hacer) | TIMU | La región de producción, la migración, el traspaso (57) |
| Accesos de Google y Workspace; los textos de las plantillas | TIMU | La salida de los avisos, las claves de 53 y 54 |
| Que TIMU abra su cuenta de 360dialog, conecte sus números y nos pase las claves, cuando el conector esté listo (listo el 2026-12-05; los pasos, en la sección 3.1 de integraciones para TIMU, con su Word programado para enviarse ese día a las 6:00). **Unos días antes de salir a producción**, no antes (dicho a TIMU el 2026-12-05 y aceptado: no paga la mensualidad sin usarla) | TIMU | Que la 63 salga con los números reales; registrar las plantillas (I-11); **probar los archivos (63e) al conectar**, que el entorno de pruebas de 360dialog no admite |
| Llaves de pruebas de Wompi (la cuenta está activada desde el 2026-12-14 y nuestro usuario desde el 2026-12-23, pero no abre el comercio de TIMU, y el 2026-12-24 se decidió pedirle a TIMU una captura de cómo sale. Al asesor de las fuentes de pago ya no se le espera, y se comprueba en el sandbox) | Nosotros, con el usuario de Wompi | 9-05, I-16 y 6.12-01 |
| Gemini con saldo | TIMU | I-24 y P-04 |
| Lo que pide Meta en el aviso «WhatsApp needs more information» (la empresa está verificada desde el 2026-12-02, según la captura del 2026-12-18. La del 2026-12-22 es de otra pantalla, y se le vuelve a pedir) | TIMU y Meta | No se sabe hasta ver qué pide. Antes de una campaña a las 560 familias se comprueba el límite de mensajes de la cuenta |
| Que el repositorio sea privado | El dueño de la cuenta | Nada, y conviene ya |
