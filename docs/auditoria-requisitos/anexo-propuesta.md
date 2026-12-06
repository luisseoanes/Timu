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
  se le dijo a TIMU después, con su fecha, y la respuesta a sus documentos 03 y 04 (2026-12-01).

Quedan fuera los precios, los plazos de cada fase, el soporte y la garantía, que son términos
comerciales, y la estimación de costos de infraestructura, que estima y no promete. Una fila que
repite otra lo dice, y se audita una sola vez.

Las filas B toman el veredicto de su requisito en los bloques 1 a 8, y además se comprueba su
observación. Como ningún requisito de la Sección 6 cumple entero, **ninguna de esas 23 filas puede
ser Cumple**. Son **Contradice** si la observación no es verdad o el requisito no tiene ninguna
obligación que cumpla, **Por decidir** si depende de una lectura que tiene que dar TIMU, y
**Parcial** en lo demás. Cada una dice cuántas obligaciones de su requisito cumplen (Cumple o
Equivalente), sin contar las opcionales.

## A. Descripción de la solución

**Auditado el 2026-11-29.**

| ID | Pide | Tipo | Veredicto | Evidencia y hallazgo |
| --- | --- | --- | --- | --- |
| A-01 | Una plataforma a la medida, propiedad exclusiva de TIMU, no la configuración de un CRM genérico | Propuesta | Cumple | Es una plataforma a la medida, construida sobre los procesos del documento (13-11; sección A de la [propuesta](../propuesta-timu-puntos-15-19.md)). Que sea propiedad de TIMU es del contrato, no del código; el control sobre el código y la base, en C-09. |
| A-02 | Cinco funciones de la Sección 14 desde la primera implementación: portal de usuarios, consulta de historia clínica, carnet digital, pagos en línea y autogestión de servicios | Propuesta | Cumple | Las cinco existen: portal, historia, carnet, pagos y autogestión (14-03 a 14-07). |
| A-03 | Arquitectura modular por dominios (familias, cartera, servicios, clínica, rutas, comunicaciones, dashboard, portal) | Propuesta | Cumple | Los ocho dominios que nombra existen en `backend/app/modules/`, con sus capas vigiladas (3-01). |
| A-04 | Nuevas funcionalidades (PWA completa, nuevas integraciones, IA ampliada) sin reconstruir la base | Propuesta | Cumple | 3-04 y 14-01. La PWA completa no está (14-02), y es de las que se cotizan aparte. |

## B. Cumplimiento funcional

**Auditado el 2026-11-29.**

