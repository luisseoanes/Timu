# Bloque 8: técnicas y externas

Las obligaciones de las Secciones 2 a 5, 9, 10, 11 y 14 del [documento de
requerimientos](../documento-requerimientos-funcionales.md), una por fila, con el texto del
documento, en el orden en que se auditan: primero lo concreto (9, 10, 11 y 14), después los
principios (3 y 4) y al final lo que resume todo lo demás (5 y 2). Método, tipos, veredictos y
avance: [README](README.md); cómo se extrajeron, en su apartado «Cómo se extraen los bloques 7, 8
y el anexo». Las rutas de la evidencia son relativas a la raíz del repositorio.

## 9. Integraciones

**Auditado el 2026-11-29.** Toda la sección pide indicar algo: se audita que lo que se le dijo a
TIMU sea verdad en el código. Se le dijo en dos documentos:
- **La propuesta íntegra**, la que se le entregó. En el repositorio queda la versión podada
  ([propuesta](../propuesta-timu-puntos-15-19.md)), y la íntegra está en el historial
  (`git show 416796e:docs/propuesta-timu-puntos-15-19.md`). Cuentan su sección C (tecnología), su
  sección H (costos de terceros) y su modelo económico, que da como incluidas en el precio
  «Integraciones (WhatsApp, pasarela de pago, calendario)».
- **[Integraciones para TIMU](../integraciones-timu.md)**, el Word y el PDF de la reunión del
  2026-11-17, con su corrección del 22 de noviembre. Cada integración dice qué hace, qué tiene que
  hacer TIMU y cuánto cuesta; las que faltan, sus opciones y la recomendada.

**Lo que hay:** cinco integraciones construidas, cada una tras su cliente en
`backend/app/integrations/` y apagada sin su variable ([integraciones](../integraciones.md)):
WhatsApp, Wompi, el correo por SMTP, Google Maps y la IA. **Ninguna se ha probado todavía contra
el proveedor real**: las pruebas usan dobles. El calendario, las hojas de cálculo, los formularios
externos, las redes sociales y las demás herramientas están por decidir, y no hay nada construido.

