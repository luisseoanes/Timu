# Anexo: lo que se le prometió a TIMU

Las promesas que se le hicieron a TIMU, como obligaciones de tipo Propuesta: se audita que lo
prometido sea verdad en el código o se haya entregado. Método, tipos, veredictos y avance:
[README](README.md). Las rutas de la evidencia son relativas a la raíz del repositorio.

**Fuentes**, todas entregadas a TIMU:
- **La propuesta íntegra** (A a E, la tabla B, lo que su modelo económico da por incluido y el
  compromiso de su sección 18). En el repositorio queda la
  [versión podada](../propuesta-timu-puntos-15-19.md); la íntegra, en
  `git show 416796e:docs/propuesta-timu-puntos-15-19.md`.
- **[Integraciones para TIMU](../integraciones-timu.md)**, el Word y el PDF del 2026-11-17 con su
  corrección del 22 de noviembre: lo que dice que la plataforma ya hace y lo que dice que haremos
  nosotros. Las opciones por decidir no son promesas, salvo la que TIMU ya eligió (el mapa).
- **Las promesas fechadas de [lo que falta en el código](../pendiente-en-el-codigo.md)**: lo que
  se le dijo a TIMU después, con su fecha.

Quedan fuera los precios, los plazos de cada fase, el soporte y la garantía, que son términos
comerciales, y la estimación de costos de infraestructura, que estima y no promete. Una fila que
repite otra lo dice, y se audita una sola vez.

Las filas B toman el veredicto de su requisito en los bloques 1 a 8, y además se comprueba su
observación.

## A. Descripción de la solución

| ID | Pide | Tipo | Veredicto | Evidencia y hallazgo |
| --- | --- | --- | --- | --- |
| A-01 | Una plataforma a la medida, propiedad exclusiva de TIMU, no la configuración de un CRM genérico | Propuesta | Sin auditar | |
| A-02 | Cinco funciones de la Sección 14 desde la primera implementación: portal de usuarios, consulta de historia clínica, carnet digital, pagos en línea y autogestión de servicios | Propuesta | Sin auditar | |
| A-03 | Arquitectura modular por dominios (familias, cartera, servicios, clínica, rutas, comunicaciones, dashboard, portal) | Propuesta | Sin auditar | |
| A-04 | Nuevas funcionalidades (PWA completa, nuevas integraciones, IA ampliada) sin reconstruir la base | Propuesta | Sin auditar | |

## B. Cumplimiento funcional