| ID | Pide | Tipo | Veredicto | Evidencia y hallazgo |
| --- | --- | --- | --- | --- |
| B-01 | 6.1 Gestión de familias, usuarios y mascotas: Cumple. «Incluye autollenado de formularios al perfil.» | Propuesta | Parcial | 6.1: de 27, cumplen 22. El autollenado es el requerimiento crítico 6.1-27, Parcial: el registro en línea llena el perfil, pero lo que capturó el bot no pasa (problema de diseño 3). |
| B-02 | 6.2 Gestión de cartera: Cumple. «Alertas, mora, congelamiento y reactivación automatizados.» | Propuesta | Parcial | 6.2: de 20, cumplen 13. La observación es verdad: los avisos, la mora, el congelamiento y la reactivación son automáticos. Al reactivarse se cobraban de golpe los meses congelados (6.2-06): desde el 2026-12-03 congelada sigue emitiendo, y desde el 2026-12-05 la cobertura vuelve 24 horas hábiles después de confirmado el pago (respuestas 48 y 59, unidad 64). |
| B-03 | 6.3 Cambios en planes grupales: Cumple. «Motor de reglas configurable sin tocar código base.» | Propuesta | Por decidir | 6.3: ninguna de sus 9 obligaciones cumple, 7 están por decidir y 2 faltan, porque dependen de qué es un plan grupal (pregunta de la segunda tanda). Lo de la observación es verdad: el cobro de un cambio de plan lo deciden reglas que se editan sin desplegar. |
| B-04 | 6.4 Renovación anual: Cumple. «Detección automática y generación de tareas.» | Propuesta | Parcial | 6.4: de 7, cumplen 3. La observación es verdad (6.4-01 y 6.4-05), pero la renovación conserva el precio (6.4-04, Contradice) y no deja registro (problema de diseño 6). |
| B-05 | 6.5 Programación de servicios: Cumple. «Flujos configurables por tipo de servicio.» | Propuesta | Contradice | 6.5: de 15, cumplen 6. **La observación no es verdad**: el flujo de un tipo de servicio (su duración, si requiere autorización y sus pasos) está en el código, y la administración solo apaga los tipos que hay (6.5-15). |
| B-06 | 6.6 Pendientes derivados de atención: Cumple. «Con control de autorización previa.» | Propuesta | Parcial | 6.6: de 9, cumple 1. El pendiente no avanza sin autorización (6.6-06), pero un servicio que la requiere se programa antes y llega a la ruta (6.6-09, Contradice). |
| B-07 | 6.7 Gestión de rutas domiciliarias: Cumple. «Optimización de secuencia vía OR-Tools / Maps API.» | Propuesta | Parcial | 6.7: de 12, cumplen 9. La secuencia se optimiza con OR-Tools y los tiempos de Google, pero con una API que Google dejó como antigua y que la clave de TIMU no admite (I-20), y el mapa no existe (I-26). |
| B-08 | 6.8 Servicios preventivos: Cumple. «Cálculo automático de próximas fechas.» | Propuesta | Parcial | 6.8: de 16, cumplen 11. Las próximas fechas se calculan solas, pero «ahora no» termina la serie (6.8-14, Contradice). |
| B-09 | 6.9 Autorización de servicios preventivos: Cumple. «Formulario de autorización integrado al flujo.» | Propuesta | Contradice | 6.9: de 3, cumple 1. **La observación no es verdad**: no hay formulario de autorización; la familia agenda en el portal o se lo dice al equipo (6.9-01). |
| B-10 | 6.10 Estados de los servicios: Cumple. «Máquina de estados con disparadores de tareas.» | Propuesta | Parcial | 6.10: de 11, cumplen 4. La máquina de estados y sus disparadores existen (6.10-11), pero faltan estados (contactado, confirmado y sin respuesta). |
| B-11 | 6.11 Atención comercial automatizada: Cumple. «Motor de reglas + recomendación de plan por ciudad.» | Propuesta | Parcial | 6.11: de 10 (sin las opcionales), cumplen 7. Las reglas y la recomendación por ciudad son verdad, pero WhatsApp atiende a todos como ventas (6.11-02, problema de diseño 13). |
| B-12 | 6.12 Afiliación y creación automática de usuarios: Cumple. «Formulario → pago → contrato → perfil, sin redigitación.» | Propuesta | Parcial | 6.12: de 7, cumplen 5. El registro en línea va del formulario al perfil sin redigitar, pero la afiliación no pregunta lo preventivo (6.12-06). |
| B-13 | 6.13 Alimentación del calendario preventivo: Cumple. «Se calcula desde datos de afiliación.» | Propuesta | Contradice | 6.13: **ninguna de sus 7 obligaciones cumple** (4 faltan y 3 son parciales). El calendario se calcula con la edad, pero lo preventivo que la mascota ya recibió no se pregunta en la afiliación ni tiene dónde entrar (problema de diseño 3). |
| B-14 | 6.14 Gestión clínica veterinaria: Cumple. «Historia clínica estructurada con adjuntos.» | Propuesta | Parcial | 6.14: de 13, cumplen 8. Tiene apartados y adjuntos, pero es una lista de consultas sueltas: sin episodios, sin kardex, y lo demás en texto libre (problema de diseño 11). |
| B-15 | 6.15 Carnet preventivo digital: Cumple. «Alimentado automáticamente desde rutas preventivas.» | Propuesta | Parcial | 6.15: de 7, cumplen 6. Se alimenta de las visitas preventivas (6.15-07, Cumple), pero a un adulto recién afiliado lo dice vencido (6.15-06). |
| B-16 | 6.16 Segmentación: Cumple. «Filtros combinables para campañas y reportes.» | Propuesta | Parcial | 6.16: de 15, cumplen 10. Los filtros se combinan y sirven a las campañas, **pero no a los reportes**: un segmento no se exporta ni filtra el dashboard (6.16-14, Falta). |
| B-17 | 6.17 Atención veterinaria virtual: Cumple. «Plantillas aprobadas; apoyo, no reemplazo del criterio médico.» | Propuesta | Parcial | 6.17: de 8, cumplen 6. Las respuestas aprobadas y el borrador que siempre aprueba un profesional son verdad, pero la conversación no queda atada a la mascota (6.17-02). |
| B-18 | 6.18 Comunicaciones masivas y campañas: Cumple. «Segmentación + envío + trazabilidad.» | Propuesta | Parcial | 6.18: de 13, cumplen 11. La observación es verdad; las campañas solo salen por WhatsApp y no alcanzan a los interesados (6.18-11 y 6.18-04). |
| B-19 | 6.19 Comunicación por WhatsApp: Cumple. «Meta Cloud API oficial (ver sección C).» | Propuesta | Parcial | 6.19: de 8, cumplen 5. Es la Cloud API oficial, pero la respuesta del asesor no queda en la ficha de la familia (6.19-08, Contradice). |
| B-20 | 6.20 Encuestas de satisfacción: Cumple. «Disparo automático al cierre de atención.» | Propuesta | Parcial | 6.20: de 15, cumplen 9. Sale sola al completarse un servicio, pero no tras una orientación virtual, y no se exporta (6.20-02 y 6.20-10). |
| B-21 | 6.21 Seguimiento post atención: Cumple. «Configurable por tipo de atención.» | Propuesta | Parcial | 6.21: de 7, cumplen 6. **Por tipo de atención solo se configura por la API**: el panel solo edita la configuración general (6.21-01). |
| B-22 | 6.22 Gestión con clínicas aliadas: Cumple. «Validación de plan, pago y beneficio en el flujo.» | Propuesta | Parcial | 6.22: de 11, cumplen 4. Al emitir se validan el plan, el beneficio y el estado de la afiliación, pero no el pago en sí (6.22-07), y el descuento que se aplica es el del convenio, no el del plan (6.22-10, Contradice). |
| B-23 | 6.23 Estados de afiliación: Cumple. «Cambios de estado propagan a módulos relacionados.» | Propuesta | Parcial | 6.23: de 8, cumplen 5. **La observación es verdad en parte**: desde el 2026-12-02, cancelar y dar de baja se propagan a los servicios, la ruta, la bandeja de preventivos, los pendientes y las tareas (6.23-07); congelar todavía no suspende lo agendado (6.23-08), y desde el 2026-12-03 la mora es la que TIMU confirmó: días de gracia con acceso a todo (6.23-02) y cancelación automática a los 30 días (6.23-04). |
| B-24 | Portal de usuarios (familias): Cumple. «Incorporado desde la Fase 1, no como fase futura.» | Propuesta | Cumple | El portal existe (14-03). La propuesta se contradice a sí misma: aquí dice «desde la Fase 1» y su sección D lo pone en la fase 3 (D-03). |
| B-25 | Consulta de historia clínica: Cumple. «Vista de solo lectura para la familia, con permisos.» | Propuesta | Cumple | Solo lo firmado, sin notas internas (14-05). |
| B-26 | Carnet digital: Cumple. «Accesible desde el portal de usuarios.» | Propuesta | Cumple | El carnet se ve en el portal (`test_carnet_de_sus_mascotas`, `backend/tests/test_portal.py:179`), con lo de 6.15-06. |
| B-27 | Pagos en línea: Cumple. «Integración con pasarela (Wompi / PayU).» | Propuesta | Decidido | Wompi, sí (14-07); **PayU, no** (3-10). Es la misma promesa que C-06: se eligió Wompi el 2026-11-16, y el usuario la igualó el 2026-11-30. |
| B-28 | Autogestión de servicios: Cumple. «Agendar/reprogramar dentro de reglas de disponibilidad.» | Propuesta | Cumple | Agenda, reprograma y cancela dentro de las reglas (14-04). |
| B-29 | PWA para familias: Cumple parcialmente. «El portal se construye API-first; empaquetado PWA es una fase posterior de bajo esfuerzo adicional.» | Propuesta | Cumple | Lo que dice la [propuesta](../propuesta-timu-puntos-15-19.md) es verdad: no hay empaquetado PWA (13-08 y 14-02). |
| B-30 | Inteligencia artificial como apoyo: Cumple parcialmente. «Aplicada en 6.11/6.17; ampliable según se defina alcance.» | Propuesta | Cumple | Lo que dice es verdad: el bot comercial y los borradores de la orientación virtual (14-11). |