| ID | Pide | Tipo | Veredicto | Evidencia y hallazgo |
| --- | --- | --- | --- | --- |
| 9-01 | Indicar la capacidad de integración con: WhatsApp | Propuesta | Parcial | Se le dijo la Cloud API oficial (`docs/propuesta-timu-puntos-15-19.md:81`) y, en el apartado 3.1 de integraciones, lo que hace la plataforma y las tres formas de conectar el número. Se auditó en 6.19: es verdad, **salvo que cada conversación de una familia quede en su ficha**, porque la respuesta del asesor no llega (6.19-03, Parcial, y 6.19-08, Contradice). La conexión directa deja de serlo si TIMU elige la coexistencia, que pide un socio de Meta (la corrección del 22 de noviembre). |
| 9-02 | … formularios | Propuesta | Cumple | El apartado 4.5 dice que la plataforma tiene sus formularios (el registro en línea con pago, la afiliación asistida, la autorización de preventivos desde el portal, las encuestas y el alta de peludos) y que llenan el perfil solos, y propone reemplazar los externos en vez de conectarlos. Es verdad: el registro y la afiliación crean la familia sin redigitar (6.12), y agendar un preventivo en el portal es su autorización (`agendar_desde_el_portal`, `backend/app/modules/preventivos/service.py:803`; si eso cuenta como el formulario de 6.9 está por decidir, 6.9-01). La entrada para formularios externos existe (`POST /formularios/familia`) y nadie la usa (problema de diseño 3). |
| 9-03 | … correo electrónico | Propuesta | Cumple | El apartado 3.3: Google Workspace por SMTP, para los enlaces del portal y de la afiliación y los reportes con su Excel. Es lo que hay (`backend/app/integrations/correo.py`; `test_correo_con_tls_y_adjunto`, `backend/tests/test_integraciones.py:362`; `test_recuperacion_con_enlace_de_un_solo_uso`, `backend/tests/test_auth.py:150`; `test_el_pago_deja_el_registro_pagado_y_envia_el_enlace`, `backend/tests/test_registro.py:208`; `test_reporte_semanal_por_correo`, `backend/tests/test_dashboard.py:347`). Las campañas no salen por correo (6.18-11). |
| 9-04 | … Google Calendar u otros calendarios | Propuesta | Cumple | El apartado 4.2 dice que la propuesta lo incluye y que falta decidir cómo, con tres opciones y la recomendada (un calendario al que el equipo se suscribe y la invitación en la confirmación). Es verdad que **no hay nada construido**. Que la propuesta lo dé como incluido en el precio es una promesa que se audita en el anexo. |
| 9-05 | … herramientas de pago | Propuesta | Parcial | Se le dijo «Wompi / PayU» (`docs/propuesta-timu-puntos-15-19.md:82`) y después se decidió Wompi (apartado 3.2), que es lo único que hay (`backend/app/integrations/payments.py`). El apartado 3.2 dice que sirve para la afiliación en línea, el pago de cuotas y el alta de peludos en el portal, la conciliación automática y **el cobro automático con la tarjeta guardada**. Lo último solo existe en la API: ninguna pantalla del panel ni del portal guarda una tarjeta, porque nada llama a `POST /cartera/medios-pago`, que pide un token que ninguna pantalla genera (`backend/app/modules/cartera/router.py:185`; `test_medio_de_pago_por_api_se_registra_y_se_revoca`, `backend/tests/test_cartera.py:680`). Es lo del problema de diseño 4. |
| 9-06 | … hojas de cálculo | Propuesta | Cumple | El apartado 4.4 recomienda exportar e importar archivos y lo deja por decidir; no dice que exista. Es verdad: se exportan el dashboard en CSV o Excel, la liquidación y los destinatarios de una campaña, y nada se importa. Ni las familias, ni la cartera, ni las encuestas se descargan (6.20-10). |
| 9-07 | … página web | Propuesta | Cumple | El apartado 4.3 deja por decidir la portada pública en timu.com.co. **Se construyó después** ([la portada pública](../portada-publica.md)): los planes del catálogo por ciudad, la afiliación en línea, la red de aliadas y el contacto, todo editable desde Administración. El documento de integraciones aún la da por decidir: hay que ponerlo al día. |
| 9-08 | … redes sociales, cuando técnicamente sea posible | Propuesta | Cumple | El apartado 4.6 recomienda registrar de qué red llega cada interesado, con enlaces marcados, y deja las otras dos opciones a lo que diga TIMU. Es verdad que no está hecho: cada interesado guarda su origen, pero la portada y el registro no leen ninguna marca de la red. |
| 9-09 | … APIs externas | Propuesta | Cumple | Se le dijo una API documentada con OpenAPI (`docs/propuesta-timu-puntos-15-19.md:77`), que existe (`backend/app/main.py:47`), y el apartado 4.7 recomienda una conexión estándar, con claves de acceso y avisos a otros sistemas, por decidir. Es verdad que no está hecha: la API solo admite la sesión de una persona. |
| 9-10 | … otras herramientas actualmente utilizadas por TIMU | Propuesta | Cumple | El apartado 4.7 pide primero el inventario de lo que TIMU usa y recomienda reemplazar lo que la plataforma ya hace. Nada construido, como se dice. |
| 9-11 | Indicar si las integraciones están incluidas, requieren costo adicional o requieren desarrollo | Propuesta | Parcial | **Se dijo de tres**: WhatsApp, la pasarela y el calendario van incluidos en el precio, con lo que cobran Meta y la pasarela aparte (propuesta íntegra, modelo económico y sección H), y la migración también. De Maps, la IA y el correo se dijo lo que cobra cada proveedor (apartados 3.3 a 3.5), no si su desarrollo va en el precio. **De las que están por decidir** (hojas, formularios, redes, otras herramientas) se dice cuánto desarrollo piden, pero no si va incluido o se cobra, y la propuesta cobra aparte «cualquier funcionalidad adicional no contemplada». |

