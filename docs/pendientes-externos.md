# Pendientes externos para cerrar requisitos

Lo que falta **fuera del código**, o detrás de un tercero o de una decisión de TIMU, para dar
por cerrada la revisión de un requisito. El código y sus pruebas ya están; esto es lo que no
se puede resolver desde el repositorio. Se tacha cuando se resuelve.

Lo que falta **dentro** del código está en [lo que falta en el código](pendiente-en-el-codigo.md);
cómo funciona cada integración, en
[integraciones](integraciones.md). Los requisitos se citan por su número en el [documento de
requerimientos](documento-requerimientos-funcionales.md), la fuente de verdad junto con lo que TIMU responde
a nuestras preguntas.

Lo que TIMU tiene que hacer para cada integración (Meta, Wompi, Google, Workspace, el dominio) está
paso a paso en el documento para la cliente, [integraciones para TIMU](integraciones-timu.md); las
decisiones y lo que falta de nuestro lado, en [integraciones](integraciones.md#decisiones-del-2026-11-16).
Lo que se corrigió el 2026-12-01 va marcado en los dos: ya no se pide ningún rol en el portafolio de Meta.
360dialog, el proveedor de WhatsApp que TIMU eligió el 2026-12-02, respondió por escrito ese día que
acepta números de Colombia y qué incluye su plan (P-18 del [anexo](auditoria-requisitos/anexo-propuesta.md);
[integraciones](integraciones.md#360dialog-lo-verificado-el-2026-12-02)). El asesor de
Wompi contestó el 2026-12-22 cómo se crea una fuente de pago, y no si la cuenta de TIMU la tiene
habilitada. La documentación solo pide activar DaviPlata, así que se comprueba en el sandbox (decidido con
el usuario el 2026-12-23).

## Valores provisionales

Decidido con el usuario el 2026-11-15: cada pendiente que depende de una decisión de TIMU tiene en
el código un **valor provisional** para que la plataforma funcione entera mientras tanto. **La
regla:** un valor provisional sigue **PENDIENTE** aunque funcione, y ninguno se tacha ni se marca
resuelto hasta que se informe explícitamente que TIMU dio el valor oficial. Al recibirlo se cambia
el código, se anota la fecha y quién lo confirmó, y solo entonces se tacha.

Lo que TIMU tiene que responder se le preguntó en una sola lista, enviada el 2026-11-30; qué número
corresponde a cada pendiente está en [preguntas para
TIMU](auditoria-requisitos/preguntas-para-timu.md), y lo de los valores de esta tabla, en la parte 5 de
esa lista. La respuesta a sus documentos 03 y 04 (enviada el 2026-12-01) sigue con las preguntas 47 a
58. **Al construir una [unidad del plan](auditoria-requisitos/plan-de-arreglos.md), cada valor
provisional que se decidió con ella entra en esta tabla con el número de su respuesta** (los días de
los avisos de mora, la lista vigente al renovar, los 30 días de «más adelante», cuándo calla el
bot…).

| Pendiente de TIMU | Valor provisional | Dónde vive | Estado |
| --- | --- | --- | --- |
| Cuándo contesta el bot y cuándo una persona, con el número en la app y en la plataforma (I-12) | Cuando alguien del equipo escribe desde la app de WhatsApp, la conversación pasa a un asesor, como cuando la persona lo pide: el bot calla hasta que alguien la libera en el panel, y se crea la tarea «pasar a asesor». A la persona no se le dice nada. Decidido con el usuario el 2026-12-03 | `escribe_una_persona` (`comercial/conversacion.py`) | PENDIENTE |
| Precios de los planes | Colita Feliz $35.500, Mi Amigo Fiel $69.000 y Amigos por Siempre $98.000 al mes por un peludo (los del manual y de la página de cada plan), con su escala por número de peludos y los periodos largos. El documento 03 (II.3) nombra tres listas de precios de servicios (Particulares, Amigo Fiel y Amigos por Siempre), sin valores y sin Colita Feliz. | `backend/scripts/seed.py` (`PLANES_TIMU`); desplegado, el administrador los da de alta | PENDIENTE |
| En qué ciudades se vende cada plan | Los tres en los diez municipios del Valle de Aburrá, y Colita Feliz y Mi Amigo Fiel también en Bogotá. La respuesta 53 (2026-12-04) dice en qué municipios se afilia, sin distinguir planes. Que Amigos por Siempre no se venda en Bogotá no lo dice TIMU en nada de lo recibido, ni en su web ni en el plegable (buscado el 2027-01-01). Estaba así desde el 2026-11-10 | `backend/scripts/seed.py` (`PLANES_TIMU`); desplegado, el administrador pone las ciudades de cada plan | PENDIENTE |
| Coberturas, topes y frecuencias de cada plan | Las del plegable 2026 donde lo dice: consultas a domicilio al mes, una en Mi Amigo Fiel y dos en Amigos por Siempre; la hospitalización, como atención en clínica aliada, al 40 % en Mi Amigo Fiel y al 80 % en Amigos por Siempre. **Colita Feliz también está en el plegable** (esta fila decía que no, corregido el 2026-12-25): al 30 %, dos consultas al mes, la vacunación, y la hospitalización hasta el segundo día. Lo que no dice (el cupo de las vacunas, la desparasitación, la consulta en la clínica, controles, orientación virtual y el cupo de la atención en clínica aliada), los cupos de prueba de la siembra (decidido con el usuario el 2026-11-16; la consulta en la clínica, cuatro al año, el 2026-11-18 con `DEU-14`). **Respuesta 68** (2026-12-10): la consulta es una sola del plan, a domicilio, en la clínica, en una aliada o por reembolso; **decidido con el usuario ese día**, como lectura nuestra que se le dijo a TIMU ese día para que la corrija si no es así, que las consultas del plegable son las consultas médicas del plan y el cupo de prueba de la clínica desaparece (hecho el 2026-12-20, unidad 72b, migración 0101). | `backend/scripts/seed.py` (`BENEFICIOS` y `DEL_PLEGABLE`), que también usa `datos_demo`; desplegado, el administrador los da de alta | PENDIENTE |
| Términos y condiciones publicables | Ninguno: la plataforma no enlaza un documento de términos que no existe. El catálogo de planes tiene ya el campo para enlazarlo (`terminos_url`, solo https; R3-PUB-02), vacío | — | PENDIENTE |
| WhatsApp de contacto que ven la portada y quien se afilia (registro en línea, pago rechazado) | `+573000000000`, **ficticio**, en local y en staging, donde lo siembra `datos_demo` (se niega a correr en otro entorno). Hasta el 2026-12-14 esta fila decía «solo en local», y quien abre la portada de staging lo ve. En producción el campo empieza vacío y, vacío, la portada y el registro no ofrecen WhatsApp. Desde `R3-PUB-04` ya no es la variable `WHATSAPP_CONTACTO_PUBLICO` (y su guarda de arranque), sino un dato de Administración: nadie debe escribir allí el ficticio. El chat comercial es el número de Comercial y urgencias (respuesta 54, 2026-12-04): es el que corresponde a la portada y al registro, y lo escribe Administración. **Con la respuesta 61** (2026-12-04: un solo número conectado, el de Atención, que lleva también las ventas), es el de Atención mientras sea el único: quien escribe al de Comercial no llega al bot ni a la plataforma | Administración → Datos de TIMU (`institucional`); `scripts/datos_portada.py` | PENDIENTE |
| Contrato de afiliación y sus condiciones generales | Las condiciones de `afiliaciones/documento.py` (`CONDICIONES`, versión `2026-11-provisional`): las firma el contrato y las muestra el modelo que la familia lee antes de pagar. **Pedirle a TIMU sus contratos reales** (decidido con el usuario el 2026-11-17). Dicen que al pagar la afiliación se reactiva sola, y TIMU describe una espera y una cancelación a los treinta días (documento 03); **la espera la confirmó el 2026-12-04**: 24 horas hábiles después de confirmado el pago, y las condiciones lo dicen desde la versión `2026-12-provisional` (unidad 64, 2026-12-05), con los cinco días de gracia y la cancelación a los treinta; si Administración cambia esos días en las reglas, el texto cambia de versión. Desde la `2026-12-17-provisional` (unidad 8d-3, decidido con el usuario ese día) el modelo que se lee antes de pagar dice que el plan empieza al aprobarse la afiliación y que el contrato se genera si se aprueba, sin hablar de firma. Desde la `2027-01-01-provisional` (unidad 13, parte 4) dice los topes, el copago y el detalle de cada beneficio, cómo se cuentan los cupos, dónde se atiende en el municipio, lo que se cobra al agregar un peludo o cambiar de plan, y que el contrato no se actualiza. Los ya generados no se tocan, porque son la prueba de lo que se aceptó (decidido con el usuario ese día). Una afiliación aceptada con una versión y aprobada después de cambiarla lleva la nueva en el PDF, y va en la unidad 76. **Qué les aplica a quienes firmaron esta versión** se decide con TIMU y su asesor al traer el contrato real. | `backend/app/modules/afiliaciones/documento.py` | PENDIENTE |
| Carencia y exclusiones de cada plan, que el registro en línea dice de frente | Las exclusiones, la nota legal del manual de marca de TIMU («Excluye preexistencias. Los beneficios no se acumulan y los topes aplican por episodio.»). Iguales en los tres planes (decidido con el usuario el 2026-11-17: campos nuevos en el catálogo con texto provisional). La carencia ya no dice nada. Hasta el 2026-12-25 decía «Sin periodo de carencia.», encima de beneficios adicionales que sí la tienen. La espera al reactivar que describe TIMU (documento 03) se parece a una carencia y no está en esas condiciones. **La web de TIMU dice otra cosa** (leída el 2026-12-25, editada en marzo de 2026). En Mi Amigo Fiel y Amigos por Siempre los servicios empiezan a los 30 días, con un 44 % de la consulta durante el primer mes, y en Colita Feliz a las 24 horas en casa y a los 30 días en clínica. Se le preguntó ese día si sigue vigente (pregunta 12), y mientras tanto no se carga ningún valor. **La web no es la fuente de la verdad** (dicho por el usuario el 2026-12-25), y de la carencia los documentos y las respuestas de TIMU solo dicen que existe (66). Desde ese día la plataforma la aplica por beneficio y en días enteros (unidad 13, parte 3). Si la 12 distingue casa y clínica, o cubre una parte el primer mes, hay que cambiarlo, porque hoy un beneficio tiene una sola carencia y hasta que acaba no cubre nada. **Antes de cargar un valor se cierran las unidades 14 y 60.** Un valor nuevo vale desde que se guarda, también para quien se afilió hace menos de esos días, aunque su contrato no lo dijera. Por eso se carga antes del primer contrato real o se decide qué pasa con ellos | `backend/scripts/datos_demo.py` (`CONDICIONES`); desplegado, el administrador las escribe en Administración → Planes | PENDIENTE |
| Cuándo empieza el año de un cupo «al año» (pregunta 11) | En enero, para todos los planes. El otro valor, `afiliacion`, lo cuenta desde el aniversario del contrato. Un cupo «al mes» es siempre el mes calendario. Contando desde enero, quien se afilia en noviembre tiene un cupo entero hasta diciembre y otro en enero | `CUPO_ANUAL_EMPIEZA` (`core/config.py`, `.env.example`), que solo lee `servicios/cobertura.py` | PENDIENTE |
| A qué mes se cuenta una cita que cambia de mes (pregunta 69) | Al mes en que se hace, la mueva TIMU o la pida la familia. **TIMU respondió el 2026-12-29 la regla general**, las consultas no se acumulan ni pasan al mes siguiente, y es oficial. Lo que sigue pendiente es el caso de la visita que mueve TIMU, que no contestó. Queda nuestra lectura, que vale igual, y se le dice para que la corrija si no es así (decidido con el usuario el 2027-01-01). Si TIMU pasa a enero la única consulta de diciembre, la familia ya no tiene la de enero, y el panel se lo dice al equipo antes de moverla. A un mes gastado, el equipo la mueve sabiéndolo | `al_mover` (`servicios/service.py`), con el conteo de `servicios/cobertura.py` | PENDIENTE |
| Desde cuándo cuenta la carencia de un peludo (pregunta 12) | Desde el día en que ese peludo se afilió, también el que se agrega a un plan ya activo. Cambiar de plan no la reinicia, y quien vuelve tras cancelar empieza de nuevo, que es lo único que dice TIMU (documento 03, I.1.10). Agregar uno no se permite con el contrato en mora ni congelado | `afiliaciones_mascota.afiliado_desde`, `servicios/cobertura.py` y `afiliaciones/altas.py` | PENDIENTE |
| Qué puede hacer la familia que lo necesita en carencia | Pedirlo como servicio particular y pagarlo, lo que TIMU respondió para quien está sin cobertura (48 y el mensaje del 2026-12-04). Es lectura nuestra, decidida con el usuario el 2026-12-25. El equipo no puede agendarlo a mano ni hacer una excepción en la plataforma, y mientras no exista AD-02 lo lleva por fuera | `COMO_PARTICULAR` (`portal/service.py`) | PENDIENTE |
| Cobro del alta de un peludo desde el panel | No cobra el periodo en curso: el valor nuevo corre desde la siguiente cuota no emitida. **El contrato lo dice** desde el 2027-01-01, y el portal sí lo cobra al agregarlo. Si TIMU los iguala, cambia también la condición 4 | `cartera/contratos.py` | PENDIENTE |
| ~~Qué familias agendan la consulta en la clínica de TIMU (6.5)~~ | ~~Las de los diez municipios del Valle de Aburrá donde TIMU afilia (respuesta 53), en la clínica de Laureles (decidido con el usuario el 2026-12-08, pregunta 67). **TIMU respondió el 2026-12-10** que Girardota y Barbosa, por reembolso en general, pueden ir a consulta a la clínica de TIMU; el usuario lo dio por oficial para los diez ese día (si pueden los más lejanos, pueden todos). Bogotá, en la fila de abajo~~ | `ciudades.a_la_clinica` (migración 0078), que Administración cambia en «Ciudades con cobertura» | RESUELTO |
| ~~Dónde y cómo tiene la consulta en la clínica una familia de Bogotá (6.5, 6.22)~~ | ~~**TIMU respondió el 2026-12-10** (67) que en Bogotá hay una clínica aliada, y a quien le queda lejos se le deja también el reembolso; y (68) que **se pide directamente a TIMU, que la gestiona en la aliada, y gasta la consulta médica del plan**, como lo provisional de ese día. Construido en la unidad 72b (2026-12-21); qué aliada es la registra Administración, y hasta entonces no se le ofrece a nadie en producción~~ | `servicios.sin_la_clinica`; `aliadas.emitir` | RESUELTO |
| Qué plan recomienda el bot comercial | Mi Amigo Fiel, el plan principal según el manual (sección 4), para cualquier ciudad, especie y número de peludos | Reglas `plan.recomendacion` (`reglas/datos.py` y su migración) | PENDIENTE |
| Proveedor de la IA | Mientras se migra a Gemini, `claude-haiku-5-5`, el económico de la comparativa. El modelo elegido, `gemini-3.1-flash-lite`, puede retirarse desde el 2027-05-07; su reemplazo, `gemini-3.5-flash-lite`, cuesta US$ 0,30 y 2,50 por millón, frente a 0,25 y 1,50 | `IA_MODELO` (`core/config.py`, `.env.example`) | PENDIENTE |
| Tope de gasto mensual de la IA | US$ 50, el valor con que se arrancó; Administración lo cambia en la pestaña de IA (2026-11-20). A TIMU se le propuso el 2026-12-01 dejarlo en US$ 5, como su saldo prepago; sin respuesta | fila de `configuracion_ia` (migración 0058) | PENDIENTE |
| Si Gerencia recibe tareas (aprobaciones, escalamientos) | No: Gerencia mide y no opera, sin bandeja de tareas; una tarea solo se asigna a quien ve su área (Comercial; Atención al Afiliado para servicio al cliente; Administración para operaciones y cartera, desde la unidad 59; médico) (2026-11-20). El documento 03 (I.8) le lleva «asuntos que requieren decisión» en el tablero mensual, sin decir si quiere tareas. | `AREAS_POR_ROL` (`tareas/service.py`) | PENDIENTE |
| Campañas por correo y segmentos fuera de las campañas (6.16, 6.18) | Las campañas salen solo por WhatsApp, el canal principal según el documento, aunque la plataforma ya envía correos para otras cosas; y los segmentos solo se usan en campañas, no en seguimiento, reportes ni acciones comerciales, que 6.16 también nombra (2026-11-20) | `campanas/service.py` (`_validar`), `campanas/segmentos.py` | PENDIENTE |
| ~~En qué ciudades opera TIMU (dónde se puede afiliar una familia)~~ | ~~Bogotá y Medellín con su área metropolitana (Envigado, Itagüí, Sabaneta, Bello, La Estrella, Caldas, Copacabana, Girardota, Barbosa); las demás del catálogo, desactivadas (2026-11-20). El administrador activa otra en Catálogos. El documento 03 (I.2.1) da nueve zonas sin reembolso (se entiende que las de cobertura directa), sin Copacabana, Girardota ni Barbosa, y reembolsos fuera de ellas ([lo que respondió TIMU](auditoria-requisitos/respuestas-de-timu.md), punto 5).~~ **Resuelto el 2026-12-04**: TIMU dio esa misma lista como oficial (respuesta 53), así que el código no cambia. En Copacabana, Girardota y Barbosa la atención «podrá» ser por reembolso (AD-01, sin construir): qué se atiende allí es la pregunta 63, respondida el 2026-12-04: en Girardota y Barbosa no hay personal domiciliario, y en Copacabana solo la zona céntrica y con cita programada (fila de abajo) | Migración 0060 y `activa` en `catalogos/datos.py` | RESUELTO |
| Plantillas de WhatsApp aprobadas en Meta | Sin plantilla aprobada, ese mensaje no sale por WhatsApp (el enlace de activación y el de la afiliación salen también por correo). Cuáles faltan y qué deja de salir sin cada una lo dice el Inicio del administrador, desde lo que declara el código (`declarar_plantilla`, 2026-11-20). `codigo_ingreso` es de autenticación, con el texto fijo de Meta y el botón de copiar el código, y la plataforma la envía a Meta en ese formato (unidad 8d-3, 2026-12-16). Sin ella, el ingreso no ofrece el código. En la demostración local, `datos_demo` y `operacion_demo` dan por aprobadas las suyas (`recordatorio_renovacion` y `encuesta_satisfaccion`) para recorrer campañas y encuestas. **El 2026-12-25 se le enviaron a TIMU los 22 textos** para que los apruebe o los cambie (`entregas-timu/documentos/`). Nueve son propuestas que la plataforma aún no tiene ([lo que falta en el código](pendiente-en-el-codigo.md)) | `comunicaciones` | PENDIENTE |
| Nombre y registro de las plantillas de los avisos de mora (`cuota_vencida`, `aviso_mora`, `aviso_congelamiento` y, desde el 2026-12-03, `aviso_cancelacion`), que citan las reglas sembradas y aún no están en el catálogo de plantillas | Administración las nombra «Cuota vencida», «Aviso de mora», «Aviso de congelamiento» y «Aviso de cancelación», con «aún sin registrar» en el editor de reglas (DEU-8, 2026-11-17); hasta que el equipo las registre con su texto aprobado en Meta, esos avisos no se envían por ningún canal: el proceso diario lo registra como error y lo reintenta (`cartera._notificar`) | `PLANTILLAS_DE_LAS_REGLAS` (`reglas/datos.py`) | PENDIENTE |
| Texto de la plantilla `servicio_cancelado`, el aviso a la familia cuando el equipo cancela un servicio con fecha (unidad 8b-2) | «Hola {{1}}, cancelamos la cita de {{2}} ({{3}}) del {{4}}. Si quieres agendarla de nuevo o tienes alguna duda, responde a este mensaje.», con el titular, el peludo, el servicio y la fecha («martes 22 de diciembre a las 4:20 de la tarde»), decidido con el usuario el 2026-12-15. Lo aprueba TIMU y lo revisa Meta como utilidad, y sale cuando TIMU conecte su número en 360dialog, junto con la de confirmación de la unidad 9. Mientras no esté aprobada, la casilla «Avisar a la familia por WhatsApp» del panel sale gris con el porqué | `servicios.PLANTILLA_CANCELADO` y `datos_demo` | PENDIENTE |
| Textos de las tres plantillas de la confirmación, `confirmacion_visita`, `confirmacion_clinica` y `franja_cambiada` (unidad 9c), y la hora de la tarea de lo que sigue sin confirmar | Decididos con el usuario el 2026-12-19. La visita, «Hola {{1}}, TIMU visita a {{2}} el {{3}}, entre {{4}} y {{5}}, para {{6}}. Va {{7}}. Indicaciones, {{8}}. Confírmala con los botones o en el portal.» La clínica, «Hola {{1}}, la cita de {{2}} ({{3}}) quedó para el {{4}} en la clínica de TIMU, {{5}}. Indicaciones, {{6}}. Confírmala con los botones o en el portal.» El cambio de hora, «Hola {{1}}, cambió la hora de la visita a {{2}} del {{3}}. Ahora llegamos entre {{4}} y {{5}}.» Los botones son «Confirmo» y «No puedo ese día». Los aprueba TIMU y los revisa Meta como utilidad, y salen cuando TIMU conecte su número. La tarea a Atención sale cada hora de 2 a 5 de la tarde del día hábil anterior, para que la mañana deje planear las rutas | `datos_demo`, `servicios/confirmacion.py` y `workers/celery_app.py` | PENDIENTE |
| Texto del aviso a la familia cuando solo cambia quien va a su casa (unidad 18) | Que se avisa está decidido con el usuario el 2026-12-19. El texto no, y se propone «Hola {{1}}, cambió quien va a la visita de {{2}} del {{3}}. Ahora va {{4}}, entre {{5}} y {{6}}.» Al abrir la unidad se decide si es una plantilla nueva o si lo dice también `franja_cambiada`. Lo aprueba TIMU y lo revisa Meta | Aún no existe, hoy solo cambia el nombre en el portal (`rutas/service.py`) | PENDIENTE |
| Texto de la plantilla `afiliacion_rechazada`, el aviso a quien se registró en línea y Comercial no aprobó (unidad 66, texto de la 9d) | «Hola {{1}}, revisamos tu afiliación a TIMU y no pudimos aprobarla. El motivo es {{2}}. Si tienes dudas sobre tu pago, responde a este mensaje.», decidido con el usuario el 2026-12-19. No promete la devolución, que hace Cartera a mano con su tarea. Lo aprueba TIMU y lo revisa Meta | `datos_demo` y `afiliaciones/service.py` | PENDIENTE |
| Días de los avisos de mora, de la mora, del congelamiento y de la tarea de renovación | Avisos a 1, 5, 15 y 25 días de vencida la cuota; «en mora» a los 5; congelada a los 30; la tarea comercial de renovación, a 30 días de la fecha. Son las reglas de arranque, «supuestos iniciales que TIMU debe confirmar»; Administración las edita sin desplegar. Preguntado en la segunda tanda de la [auditoría](auditoria-requisitos/preguntas-para-timu.md) (2026-11-25) **Valor oficial de TIMU desde el 2026-12-02** ([respuesta 47](auditoria-requisitos/respuestas-de-timu.md#respuestas-47-a-51-recibidas-el-2026-12-02), en todos los planes): en mora del día 1 al 5 después del corte, con acceso a todo; congelada al empezar el día 6; cancelada sola a los 30 días; en el código desde el 2026-12-03 (unidad 17). Los días de los avisos de mora y el de la tarea de renovación no los dio: siguen provisionales, y los avisos van desde ese día a 1, 3, 5 (antes de congelar) y 25 días (antes de cancelar, también a la congelada). | Reglas `cartera.estado`, `cartera.alerta` y `cartera.renovacion` (`reglas/datos.py`, que `scripts/cargar_catalogos.py` siembra solo si no existen) | PENDIENTE |
| Datos de TIMU que dice la portada (R3-PUB-04): presentación, visión, valores, clínica, horarios, teléfonos, correo, redes y NIT | Los de la web actual (https://timu.com.co, revisada el 2026-11-17), sembrados en local. **La misión no se siembra**: en la web está cortada a media frase («por esto, buscamos …»). El horario de los sábados de la clínica se contradice (5:00 p. m. en «Aliados», 4:00 p. m. en «Contáctanos»): se tomó el de «Aliados». El teléfono propio de la clínica (321 397 2365) no tiene campo: va entre los teléfonos si TIMU lo quiere a la vista. Desplegado, los escribe Administración → Datos de TIMU. TIMU dijo el 2026-12-14 que ya tiene la misión completa y el horario de los sábados y que los enviará. El 2026-12-16 mandó el horario de la clínica con dos versiones en el mismo mensaje (de lunes a viernes de 9:00 a. m. a 6:00 p. m. y sábados hasta las 5:00 p. m., y al final de lunes a viernes de 8:00 a. m. a 5:00 p. m. y sábados de 9:00 a. m. a 4:00 p. m.), dijo que la visión queda pendiente y la misión no llegó. Se le preguntó el 2026-12-16 cuál vale, diciéndole que entendemos que el del final. **El 2026-12-19 llegaron la misión completa, una visión nueva y el ADN de TIMU** (Empatía, Responsabilidad, Accesibilidad, Oportunidad e Innovación, cada uno con su frase). Se siembran la misión, la visión y los cinco nombres en lugar de los siete valores de la web. Las frases del ADN esperan al diseño definitivo, porque un valor admite 60 caracteres (`institucional/router.py`). El horario de la clínica sigue sin respuesta, y **no se le vuelve a preguntar** (decidido con el usuario el 2026-12-21), porque se edita en Datos de TIMU. | `scripts/datos_portada.py` (`DATOS_TIMU`); `institucional` | PENDIENTE |
| Los aliados que muestra la portada | Los 18 que TIMU confirmó entre el 2026-12-16 y el 2026-12-21 ([lo que respondió](auditoria-requisitos/respuestas-de-timu.md)), sembrados con su ficha ([cuál es cada uno](portada-publica.md#los-18-aliados-de-la-página-nueva)). Lo que falta (horarios, teléfonos y si sale la aliada de Bogotá) **no se le vuelve a pedir** (decidido con el usuario el 2026-12-21), y lo escribe Administración en [su editor](aliados.md). Los logos no van al repositorio, porque son marcas de terceros. Se guardan en `entregas-timu/recibidos/` y los sube Administración cuando exista producción. Los de La Vete, Agrosanti y Amascotas están en muy mala calidad | `scripts/datos_portada.py` (`ALIADAS`); Administración → Aliados | PENDIENTE |
| Los convenios con cada clínica aliada (6.22) | Ninguno real. En la demostración, tres. **Sin convenio vigente no se le puede remitir**, ni se ofrece al emitir, así que antes de usarlo hacen falta los de las once clínicas y los especialistas, con el beneficio, el plan, el porcentaje y el tope. No se le han pedido a TIMU (2026-12-24). Va con la pregunta 6.22-10, si manda el plan o el convenio y si hay una tarifa máxima, que tampoco ha respondido | Administración → Aliados, [los convenios](aliados.md#los-convenios) | PENDIENTE |
| Beneficios adicionales y topes de cada plan | Los de la web: servicio fúnebre, desparasitante externo, especialistas, cirugía, exámenes, procedimientos, profilaxis, certificados, peluquería y precios preferenciales de terceros, con los topes de Mi Amigo Fiel (cirugía hasta $850.000, exámenes hasta $350.000). Donde la web se contradice con el plegable 2026 (la hospitalización de Mi Amigo Fiel, 80 % frente a 40 %, y desde el 2026-12-25 los exámenes, los procedimientos y la profilaxis de Colita Feliz, 10 % frente a 30 %, y su especialista, siete áreas frente a tres y una consulta al año), manda el plegable. La cirugía de Colita Feliz no está en el plegable y sigue al 10 % de la web. **En Mi Amigo Fiel y Amigos por Siempre faltan dos cosas del plegable** (visto el 2026-12-25, sin corregir): el desparasitante externo va al 30 %, y la demostración solo dice «Cada 3 meses», y la hospitalización es hasta el tercer día, que no se dice en ningún sitio. El tope de la cirugía, $800.000 en el plegable y $850.000 en la web, se le preguntó a TIMU ese día | `scripts/datos_portada.py` (`ADICIONALES`); Administración → Planes | PENDIENTE |
| ~~Que las personas de las fotos del equipo aceptan salir en la web pública~~ | ~~TIMU confirmó el 2026-11-11 que las fotos son suyas, no que las personas que aparecen (la médica con el bulldog, la recepción, el saludo frente al logo) autorizan su uso en la web (Ley 1581: la imagen es un dato personal). Aparte, las fotos que vienen de las piezas impresas (el parque, los gatitos, los recortes) parecen de banco de imágenes: TIMU confirma que su licencia permite usarlas en la web, o se cambian~~. **Resuelto el 2026-11-24** (informado por el usuario): las personas de las fotos del equipo dieron su permiso para salir en la web, y TIMU tiene la licencia de las fotos de las piezas impresas | `frontend/src/assets/portada/` (su `README.md`) | RESUELTO |
| Política de tratamiento de datos (habeas data) que enlaza el formulario de contacto | La web actual la publica en `https://timu.com.co/wp-content/uploads/2025/05/Habeas-Data-TIMU.pdf`, sembrada en local. **Ese enlace muere cuando la web nueva sustituya a WordPress**: antes de cambiar el dominio, TIMU confirma que el documento sigue vigente y se aloja de nuevo (o TIMU da otro enlace), y Administración lo escribe. Sin enlace, el formulario solo dice para qué se usan los datos. **TIMU dijo el 2026-12-14** que la guardará para volver a publicarla. **Decidido con el usuario ese día**, la opción A, Administración sube el PDF en Datos de TIMU, la plataforma lo guarda y lo enlaza, y la dirección del PDF en WordPress lleva a la nueva ([lo que falta en el código](pendiente-en-el-codigo.md)) | `scripts/datos_portada.py` (`DATOS_TIMU`); Administración → Datos de TIMU | PENDIENTE |
| Diseño definitivo de la portada pública | La composición de staging (`R3-PUB-04`) **no es la definitiva** (decidido con el usuario el 2026-12-14). La diseñamos según lo que entendemos de TIMU, y el diseño lo entrega una diseñadora, para aplicarlo después (TIMU lo sabe). Sobre ese diseño TIMU puede pedir que cambien los textos, las fotos, la composición o las secciones, también una sección propia para la clínica, que hoy sale en las fotos, en la red y en el contacto | `frontend/src/features/publico/` ([la portada pública](portada-publica.md)) | PENDIENTE |
| El dominio y el alojamiento de la web anterior | `timu.com.co` se administra en Hostinger, con una cuenta que maneja TIMU (mensaje del 2026-12-14). Cambia cuando la portada esté lista y revisada (opción A, elegida ese día), y además hacen falta la producción en Google Cloud y la verificación de Meta. Ese día solo se cambian los registros de `timu.com.co` y `www.timu.com.co`, que les damos nosotros, sin tocar los del correo. El alojamiento de WordPress lo cancelan cuando nosotros avisemos, después del cambio, y antes se guarda la política de datos. En el mensaje del 2026-12-14 ese aviso quedó implícito («Será después del cambio»), así que hay que decírselo claro antes del cambio | [Integraciones para TIMU](integraciones-timu.md) (§4.3 y la lista de pendientes) | PENDIENTE |
| Los accesos para producción y las claves de Google | **La cuenta está creada con los dos roles, según TIMU (2026-12-29), y nadie ha entrado todavía.** Es de `timu.com.co`, con Cloud Identity gratuito, porque su política no admite un correo de fuera, y lleva los roles Escritor (`roles/writer`) y Administrador de IAM de proyecto. El enlace con la contraseña inicial se borró al día siguiente y hay que pedir otro. Al entrar, lo primero son los límites de Maps y de Gemini, prometidos el 2026-12-01. **Faltan de TIMU otras dos cosas.** El rol de IAM se quita al terminar de montar producción, y así se le prometió. **La cuenta institucional de GitHub** y, desde ella, la organización (respuesta 43). **Qué pide el aviso de Meta** «WhatsApp needs more information», para el que no se encontró una explicación oficial. Ya están el proyecto de Google Cloud, con su facturación y su presupuesto, y la empresa verificada en Meta (2026-12-02). En Meta no hay ningún dominio agregado, y eso se cerró. La historia, en [lo que respondió TIMU](auditoria-requisitos/respuestas-de-timu.md) | [Integraciones para TIMU](integraciones-timu.md) (la lista de pendientes) | PENDIENTE |
| Los registros del correo de `timu.com.co` | **Están los cuatro**. El DMARC (TXT `_dmarc` con `v=DMARC1; p=none; rua=mailto:administracion@timu.com.co`) aparece en el DNS público desde el 2026-12-30. Falta repetir la prueba con una dirección de Outlook que nunca haya recibido de TIMU, porque el 2026-12-23 el correo llegó a la bandeja de Gmail y a no deseados en Outlook, y se prueba el envío desde un servidor. El MX, el DKIM y el SPF, con Google y Hostinger, están bien (2026-12-23). **La parte de Hostinger del SPF se quita** al cancelar el alojamiento anterior, si ya nada envía desde allí. Notarius envía desde su propio dominio. La cuenta es `notificaciones@timu.com.co`, su contraseña se guarda fuera del repositorio, staging no envía con ella y el remitente será «TIMU» si TIMU no dice otro | [Integraciones para TIMU](integraciones-timu.md) (§3.3) | PENDIENTE |
| Mapa de las rutas | Sin mapa: cada parada abre la navegación del celular («Cómo llegar»). TIMU eligió Google Maps (informado por el usuario el 2026-11-21): sigue pendiente hasta que el mapa esté construido ([detalle](#mapa-de-las-rutas-requisito-67-r2-pan-06)) | `rutas` | PENDIENTE |
| Plazo para reportar lo atendido con una remisión ya vencida | 7 días tras la vigencia. Pasado ese plazo sin reporte, el proceso diario la pasa a «vencida» y cancela su servicio, lo que libera el cupo del beneficio (6.22, 2026-11-21) | `REMISION_GRACIA_REPORTE_DIAS` (`core/config.py`, `.env.example`) | PENDIENTE |
| Qué sigue disponible con el plan en pausa o en mora | El comportamiento de hoy, decidido con el usuario el 2026-11-21 (R4-CIE-02): no se agendan servicios ni se agregan peludos, y la orientación virtual sigue. El portal lo dice en el Inicio y en «Su plan» con el texto que da la API, y no marca los beneficios como disponibles. **TIMU respondió en parte el 2026-12-02** (respuestas 47 y 48): en los días de gracia («en mora», del 1 al 5) la familia conserva todos los servicios del plan (en el código desde el 2026-12-03, unidad 17: agenda, remite y el portal no lo dice en pausa); congelado no hay cobertura (documento 03); al pagar, la cobertura vuelve «dentro de las siguientes 24 horas hábiles» (si es plazo o espera, preguntado el 2026-12-03). Si se puede agregar un peludo en los días de gracia no lo dijo: sigue sin poderse, como valor provisional. **Valor oficial de TIMU desde el 2026-12-04** ([lo que respondió TIMU el 2026-12-04](auditoria-requisitos/respuestas-de-timu.md#lo-que-respondió-el-2026-12-04)): congelada no hay **ningún** servicio del plan, tampoco la orientación virtual (si necesita algo, paga o lo pide como particular), y **la espera es obligatoria**: la cobertura vuelve 24 horas hábiles después de confirmado el pago. Cómo se cuentan esas horas lo decidió el usuario el 2026-12-04 (solo en días hábiles, desde que se aprueba o se registra el pago), y **TIMU lo confirmó el 2026-12-04** (respuesta 59: un pago del lunes a las 3 p. m. vuelve el martes, no en horario laboral). Sigue provisional que vuelva a la misma hora; el sábado, el domingo y los festivos no son hábiles (respuesta 48, 2026-12-02). Todo está en el código desde el 2026-12-05 (unidad 64): la espera (`periodos_sin_cobertura`), sin orientación ni remisiones sin cobertura, y el portal y las condiciones lo dicen. También es provisional que un pago de un día no hábil vuelva a las 00:00 del día siguiente al primer hábil (un sábado, el martes). | `_aviso_pausa` (`portal/service.py`); `motivo_sin_agendar`, `altas.motivo_sin_alta` | PENDIENTE |
| ~~Si una familia en pausa (en mora o congelada) recibe los recordatorios de preventivos~~ | ~~Sí: los recibe toda familia con contrato activa, en mora o congelada, porque son los estados vigentes de cartera. Desde `DEU-82` (2026-11-23) salen a las 9:00, uno por familia y sin recordar lo ya vencido; esto último es nuestro y no espera a TIMU. **Decidido con el usuario el 2026-12-04**, provisional hasta la pregunta 60: la familia congelada deja de recibirlos, porque congelada no hay ningún servicio del plan (respuesta de ese día) y el recordatorio la invita a agendar lo que no puede; en el código falta (unidad 64a). En mora (días de gracia) los sigue recibiendo~~. **Resuelto el 2026-12-04**: TIMU respondió (60) que la congelada **sí los recibe**, pero no puede programar, y al pedirlo la plataforma la invita a ponerse al día. Es lo que ya hace el código, que no cambia (lo provisional no se llegó a construir); la invitación por WhatsApp, con el menú del afiliado (unidad 36) | `_vigente` (`preventivos/service.py`, `contratos.VIGENTES`) | RESUELTO |
| ~~Número de urgencias que da el portal~~ | ~~**Desde el 2026-12-05** (unidad 63f-3) tiene su propio campo en Administración → Datos de TIMU, que lee el portal; vacío, ofrece escribir por WhatsApp, y ya no el primero de los teléfonos. Antes era el primer teléfono (R4-CIE-02, 2026-11-21: la orientación virtual decía «llama a la línea de emergencias» sin número). **TIMU respondió el 2026-12-04** (54): las urgencias las atiende el número de Comercial, que es el que siembra `datos_portada` en local; desplegado, lo escribe Administración. Con un solo número conectado (61), el de Atención, el de urgencias sigue siendo el de Comercial, como dijo la 54: es un teléfono, no tiene que estar conectado a la plataforma, y la 61 habla de qué número se conecta.~~ **Valor oficial de TIMU desde el 2026-12-04** (respuesta 54). **Falta escribirlo**: desplegado el campo empieza vacío, y hay que poner el de Comercial en Datos de TIMU de staging y de producción. El mensaje que se preparó el 2026-12-05 decía que el portal lo mostraría; el usuario quitó esa frase antes de enviarlo | `telefono_urgencias` (`institucional`), `Urgencias` (`frontend/src/features/portal/Contacto.tsx`); `scripts/datos_portada.py` | RESUELTO |
| ~~Qué envía cada número de WhatsApp de TIMU (respuesta 54: uno de Atención al Afiliado y otro de Comercial y urgencias)~~ | ~~El de Comercial lleva el bot comercial y las urgencias; el de Atención, el menú del afiliado y los avisos de la operación (decidido con el usuario el 2026-12-04, pregunta 61). **TIMU respondió el 2026-12-04** (61): empieza con un solo número, el de Atención, que lleva también las ventas, y la plataforma queda lista para el segundo. Cómo se reparte ese número es provisional (decidido con el usuario el 2026-12-05, unidad 63f-4): el bot contesta a quien no es de una familia, y lo de una familia lo atiende el equipo desde la app hasta el menú del afiliado (unidad 36). De qué celular son las revisiones del 2026-12-02 lo pide el documento de los pasos de 360dialog (2026-12-05)~~ **Valor oficial de TIMU desde el 2026-12-05**: confirmó («Las leí y efectivamente es así») lo que se le dijo ese día, que el asistente de ventas atiende a quien no es afiliado y a las familias las atiende el equipo desde la app. | `linea_del_bot`, `atiende_el_bot` y `linea_de_avisos` (`integrations/whatsapp.py`), desde el 2026-12-05 (unidad 63f-4) | RESUELTO |
| Desde cuándo cuenta la cobertura de una afiliación que aprueba Comercial, y qué pasa con el pago de una rechazada (respuesta 52) | Desde la aprobación: el periodo pagado, la renovación y la carencia empiezan ese día. Rechazada, la ficha se da de baja, sale el aviso `afiliacion_rechazada` con el motivo si está aprobado en Meta, y cartera devuelve el pago por fuera y lo registra en la ficha (decidido con el usuario el 2026-12-05; no se le ha preguntado a TIMU). **Mientras no lo confirme, a la familia no se le dice qué pasa con su dinero**: la vuelta del registro de una rechazada dice «Pagaste $ …» y que no se aprobó, sin prometer la devolución (revisor de diseño, 2026-12-06); buscado en todo lo recibido y lo entregado ese día, TIMU no ha dicho nada de devoluciones. Con su respuesta, lo dicen esa página y el aviso `afiliacion_rechazada` ([lo que falta en el código](pendiente-en-el-codigo.md)) | `afiliaciones.aprobar` y `rechazar`, `cartera.registrar_devolucion` (unidad 66) | PENDIENTE |
| Si sumar un peludo a un contrato vigente espera la aprobación de Comercial (respuesta 52) | No: no es una afiliación nueva (decidido con el usuario el 2026-12-04) | Unidad 66, por construir | PENDIENTE |
| ~~Dónde hay atención a domicilio (respuesta 63, 2026-12-04: en Girardota y Barbosa no hay personal domiciliario; en Copacabana, solo la zona céntrica y con cita programada)~~ | ~~Un modo por municipio que edita Administración: Girardota y Barbosa sin domicilio, Copacabana «solo programada en la zona céntrica» con un aviso a quien agenda (qué es la zona céntrica lo juzga quien agenda: no se le pregunta a TIMU), y los demás a domicilio (decidido con el usuario el 2026-12-05). Lo que el plan da a domicilio se atiende allí por reembolso (AD-01, sin construir), que Atención autoriza caso por caso (documento 03, 2.1 y 2.2; respuesta 53)~~ **Valor oficial de TIMU desde el 2026-12-05**: confirmó lo que se le dijo ese día, que no se agenda a domicilio en Girardota y Barbosa, donde la atención es por reembolso, y que en Copacabana se avisa que es solo en la zona céntrica y con cita programada. | Unidad 70, construida el 2026-12-06 | RESUELTO |
| Qué pasa cuando fallece el titular (respuesta 62, 2026-12-04: el plan se cancela, y un familiar puede retomarlo dentro de 30 días calendario, bajo las mismas políticas, con un contrato nuevo) | **TIMU respondió el 2026-12-05** (66): dentro de los 30 días, el familiar que lo pide continúa bajo las mismas políticas, **conserva el tiempo de afiliación, no entra en carencia y paga el mismo precio**, con un contrato nuevo porque la persona es distinta; pasados los 30 días, es una afiliación nueva. **Si hay un saldo pendiente, tiene que quedar a paz y salvo** para continuar (cambia lo provisional, que dejaba la deuda en el contrato cancelado). Sigue provisional (decidido con el usuario el 2026-12-05): el motivo «fallecimiento del titular», la continuación en la misma ficha con titular nuevo, y que pase por la aprobación de Comercial, que TIMU no dijo | Unidad 60, por construir | PENDIENTE |
| ~~Los sectores de ruta (respuesta 65, 2026-12-04: un grupo de barrios o varias comunas, según la cantidad de servicios; en sí, sur, norte, oriente y occidente)~~ | ~~Un catálogo de sectores por ciudad que edita Administración, sembrado con norte, sur, oriente y occidente en cada una (decidido con el usuario el 2026-12-05); qué barrios van en cada uno lo decide el equipo al asignarlo a la familia~~ **Valor oficial de TIMU desde el 2026-12-05**: confirmó lo que se le dijo ese día, sur, norte, oriente y occidente, que el equipo asigna a cada familia según su barrio. | Unidad 71, por construir | RESUELTO |
| Qué archivos de WhatsApp guarda la plataforma y cuánto los conserva (Ley 1581) | Imagen, audio, video y PDF de hasta 16 MB; los ve el equipo que ve la conversación, no el portal; se borran al anonimizar la familia, y los de quien no se afilia, seis meses después del último mensaje de su conversación (decidido con el usuario el 2026-12-05; no se le ha preguntado a TIMU) | `comunicaciones` (`MAX_ARCHIVO`, `RETENCION_ARCHIVOS_SIN_FAMILIA`), `archivos.tipo_de_medio` | PENDIENTE |
| Horario en que alguien responde si la plataforma se cae (pregunta 64, 2026-12-04) | Ninguno: sin respuesta, no hay compromiso de atención fuera del horario laboral | Unidades 56 y 57 | PENDIENTE |
| Ventana de la bandeja de preventivos | 30 días | `VENTANA_BANDEJA_DIAS` (`preventivos/service.py`) | PENDIENTE |
| ~~Fotos originales para las páginas públicas~~ | ~~Las páginas públicas van sin fotos~~. **Resuelto**: la fila es del 2026-11-15 y quedó sin actualizar. Desde `R3-PUB-04` (2026-11-18) la portada lleva las fotos del banco de TIMU (las del equipo) y las de las piezas impresas, a dos anchos de hasta 1600 px | `frontend/src/assets/portada/` (su `README.md`) | RESUELTO |
| Sandbox de Wompi de TIMU | No admite valor provisional, porque sin credenciales no hay prueba de punta a punta. La cuenta está activada (2026-12-14) y nuestro usuario también (2026-12-23), con el rol «Desarrollo» y dos permisos, ver las transacciones y ver el módulo de desarrolladores. **Pero al entrar no abre el comercio de TIMU**, y el soporte de Wompi cerró el caso sin resolverlo (fuera de git, en `entregas-timu/terceros/`). El 2026-12-24 se le pidió a TIMU una captura de cómo sale en «Roles y Usuarios», y las llaves de pruebas no se le piden todavía (decidido con el usuario). Después falta sacar las llaves y ver si el rol alcanza para los secretos y la URL de eventos. Si no alcanza, se le dice cuál permiso falta. **Si nos dan Admin**, nos comprometimos a cambiarlo por uno más limitado al terminar | — | PENDIENTE |
| Cómo recibe la familia el código de una remisión | Ninguno: la plataforma no lo envía ni lo muestra en el portal; se lo dice el equipo ([detalle](#remisiones-a-clínicas-aliadas-requisito-622)) | `aliadas/service.py` (`emitir`) | PENDIENTE |
| Si una remisión emitida sigue sirviendo cuando la familia cae en mora, se congela o se da de baja (**delicado**) | La baja o la cancelación del contrato cortan su vigencia ese día: lo atendido hasta entonces se sigue reportando y cobrando (decidido con el usuario el 2026-11-16, mientras lo precisa TIMU). La mora y la congelación la dejan servir hasta que vence, 30 días después de emitirse ([detalle](#remisiones-a-clínicas-aliadas-requisito-622)). Con la respuesta 47 (2026-12-02), en mora (días de gracia) tiene que servir y emitirse; congelada no hay cobertura. **Valor oficial de TIMU desde el 2026-12-04** (congelada no hay ningún servicio del plan): la ya emitida deja de servir mientras esté congelada; en el código falta (unidad 64a) | `REMISION_VIGENCIA_DIAS` (`core/config.py`); `aliadas/service.py` (`cortar_vigencia_al_cancelar`, `reportar_atencion`) | PENDIENTE |

## Requisito 6.1 (con el 6.12)

El código está completo, pero la revisión no se
cierra hasta validar el registro en línea contra los terceros reales:

- **Prueba de punta a punta en el sandbox de Wompi de TIMU.** Registro en línea, pago en
  el checkout de pruebas, evento firmado que llega a la API por un túnel, formulario
  posterior y, al final, familia, contrato y acceso al portal. Comprueba lo que hoy solo se
  prueba contra dobles: la firma de integridad, la URL de vuelta y el pago rechazado.
  Bloqueada hasta tener las credenciales del sandbox de TIMU (llave pública, de integridad
  y de eventos) y el túnel para los eventos. En la misma sesión se comprueba lo que la
  documentación de Wompi no aclara sobre el cierre de lo que no se paga:
  - que el checkout acepta la firma de integridad **con** la fecha de `expiration-time`
    (`<referencia><monto><moneda><fecha><secreto>`). El ejemplo de la documentación
    conserva la firma sin fecha, así que no sirve de prueba.
  - qué pasa al vencer el enlace a las 24 h: si el checkout rechaza el pago y si Wompi
    emite algún evento. La documentación solo menciona un contador.
  - que, tras un rechazo, el pago con la referencia nueva de «Intentar de nuevo» se aprueba
    y completa el registro.
  - el reintento propio de Wompi (3 minutos, misma referencia): un aprobado con la
    referencia anterior debe pagar el registro y anular el intento nuevo. Si se pagan los
    dos, debe quedar la tarea «Pago doble de un registro en línea».
  - un evento aprobado que llega después del cierre de las 48 h debe dejar la tarea «Pago
    recibido de un registro en línea ya cerrado» y no afiliar.
  - qué datos del pagador trae de verdad la transacción de Wompi. El borrado de los seis
    meses quita `customer_email`, `customer_data`, `shipping_address` y `billing_data` del
    evento y vacía el `payload` del pago; si llegan con otros nombres, hay que añadirlos a
    `anonimizar_registros_abandonados()` (migración `0035`).
- **Plantilla `completar_afiliacion` aprobada en Meta** antes de producción. Sin ella, el
  enlace del formulario (al pagar y en el recordatorio de las 24 h) solo llega por correo.
  Se resuelve con la integración de la cuenta de WhatsApp Business de TIMU.
- **Agregar un peludo con contrato vigente desde el portal.** Implementado el 2026-11-10
  (migración `0037`, `afiliaciones/altas.py`, «Agregar un peludo» en el portal):
  - la familia elige ficha y plan y ve el valor nuevo del contrato;
  - paga por Wompi lo que queda del periodo en curso con la tarifa nueva, más la diferencia
    de las cuotas siguientes que ya se emitieron con el valor anterior (salen 5 días antes);
  - el peludo entra al contrato cuando se aprueba el pago;
  - lo que no se paga se cancela a las 48 h;
  - el registro público avisa que un afiliado agrega su peludo desde el portal.

  Pendiente de TIMU, con valores provisionales en el código: la carencia del peludo nuevo
  cuenta desde el día en que entra, y no se permite con el contrato en mora ni congelado. En el sandbox de
  la fase 4 se comprueba el pago del alta de punta a punta y el monto mínimo que acepta
  Wompi: un alta el penúltimo día del periodo cobra muy poco.
- **El alta de un peludo desde el panel no cobra lo del periodo en curso.** El equipo lo da
  de alta con su plan y el valor nuevo corre desde la siguiente cuota no emitida: ni se
  prorratea el periodo en curso ni se ajusta una cuota que ya se emitió. Es la regla
  anterior al alta desde el portal y está por decidir con TIMU si se iguala.
- ~~**Hueco de la Ley 1581 en `anonimizar_familia()`**~~ Resuelto el 2026-11-10 (migración
  `0036`, tras una auditoría columna por columna). Ahora también borra:
  - los datos del pagador que guardó la pasarela;
  - la IP y el navegador de las sesiones y de la evidencia de aceptación;
  - las coordenadas de la casa en las paradas de ruta y en la caché de distancias;
  - el PDF de las fórmulas;
  - los mensajes de la IA comercial;
  - los mensajes y las tareas del registro en línea, que ahora pasan a la familia al
    completarlo.

  En el texto libre clínico y operativo (historias, fórmulas, servicios, pendientes, tareas,
  notas de pago) reemplaza las menciones exactas a la familia (nombres, dirección,
  documento, correos, teléfonos) por `[anonimizado]`, y conserva el resto. Una mención
  indirecta, como un apodo o solo el nombre de pila, no se detecta. La lista de bajas de
  comunicaciones conserva el teléfono a propósito: impide volver a escribirle.
  `test_anonimizar_no_deja_datos_personales` recorre ahora todas las tablas. Pendiente: las
  familias anonimizadas antes de la `0036` no se reprocesan; si producción tiene alguna, hay
  que limpiarla a mano. **Queda abierto desde el 2026-12-19** el nombre de la mascota, que la función
  cambia en la ficha y no en esos textos. Quitarlo está decidido con el usuario y no espera nada de
  TIMU (unidad 73, antes del primer dato real).

## Inteligencia artificial: pasar a Gemini (Sección 14, 6.11 y 6.17)

Decidido el 2026-11-10, al preparar el documento de costos para TIMU: la IA se usará sobre
un modelo económico de Gemini (recomendado `gemini-3.1-flash-lite`, en la capa paga). Falta:

- **Adaptar el conector.** Hoy `backend/app/integrations/claude.py` habla con la API de
  Anthropic (`ANTHROPIC_API_KEY`, `IA_MODELO`), y el cálculo de costo de cada consulta
  (`claude.costo`) asume sus precios. Los prompts versionados, el presupuesto mensual y los
  casos de evaluación de `modules/ia` no dependen del proveedor.
- **Solo la capa paga.** La gratuita de Gemini usa los datos para mejorar productos de
  Google: con datos personales o clínicos choca con la Ley 1581.
- **El saldo es prepago** (documentación de Google, 2026-12-01): mínimo US$ 5, vence a los doce meses,
  y agotado la API responde HTTP 402, que el conector tiene que convertir en el error que hoy deja
  seguir sin IA.
- **Mientras tanto,** `IA_MODELO` vale por defecto `claude-haiku-5-5`, el económico de la
  comparativa: es el valor provisional (ver «Valores provisionales»). Antes del 2026-11-15 era
  `claude-opus-5-5`, el más caro.

A este volumen (unas 300 consultas al bot y 14 borradores al mes) la diferencia entre los
modelos económicos es de centavos al mes ([costos](costos-infraestructura.md)): la decisión
pesa por calidad de los borradores, tratamiento de los datos y trabajo de integración.

**Un modelo por uso** (pregunta de TIMU, respondida el 2026-11-18): se puede tener uno económico
para el bot comercial y otro de más capacidad para los borradores clínicos. Hoy hay un único
`IA_MODELO` para los dos usos; separarlo es ligar el modelo a cada versión del prompt, para que
cambiarlo pase por los casos de evaluación como cualquier cambio del prompt. Lo decide esa
evaluación, con casos clínicos que escriba y revise un veterinario de TIMU: si el económico los
pasa, no hace falta el otro. El costo no lo impide (unos pocos dólares al mes con 14 borradores).

## Remisiones a clínicas aliadas (requisito 6.22)

Apuntado el 2026-11-16, al cerrar `R3-ALI-01` (el espacio de la clínica aliada). Las dos cosas son
decisiones de negocio de TIMU; el código está listo para cualquiera de las respuestas.

**1. La familia no recibe el código de su remisión.** El equipo emite la remisión en Aliadas y la
clínica la valida con su código (`6.22`): el código es la prueba de que la familia se
presentó, y por eso la clínica no ve las remisiones por usar (decidido con el usuario). Pero
ningún canal se lo da a la familia: emitirla no envía ningún mensaje y el portal no la muestra.
Hoy se lo dice el equipo a mano, por fuera de la plataforma, y el requisito 6.22 pide que todo el
proceso quede registrado. TIMU tiene que decidir por dónde le llega:

- por WhatsApp al emitirla (necesita una plantilla aprobada en Meta, como las demás);
- en el portal, en la ficha del peludo o en sus citas;
- o las dos.

**2. Qué pasa con una remisión emitida si la cartera de la familia cambia. Es delicado** (lo
subrayó el usuario): toca a la vez lo que TIMU paga, la relación con las clínicas aliadas y la
atención de un peludo que puede estar hospitalizado. Sigue **PENDIENTE** de resolverse con TIMU
aunque ya haya un comportamiento provisional. Al emitirla se valida el plan vigente, que la
afiliación no esté en mora ni congelada y el beneficio disponible (`6.22`); una cuota vencida que
aún no ha pasado a mora no lo impide (6.22-07 de la
[auditoría](auditoria-requisitos/bloque-6-clinicas-aliadas.md)). Después no se vuelve a
mirar nada: la clínica la valida y reporta la atención hasta que vence, 30 días después. Esto
implica que:

- **Si la familia cae en mora o su plan se congela** después de la emisión, la clínica la atiende
  y TIMU le paga a la clínica su parte: el porcentaje del convenio hasta su tope (el 80 % hasta
  $ 200.000 en la radiografía de la demostración). El plegable dice que la hospitalización se
  cubre al 40 % o al 80 % según el plan, pero la remisión aplica el porcentaje del convenio y no el
  del plan (6.22-10 de la auditoría). El portal, en cambio,
  ya no le deja a esa familia agendar nada: la misma familia tiene cobertura en la aliada y no la
  tiene en TIMU.
- **Si la familia se da de baja** (o se cancela su contrato): hasta el 2026-11-16 la remisión
  seguía sirviendo el resto de su vigencia y TIMU la pagaba aunque la familia ya no fuera de TIMU.
  **Provisional desde ese día** (decidido con el usuario mientras lo precisa TIMU): la baja corta
  la vigencia ese mismo día. No la anula: una atención hecha hasta la baja y reportada después se
  sigue cobrando, y la clínica la reporta desde su pantalla con «Reportar una atención hecha hasta
  el …». Lo atendido después de la baja ya no.
- **Por el otro lado, la remisión es la autorización con la que la clínica atiende.** La atención
  se reporta después de hacerla, así que comprobar la cartera al reportar es el peor momento: la
  clínica ya atendió y TIMU le negaría el pago. Si se comprueba algo, tiene que ser al validar el
  código, antes de atender, y la clínica tiene que leer por qué no sirve.

Opciones para TIMU:

- **Compromiso firme**: una remisión emitida se honra hasta que vence, como una autorización. El
  riesgo se acota con la vigencia (hoy 30 días) y el tope de cada convenio.
- **Condicionada a seguir al día**: al validar, una familia en mora o congelada no tiene cobertura
  y la clínica lo ve antes de atender; la familia recibe el aviso de pagar.
- **Intermedia** (recomendación de Claude, y lo provisional de hoy): la baja o la cancelación del
  contrato cortan la vigencia de las remisiones por usar ese día, y la mora o la congelación las
  dejan servir hasta que vencen, porque la familia sigue siendo de TIMU y puede ponerse al día.

Lo que TIMU tiene que confirmar: si la baja corta la vigencia (lo provisional) o anula del todo;
qué pasa con la mora y la congelación; si la vigencia de 30 días es la que quiere; si una
atención hecha antes de la baja y reportada después se paga siempre; y cuántos días tiene la
clínica para reportarla (hoy 7, provisional).

**Resuelto el 2026-11-21: la remisión que vence sin usarse.** Su servicio quedaba agendado para
siempre y el cupo del beneficio ocupado, porque nada lo cerraba salvo anularla a mano (encontrado
el 2026-11-16). Ahora tiene un estado propio, `vencida` (decidido con el usuario, frente a
anularla, para distinguir la que caduca de la que alguien anula): pasado el plazo para reportar
(`REMISION_GRACIA_REPORTE_DIAS` tras la vigencia), la tarea diaria `aliadas.vencer_remisiones`
la pasa a `vencida` y cancela su servicio. El reporte fuera de plazo se rechaza aunque la tarea
aún no haya corrido, la clínica ve hasta qué día puede reportar (`reportar_hasta`) y la bandeja de
Aliadas tiene la vista «Vencidas».

## Recomendación de plan del bot comercial (6.11)

El bot toma los precios del catálogo de planes, el mismo con el que cobra el registro: eso
está al día. Le falta el criterio. Las reglas `plan.recomendacion` que carga
`backend/app/modules/reglas/datos.py` recomiendan `familiar` e `individual`, planes que ya
no existen, así que siempre cae en «el plan de menor valor que cubre a todas las mascotas»
y propone un solo plan para todos los peludos. TIMU tiene que decir qué plan recomendar
según ciudad, especie y número de peludos. Con eso se ajustan las reglas en
Administración → Reglas y se reemplazan las de `datos.py`, que solo se cargan en una base
nueva.

## Mapa de las rutas (requisito 6.7, `R2-PAN-06`)

El requisito pide «visualizar usuarios/servicios en un mapa». Las rutas se planean con
distancias reales y cada parada abre la navegación del celular («Cómo llegar», con las
coordenadas que usó el optimizador), pero el panel no dibuja un mapa: decidido con el usuario el
2026-11-12 para no meter una dependencia y un proveedor de teselas sin acordarlos.

**TIMU eligió Google Maps** (Maps JavaScript API, la opción A de la sección 4.1 de
[integraciones para TIMU](integraciones-timu.md); lo informó el usuario el 2026-11-21), en el
mismo proyecto de Google Cloud que factura la geocodificación y la matriz de distancias. Ya no
falta nada de TIMU salvo habilitar esa API (o darnos acceso al proyecto); lo que queda es
nuestro, y entra como unidad propia:

- **Una clave de navegador aparte** de `GOOGLE_MAPS_API_KEY`, que es del servidor: la del
  mapa se ve en el navegador, así que va restringida a `timu.com.co` y `www.timu.com.co` y solo a Maps
  JavaScript API; mientras se prueba, también a la dirección de staging (dicho a TIMU el 2026-12-01).
- **El costo** (tarifas globales consultadas el 2026-11-21): Dynamic Maps es un SKU Essentials
  con 10.000 cargas gratis al mes y US$ 7 por cada 1.000 de 10.001 a 100.000; su cupo es aparte
  del de Geocoding y del de la matriz. A TIMU se le dijo que el mapa **no pasará de lo
  gratuito**, así que lleva un límite diario de cargas en la consola de Google (Google Maps
  Platform → Cuotas) y se carga solo en la vista de rutas, no en cada pantalla. Google cobra por
  «carga correcta del mapa» y su página no aclara, para la API de JavaScript, si mover o acercar
  el mapa genera cargas nuevas: medirlo al construirlo.
- **Agotado el límite del día**, el mapa no se muestra y las rutas siguen funcionando como hoy
  («Cómo llegar»); el panel no puede quedarse en blanco ni romperse.

## Marca e identidad ([manual de marca](manual-de-marca.md))

El 2026-11-11 llegó el material gráfico de la marca: el manual original de la diseñadora
(2021, con su fuente de 40 páginas en Illustrator), el logo en vector, las tipografías,
los patrones y las piezas impresas (carnet de vacunación, plegable 2026, pendón y piezas de
mostrador). **Ese material no vive en el repositorio** (pesa casi 400 MB): está en la carpeta
de marca que compartió TIMU. En el repositorio solo está lo que ya se usa, con la receta para
regenerarlo (`frontend/src/assets/marca/README.md`, `backend/app/recursos/marca/README.md`).
Lo que queda en la carpeta y servirá más adelante:

- **Patrones** de siluetas de animales y cruces, en cada color de la marca: en vector en el
  manual fuente (`Manual de marca TIMU.ai`, las últimas láminas) y en PNG pequeños en
  `Aplicativos TIMU/`. Para las páginas públicas y de venta (`R3-PUB-02`, la portada).
- **Variantes del logo** con perro y gato y con animales grandes, y las versiones en blanco y
  en negro: en el manual fuente y en PNG en `Aplicativos TIMU/`.
- **Plegable 2026**: el contenido de los tres planes (beneficios y descuentos) y los datos de
  contacto y sedes, para el registro en línea y la portada.
- **Carnet de vacunación impreso**: la referencia del carnet en PDF (ya aplicada) y del
  carnet en pantalla (`R2-PAN-08`, `R3-POR-01`).
- **Fotos** de perros y gatos recortados (en los PDF de las piezas).

Lo que resuelve y lo que deja abierto:

- **Logo en vector: recibido e integrado.** `Marca TIMU.ai` trae el logo a color en sus tres
  versiones (con las siluetas bajo el lema, con perro y gato, y con animales grandes). La
  plataforma usa la primera, completa o compacta, a color o en blanco
  (`frontend/src/assets/marca/`).
- **GeosansLight: recibida y en uso.** Llegan la regular y la oblicua (Manfred Klein, 2004),
  con todos los caracteres del español. El archivo no declara licencia; TIMU confirmó el
  2026-11-11 que la tiene. La plataforma la sirve desde el proyecto en los títulos de 20 px o
  más (manual, sección 12).
- **Minimal, la tipografía del logotipo, no sirve para la interfaz:** su ficha dice
  «Copyright info pending», solo permite incrustarla para vista e impresión y le faltan ¿, ¡
  y €. No hace falta: el logo va en vector.
- **Colores: resuelto.** El texto del manual de 2021 da un azul petróleo y un naranja claro
  que no usa ni su propio logo ni ninguna pieza. TIMU confirmó el 2026-11-11 que valen los
  del logo, los de la plataforma. El naranja se ajustó al de las exportaciones del logo
  para pantalla (`#D48200`, antes `#D68A11`).
- **Servicios fúnebres: no se gestionan.** El plegable y el pendón venden «salud y servicios
  fúnebres», y el servicio fúnebre es beneficio de los tres planes, pero no está en el
  documento de requerimientos. Decidido con TIMU el 2026-11-11: de momento la plataforma se
  queda en los requerimientos.
- **Fotografías: son de TIMU.** TIMU confirmó el 2026-11-11 que las fotos de perros y gatos
  de las piezas son propias y que puede usarse cualquiera del banco de fotos que compartió.
  Las de las piezas vienen recortadas e incrustadas en los PDF: la portada las saca de ahí sin
  volver a comprimir (`frontend/src/assets/portada/README.md`). El 2026-11-24 el usuario informó
  que las personas de las fotos del equipo dieron su permiso para la web y que TIMU tiene la
  licencia de las fotos de las piezas.
- **Recursos gráficos para la portada pública (index).** Los patrones, las fotos y el
  contenido del plegable son ese material; la portada se construye con ellos. El resto de páginas públicas no la esperan ([hoja de ruta del
  rediseño](hoja-de-ruta-rediseno.md#fuera-de-alcance)).

## Web pública (timu.com.co) frente al manual de marca

Revisada el 2026-11-10. Son contenidos de la web de TIMU, no de la plataforma, pero chocan
con el manual y con lo que la plataforma muestra. Los resuelve TIMU; mientras tanto, la
plataforma sigue el manual y toma planes, precios y coberturas del catálogo de la API:

- **Se presenta como seguro.** El inicio dice «Somos especialistas en salud veterinaria y
  especialistas en seguros», y el manual prohíbe hablar de «seguro para mascotas».
- **Usa «ilimitado»** en las coberturas de los tres planes (chat, procedimientos, cirugía,
  exámenes…), una palabra que el manual también prohíbe.
- **Precios que no coinciden.** `/planes/` publica Colita Feliz $29.200, Mi Amigo Fiel
  $57.200 y Amigos por Siempre $81.000. El inicio y la página de cada plan publican $35.500,
  $69.000 y $98.000. El catálogo de la plataforma tiene que coincidir con lo que TIMU confirme.
- **Coberturas contradictorias y sin términos publicados.** La hospitalización de Mi Amigo
  Fiel sale al 80 % en el inicio y al 40 % en su página. Las consultas aparecen como «1 vez»
  o «2 veces» en el inicio y «al mes» en las páginas de los planes. Todo dice «Aplica términos
  y condiciones», pero la web no publica ningún documento de términos.
- **El plegable 2026 resuelve parte de lo anterior:** la hospitalización de Mi Amigo Fiel es
  al 40 % (al 80 % en Amigos por Siempre) y las consultas son «al mes» (una en Mi Amigo Fiel,
  dos en Amigos por Siempre). No trae precios: los precios siguen sin confirmar, aplazado por
  TIMU el 2026-11-11.