## C. Tecnología

**Auditado el 2026-11-29.**

| ID | Pide | Tipo | Veredicto | Evidencia y hallazgo |
| --- | --- | --- | --- | --- |
| C-01 | Backend en Python con FastAPI, con documentación de la API autogenerada (OpenAPI) | Propuesta | Cumple | FastAPI, con su OpenAPI en `/api/v1/openapi.json` (`backend/app/main.py:47`), del que se generan los tipos del panel. |
| C-02 | Frontend en React con TypeScript, para el panel interno y el portal de usuarios | Propuesta | Cumple | React con TypeScript para el panel, el portal y la clínica aliada (`frontend/`), como dice la sección C de la [propuesta](../propuesta-timu-puntos-15-19.md). |
| C-03 | PostgreSQL, con integridad referencial entre familias, mascotas, planes, pagos e historia clínica | Propuesta | Cumple | PostgreSQL, y la base hace cumplir sus reglas con claves foráneas, `CHECK`, enums y triggers (4-04). |
| C-04 | Celery con Redis para recordatorios, calendario preventivo, encuestas y seguimientos | Propuesta | Cumple | El worker y el programador con Celery y Redis llevan los recordatorios, la agenda preventiva, las encuestas y los seguimientos (`backend/app/workers/celery_app.py:53`). |
| C-05 | WhatsApp por la Cloud API oficial de Meta, directa y sin intermediarios, con plantillas aprobadas | Propuesta | Decidido | La Cloud API de Meta, con plantillas aprobadas (6.19-01, 6.19-02 y 6.19-07). **Deja de ser directa**: la coexistencia pide un socio de Meta (dicho a TIMU el 2026-11-22), y **TIMU eligió 360dialog el 2026-12-02**. Sigue siendo la Cloud API, por un socio oficial de Meta: desde el 2026-12-03 el envío va por 360dialog (`test_enviar_texto`, `backend/tests/test_integraciones.py`). |
| C-06 | Pagos con Wompi o PayU, con webhooks para la conciliación automática | Propuesta | Decidido | Wompi, con sus webhooks validados y la conciliación de lo pendiente (`backend/app/integrations/payments.py`). **PayU no está** (3-10). Se eligió Wompi el 2026-11-16 y el usuario lo confirmó el 2026-11-30: la promesa decía «o». |
| C-07 | Rutas optimizadas con Google OR-Tools y Google Maps Platform | Propuesta | Cumple | OR-Tools en el worker y la matriz de tiempos de Google (`backend/app/integrations/routing.py` y `mapas.py`). Con la clave de TIMU, la matriz fallaría (I-20). |
| C-08 | Contenedores Docker sobre un proveedor cloud (AWS o DigitalOcean), con respaldo automatizado | Propuesta | Parcial | Contenedores Docker, sí. Pero staging corre en Railway, el documento de costos recomienda Google Cloud y producción no existe (11-10); y el respaldo automatizado existe sin correr en ningún entorno desplegado (11-04). |
| C-09 | Repositorio de código y base de datos bajo control total de TIMU desde el primer día, sin bloqueo | Propuesta | Contradice | **No es verdad**: el repositorio y staging, con su base, están en cuentas del proveedor, y nadie de TIMU tiene acceso a ninguno (11-12 y 11-15; problema de diseño 15). Del traspaso del repositorio no se ha hablado con TIMU; que producción irá en una cuenta de nube suya, sí (informado por el usuario el 2026-11-30). |