**Lo que hay que decidir:**
- 05: guardar la tarjeta desde el portal, o dejar de decirle a TIMU que hay cobro automático
  (con el problema de diseño 4).
- 11: decirle a TIMU, de cada integración por decidir, si su desarrollo va en el precio.
- 07: poner al día el documento de integraciones, que aún da la portada por decidir.

## 10. Migración de información

**Auditado el 2026-11-29.** Como la 9, pide indicar: se audita contra la propuesta íntegra y el
documento de integraciones.

**Lo que hay:**
- **La propuesta dice dos cosas**: que la migración va en el precio («Migración de información:
  Incluido en la implementación inicial», en su modelo económico) y que la «migración final de
  datos» es de la fase 4 (`docs/propuesta-timu-puntos-15-19.md:96`). El documento de integraciones
  la nombra como un beneficio de importar hojas de cálculo en Excel o CSV (apartado 4.4) y de
  reemplazar las herramientas externas (4.7), las dos por decidir.
- **No hay nada construido**: ningún script ni pantalla importa datos de TIMU
  (`backend/scripts/` solo siembra catálogos y datos de demostración). Lo que falta está en [lo
  que falta en el código](../pendiente-en-el-codigo.md): el mapeo campo a campo, dos corridas de
  prueba con los conteos cuadrados y un plan de reversa, pendientes de que TIMU entregue sus datos.
  Nada de eso se le dijo a TIMU.

| ID | Pide | Tipo | Veredicto | Evidencia y hallazgo |
| --- | --- | --- | --- | --- |
| 10-01 | Indicar: si puede realizar migración de datos | Propuesta | Cumple | Sí, incluida y en la fase 4 (propuesta íntegra, modelo económico; `docs/propuesta-timu-puntos-15-19.md:96`). Lo prometido se audita en el anexo: hoy no hay nada construido. |
| 10-02 | … qué formatos soporta | Propuesta | Parcial | Solo de pasada: «exportar e importar archivos (Excel o CSV)», como opción por decidir de las hojas de cálculo (`docs/integraciones-timu.md:439`). No dice qué pasa con lo que no está en una hoja: la plataforma externa de las tareas de cobro (6.2) o el programa en que lleven hoy la historia clínica (pregunta de la cuarta tanda). |
| 10-03 | … qué información puede migrarse | Propuesta | Falta | No se dijo: ni familias, ni mascotas, ni contratos, ni cartera, ni historia clínica, ni preventivos. Y una parte no tendría dónde entrar sin cambiar la plataforma: lo que la mascota recibió antes de afiliarse no tiene cómo registrarse (problema de diseño 3), así que el historial preventivo de las familias de hoy no se puede migrar por la plataforma. |
| 10-04 | … qué proceso utilizará | Propuesta | Falta | No se dijo. El proceso existe solo como nota interna ([lo que falta en el código](../pendiente-en-el-codigo.md), fila de la Sección 10). |
| 10-05 | … qué costo tiene | Propuesta | Cumple | «Incluido en la implementación inicial» (propuesta íntegra, modelo económico). |
| 10-06 | … cómo garantiza integridad de la información | Propuesta | Falta | No se dijo. Lo que la garantizaría ya existe en parte (la base rechaza un dato que rompe sus reglas: catálogos, estados, únicos, [estándares de calidad](../estandares-calidad.md)) y en parte es la nota interna (los conteos cuadrados y la reversa), pero a TIMU no se le explicó. |

**Lo que hay que decidir:**
- 02 a 04 y 06: escribirle a TIMU el plan de migración (qué datos, de qué fuentes y formatos, con
  qué proceso y cómo se comprueba), y pedirle el inventario de lo que usa hoy, que ya está en su
  lista de pendientes.
- 03: cómo entra lo preventivo que la mascota recibió antes de afiliarse (con el problema de
  diseño 3), antes de migrar.

## 11. Seguridad y propiedad de los datos

