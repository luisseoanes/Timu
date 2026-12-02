# Plan de arreglos de la auditoría

Las decisiones del 2026-11-30 (en cada [problema de diseño](problemas-de-diseno.md)) convertidas en unidades que
caben en una sesión. El detalle de cada una está en su fila de
[lo que falta en el código](../pendiente-en-el-codigo.md). Las sesiones son una estimación, no un
compromiso, y ninguna se ha probado construyendo.

**Cómo se hace una unidad**: la reproducción de la auditoría es la prueba que falla antes del arreglo;
la prueba lleva el ID de su obligación (guarda del punto 5 del método); la fila cambia de veredicto en
el mismo commit. Lo provisional se deja en un dato o un solo sitio, para que una respuesta de TIMU lo
cambie sin rehacerlo.

**Hechas**: 1 y 2 (2026-11-30), y 4 y 61 (2026-12-02).

**Los documentos 03 y 04 de TIMU** (2026-11-30) tocan parte del plan; qué, y por qué, en [lo que
respondió TIMU](respuestas-de-timu.md). Aceptado por el usuario y aplicado el 2026-12-01: parar la 17,
la 18 y la parte de cartera de la 22 hasta que TIMU confirme la mora; adelantar la 4; usar ya los datos
de 9, 29 y 31; y la unidad 59, los perfiles, antes de 10, 11, 22, 23 y 35. Lo que
TIMU pide y no está en el documento de requerimientos se hace sin costo y entra aquí cuando se acuerde
qué incluye ([alcance adicional](../alcance-adicional.md)).

## Unidades