| ID | Pide | Tipo | Veredicto | Evidencia y hallazgo |
| --- | --- | --- | --- | --- |
| B-01 | 6.1 Gestión de familias, usuarios y mascotas: Cumple. «Incluye autollenado de formularios al perfil.» | Propuesta | Sin auditar | |
| B-02 | 6.2 Gestión de cartera: Cumple. «Alertas, mora, congelamiento y reactivación automatizados.» | Propuesta | Sin auditar | |
| B-03 | 6.3 Cambios en planes grupales: Cumple. «Motor de reglas configurable sin tocar código base.» | Propuesta | Sin auditar | |
| B-04 | 6.4 Renovación anual: Cumple. «Detección automática y generación de tareas.» | Propuesta | Sin auditar | |
| B-05 | 6.5 Programación de servicios: Cumple. «Flujos configurables por tipo de servicio.» | Propuesta | Sin auditar | |
| B-06 | 6.6 Pendientes derivados de atención: Cumple. «Con control de autorización previa.» | Propuesta | Sin auditar | |
| B-07 | 6.7 Gestión de rutas domiciliarias: Cumple. «Optimización de secuencia vía OR-Tools / Maps API.» | Propuesta | Sin auditar | |
| B-08 | 6.8 Servicios preventivos: Cumple. «Cálculo automático de próximas fechas.» | Propuesta | Sin auditar | |
| B-09 | 6.9 Autorización de servicios preventivos: Cumple. «Formulario de autorización integrado al flujo.» | Propuesta | Sin auditar | |
| B-10 | 6.10 Estados de los servicios: Cumple. «Máquina de estados con disparadores de tareas.» | Propuesta | Sin auditar | |
| B-11 | 6.11 Atención comercial automatizada: Cumple. «Motor de reglas + recomendación de plan por ciudad.» | Propuesta | Sin auditar | |
| B-12 | 6.12 Afiliación y creación automática de usuarios: Cumple. «Formulario → pago → contrato → perfil, sin redigitación.» | Propuesta | Sin auditar | |
| B-13 | 6.13 Alimentación del calendario preventivo: Cumple. «Se calcula desde datos de afiliación.» | Propuesta | Sin auditar | |
| B-14 | 6.14 Gestión clínica veterinaria: Cumple. «Historia clínica estructurada con adjuntos.» | Propuesta | Sin auditar | |
| B-15 | 6.15 Carnet preventivo digital: Cumple. «Alimentado automáticamente desde rutas preventivas.» | Propuesta | Sin auditar | |
| B-16 | 6.16 Segmentación: Cumple. «Filtros combinables para campañas y reportes.» | Propuesta | Sin auditar | |
| B-17 | 6.17 Atención veterinaria virtual: Cumple. «Plantillas aprobadas; apoyo, no reemplazo del criterio médico.» | Propuesta | Sin auditar | |
| B-18 | 6.18 Comunicaciones masivas y campañas: Cumple. «Segmentación + envío + trazabilidad.» | Propuesta | Sin auditar | |
| B-19 | 6.19 Comunicación por WhatsApp: Cumple. «Meta Cloud API oficial (ver sección C).» | Propuesta | Sin auditar | |
| B-20 | 6.20 Encuestas de satisfacción: Cumple. «Disparo automático al cierre de atención.» | Propuesta | Sin auditar | |
| B-21 | 6.21 Seguimiento post atención: Cumple. «Configurable por tipo de atención.» | Propuesta | Sin auditar | |
| B-22 | 6.22 Gestión con clínicas aliadas: Cumple. «Validación de plan, pago y beneficio en el flujo.» | Propuesta | Sin auditar | |
| B-23 | 6.23 Estados de afiliación: Cumple. «Cambios de estado propagan a módulos relacionados.» | Propuesta | Sin auditar | |
| B-24 | Portal de usuarios (familias): Cumple. «Incorporado desde la Fase 1, no como fase futura.» | Propuesta | Sin auditar | |
| B-25 | Consulta de historia clínica: Cumple. «Vista de solo lectura para la familia, con permisos.» | Propuesta | Sin auditar | |
| B-26 | Carnet digital: Cumple. «Accesible desde el portal de usuarios.» | Propuesta | Sin auditar | |
| B-27 | Pagos en línea: Cumple. «Integración con pasarela (Wompi / PayU).» | Propuesta | Sin auditar | |
| B-28 | Autogestión de servicios: Cumple. «Agendar/reprogramar dentro de reglas de disponibilidad.» | Propuesta | Sin auditar | |
| B-29 | PWA para familias: Cumple parcialmente. «El portal se construye API-first; empaquetado PWA es una fase posterior de bajo esfuerzo adicional.» | Propuesta | Sin auditar | |
| B-30 | Inteligencia artificial como apoyo: Cumple parcialmente. «Aplicada en 6.11/6.17; ampliable según se defina alcance.» | Propuesta | Sin auditar | |

## C. Tecnología

| ID | Pide | Tipo | Veredicto | Evidencia y hallazgo |
| --- | --- | --- | --- | --- |
| C-01 | Backend en Python con FastAPI, con documentación de la API autogenerada (OpenAPI) | Propuesta | Sin auditar | |
| C-02 | Frontend en React con TypeScript, para el panel interno y el portal de usuarios | Propuesta | Sin auditar | |
| C-03 | PostgreSQL, con integridad referencial entre familias, mascotas, planes, pagos e historia clínica | Propuesta | Sin auditar | |
| C-04 | Celery con Redis para recordatorios, calendario preventivo, encuestas y seguimientos | Propuesta | Sin auditar | |
| C-05 | WhatsApp por la Cloud API oficial de Meta, directa y sin intermediarios, con plantillas aprobadas | Propuesta | Sin auditar | |
| C-06 | Pagos con Wompi o PayU, con webhooks para la conciliación automática | Propuesta | Sin auditar | |
| C-07 | Rutas optimizadas con Google OR-Tools y Google Maps Platform | Propuesta | Sin auditar | |
| C-08 | Contenedores Docker sobre un proveedor cloud (AWS o DigitalOcean), con respaldo automatizado | Propuesta | Sin auditar | |
| C-09 | Repositorio de código y base de datos bajo control total de TIMU desde el primer día, sin bloqueo | Propuesta | Sin auditar | |

## D. Implementación