| ID | Pide | Tipo | Veredicto | Evidencia y hallazgo |
| --- | --- | --- | --- | --- |
| 11-01 | Especificar: sistema de autenticación | Propuesta | Sin auditar | |
| 11-02 | … roles y permisos | Propuesta | Sin auditar | |
| 11-03 | … control de acceso | Propuesta | Sin auditar | |
| 11-04 | … copias de seguridad | Propuesta | Sin auditar | |
| 11-05 | … recuperación de información | Propuesta | Sin auditar | |
| 11-06 | … protección de datos | Propuesta | Sin auditar | |
| 11-07 | … registro de actividad | Propuesta | Sin auditar | |
| 11-08 | … seguridad de la información | Propuesta | Sin auditar | |
| 11-09 | … disponibilidad del sistema | Propuesta | Sin auditar | |
| 11-10 | … infraestructura utilizada | Propuesta | Sin auditar | |
| 11-11 | … ubicación del almacenamiento cuando sea relevante | Propuesta | Sin auditar | |
| 11-12 | Los datos generados y almacenados por TIMU permanecen bajo control de TIMU | Exige | Sin auditar | |
| 11-13 | Indicar: cómo se exportan los datos | Propuesta | Sin auditar | |
| 11-14 | … en qué formatos | Propuesta | Sin auditar | |
| 11-15 | … qué sucede con la información si termina la relación contractual | Propuesta | Sin auditar | |
| 11-16 | … si existe algún costo de migración o exportación | Propuesta | Sin auditar | |
| 11-17 | … qué información puede ser recuperada | Propuesta | Sin auditar | |

## 14. Escalabilidad futura

| ID | Pide | Tipo | Veredicto | Evidencia y hallazgo |
| --- | --- | --- | --- | --- |
| 14-01 | Permitir incorporar posteriormente funcionalidades adicionales | Exige | Sin auditar | |
| 14-02 | Podría contemplarse: PWA para familias | Opcional | Sin auditar | |
| 14-03 | … portal de usuarios | Opcional | Sin auditar | |
| 14-04 | … autogestión de servicios | Opcional | Sin auditar | |
| 14-05 | … consulta de historia | Opcional | Sin auditar | |
| 14-06 | … carnet digital | Opcional | Sin auditar | |
| 14-07 | … pagos | Opcional | Sin auditar | |
| 14-08 | … nuevos módulos comerciales | Opcional | Sin auditar | |
| 14-09 | … nuevas integraciones | Opcional | Sin auditar | |
| 14-10 | … nuevas automatizaciones | Opcional | Sin auditar | |
| 14-11 | … inteligencia artificial como herramienta de apoyo | Opcional | Sin auditar | |
| 14-12 | … nuevos servicios y productos | Opcional | Sin auditar | |
| 14-13 | Evitar una arquitectura que impida su incorporación futura | Exige | Sin auditar | |

## 3. Principio de escalabilidad

| ID | Pide | Tipo | Veredicto | Evidencia y hallazgo |
| --- | --- | --- | --- | --- |
| 3-01 | La solución es: modular | Exige | Sin auditar | |
| 3-02 | … escalable | Exige | Sin auditar | |
| 3-03 | … preparada para crecimiento futuro | Exige | Sin auditar | |
| 3-04 | Incorporar posteriormente, sin reemplazar la estructura base: nuevas funcionalidades | Exige | Sin auditar | |
| 3-05 | … nuevos módulos | Exige | Sin auditar | |
| 3-06 | … nuevas automatizaciones | Exige | Sin auditar | |
| 3-07 | … nuevas integraciones | Exige | Sin auditar | |
| 3-08 | Indicar: qué funcionalidades están contempladas en la propuesta inicial | Propuesta | Sin auditar | |
| 3-09 | … qué funcionalidades pueden incorporarse posteriormente | Propuesta | Sin auditar | |
| 3-10 | … qué integraciones soporta actualmente | Propuesta | Sin auditar | |
| 3-11 | … qué arquitectura o tecnología utiliza | Propuesta | Sin auditar | |
| 3-12 | … qué posibilidades de ampliación ofrece | Propuesta | Sin auditar | |
| 3-13 | … qué costos podrían generarse por futuras ampliaciones | Propuesta | Sin auditar | |
| 3-14 | … qué elementos quedan bajo propiedad o control de TIMU | Propuesta | Sin auditar | |

