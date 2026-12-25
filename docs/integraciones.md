# Integraciones

Cada servicio externo vive detrás de un cliente en `backend/app/integrations/` y se configura
solo con variables de `backend/.env.example`. Ningún dominio llama a una API externa por su
cuenta. Con las variables vacías, la integración se apaga y la plataforma sigue funcionando
sin ella; la excepción es el almacenamiento S3, que el compose levanta en local.

**Estado de validación:** ninguna integración se ha probado todavía contra el proveedor
real desde el repositorio. Las pruebas usan dobles: `httpx.MockTransport` (fixture `red` de
`tests/test_integraciones.py`), almacenamiento en memoria (fixture `almacenamiento`) y
eventos de la pasarela firmados en la prueba (`_evento` de `tests/test_cartera.py`). Lo que
falta validar está en [pendientes externos](pendientes-externos.md); cuánto cuesta cada una,
en [costos](costos-infraestructura.md).

| Integración | Para qué | Código | Sin configurar |
| --- | --- | --- | --- |
| Wompi | Pagos: afiliación, alta de peludos, cuotas del portal y cobro recurrente | `integrations/payments.py`, `modules/cartera/pasarela.py` | El enlace sale sin llave y la pasarela lo rechaza; los eventos sin secreto solo se aceptan en local |
| WhatsApp (Meta Cloud API) | Avisos por plantilla, conversación comercial, estados de entrega | `integrations/whatsapp.py`, `modules/comunicaciones` | El mensaje queda como enviado con `id_externo = no_configurado` y no sale |
| Google Maps Platform | Geocodificar direcciones y matriz de tiempos para las rutas | `integrations/geocodificacion.py`, `integrations/mapas.py`, `modules/rutas/distancias.py` | Distancias estimadas en línea recta |
| IA (Claude; decidido pasar a Gemini) | Bot comercial y borradores de orientación virtual | `integrations/claude.py`, `modules/ia` | Flujos sin IA |
| Correo (SMTP) | Enlaces de registro y de cuenta, reportes programados | `integrations/correo.py` | Se registra en el log y no se envía |
| Almacenamiento S3 | Fotos, contratos, carnets, fórmulas, documentos y respaldos | `integrations/storage.py` | Requerido |
| Sentry | Errores de la API y de los workers | `configurar_sentry` | Desactivado |

## Decisiones del 2026-11-16

Tomadas con el usuario al preparar la reunión de integraciones con TIMU. Lo que tiene que hacer TIMU
en cada una, paso a paso, y las opciones de lo que falta decidir están en el documento para la
cliente: [integraciones para TIMU](integraciones-timu.md), la versión en Markdown del Word y el PDF
«TIMU - Integraciones» que se le entregaron. Su fuente de verdad son los requisitos del
[documento de requerimientos](documento-requerimientos-funcionales.md).