| N.º | Unidad | Obligaciones | Depende de |
| ---: | --- | --- | --- |
| 1 | La guarda: marca de obligación, recuento, huérfanas e ID citados | Método, punto 5 | — |
| 2 | Retirar `POST /formularios/familia` y corregir los textos falsos de la interfaz | 6.1-27, 6.5-13, 6.10-05, 6.22-11 | 1 |
| 3 | La respuesta del asesor en la ficha | 6.19-08, I-04 | 1 |
| 4 | Cancelar y dar de baja se propagan, con `contrato.estado_cambiado` | 6.23-06, 6.23-07 | 1 |
| 5 | Retirar un peludo corta lo suyo; la bandeja de preventivos sin cancelados | 6.22-06, 6.8-01 | 4 |
| 6 | El grafo del servicio, una migración: `autorizado`, `confirmado`, `no_autorizado`, `solicitado` que dura y la tabla de estados | 6.6-09, 6.10-01, 6.10-03, 6.10-09, 8-16 | 1 |
| 7 | Las dos autorizaciones por tipo y la fecha que no ocupa cupo | 6.5-02, 6.5-11, 6.6-09 | 6 |
| 8 | La solicitud en el panel y el portal | 6.5-03 | 6 |
| 9 | La confirmación, y los estados con las palabras del documento | 6.10-05, 6.5-13, 6.10-01, 6.10-04, 6.10-06 | 6 |
| 10 | El registro de gestiones: modelo, API y evento | 6.2-20, 6.10-02, 6.10-10, 6.10-11 | 1, 59 |
| 11 | Las gestiones en la ficha, cartera, servicio y preventivos | 6.8-12, 6.8-13, 6.2-20 | 10 |
| 12 | «Ahora no» en un preventivo | 6.8-14 | 1 |
| 13 | Una sola respuesta de cobertura, con el cupo y la carencia | 6.5-06, 6.5-07, 6.22-08 | 1 |
| 14 | El plan en preventivos y en la orientación | 6.8-01, 6.17-01 | 13 |
| 15 | La aliada: el porcentaje del plan y la solicitud con su negación | 6.22-01, 6.22-02, 6.22-10 | 6, 13 |
| 16 | La remisión que se lee, y el código a la familia | 6.22-11 | 15 |
| 17 | El periodo congelado: registro, política y emisión | 6.2-05, 6.2-06, 6.2-14 | 4; respuestas 47 y 49 |
| 18 | Suspender lo agendado al congelar | 6.23-08, 6.2-05 | 6, 17; respuesta 48 |
| 19 | La lista de precios con vigencia | 6.4-04 | 1 |
| 20 | La renovación con su regla y su registro | 6.4-03, 6.4-04, 6.4-06, 8-11 | 19 |
| 21 | Quien no renueva y el retiro por regla | 6.4, 6.3-04 | 19 |
| 22 | El motor, tanda (a), y las alertas en el panel | 7-02, 7-07, 6.2-09 | 4, 59; respuestas 47 a 49 en lo de cartera |
| 23 | Las seis tareas como reglas | 6.2-10, 6.3-06, 6.6-04, 6.17-06 | 22, 59 |
| 24 | El recordatorio antes de vencer y la vista «Por vencer» | 6.2-02, 6.2-07 | 22 |
| 25 | Los tipos de servicio en Administración | 6.5-15, 6.7-12 | 7 |
| 26 | Los valores fijos en Administración | 6.3-09, 6.4-02, 6.7-06 | 19 |
| 27 | El motor, tanda (b): momentos y datos | 7-01 a 7-06, 7-09, 7-10 | 22 |
| 28 | El motor, tanda (b): el diario por fechas, su tope y su vista previa | 7-01 | 27 |
| 29 | El pendiente con tipo, cobertura y programación | 6.6-01, 6.6-02, 6.6-03, 6.6-07 | 13, 25 |
| 30 | Lo aplicado fuera | 6.8-06, 6.15-06 | 1 |
| 31 | Lo preventivo en la afiliación | 6.12-06, 6.13-01 a 6.13-07 | 30 |
| 32 | El formulario de autorización | 6.9-01 | 12 |
| 33 | La revisión del equipo | 6.9-02 | 32 |
| 34 | Del interesado a la familia | 6.1-27, 13-05 | 2 |
| 35 | La bandeja de conversaciones con colas | 6.19 | 3, 59 |
| 36 | La puerta del afiliado | 6.11-02 | 35 |
| 37 | La orientación por WhatsApp y su seguimiento | 6.17-01, 6.17-02, 6.17-06, 6.20-02 | 13, 36 |
| 38 | «Escribir» desde donde se trabaja | 6.3-08, 6.6-05, 6.8-12 | 10, 35 |
| 39 | Los episodios y la nota de la familia | 6.14-07, 6.14-09, 6.14-04 | 1 |
| 40 | Los procedimientos | 6.14-08 | 39 |
| 41 | Las órdenes con su PDF | 6.14-11 | 29, 40 |
| 42 | El kardex | 6.14-12 | 39 |
| 43 | La línea de tiempo: contrato y servicio | 6.3-07, 6.4-07, 6.5-14, 6.2-20 | 10, 20 |
| 44 | La línea de tiempo: pendiente y remisión; el visor de auditoría | 6.6-08, 6.22-11, 4-05, 11-07 | 43 |
| 45 | El dashboard comercial y por plan | 8-02, 8-03, 8-05, 8-06, 8-07 | 20 |
| 46 | El dashboard de servicios y experiencia | 8-14, 8-19, 8-20 | 6 |
| 47 | Los segmentos y los interesados | 6.16-08, 6.16-13 a 6.16-15, 6.18-04 | 27 |
| 48 | Las encuestas: profesional, preguntas y exportación | 6.20-08, 6.20-10, 6.20-12, 6.20-13, 6.20-15 | 1 |
| 49 | El seguimiento por tipo en el panel y la ficha | 6.21-01, 6.1-13, 6.1-14, 6.1-26 | 1 |
| 50 | Exportar los listados | 11-13, 11-14 | 1 |
| 51 | El guion del bot y la IA sin JSON | 13-04 | 1 |
| 52 | Los días bloqueados y el pago manual de un registro | 6.5, 6.12 | 1 |
| 53 | La Routes API y los topes de Maps en Administración | I-20 a I-22, P-01 a P-03 | 26 |
| 54 | El mapa de las rutas | 6.7-10, I-26 | 53 |
| 55 | El respaldo de la base y de los archivos en staging | 11-04, 11-05, 11-17 | — |
| 56 | Las alertas de caída y Sentry en staging | 4-03 | — |
| 57 | Producción preparada: lista de seguridad, reversa y traspaso | 11-08, 11-12 | — |
| 58 | «Estado de la plataforma» para TIMU y su guarda | 3-08, 3-10, 4-10, 8-21, 11-01 a 11-03, 13-07, 13-09 | 1 |
| 59 | Los perfiles con la organización real de TIMU | 12-07, 12-09 | Respuestas 50 y 51 |
| 60 | «Retirado» y «Fallecido», con motivos cerrados | 6.23-05, 8-10 | 4; respuesta 55 |
| 61 | Cobrar lo que se debe de un contrato cancelado | 6.2-12 | 4 |
| 62 | La bienvenida con lo que dice TIMU | I-01 | El texto, con TIMU |