## 4. Principio de solución

| ID | Pide | Tipo | Veredicto | Evidencia y hallazgo |
| --- | --- | --- | --- | --- |
| 4-01 | Garantizar, en la medida técnicamente aplicable: escalabilidad | Exige | Sin auditar | |
| 4-02 | … seguridad | Exige | Sin auditar | |
| 4-03 | … disponibilidad | Exige | Sin auditar | |
| 4-04 | … integridad de la información | Exige | Sin auditar | |
| 4-05 | … trazabilidad | Exige | Sin auditar | |
| 4-06 | … interoperabilidad | Exige | Sin auditar | |
| 4-07 | … facilidad de uso | Exige | Sin auditar | |
| 4-08 | … capacidad de integración | Exige | Sin auditar | |
| 4-09 | … sostenibilidad tecnológica | Exige | Sin auditar | |
| 4-10 | Indicar claramente cómo propone resolver cada necesidad planteada | Propuesta | Sin auditar | |

## 5. Estructura general esperada

| ID | Pide | Tipo | Veredicto | Evidencia y hallazgo |
| --- | --- | --- | --- | --- |
| 5-01 | Contemplar inicialmente: gestión de familias, usuarios y mascotas | Exige | Sin auditar | |
| 5-02 | … gestión de planes y cartera | Exige | Sin auditar | |
| 5-03 | … gestión comercial y adquisición de usuarios | Exige | Sin auditar | |
| 5-04 | … programación y operación de servicios | Exige | Sin auditar | |
| 5-05 | … gestión de rutas y servicios preventivos | Exige | Sin auditar | |
| 5-06 | … gestión clínica veterinaria | Exige | Sin auditar | |
| 5-07 | … comunicaciones y automatizaciones | Exige | Sin auditar | |
| 5-08 | … seguimiento de experiencia y postatención | Exige | Sin auditar | |
| 5-09 | … dashboard e información gerencial | Exige | Sin auditar | |
| 5-10 | … integraciones con herramientas externas | Exige | Sin auditar | |
| 5-11 | Los componentes están interconectados, sin que un módulo opere como una herramienta aislada | Exige | Sin auditar | |

## 2. Objetivo general

| ID | Pide | Tipo | Veredicto | Evidencia y hallazgo |
| --- | --- | --- | --- | --- |
| 2-01 | Centralizar, gestionar y automatizar los procesos comerciales, administrativos, operativos y de acompañamiento, integrando la información de familias, mascotas, planes, servicios, pagos, atención veterinaria, comunicaciones y seguimiento | Exige | Sin auditar | |
| 2-02 | Contribuir a: reducir procesos manuales y reprocesos | Exige | Sin auditar | |
| 2-03 | … disminuir la duplicidad de digitación | Exige | Sin auditar | |
| 2-04 | … mejorar la trazabilidad de los procesos | Exige | Sin auditar | |
| 2-05 | … facilitar la delegación de funciones | Exige | Sin auditar | |
| 2-06 | … mejorar la gestión comercial | Exige | Sin auditar | |
| 2-07 | … automatizar comunicaciones y recordatorios | Exige | Sin auditar | |
| 2-08 | … optimizar la programación de servicios domiciliarios | Exige | Sin auditar | |
| 2-09 | … fortalecer el seguimiento preventivo | Exige | Sin auditar | |
| 2-10 | … mejorar la experiencia de las familias | Exige | Sin auditar | |
| 2-11 | … generar información para la toma de decisiones | Exige | Sin auditar | |
| 2-12 | … preparar a TIMU para una mayor escala operativa | Exige | Sin auditar | |