| Integración | Decisión | Lo que falta de nuestro lado |
| --- | --- | --- |
| Pagos | **Wompi** (no PayU ni Refacil) | La prueba de punta a punta en el sandbox ([pendientes externos](pendientes-externos.md)) |
| WhatsApp | **El número actual de TIMU.** El documento deja tres formas: A, coexistencia con la app WhatsApp Business (recomendada); B, el número solo en la plataforma; C, un número nuevo | Con A: registrar los mensajes que el equipo escribe desde la app (Meta los reenvía como «echoes»; hoy `_registrar_entrante` no los recoge). Con B o C: mostrar fotos, audios y documentos (hoy se guarda `[image]`, `[audio]`…). **2026-11-22:** la coexistencia solo se conecta por un *Solution Partner* o *Tech Provider*, no desde la app de TIMU; **2026-11-30:** TIMU eligió la A y acepta 360dialog salvo que haya un socio más barato con las mismas condiciones; se le recomendó seguir con 360dialog y falta que lo confirme ([lo que falta en el código](pendiente-en-el-codigo.md)); lo verificado el 2026-12-01, en su [sección](#coexistencia-lo-verificado-el-2026-12-01). La Cloud API deja de admitir marketing el 13 de octubre de 2027 ([Meta](https://developers.facebook.com/documentation/business-messaging/whatsapp/marketing-messages/overview)). La tarifa de Colombia no se lee en la página de Meta, que la carga aparte: la de US$ 0,0008 y 0,0125 es la de la tabla de octubre de 2026 de YCloud, que dice cobrarla sin recargo. Y la verificación de la empresa no es necesaria para empezar: sin ella el límite es de 250 destinatarios al día fuera de la ventana de 24 horas ([límites de Meta](https://developers.facebook.com/documentation/business-messaging/whatsapp/messaging-limits)) |
| Correo | **Google Workspace**, que TIMU ya tiene (la cuenta `notificaciones@timu.com.co`, creada y con su contraseña de aplicación desde el 2026-12-23; la retransmisión SMTP, que Google recomienda, puede pedir una IP fija y se decide con el servidor definitivo; SPF, DKIM y DMARC) | `SMTP_FROM` vale `no-responder@timu.co` por defecto: el dominio real es `timu.com.co` |
| Dominio | **La plataforma reemplaza la web actual en `timu.com.co`** (sin subdominio). El cambio de DNS no puede tocar los registros del correo y conviene hacerlo después de la verificación de Meta | La portada pública, que estaba fuera de alcance ([hoja de ruta](hoja-de-ruta-rediseno.md)) |
| Google Maps | Decidida (cuenta de Google Cloud de TIMU) | La Distance Matrix API que usa `integrations/mapas.py` quedó como «legacy»: un proyecto nuevo puede no habilitarla. Pasar a la Routes API (`computeRouteMatrix`). TIMU mantiene los COP 50.000 al mes; topes recomendados el 2026-11-30: 400 elementos de matriz y 322 consultas de geocodificación y del mapa al día |
| IA | Gemini (decidido el 2026-11-10) | Adaptar el conector. `gemini-3.1-flash-lite` puede retirarse desde el 2027-05-07 ([pendientes externos](pendientes-externos.md)) |
| Mapa visual de las rutas | **Google Maps** (Maps JavaScript API, opción A del documento; lo eligió TIMU y lo informó el usuario el 2026-11-21) | Construir el mapa (`6.7`, [pendientes externos](pendientes-externos.md#mapa-de-las-rutas-requisito-67-r2-pan-06)). Clave de navegador aparte de la del servidor, restringida a timu.com.co, y un límite diario de cargas en la consola de Google para no pasar de las 10.000 gratis al mes |
| Calendario | Por decidir. La propuesta firmada lo da como incluido: «Integraciones (WhatsApp, pasarela de pago, calendario) — Incluido» | Nada construido todavía. Recomendado: calendario ICS suscribible más invitación en las confirmaciones |
| Hojas de cálculo, formularios, redes, APIs externas | Por decidir (opciones en el documento) | El 6.20 pide exportar las encuestas a Excel y hoy no se puede (`Sección 8` dice «cualquier vista» y solo cubre el dashboard, la liquidación y los destinatarios) |

## Wompi (pagos)

Variables: `WOMPI_PUBLIC_KEY`, `WOMPI_PRIVATE_KEY`, `WOMPI_EVENTS_SECRET`,
`WOMPI_INTEGRITY_SECRET`, `WOMPI_API_URL` y `PAYMENTS_PROVIDER` (solo admite `wompi`).

**Cobro automático** (verificado el 2026-12-01): la documentación de las [fuentes de
pago](https://docs.wompi.co/docs/colombia/fuentes-de-pago/) no pide habilitar tarjetas ni Nequi, solo
DaviPlata. Lo confirma el asesor de TIMU. El usuario del panel lo crea el dueño de la cuenta, y su
identificación y su correo no se pueden cambiar después.

**Checkout web** (`construir_link_pago`). Enlace a `checkout.wompi.co` con la firma de
integridad `SHA256(referencia + monto en centavos + moneda + [fecha de expiración +] secreto)`.
El registro en línea y el alta de peludos mandan `expiration-time` (24 h, ISO 8601 en UTC con
el formato `2026-11-11T14:30:00.000Z`), y esa fecha entra en la firma.

**Cada pago se reconoce por el prefijo de su referencia**, que decide quién lo procesa al
aprobarse (`@pasarela.al_aprobar`):

| Prefijo | Origen | Al aprobarse |
| --- | --- | --- |
| `AFI-` | Afiliación asistida y registro en línea | `afiliaciones.service.completar` |
| `ALT-` | Alta de un peludo desde el portal | `afiliaciones.altas.completar` |
| `POR-` | Pago de cuotas desde el portal | `cartera.aplicar_pago` |
| `REC-` | Cobro recurrente con tarjeta tokenizada | `cartera.aplicar_pago` |

Un manejador se registra al importar su módulo, así que tiene que importarse en la API y en
el worker.

**Eventos.** `POST /api/v1/webhooks/pagos` verifica el checksum (`signature.properties` más el
timestamp y `WOMPI_EVENTS_SECRET`), guarda el evento (idempotente por su id) y lo procesa el
worker. Un pago aprobado no retrocede por un evento tardío, y el monto aprobado tiene que
coincidir con el del pago. `recuperar_transaccion` consulta un evento perdido y
`conciliar_pendientes` (beat) revisa los pagos que siguen pendientes.

**Lo que no se paga.** El registro en línea y el alta de peludos se cancelan a las 48 h del
último enlace (`afiliaciones.cerrar_registros_sin_pago`, beat), y su pago pendiente pasa a
`anulado`. Tras un rechazo, «Intentar de nuevo» da otro pago con referencia nueva a la misma
solicitud; las anteriores quedan en `referencias_anteriores`. Si se aprueba una referencia
anterior (el reintento propio de Wompi, que usa la misma), ese pago cuenta. Si se pagan las
dos, queda la tarea «Pago doble de un registro en línea».

**Cobro recurrente.** `ClienteWompi` guarda la tarjeta como fuente de pago, con los dos [tokens de
aceptación](https://docs.wompi.co/docs/colombia/tokens-de-aceptacion/) que exige Wompi (la política de
privacidad y el tratamiento de datos personales, de `GET /merchants/info`), y `cartera.pasarela.cobrar_recurrentes` cobra cada cuota fuera de la transacción del
lote, con reintentos según `COBRO_RECURRENTE_REINTENTOS_DIAS`. Depende de la habilitación
comercial de Wompi (`6.2`).

## WhatsApp Business (la Cloud API por 360dialog)

Desde el 2026-12-03 (unidad 63) por 360dialog, el socio de Meta que TIMU eligió: la misma Cloud API,
en `waba-v2.360dialog.io` y con la cabecera `D360-API-KEY` (`app/integrations/whatsapp.py`).
Variables: `WHATSAPP_API_KEY_ATENCION` y `WHATSAPP_API_KEY_COMERCIAL` (la clave de cada número, que TIMU
genera en su Hub; con una sola, ese número lo lleva todo, también el bot: TIMU empieza con el de Atención, que lleva también las ventas, respuesta 61), `WHATSAPP_PRUEBAS` (su entorno de pruebas,
`waba-sandbox.360dialog.io`), `WHATSAPP_WEBHOOK_SECRETO` y `WHATSAPP_WEBHOOK_URL`. A cada número con
clave, `inicializar` le configura en 360dialog esa dirección más `/atencion` o `/comercial`
(`asegurar_webhook`), en cada despliegue.

**Los dos números** (unidad 63f, 2026-12-04; decidido con el usuario ese día): cada mensaje guarda el
número por el que sale o llega (`mensajes.linea`), y la ventana de 24 horas se lleva por persona y
número, porque Meta la abre por número de empresa. El bot comercial contesta en el de Comercial; lo
que llega al de Atención se registra y el equipo lo contesta desde la app hasta que exista el menú del
afiliado (unidad 36), salvo la calificación de una encuesta. **Con un solo número conectado** (unidad
63f-4, 2026-12-05; TIMU empieza con el de Atención y quiere llevar también las ventas, respuesta 61),
ese número lleva el bot, que contesta a quien no es de una familia; lo de una familia sigue al equipo
desde la app (`linea_del_bot` y `atiende_el_bot`, `integrations/whatsapp.py`). El bot y el asesor
responden por ese número, y la copia de la app calla al bot donde él atiende. Las plantillas se registran, se
sincronizan y salen por el de Atención, o por el de Comercial si es el único conectado
(`linea_de_avisos`): cada número es una cuenta de Meta, con sus propias plantillas. Un texto libre sale
por el número al que la persona escribió por última vez, y la copia de lo escrito desde la app de
Atención no calla al bot. Aparte, el WhatsApp al que escribe quien visita la
portada o se afilia y tiene una duda (la portada, el registro en línea y su pago rechazado) no es una
variable de entorno desde `R3-PUB-04`: lo escribe Administración → Datos de TIMU, y lo lógico es que
sea el número conectado: el de Atención al Afiliado mientras sea el único (respuesta 61; sección 3.1 del
documento de integraciones). En local, `datos_demo`
siembra uno ficticio (solo corre con `ENVIRONMENT=local`); desplegado empieza vacío, y vacío la
portada y el registro no ofrecen WhatsApp ([pendientes externos](pendientes-externos.md#valores-provisionales)).
El teléfono de urgencias que da el portal también es un dato de Datos de TIMU desde la 63f-3 (2026-12-05):
el de Comercial, que atiende las urgencias (respuesta 54), y no el primero de los teléfonos.

- **Envío** por cola, con reintentos y traza por destinatario (`comunicaciones.encolar_*`).
  Fuera de la ventana de 24 horas que abre un mensaje de la persona solo salen plantillas
  aprobadas; el texto libre solo dentro de ella. Quien pide no recibir más queda en
  `bajas_comunicaciones`.
- **Fotos, audios, videos y PDF** (unidad 63e-1, 2026-12-05; decidido con el usuario ese día): lo que
  llega, y lo que el equipo manda desde la app, se descarga en el worker con la clave del número del
  mensaje y se guarda como `archivo` unido a él (`mensajes.archivo_id`). Imagen, audio, video y PDF de
  hasta 16 MB, con el tipo comprobado por sus bytes (`archivos.tipo_de_medio`); un documento que no
  dice ser PDF ni se pide, y lo demás (stickers, ubicaciones) queda anotado como antes («[sticker]»).
  [Su documentación](https://docs.360dialog.com/docs/messaging/media/upload-retrieve-or-delete-media),
  leída el 2026-12-05: `GET /<media_id>` da la URL de Meta (`lookaside.fbsbx.com`), que se pide a
  `waba-v2.360dialog.io` con el mismo camino y la clave, y **vale 5 minutos**; lo que llega por el
  webhook se guarda **7 días**; un 400 no se reintenta, porque **5 fallos en una hora bloquean ese
  número una hora**, y además **20 errores en 60 minutos bloquean la descarga 30 minutos**. Por eso un
  rechazo no se reintenta y un fallo de red, solo tres veces (1, 5 y 30 minutos); si no se guarda, el
  `error` del mensaje dice por qué. Se borra al anonimizar la familia (`anonimizar_familia()`, migración
  0072), y el de quien no se afilia, seis meses después del último mensaje de su conversación
  (`comunicaciones.purgar_archivos_de_interesados`, cada día). **El entorno de pruebas de 360dialog no
  admite archivos**: no se ha probado contra 360dialog, solo con su respuesta simulada; se prueba con la
  cuenta de TIMU. Que la copia de la app traiga el `id` del archivo también está por comprobar allí.
  **Se ven en el panel** desde la 63e-2 (2026-12-05): `MensajeRead` da `archivo_tipo` y una URL firmada
  (`archivo_url`), y la traza, la ficha del interesado y la de la familia los muestran en línea
  (`ArchivoMensaje`: la foto en miniatura, el audio y el video con su reproductor, el PDF como enlace).
  El portal no los ve: la política de `archivos` de la familia no incluye los de sus mensajes.
- **Saldo de 360dialog a cero** (unidad 63): el error de pago (el 131042 de Meta o el 400 «lack of
  payment» de 360dialog, al enviar o en el estado de entrega) marca el mensaje fallido sin
  reintentos, y el Inicio de Administración dice, **por número** (cada uno tiene su saldo, unidad 63f),
  desde cuándo no sale nada y cuántos mensajes no salieron, hasta que vuelve a salir uno por ese número
  (`whatsapp_sin_saldo()`, `SECURITY DEFINER`: Administración no lee `mensajes`). `GET
  /comunicaciones/whatsapp` da cada número con su conexión y su saldo, y por cuál salen las
  plantillas, que la pantalla de Plantillas dice.
- **Webhook:** `POST /api/v1/webhooks/whatsapp/{atencion|comercial}` valida la cabecera `Authorization` (básica, con
  `WHATSAPP_WEBHOOK_SECRETO`, que 360dialog manda tal como se la configuró), responde 200 y encola
  los estados de entrega y los mensajes entrantes, que atiende la conversación comercial. Se
  procesan de uno en uno y en el orden en que llegan (`outbox.drenar_en_orden`, cada minuto), y
  los mensajes a un mismo número salen en serie, en el orden en que se crearon. 360dialog
  no firma a un cliente directo (`X-Hub-Signature-256` es de sus socios).

**Plantillas que el sistema envía.** Cada una tiene que estar aprobada en Meta con el mismo
nombre y las mismas variables. Con WhatsApp conectado (unidad 63), Administración las manda a
revisión desde la plataforma (`POST /comunicaciones/plantillas/{id}/meta`, con un ejemplo por
variable, y sin que el texto empiece ni termine en una, que Meta la rechaza): la primera versión se crea en Meta y cada versión nueva edita esa misma plantilla, porque
Meta guarda un texto por nombre e idioma (una aprobada se edita como mucho una vez al día y diez en 30
días). Lo que Meta decide llega cada hora (`comunicaciones.sincronizar_plantillas`) o al sincronizar
a mano; sin conexión, el estado lo marca una persona.

| Plantilla | Cuándo | Dónde |
| --- | --- | --- |
| `bienvenida` | Al activarse una afiliación (la del registro en línea, cuando Comercial la aprueba) | `afiliaciones/service.py` |
| `completar_afiliacion` | Registro en línea pagado, y otra vez a las 24 h sin formulario | `afiliaciones/enlaces.py` |
| `afiliacion_rechazada` | Comercial rechaza un registro en línea, con el motivo (unidad 66) | `afiliaciones/service.py` |
| `activar_cuenta`, `recuperar_clave` | Enlace para crear o cambiar la contraseña del portal | `auth/service.py` |
| `codigo_ingreso` | Ingreso al portal con código. Es de autenticación, con el texto fijo de Meta y el botón de copiar el código, y la plataforma la envía a Meta en ese formato (unidad 8d-3). Sin ella, el ingreso no ofrece el código | `auth/service.py` |
| `cuota_vencida`, `aviso_mora`, `aviso_congelamiento`, `aviso_cancelacion` | 1, 3, 5 y 25 días de mora (reglas configurables, días provisionales) | `reglas/datos.py` |
| `afiliacion_congelada`, `afiliacion_reactivada`, `afiliacion_cancelada` | Cambio de estado del contrato (la cancelación, la de la regla de mora). Las tres llevan el titular (`{{1}}`); `afiliacion_reactivada` lleva además desde cuándo vuelve la cobertura (`{{2}}`, «el martes 8 de diciembre a las 3:00 p. m.», unidad 64): creada con una sola variable, el aviso no sale y solo queda un error en el registro | `cartera/service.py` |
| `recordatorio_preventivo` | Días antes de un evento preventivo (`PREVENTIVO_ANTICIPACION_DIAS`), a las 9:00 y uno por familia: titular, sus peludos, cada preventivo (con su peludo si hay varios y su fecha si no coinciden) y la fecha más próxima. Lo ya vencido no se recuerda | `preventivos/service.py` |
| `confirmacion_clinica` | Al programar (o reprogramar) una cita en la clínica. Lleva los botones «Confirmo» y «No puedo ese día» (unidad 9c). Necesita la dirección de la clínica en Datos de TIMU | `servicios/confirmacion.py` |
| `confirmacion_visita` | Al entrar la visita en una ruta, con el día, la franja de llegada, el servicio, quién va y las indicaciones. Con los mismos dos botones (unidad 9c). Sustituye a `ventana_llegada`, que ya no se envía | `servicios/confirmacion.py` |
| `franja_cambiada` | Si la ruta mueve la llegada fuera de la franja que se le dijo a la familia (unidad 9c) | `servicios/confirmacion.py` |
| `tecnico_en_camino` | Al salir hacia la familia | `rutas/service.py` |
| `encuesta_satisfaccion`, `seguimiento_post` | Tras un servicio (configurables por tipo) | `encuestas/service.py` |
| `respuesta_virtual` | Respuesta de orientación virtual fuera de la ventana | `clinica/service.py` |
| La que elija el equipo | Campañas y reglas de servicio | `campanas`, `servicios` |

**Los botones de una plantilla los declara el código** (`declarar_plantilla(…, botones=…)`), porque es
quien sabe qué hacer al tocarlos, y la plataforma los añade al registrarla en Meta. El toque llega como un
mensaje de tipo `button` con el id del mensaje original (`context.id`), por el que se llega a la cita
([referencia de Meta](https://developers.facebook.com/documentation/business-messaging/whatsapp/webhooks/reference/messages/button),
revisada el 2026-12-19). Sin probar con un número real, como el resto de la conexión.

Desde el 1 de octubre de 2026 Meta cobra también las plantillas de utilidad dentro de la
ventana de 24 horas, y las respuestas de servicio después de las primeras 1.000 al mes por
número.

### Coexistencia: lo verificado el 2026-12-01

En la documentación de [Meta](https://developers.facebook.com/documentation/business-messaging/whatsapp/embedded-signup/onboarding-business-app-users)
y de 360dialog ([requisitos](https://docs.360dialog.com/docs/resources/phone-numbers/coexistence) y
[conexión](https://docs.360dialog.com/docs/hub/embedded-signup/coexistence-onboarding)):

- **Nadie del equipo necesita un rol en el portafolio de Meta.** Lo conecta quien lo administra en TIMU,
  y 360dialog advierte que agregar usuarios ajenos a la empresa puede hacer que lo bloqueen. El permiso
  que antes era «desarrollador» se llama hoy «Apps e integraciones».
- **Antes de conectar:** aplicación 2.24.17 o posterior y activa más de 7 días; el número, fuera de la
  bandeja de Meta Business Suite y de Business AI, y sin los mensajes de marketing de la aplicación.
  Una página de Facebook o una cuenta de Instagram enlazadas pueden impedirlo.
- **El portafolio se elige una vez**: no se cambia después de registrar el número.
- **El historial llega una sola vez**: hasta seis meses de conversaciones individuales, sin grupos, en
  muchos webhooks grandes, y hay 24 horas para pedirlo. Hoy el webhook no los reconoce.
- **WhatsApp para Windows no se admite** como dispositivo enlazado: lo escrito desde ahí no llega como
  copia. Todos los demás se desvinculan al conectar y se vuelven a enlazar.
- Hay que abrir la aplicación cada 13 días y no desinstalarla. El número admite 20 mensajes por segundo.
- **En 360dialog**: los perfiles son dueño y miembro; la mensualidad y los mensajes se pagan desde esa
  cuenta, no en Meta (los mensajes, de un saldo prepagado: abajo); el primer cobro trae lo que queda del mes y el siguiente; y no
  suma IVA fuera de la Unión Europea. En lo leído, ninguno de los dos da una lista de países: si
  acepta números de Colombia se le pregunta por escrito antes de contratar.

### 360dialog: lo verificado el 2026-12-02

TIMU eligió 360dialog ese día. En su documentación ([clave](https://docs.360dialog.com/docs/hub/api-key),
[webhook](https://docs.360dialog.com/docs/messaging/webhook), [pruebas](https://docs.360dialog.com/docs/get-started/sandbox),
[precios](https://docs.360dialog.com/docs/get-started/pricing) y su [página de precios](https://360dialog.com/pricing),
[verificación por el socio](https://docs.360dialog.com/docs/resources/meta-business-verification/plbv),
[soporte](https://docs.360dialog.com/docs/support/get-support)) y en la de
[Meta](https://developers.facebook.com/documentation/business-messaging/whatsapp/messaging-limits):

- **La clave de la API la genera TIMU**, como cliente directo, en su Client Hub (el número → *API
  Settings* → *Generate new API Key*). Se ve una sola vez y generar otra revoca la anterior: nos la pasa
  por un medio seguro, y si la regenera, nos avisa.
- **El webhook se autentica con una cabecera que elegimos** (`Authorization` básica u otra), al
  configurarlo por la API o en el Hub; no documenta una firma como `X-Hub-Signature-256`. Hay que
  responder 200 en menos de 5 segundos y procesar después; Meta reintenta hasta 7 días.
- **Entorno de pruebas** (`waba-sandbox.360dialog.io`): una clave gratuita que se pide escribiendo
  `START` por WhatsApp a su número, con un solo destinatario (quien la pidió), 25 mensajes en total, solo
  sus tres plantillas y sin archivos. Sirve para probar el conector antes de que TIMU contrate, y poco más.
  Si al pedirla WhatsApp pide compartir el contacto, hay que aceptarlo: si no, la clave queda atada a
  un identificador de usuario y hay que enviar con `recipient`, que el conector no usa.

**Probado con el entorno de pruebas el 2026-12-04** (en local, con un túnel; cómo, en [despliegue
de staging](despliegue-staging.md)), 10 de sus 25 peticiones: `inicializar` configura el webhook con la
cabecera, y 360dialog la reenvía; sin ella, 401; el mensaje entrante se registra y el bot contesta;
acepta el número con `+`; vuelven los estados enviado, entregado y leído; el paso a un asesor, su
respuesta desde el panel y el bot callado después. **Aparecieron tres fallos, arreglados ese día**: el
texto libre (bot y asesor) salía a los 45 minutos, con el barrido, porque no publicaba su envío; los
mensajes de un mismo turno del bot podían llegar al revés (ahora salen en serie por número); y los
webhooks se procesaban a la vez, así que un estado pisaba a otro (ahora van de uno en uno, en orden).
Lo que el entorno de pruebas no cubre: nuestras plantillas, los archivos (63e, construidos el
2026-12-05 sin probar contra 360dialog), las copias de la app y el historial, el saldo agotado y los dos
números.
- **Planes**: Regular, 49 EUR o 59 USD al mes, con la API completa y soporte humano 24/7 (primera
  respuesta en menos de 4 horas). Premium, 99 EUR o 119 USD, añade entre otras cosas «verificación de la
  empresa desde 48 h». La guía de esa verificación (*PLBV*) solo pide un canal con suscripción activa, sin
  decir el plan: **se le pregunta**. Se cobra desde que se activa, se renueva el día 1 y sigue hasta que
  se cancela.
- **Sin verificar la empresa, Meta deja escribir a 250 personas distintas al día** fuera de la ventana
  de 24 horas, por portafolio: una campaña a las 560 familias no cabe en un día. Se sube a 2.000
  verificando la empresa (en Meta, o el socio) o enviando 2.000 mensajes de buena calidad en 30 días.
- **El historial se elige al conectar** (una casilla opcional del alta): si se marca, llega una sola vez
  y el webhook tiene que estar listo para recibirlo.
- **Soporte**: chat en el Hub (con cuenta), `support@360dialog.com` y WhatsApp, en español si hay quien
  lo hable. Ninguna página dice si acepta números de Colombia.

**Lo que respondió 360dialog por correo el 2026-12-02** (P-18; la respuesta literal, en
`entregas-timu/terceros/`, fuera de git):

- **Acepta números de Colombia (+57) en coexistencia.**
- **El plan Regular basta**: incluye la conexión (*Embedded Signup*), la Cloud API, los webhooks de la
  coexistencia (historial y `smb_message_echoes`) y las plantillas por API. Para producción pide una
  tarjeta para la mensualidad, **saldo prepagado en *Funds*** para lo que cobra Meta por mensaje, y
  nuestro servidor de webhooks.
- **La verificación de la empresa por su medio (*PLBV*) está en el Regular**; Premium da soporte
  prioritario. Meta decide. Su guía pide no abrirla mientras haya una verificación de Meta en curso, y
  esperar 3 días si la hay: la de TIMU está en revisión desde el 2026-12-02.
- **Cobra en USD a la tarjeta**, con lo de Meta como saldo prepagado. La razón social y el NIT van en
  los datos de facturación del Hub **antes del primer cobro**: las facturas no se rehacen. No suma IVA
  fuera de la Unión Europea.
- **La firma de los webhooks (HMAC SHA-256) es solo para sus socios**, y no da direcciones de origen
  fijas: un cliente directo valida con una cabecera propia (`Authorization` básica). **Aceptado por el
  usuario el 2026-12-03**, como excepción de los [estándares](estandares-calidad.md).

**El saldo (*Funds*)** ([su página](https://docs.360dialog.com/docs/hub/funds)): se lleva por número;
**a cero se detiene todo lo que sale**, también los avisos de la operación, hasta que se recarga. La
recarga automática (umbral y monto, con un correo de alerta al bajar del umbral) evita el corte, y cada
recarga con tarjeta paga un 4 %. Con un pago fallido se puede suspender el envío.

**Por número** (verificado en su documentación el 2026-12-04: [precios](https://docs.360dialog.com/docs/get-started/pricing)
y [clave](https://docs.360dialog.com/docs/hub/api-key)): cada canal de WhatsApp necesita su suscripción, y
la clave de la API se genera por número. **TIMU tiene dos números** (respuesta 54, 2026-12-04: Atención al
Afiliado, y Comercial y urgencias): conectar los dos son dos mensualidades, dos claves y dos saldos. El
conector lleva los dos desde la unidad 63f (arriba).

**El celular de TIMU** (2026-12-02): WhatsApp Business 2.26.47.76; el número no está en Meta Business
Suite ni tiene mensajes de marketing; no usan WhatsApp para Windows; Instagram y Facebook comparten el
número pero no están enlazados. Cumple las condiciones de arriba. La empresa, «TIMU S A S», está
verificada en Meta desde ese día (captura del 2026-12-18), con un aviso, «WhatsApp needs more
information», que falta abrir. Al conectar hay que elegir **ese mismo portafolio**, que no se cambia
después.

## Google Maps Platform

Variable: `GOOGLE_MAPS_API_KEY`.

- **Geocodificación:** al guardar o cambiar una dirección, el evento
  `familia.ubicacion_cambiada` encola `familias.geocodificar` en el worker.
- **Matriz de tiempos** para optimizar las rutas (`rutas/distancias.py`). Primero busca en
  `distancias_cache`, por coordenada redondeada a 4 decimales (unos 11 m), y pide a Google
  solo lo que falta, en bloques de 25 orígenes. Lleva un tope diario de elementos
  (`MAPS_TOPE_DIARIO`, 2.000 por defecto, contado en `consumo_mapas`). Sin clave, con el tope
  agotado o con el proveedor caído, estima por distancia en línea recta y
  `RUTA_VELOCIDAD_KMH`.
- **Optimización** con OR-Tools, solo en el worker (`integrations/routing.py`), con los
  parámetros `RUTA_*` de la configuración.

La matriz crece con el cuadrado de las visitas que se planifican juntas. El tope diario
acota el gasto, a cambio de rutas estimadas cuando se agota.

**En Google** (verificado el 2026-12-01): el presupuesto solo avisa; lo que frena es bajar la cuota diaria
de cada API, que se reinicia a medianoche de la hora del Pacífico. El rol Editor alcanza para crear y
restringir claves, cambiar cuotas y fijar el tope mensual de Gemini. La segunda clave, la del mapa,
admite varios sitios: mientras se prueba, también la dirección de staging.

## IA

Variables: `ANTHROPIC_API_KEY`, `IA_MODELO` (por defecto `claude-haiku-5-5`, valor provisional) e
`IA_TIMEOUT_SEGUNDOS` (30). El tope de gasto mensual no es una variable: lo cambia Administración en
la pestaña de IA (tabla `configuracion_ia`, migración 0058, auditado). Siempre hay tope, de US$ 1 como
mínimo; al llegar a él, la IA se apaga hasta el mes siguiente. Lo calcula la plataforma con el costo
de cada consulta (`claude.costo`), así que no es el saldo de la cuenta del proveedor.

- **Un solo punto de integración** (`modules/ia`). Los prompts tienen versiones: cada una
  nace en borrador y solo se activa tras correr sus casos de evaluación. Cada consulta queda
  en `consultas_ia` con tokens, costo y latencia. Al agotar el presupuesto del mes, la
  consulta no se hace (`presupuesto_agotado`) y el flujo sigue sin IA.
- **Usos:** `comercial_guion` responde dentro del guion aprobado en la conversación
  comercial de WhatsApp y pasa a un asesor cuando la pregunta se sale de él.
  `veterinario_borrador` redacta un borrador para la orientación virtual, que siempre aprueba
  un profesional.
- **Decidido pasar a Gemini:** qué falta y por qué, en
  [pendientes externos](pendientes-externos.md).

## Correo (SMTP)

Variables: `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD` y `SMTP_FROM`. Sin
`SMTP_HOST` el correo se registra en el log y no se envía. Lo usan los enlaces del registro en
línea, la activación y recuperación de la cuenta del portal y los reportes programados del
dashboard, que llevan el Excel adjunto.

## Almacenamiento S3

Variables `STORAGE_*` y `RESPALDO_BUCKET`. En desarrollo apunta al servicio `almacenamiento`
del compose (SeaweedFS); en producción, al bucket del proveedor, sin cambiar código. Nada se
sirve público: todo se entrega con `url_firmada()`, que firma con
`STORAGE_PUBLIC_ENDPOINT_URL` (el host que ve el navegador) y caduca a los
`STORAGE_URL_TTL_SEGUNDOS`. Los respaldos diarios van a `RESPALDO_BUCKET`
([respaldos](../infra/respaldos/README.md)). Anonimizar una familia purga sus ficheros
después de confirmar la transacción (`familias.purgar_archivos`).

## Sentry

Variable: `SENTRY_DSN`. La API y los workers reportan errores cuando está definida, y un
evento del outbox que agota sus reintentos llega como error (`outbox.abandonado`).