## D. Implementación

**Auditado el 2026-11-29.**

| ID | Pide | Tipo | Veredicto | Evidencia y hallazgo |
| --- | --- | --- | --- | --- |
| D-01 | Fase 1: familias, mascotas y usuarios, cartera y pagos recurrentes, planes grupales, programación de servicios, estados, WhatsApp (mensajería base), autenticación y roles | Propuesta | Parcial | Los módulos de la fase existen, pero los pagos recurrentes no se pueden usar, porque ninguna pantalla guarda una tarjeta (9-05), y qué es un plan grupal está por decidir (6.3). |
| D-02 | Fase 2: rutas domiciliarias y su optimización, servicios preventivos, autorización preventiva, gestión clínica veterinaria, carnet digital y clínicas aliadas | Propuesta | Cumple | Los seis de la fase 2 de la [propuesta](../propuesta-timu-puntos-15-19.md) existen: rutas y su optimización, preventivos, la autorización preventiva (sin formulario, 6.9-01), lo clínico, el carnet y las clínicas aliadas. Lo que cumple cada uno, en su bloque. |
| D-03 | Fase 3: portal de usuarios, consulta de historia, autogestión de servicios, pagos en línea, encuestas, seguimiento post atención, segmentación y campañas | Propuesta | Cumple | Los ocho de la fase 3 de la [propuesta](../propuesta-timu-puntos-15-19.md) existen: portal, historia, autogestión, pagos en línea, encuestas, seguimiento, segmentos y campañas. |
| D-04 | Fase 4: dashboard gerencial, automatizaciones transversales adicionales, apoyo de IA en la atención comercial y virtual, migración final de datos, pruebas integradas y estabilización | Propuesta | Parcial | El dashboard, el motor de reglas, la IA y las pruebas integradas contra el stack existen. **La migración final de datos no** (Sección 10). |
| D-05 | Al cierre de cada fase, entrega funcional en un ambiente de pruebas, validación conjunta con TIMU y ajustes antes de pasar a producción | Propuesta | Parcial | El ambiente de pruebas existe: staging se despliega solo con cada empuje en verde ([despliegue de staging](../despliegue-staging.md)). **La validación conjunta con TIMU no se ha hecho**: la auditoría empezó para llegar a ella ([README](README.md)). TIMU tiene las credenciales de staging y no ha respondido nada (informado por el usuario el 2026-11-30). |

## E. Capacitación

**Auditado el 2026-11-29.**

| ID | Pide | Tipo | Veredicto | Evidencia y hallazgo |
| --- | --- | --- | --- | --- |
| E-01 | Cuatro sesiones de capacitación de dos horas, una al cierre de cada fase | Propuesta | Falta | No se ha hecho ninguna (informado por el usuario el 2026-11-30). Se harán cuando esté arreglado lo que encontró la auditoría y TIMU haya dado su visto bueno. |
| E-02 | Manual de usuario por perfil: administrador, comercial, operaciones y personal médico | Propuesta | Falta | Es un entregable pendiente: lo dicen la propia propuesta podada (`docs/propuesta-timu-puntos-15-19.md:9`) y [lo que falta en el código](../pendiente-en-el-codigo.md) (fila de la sección E). Tampoco hay ayuda dentro de la plataforma (13-02). |
| E-03 | Guías en video de los flujos principales | Propuesta | Falta | No se ha grabado ninguna (informado por el usuario el 2026-11-30). Va con las sesiones (E-01). |
| E-04 | Acompañamiento de dos semanas después de la puesta en producción de cada fase | Propuesta | Por decidir | Producción no existe todavía: se cumple o no al salir cada fase. Sigue así hasta que salga la primera (decidido con el usuario el 2026-11-30). |

## Modelo económico: lo que se da por incluido

**Auditado el 2026-11-29.**

| ID | Pide | Tipo | Veredicto | Evidencia y hallazgo |
| --- | --- | --- | --- | --- |
| M-01 | Integraciones incluidas en el precio: WhatsApp, pasarela de pago y calendario | Propuesta | Parcial | WhatsApp y la pasarela están construidas (9-01 y 9-05). **El calendario no**: está por decidir y no hay nada hecho (9-04). **TIMU decidió el 2026-12-04** las opciones A y C del calendario: unidad 67. |
| M-02 | Migración de información incluida en el precio | Propuesta | Falta | No hay nada construido, y el plan no se le ha dado a TIMU (Sección 10). |
| M-03 | Capacitación incluida en el precio | Propuesta | Falta | No hay sesiones (E-01), manual por perfil (E-02) ni videos (E-03), y el acompañamiento (E-04) espera a producción (decidido con el usuario el 2026-11-30). |

## Sección 18: el resultado esperado

**Auditado el 2026-11-29.**

| ID | Pide | Tipo | Veredicto | Evidencia y hallazgo |
| --- | --- | --- | --- | --- |
| R-01 | Una plataforma que permita recorrer el ciclo completo (captar, convertir, afiliar, gestionar, prevenir, atender, hacer seguimiento, medir y fidelizar) de forma integrada desde la primera fase (sección 18) | Propuesta | Parcial | 2-01 y 5-11: los componentes existen y comparten datos, eventos y reglas, pero cuatro problemas de diseño los dejan sin conectar (1, 3, 12 y 13). |

## Integraciones para TIMU