| ID | Pide | Tipo | Veredicto | Evidencia y hallazgo |
| --- | --- | --- | --- | --- |
| D-01 | Fase 1: familias, mascotas y usuarios, cartera y pagos recurrentes, planes grupales, programación de servicios, estados, WhatsApp (mensajería base), autenticación y roles | Propuesta | Sin auditar | |
| D-02 | Fase 2: rutas domiciliarias y su optimización, servicios preventivos, autorización preventiva, gestión clínica veterinaria, carnet digital y clínicas aliadas | Propuesta | Sin auditar | |
| D-03 | Fase 3: portal de usuarios, consulta de historia, autogestión de servicios, pagos en línea, encuestas, seguimiento post atención, segmentación y campañas | Propuesta | Sin auditar | |
| D-04 | Fase 4: dashboard gerencial, automatizaciones transversales adicionales, apoyo de IA en la atención comercial y virtual, migración final de datos, pruebas integradas y estabilización | Propuesta | Sin auditar | |
| D-05 | Al cierre de cada fase, entrega funcional en un ambiente de pruebas, validación conjunta con TIMU y ajustes antes de pasar a producción | Propuesta | Sin auditar | |

## E. Capacitación

| ID | Pide | Tipo | Veredicto | Evidencia y hallazgo |
| --- | --- | --- | --- | --- |
| E-01 | Cuatro sesiones de capacitación de dos horas, una al cierre de cada fase | Propuesta | Sin auditar | |
| E-02 | Manual de usuario por perfil: administrador, comercial, operaciones y personal médico | Propuesta | Sin auditar | |
| E-03 | Guías en video de los flujos principales | Propuesta | Sin auditar | |
| E-04 | Acompañamiento de dos semanas después de la puesta en producción de cada fase | Propuesta | Sin auditar | |

## Modelo económico: lo que se da por incluido

| ID | Pide | Tipo | Veredicto | Evidencia y hallazgo |
| --- | --- | --- | --- | --- |
| M-01 | Integraciones incluidas en el precio: WhatsApp, pasarela de pago y calendario | Propuesta | Sin auditar | |
| M-02 | Migración de información incluida en el precio | Propuesta | Sin auditar | |
| M-03 | Capacitación incluida en el precio | Propuesta | Sin auditar | |

## Sección 18: el resultado esperado

| ID | Pide | Tipo | Veredicto | Evidencia y hallazgo |
| --- | --- | --- | --- | --- |
| R-01 | Una plataforma que permita recorrer el ciclo completo (captar, convertir, afiliar, gestionar, prevenir, atender, hacer seguimiento, medir y fidelizar) de forma integrada desde la primera fase (sección 18) | Propuesta | Sin auditar | |

## Integraciones para TIMU

