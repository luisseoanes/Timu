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
| 9-01 | Indicar la capacidad de integración con: WhatsApp | Propuesta | Parcial | Se le dijo la Cloud API oficial (`docs/propuesta-timu-puntos-15-19.md:84`) y, en el apartado 3.1 de integraciones, lo que hace la plataforma y las tres formas de conectar el número. Se auditó en 6.19: es verdad, **salvo que cada conversación de una familia quede en su ficha**, porque la respuesta del asesor no llega (6.19-03, Parcial, y 6.19-08, Contradice). La conexión directa deja de serlo con la coexistencia, que pide un socio de Meta (la corrección del 22 de noviembre): TIMU eligió 360dialog el 2026-12-02. La 3.1 se reescribió el 2026-12-05 con 360dialog y el número único de TIMU (respuesta 61), comprobando cada afirmación contra el código. |
| 9-02 | … formularios | Propuesta | Cumple | El apartado 4.5 dice que la plataforma tiene sus formularios (el registro en línea con pago, la afiliación asistida, la autorización de preventivos desde el portal, las encuestas y el alta de peludos) y que llenan el perfil solos, y propone reemplazar los externos en vez de conectarlos. Es verdad: el registro y la afiliación crean la familia sin redigitar (6.12), y agendar un preventivo en el portal es su autorización (`agendar_desde_el_portal`, `backend/app/modules/preventivos/service.py:864`; si eso cuenta como el formulario de 6.9 está por decidir, 6.9-01). La entrada pública para formularios externos, que nadie usaba, se retiró el 2026-11-30 (problema de diseño 3). |
| 9-03 | … correo electrónico | Propuesta | Cumple | El apartado 3.3: Google Workspace por SMTP, para los enlaces del portal y de la afiliación y los reportes con su Excel. Es lo que hay (`backend/app/integrations/correo.py`; `test_correo_con_tls_y_adjunto`, `backend/tests/test_integraciones.py:562`; `test_recuperacion_con_enlace_de_un_solo_uso`, `backend/tests/test_auth.py:153`; `test_el_pago_deja_el_registro_pagado_y_envia_el_enlace`, `backend/tests/test_registro.py:250`; `test_reporte_semanal_por_correo`, `backend/tests/test_dashboard.py:409`). Las campañas no salen por correo (6.18-11). |
| 9-04 | … Google Calendar u otros calendarios | Propuesta | Cumple | El apartado 4.2 de [integraciones para TIMU](../integraciones-timu.md) dice que la propuesta lo incluye y que falta decidir cómo, con tres opciones y la recomendada (un calendario al que el equipo se suscribe y la invitación en la confirmación). Es verdad que **no hay nada construido**. Que la propuesta lo dé como incluido en el precio es una promesa que se audita en el anexo. **TIMU decidió el 2026-12-04** las opciones A y C (respuesta 46): unidad 67. |
| 9-05 | … herramientas de pago | Propuesta | Parcial | Se le dijo «Wompi / PayU» (`docs/propuesta-timu-puntos-15-19.md:85`) y después se decidió Wompi (apartado 3.2), que es lo único que hay (`backend/app/integrations/payments.py`). El apartado 3.2 dice que sirve para la afiliación en línea, el pago de cuotas y el alta de peludos en el portal, la conciliación automática y **el cobro automático con la tarjeta guardada**. Lo último solo existe en la API: ninguna pantalla del panel ni del portal guarda una tarjeta, porque nada llama a `POST /cartera/medios-pago`, que pide un token que ninguna pantalla genera (`backend/app/modules/cartera/router.py:208`; `test_medio_de_pago_por_api_se_registra_y_se_revoca`, `backend/tests/test_cartera.py:1170`). Es lo del problema de diseño 4. **Corregido el 2026-12-23**, la API pedía los tokens de aceptación por una ruta que Wompi anuncia retirada desde el 31 de octubre de 2026, y mandaba solo uno de los dos que hoy exige para guardar una tarjeta (`test_tokens_de_aceptacion_con_la_llave_publica_en_la_cabecera` y `test_crear_fuente_de_pago_con_la_llave_privada`, `backend/tests/test_integraciones.py`). Sin probar contra Wompi real, porque nuestro usuario aún no abre el comercio de TIMU (2026-12-24). |
| 9-06 | … hojas de cálculo | Propuesta | Cumple | El apartado 4.4 de [integraciones para TIMU](../integraciones-timu.md) recomienda exportar e importar archivos y lo deja por decidir; no dice que exista. Es verdad: se exportan el dashboard en CSV o Excel, la liquidación y los destinatarios de una campaña, y nada se importa. Ni las familias, ni la cartera, ni las encuestas se descargan (6.20-10). **TIMU decidió el 2026-12-04** la opción A (respuesta 46). |
| 9-07 | … página web | Propuesta | Cumple | El apartado 4.3 deja por decidir la portada pública en timu.com.co. **Se construyó después** ([la portada pública](../portada-publica.md)): los planes del catálogo por ciudad, la afiliación en línea, la red de aliadas y el contacto, todo editable desde Administración. **TIMU eligió la opción A el 2026-12-14** (cambiar el dominio cuando la portada esté lista y revisada, [lo que respondió](respuestas-de-timu.md#la-58-de-vuelta-el-dominio-y-la-portada-recibidos-el-2026-12-14)), y el documento de integraciones ya lo dice. La composición de staging no es la definitiva, porque el diseño lo entrega una diseñadora ([pendientes externos](../pendientes-externos.md)). |
| 9-08 | … redes sociales, cuando técnicamente sea posible | Propuesta | Cumple | El apartado 4.6 de [integraciones para TIMU](../integraciones-timu.md) recomienda registrar de qué red llega cada interesado, con enlaces marcados, y deja las otras dos opciones a lo que diga TIMU. Es verdad que no está hecho: cada interesado guarda su origen, pero la portada y el registro no leen ninguna marca de la red. **TIMU decidió el 2026-12-04** las opciones A y C (respuesta 46): el origen en la unidad 45 y los formularios de anuncios en la 68. |
| 9-09 | … APIs externas | Propuesta | Cumple | Se le dijo una API documentada con OpenAPI (`docs/propuesta-timu-puntos-15-19.md:80`), que existe (`backend/app/main.py:47`), y el apartado 4.7 recomienda una conexión estándar, con claves de acceso y avisos a otros sistemas, por decidir. Es verdad que no está hecha: la API solo admite la sesión de una persona. |
| 9-10 | … otras herramientas actualmente utilizadas por TIMU | Propuesta | Cumple | El apartado 4.7 de [integraciones para TIMU](../integraciones-timu.md) pide primero el inventario de lo que TIMU usa y recomienda reemplazar lo que la plataforma ya hace. Nada construido, como se dice. El inventario llegó el 2026-11-30: Notarius, Alegra, Excel, Google Forms, WhatsApp, Drive y una plataforma contable propia ([documento 03](respuestas-de-timu.md), IV.4). **TIMU decidió el 2026-12-04** C y A, y B solo si una herramienta crítica lo justifica (respuesta 46); la conexión estándar es la unidad 69. Lo que reemplaza y lo que sigue, en la respuesta 56. |
| 9-11 | Indicar si las integraciones están incluidas, requieren costo adicional o requieren desarrollo | Propuesta | Parcial | **Se dijo de tres**: WhatsApp, la pasarela y el calendario van incluidos en el precio, con lo que cobran Meta y la pasarela aparte (propuesta íntegra, modelo económico y sección H), y la migración también. De Maps, la IA y el correo se dijo lo que cobra cada proveedor (apartados 3.3 a 3.5), no si su desarrollo va en el precio. **De las que están por decidir** (hojas, formularios, redes, otras herramientas) se dice cuánto desarrollo piden, pero no si va incluido o se cobra, y la propuesta cobra aparte «cualquier funcionalidad adicional no contemplada». |

**Lo que hay que decidir:**
- 05: guardar la tarjeta desde el portal, o dejar de decirle a TIMU que hay cobro automático
  (con el problema de diseño 4).
- 11: decirle a TIMU, de cada integración por decidir, si su desarrollo va en el precio.
- ~~07: poner al día el documento de integraciones, que aún da la portada por decidir.~~ Hecho el
  2026-12-14, con la opción A que eligió TIMU.

## 10. Migración de información

**Auditado el 2026-11-29.** Como la 9, pide indicar: se audita contra la propuesta íntegra y el
documento de integraciones.

**Lo que hay:**
- **La propuesta dice dos cosas**: que la migración va en el precio («Migración de información:
  Incluido en la implementación inicial», en su modelo económico) y que la «migración final de
  datos» es de la fase 4 (`docs/propuesta-timu-puntos-15-19.md:99`). El documento de integraciones
  la nombra como un beneficio de importar hojas de cálculo en Excel o CSV (apartado 4.4) y de
  reemplazar las herramientas externas (4.7), las dos por decidir.
- **No hay nada construido**: ningún script ni pantalla importa datos de TIMU
  (`backend/scripts/` solo siembra catálogos y datos de demostración). Lo que falta está en [lo
  que falta en el código](../pendiente-en-el-codigo.md): el mapeo campo a campo, dos corridas de
  prueba con los conteos cuadrados y un plan de reversa, pendientes de que TIMU entregue sus datos.
  Nada de eso se le dijo a TIMU.

| ID | Pide | Tipo | Veredicto | Evidencia y hallazgo |
| --- | --- | --- | --- | --- |
| 10-01 | Indicar: si puede realizar migración de datos | Propuesta | Cumple | Sí, incluida y en la fase 4 (propuesta íntegra, modelo económico; `docs/propuesta-timu-puntos-15-19.md:99`). Lo prometido se audita en el anexo: hoy no hay nada construido. |
| 10-02 | … qué formatos soporta | Propuesta | Parcial | Solo de pasada: «exportar e importar archivos (Excel o CSV)», como opción por decidir de las hojas de cálculo (`docs/integraciones-timu.md:418`). No dice qué pasa con lo que no está en una hoja: la plataforma externa de las tareas de cobro (6.2) o el programa en que lleven hoy la historia clínica (pregunta de la cuarta tanda). TIMU dice dónde está cada dato, sin decir qué se migra ([documento 03](respuestas-de-timu.md), IV.4 y IV.5): la historia clínica y las mensualidades, en Notarius. |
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

**Auditado el 2026-11-29.** Salvo 11-12, todo pide especificar o indicar: se audita contra lo que se
le entregó a TIMU. Además de la propuesta íntegra y del documento de integraciones, aquí cuenta la
[estimación de costos de infraestructura](../costos-infraestructura.md), que se le entregó en PDF
el 2026-11-10 y compara tres nubes. Cuando algo existe en el código pero no se le dijo, la fila es
Falta y dice qué basta con contarle.

**Lo que hay:**
- **La propuesta especifica muy poco**: «autenticación y roles» en la fase 1, «contenedores Docker
  sobre proveedor cloud (AWS o DigitalOcean), con respaldo automatizado» y «repositorio de código y
  base de datos bajo control total de TIMU desde el primer día — sin bloqueo»
  (`docs/propuesta-timu-puntos-15-19.md:87` y `:88`). El documento de integraciones añade que todas
  las cuentas de terceros quedan a nombre de TIMU (`docs/integraciones-timu.md:21`) y dos medidas
  de seguridad de WhatsApp (`docs/integraciones-timu.md:75`). El de costos describe la infraestructura de cada alternativa,
  su región y lo que da en respaldos y alta disponibilidad.
- **En el código hay bastante más, probado**: la sesión con cookies httpOnly y renovación que rota
  (`test_renovar_rota_el_refresh_token`, `backend/tests/test_auth.py:58`;
  `test_reusar_refresh_rotado_revoca_todas_las_sesiones`, `:67`), los perfiles cerrados en la API y
  en la base (Sección 12), la auditoría que escribe la base en cada cambio
  (`test_cada_tabla_auditable_e_inmutable_tiene_su_trigger`, `backend/tests/test_persistencia.py:680`),
  la supresión de datos de la Ley 1581 (`test_anonimizar_no_deja_datos_personales`,
  `backend/tests/test_familias.py:831`), las cabeceras de seguridad (`test_encabezados_de_seguridad`,
  `backend/tests/test_base_tecnica.py:263`), la auditoría de vulnerabilidades del CI
  (`.github/workflows/ci.yml:139`), y un respaldo diario con su restauración, que el CI prueba en
  cada empuje (`infra/respaldos/README.md`; `.github/workflows/ci.yml:332`).
- **Producción no existe todavía, y el respaldo no corre en ningún entorno desplegado**: staging no
  tiene el servicio de respaldos ([despliegue de staging](../despliegue-staging.md)).
- **El repositorio y staging están en cuentas del proveedor, no de TIMU**: el código, en una cuenta
  de GitHub del proveedor, y staging, con su base y su almacenamiento, en un workspace de Railway del
  proveedor (`docs/despliegue-staging.md:3` y `:20`). La propuesta dijo «bajo control total de TIMU
  desde el primer día».

| ID | Pide | Tipo | Veredicto | Evidencia y hallazgo |
| --- | --- | --- | --- | --- |
| 11-01 | Especificar: sistema de autenticación | Propuesta | Falta | Solo se nombra («autenticación y roles», fase 1). Hay sesión con cookies httpOnly, renovación que rota y revoca, ingreso de la familia con un código por WhatsApp y enlaces de un solo uso (arriba): basta con contarlo. |
| 11-02 | … roles y permisos | Propuesta | Falta | Solo se nombra. Están los perfiles cerrados en tres capas (Sección 12) y su descripción en [perfiles y permisos](../perfiles-y-permisos.md). |
| 11-03 | … control de acceso | Propuesta | Falta | No se especificó. Es lo mismo que 02, más el filtro por fila de la base (RLS). |
| 11-04 | … copias de seguridad | Propuesta | Parcial | En una línea: «con respaldo automatizado», y los respaldos en el costo de cada nube. No se dijo cada cuánto, dónde ni por cuánto tiempo. Existe y se prueba, solo de la base: un `pg_dump` diario a almacenamiento S3 con su suma de control, 7 días de copias locales (`infra/respaldos/README.md`). **Pero no corre en ningún entorno desplegado**: staging no lo tiene, y producción no existe. |
| 11-05 | … recuperación de información | Propuesta | Parcial | Solo de pasada: que Railway no da recuperación a un punto en el tiempo como Cloud SQL o RDS (`docs/costos-infraestructura.md:120`). La restauración existe y se prueba en una base nueva, comparando filas, permisos y políticas con el origen (`.github/workflows/ci.yml:332`). |
| 11-06 | … protección de datos | Propuesta | Parcial | Solo de pasada: la Ley 1581 para elegir la capa de pago de Gemini y para descartar la sincronización con Google Sheets (`docs/integraciones-timu.md:239` y `:440`). No se dijo cómo se protegen los datos personales y clínicos: quién ve la historia, qué ve la aliada, la supresión de datos o las direcciones firmadas de los archivos. |
| 11-07 | … registro de actividad | Propuesta | Falta | No se especificó. La base audita cada cambio con quién, cuándo y el antes y el después, y cada petición lleva su identificador en los registros. Solo se ve el Historial de la ficha de la familia (problema de diseño 7). |
| 11-08 | … seguridad de la información | Propuesta | Parcial | Solo lo de WhatsApp (la firma de Meta y los enlaces de un solo uso, `docs/integraciones-timu.md:75`) y cómo compartir los accesos. Ni las cabeceras de seguridad, ni los límites de peticiones, ni la auditoría de vulnerabilidades. |
| 11-09 | … disponibilidad del sistema | Propuesta | Parcial | El documento de costos dice qué alternativa da alta disponibilidad y que la base pequeña de Google Cloud no tiene acuerdo de nivel de servicio (`docs/costos-infraestructura.md:50` y `:99`), y el soporte promete «prioridad inmediata para caídas» (propuesta íntegra, sección F). No hay un compromiso de disponibilidad ni cómo se mide. **El objetivo lo dio TIMU el 2026-12-04** (respuesta 45): 24/7 y de vuelta en 2 a 3 horas como máximo. |
| 11-10 | … infraestructura utilizada | Propuesta | Cumple | La propuesta dijo Docker sobre AWS o DigitalOcean, y el [documento de costos](../costos-infraestructura.md), después, compara AWS, Google Cloud (la recomendada) y Railway con cada componente del stack, que es el que hay. **Falta que TIMU elija**, y la propuesta nombra un proveedor (DigitalOcean) que ya no se considera: el anexo lo recoge. |
| 11-11 | … ubicación del almacenamiento cuando sea relevante | Propuesta | Cumple | Que ningún proveedor tiene región en Colombia, la región de cada uno y lo que costaría São Paulo (`docs/costos-infraestructura.md:187`). No dice qué implica para la Ley 1581 guardar los datos fuera del país: es una pregunta legal para TIMU. |
| 11-12 | Los datos generados y almacenados por TIMU permanecen bajo control de TIMU | Exige | Parcial | **Técnicamente, sí**: el stack es portable (Docker, PostgreSQL, cualquier S3), la base se respalda y se restaura entera (los archivos no se respaldan: corregido el 2026-11-30, decía que los datos), y las cuentas de terceros quedan a nombre de TIMU (`docs/integraciones-timu.md:21`). **Pero hoy el código y staging están en cuentas del proveedor** (`docs/despliegue-staging.md:3` y `:20`), y dónde vivirá producción, y a nombre de quién, está por decidir. **Y el repositorio es público** (comprobado el 2026-11-30: `gh repo view` dice `PUBLIC` y responde sin sesión), así que cualquiera lee el código, esta auditoría, la propuesta y las claves de demostración de staging. No fue a propósito: el usuario pidió a su compañero, dueño de la cuenta, que lo haga privado. Una búsqueda de llaves conocidas en todo el historial no encontró ninguna; no es un escaneo completo. Comprobado también: los únicos colaboradores son los dos del equipo, y el workspace de Railway guarda proyectos ajenos a TIMU. Ningún entorno guarda datos reales (informado por el usuario el 2026-11-30). |
| 11-13 | Indicar: cómo se exportan los datos | Propuesta | Parcial | Solo como ventaja de una opción por decidir, exportar e importar archivos (`docs/integraciones-timu.md:424`). Hoy no se exporta nada de la operación desde el panel: solo el dashboard, la liquidación y los destinatarios de una campaña (9-06). El volcado del respaldo lo tiene la base entera, pero no se le dijo a TIMU. |
| 11-14 | … en qué formatos | Propuesta | Parcial | Excel o CSV, en esa misma opción (`docs/integraciones-timu.md:418`). |
| 11-15 | … qué sucede con la información si termina la relación contractual | Propuesta | Parcial | Se dijo que TIMU se queda con todo: la plataforma es suya, el repositorio y la base están bajo su control desde el primer día, y le basta con retirarnos el acceso (`docs/propuesta-timu-puntos-15-19.md:88`; `docs/integraciones-timu.md:21`). **Hoy no es verdad para el repositorio ni para staging**, que están en cuentas del proveedor (11-12). Que producción irá en una cuenta de nube de TIMU se le dijo; del repositorio no se ha hablado (informado por el usuario el 2026-11-30). |
| 11-16 | … si existe algún costo de migración o exportación | Propuesta | Falta | No se dijo. Se deduce de que no hay licencias y la plataforma es de TIMU, pero no está escrito. |
| 11-17 | … qué información puede ser recuperada | Propuesta | Falta | No se dijo. El respaldo es de la base entera; **los archivos del almacenamiento no se respaldan** (`infra/respaldos/respaldar.sh`, corregido el 2026-11-30: esta fila decía que sí), y a TIMU no se le explicó qué recupera ni hasta cuándo. |

**Lo que hay que decidir:**
- 12 y 15: pasar el repositorio a una cuenta de TIMU y montar producción en cuentas suyas, como se
  prometió, antes de que entren sus datos reales.
- 04 y 05: que el respaldo corra en staging y que producción lo tenga desde el primer día, con su
  frecuencia, su retención y una restauración probada.
- 01 a 03, 06 a 09, 13, 14, 16 y 17: un documento de seguridad y datos para TIMU que diga lo que
  ya hay. Lo de 13 y 14 necesita además construir la exportación.
- 11: la pregunta legal sobre guardar datos fuera de Colombia, para TIMU.

## 14. Escalabilidad futura

**Auditado el 2026-11-29.** Lo que «podría contemplarse» (02 a 12) es opcional: no tenerlo no
incumple, y se anota qué hay. La propuesta adelantó cinco de esas funciones a la primera fase
(portal, historia, carnet, pagos y autogestión); esa promesa se audita en el anexo.

**Lo que hay:**
- **Un dominio por carpeta y capas que una prueba vigila** (`backend/app/modules/`): `core` y
  `schemas` no importan ningún dominio, `integrations` solo la base, un dominio no usa el router de
  otro y ninguna dependencia nueva entre dominios puede cerrar un ciclo
  (`backend/tests/test_arquitectura.py:127`, `:141` y `:155`). Lo mismo en el panel
  (`frontend/src/test/arquitectura.test.ts`). Las dependencias que irían hacia arriba se invierten
  con un evento o inyectando la función ([estándares de calidad](../estandares-calidad.md)).
- **Lo que se ha ido añadiendo entró sin rehacer la base**: los cinco módulos que la propuesta
  adelantó, el perfil de la clínica aliada, la portada pública y la IA.

| ID | Pide | Tipo | Veredicto | Evidencia y hallazgo |
| --- | --- | --- | --- | --- |
| 14-01 | Permitir incorporar posteriormente funcionalidades adicionales | Exige | Cumple | Por dominios, con las capas y los ciclos vigilados (arriba), y probado en la práctica con lo que se añadió después. Es lo mismo que 3-04 y 14-13. |
| 14-02 | Podría contemplarse: PWA para familias | Opcional | Falta | No hay manifiesto ni service worker (13-08). El portal funciona en el navegador del celular. |
| 14-03 | … portal de usuarios | Opcional | Cumple | El portal de la familia: su plan, sus peludos, sus citas, sus pagos, su historia y su carnet (`backend/tests/test_portal.py`; [portal de familias](../portal-familias.md)). Entra solo el titular (6.1-03). |
| 14-04 | … autogestión de servicios | Opcional | Cumple | La familia agenda, reprograma y cancela dentro de las reglas, y solo lo que se autogestiona (`test_agenda_reprograma_y_cancela_dentro_de_las_reglas`, `backend/tests/test_portal.py:331`; `test_no_agenda_lo_que_no_es_autogestionable`, `:367`). Al agendar, el portal promete una confirmación por WhatsApp que no sale (6.5-13). |
| 14-05 | … consulta de historia | Opcional | Cumple | Solo lo firmado, sin las notas internas, con sus adjuntos (`test_historia_solo_lo_firmado_y_sin_notas_internas`, `backend/tests/test_portal.py:232`; `test_adjuntos_solo_de_su_historia_firmada`, `:899`). |
| 14-06 | … carnet digital | Opcional | Cumple | En el portal y verificable por un tercero con su código (`test_carnet_de_sus_mascotas`, `backend/tests/test_portal.py:260`; 6.15). Arrastra lo de 6.15-06: a un adulto recién afiliado lo dice vencido (problema de diseño 3). |
| 14-07 | … pagos | Opcional | Cumple | En línea por Wompi: la afiliación, el alta de peludos y las cuotas desde el portal, con su comprobante (`test_pago_en_linea_actualiza_y_da_comprobante`, `backend/tests/test_portal.py:627`). Sin probar aún contra Wompi real, y el cobro automático con tarjeta no se puede usar (9-05). |
| 14-08 | … nuevos módulos comerciales | Opcional | Cumple | No hay ninguno nuevo, y la estructura lo admite (01). |
| 14-09 | … nuevas integraciones | Opcional | Cumple | Cada integración va tras su cliente en `backend/app/integrations/`, que solo importa la base y se apaga sin su variable ([integraciones](../integraciones.md)). Una nueva es un cliente más; las por decidir están en 9. |
| 14-10 | … nuevas automatizaciones | Opcional | Cumple | Reglas nuevas sin desplegar, y momentos nuevos del motor con desarrollo (7-11). Lo que les falta hoy está en la Sección 7. |
| 14-11 | … inteligencia artificial como herramienta de apoyo | Opcional | Cumple | En el bot comercial, dentro del guion aprobado, y en los borradores de la orientación virtual, que siempre aprueba un médico, con un tope de gasto mensual que la administración cambia y nunca quita (`test_limite_de_gasto_mensual`, `backend/tests/test_ia.py:120`; `test_administracion_cambia_el_tope_y_nunca_lo_quita`, `:138`; `test_no_se_activa_sin_pasar_la_evaluacion`, `:181`). Hoy con Claude, y decidido pasar a Gemini. |
| 14-12 | … nuevos servicios y productos | Opcional | Parcial | Un plan nuevo lo crea la administración, con sus tarifas, beneficios y ciudades (6.3). **Un tipo de servicio nuevo, no**: está en el código, y la administración solo apaga los que hay o elige qué beneficio del plan gastan (6.5-15, problema de diseño 10). |
| 14-13 | Evitar una arquitectura que impida su incorporación futura | Exige | Cumple | La de 01. Lo que TIMU no puede hacer sola (un tipo de servicio, un momento del motor, un perfil) no lo impide la arquitectura: pide desarrollo (problema de diseño 10). |

**Lo que hay que decidir:**
- 12: que la administración pueda crear un tipo de servicio, con el problema de diseño 10.

## 3. Principio de escalabilidad

**Auditado el 2026-11-29.** Lo que exige (01 a 07) se audita contra la regla y la guarda que le da
[estándares de calidad](../estandares-calidad.md), y lo que pide indicar (08 a 14), contra la
propuesta íntegra.

**Lo que hay:**
- **Las guardas existen y fallan cuando deben.** Comprobado el 2026-11-29 con dos ficheros
  temporales, que no quedaron en el repositorio: uno en `app/core` que importaba un dominio, y uno
  en `comunicaciones` que importaba `cartera`, que depende de él. Fallaron
  `test_cada_capa_solo_importa_de_las_de_abajo` y
  `test_ninguna_dependencia_nueva_entre_dominios_cierra_un_ciclo`
  (`backend/tests/test_arquitectura.py:127` y `:155`); sin ellos, las ocho guardas de arquitectura
  y de escalabilidad vuelven a pasar.
- **La escalabilidad se mide**: índices en toda clave foránea y ningún listado ni tarea del beat
  que recorra entera una tabla que crece (`test_toda_llave_foranea_tiene_indice`,
  `backend/tests/test_persistencia.py:1238`; `test_los_caminos_calientes_no_recorren_tablas_enteras`,
  `backend/tests/test_persistencia.py:1393`), listados paginados con un máximo (`test_listado_rechaza_limite_excesivo`,
  `backend/tests/test_base_tecnica.py:356`), y una prueba de carga con el volumen a 12 meses: 5.000
  familias y 20 usuarios a la vez, con un p95 de 68 ms en su última corrida completa, del
  2026-11-16 ([prueba de carga](../prueba-de-carga.md)). El CI corre una versión reducida.

| ID | Pide | Tipo | Veredicto | Evidencia y hallazgo |
| --- | --- | --- | --- | --- |
| 3-01 | La solución es: modular | Exige | Cumple | Un dominio por carpeta, en el backend y en el panel, con las capas y los ciclos vigilados (comprobado, arriba; `frontend/src/test/arquitectura.test.ts`). |
| 3-02 | … escalable | Exige | Cumple | Las guardas de índices y de caminos calientes, la paginación, la API sin estado entre peticiones (los límites en Redis) y la prueba de carga a 12 meses (arriba). |
| 3-03 | … preparada para crecimiento futuro | Exige | Cumple | 14-01 y 14-13, con la prueba de carga del volumen proyectado. |
| 3-04 | Incorporar posteriormente, sin reemplazar la estructura base: nuevas funcionalidades | Exige | Cumple | 14-01: lo que se añadió después entró sin rehacer la base. |
| 3-05 | … nuevos módulos | Exige | Cumple | Un dominio nuevo es una carpeta en cada lado, su router y sus modelos, sin tocar la base; las aliadas, la portada y lo institucional entraron así. |
| 3-06 | … nuevas automatizaciones | Exige | Cumple | 7-11: reglas nuevas sin desplegar, y momentos nuevos con desarrollo. |
| 3-07 | … nuevas integraciones | Exige | Cumple | 14-09: cada una tras su cliente, sin que un dominio llame a un tercero por su cuenta. Falta el acceso para sistemas (claves de API y avisos salientes), que los estándares anotan como deuda. |
| 3-08 | Indicar: qué funcionalidades están contempladas en la propuesta inicial | Propuesta | Cumple | La tabla B, requisito por requisito, y el reparto por fases (`docs/propuesta-timu-puntos-15-19.md:39` y `:90`). Que cada una diga «Cumple» es una promesa que se audita en el anexo: de los 23 requisitos de la Sección 6, la auditoría no encontró ninguno que cumpla entero. |
| 3-09 | … qué funcionalidades pueden incorporarse posteriormente | Propuesta | Cumple | La PWA completa, nuevas integraciones y la IA ampliada (`docs/propuesta-timu-puntos-15-19.md:37`), y en el modelo económico, lo que se cotizaría aparte. |
| 3-10 | … qué integraciones soporta actualmente | Propuesta | Parcial | Se dijeron WhatsApp, «Wompi / PayU», Google Maps con OR-Tools y el calendario (`docs/propuesta-timu-puntos-15-19.md:80` a `:86`). **PayU no está** (se decidió Wompi) **y el calendario tampoco** (9-04). Lo demás es verdad (9). |
| 3-11 | … qué arquitectura o tecnología utiliza | Propuesta | Cumple | La sección C de la [propuesta](../propuesta-timu-puntos-15-19.md), y es el stack que hay: FastAPI, React con TypeScript, PostgreSQL, Celery con Redis y contenedores. El proveedor de nube que nombra ya no es el que se recomienda (11-10). |
| 3-12 | … qué posibilidades de ampliación ofrece | Propuesta | Cumple | La arquitectura modular para crecer sin reconstruir (`docs/propuesta-timu-puntos-15-19.md:37`), que es verdad (14-01). |
| 3-13 | … qué costos podrían generarse por futuras ampliaciones | Propuesta | Cumple | Que lo no contemplado se cotiza aparte, igual que el soporte después de los tres meses, y que los terceros cobran por uso (propuesta íntegra, modelo económico y secciones F y H); el [documento de costos](../costos-infraestructura.md) estima el crecimiento a 12 meses. Sin cifras de desarrollo, porque dependen del alcance. |
| 3-14 | … qué elementos quedan bajo propiedad o control de TIMU | Propuesta | Parcial | La plataforma, el código, la base y las cuentas de terceros (`docs/propuesta-timu-puntos-15-19.md:88`; `docs/integraciones-timu.md:21`). **Hoy el repositorio y staging están en cuentas del proveedor**, sin acceso de TIMU (11-12 y 11-15; informado por el usuario el 2026-11-30). |

**Lo que hay que decidir:**
- 10: decirle a TIMU que la pasarela es solo Wompi y que el calendario está por hacer.
- 14: lo mismo que 11-12.

## 4. Principio de solución

**Auditado el 2026-11-29.** Cada atributo se audita contra la tabla que le da [estándares de
calidad](../estandares-calidad.md). Siete de los nueve la tienen; **la disponibilidad y la facilidad
de uso no tienen ninguna regla ni guarda allí**. Comprobado el 2026-11-29 que las guardas existen
y pasan: las de permisos, outbox, auditoría, RLS, valores inseguros, cabeceras y supresión de datos
(297 pruebas). Muchas son negativas por construcción, porque afirman que algo se rechaza; dos de
las de arquitectura se hicieron fallar a propósito en la Sección 3.

| ID | Pide | Tipo | Veredicto | Evidencia y hallazgo |
| --- | --- | --- | --- | --- |
| 4-01 | Garantizar, en la medida técnicamente aplicable: escalabilidad | Exige | Cumple | 3-02. |
| 4-02 | … seguridad | Exige | Cumple | Su tabla: ninguna ruta abierta por omisión (`backend/tests/test_permisos.py`), RLS con un rol sin privilegios (`test_toda_tabla_tiene_rls_y_las_politicas_de_la_matriz`), ningún valor de desarrollo desplegado (`test_produccion_con_valores_inseguros_no_arranca`, `backend/tests/test_base_tecnica.py`), ninguna vulnerabilidad publicada en lo que se despliega (job del CI), las reglas `S` de Ruff, la sesión fuera del alcance de JavaScript (`frontend/e2e/sesion.spec.ts`) y la supresión de la Ley 1581 (`test_anonimizar_no_deja_datos_personales`). Su deuda está escrita: una mención indirecta en el texto clínico no se detecta al anonimizar, y el nombre de la mascota se queda en los textos libres (reproducido el 2026-12-19, unidad 73). Lo que queda es de despliegue, no del código: el respaldo y las cuentas (11-04 y 11-12). |
| 4-03 | … disponibilidad | Exige | Parcial | **No tiene regla ni guarda en los estándares.** Lo que hay: la salud de la API, que dice si responden la base, Redis y los workers (`backend/tests/test_health.py:20`, `:27` y `:138`), los healthchecks del compose y de staging, la API sin estado para crecer en réplicas, reintentos de lo que sale a terceros y Sentry con su variable. Lo que no: un objetivo de disponibilidad, alta disponibilidad desplegada (en staging el programador va dentro de un único worker, que no admite réplicas, y la base es un solo servicio: `docs/despliegue-staging.md:53`) y alertas cuando algo cae. **El objetivo lo dio TIMU el 2026-12-04** (respuesta 45): 24/7, una interrupción de 2 a 3 horas como máximo y perder como máximo un día de datos. |
| 4-04 | … integridad de la información | Exige | Cumple | Su tabla: la base hace cumplir las reglas (`backend/tests/test_persistencia.py`, `backend/tests/test_migraciones.py`), el outbox no deja efectos de lo que se revierte y todo evento se declara (`backend/tests/test_outbox.py`), y el respaldo se restaura entero en una base nueva (job del stack). Su deuda está escrita: un `null` en un campo obligatorio responde 409 sin decir por qué. |
| 4-05 | … trazabilidad | Exige | Parcial | Su tabla se cumple: la base audita cada cambio con usuario y petición (`test_cada_tabla_auditable_e_inmutable_tiene_su_trigger`; `backend/tests/test_auditoria.py`), cada petición lleva su identificador y cada mensaje su estado de entrega. **Pero casi nada de eso se ve**: solo el Historial de la ficha de la familia. Lo demás lo lee quien consulta la base (problema de diseño 7). |
| 4-06 | … interoperabilidad | Exige | Parcial | La API REST versionada y descrita por OpenAPI, con formatos estándar (ISO 8601, E.164, UUID, JSON) y exportables en CSV y Excel. **Pero ningún otro sistema puede usar la API**, porque solo admite la sesión de una persona y no avisa a nadie de lo que pasa: los estándares lo anotan como deuda. Y casi nada se exporta (9-06). |
| 4-07 | … facilidad de uso | Exige | Parcial | **No tiene regla ni guarda en los estándares.** Se auditó en la Sección 13: 13-01, 13-02, 13-04 y 13-05 son Parcial y 13-03, Cumple. |
| 4-08 | … capacidad de integración | Exige | Cumple | Cada tercero tras su cliente, configurado por variables y apagado sin ellas, los webhooks validados por firma (la pasarela) o por cabecera secreta (WhatsApp por 360dialog, `test_webhook_valida_la_cabecera_secreta_de_360dialog`), y el catálogo de eventos como punto de enganche (`test_cada_dominio_declara_los_eventos_que_publica`, `backend/tests/test_outbox.py`). Cinco integraciones construidas, ninguna probada aún contra el proveedor real (9). |
| 4-09 | … sostenibilidad tecnológica | Exige | Cumple | Su tabla: dependencias con versión fija, sin vulnerabilidades ni dependencias muertas, todo cambio con sus pruebas y la cobertura con su umbral, el stack que levanta con un comando desde un clon limpio (job del CI) y tecnología abierta y portable. |
| 4-10 | Indicar claramente cómo propone resolver cada necesidad planteada | Propuesta | Parcial | La tabla B lo dice en una línea por requisito (`docs/propuesta-timu-puntos-15-19.md:39`), y la sección A en general. Una línea no es «claramente», y varias no son verdad: «Cambios de estado propagan a módulos relacionados» (6.23) es el problema de diseño 1, y «configurable por tipo de atención» (6.21) solo se puede por la API (6.21-01). Se audita entera en el anexo. |

**Lo que hay que decidir:**
- 03 y 07: darles una regla y una guarda en los estándares de calidad. La disponibilidad necesita
  además un objetivo, alta disponibilidad en producción y alertas.
- 06: el acceso para sistemas (claves de API y avisos salientes), con 9-09.

## 5. Estructura general esperada

**Auditado el 2026-11-29.** Cada componente resume los requisitos que lo forman, y su veredicto
sale de las obligaciones de esos requisitos, sin contar las opcionales: **Cumple si cumplen todas,
Falta si no cumple ninguna, Parcial en lo demás.** Ninguno de los 23 requisitos de la Sección 6
cumple entero, así que ningún componente sale Cumple. Cada fila dice cuántas cumplen y lo más
grave.

| ID | Pide | Tipo | Veredicto | Evidencia y hallazgo |
| --- | --- | --- | --- | --- |
| 5-01 | Contemplar inicialmente: gestión de familias, usuarios y mascotas | Exige | Parcial | 6.1 y 6.12: de 34, cumplen 27; 5 parciales, 1 falta y 1 por decidir. Lo más grave: lo que la familia ya dio no siempre llega a su ficha (problema de diseño 3) y en el portal solo entra el titular (6.1-03). |
| 5-02 | … gestión de planes y cartera | Exige | Parcial | 6.2, 6.3, 6.4 y 6.23: de 44, cumplen 21; 9 parciales, 6 faltan, 1 contradice y 7 por decidir. Lo más grave: la renovación conserva el precio (6.4-04). |
| 5-03 | … gestión comercial y adquisición de usuarios | Exige | Parcial | 6.11, 6.16 y 6.18: de 38, cumplen 28; 7 parciales, 2 faltan y 1 por decidir. Lo más grave: WhatsApp tiene una sola puerta, la de ventas (problema de diseño 13), y un segmento no sirve para seguimiento ni reportes. |
| 5-04 | … programación y operación de servicios | Exige | Parcial | 6.5, 6.6, 6.10 y 6.22: de 46, cumplen 23; 15 parciales, 6 faltan y 2 contradicen. Es el componente más débil. Lo más grave: una cita del mes siguiente gasta el cupo de este (6.5-07) y la clínica aliada aplica el descuento del convenio, no el del plan (6.22-10). |
| 5-05 | … gestión de rutas y servicios preventivos | Exige | Parcial | 6.7, 6.8, 6.9, 6.13 y 6.15: de 45, cumplen 27; 12 parciales, 5 faltan y 1 contradice. Lo más grave: el calendario no sabe qué recibió ya la mascota, y a un adulto recién afiliado su carnet lo dice vencido (6.13, problema de diseño 3); «ahora no» a un preventivo termina su serie (6.8-14). |
| 5-06 | … gestión clínica veterinaria | Exige | Parcial | 6.14 y 6.17: de 21, cumplen 14; 5 parciales y 2 faltan. Lo más grave: la historia son consultas sueltas, sin episodios ni kardex (problema de diseño 11). |
| 5-07 | … comunicaciones y automatizaciones | Exige | Parcial | 6.19 y la Sección 7: de 19, cumplen 7; 10 parciales, 1 contradice y 1 externa. Lo más grave: la respuesta del asesor no queda en la ficha de la familia (6.19-08), y el motor de reglas solo tiene siete momentos fijos (problemas de diseño 4 y 10). |
| 5-08 | … seguimiento de experiencia y postatención | Exige | Parcial | 6.20 y 6.21: de 22, cumplen 15; 6 parciales y 1 falta. Lo más grave: las encuestas no se exportan (6.20-10) y el seguimiento solo se elige por tipo de atención desde la API (6.21-01). |
| 5-09 | … dashboard e información gerencial | Exige | Parcial | La Sección 8: de 21, cumplen 9; 8 parciales, 2 faltan y 2 por decidir. Lo más grave: Gerencia no ve nada comercial (8-02 a 8-05). |
| 5-10 | … integraciones con herramientas externas | Exige | Parcial | La Sección 9: de 11, cumplen 8 y 3 son parciales, y la capacidad de integración cumple (4-08). Lo más grave: ninguna integración se ha probado contra el proveedor real, y el cobro con tarjeta guardada no se puede usar (9-05). |
| 5-11 | Los componentes están interconectados, sin que un módulo opere como una herramienta aislada | Exige | Parcial | **Lo que los une**: un solo modelo de datos, con la ficha de la familia que junta lo de cada dominio, los eventos del outbox entre dominios, el motor de reglas que leen cartera, planes y servicios, y el dashboard que cruza todo. **Lo que no se conecta** son cuatro problemas de diseño: congelar no llega a lo que ya estaba agendado (1: 6.23-06 y 6.23-08; cancelar ya se propaga), lo que la familia dio no llega a su ficha (3), lo que cubre el plan solo se mira al agendar (12: 6.5-06, 6.6-02, 6.8-01, 6.17-01, 6.22-10) y WhatsApp solo tiene la puerta de ventas (13: 6.11-02, 6.17-01, 6.19-08). |

## 2. Objetivo general

**Auditado el 2026-11-29.** Como la Sección 5, cada objetivo toma su veredicto de las obligaciones
que lo concretan, citadas por su ID: Cumple si cumplen todas, Parcial si cumplen algunas.

| ID | Pide | Tipo | Veredicto | Evidencia y hallazgo |
| --- | --- | --- | --- | --- |
| 2-01 | Centralizar, gestionar y automatizar los procesos comerciales, administrativos, operativos y de acompañamiento, integrando la información de familias, mascotas, planes, servicios, pagos, atención veterinaria, comunicaciones y seguimiento | Exige | Parcial | Los diez componentes y su interconexión (5-01 a 5-11, todos Parcial). La información está en una sola plataforma, pero la conversación con la familia la lleva el equipo fuera (problema de diseño 8) y lo que da la familia no siempre llega a su ficha (problema de diseño 3). |
| 2-02 | Contribuir a: reducir procesos manuales y reprocesos | Exige | Parcial | Se automatizan la cartera, los recordatorios, las rutas, las encuestas y las campañas (7-08 y 7-11, y lo fijo de la Sección 7), pero TIMU no puede crear las automatizaciones que le faltan (7-01 a 7-07, 7-09 y 7-10) y lo automático no le crea trabajo al equipo (problema de diseño 4). |
| 2-03 | … disminuir la duplicidad de digitación | Exige | Parcial | El registro en línea y la afiliación crean la familia, el contrato y el acceso sin redigitar (6.12). Pero lo que el bot capturó no pasa al registro y lo preventivo de la afiliación no se pregunta (problema de diseño 3: 6.1-27, 6.12-06, 6.13). |
| 2-04 | … mejorar la trazabilidad de los procesos | Exige | Parcial | 4-05: la base registra cada cambio, pero casi nada se ve (problema de diseño 7), y la gestión con la familia no se registra (problema de diseño 2). |
| 2-05 | … facilitar la delegación de funciones | Exige | Cumple | Los perfiles con permisos por función (12-01 a 12-09, todos Cumple; una persona lleva varios, como las tres que comparten Administración en la respuesta 51, desde el 2026-12-09, y ve las tareas de las áreas de todos: `test_quien_lleva_comercial_y_administracion_trabaja_las_tareas_de_las_dos_areas`, `backend/tests/test_servicios.py:677`; Parcial del 2026-12-03 al 2026-12-09) y las tareas por área, que se asignan a quien ve el área, se priorizan y se siguen desde quien las pidió (`test_una_tarea_solo_se_asigna_a_quien_ve_su_area`, `backend/tests/test_servicios.py:784`; `test_bandeja_asigna_prioriza_y_cierra`, `:857`; `test_la_bandeja_combina_area_estado_asignacion_vencimiento_y_familia`, `:1291`). |
| 2-06 | … mejorar la gestión comercial | Exige | Parcial | 5-03 y lo comercial del dashboard (8-02 a 8-07): el embudo, el bot y las campañas funcionan, pero WhatsApp atiende a todos como ventas (problema de diseño 13) y Gerencia no ve las cifras comerciales. |
| 2-07 | … automatizar comunicaciones y recordatorios | Exige | Parcial | Los avisos de mora (6.2), los recordatorios preventivos (6.8-11), las encuestas y los seguimientos (6.20 y 6.21) y las campañas recurrentes (6.18-03) salen solos. Pero solo por WhatsApp, y mientras Meta no apruebe sus plantillas, no sale ninguno (6.20-02 y problema de diseño 4). La cita se confirma con su mensaje desde el 2026-12-19 (6.5-13). |
| 2-08 | … optimizar la programación de servicios domiciliarios | Exige | Parcial | 6.7: de 12, cumplen 9. La ruta se optimiza con OR-Tools y los tiempos de Google Maps, que hoy usa una API que Google dejó como antigua ([lo que falta en el código](../pendiente-en-el-codigo.md), fila 6.7), y un servicio que espera autorización entra en la ruta (6.6-09). |
| 2-09 | … fortalecer el seguimiento preventivo | Exige | Parcial | 5-05: el calendario, la bandeja, los recordatorios y el carnet existen, pero el calendario no sabe lo que la mascota ya recibió y «ahora no» termina la serie (6.13 y 6.8-14). |
| 2-10 | … mejorar la experiencia de las familias | Exige | Parcial | El portal con su plan, citas, pagos, historia y carnet (14-03 a 14-07), y la encuesta y el seguimiento (6.20 y 6.21). Confirma su cita en el portal o con un botón de WhatsApp (6.10-05 y 6.5-13, desde el 2026-12-19). Pero WhatsApp le contesta con el menú de ventas (problema de diseño 13) y en el portal solo entra el titular (6.1-03). |
| 2-11 | … generar información para la toma de decisiones | Exige | Parcial | 8-01 cumple, pero la Sección 8 entera no: de 21, cumplen 9 (5-09). |
| 2-12 | … preparar a TIMU para una mayor escala operativa | Exige | Cumple | La escalabilidad y el crecimiento sin rehacer la base (3-01 a 3-07, 4-01, 14-01 y 14-13, todos Cumple), con la prueba de carga del volumen a 12 meses. Para operar a esa escala faltan además la disponibilidad (4-03) y el respaldo en producción (11-04). |