**Auditado el 2026-11-29.** Lo que dice que la plataforma ya hace se comprueba en el código. Lo que
dice que haremos es **Externo** si espera una cuenta, un acceso o una decisión de TIMU, y **Falta**
si ya no espera nada de ella.

| ID | Pide | Tipo | Veredicto | Evidencia y hallazgo |
| --- | --- | --- | --- | --- |
| I-01 | WhatsApp, lo que ya hace: avisos automáticos con plantillas aprobadas por Meta, de acceso al portal, bienvenida, cartera, preventivos, ruta del día, encuestas, orientación virtual y campañas | Propuesta | Cumple | Cada aviso tiene su plantilla declarada en el código, y el Inicio del administrador dice cuáles faltan en el catálogo (`test_cada_plantilla_que_envia_el_codigo_esta_declarada`, `backend/tests/test_comunicaciones.py:529`; [integraciones](../integraciones.md)). Ninguna está aprobada en Meta todavía, así que hoy no sale ninguno (I-10 e I-11). |
| I-02 | … respeta la regla de las 24 horas: fuera de ellas solo salen plantillas y dentro el equipo escribe libremente; si a un aviso le falta su plantilla aprobada, el enlace sale por correo | Propuesta | Parcial | La regla de las 24 horas, sí (`test_texto_libre_solo_dentro_de_la_ventana`, `backend/tests/test_comunicaciones.py:364`). **El respaldo por correo no es como se dijo**: los enlaces de acceso al portal y de completar la afiliación salen siempre por correo además de por WhatsApp, si la familia dio un correo, que es opcional (`backend/app/modules/afiliaciones/enlaces.py:28`). Los demás avisos (cartera, preventivos, ruta, encuestas) no tienen ningún respaldo si falta su plantilla. |
| I-03 | … el bot comercial hace preguntas guiadas (ciudad, peludos), registra al interesado en el embudo y lo pasa a un asesor cuando lo pide o la pregunta se sale del guion | Propuesta | Cumple | 6.11-01: el árbol con sus preguntas, el embudo y el paso a un asesor con lo capturado. |
| I-04 | … en la bandeja de conversaciones el equipo contesta desde la plataforma, y cada conversación queda en la ficha del interesado o de la familia | Propuesta | Contradice | 6.19-08: la respuesta del asesor se guarda sin la familia y no sale en su ficha (reproducido el 2026-11-27). |
| I-05 | … la familia responde la encuesta en el chat, el puntaje queda asociado al servicio y al profesional, y una calificación baja crea una tarea | Propuesta | Parcial | La respuesta por el chat y la tarea ante una calificación baja, sí (`test_respuesta_por_whatsapp`, `backend/tests/test_encuestas.py:238`; `test_calificacion_baja_crea_tarea_con_contexto`, `:145`). **El profesional no siempre**: en una consulta en la clínica la encuesta queda sin él (6.20-08). |
| I-06 | … el estado de cada mensaje por destinatario (enviado, entregado, leído o fallido), también en las campañas | Propuesta | Cumple | Por destinatario y sin retroceder (`test_estados_de_entrega_avanzan_sin_retroceder`, `backend/tests/test_comunicaciones.py:273`), y en las campañas (6.18-12). |
| I-07 | … quien escribe «BAJA», «STOP», «NO MÁS» o «DETENER» deja de recibir mensajes automáticos | Propuesta | Parcial | Las cuatro palabras, con y sin tilde (`PALABRAS_BAJA`, `backend/app/modules/comunicaciones/service.py:43`). Pero **la baja solo saca de los envíos masivos**: los avisos de la operación (mora, recordatorios, encuestas) le siguen llegando, y la prueba lo afirma así (`test_pedir_baja_excluye_de_envios_masivos`, `backend/tests/test_comunicaciones.py:386`). Puede ser lo correcto, pero no es lo que se le dijo. |
| I-08 | … comprueba la firma de Meta en cada mensaje que recibe, y los enlaces de un solo uso no quedan visibles en el historial | Propuesta | Cumple | Con 360dialog no hay firma para un cliente directo (respondido por 360dialog el 2026-12-02; aceptado por el usuario el 2026-12-03), y se le corrigió a TIMU el 2026-12-03, antes de cambiar el código: «la plataforma va a comprobar cada mensaje con una clave secreta que solo conocen 360dialog y la plataforma». **Es lo que hace desde ese día** (unidad 63): la cabecera `Authorization` que se le configura a 360dialog, comparada en tiempo constante, y sin ella se rechaza (`test_webhook_valida_la_cabecera_secreta_de_360dialog`, `backend/tests/test_comunicaciones.py`; `test_la_cabecera_secreta_del_webhook`, `backend/tests/test_integraciones.py`). Los enlaces de un solo uso no se ven (`test_el_equipo_no_lee_los_tokens_de_los_enlaces_de_un_solo_uso`, `backend/tests/test_comunicaciones.py`). |
| I-09 | … guarda el texto de lo que escribe la familia, y las fotos, los audios y los documentos quedan anotados (por ejemplo, «[imagen]») | Propuesta | Cumple | Se guarda el texto, y lo demás queda anotado con el tipo que da Meta, en inglés («[image]», «[audio]»), no «[imagen]» (6.19-03). Desde el 2026-12-05 (unidad 63e-1) la imagen, el audio, el video y el PDF además se guardan con su mensaje (`test_una_foto_que_llega_se_guarda_unida_a_su_mensaje`, `backend/tests/test_comunicaciones.py`); y se ven en línea en el panel (63e-2). |
| I-10 | WhatsApp, lo que hacemos: crear la aplicación de Meta y su usuario de sistema con la llave permanente, y configurar la dirección que recibe los mensajes y los estados de entrega | Propuesta | Externo | **Cambia con 360dialog** (elegido por TIMU el 2026-12-02): no hay aplicación de Meta ni usuario de sistema; TIMU genera la clave en su cuenta de 360dialog y nos la pasa, y nosotros configuramos el webhook por su API ([integraciones](../integraciones.md#360dialog-lo-verificado-el-2026-12-02)). Espera a que TIMU abra la cuenta, cuando el conector esté listo (unidad 63). **El conector está listo desde el 2026-12-05**, y los pasos para TIMU, en la sección 3.1 de [integraciones para TIMU](../integraciones-timu.md): falta que TIMU abra la cuenta y nos pase la clave. |
| I-11 | … preparar los textos de las plantillas y registrar cada una en Meta con su nombre y sus variables exactos | Propuesta | Externo | Pide el mismo acceso y los textos revisados por TIMU, que están en su lista de lo que tiene que entregar. No hay ninguna plantilla registrada ni aprobada (informado por el usuario el 2026-11-30). Desde el 2026-12-03 (unidad 63) la plataforma las registra por la API de 360dialog, con su nombre, sus variables y un ejemplo de cada una, y trae su estado (`test_crear_una_plantilla_en_meta`, `backend/tests/test_integraciones.py`): falta la conexión y los textos. |
| I-12 | … con la coexistencia (opción A), registrar en la plataforma lo que el equipo escribe desde la aplicación, y acordar con TIMU cuándo contesta el bot y cuándo una persona | Propuesta | Parcial | TIMU eligió la A el 2026-12-02. **Desde el 2026-12-03 (unidad 63)** la copia de lo que el equipo escribe desde la app (`smb_message_echoes`) queda en la conversación como mensaje saliente, una sola vez (`test_lo_escrito_desde_la_app_queda_en_la_conversacion`, `backend/tests/test_comunicaciones.py`), y la conversación pasa a un asesor, así que el bot calla (`test_si_el_equipo_escribe_desde_la_app_el_bot_calla`, `backend/tests/test_comercial.py`). Ese criterio es provisional (decidido con el usuario el 2026-12-03): **falta acordarlo con TIMU** ([pendientes externos](../pendientes-externos.md)). Una copia sin número (la persona usa un nombre de usuario de WhatsApp) no se registra. Con un solo número conectado (respuesta 61), la copia calla al bot en ese número, salvo a una familia, que allí no atiende el bot (`test_con_un_solo_numero_lo_escrito_desde_la_app_calla_alli_al_bot`, desde el 2026-12-05). |
| I-13 | … con las opciones B o C, mostrar en la plataforma las fotos, los audios y los documentos que envían las familias | Propuesta | Decidido | No aplica: TIMU eligió la A el 2026-12-02. Las fotos, los audios y los documentos se verán igual en la plataforma cuando esté el conector (problema de diseño 13, unidad 63), sin la urgencia que tenían con la B o la C. Se guardan y se ven en el panel desde el 2026-12-05 (63e). |
| I-14 | … probar de punta a punta: enviar, recibir, estados de entrega, bot comercial y bajas | Propuesta | Externo | Pide la cuenta de TIMU conectada: ninguna integración se ha probado contra el proveedor real ([integraciones](../integraciones.md)). |
| I-15 | Wompi sirve para la afiliación en línea con pago, el pago de cuotas y el alta de peludos desde el portal, el cobro automático de cuotas con la tarjeta guardada y la conciliación automática de cada pago | Propuesta | Parcial | Todo es verdad salvo el cobro automático con la tarjeta guardada, que solo existe en la API (9-05). |
| I-16 | … mientras no esté habilitado el cobro recurrente, la plataforma cobra con enlace de pago | Propuesta | Parcial | La familia paga una cuota desde el portal, con un enlace que la plataforma genera cuando ella lo pide (`backend/app/modules/portal/service.py:308`; `test_pago_en_linea_actualiza_y_da_comprobante`, `backend/tests/test_portal.py:301`). **Pero la plataforma no se lo manda**: los avisos de mora llevan el titular, el saldo y la fecha, sin enlace (`backend/app/modules/cartera/service.py:345`). |
| I-17 | … lo que hacemos: configurar las llaves y la dirección de los avisos, probar en el ambiente de pruebas (aprobado, rechazado, reintento, enlace vencido y cobro recurrente), pasar a producción y vigilar la conciliación de los primeros pagos | Propuesta | Externo | Pide las llaves de pruebas de Wompi: la prueba de punta a punta en el sandbox está pendiente ([integraciones](../integraciones.md)). Sin novedades de TIMU (informado por el usuario el 2026-11-30). |
| I-18 | El correo lleva los enlaces para activar o recuperar la cuenta del portal, el de completar la afiliación y los reportes programados con su Excel | Propuesta | Cumple | 9-03. |
| I-19 | … lo que hacemos: configurar la conexión y probar que los correos llegan a Gmail y a Outlook sin caer en spam | Propuesta | Externo | Pide la cuenta de envío de Workspace y los registros del dominio, de TIMU. No consta si los creó ni quién administra el dominio (informado por el usuario el 2026-11-30): se le pregunta. |
| I-20 | Google Maps ubica la dirección de cada familia y calcula los tiempos reales entre visitas para proponer el mejor orden de la ruta | Propuesta | Parcial | Las direcciones se ubican solas (`backend/app/integrations/geocodificacion.py`). **Los tiempos reales, no con la clave de TIMU**: la matriz usa la Distance Matrix API, que Google dejó como antigua y que esa clave no admite, así que las rutas caerían a la estimación en línea recta ([lo que falta en el código](../pendiente-en-el-codigo.md), fila 6.7). |
| I-21 | … la plataforma tiene un tope diario que impide pasar de unos US$ 250 al mes | Propuesta | Parcial | El tope existe para la matriz (`MAPS_TOPE_DIARIO`, 2.000 elementos al día, unos US$ 250 al mes), pero **la geocodificación no tiene ninguno** (misma fuente, fila del gasto de Maps). |
| I-22 | … lo que hacemos: crear y restringir la clave, ajustar el cálculo de tiempos a la Routes API y probar con direcciones reales de las familias | Propuesta | Falta | La clave la creó TIMU, restringida a Geocoding API y Routes API. Lo nuestro no está hecho: la matriz sigue en la API antigua y no se ha probado con direcciones reales (fila 6.7 de lo que falta en el código). |
| I-23 | La IA responde en el bot comercial dentro del guion aprobado y pasa a un asesor cuando la pregunta se sale de él; en la orientación virtual redacta un borrador que siempre revisa y aprueba un profesional | Propuesta | Cumple | 6.11 y 6.17, con su presupuesto y sus casos de evaluación (14-11). |
| I-24 | … lo que hacemos: adaptar la conexión a Gemini y probar los guiones y los borradores con sus casos de evaluación antes de activarlos | Propuesta | Parcial | Las versiones no se activan sin pasar sus casos (`test_no_se_activa_sin_pasar_la_evaluacion`, `backend/tests/test_ia.py:178`). **El conector de Gemini no está hecho**: sigue el de Claude ([pendientes externos](../pendientes-externos.md), IA). |
| I-25 | … un presupuesto mensual fijado: al agotarse, la plataforma sigue funcionando sin IA | Propuesta | Cumple | `test_limite_de_gasto_mensual`, `backend/tests/test_ia.py:119`; `test_administracion_cambia_el_tope_y_nunca_lo_quita`, `:136`. Lo de Gemini sin saldo es P-04. |
| I-26 | El mapa de las rutas en el panel, con Google Maps (decidido el 2026-11-21): una clave aparte restringida a timu.com.co y un límite diario de cargas en Google para no pasar de lo gratuito | Propuesta | Falta | El mapa no existe. De TIMU solo falta activar la API; lo demás es nuestro ([pendientes externos](../pendientes-externos.md), mapa de las rutas). |
| I-27 | … hoy la plataforma ya propone la secuencia de la ruta, y cada parada abre la navegación del celular | Propuesta | Cumple | «Cómo llegar» con las coordenadas que usó el optimizador (`frontend/src/features/rutas/ruta.ts:104`; `ruta.test.ts:127`; `RutasPage.test.tsx:137`). |
| I-28 | La plataforma tiene sus propios formularios (el registro en línea con pago, la afiliación asistida, la autorización de preventivos desde el portal, las encuestas y el alta de peludos), y todos llenan el perfil solos | Propuesta | Cumple | 9-02. |
| I-29 | Todas las cuentas quedan a nombre de TIMU: si algún día cambia de proveedor de desarrollo, solo tiene que retirarnos el acceso | Propuesta | Parcial | Las cuentas de los proveedores (Meta, Wompi, Google) las abre TIMU a su nombre. **El repositorio y staging, no** (11-12). |
| I-30 | La plataforma se publicará en timu.com.co, reemplazando la web actual, y configuramos nosotros las direcciones de ese dominio a las que avisan WhatsApp y Wompi | Propuesta | Externo | La portada ya existe (9-07). Falta producción y que TIMU cambie el dominio, después de la verificación de Meta. |

## Promesas fechadas

**Auditado el 2026-11-29**; las P-07 a P-19, de la respuesta a los documentos 03 y 04, el 2026-12-01.

De [lo que falta en el código](../pendiente-en-el-codigo.md), con la fecha en que se le dijeron.

| ID | Pide | Tipo | Veredicto | Evidencia y hallazgo |
| --- | --- | --- | --- | --- |
| P-01 | 2026-11-21: «estamos adaptando» la matriz de tiempos de Maps a la Routes API (repite I-22) | Propuesta | Falta | I-22. |
| P-02 | 2026-11-21: «el freno real lo ponemos nosotros» en el gasto de Maps: un tope diario en la plataforma y cuotas diarias en la consola de Google | Propuesta | Parcial | La plataforma topa la matriz de tiempos, pero **no la geocodificación**, y las cuotas diarias en la consola de Google no están puestas ([lo que falta en el código](../pendiente-en-el-codigo.md), fila del gasto de Maps). |
| P-03 | 2026-11-22: «el administrador de TIMU los va a poder ajustar desde la misma plataforma», los topes de gasto de Maps | Propuesta | Falta | El tope sigue siendo una variable de entorno (`MAPS_TOPE_DIARIO`, `backend/app/core/config.py:128`), y el de la geocodificación no existe. |
| P-04 | 2026-11-21: sin saldo de Gemini, «la IA se detiene pero la plataforma sigue funcionando sin ella» (con I-25) | Propuesta | Falta | El conector de Gemini no existe, y con él falta convertir su error de saldo en el mismo error que hoy deja seguir sin IA, y avisar a la administración (fila 6.11 y 6.17 de lo que falta en el código). Con Claude, al agotarse el presupuesto de la plataforma, sí sigue (I-25). |
| P-05 | 2026-11-22: «un tope mensual en Gemini» dentro de Google, el tope de gasto del proyecto | Propuesta | Externo | Se pone en el proyecto de Gemini de TIMU, cuando lo active en la capa de pago (misma fila). |
| P-06 | 2026-11-21: la clave de Maps del servidor se restringe por la IP de salida del servidor de producción | Propuesta | Externo | Espera a que se decida dónde va producción, y que su proveedor dé una IP de salida fija (fila de la sección D de lo que falta en el código). |
| P-07 | 2026-12-01: lo de la parte III del documento 03 que no estaba pedido, «sin costo adicional», acordando antes por escrito qué incluye cada uno | Propuesta | Falta | Diez procesos sin construir y sin acordar ([alcance adicional](../alcance-adicional.md)). |
| P-08 | 2026-12-01: la mora «como ustedes nos la confirmen», con la cancelación automática y la espera en días hábiles | Propuesta | Cumple | La mora de TIMU (respuestas 47 a 49) y la cancelación automática a los 30 días, desde el 2026-12-03 (unidad 17; 6.23-04). La espera, que TIMU confirmó obligatoria el 2026-12-04, desde el 2026-12-05 (unidad 64; 6.2-06): 24 horas hábiles después de confirmado el pago, con el calendario de festivos (`test_la_cobertura_vuelve_24_horas_habiles_despues_de_pagar`, `backend/tests/test_cartera.py`). |
| P-09 | 2026-12-01: revisar con TIMU el reparto de funciones «antes de seguir construyendo lo que le asigna trabajo a cada persona» | Propuesta | Falta | Unidad 59 (12-07 y 12-09). TIMU dijo quién hace cada función el 2026-12-02 (respuestas 50 y 51); falta construirlo antes de la 10, la 11, la 22, la 23 y la 35. |
| P-10 | 2026-12-01: agregar a la afiliación el color, las fechas y productos preventivos, la última vacuna, las enfermedades, los antecedentes, las observaciones y por qué medio supieron de TIMU | Propuesta | Falta | No los pregunta (6.12-06 y 6.13-01 a 6.13-05); la ficha no tiene dónde guardar el color ni los antecedentes. |
| P-11 | 2026-12-01: la bienvenida con la mascota, el pago, hasta cuándo queda cubierta, quién la atiende y sus próximos preventivos | Propuesta | Falta | Lleva el titular y los planes (`_bienvenida`, `afiliaciones/service.py`). |
| P-12 | 2026-12-01: la confirmación de una cita con fecha, rango horario, servicio, profesional y observaciones | Propuesta | Falta | No sale ninguna (6.5-13). |
| P-13 | 2026-12-01: los límites de Google, «en cuanto tengamos el rol Editor», con una captura de cada uno; y en la plataforma, el tope de rutas ajustable y los de direcciones y del mapa | Propuesta | Falta | Ninguno está puesto (P-02 y P-03). Los de Google esperan el rol; los de la plataforma, no. |
| P-14 | 2026-12-01: la segunda clave de Maps, solo para el mapa, con la dirección de pruebas mientras se prueba | Propuesta | Externo | Espera el rol Editor, y el mapa (I-26). |
| P-15 | 2026-12-01: avisar cuando la plataforma esté adaptada a Gemini, y probar antes que siga funcionando sin saldo | Propuesta | Falta | P-04. |
| P-16 | 2026-12-01: «vamos a construir la pantalla para guardar la tarjeta» | Propuesta | Falta | 9-05. |
| P-17 | 2026-12-01: corregir que quien cancela siga saliendo en la lista de preventivos del equipo | Propuesta | Cumple | Hecho el 2026-12-02 (unidad 4, 6.23-07): la bandeja deja fuera a quien cancela o se da de baja, y al peludo retirado, sin cancelar sus preventivos (`test_la_bandeja_deja_fuera_a_quien_se_va_y_al_peludo_retirado`, `backend/tests/test_preventivos.py`). |
| P-18 | 2026-12-01: preguntarle por escrito al proveedor de WhatsApp, antes de contratar, si acepta números de Colombia y qué incluye su plan | Propuesta | Cumple | Preguntado por correo a 360dialog el 2026-12-02 y respondido ese día: acepta números de Colombia en coexistencia, y el plan Regular incluye lo necesario y la verificación de la empresa por su medio ([integraciones](../integraciones.md#360dialog-lo-verificado-el-2026-12-02)). A TIMU se le contó el 2026-12-03. **El 2026-12-04 TIMU dijo que tiene dos números** (respuesta 54): en 360dialog la clave es por número y la suscripción por canal, así que con los dos son dos mensualidades; el 2026-12-03 se le dijo que el plan de US$ 59 alcanzaba, y se le corrige. |
| P-19 | 2026-12-01: los registros del dominio y la fecha, «cuando esté el servidor definitivo» | Propuesta | Externo | Espera la nube (respuesta 42). La nube la eligió TIMU el 2026-12-04: Google Cloud (respuesta 42). |