**Primero** va la 4 (hecha), adelantada: si TIMU confirma que cancela sola a los treinta días (respuesta 47),
la cancelación llegaría sin que nadie la mire. Justo después, la 61 (hecha), que dependía de ella,
y la 5; luego 6 a 9 y 13, que tocan lo grave. **Paradas** hasta las respuestas 47 a 49: la 17, la
18 y la parte de cartera de la 22 y la 23. **La 59 va antes** que la 10, la 11, la 22, la 23 y la 35, y
espera las respuestas 50 y 51: hasta entonces esas cinco no se empiezan, ni lo que cuelga de ellas
(24, 27, 28, 36 a 38, 43, 44 y 47). 55 puede ir en cualquier momento y conviene pronto. 58 se entrega
antes de la validación de staging. Una unidad que resulte grande al abrirla se parte, y lo dice.

## Lo que espera a TIMU o a un tercero

| Qué | De quién | Qué bloquea |
| --- | --- | --- |
| Respuestas 1 a 5 (mora, congelamiento, recordatorio, tareas, pausa) | TIMU | Los valores de 17, 18, 22, 23 y 24; no impide construirlas |
| Respuestas 6 y 7 (renovación), 8 y 9 (plan grupal, retiro) | TIMU | Los valores de 20 y 21; 6.3 sigue «Por decidir» por la 8 |
| Respuestas 10 y 55 («Retirado») | TIMU | 60 |
| Respuestas 47 a 49 (mora, espera y cuotas congeladas) | TIMU | 17, 18 y la parte de cartera de 22 y 23; cancelar por regla y la espera al reactivar, que no tienen unidad propia: salen de la 17 y la 18 cuando se confirmen |
| Respuestas 50 y 51 (funciones) | TIMU | 59, y con ella 10, 11, 22, 23 y 35 |
| Respuestas 52 y 57 | TIMU | El [alcance adicional](../alcance-adicional.md): qué incluye y en qué orden |
| Qué es un sector de ruta | Sin preguntar | 6.7-03, sin unidad |
| Respuestas 11 a 18 (cupos, carencia, aliadas) | TIMU | Los valores de 13, 15 y 16; la 14 decide si la clínica pide desde su espacio |
| Respuestas 19 a 24, 25 a 27 | TIMU | Los valores de 12, 31, 33, 36, 37 y 42; 6.5-09, 6.7-03, 6.8-05, 6.11-14 y 6.11-15 no tienen unidad hasta ellas |
| Respuestas 28 a 40 | TIMU | Validación, 8-04, 8-08, 6.1-03, 6.18-11 y los valores de 47 y 48 |
| Respuestas 41 a 46 | TIMU | Migración, la nube, la cuenta de GitHub, el objetivo de disponibilidad y las integraciones por decidir |
| Accesos de Meta, Google y Workspace; plantillas | TIMU y Meta | La salida de los avisos, las claves de 53 y 54 |
| Llaves y cobro recurrente de Wompi | TIMU y Wompi | 9-05, I-16 y 6.12-01 |
| Si acepta números de Colombia, qué incluye su plan y si verifica la empresa (P-18; TIMU lo eligió el 2026-12-02) | 360dialog | Que TIMU contrate; el conector, la coexistencia y los archivos de WhatsApp se pueden construir antes |
| Gemini con saldo | TIMU | I-24 y P-04 |
| Que el repositorio sea privado | El dueño de la cuenta | Nada, y conviene ya |
