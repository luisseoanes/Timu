<!--
Documento para la cliente (TIMU), lenguaje poco técnico. Es la versión en Markdown del Word y el PDF
«TIMU - Integraciones» que se entregaron para la reunión del 2026-11-17, con el mismo contenido.
Si TIMU decide algo, se actualiza aquí y se vuelve a generar el Word a partir de este texto. La
sección 3.1, reescrita el 2026-12-05 con los pasos de 360dialog, tiene su propio Word
(entregas-timu/documentos/2026-12-05-TIMU-conectar-whatsapp.docx): la sección es el texto final
de ese Word, con los cambios del usuario. La
parte técnica (variables, código, estado de validación) está en docs/integraciones.md.
-->

# Integraciones de la plataforma TIMU

Qué falta para conectar la plataforma con WhatsApp, Wompi, Google y las demás herramientas: quién hace cada paso y qué queda por decidir.

*Preparado para la reunión del 17 de noviembre de 2026.*

## 1. Por qué empezar hoy

La plataforma ya tiene programadas estas conexiones, pero ninguna funciona de verdad hasta que TIMU abra sus cuentas en cada proveedor y nos dé acceso. Esos trámites dependen de Meta, de Wompi y de Google, no de nosotros, y algunos tardan semanas: sobre todo **la verificación de la empresa en Meta para WhatsApp** y **la habilitación del cobro automático en Wompi**. Por eso conviene arrancarlos ya, mientras seguimos con el resto del trabajo.

Todas las cuentas quedan a nombre de TIMU: si algún día cambia de proveedor de desarrollo, solo tiene que retirarnos el acceso.

### Resumen

| Integración | Para qué | Estado | Siguiente paso |
| --- | --- | --- | --- |
| WhatsApp | Avisos, recordatorios, encuestas, bot comercial y campañas | **Decidida** (360dialog, con el número de Atención al Afiliado; ver 3.1) | TIMU: abrir la cuenta de 360dialog y conectar el número (pasos enviados el 5 de diciembre) |
| Pagos con Wompi | Afiliación en línea, pagos del portal y cobro automático de cuotas | **Decidida** | TIMU: la captura de cómo sale nuestro usuario en «Roles y Usuarios». Después, nosotros sacamos las llaves de pruebas y probamos los cobros |
| Correo con Google Workspace | Enlaces de acceso y reportes por correo | **Decidida** | TIMU: el registro DMARC. La cuenta de envío, el SPF y el DKIM ya están |
| Google Maps (direcciones y rutas) | Ubicar direcciones y ordenar las rutas | **Decidida** | TIMU: nuestra cuenta en timu.com.co con los dos roles. El proyecto y su facturación ya están |
| Inteligencia artificial (Gemini) | Bot comercial y borradores de orientación virtual | **Decidida** | TIMU: ese mismo acceso. Comprar el saldo, cuando les avisemos |
| Mapa visual de las rutas | Ver servicios y recorrido en un mapa | **Decidida** (Google Maps, sección 4.1) | TIMU: ese mismo acceso. La API y su clave las ponemos nosotros |
| Calendario | Agenda del equipo y confirmaciones | **Decidida** el 4 de diciembre: A y C (sección 4.2) | Nosotros: construirla |
| Portada pública en timu.com.co | La web de TIMU, con los planes y la afiliación | **Decidida** el 14 de diciembre, la A (sección 4.3) | Aplicar nosotros el diseño definitivo, y TIMU revisarla y entregar lo que falta |
| Hojas de cálculo | Exportar, importar y migrar datos | **Decidida** el 4 de diciembre: A (sección 4.4) | TIMU: una muestra de lo que exporta de Notarius y de Excel |
| Formularios | Que lo que llena la familia entre al perfil | **Decidida** el 4 de diciembre: A (sección 4.5) | TIMU: el inventario de sus formularios |
| Redes sociales | Captar interesados desde redes | **Decidida** el 4 de diciembre: A y C (sección 4.6) | Nosotros: construirla; para los formularios de anuncios, el acceso a la página de TIMU |
| Otras herramientas y APIs | Conectar lo que TIMU ya usa | **Decidida** el 4 de diciembre: C y A, y B solo si hace falta (sección 4.7) | Nosotros: construirla |

## 2. Antes de empezar

**Una sola cuenta de Google Cloud**

Google Maps, el mapa visual de las rutas y Gemini cuelgan de una misma cuenta de Google Cloud de TIMU, con un medio de pago. Google solo cobra por encima de su capa gratuita mensual, y se pueden poner alertas de presupuesto para que avise antes de cualquier cobro.

**Cómo compartirnos los accesos**

- Lo mejor es **darnos un rol** en Wompi y en Google. Así no hace falta enviar contraseñas, y TIMU puede retirar el acceso cuando quiera.
- **En Meta, ninguno** (corregido el 1 de diciembre de 2026). Con 360dialog la conexión la hace TIMU, y agregar al portafolio usuarios que no son de la empresa puede hacer que lo bloqueen.
- Si hay que pasar una llave o una contraseña, por un canal seguro (un gestor de contraseñas o un enlace que caduca), **nunca por WhatsApp ni por correo** en texto plano.