| ID | Pide | Tipo | Veredicto | Evidencia y hallazgo |
| --- | --- | --- | --- | --- |
| I-01 | WhatsApp, lo que ya hace: avisos automáticos con plantillas aprobadas por Meta, de acceso al portal, bienvenida, cartera, preventivos, ruta del día, encuestas, orientación virtual y campañas | Propuesta | Sin auditar | |
| I-02 | … respeta la regla de las 24 horas: fuera de ellas solo salen plantillas y dentro el equipo escribe libremente; si a un aviso le falta su plantilla aprobada, el enlace sale por correo | Propuesta | Sin auditar | |
| I-03 | … el bot comercial hace preguntas guiadas (ciudad, peludos), registra al interesado en el embudo y lo pasa a un asesor cuando lo pide o la pregunta se sale del guion | Propuesta | Sin auditar | |
| I-04 | … en la bandeja de conversaciones el equipo contesta desde la plataforma, y cada conversación queda en la ficha del interesado o de la familia | Propuesta | Sin auditar | |
| I-05 | … la familia responde la encuesta en el chat, el puntaje queda asociado al servicio y al profesional, y una calificación baja crea una tarea | Propuesta | Sin auditar | |
| I-06 | … el estado de cada mensaje por destinatario (enviado, entregado, leído o fallido), también en las campañas | Propuesta | Sin auditar | |
| I-07 | … quien escribe «BAJA», «STOP», «NO MÁS» o «DETENER» deja de recibir mensajes automáticos | Propuesta | Sin auditar | |
| I-08 | … comprueba la firma de Meta en cada mensaje que recibe, y los enlaces de un solo uso no quedan visibles en el historial | Propuesta | Sin auditar | |
| I-09 | … guarda el texto de lo que escribe la familia, y las fotos, los audios y los documentos quedan anotados (por ejemplo, «[imagen]») | Propuesta | Sin auditar | |
| I-10 | WhatsApp, lo que hacemos: crear la aplicación de Meta y su usuario de sistema con la llave permanente, y configurar la dirección que recibe los mensajes y los estados de entrega | Propuesta | Sin auditar | |
| I-11 | … preparar los textos de las plantillas y registrar cada una en Meta con su nombre y sus variables exactos | Propuesta | Sin auditar | |
| I-12 | … con la coexistencia (opción A), registrar en la plataforma lo que el equipo escribe desde la aplicación, y acordar con TIMU cuándo contesta el bot y cuándo una persona | Propuesta | Sin auditar | |
| I-13 | … con las opciones B o C, mostrar en la plataforma las fotos, los audios y los documentos que envían las familias | Propuesta | Sin auditar | |
| I-14 | … probar de punta a punta: enviar, recibir, estados de entrega, bot comercial y bajas | Propuesta | Sin auditar | |
| I-15 | Wompi sirve para la afiliación en línea con pago, el pago de cuotas y el alta de peludos desde el portal, el cobro automático de cuotas con la tarjeta guardada y la conciliación automática de cada pago | Propuesta | Sin auditar | |
| I-16 | … mientras no esté habilitado el cobro recurrente, la plataforma cobra con enlace de pago | Propuesta | Sin auditar | |
| I-17 | … lo que hacemos: configurar las llaves y la dirección de los avisos, probar en el ambiente de pruebas (aprobado, rechazado, reintento, enlace vencido y cobro recurrente), pasar a producción y vigilar la conciliación de los primeros pagos | Propuesta | Sin auditar | |
| I-18 | El correo lleva los enlaces para activar o recuperar la cuenta del portal, el de completar la afiliación y los reportes programados con su Excel | Propuesta | Sin auditar | |
| I-19 | … lo que hacemos: configurar la conexión y probar que los correos llegan a Gmail y a Outlook sin caer en spam | Propuesta | Sin auditar | |
| I-20 | Google Maps ubica la dirección de cada familia y calcula los tiempos reales entre visitas para proponer el mejor orden de la ruta | Propuesta | Sin auditar | |
| I-21 | … la plataforma tiene un tope diario que impide pasar de unos US$ 250 al mes | Propuesta | Sin auditar | |
| I-22 | … lo que hacemos: crear y restringir la clave, ajustar el cálculo de tiempos a la Routes API y probar con direcciones reales de las familias | Propuesta | Sin auditar | |
| I-23 | La IA responde en el bot comercial dentro del guion aprobado y pasa a un asesor cuando la pregunta se sale de él; en la orientación virtual redacta un borrador que siempre revisa y aprueba un profesional | Propuesta | Sin auditar | |
| I-24 | … lo que hacemos: adaptar la conexión a Gemini y probar los guiones y los borradores con sus casos de evaluación antes de activarlos | Propuesta | Sin auditar | |
| I-25 | … un presupuesto mensual fijado: al agotarse, la plataforma sigue funcionando sin IA | Propuesta | Sin auditar | |
| I-26 | El mapa de las rutas en el panel, con Google Maps (decidido el 2026-11-21): una clave aparte restringida a timu.com.co y un límite diario de cargas en Google para no pasar de lo gratuito | Propuesta | Sin auditar | |
| I-27 | … hoy la plataforma ya propone la secuencia de la ruta, y cada parada abre la navegación del celular | Propuesta | Sin auditar | |
| I-28 | La plataforma tiene sus propios formularios (el registro en línea con pago, la afiliación asistida, la autorización de preventivos desde el portal, las encuestas y el alta de peludos), y todos llenan el perfil solos | Propuesta | Sin auditar | |
| I-29 | Todas las cuentas quedan a nombre de TIMU: si algún día cambia de proveedor de desarrollo, solo tiene que retirarnos el acceso | Propuesta | Sin auditar | |
| I-30 | La plataforma se publicará en timu.com.co, reemplazando la web actual, y configuramos nosotros las direcciones de ese dominio a las que avisan WhatsApp y Wompi | Propuesta | Sin auditar | |

## Promesas fechadas

De [lo que falta en el código](../pendiente-en-el-codigo.md), con la fecha en que se le dijeron.

| ID | Pide | Tipo | Veredicto | Evidencia y hallazgo |
| --- | --- | --- | --- | --- |
| P-01 | 2026-11-21: «estamos adaptando» la matriz de tiempos de Maps a la Routes API (repite I-22) | Propuesta | Sin auditar | |
| P-02 | 2026-11-21: «el freno real lo ponemos nosotros» en el gasto de Maps: un tope diario en la plataforma y cuotas diarias en la consola de Google | Propuesta | Sin auditar | |
| P-03 | 2026-11-22: «el administrador de TIMU los va a poder ajustar desde la misma plataforma», los topes de gasto de Maps | Propuesta | Sin auditar | |
| P-04 | 2026-11-21: sin saldo de Gemini, «la IA se detiene pero la plataforma sigue funcionando sin ella» (con I-25) | Propuesta | Sin auditar | |
| P-05 | 2026-11-22: «un tope mensual en Gemini» dentro de Google, el tope de gasto del proyecto | Propuesta | Sin auditar | |
| P-06 | 2026-11-21: la clave de Maps del servidor se restringe por la IP de salida del servidor de producción | Propuesta | Sin auditar | |