**El dominio timu.com.co**

La plataforma se publicará en timu.com.co, reemplazando la web actual; WhatsApp y Wompi enviarán sus avisos a direcciones de ese dominio, que configuramos nosotros. De TIMU necesitamos que quien administra el dominio, el día del cambio, apunte timu.com.co y www.timu.com.co al servidor de la plataforma **sin modificar los registros del correo de Workspace**. Recomendamos hacer el cambio después de que Meta verifique la empresa y cuando la portada pública esté lista (sección 4.3), para que timu.com.co no se quede sin página de inicio ni se pierdan los enlaces que hoy circulan.

## 3. Integraciones decididas: paso a paso

### 3.1 WhatsApp

> **Reescrita el 5 de diciembre de 2026**, cuando la plataforma quedó lista para 360dialog, y **programada para enviarse a TIMU ese día a las 6:00** como documento aparte (informado por el usuario; el texto final, que él revisó, en `entregas-timu/documentos/2026-12-05-TIMU-conectar-whatsapp.docx`): esta sección es ese texto. Sustituye a la versión del 17 de noviembre y a sus actualizaciones del 22 de noviembre al 4 de diciembre: TIMU eligió el número actual en la aplicación y en la plataforma (coexistencia) con 360dialog (2 de diciembre), y empieza con un solo número, el de Atención al Afiliado, que lleva también las ventas (respuesta 61, 4 de diciembre). El detalle técnico (las variables de cada clave, el webhook de cada número), en [integraciones](integraciones.md#whatsapp-business-la-cloud-api-por-360dialog).

WhatsApp es el canal principal de TIMU con las familias (requisito 6.19), y la plataforma lo usa en casi todos sus procesos, recordatorios, avisos de la ruta, encuestas, el bot comercial y las campañas (requisitos 6.11, 6.17, 6.18, 6.20 y 6.21).

El número de Atención al Afiliado sigue en la aplicación WhatsApp Business del celular y, a la vez, se conecta a la plataforma por medio de 360dialog, el socio de Meta que TIMU eligió. El número de Comercial sigue solo en la aplicación, como hoy, hasta que TIMU decida conectarlo, la plataforma ya está preparada para los dos.

#### Lo que la plataforma hace con WhatsApp

- **Avisos automáticos** con los mensajes aprobados por Meta (plantillas), acceso al portal, bienvenida, cartera, preventivos, ruta del día, encuestas, orientación virtual y campañas (lista al final de esta sección). Salen por el número de Atención al Afiliado.
- **Respeta la regla de Meta de las 24 horas:** fuera de ellas solo salen plantillas aprobadas, dentro, el equipo puede escribir libremente.
- **Bot comercial** (6.11) en el mismo número, atiende a quien escribe y no es de una familia afiliada, le hace preguntas guiadas, lo registra como interesado y lo pasa a un asesor cuando lo pide. **A una familia afiliada no le contesta el bot**, su mensaje queda en la plataforma y el equipo le responde desde la aplicación, como hoy, mientras construimos el menú del afiliado.
- **Lo que el equipo escribe desde la aplicación queda en la plataforma**, en la conversación de la persona, y el bot deja de contestarle hasta que alguien libere la conversación en el panel.
- **Fotos, audios, videos y PDF** que envían las familias quedan guardados con su mensaje y se ven en la conversación, hasta 16 MB cada uno. Este punto no lo pudimos probar con el entorno de pruebas de 360dialog, debido a que este no admite archivos, lo probamos con la cuenta de TIMU el día de la conexión.
- **Estados de cada mensaje:** enviado, entregado, leído o fallido, por destinatario.
- **Bajas:** quien escribe «BAJA», «STOP», «NO MÁS» o «DETENER» deja de recibir mensajes automáticos.
- **Saldo agotado:** si el saldo de 360dialog llega a cero, el Inicio de Administración avisa desde cuándo no sale nada y cuántos mensajes no salieron.
- **Seguridad:** la plataforma comprueba cada mensaje que recibe con una clave secreta que solo conocen 360dialog y la plataforma, y los enlaces de un solo uso no quedan visibles en el historial.

#### Antes de la conexión, el celular del número de Atención al Afiliado

Revisen que en **ese** celular se cumple todo esto (nos enviaron las revisiones el 2 de diciembre, confírmennos que son de este celular):

- La aplicación **WhatsApp Business** (no WhatsApp personal), actualizada (versión 2.24.17 o posterior) y activa hace más de 7 días.
- El número no está conectado a la bandeja de Meta Business Suite ni a Business AI, y en la aplicación no están activados los mensajes de marketing.
- WhatsApp para Windows no sirve como dispositivo enlazado, lo que se escriba desde ahí no llega a la plataforma. Los demás dispositivos enlazados (WhatsApp Web, el computador) se desvinculan al conectar y se vuelven a enlazar.

#### Paso a paso

**1. TIMU abre su cuenta en 360dialog** (hub.360dialog.com), como cliente directo, con un correo corporativo de TIMU. No hace falta darnos acceso, la cuenta es de TIMU.

**2. Los datos de facturación, antes del primer cobro.** En la cuenta, la razón social **TIMU S.A.S.** y el **NIT**. Las facturas no se pueden corregir después.

**3. La tarjeta para la mensualidad.** El plan Regular cuesta **US$ 59 al mes por número**, en dólares, a la tarjeta. Se cobra desde que se conecta el número, el primer cobro trae lo que queda del mes y el mes siguiente, y después se renueva el día 1. No suma IVA.

**4. El saldo para los mensajes, con recarga automática.** Lo que Meta cobra por cada mensaje se paga de un saldo que se carga por adelantado en 360dialog, **uno por número**. Si llega a cero, **dejan de salir todos los mensajes**, también los recordatorios y los avisos de cartera. Por eso recomendamos activar la **recarga automática**, se elige un umbral y un monto, y 360dialog envía un correo de alerta cuando el saldo baja del umbral. Cada recarga con tarjeta paga un 4 %.

**5. Para la conexión,** alguien de TIMU con el celular del número de Atención al Afiliado a mano:

- Inicia la conexión del número en 360dialog y escanea el código desde la aplicación WhatsApp Business.
- Elige el portafolio de Meta **“TIMU S A S”**, el mismo de la verificación de la empresa. **No se puede cambiar después.**
- Si aparece la opción de traer el historial de los chats, no hace falta marcarla, la plataforma no lo guarda, y el historial sigue en la aplicación.

**6. La clave de la API.** En la cuenta de 360dialog, en el número, *API Settings* → *Generate new API Key*. La clave se ve una sola vez, nos la pasan por un medio seguro (un gestor de contraseñas o un enlace que caduca, nunca por WhatsApp ni por correo). Generar otra anula la anterior, si la regeneran, nos avisan y la cambiamos.

**7. Lo que hacemos nosotros:**

- Ponemos la clave en la plataforma (la API Key que generen). Con ella, la plataforma configura sola en 360dialog la dirección que recibe los mensajes de ese número, con su clave secreta, cada vez que se actualiza.
- Registramos en Meta las plantillas, con los textos que TIMU haya aprobado.
- Probamos de punta a punta, enviar y recibir, los estados de entrega, el bot, una foto y un audio, lo que se escribe desde la aplicación y las bajas.

**Después de la conexión**

- Abran la aplicación del celular al menos una vez cada 13 días y no la desinstalen, si queda inactiva, Meta desconecta el número de la plataforma.
- Las listas de difusión de la aplicación quedan solo de lectura, y los mensajes temporales y de “ver una vez” se desactivan.
- La empresa está verificada en Meta desde el 2 de diciembre (captura del 18 de diciembre), así que no hay que pedir la verificación por 360dialog. Meta muestra además el aviso «WhatsApp needs more information», y falta ver qué pide. Antes de la primera campaña a todas las familias comprobamos cuántas personas al día admite la cuenta.

#### El segundo número, cuando lo decidan

El número de Comercial se conecta igual, repitiendo los pasos 3 a 7 para ese número, sin abrir otra cuenta, es **otra mensualidad de US$ 59**, desde el día en que se conecta, con **su propio saldo** (y su recarga automática) y **su propia clave (API Key)**. La plataforma configura también la dirección que recibe sus mensajes. Desde ese día el bot comercial pasa al número de Comercial, el de Atención al Afiliado queda para las familias, y los avisos siguen saliendo por el de Atención al Afiliado.

#### Costo

- **360dialog:** US$ 59 al mes por cada número conectado (US$ 118 con los dos).
- **Meta**, del saldo prepagado, cada aviso o campaña que envía la plataforma, y desde el 1 de octubre de 2026 también las respuestas, después de 1.000 gratis al mes por número. Meta revisa sus tarifas cada trimestre. Lo que el equipo escribe desde la aplicación sigue siendo gratis.

**Mensajes automáticos (plantillas) que Meta tiene que aprobar**

| Momento | Plantillas |
| --- | --- |
| Acceso al portal | Activar la cuenta, recuperar la contraseña, código de ingreso |
| Afiliación | Bienvenida, completar la afiliación (y su recordatorio) |
| Cartera | Cuota vencida, aviso de mora, aviso de congelamiento, aviso de cancelación, plan congelado, plan reactivado, plan cancelado |
| Preventivos | Recordatorio de vacuna o desparasitación |
| Ruta del día | Franja de llegada, médico en camino |
| Después de la atención | Encuesta de satisfacción, seguimiento |
| Orientación virtual | Respuesta del equipo médico |
| Campañas | Las que defina el equipo, por ejemplo, el recordatorio de renovación |

Cada plantilla suele aprobarse en horas, si Meta rechaza una, se ajusta el texto y se vuelve a enviar.

*Las condiciones son las que publican hoy Meta y 360dialog (revisadas del 1 al 5 de diciembre de 2026), las confirmamos el día de la conexión.*

### 3.2 Pagos con Wompi

> **Al 24 de diciembre de 2026** la cuenta de TIMU está activada. Nuestro usuario también, pero al entrar no aparece el comercio de TIMU, y lo estamos revisando. Cuando aparezca, sacamos las llaves de pruebas y comprobamos el cobro automático en el ambiente de pruebas, sin esperar más al asesor.

> **Corrección del 1 de diciembre de 2026** (dicha a TIMU ese día): la documentación de Wompi no pide habilitar tarjetas ni Nequi para el cobro automático, solo DaviPlata. TIMU lo confirma con su asesor; puede no ser lo que más tarda.

**Para qué sirve.** La afiliación en línea con pago, el pago de cuotas y el alta de peludos desde el portal, el cobro automático de cuotas con la tarjeta guardada y la conciliación automática de cada pago (requisitos 6.2 y 6.12, y los pagos en línea de la sección 14).

**Qué tiene que hacer TIMU**

1. Abrir o confirmar la cuenta de comercio en Wompi a nombre de TIMU S.A.S., con la cuenta bancaria donde Wompi deposita el dinero.
2. Darnos un usuario en el panel de comercio de Wompi. Si no es posible, compartirnos por un canal seguro las llaves del **ambiente de pruebas**: llave pública, llave privada, secreto de integridad y secreto de eventos.
3. Pedir a su asesor comercial de Wompi la **habilitación del cobro recurrente** (guardar la tarjeta para cobrar las cuotas solas) y confirmar con qué medios funciona. **Pedirlo ya: es lo que más tarda.**
4. Definir qué medios de pago se ofrecen a las familias (tarjeta, PSE, Nequi, Bancolombia, Daviplata…).
5. Cuando terminemos las pruebas, activar la cuenta de producción y compartirnos sus llaves.
6. Recomendado: negociar la tarifa por volumen. Es el mayor costo de toda la operación digital.

**Qué necesitamos que nos entreguen**

- Acceso al panel o las llaves de pruebas.
- La confirmación de que el cobro recurrente quedó habilitado.
- Las llaves de producción, al final.

**Qué hacemos nosotros**

- Configurar las llaves y la dirección por la que Wompi avisa de cada pago.
- Probar en el ambiente de pruebas: pago aprobado, rechazado, reintento, enlace vencido y cobro recurrente.
- Pasar a producción y vigilar la conciliación de los primeros pagos.

**Costo.** La tarifa general publicada es de 2,65 % + $ 700 + IVA por pago aprobado: unos $ 2.725 en una cuota de $ 60.000. Wompi tiene tarifas menores para otros medios (por ejemplo, QR) y se puede negociar según el volumen.

**Tiempo del trámite.** La cuenta, unos días. El cobro recurrente depende de la aprobación de Wompi: mientras no esté, la plataforma cobra con enlace de pago, pero no cobra sola.

### 3.3 Correo con Google Workspace

> **El 14 de diciembre de 2026** TIMU preguntó si el correo sale por Google Workspace con la cuenta de notificaciones. Sí, y el 15 se le repitieron los pasos de abajo, con los registros concretos. El DKIM de Google ya está publicado, el SPF no incluye a Google y se le dio el corregido, y el DMARC se crea dos días después con `p=none`. La contraseña de aplicación llega por Bitwarden Send. No dependen del servidor de la plataforma. Al 23 de diciembre la cuenta existe, tenemos su contraseña de aplicación y el SPF está corregido. Falta el DMARC, desde el 24.

> **Precisión del 1 de diciembre de 2026** (dicha a TIMU ese día): se empieza con la contraseña de aplicación. Google recomienda la retransmisión, que puede necesitar una dirección fija del servidor: se pasa a ella si el definitivo la tiene. Revisar si ya existe un SPF antes de crear otro, y publicar DMARC al menos 48 horas después de SPF y DKIM.

**Para qué sirve.** Los enlaces para activar o recuperar la cuenta del portal, el enlace para completar la afiliación y los reportes programados con su Excel. WhatsApp sigue siendo el canal principal; el correo es el respaldo (sección 9).

**Qué tiene que hacer TIMU**

1. Crear una cuenta de envío, por ejemplo **notificaciones@timu.com.co** (puede requerir una licencia más de Workspace), o elegir una existente.
2. Activar la verificación en dos pasos de esa cuenta y crear una **contraseña de aplicación** para la plataforma. (Alternativa para el administrador de Workspace: activar el servicio de retransmisión de correo y autorizar la dirección del servidor de la plataforma, que le damos al publicarla.)
3. Publicar en el dominio timu.com.co los registros que certifican el correo: **SPF, DKIM y DMARC** (DKIM se genera en la consola de administración de Workspace). Sin ellos, los correos caen en la carpeta de spam.
4. Decidir el nombre que verá la familia como remitente (por ejemplo, «TIMU»).

**Qué necesitamos que nos entreguen**

- La cuenta de envío y su contraseña de aplicación (o la retransmisión configurada).
- La confirmación de que los registros del dominio están publicados.

**Qué hacemos nosotros**

- Configurar la conexión de la plataforma.
- Probar que los correos llegan a Gmail y a Outlook sin caer en spam.

**Costo.** Incluido en Workspace, salvo la licencia si se crea un usuario dedicado.

**Tiempo del trámite.** Un día. Los registros del dominio pueden tardar hasta 48 horas en surtir efecto.

**Ten en cuenta**

- Una cuenta de Workspace envía hasta unos 2.000 correos al día; sobra para el volumen previsto.

### 3.4 Google Maps: direcciones y orden de las rutas

> **Precisión del 1 de diciembre de 2026** (dicha a TIMU ese día): la segunda clave, la del mapa, admite también la dirección del ambiente de pruebas mientras se prueba, y al publicar solo `timu.com.co` y `www.timu.com.co`.

**Para qué sirve.** Ubicar en el mapa la dirección de cada familia y calcular los tiempos reales entre visitas para proponer el mejor orden de la ruta del día (requisito 6.7).

**Qué tiene que hacer TIMU**

1. Crear un proyecto de Google Cloud a nombre de TIMU (console.cloud.google.com), con su cuenta de facturación.
2. Darnos acceso al proyecto con rol de editor. Si lo prefieren hacer ellos: activar **Geocoding API** y **Routes API**.
3. Configurar una alerta de presupuesto (por ejemplo, US$ 50 al mes) para que Google avise antes de cualquier cobro.

**Qué necesitamos que nos entreguen**

- Acceso al proyecto, o una clave restringida a esas dos APIs y al servidor de la plataforma.

**Qué hacemos nosotros**

- Crear y restringir la clave.
- Ajustar el cálculo de tiempos a la Routes API: la que usa hoy la plataforma quedó como versión antigua y puede no estar disponible en un proyecto nuevo.
- Probar con direcciones reales de las familias.

**Costo.** Hoy cabe en la capa gratuita mensual de Google. Con 5.000 familias se estiman unos US$ 50 al mes, y la plataforma tiene un tope diario que impide pasar de unos US$ 250 al mes.

**Tiempo del trámite.** Un día.

### 3.5 Inteligencia artificial con Gemini

**Para qué sirve.** El bot comercial de WhatsApp responde dentro del guion aprobado y pasa a un asesor cuando la pregunta se sale de él; y en la orientación virtual, la IA redacta un borrador que siempre revisa y aprueba un profesional (requisitos 6.11 y 6.17, y la IA de apoyo de la sección 14).

**Qué tiene que hacer TIMU**

1. En el mismo proyecto de Google Cloud, activar la API de Gemini en la **capa de pago**. La capa gratuita usa los datos para mejorar los productos de Google, y con datos personales y clínicos eso choca con la Ley 1581.
2. Darnos acceso al proyecto (o la clave de la API).

**Qué necesitamos que nos entreguen**

- Acceso al proyecto con Gemini activado en la capa de pago.

**Qué hacemos nosotros**

- Adaptar la conexión de la plataforma a Gemini (hoy funciona con otro proveedor de IA).
- Probar los guiones y los borradores con sus casos de evaluación antes de activarlos.
- Fijar el presupuesto mensual: al agotarse, la plataforma sigue funcionando sin IA.

**Costo.** Centavos al mes con el volumen actual (unos US$ 0,33; unos US$ 3 al mes con 5.000 familias).

**Tiempo del trámite.** Un día para la cuenta.

## 4. Por decidir: opciones

> **Decidido por TIMU el 4 de diciembre de 2026** (respuesta 46): el mapa, la A; el calendario, la A y la C; las hojas de cálculo, la A; los formularios, la A; las redes, la A y la C; las otras herramientas, la C y la A, y la B solo si hace falta. La portada sigue por definir. Las opciones se dejan como se entregaron.

En cada caso recomendamos la opción que mejor cumple el documento de requerimientos de TIMU, no la que sea más fácil de construir para nosotros. Al lado de cada título va el requisito que la pide.

### 4.1 Mapa visual de las rutas

> **Decidido: opción A, Google Maps dentro del panel** (informado el 21 de noviembre de 2026). TIMU activa **Maps JavaScript API** en el mismo proyecto de Google Cloud, o nos da acceso para hacerlo. Nosotros creamos una clave aparte para el mapa, restringida a timu.com.co, construimos el mapa y dejamos en Google un límite diario de cargas. Google da 10.000 cargas del mapa gratis al mes y cobra US$ 7 por cada 1.000 de más; con ese límite, el mapa no pasa de lo gratuito. Si un día se alcanzara, el mapa no se mostraría ese día, pero las rutas seguirían funcionando.

Requisito 6.7: «visualizar usuarios/servicios en un mapa y proponer una secuencia de atención que optimice desplazamientos». Hoy la plataforma ya propone la secuencia, y cada parada abre la navegación del celular, pero no dibuja el mapa dentro del panel.

#### Opción A: Google Maps dentro del panel

**A favor**

- Usa la misma cuenta y los mismos datos con que se ubican las direcciones y se calculan las rutas: lo que se ve en el mapa coincide con lo que se planificó.
- Puede dibujar el recorrido por las calles, en el orden propuesto.
- Cumple el 6.7 completo: el mapa y la secuencia, sobre el mismo dato.
- Tiene una capa gratuita mensual.

**En contra**

- Por encima de la capa gratuita, Google cobra por carga del mapa.
- Más dependencia de un solo proveedor.

#### Opción B: Mapa abierto (OpenStreetMap) con un proveedor de mapas

**A favor**

- No depende de Google para el mapa.
- Costo predecible con el proveedor que se contrate.

**En contra**

- Hay que contratar otro proveedor y, para dibujar el recorrido por las calles, otro servicio de rutas.
- Dos fuentes de datos (la de Google para las direcciones y la del mapa) que no siempre coinciden.
- Las condiciones de Google para mostrar sus datos sobre mapas de otros han cambiado con los años: habría que revisarlas.

#### Opción C: Seguir sin mapa

Cada parada abre la navegación del celular, como hoy.

**A favor**

- Sin costo adicional.

**En contra**

- No cumple la parte de «visualizar en un mapa» del 6.7.

> **Nuestra recomendación:** **Opción A.** Es la que cumple el 6.7 completo, con el mapa y la secuencia sobre los mismos datos con que se planifica la ruta.

### 4.2 Calendario

> **Decidido: opciones A y C juntas** (respuesta de TIMU del 4 de diciembre de 2026). Cada integrante del equipo se suscribe a su agenda desde su calendario, y las familias reciben la invitación con la confirmación de su cita. Sin sincronización con las cuentas de Google Calendar (opción B). Está por construir.

Sección 9: «Google Calendar u otros calendarios»; y el 6.5 pide «generar confirmaciones». La propuesta lo incluye en la implementación; falta decidir cómo.

#### Opción A: Calendario al que el equipo se suscribe

Cada médico y operaciones añaden un enlace a su Google Calendar, Outlook o el calendario del celular, y ven sus servicios y sus rutas, que se actualizan solos.

**A favor**

- Funciona con Google y con cualquier otro calendario: cumple el «u otros calendarios».
- No pide acceso a las cuentas personales del equipo.
- La agenda sigue mandando desde la plataforma: una sola fuente de verdad.

**En contra**

- Es de solo lectura: no se agenda desde el calendario.
- Los calendarios refrescan una suscripción cada cierto tiempo (Google puede tardar varias horas): un cambio de última hora se ve antes en la plataforma.

#### Opción B: Sincronización con Google Calendar

La plataforma crea y mueve los eventos en el calendario de cada persona.

**A favor**

- Los cambios aparecen casi al instante.
- Podría tener en cuenta lo que cada profesional tiene ocupado en su calendario.

**En contra**

- Solo sirve con Google.
- Cada persona tiene que autorizar su cuenta, y hay que decidir qué pasa si alguien edita el evento en su calendario (dos lugares donde se cambia lo mismo).
- Más desarrollo y más puntos de falla.

#### Opción C: Invitación de calendario en las confirmaciones

A la familia le llega su cita como evento de calendario, junto con la confirmación.

**A favor**

- Cumple el «generar confirmaciones» del 6.5 con cualquier calendario.

**En contra**

- Es un complemento: no resuelve la agenda del equipo.

> **Nuestra recomendación:** **Opciones A y C juntas**: cubren «Google Calendar u otros calendarios» y las confirmaciones, sin dar a la plataforma acceso a las cuentas personales. Pasaríamos a la opción B solo si el equipo trabaja su agenda en Google Calendar y necesita ver allí los cambios del día al instante.

### 4.3 La portada pública en timu.com.co

> **Decidido por TIMU el 14 de diciembre de 2026**, la opción A. Se conserva la web actual y el dominio cambia cuando la portada nueva esté lista y revisada. La portada que hoy se ve en el ambiente de pruebas no es la definitiva. El diseño lo entrega una diseñadora y se aplica después, y sobre él TIMU puede pedir que cambien los textos, las fotos, la composición o las secciones. El dominio se administra en Hostinger. Las opciones se dejan como se entregaron.

Sección 9: «página web»; el 6.12 pide conectar formulario, pago, afiliación y contrato; y el 6.11, que lo que se ofrece respete la ciudad y la disponibilidad de cada plan. Como la plataforma reemplazará la web actual en timu.com.co, la plataforma tiene que traer su propia portada pública: lo que ve quien entra a timu.com.co sin ser familia ni equipo.

La portada pública llevaría los **planes con sus precios y su disponibilidad por ciudad**, leídos del catálogo de la plataforma (el mismo con el que se cobra), el botón para afiliarse en línea con el plan elegido, **Nosotros**, la clínica, los aliados y el contacto, con el botón de WhatsApp. Lo que hay que decidir es cuánto de esto tiene que estar listo antes de cambiar el dominio.

#### Opción A: Portada completa antes del cambio de dominio

Se construye la portada con todo su contenido y se redirigen los enlaces de la web actual (/planes/, /nosotros/…) a su página nueva. El dominio cambia cuando la portada está lista y Meta ya verificó la empresa.

**A favor**

- timu.com.co nunca se queda sin página de inicio.
- Cumple el 6.11 y el 6.12 con una sola fuente de verdad: un cambio de precio en la plataforma cambia la web.
- No se pierden los enlaces que circulan en redes y en buscadores.

**En contra**

- Depende de que TIMU entregue los contenidos, las fotos y los precios oficiales.
- El cambio de dominio espera a que todo esté listo.

#### Opción B: Portada mínima y cambio pronto

Se cambia el dominio con una portada corta (los planes del catálogo, afiliarse y contacto), y lo demás (Nosotros, clínica, aliados) se añade después. Los enlaces viejos llevan a la portada.

**A favor**

- El dominio cambia antes.
- Cumple desde el primer día lo que piden el 6.11 y el 6.12: planes del catálogo y afiliación en línea.

**En contra**

- Durante un tiempo desaparece información que hoy está en la web (Nosotros, clínica, aliados).
- Sigue dependiendo de los precios oficiales.

#### Opción C: Cambio sin portada

El dominio cambia ya, y quien entra a timu.com.co ve el ingreso a la plataforma.

**A favor**

- No hay nada que construir antes del cambio.

**En contra**

- TIMU se queda sin web pública: quien busca los planes no los encuentra.
- Se rompen los enlaces que circulan en redes y en buscadores.
- Si Meta aún no ha verificado la empresa, la verificación puede complicarse: Meta usa la web como prueba del negocio.

> **Nuestra recomendación:** **Opción A.** Es la que cumple la sección 9, el 6.11 y el 6.12 sin dejar a TIMU sin web en ningún momento. Si los contenidos tardan, la B es un paso intermedio aceptable, siempre después de la verificación de Meta.

### 4.4 Hojas de cálculo

> **Decidido: opción A, exportar e importar Excel o CSV** (respuesta de TIMU del 4 de diciembre de 2026). Sin sincronización con Google Sheets.

Sección 9: «hojas de cálculo»; el 6.20 pide exportar las encuestas a Excel; la sección 10, migrar la información actual; y la 11, poder exportar los datos.

#### Opción A: Exportar e importar archivos (Excel o CSV)

Cada listado (familias, cartera, encuestas…) se descarga en Excel, y la información que TIMU tiene hoy en hojas se importa a la plataforma.

**A favor**

- Cubre el 6.20, la migración (10) y la exportación de datos (11).
- Los datos siguen viviendo en la plataforma, con sus permisos y su registro de quién hizo qué.
- Sin dependencia de un tercero.

**En contra**

- El archivo descargado es una foto de ese momento: no se actualiza solo.

#### Opción B: Sincronización en vivo con Google Sheets

**A favor**

- Una hoja siempre al día para quien trabaja en Sheets.

**En contra**

- Copia datos personales y de pago fuera de la plataforma: se pierden sus permisos y su trazabilidad, y complica el cumplimiento de la Ley 1581.
- Si alguien edita la hoja, hay dos lugares donde se cambia lo mismo.
- Más desarrollo.

> **Nuestra recomendación:** **Opción A.** Usaríamos la B solo para un reporte concreto que el equipo necesite en vivo y que no tenga datos personales.

### 4.5 Formularios

> **Decidido: opción A, los formularios de la plataforma** (respuesta de TIMU del 4 de diciembre de 2026). Falta que TIMU nos entregue el inventario de los formularios que usa hoy, también los de Google Forms.

El 6.1 lo marca como requerimiento crítico: lo que la familia llena en un formulario tiene que entrar solo a su perfil. El 6.9 pide la autorización de preventivos por formulario, y el 6.12, la afiliación desde el formulario. La plataforma ya tiene sus propios formularios (registro en línea con pago, afiliación asistida, autorización de preventivos desde el portal, encuestas y alta de peludos), y todos llenan el perfil solos.

#### Opción A: Reemplazar los formularios externos por los de la plataforma

Los formularios que TIMU usa hoy en otras herramientas (por ejemplo, Google Forms) se retiran y se usan los de la plataforma.

**A favor**

- Cumple el 6.1 sin reprocesos: el dato entra validado y al perfil correcto.
- Una sola fuente de verdad.

**En contra**

- Hay que cambiar los enlaces que hoy circulan.

#### Opción B: Conectar los formularios externos

Las respuestas de los formularios actuales entran a la plataforma.

**A favor**

- No cambia lo que las familias ya conocen.

**En contra**

- El dato llega sin validar (documento, teléfono, ciudad) y hay que emparejarlo con la familia correcta.
- Si alguien cambia una pregunta del formulario externo, la conexión se rompe.
- Un desarrollo por cada formulario.

> **Nuestra recomendación:** **Opción A.** Para planearla necesitamos el inventario de los formularios que TIMU usa hoy.

### 4.6 Redes sociales

> **Decidido: opciones A y C** (respuesta de TIMU del 4 de diciembre de 2026): el origen de cada interesado (WhatsApp, Instagram, Facebook, página web, referidos u otro) y los formularios de anuncios de Facebook e Instagram. Por ahora sin los mensajes directos (opción B). Está por construir.

Sección 9: «redes sociales, cuando técnicamente sea posible»; el 6.11 habla de atender a quien llega «por WhatsApp u otros canales»; y el dashboard de la sección 8 pide la fuente de cada interesado.

#### Opción A: Registrar de qué red llega cada interesado

Enlaces marcados por red social, y el campo «origen» del interesado.

**A favor**

- Cumple la «fuente del lead» del dashboard (sección 8) con poco desarrollo.

**En contra**

- No trae las conversaciones de las redes a la plataforma.

#### Opción B: Mensajes directos de Instagram y Facebook en la plataforma

Los mensajes de Instagram y Facebook llegan a la misma bandeja de conversaciones que WhatsApp, con la misma cuenta de Meta.

**A favor**

- Atiende el «u otros canales» del 6.11 en un solo lugar, con el historial en la ficha.

**En contra**

- Desarrollo adicional.
- Requiere permisos y una revisión de la aplicación por parte de Meta.

#### Opción C: Formularios de anuncios de Facebook e Instagram

Si TIMU pauta con formularios de anuncios, cada contacto entra solo al embudo comercial, con su origen.

**A favor**

- Cada interesado de la pauta llega a la plataforma sin digitarlo.

**En contra**

- Solo sirve si hay pauta, y requiere desarrollo y permisos de Meta.

> **Nuestra recomendación:** **Opción A siempre.** Además, la B si una parte importante de los interesados escribe hoy por Instagram o Facebook, o la C si TIMU pauta con formularios de anuncios. Para decidirlo necesitamos saber de dónde llegan hoy los interesados.

### 4.7 Otras herramientas y APIs externas

> **Decidido: C y A, y B solo cuando sea necesario** (respuesta de TIMU del 4 de diciembre de 2026). La conexión estándar está por construir.

Sección 9: «APIs externas» y «otras herramientas actualmente utilizadas por TIMU»; el 6.2 menciona la plataforma externa que hoy genera las tareas de cobro; y la sección 10, la migración. El primer paso es un **inventario** de lo que TIMU usa hoy: esa plataforma de tareas de cobro, las hojas de cálculo, los formularios, la contabilidad, la facturación electrónica y cualquier otra.

#### Opción A: Una conexión estándar para cualquier herramienta

La plataforma da claves de acceso a otros sistemas y avisa automáticamente cuando pasa algo (un pago aprobado, una afiliación nueva…). Cualquier herramienta, o servicios como Zapier o Make, se conecta por ahí.

**A favor**

- Cumple las «APIs externas» para cualquier herramienta, también las futuras, sin rehacer la base (sección 3).
- TIMU controla quién accede y puede retirar cada clave.

**En contra**

- Desarrollo inicial.
- Cada herramienta concreta aún hay que configurarla.

#### Opción B: Un conector a la medida para cada herramienta

**A favor**

- Integración más profunda con una herramienta concreta.

**En contra**

- Un desarrollo por herramienta; si la herramienta cambia, se rehace.

#### Opción C: Reemplazar y migrar

Lo que la plataforma ya hace (por ejemplo, las tareas de cobro del 6.2) se deja de hacer en la herramienta externa y sus datos se migran.

**A favor**

- Elimina la doble digitación, que es el objetivo del documento de requerimientos.

**En contra**

- Hay que planear la migración y el cambio de hábito del equipo.

> **Nuestra recomendación:** **La C para lo que la plataforma ya cubre, la A como base para el resto**, y la B solo para algo crítico que lo necesite (por ejemplo, la facturación electrónica, si aplica). Lo definimos con el inventario.

## 5. Lista de pendientes para TIMU

**Empezar ya (son los trámites más lentos)**

- La empresa ya está verificada en Meta (2 de diciembre de 2026). Falta ver qué pide el aviso «WhatsApp needs more information».
- La captura de cómo sale nuestro usuario de Wompi en «Roles y Usuarios».
- El concepto del asesor jurídico sobre guardar los datos en Estados Unidos.

**Esta semana**

- Crear una cuenta para nosotros en timu.com.co y darle los dos roles en el proyecto de Google Cloud (Escritor y Administrador de IAM de proyecto), porque su organización no admite correos de otro dominio. Las API de Maps y Gemini ya están activadas, y Maps JavaScript API la activamos nosotros con ese acceso.
- Crear la cuenta de GitHub y, desde ella, la organización de TIMU.
- Publicar el DMARC en el dominio, desde el 24 de diciembre. La cuenta de envío, su contraseña, el SPF y el DKIM ya están.
- El dominio timu.com.co se administra en Hostinger (respondido el 14 de diciembre de 2026). El día del cambio, quien administra la cuenta apunta timu.com.co y www.timu.com.co a la plataforma sin tocar los registros del correo. El alojamiento de la web actual se cancela cuando les avisemos, después del cambio.

**Para decidir**

- Las 34 preguntas del recordatorio del 25 de diciembre de 2026. De las integraciones, nada. La portada la decidió TIMU el 14 de diciembre de 2026 (4.3), y las demás el 4 de diciembre.

**Para entregarnos**

- El inventario de herramientas, formularios y hojas de cálculo que se usan hoy.
- Una muestra de lo que exportan de Notarius y de Excel.
- Los 22 textos de los mensajes automáticos de WhatsApp, aprobados o corregidos (enviados el 25 de diciembre de 2026).
- La política de tratamiento de datos en PDF. La misión, la visión, el ADN y los logos de los aliados llegaron el 19 de diciembre de 2026, los datos de los aliados se completaron el 21, y las fotos ya las tenemos.

*Las tarifas de terceros son aproximadas, consultadas en noviembre de 2026, sin IVA. Las fija cada proveedor (Meta, Wompi, Google) y pueden cambiar.*
