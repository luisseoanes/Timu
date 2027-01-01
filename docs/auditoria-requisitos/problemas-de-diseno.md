# Problemas de diseño de la auditoría y sus decisiones

Separado del [README](README.md) de la auditoría el 2026-11-30, con el método, los veredictos y el
recuento: aquí están los 16 problemas con lo que se decidió de cada uno, el orden en que se
decidieron y la tanda 17. El [plan de arreglos](plan-de-arreglos.md) los convierte en unidades; antes
de una unidad se lee la decisión de su problema, **y su «Aviso»** si lo tiene: los documentos 03 y 04
de TIMU tocan los problemas 1, 2, 3, 4, 5, 10 y 13.

## Orden de las decisiones

Decidido con el usuario el 2026-11-30, por dependencia y por gravedad: 1, 9, 2, 14, 12, 5, 6, 3, 10,
4, 7, 13, 8, 11, 15 y 16, y al final una tanda 17 con las obligaciones sueltas. El primer arreglo es
la guarda del punto 5 del método, y justo después, los textos de la interfaz que no son verdad
(problema 16). Las que esperan a TIMU van en la [lista de preguntas](preguntas-para-timu.md).

## Los problemas

Hallazgos de varios requisitos que tienen la misma causa. Se arreglan con una sola pieza, no
requisito a requisito, y son la base de la sesión de decisiones del final. Cada bloque añade los
suyos o amplía los que ya están.

1. **Los cambios de estado no se propagan a los procesos que dependen de ellos.** Una familia
   cancelada sigue en la ruta, en la bandeja de preventivos y con sus tareas abiertas; una
   congelada conserva lo que ya tenía agendado; un peludo retirado sigue en la bandeja. Y un peludo
   retirado de su contrato conserva su remisión a una clínica aliada: la clínica lo atiende y TIMU
   lo paga, aunque la baja de la familia sí la corta (reproducido el 2026-11-29). El docstring de
   `familias.cambiar_estado` promete unos enganches que no existen. Obligaciones: 6.23-06,
   6.23-07, 6.23-08, 6.2-05, 6.8-01 y P-17.
   **Decidido el 2026-11-30**, con el usuario:
   - **Cómo se propaga**: en la misma transacción, con un registro conectado por cada dominio (como
     hoy aliadas), y declarando además `contrato.estado_cambiado`, que usarán los problemas 4 y 10.
     Filtrar al leer no cumple 6.23-06, y solo con el outbox queda un hueco en que se atiende y se
     paga a un cancelado.
   - **Al cancelar o dar de baja**: los servicios sin empezar se cancelan con su motivo y salen de su
     ruta; los que están en ruta o en atención no se tocan y dejan una tarea a Operaciones; los
     preventivos se filtran sin cancelarse, porque cancelarlos acaba su serie (6.8-14); las tareas se
     cierran solas, salvo las de Cartera si queda deuda vencida.
   - **Al congelar**: lo agendado se suspende y vuelve solo si se reactiva antes de su fecha; si la
     fecha llega congelada, pasa a `reprogramado` con su tarea. Qué se suspende se elige en
     Administración (6.23-08, «según las reglas configuradas»), y arranca con lo de hoy como
     provisional.
   - **Peludo retirado**: lo mismo que al cancelar, solo para él, y su remisión pierde vigencia ese
     día. Provisional hasta la respuesta 17 de la [lista](preguntas-para-timu.md).
   - Esperan a TIMU: «Retirado» (6.23-05, respuesta 10) y qué sigue disponible en pausa (5).
   - **Aviso del 2026-12-01** ([documento 03](respuestas-de-timu.md)): TIMU describe que cancela sola a
     los treinta días (47), así que esta propagación se dispararía sin que nadie mire. «Retirado» y
     «Fallecido» siguen abiertos (55). «Se retiran los registros preventivos» no cambia lo decidido: se
     filtran y la historia no se borra.
   - **Los pendientes de una atención** (decidido con el usuario el 2026-12-01; lo de arriba no los
     nombraba): como los preventivos, salen del listado sin cambiar de estado y siguen en la ficha de
     su servicio.
   - **Hecho el 2026-12-02** (unidad 4): cancelar y dar de baja se propagan como se decidió, y 6.23-07
     cumple. Un servicio cancelado sale de su ruta lo cancele quien lo cancele, también desde su
     ficha, donde antes seguía como parada. Lo de una clínica aliada lo sigue su remisión. Queda de
     este problema congelar (6.23-08 y 6.2-05, unidades 17 y 18) y el peludo retirado (6.22-06,
     unidad 5; la bandeja ya lo deja fuera). Las familias canceladas antes del cambio conservan lo
     que tenían: no hay migración.
   - **Respuestas de TIMU del 2026-12-02** (47 y 48): la cancelación a los 30 días es automática, sin
     que nadie la confirme, y pasa por esta misma propagación (unidad 17). Se congela el día 6. Una
     visita que cae en la espera para reactivar la reprograma la familia o la pide como particular y la
     paga (lo particular es AD-02 del [alcance adicional](../alcance-adicional.md), sin acordar). Si la
     orientación virtual sigue con el plan congelado se le preguntó el 2026-12-03: es el valor inicial
     de lo que se suspende (unidad 18).
   - **Respuestas de TIMU del 2026-12-04** ([lo que respondió](respuestas-de-timu.md#lo-que-respondió-el-2026-12-04)):
     **la espera es obligatoria**: la cobertura vuelve 24 horas hábiles después de confirmado el pago
     (unidad 64). **Congelado no hay ningún servicio del plan, tampoco la orientación virtual**, y una
     remisión ya emitida deja de servir. **Decidido con el usuario el 2026-12-04**: es el valor inicial
     de lo que se suspende, que sigue eligiendo Administración (6.23-08 pide «según las reglas
     configuradas»); la 64 se parte en 64a (congelada sin orientación ni remisiones, y los textos que
     dicen lo contrario) y 64b (la espera, con la fecha desde la que vuelve la cobertura y el calendario
     de días hábiles); las 24 horas se cuentan, provisional hasta la pregunta 59, solo en días hábiles
     (un pago del viernes a las 3 p. m. vuelve el lunes a las 3 p. m.), desde que se aprueba o se
     registra el pago, y solo para quien estaba congelado; y la familia congelada deja de recibir los
     recordatorios de preventivos (provisional hasta la 60). La 18 depende ahora también de la 64. Y
     «Fallecido» puede ser **de la mascota o del afiliado** (55): qué pasa con el contrato cuando muere
     el titular se le pregunta (62), y Cancelado y Retirado se distinguen como se suponía (unidad 60).
   - **Respuestas de TIMU del 2026-12-04, 59 a 62** ([lo que respondió](respuestas-de-timu.md#las-respuestas-59-a-65-recibidas-el-2026-12-04)):
     las 24 horas hábiles se cuentan en días hábiles (59: lo provisional; el sábado no lo es, como dijo
     la 48). **La congelada sí recibe los recordatorios** (60), aunque no puede programar: se
     descarta cortarlos, que no se había construido, y la 64a se queda sin esa parte. Y **si fallece el
     titular el plan se cancela**, y un familiar puede retomarlo dentro de 30 días calendario con un
     contrato nuevo (62). **Decidido con el usuario el 2026-12-05** (unidad 60, provisional hasta la
     66): la cancelación lleva el motivo «fallecimiento del titular», y el familiar lo retoma en la
     misma familia, con titular y contrato nuevos, conservando los peludos, su historia, el plan y el
     precio, sin carencia y con la aprobación de Comercial (66); lo que se debía queda en el contrato
     cancelado.
   - **Respuesta 66 de TIMU (2026-12-05**, [lo que respondió](respuestas-de-timu.md#la-respuesta-66-y-la-confirmación-de-lo-dicho-recibidas-el-2026-12-05)): confirma conservar el plan, el precio y
     el tiempo de afiliación, sin carencia, con un contrato nuevo, y pasados 30 días es una afiliación
     nueva. **Cambia la deuda**: la continuación exige quedar a paz y salvo, no dejarla en el contrato
     cancelado. Siguen provisionales la ficha (la misma, con titular nuevo) y la aprobación de Comercial.
   - **Hecho el 2026-12-05** (unidad 64): al congelarse se abre un periodo sin cobertura y, al salir, la cobertura vuelve 24 horas hábiles después, contadas con el calendario de festivos de Colombia (Ley 51 de 1983 y Ley 2578 de 2026); en la espera solo se agenda para después. Sin cobertura no se pide ni se toma la orientación virtual, y una remisión queda suspendida, no cortada (vuelve a servir con la cobertura; lo atendido un día sin cobertura no se cubre). El portal, el aviso de reactivación, el guion de la IA y las condiciones del contrato lo dicen. 6.2-06 cumple; queda de este problema suspender lo agendado y que Administración elija qué se suspende (unidad 18).
   - **Hecho el 2026-12-10** (unidad 5): retirar un peludo se propaga en la misma transacción, con un
     registro como el de la cancelación (`SIGUEN_AL_RETIRO` en `contratos`, decidido con el usuario ese
     día). Sus servicios sin empezar se cancelan con su motivo y salen de la ruta; los que están en ruta o
     en atención dejan una tarea a Operaciones; se cierran solo las tareas de sus servicios cancelados
     (la familia sigue afiliada); sus pendientes salen del listado sin cambiar de estado; y su remisión
     por usar deja de servir ese día. El recordatorio ya lo dejaba fuera, y ahora una prueba lo fija.
     6.22-06 cumple (provisional hasta la pregunta 6.22-06); 6.8-01 sigue Parcial por el plan (unidad
     14). El aviso de baja del panel lo dice: «Sus citas sin empezar se cancelan y su remisión a una
     clínica aliada deja de servir hoy» (decidido con el usuario el 2026-12-10).
2. **No se registra la gestión con la familia.** Ni el servicio, ni el pendiente, ni el preventivo
   guardan que se la contactó, qué respondió o que no contestó; «no autorizado» se resuelve de tres
   formas distintas; y el portal le dice «Confirmada» a una cita que nadie confirmó, después de
   prometerle al agendarla que se la confirman por WhatsApp, cosa que nada hace. En cartera,
   queda lo que la plataforma le escribe a la familia, pero no que alguien del equipo la llamó ni
   qué prometió. Al programar, lo que la familia pide sin fecha no queda en ninguna parte, la
   autorización del servicio es la del médico y no la de la familia, y no hay confirmación.
   En los preventivos, la familia solo puede autorizar o no: «más adelante» o «no contestó» no
   caben. Obligaciones: P-12, 6.10-02, 6.10-05, 6.10-09, 6.10-10, 6.2-20, 6.5-02, 6.5-03, 6.5-11,
   6.5-13, 6.8-12, 6.8-13 y
   6.8-14 (añadida el 2026-11-30: no estaba en ninguno).
   **Decidido el 2026-11-30**, con el usuario:
   - **Un registro único de gestiones**: familia, sobre qué (servicio, preventivo, pendiente, cuota o
     ninguna), canal, resultado, nota, quién y próximo contacto, que deja su tarea. Publica
     `gestion.registrada` para el motor. Campos en cada entidad no dan historial (6.2-20).
   - **Confirmado y No autorizado son estados** del servicio; **Contactado y Sin respuesta**, el
     resultado de la última gestión, filtrables y con reglas. Equivalencia aprobada para 6.10-02 y
     6.10-10 (tipo Ejemplo), que se aplica cuando exista. El rechazo se llama «No autorizado» en el
     servicio, el preventivo y el pendiente.
   - **La confirmación** (6.5-13): al programar sale un aviso por WhatsApp y la cita queda
     «Programada»; la confirma la familia en el portal o el equipo registra su respuesta. Sin
     confirmar hay una tarea el día anterior, y la visita no se cae.
   - **Equivalencias aprobadas**: `agendado` es Programado (6.10-04) y `completado` es Realizado
     (6.10-06); `solicitado` es Pendiente (6.10-01), pero hoy solo existe un instante, así que esa
     fila es Parcial hasta el problema 14. El panel los dirá con las palabras del documento.
   - **«Ahora no» en un preventivo** (6.8-14): más adelante mueve la fecha (30 días por defecto,
     provisional hasta la respuesta 23); no esta dosis deja programada la siguiente; nunca cierra la
     serie con su motivo y se puede reabrir.
   - **Aviso del 2026-12-01** ([documento 03](respuestas-de-timu.md)): TIMU lleva lo autorizado con cuatro
     estados (No contactado, En espera de usuario, Gestionado, Pendiente). Se le propuso llevarlos como
     resultado de la gestión, aparte de si el servicio se hizo. Y la confirmación ya tiene contenido:
     fecha, rango horario, servicio, profesional y observaciones.
   - **Respuesta de TIMU del 2026-12-04** (57): toda la parte III del documento 03 entra, también su
     apartado 10, que conserva esos cuatro estados. **Cambiado con el usuario el 2026-12-04**: el
     seguimiento de lo autorizado sin hacer usa los cuatro estados de TIMU (No contactado, En espera
     de usuario, Gestionado y Pendiente), y «Realizado» (6.10-06) sigue siendo el estado del servicio,
     porque «Gestionado» no dice que se hizo. «Contactado» y «Sin respuesta» quedan como resultado de
     cada gestión. Cambia el contenido de las unidades 10 y 11.
   - **Al abrir la unidad 9** (decidido con el usuario el 2026-12-10): el documento 03 (I.1.6) dice que
     Atención confirma después de organizar la ruta, con el rango horario y el profesional, que solo
     existen entonces. La confirmación de una visita en ruta va con el aviso de la ruta, en un solo
     mensaje con lo que pide TIMU; la de la clínica, al programarla. La plantilla es nueva y se declara
     aparte (cambiar las variables de la de la ventana rompe donde ya está creada). «No autorizado»
     en el preventivo va con la unidad 12. **Hecha la 6a** (2026-12-10): `confirmado` y
     `no_autorizado` son estados del servicio, y el pendiente rechazado se llama `no_autorizado`.
   - **Decidido con el usuario el 2026-12-19**, al empezar la unidad 9, en cuatro partes.
     - **9a, lo confirmado cuenta como lo programado.** Al abrirla, `confirmado` faltaba en el cupo de
       la agenda, en los pendientes de la ficha, en lo que se cancela al irse la familia o el peludo,
       en las rutas, en el portal y en lo que viene del Inicio.
     - **9b, confirmar.** La familia con un botón «Confirmar cita» en el portal, en la clínica desde que
       se programa y en casa cuando la visita ya tiene ruta (antes no hay franja ni profesional). El
       equipo registra la respuesta cuando sea, con su medio. Un campo nuevo y opcional, las
       indicaciones para la familia, porque las observaciones mezclan notas del equipo y de la familia.
     - **9c, los avisos.** Dos plantillas nuevas, la de la visita, que sale con la ruta, y la de la
       clínica, al programarla, que no dice el profesional porque allí nadie lo asigna antes. Las dos
       con **dos botones**. «Confirmo» confirma la cita sola. «No puedo ir» **no la cancela**, deja una
       tarea alta a Atención para cambiarla o cancelarla, porque muchas veces se quiere otra fecha y
       cancelar suelta el cupo. La plataforma contesta con un acuse corto. Un texto libre lo atiende una
       persona. Si la llegada nueva se sale de la franja avisada, se avisa el cambio y la cita sigue
       confirmada. Sin confirmar, una tarea por cita para Atención el día hábil anterior, que se cierra
       sola al confirmar o cancelar y dice si el aviso salió o si falta planear la ruta.
     - **9d, las palabras y las promesas.** En el panel, Pendiente, Programado, Confirmado y Realizado.
       En el portal siguen Recibida, Programada y Atendida, y se suma Confirmada.
     - **Hechas las cuatro el 2026-12-19.** El segundo botón dice «No puedo ese día», porque a una visita
       en casa nadie va. Si el mensaje del cambio de hora no sale, deja una tarea para llamar a la
       familia. Al hacerlas se encontraron tres fallos anteriores, ya corregidos. Una visita
       reprogramada seguía en la ruta del día viejo, lo que cancelaba la familia seguía en la ruta, y el
       recuento de visitas en casa de un municipio olvidaba lo confirmado.
     - **Cuando solo cambia quien va a su casa, a la familia se le avisa por WhatsApp** (decidido con el
       usuario el 2026-12-19, después de cerrarla). Hoy el portal dice el nombre de la ruta de ahora y
       nadie le escribe si la hora sigue en la franja. Tampoco lo dice `franja_cambiada`, que lleva la
       hora nueva y no el nombre. Va con la **unidad 18**, que ya toca las rutas y sus avisos. Por
       resolver al abrirla, si es una plantilla más o si `franja_cambiada` dice las dos cosas, y si un
       mensaje que no sale deja la tarea de llamar, como con la hora.
3. **Lo que la familia ya dio no siempre llega a su ficha.** El bot comercial pregunta la ciudad y
   los peludos y no los pasa al registro; Comercial no convierte un interesado en familia; la
   afiliación no pregunta lo preventivo y el calendario no sabe qué recibió ya la mascota; y
   `POST /formularios/familia` no lo alimenta nadie. Lo que la mascota recibió fuera (otra clínica,
   antes de afiliarse) no tiene cómo registrarse: aplicarlo pide una autorización para algo ya
   hecho, y cancelarlo termina su serie. Por lo mismo, el historial preventivo de las familias de
   hoy no se podrá migrar por la plataforma. Y el formulario con el que TIMU pide autorizar un
   preventivo no existe: la familia agenda en el portal o le dice al equipo. Sin lo preventivo de
   la afiliación, a todo adulto se le programa cada refuerzo el día que se afilia, y al día
   siguiente su carnet, también el que verifica un tercero, lo dice vencido (reproducido el
   2026-11-27). Obligaciones: P-10, 6.1-27, 6.12-06, 6.8-06, 6.9-01, 6.13-01 a 6.13-06, 6.15-06,
   10-03 y 13-05.
   **Decidido el 2026-11-30**, con el usuario:
   - **Lo aplicado fuera se registra** con fecha, producto, lote y de dónde sale (la familia, el
     carnet de otra clínica o la migración), sin pedir autorización y recalculando la serie. El
     carnet lo distingue de lo aplicado por TIMU: un tercero lo verifica.
   - **La afiliación pregunta lo preventivo** de cada peludo (los campos de 6.13, con «no sé»), en el
     registro en línea y en el panel. Sin datos no se dice vencido, sino «sin información previa», y
     queda la tarea de pedir el carnet (6.13-07). No espera la respuesta 21.
   - **El formulario de autorización** (6.9-01): por enlace de un solo uso en el recordatorio y en
     el portal, con sí, más adelante o no por preventivo y las novedades de salud; el equipo revisa
     antes de programar (6.9-02), también lo que se agenda en el portal. Sus preguntas se ajustan con
     la 21.
   - **Del interesado a la familia** (6.1-27): el enlace del bot lleva un código opaco que caduca con
     ciudad, especies y plan, y «Convertir en familia» abre el alta con lo que se sabe.
   - **`POST /formularios/familia` se retira**: nadie lo usa y sus propias pruebas muestran que, sin
     identificarse, llena los campos vacíos de una familia existente y le añade peludos
     (`test_formulario_completa_sin_sobrescribir`, `backend/tests/test_familias.py`). Retirado el
     mismo día, en la unidad 2, con lo que la base le dejaba a `publico` para hacerlo (migración `0065`).
   - **Aviso del 2026-12-01** ([documento 03](respuestas-de-timu.md)): los campos que TIMU pregunta en la
     afiliación ya se saben, y son más que lo preventivo. Los preventivos no los autoriza por formulario:
     los ofrece por WhatsApp; 6.9-01 lo sigue pidiendo. Una segunda revisión antes de activar (52)
     cambiaría 6.12.
4. **Lo automático le habla a la familia, no al equipo.** La cartera le escribe sola a la familia
   (avisos de mora, congelamiento, reactivación), pero al equipo no le crea tareas ni alertas: la
   mora de una familia sin tarjeta no deja ninguna tarea, el motor no deja que una regla de cartera
   cree una ni avise al equipo, y nadie se entera de un congelamiento ni del retiro de un peludo
   de un contrato. Las dos tareas que sí existen son del cobro con tarjeta guardada, y ninguna
   pantalla registra una tarjeta, aunque a TIMU se le dijo que hay cobro automático (9-05).
   Mientras las plantillas de mora no estén aprobadas en Meta, la mora solo la ve quien entra al
   panel (el Inicio y la bandeja). Tampoco crea tarea un pendiente
   de una atención, ni deja seguimiento una orientación virtual. En el motor, el cambio de estado
   de la afiliación no es un momento del que colgar una regla, y una regla de cartera solo cambia
   el estado o le escribe a la familia (comprobado el 2026-11-29). Obligaciones: P-16, 6.2-01, 6.2-09,
   6.2-10, 6.3-06, 6.6-04, 6.17-06, 7-02, 7-07 y 9-05.
   Se añade 6.20-02, de la tanda 17: tras una orientación no sale la encuesta.
   **Decidido el 2026-11-30**, con el usuario:
   - **Seis tareas que vienen puestas como reglas editables**, una por familia y motivo, provisionales
     hasta las respuestas 4, 25 y 26: mora (se cierra al pagar), congelamiento y cobro rechazado a
     Cartera; retiro de un peludo a Comercial (6.3-06); pendiente a Servicio al cliente, con
     responsable y vencimiento (6.6-04); y seguimiento de la orientación al médico (6.17-06).
   - **Una alerta es un aviso en el panel**, por área, con leído y sin leer, en la campana y el
     Inicio. No asigna trabajo; la tarea sí. Sin correo: no lo pide ningún requisito.
   - **La tarjeta guardada** (9-05): se construye la pantalla del portal, con el formulario de Wompi
     para que los datos no pasen por el servidor, cuando Wompi habilite el cobro recurrente y haya
     llaves de pruebas. Mientras, no se le afirma a TIMU (problema 16).
   - **Cerrar una orientación** publica su evento, y con él salen la encuesta y el seguimiento.
   - **Aviso del 2026-12-01** ([documento 03](respuestas-de-timu.md)): los días de la mora y quién recibe
     cada tarea cambian (47, 50 y 51): en TIMU la cartera la lleva Administración. La tarjeta guardada
     puede no depender de Wompi: su documentación no pide habilitar tarjetas ni Nequi.
   - **Mensaje de TIMU del 2026-12-14**. La cuenta de Wompi está activada. La tarjeta guardada sigue
     esperando el usuario para nosotros (con él, las llaves de pruebas) y lo que diga el asesor de las
     fuentes de pago, pedidos otra vez ese día.
   - **Mensaje de TIMU del 2026-12-16**. Está creando el rol «Desarrollo» y mandó la lista de permisos
     de su panel. Se le piden solo ver las transacciones y el módulo de desarrolladores. El asesor de las
     fuentes de pago sigue sin respuesta, y se le recordó ese día.
   - **Mensaje de TIMU del 2026-12-23**. El asesor explicó cómo se crea una fuente de pago, sin decir si
     la cuenta la tiene habilitada. **Decidido con el usuario ese día**, la tarjeta guardada ya no lo
     espera y se comprueba en el sandbox. El usuario de Wompi está activado, y faltan las llaves de
     pruebas. La pantalla muestra los dos contratos de Wompi, y la familia los acepta antes de guardar la
     tarjeta.
   - **El acceso a Wompi, el 2026-12-24**. Con nuestro usuario se abre el registro de un comercio nuevo y
     no el de TIMU, y el soporte de Wompi no lo resolvió. **Decidido con el usuario ese día**, se le pide a
     TIMU una captura de cómo sale en «Roles y Usuarios», y las llaves de pruebas no se le piden todavía.
     La prueba en el sandbox espera a eso.
   - **Respuestas de TIMU del 2026-12-02** (47, 50 y 51): la mora va del día 1 al 5 (con acceso), se
     congela el día 6 y se cancela el 30. Las tareas de mora y congelamiento van a **Administración**,
     que lleva la cartera y el cobro; el reparto lo hace la unidad 59 antes que la 22 y la 23.
5. **El periodo congelado no tiene política.** Congelada, la afiliación deja de emitir cuotas,
   pero la emisión retoma desde la última emitida: al reactivarse se cobran de golpe los meses
   congelados, ya vencidos, y la familia vuelve a congelarse al día siguiente (reproducido el
   2026-11-25). Ni el código ni el documento dicen si esos meses se cobran, se perdonan o corren la
   renovación. Obligaciones: P-08, 6.2-05, 6.2-06 y 6.2-14 (junto con 6.23-03 y 6.23-08).
   Se añaden 6.23-02 y 6.23-04 el 2026-12-03, cuando la respuesta 47 los dejó Parcial.
   **Decidido el 2026-11-30**, con el usuario:
   - **La política es un dato**: `perdonar` (la inicial, provisional hasta la respuesta 3) o
     `cobrar`, y si la renovación se corre (no, provisional). Cada congelamiento queda registrado
     con su inicio, su fin y la política aplicada. Se arranca perdonando porque cobrar de más
     obliga a devolver y no cobrar se puede corregir.
   - **Al reactivarse** la emisión sigue en el primer corte desde ese día, también en los periodos
     de varios meses, sin prorratear. Se pide lo mismo que dice el estado de cuenta, y congelada el
     próximo cobro es «cuando se reactive» (6.2-14).
   - **Al desplegar**, la migración crea el registro de las congeladas de hoy con la fecha de su
     auditoría, y no toca cuotas ya emitidas.
   - Que una congelada acabe cancelándose espera la respuesta 1. 6.2-05 sigue Parcial hasta que
     TIMU dé la política.
   - **Aviso del 2026-12-01** ([documento 03](respuestas-de-timu.md)): **no se construye sin las respuestas
     47 y 49.** TIMU congela a los cinco días, cancela a los treinta y hace esperar al reactivar; en un
     plan mensual no se acumularía ninguna cuota, y la política de los meses congelados sobraría.
   - **Respuestas de TIMU del 2026-12-02 (47 a 49): la decisión de arriba se descarta casi entera**, sin
     que se haya construido nada. TIMU no cobra intereses, y **congelado se siguen generando y
     venciendo las cuotas**: para ponerse al día se pagan todas las vencidas. Así que no hay política
     que elegir (ni `perdonar` ni un dato), ni registro de cada congelamiento, ni emisión desde el
     primer corte tras reactivarse, ni «próximo cobro: cuando se reactive», ni migración de las
     congeladas: **congelada sigue emitiendo**, y eso arregla 6.2-06. Las reglas son de todos los planes
     (mensual a anual): en mora del día 1 al 5 con acceso a todo, congelada el día 6, cancelada sola el
     día 30. La cobertura vuelve «dentro de las siguientes 24 horas hábiles» tras confirmar el pago
     (48), sin tramos; si es un plazo máximo o una espera obligatoria se le preguntó el 2026-12-03.
     Unidades 17 (la mora) y 64 (la espera, si la hay).
   - **Hecho el 2026-12-03** (unidad 17): congelada sigue emitiendo, y 6.2-06 pasa de Contradice a
     Parcial (queda la espera de la 48). Las reglas de TIMU (en mora el día 1, congelada el 6,
     cancelada sola el 30 por `cartera.cancelar`), la migración de las sembradas sin pisar lo editado y
     los avisos reordenados, y los días de gracia con acceso a todo: 6.23-02 y 6.23-04 cumplen. Queda
     6.2-05 (lo agendado, unidad 18).
6. **La renovación es solo una fecha.** Renovar mueve `fecha_renovacion` un año y nada más: no
   aplica ninguna regla, no actualiza el precio, no deja un registro que se vea y no cierra su
   tarea. El precio, en cambio, se vuelve a cotizar con la lista del día cada vez que entra o sale
   un peludo. Y no renovar solo impide agendar: la familia con el plan vencido sigue recibiendo
   cuotas, cobros y avisos de mora. Como renovar no deja un registro propio, el dashboard tampoco
   puede contar las renovaciones hechas. Obligaciones: 6.4-03, 6.4-04, 6.4-06, 6.3-04 y 8-11.
   Visto al decidir (2026-11-30): cambiar una tarifa sobrescribe su valor
   (`backend/app/modules/planes/service.py:115`), así que hoy no hay lista anterior que conservar.
   **Decidido el 2026-11-30**, con el usuario:
   - **La lista de precios tiene vigencia**: cambiar un precio crea una lista nueva, y el contrato
     cotiza con la suya hasta que renueva. Un peludo nuevo entra con la del contrato (provisional).
   - **Renovar aplica una regla editable** (lista vigente, porcentaje o conservar; la inicial, lista
     vigente, provisional hasta la respuesta 6), enseña lo que paga y lo que pagará antes de
     confirmar, rige desde la siguiente cuota, queda registrada, cierra su tarea y se cuenta en el
     dashboard (8-11). Ninguna renovación sube el precio sola.
   - **Quien no renueva y sigue al día conserva el servicio** (provisional hasta la 7), con tarea a
     Comercial y vista de vencidas sin renovar: cobrar lo que no se da no lo pide ningún requisito.
   - **La lista guarda también los beneficios** (decidido con el usuario el 2027-01-01). Editar un plan
     cambiaba enseguida lo que cubre a quien ya había firmado (reproducido el 2026-12-30), y el contrato
     dice «durante la vigencia». Cada contrato conserva los suyos hasta renovar, provisional hasta la
     respuesta 6. Unidad 19.
   - **El retiro de un peludo es una regla** (desde la siguiente cuota o con ajuste prorrateado; la
     inicial, la de hoy, provisional hasta la 9), y el alta desde el panel usa la misma que la del
     portal. 6.3 sigue «Por decidir» hasta la 8.
7. **Lo que se registra no se ve.** La base guarda cada aviso de mora con su regla, cada cambio
   de valor de un contrato (`cambios_plan`) y la auditoría de cada cambio del contrato, pero
   ninguna pantalla ni ruta los lee: el Historial de la familia solo muestra los cambios de su
   ficha. Lo mismo con la historia de estados de un servicio, de la que la ficha solo dice el
   motivo del último cambio, y con la de un pendiente. Y con las remisiones a una clínica aliada:
   ninguna ruta devuelve el resumen que escribe la clínica, a la que se le dice que lo lee el
   equipo, ni quién la emitió, quién la reportó o por qué se anuló (reproducido el 2026-11-29). Ni
   el dashboard: los servicios reprogramados no se cuentan porque esa historia solo está en la
   auditoría. La trazabilidad existe solo para quien consulta la base. Obligaciones: 6.2-20,
   6.3-07, 6.4-06, 6.4-07, 6.5-14, 6.6-08, 6.22-11, 4-05 y 11-07 (8-16 cumple desde el
   2026-12-11).
   **Decidido el 2026-11-30**, con el usuario:
   - **Una línea de tiempo en palabras** del contrato, el servicio, el pendiente y la remisión (estados,
     cambios de plan, avisos, renovaciones, gestiones), con el permiso de su ficha, **y un visor de
     auditoría** solo de Administración (4-05 y 11-07). Lo clínico no se ve en la historia de otro
     perfil.
   - **La historia de estados del servicio es una tabla** que solo crece, llenada desde la auditoría:
     alimenta la línea y cuenta los reprogramados (8-16). Un indicador no lee el JSON de la auditoría.
     **Hecha el 2026-12-11** (unidad 6b, migración 0085): la escribe la base en cada alta y cambio de
     estado, sin el motivo (es texto libre, y la anonimización lo borra en el servicio). El
     indicador cuenta los servicios distintos reprogramados del período, como una cifra más para
     Gerencia y Administración (decidido con el usuario ese día). En el panel va en el Tablero de
     Administración y en Gerencia, no en la línea de tres de Administración, y la franja reparte cinco
     y siete cifras en filas llenas (decidido con el usuario el 2026-12-11). 8-16 cumple.
   - **El resumen de la clínica aliada** lo leen Atención y los médicos, y entra en la historia clínica
     como nota de la clínica; la remisión dice quién la emitió, quién la reportó y por qué se anuló.
   - **A la familia no se le muestra** la historia interna: no lo pide ningún requisito.
8. **El equipo solo le escribe a quien acaba de escribir, y solo desde Comercial.** Desde el
   panel, lo único que deja escribirle a alguien es la bandeja de conversaciones de Comercial: el
   asesor contesta, dentro de las 24 horas, a quien escribió y pasó a un asesor. Ni la ficha, ni la
   bandeja de cartera o la de preventivos, ni un pendiente dejan escribirle a la familia. Atención
   al cliente no tiene ninguna forma de hacerlo. La API tiene cómo mandar una plantilla o un texto
   (`POST /comunicaciones/mensajes/plantilla` y `/texto`), pero ninguna pantalla lo usa. Lo demás,
   el equipo lo escribe fuera, por WhatsApp: también el código de una remisión a una clínica
   aliada, aunque el panel diga que a la familia le llega por WhatsApp. Va junto con la fila de 6.17
   y 6.19 de [lo que falta](../pendiente-en-el-codigo.md) (WhatsApp en coexistencia). Obligaciones:
   6.3-08, 6.6-05, 6.8-12, 6.22-11, 13-05, y el hueco de 6.2-11.
   **Decidido el 2026-11-30**, con el usuario:
   - **«Escribir» en la ficha, la cartera, el preventivo, el pendiente, el servicio y la remisión**:
     texto libre dentro de las 24 horas y, fuera, una plantilla aprobada con sus datos. Guarda quién
     escribió y sobre qué, y crea una gestión. Con 360dialog, además, un enlace que abre la app (lo
     escrito allí no tiene ventana y llega una copia).
   - **Escriben Comercial y Atención**, y el médico solo en la orientación que atiende.
   - **El código de la remisión** sale por WhatsApp al emitirla, con plantilla nueva, y se ve en el
     portal (6.22-11), provisional hasta la respuesta 18.
   - **Al retirar un peludo o crear un pendiente no sale un aviso solo**: lo manda el equipo desde su
     tarea, porque el peludo puede haber fallecido.
9. **La autorización es una marca que se revisa tarde.** El servicio que la requiere se programa
   primero: toma su fecha y su cupo, y después espera. La autorización es la del médico, no la de
   la familia, y solo se exige para salir en ruta o atender. Antes de eso, «Confirmar agenda» lo
   pasa a `agendado` sin ella, y el planificador lo mete en una ruta (reproducido el 2026-11-25).
   Obligaciones: 6.5-02 y 6.5-15 (6.6-09, 6.10-03 y 6.5-11 cumplen desde el 2026-12-12).
   **Decidido el 2026-11-30**, con el usuario:
   - **«Autorizado» es un estado del servicio**: `solicitado` → `pendiente_autorizacion` →
     `autorizado` → `agendado`. Cerrar solo el atajo dejaba la cita en la agenda mientras espera, que
     es la mitad de 6.6-09.
   - **Dos autorizaciones**, la del profesional y la de la familia, cada una con quién, cuándo y por
     qué medio; el tipo de servicio dice cuáles pide (6.5-11 y 6.5-15: la ecografía pide la del
     usuario). Lo que la familia agenda en el portal es su autorización.
   - **Mientras espera no ocupa cupo**: la fecha es una propuesta y el cupo se revalida al programar.
   - **Lo que ya está en la base**: lo agendado sin su autorización vuelve a esperarla y sale de la
     ruta si no ha arrancado; lo que está en curso no se toca.
   - El grafo se migra una sola vez, con el problema 2. Que vacunación y desparasitación pidan solo
     la de la familia es provisional.
   - **Al abrir las unidades 6 a 9** (decidido con el usuario el 2026-12-10): el grafo, en la 6a; los
     datos existentes, en la 7, porque lo que cada servicio espera depende de las autorizaciones
     por tipo; se mantiene lo provisional de vacunación y desparasitación, que quita el paso del
     médico (encaja con el documento 03, I.1.5: la familia acepta el preventivo por WhatsApp).
     **Hecha la 6a el 2026-12-10** (migración 0084): el atajo de la espera a la agenda se cerró, y
     autorizar, no autorizar y confirmar ya no se pueden hacer con el cambio de estado suelto.
   - **Al abrir la unidad 7** (decidido con el usuario el 2026-12-11). Con la última autorización el
     servicio se programa si su fecha aún cabe, y si no queda «Autorizado» con una tarea a Atención.
     El equipo registra la autorización de la familia al agendar, con su medio. La autorización vieja
     del médico sigue valiendo en lo ya agendado. La ficha lleva un apartado «Autorizaciones».
     **Hecha la 7a el 2026-12-12** (migración 0086). Cada tipo dice si pide la de la familia, el
     servicio la guarda con quién, cuándo y por qué medio, y lo que espera no ocupa cupo. La espera de
     la familia le deja la tarea a Atención y la del profesional al médico (la regla sembrada cambió
     donde no la editó Administración). El médico lee la agenda, porque su autorización puede ser la
     que programa. Lo agendado sin su autorización volvió a esperarla y salió de las rutas sin
     arrancar. **Hecha la 7b el 2026-12-12**. Al agendar, un selector pregunta si la familia ya lo
     autorizó y por dónde. La ficha tiene el apartado «Autorizaciones» y, en lo autorizado sin cupo,
     «Programar» con la ventana de reprogramar (decidido con el usuario ese día). Se cerró además un
     hueco de la 7a: el cambio de estado suelto programaba lo autorizado sin tomar el cupo. **Hecha la
     7c el 2026-12-12**. El portal dice qué autorización falta en cada cita: la de la familia se la
     pide («escríbenos por WhatsApp para darla»), la del médico la revisa él, y la fecha es una
     propuesta. Lo autorizado sin cupo se dice «Autorizada» («te escribimos para acordar otra»,
     que respalda la tarea de Atención), y lo no autorizado, «No autorizada» (textos decididos con el
     usuario ese día). Lo que espera no pasa a «Pasadas» aunque su fecha propuesta ya pasara.
10. **Lo que TIMU tendría que poder ajustar está en el código o en variables de entorno.** El
    motor de reglas y las tarifas se editan sin desplegar, pero otras cosas no: el flujo de cada
    tipo de servicio (su duración, si requiere autorización y sus pasos) y los tipos nuevos; los
    tramos de peludos y su máximo; la ventana de renovación de 90 días; y la jornada y el máximo de
    atenciones de una ruta. Y el motor mismo tiene siete momentos fijos, con sus datos y sus
    acciones: una automatización sobre otra fecha, un pago, una respuesta, la edad de la mascota,
    el barrio o un segmento necesita un desarrollador. Las Secciones 3 y 4 piden reglas que se
    modifiquen sin reconstruir la plataforma. Obligaciones: 6.3-09, 6.5-15, 6.7-12, 6.16-10, 7-01 a
    7-07, 7-09, 7-10 y 14-12 (y lo fijo de 6.4-02 y 6.7-06).
    **Decidido el 2026-11-30**, con el usuario:
    - **El motor se amplía por momentos** sobre los eventos del outbox: afiliación, estado de la
      afiliación, pago, gestión, encuesta, preventivo y uno diario por fechas, con un contexto común
      (familia, plan, peludo, barrio, segmento) y tarea, aviso a la familia o alerta al equipo. En dos
      tandas: primero lo que necesita el problema 4. El diario lleva un tope de mensajes por regla y
      familia y la vista previa de a cuántas alcanza. Un motor de campos libres no lo pide nadie.
    - **Administración crea y edita los tipos de servicio** (modalidad, duración, autorizaciones,
      pasos, si la familia lo agenda), sin tocar lo ya agendado.
    - **Pasan a Administración** la jornada y el máximo de atenciones, la ventana de renovación, los
      plazos de recordatorio y de remisión, y los tramos y el máximo de peludos (6.3-09).
    - **Segmentos**: se añaden los datos que gane el motor. 6.16-10 se da por Equivalente: «definidos
      posteriormente» admite que un criterio nuevo lo añada un desarrollador.
    - **Aviso del 2026-12-01** ([documento 03](respuestas-de-timu.md)): falta la acción de cancelar, y
      cambiar las reglas ya sembradas pide una migración de datos: `reglas.sembrar` nunca las modifica.
    - **Respuesta de TIMU del 2026-12-02** (47): cancelar sola a los 30 días es obligatorio. La acción
      `cancelar` de las reglas `cartera.estado` y la migración de las sembradas van en la unidad 17.
11. **Lo clínico son consultas sueltas y texto libre.** La historia es una lista de consultas
    firmadas, bien protegida, pero sin episodios: una evolución, un control o un seguimiento son
    otra consulta, sin vínculo con la que los originó. Un procedimiento, una orden de examen o un
    pendiente son texto dentro de un apartado, y no hay kardex. Solo la fórmula médica es una
    orden con datos. Obligaciones: 6.6-01, 6.14-07, 6.14-08, 6.14-09, 6.14-11 y 6.14-12.
    **Decidido el 2026-11-30**, con el usuario:
    - **El episodio** agrupa la consulta que lo abre con sus evoluciones, controles y seguimientos, y
      cada entrada dice su tipo; se cierra a mano y lo antiguo queda en el suyo.
    - **Procedimiento** (qué, cuándo, quién, con qué) firmado con la entrada, y **orden** de examen o
      de procedimiento con su PDF, que crea el pendiente con su tipo hasta el resultado adjunto.
    - **El kardex es el registro de lo administrado** (medicamento, dosis, vía, hora, quién, lote),
      que solo crece, sin camas ni ingresos: el documento lo pide sin condición. La respuesta 24
      ajusta los campos, las pautas y los horarios.
    - **«Examen físico» pasa a «Examen físico y hallazgos»**: 6.14-04 es Equivalente.
    - **Lo que la familia responde al seguimiento** aparece en el episodio como nota suya, no firmada.
    - Un veterinario de TIMU revisa los campos antes de producción, y el portal muestra las órdenes
      pero no el kardex (confirmado por el usuario el 2026-11-30).
12. **Lo que cubre el plan solo se mira al agendar un servicio.** La elegibilidad de `agendar`
    comprueba el beneficio y su cupo, aunque mal contado (6.5-07) y sin la carencia. En los demás
    sitios nadie mira el plan: ni el calendario preventivo y su bandeja, que piden autorizar
    preventivos que el plan no incluye; ni el pendiente de una atención, que no dice qué servicio
    es; ni la orientación virtual, que se acepta sin el beneficio y sin contar su cupo. La
    remisión a una clínica aliada usa la misma elegibilidad, también sin la carencia, pero lo que
    cubre no sale del plan: aplica el porcentaje y el tope del convenio con la clínica aunque el
    contrato de la familia diga otro, y la tarifa del convenio no limita lo que la clínica reporta
    (reproducido el 2026-11-29). El porcentaje, el copago y el tope por episodio del plan solo se
    le dicen a la familia: nada los aplica. Obligaciones: 6.5-06, 6.5-07, 6.5-10 (desde la
    respuesta 67, 2026-12-10), 6.6-02, 6.6-03 (traída de la tanda 17), 6.8-01, 6.17-01, 6.22-08 y
    6.22-10.
    **Decidido el 2026-11-30**, con el usuario:
    - **Una sola respuesta de cobertura** por peludo, tipo y fecha (incluido, usos, disponible,
      carencia, porcentaje, copago y tope), que usan agendar, preventivos, pendientes, orientación,
      remisiones y portal.
    - **El cupo se cuenta en el periodo de la fecha de la cita**, con principio y fin; que el año sea
      el calendario o el de afiliación es un dato del plan, «calendario» provisional (respuesta 11).
    - **La carencia se aplica al agendar**, desde que ese peludo entró al plan (provisional, 12), y un
      plan sin beneficios no cubre nada ni se puede activar.
    - **En una clínica aliada manda el plan** (6.22-10): su porcentaje, hasta la tarifa pactada y el
      tope por episodio. Provisional hasta la 15; que la tarifa sea un máximo no lo dice ningún
      requisito. El beneficio por clase de atención espera la 13.
    - **Preventivos**: la bandeja y el recordatorio ofrecen solo lo incluido; lo demás sigue en el
      calendario y el carnet como «no incluido en su plan». **Pendientes**: con su tipo de servicio,
      dicen la cobertura antes de pedir la autorización; el valor si se conoce y si no las
      condiciones (6.6-03, «y/o»). **Orientación**: mira el beneficio y cuenta su cupo, y una
      urgencia no se rechaza nunca (cupo provisional hasta la 25).
    - **Respuesta de TIMU del 2026-12-04** (63, [lo que respondió](respuestas-de-timu.md#las-respuestas-59-a-65-recibidas-el-2026-12-04)):
      en Girardota y Barbosa **no hay personal domiciliario**, y en Copacabana solo la zona céntrica y
      con cita programada. Hoy nada lo mira: se agenda y se rutea a domicilio en los once municipios, y
      el registro y los planes lo prometen en todos (6.5-06). **Decidido con el usuario el
      2026-12-05**: unidad 70, después de la 64. Un modo de atención por municipio que edita
      Administración (a domicilio, solo programada en la zona céntrica, o sin domicilio); la respuesta
      de cobertura niega el domicilio donde no hay personal, Copacabana avisa a quien agenda (la zona
      céntrica la juzga él; no se le pregunta a TIMU), y el registro y el portal lo dicen de frente. El
      reembolso sigue siendo AD-01. **TIMU lo confirmó el 2026-12-05** («efectivamente es así»).
      **Hecha el 2026-12-06** (unidad 70). Lo que dejó para el guion de la IA está en la fila de 13-04 de
      [lo que falta en el código](../pendiente-en-el-codigo.md).
    - **Respuesta de TIMU del 2026-12-10** (67, [lo que respondió](respuestas-de-timu.md#la-respuesta-67-recibida-el-2026-12-10)):
      Girardota y Barbosa son «generalmente» por reembolso, pero pueden ir a consulta a la clínica
      de TIMU; en **Bogotá hay una clínica aliada**, y a quien le queda lejos se le deja también el
      reembolso. Revierte lo provisional del 2026-12-08 (Bogotá sin consulta en la clínica): hoy no
      se le propone nada (6.5-10 baja a Parcial), y la remisión, lo único que lleva a una aliada,
      gasta el beneficio de la aliada, no el de la consulta (6.22-08). El aviso de sin domicilio
      (`catalogos.atencion_en_casa` y `_segun_el_municipio`) solo nombra el reembolso. **Decidido con
      el usuario el 2026-12-10**: los diez municipios del Valle de Aburrá van a la clínica de
      Laureles (oficial); **unidad 72**, después de la 5: la consulta de Bogotá la pide la familia a
      Atención, que la autoriza con una remisión que gasta el cupo y la cobertura de la consulta en la
      clínica del plan (provisional hasta la pregunta 68), el portal y el panel se lo proponen a la
      familia de Bogotá en vez de negárselo, y el aviso de sin domicilio dice también que pueden
      agendar la consulta en la clínica. El reembolso, en Bogotá y en el Valle de Aburrá, sigue
      siendo AD-01.
    - **Respuesta de TIMU del 2026-12-10** (68, [lo que respondió](respuestas-de-timu.md#la-respuesta-68-recibida-el-2026-12-10)):
      la consulta de Bogotá se pide a TIMU, que la gestiona en la aliada (lo provisional, ahora oficial),
      y **sea con TIMU, con una aliada o por reembolso, aplica como consulta médica del plan**. Hoy la
      consulta a domicilio y la de la clínica son dos beneficios con cupos separados (el de la clínica,
      de prueba), y la familia los lee por separado. **Decidido con el usuario el 2026-12-10**: un solo
      cupo de consultas médicas por plan, que gasta cada consulta por cualquier canal (lectura nuestra,
      que se le dijo a TIMU ese día); cada tipo de servicio dice qué beneficio gasta, un dato del catálogo que
      edita Administración, con una «Consulta en clínica aliada» que gasta la consulta médica; y una
      migración funde los dos beneficios de consulta de cada plan. La 72 se parte: la **72a** ya (el
      aviso de sin domicilio con la clínica) y la **72b** (todo lo demás) justo antes de la 13, que
      reescribe el conteo del cupo en la misma función. **La 72a, hecha el 2026-12-10**: sin
      domicilio, el aviso a la familia y el motivo del panel ofrecen también la consulta en la clínica
      de TIMU, solo si el municipio va a ella y se sabe dónde está (textos decididos con el usuario ese
      día).
    - **La 72b, decidida con el usuario el 2026-12-20**, en cuatro partes (el cupo único, qué gasta cada
      tipo, la remisión de una consulta y Bogotá). **(a)** Al fundir dos beneficios de consulta queda
      entera la fila que da más consultas al año y, si dan lo mismo, la de casa, sin sumar ni mezclar
      condiciones. Con los planes de hoy queda el valor del plegable. **(b)** Lo consumido en el periodo
      en curso cuenta todo, sin tocar los servicios, y lo agendado se conserva. **(c)** Se aplica a todos
      a la vez, aunque quien ya usó las de casa pierda la de la clínica, porque ese cupo era de prueba y
      no hay datos reales. Los contratos ya generados conservan su PDF con las dos filas, así que tiene
      que estar en producción antes del primer contrato real. **(d)** El beneficio vive en un catálogo
      propio (`tipos_beneficio`) y no cuelga de un tipo de servicio, para poder separar lo de una
      aliada si TIMU lo pide (6.22-08). **(e)** Lo edita el Administrador de la plataforma, el único que
      escribe el catálogo, y aquí solo elige qué gasta cada tipo (crearlos es la 25). **(f)** En la
      consulta en una aliada mandan el porcentaje y el tope del plan, y lo demás de una aliada sigue en
      la 15. **(g)** La consulta con especialista no es consulta médica, y el control post atención
      conserva su cupo. **(h)** La familia de Bogotá la pide en el portal, como la solicitud de la 8c, y
      la remisión se emite sobre ella. **(i)** Que una cita de este mes bloquee la del siguiente (6.5-07)
      se queda en la 13, que va justo después, porque sin el cupo de la clínica se nota más.
      **La parte 1, hecha el 2026-12-20** (migración 0101). La página del plan dice dónde se presta en
      el detalle del beneficio, editable («A domicilio o en nuestra clínica, según tu municipio.»,
      decidido con el usuario ese día). En la parte 3 se añade la aliada, se mira si lo dice también el
      contrato y se aclara la fila «Atención en clínica aliada», que se puede confundir con ella.
      **La parte 2, hecha el 2026-12-20** (migración 0102, decidida con el usuario ese día): la fila de
      cada tipo en Configuración dice lo que gasta, y «Cambiar» abre una ventana que avisa antes de
      guardar que el cupo se recuenta desde ya, qué planes dejan de cubrir el tipo y qué beneficio se
      queda sin ningún tipo que lo gaste. El tipo de servicio pasa a la auditoría.
      **La parte 3, hecha el 2026-12-20** (migración 0103, textos decididos con el usuario ese día): al
      emitir una remisión se dice qué se remite, sin nada marcado y obligatorio también en la API. La
      consulta gasta la consulta médica con el porcentaje y el tope del plan, y lo demás de una aliada
      sigue con el convenio hasta la 15 (el copago del plan tampoco llega a la remisión). El detalle de
      la consulta suma la clínica aliada, y la fila «Atención en clínica aliada» dice que la consulta
      médica no va ahí. Un plan que no da la consulta no la remite, tampoco si no tiene ningún beneficio. El contrato no muestra esos detalles, y se decide con la 13.
      **La parte 4, decidida con el usuario el 2026-12-21**, en dos (4a, el panel, y 4b, el portal). Se
      ofrece a quien no va a la clínica de TIMU y tiene en su ciudad una clínica aliada activa con convenio
      vigente (la base responde solo sí o no, `hay_clinica_aliada`, migración 0104). La familia la pide en
      «Agendar una cita», con el texto aprobado en lugar del calendario y «Pedir la consulta», y sin cupo se
      le ofrece «Pedir que TIMU lo revise». Emitida, su cita sale como «Aprobada» hasta que vence, con la
      clínica, su dirección y el código. Quien emite puede escribir indicaciones, por si TIMU ya le
      consiguió día y hora. La solicitud la cancela ella, y lo ya remitido no, porque hay que anular el
      código. Al emitirse no sale ningún WhatsApp, porque no hay plantilla.
      **La 4a, hecha el 2026-12-21**. La remisión se emite sobre la solicitud, que conserva lo que pidió la
      familia, y cierra su tarea. Lo remitido no se programa, ni se inicia, ni se cancela desde Servicios
      (cancelarlo dejaba viva la remisión y la clínica no podía reportarla), y la solicitud se cancela al
      irse la familia o el peludo.
      **La 4b, hecha el 2026-12-21**, y con ella la 72b y 6.5-10 (Cumple). La familia lee sus remisiones y
      solo la clínica a la que va (migración 0105). El código se le enseña mientras la clínica lo recibe.
      Con el plan sin cobertura su cita dice «En pausa», y vencida, «Vencida». La fecha de emisión, que es
      la que guarda el servicio, ya no se dice como la de la cita. La línea pone lo remitido
      en su último día o en el que se atendió, y «Atrasados» y el Inicio del equipo no lo cuentan.
      Queda un resto en la línea que ve Comercial, que no lee remisiones ([lo que falta en el
      código](../pendiente-en-el-codigo.md)).
    - **La 13, decidida con el usuario el 2026-12-25**, en cuatro partes (la función con el cupo en su
      fecha, el portal y el panel con la fecha, la carencia con el plan sin beneficios, y el contrato).
      **(a)** El año de un cupo anual es un solo valor de configuración (`CUPO_ANUAL_EMPIEZA`) y no un dato
      de cada plan, que era lo decidido el 2026-11-30. 6.5-07 habla de un solo periodo, y en cada plan
      serían tres sitios que pueden no coincidir. **(b)** La carencia no vuelve a empezar al cambiar de
      plan, porque la respuesta 66 cuenta el tiempo de afiliación. **(c)** No se cargan valores de
      carencia, y se quita «Sin periodo de carencia.», que contradice la web de TIMU. Se le preguntó ese
      día. **(d)** A un mes o un año sin cupo, la familia no reprograma desde el portal y el equipo sí,
      sabiéndolo. Si TIMU pasa la visita del 31 al 1, la familia no pierde su consulta. Sin cobertura o
      en carencia no la mueve ninguno. **(e)** Un plan sin beneficios nace inactivo, no se activa vacío y
      no pierde el último estando activo. **(f)** En «Qué gasta», los planes inactivos se nombran con «ya
      no se vende». **(g)** Colita Feliz se corrige según el plegable, en su propio commit.
      **La parte 1, hecha el 2026-12-25.** Al reproducirla aparecieron tres fallos más, que se arreglan
      en ella. Sin decir el peludo, el servicio no gastaba el cupo de nadie. Dos citas a la vez pasaban
      las dos con un solo uso libre. Y reprogramar no miraba nada, tampoco con el plan congelado. Queda
      fuera un cambio de plan programado para el periodo siguiente ([lo que falta en el
      código](../pendiente-en-el-codigo.md)).
      **La parte 2, hecha el 2026-12-25**, con la composición y los textos decididos con el usuario ese
      día. El portal abre el calendario en el primer día con cupo y con horarios, y en un día sin cupo dice
      por qué y deja pedir ese. «Pedir que TIMU lo revise» no es la salida principal, porque el equipo
      tampoco puede programarla en un mes gastado (decidido el 2026-12-14). El panel dice lo que cubre el
      plan bajo el día, al agendar, al programar una solicitud y al reprogramar. Al reproducirla aparecieron
      cuatro fallos, que se arreglan en ella. La parte 1 había quitado el aviso del cupo a la consulta en
      una aliada, que no tiene fecha. La solicitud guardaba los motivos de hoy y no los del día pedido.
      «Toda la familia» se daba por no cubierta con varios peludos. Y una cita que TIMU pasa a otro mes
      gasta el de ese mes, así que la familia puede quedarse sin la suya. El conteo no cambia, el equipo lo
      lee antes de moverla, y a qué mes se cuenta es la pregunta 69. **TIMU respondió el 2026-12-29** que las
      consultas no se acumulan, sin hablar de la visita que mueve ella. El conteo se queda, como lectura
      nuestra que se le dice.
      **La parte 3, hecha el 2026-12-25**, con las decisiones y los textos aprobados por el usuario ese día.
      La carencia cuenta desde `afiliado_desde`, la fecha en que entró cada peludo. La toman del inicio del
      contrato o de su alta, y no del día en que se creó la fila. En carencia no agenda, no mueve y no remite
      nadie. La familia lee que puede pedirlo como particular, lo que TIMU respondió para quien está sin
      cobertura (48), porque el equipo no puede hacer una excepción en la plataforma. Lo que no es suyo se
      trasladó a la 14 (los preventivos y la orientación en carencia) y a la 60 (quien retoma el plan conserva
      su fecha). **No se carga ningún valor de carencia hasta cerrar las dos y tener la respuesta 12.**
      La web, que distingue casa y clínica y cubre el 44 % el primer mes, no es la fuente de la verdad (dicho por
      el usuario ese día), así que el modelo no se cambia por ella. Que la decisión (b) valga también al subir de
      plan se le pregunta a TIMU con la 70, porque la respuesta 66 habla del titular fallecido.
      Al reproducirla aparecieron dos fallos más. Una familia que canceló no podía volver a afiliarse, porque sus
      peludos seguían vigentes en el contrato viejo. Y si un plan nace inactivo, un clon limpio se quedaba sin
      portada, así que `seed.py` crea los tres con sus beneficios. En «Qué gasta» se dice «(no se vende)» y no «ya
      no se vende», porque ahora un plan nuevo también está inactivo.
      **La parte 4, hecha el 2027-01-01**, con la composición y los textos decididos con el usuario ese día. El
      contrato no imprimía el detalle de ningún beneficio, así que prometía más que la página del plan («Cirugía,
      40 %», sin sus $850.000 por episodio). Lleva ahora el detalle debajo de cada fila, cómo se cuentan los cupos,
      dónde se atiende en el municipio de la familia y lo que se cobra al agregar un peludo o cambiar de plan.
      Los ya generados no se tocan, porque son la prueba de lo aceptado. Del servicio particular en carencia y de
      que cambiar de plan no la reinicia no dice nada, porque TIMU no lo ha confirmado (70). «Tu contrato» solo
      sale en el portal si hay PDF, y el registro enseña lo que limita cada beneficio, porque ahí se acepta.
      Quedan el porcentaje de una aliada (15), los beneficios de cada contrato firmado (19) y un documento por
      cada cambio (76). Cómo queda todo, en [cobertura](../cobertura.md).
13. **WhatsApp tiene una sola puerta, la de ventas.** Todo mensaje que entra, salvo la
    respuesta a una encuesta, lo atiende el bot comercial. Una familia afiliada que escribe por su
    mascota recibe el menú de planes y acaba en una tarea comercial (reproducido el 2026-11-27).
    La orientación virtual por WhatsApp la tiene que registrar el médico a mano, y nada lleva lo
    que escribe un cliente a servicio al cliente. Y cuando un asesor le contesta a una familia, su
    respuesta se guarda sin la familia y no sale en su ficha, aunque a TIMU se le dijo que cada
    conversación queda en ella (reproducido el 2026-11-27). Obligaciones: 6.11-02, 6.17-01 y
    6.19-08.
    Se añade 6.17-02, de la tanda 17: la conversación no se asocia al paciente. Y el 2026-12-03, I-12
    (las copias de lo que se escribe desde la app), que dejó de ser Externo cuando TIMU eligió la A.
    **Decidido el 2026-11-30**, con el usuario:
    - **La familia afiliada tiene su propio menú** (mi peludo, un pago, una cita u otra cosa), y cada
      opción va a su cola: los médicos para el peludo, Atención para lo demás, provisional hasta la
      respuesta 19. «Asesor» pasa siempre a una persona, y una urgencia recibe antes el teléfono y
      crea una alerta.
    - **«Mi peludo» crea la orientación** con el mensaje, y los siguientes quedan unidos a ella y al
      peludo hasta que se cierra.
    - **Una bandeja de conversaciones para todos, con colas** (ventas, servicio al cliente, médica),
      que dice la familia y el peludo.
    - **La respuesta del asesor se guarda con la familia** y sale en su ficha (6.19-08, I-04); la
      migración une las anteriores por el teléfono cuando es inequívoco. No espera nada.
    - **Fotos, audios y documentos** se guardan y se ven cuando esté el conector de 360dialog, con
      retención y anonimización.
    - En coexistencia, el bot calla 12 horas en una conversación cuando una persona escribe desde la
      app: provisional, se acuerda con TIMU. **Cambiado con el usuario el 2026-12-03**, al construirlo
      (unidad 63): la conversación pasa a un asesor, como cuando la persona lo pide, y el bot calla
      hasta que alguien la libera en el panel; sigue provisional.
    - **Aviso del 2026-12-01** ([documento 03](respuestas-de-timu.md)): en TIMU contestan Comercial,
      Atención al Afiliado y Administración, y se nombra un «chat comercial»: las colas y cuántos
      números hay son la respuesta 54. Las condiciones de la coexistencia, en
      [integraciones](../integraciones.md).
    - **Respuesta de TIMU del 2026-12-02**: eligió 360dialog, la opción A (el número sigue en la app y
      también en la plataforma). Lo que esperaba al proveedor (fotos, audios y documentos; las copias de
      lo que se escribe desde la app; el historial al conectar) ya no espera la elección: espera a que
      construyamos el conector. Antes de que TIMU contrate, le preguntamos por escrito a 360dialog si
      acepta números de Colombia y qué incluye su plan (P-18).
    - **360dialog respondió el 2026-12-02** (P-18, Cumple): acepta números de Colombia; el plan Regular
      incluye la conexión, la Cloud API, las copias de la app, el historial y las plantillas por API, y
      la verificación de la empresa por su medio. Los mensajes de Meta se pagan de un saldo prepagado
      (Funds), que a cero detiene **todo** lo que sale, también la operación. Y **la firma de los
      webhooks es solo para sus socios**: a un cliente directo, una cabecera secreta (por ejemplo
      `Authorization` básica), sin direcciones de origen fijas. **Decidido con el usuario el
      2026-12-03: se acepta**, con un secreto largo, solo HTTPS, comparación en tiempo constante y
      rotación, y se anota como excepción de la regla de webhooks de los
      [estándares](../estandares-calidad.md). Contradice lo que se le dijo a TIMU (I-08) y lo que se le
      reprochó a otro proveedor el 2026-11-30: se le corrigió el 2026-12-03, antes de cambiar el código
      (problema 16).
      El celular de TIMU cumple las condiciones de la coexistencia (2026-12-02). El conector es la
      unidad 63.
    - **Respuesta de TIMU del 2026-12-04** (54, [lo que respondió](respuestas-de-timu.md#lo-que-respondió-el-2026-12-04)):
      **TIMU tiene dos números**: uno de Atención al Afiliado y otro de Comercial, que también atiende
      las urgencias. En 360dialog la clave es por número y la suscripción por canal: con los dos, dos
      mensualidades de US$ 59 y dos saldos (verificado en su documentación el 2026-12-04), cuando el
      2026-12-03 se le dijo que el plan de US$ 59 alcanzaba. **Decidido con el usuario el 2026-12-04**:
      una 63f, antes de que TIMU conecte, con varios números, cada uno con su clave y su cola
      (provisional hasta la pregunta 61: el de Comercial lleva el bot comercial y las urgencias, y el de
      Atención el menú del afiliado y los avisos); el teléfono de urgencias del portal pasa a un campo
      propio, porque hoy muestra el primero de Datos de TIMU; y a TIMU se le corrige el costo y se le
      pregunta si conecta los dos, desde cuál salen los avisos y si revisó los dos celulares. Las colas
      de la bandeja siguen a los dos números.
    - **Hecho el 2026-12-04**: la 63f-1 (una clave, un webhook y una ventana de 24 horas por número; el
      bot solo en el de Comercial) y la 63f-2 (el saldo y la conexión de cada número); el 2026-12-05, la
      63f-3 (el teléfono de urgencias, con su propio campo en Datos de TIMU, que lee el portal) y la
      63f-4 (el bot en el único número conectado, por la respuesta 61; abajo), la 63e-1 (los
      archivos que llegan, descargados y guardados con su mensaje, con lo decidido abajo) y la 63e-2
      (verlos en línea en la traza, la ficha del interesado y la de la familia; no en el portal).
    - **Respuesta de TIMU del 2026-12-04** (61, [lo que respondió](respuestas-de-timu.md#las-respuestas-59-a-65-recibidas-el-2026-12-04)):
      **empieza con un solo número, el de Atención al Afiliado, que lleva también las ventas**, y la
      plataforma queda lista para el segundo. Cambia lo hecho: con solo ese número, el bot de la 63f-1
      no contesta nunca. **Decidido con el usuario el 2026-12-05** (unidad 63f-4, antes de la 63e;
      provisional): con un solo número conectado, ese número lleva el bot, que contesta a quien no es de
      una familia; lo de una familia lo atiende el equipo desde la app hasta el menú del afiliado (unidad
      36), y ese menú es el que invita a la congelada a ponerse al día (60). El bot responde por el número
      por el que llegó el mensaje, y la copia de la app lo calla en ese número. Las urgencias siguen en
      el de Comercial (la 54); de qué celular son las revisiones lo pide el documento de los pasos. **Y los
      archivos (63e)**: imagen, audio, video y PDF de hasta 16 MB, comprobados por sus bytes; los ve el
      equipo que ve la conversación, no el portal; siguen a su mensaje y se borran al anonimizar la
      familia, y los de un interesado que no se afilia, 6 meses después del último mensaje de su
      conversación.
    - **TIMU confirmó el 2026-12-05** («efectivamente es así») lo que se le dijo del número único: el
      asistente de ventas para quien no es afiliado y las familias atendidas desde la app. Y acepta contratar
      360dialog unos días antes de salir a producción, no antes: los archivos se prueban entonces.
14. **Solo queda registrado lo que se aprueba.** La solicitud no existe por sí misma: lo que pasa
    la validación nace ya aprobado, y lo que no la pasa no deja nada. Pasa al agendar un servicio
    (6.5-03, también en el problema 2) y con las clínicas aliadas, donde además la solicitud va al
    revés que en el documento: no la pide la clínica, la emite TIMU, y la clínica solo valida un
    código que ya existe. Una clínica con un paciente de TIMU que necesita hospitalización no tiene
    cómo pedirla en la plataforma, y si TIMU la rechaza no queda constancia de que se pidió ni de
    por qué se negó (reproducido el 2026-11-29). Obligaciones: 6.5-03, 6.10-01,
    6.22-01, 6.22-02 y 6.22-11.
    **Decidido el 2026-11-30**, con el usuario:
    - **La solicitud es el servicio en `solicitado`**, que se queda ahí: sin fecha obligatoria, con su
      canal y quién la pidió. Si no es elegible guarda los motivos, y el equipo la resuelve o la
      rechaza con el suyo. El cupo cuenta desde `agendado`. Así «Pendiente» (6.10-01) es un estado
      real. Una entidad aparte duplicaría la máquina de estados.
    - **En el portal**, a quien no es elegible se le explica por qué y se le ofrece «Pedir que TIMU lo
      revise», que crea la solicitud; un rechazo no la crea solo.
    - **Clínicas aliadas**: la remisión gana `solicitada` y `negada` antes de `emitida`, con quién la
      pidió, una copia de lo validado ese día y el motivo si se niega; el cupo, desde `emitida`.
      Quien aprueba ve antes plan, estado, pago, disponible y descuento. La clínica no lee el motivo
      de cartera: solo que TIMU no la cubre.
    - **Quién la registra** (6.22-01): el equipo, ya. Que además la pida la clínica desde su espacio
      se construye salvo que TIMU responda (14) que basta con el equipo; identifica al paciente con el
      documento del titular y el nombre del peludo, y recibe solo «recibida, en revisión», con límite
      de intentos y auditoría.
    - **Al abrir la unidad 8** (decidido con el usuario el 2026-12-14), en tres partes, la API (8a),
      el panel (8b) y el portal (8c). La que TIMU no cubre se rechaza a `no_autorizado`, con su
      motivo (la arista nueva desde `solicitado`), y la que retira la familia se cancela. El canal usa
      los medios de la autorización. Una solicitud que sigue sin ser elegible no se programa (saltarse
      el cupo sería una política de TIMU). La preferencia de horario va en las observaciones. Lo que
      espera autorización, al autorizarse, mira el cupo del plan, y si ya no queda se queda autorizado
      con una tarea a Atención. **Hecha la 8a** (2026-12-14), con la migración 0087 y la regla
      `servicio_solicitado`, que deja la tarea a Atención. 6.10-01 pasa a Equivalente. **Hecha la 8b**
      (2026-12-15), con todo lo recomendado (decidido con el usuario ese día). Se registra en «Agendar
      servicio» con «Con fecha» o «Sin fecha todavía», y el aviso de lo que el plan no cubre ofrece
      registrarla como solicitud. Se ven en un grupo arriba de la agenda. La ficha dice cómo y cuándo
      se pidió y por qué no estaba cubierta, y la programa en una franja o la rechaza. No se muestra
      quién la registró (queda en la base), y el estado sigue diciendo «Solicitado» hasta la unidad 9,
      donde se resuelve el choque de «Pendiente» con la pestaña de los pendientes de una atención.
      6.5-03 pasa a Cumple.
    - **Al cerrar la 8b** (decidido con el usuario el 2026-12-15), la 8c (el portal) va con todo lo
      recomendado, con los motivos para la familia escritos en la API por cada causa y siempre al día,
      se añaden la 8b-2 (la pista del motivo y el aviso a la familia al cancelar) y la 8d (que la
      familia cancele su solicitud desde el portal y el barrido de promesas). El orden es 8b-2, 8c y
      8d, el detalle, en [lo que falta en el código](../pendiente-en-el-codigo.md).
    - **Hecha la 8c** (2026-12-15, decidida con el usuario ese día). A quien no es elegible, el portal
      le explica por qué con sus palabras, una por causa, y le ofrece «Pedir que TIMU lo revise». Las
      reglas de Administración que impiden agendar piden «Lo que ve la familia». La confirmación ya no
      promete que le escribirán, y «No autorizada» no dice quién no la autorizó.
    - **Hecha la 8d-1** (2026-12-15). La familia cancela su solicitud desde el portal, y la tarea de
      Atención se cierra sola (la familia actualiza las tareas de su familia, migración 0088).
15. **Producción no existe, y lo que se prometió de ella no corre en ningún entorno.** El
    respaldo diario de la base existe y el CI lo restaura en cada empuje, pero staging no lo tiene, y
    los archivos no se respaldan (visto el 2026-11-30). El
    repositorio y staging están en cuentas del proveedor, aunque la propuesta dijo que quedaban
    bajo control de TIMU desde el primer día; el repositorio, además, es público (comprobado el
    2026-11-30, 11-12). Y no hay un objetivo de disponibilidad, ni alta disponibilidad desplegada,
    ni alertas. Se arregla montando producción en cuentas de TIMU, con
    su respaldo, su restauración probada y sus alertas, antes de que entren datos reales.
    Obligaciones: 3-14, 4-03, 11-04, 11-05, 11-12 y 11-15.
    **Decidido el 2026-11-30**, con el usuario:
    - **El repositorio se hace privado** (lo cambia el dueño de la cuenta) y se traspasa a una
      organización de TIMU cuando exista, con la lista de lo que arrastra (secretos del CI, Railway y
      la app de GitHub). Mientras siga público se sigue empujando: lo decidió el usuario con la
      objeción dicha (esta auditoría describe lo que aún no está arreglado).
    - **Respaldo de la base y de los archivos en staging ya**, con alerta si falla y la restauración
      de los dos en el CI.
    - **Alertas de caída** sobre `/health` y Sentry en staging ya; el objetivo de disponibilidad y la
      alta disponibilidad esperan la respuesta 45.
    - **Producción se prepara sin desplegar**: lista de seguridad (cabeceras, `X-Forwarded-For`
      acotado, secretos, rol de base), plan de reversa y rotación de claves. Nada de una nube concreta
      hasta la respuesta 42.
    - La salida a producción sigue en la Sección D de lo que falta en el código.
    - **Respuestas de TIMU del 2026-12-04** (42 a 45, [lo que respondió](respuestas-de-timu.md#lo-que-respondió-el-2026-12-04)):
      producción va en **Google Cloud**, en una cuenta de TIMU con su correo corporativo y bajo su
      organización; la cuenta de GitHub la abre TIMU con ese correo y el código se entrega y se
      mantiene en el repositorio de la empresa; si los datos pueden ir a Estados Unidos lo dirá su
      asesor jurídico (44, pendiente: decide la región); y la plataforma tiene que funcionar **24/7**,
      con una interrupción de **2 a 3 horas como máximo** y la pérdida de **un día de datos como
      máximo**. **Decidido con el usuario el 2026-12-04**: las unidades 55 a 57 se preparan para Google
      Cloud y con ese objetivo (el respaldo diario alcanza si incluye los archivos); y a TIMU se le dice
      que recuperar en 2 a 3 horas a cualquier hora exige que alguien responda a esa hora, qué se
      recupera solo y en cuánto, y se le pregunta el horario de respuesta humana (pregunta 64). El repositorio
      sigue público.
    - **Decidido con el usuario el 2026-12-06**: el respaldo ya no va «en staging ya». La unidad 55 espera
      al acceso a Google Cloud, porque allí lo nativo (Cloud SQL y Cloud Storage) hace lo que en Railway
      exigía un job propio, y el proyecto de Railway desaparece. Mientras, staging solo tiene datos de
      demostración y la copia diaria de Railway del Postgres; ningún dato real entra en staging ni en
      producción antes de la 55, y la 55 va antes de salir a producción.
    - **Mensajes de TIMU del 2026-12-14**. El proyecto de Google Cloud existe, con su facturación, y la
      cuenta de GitHub está por confirmar o crear. El rol Editor se le pidió otra vez. **Decidido con
      el usuario ese día**, solo Editor por ahora, que no alcanza para montar producción (dar permisos
      a las cuentas de servicio es gestionar roles, comprobado en la documentación de Google). El
      acceso de producción se le pide con la unidad 57, con el plan en la mano.
    - **Mensajes de TIMU del 2026-12-16**. Basta Escritor (`roles/writer`) en lugar de Editor, porque
      es el rol básico nuevo con el mismo alcance. **Decidido con el usuario ese día, y cambia lo del
      2026-12-14**, se pide también, de una vez, el Administrador de IAM de proyecto
      (`roles/resourcemanager.projectIamAdmin`), porque el Editor tardó cuatro peticiones en llegar y sin
      producción no hay cambio de dominio. Con los dos se administra en la práctica todo el proyecto
      (salvo la cuenta de facturación), y se le dijo así a TIMU. Al terminar de montarlo se le avisa para
      quitar el de IAM. GitHub va en una organización, creada desde la cuenta
      de `administracion@timu.com.co` (respuesta 43). Al pasar a privado, el CI gasta los minutos del
      plan, unos 1.700 al mes de los 2.000 que trae el gratuito (medido ese día), y eso entra en la lista
      de lo que arrastra el traspaso.
    - **Mensajes de TIMU del 2026-12-19**. Aceptan los dos roles de Google Cloud, con el de IAM hasta
      terminar de montar producción, y la organización de GitHub creada desde la cuenta institucional.
      No cambia lo decidido. Faltan las dos cosas hechas.
    - **Mensajes de TIMU del 2026-12-23**. La política de su organización no deja dar roles a un correo de
      fuera de `timu.com.co`. **Decidido con el usuario ese día**, se pide una cuenta para nosotros en ese
      dominio, con los mismos dos roles, y la política no se toca. En producción, un servicio público de
      Cloud Run se abre quitando su comprobación de acceso, porque la política tampoco admite dar permiso
      a todo el mundo.
    - **Mensaje de TIMU recibido el 2026-12-24**. Acepta la cuenta con Cloud Identity gratuito, así que la
      política se queda. Faltan la cuenta con sus dos roles, la organización de GitHub y la respuesta 44,
      que decide la región.
    - **Anonimizar una familia quita también el nombre de sus mascotas de los textos libres** (4-02,
      decidido con el usuario el 2026-12-19). Hoy solo quita los datos de las personas, y la pantalla de
      supresión promete lo contrario (IP-74 del [inventario de promesas](../inventario-de-promesas.md)).
      Va en la **unidad 73**, antes del primer dato real.
16. **Lo que se le dice a TIMU no se comprueba contra el código.** La propuesta, el documento de
    integraciones y algunos textos de la propia plataforma prometen lo que no hace. La tabla B da
    por cumplidos los 23 requisitos de la Sección 6, y ninguno cumple entero; cuatro de sus
    observaciones no son verdad. El repositorio no está bajo control de TIMU, cada conversación
    no queda en la ficha, y el cobro con la tarjeta guardada, la baja de los avisos y el respaldo
    por correo no son como se dijeron. El panel dice que la familia recibe el código de su
    remisión por WhatsApp, el portal que le confirman la cita y la clínica aliada que el equipo
    lee su resumen, y nada de eso pasa. Y a lo que las Secciones 8 a 11 y 13 pedían indicar se
    respondió poco. Se arregla con un documento para TIMU que diga lo que hay, comprobado contra
    esta auditoría, y corrigiendo los textos de la interfaz. Obligaciones: 3-08, 3-10, 6.5-13,
    6.19-08, 6.22-11, 9-05, B-05, B-09, B-13, B-23, C-09, I-02, I-04, I-07 e I-16.
    **Decidido el 2026-11-30**, con el usuario:
    - **Los textos falsos de la interfaz se corrigen ya**, después de la guarda: «Programada» sin
      prometer un WhatsApp, el código que da el equipo y la clínica sin «lo lee el equipo» hasta que
      sea verdad. Hecho ese día, con un quinto que la auditoría no vio (reprogramar, `FichaServicio.tsx`).
      Los que dependen de una plantilla aún sin aprobar no se tocan: son verdad cuando Meta la apruebe.
    - **«Estado de la plataforma»**, un documento para TIMU que se genera de la auditoría: qué hay, qué
      falta, cuándo y lo que se dijo y no es así, con las respuestas de las Secciones 8 a 11 y 13. Se
      entrega con sus respuestas y antes de la validación de staging.
    - **I-07**: «BAJA» corta las campañas y no los avisos de la operación, y se dice así. **I-02**: el
      enlace sale siempre también por correo, y se dice así. **I-16**: el aviso de mora llevará el
      enlace de pago, condicionado a Wompi.
    - **La guarda**: el documento cita los ID y el CI falla si una fila no existe o se da por hecha sin
      ser Cumple ni Equivalente; va con la del punto 5 del método.
    - B-05, B-09, B-13, B-23, I-04, 9-05 y C-09 se arreglan construyendo lo prometido (problemas 10, 3,
      3, 1, 13, 4 y 15).
    - **Decidido con el usuario el 2026-12-15**, un barrido de las promesas de todos los textos
      (unidad 8d), después de que el 2026-12-15 aparecieran dos falsas (el modal de cancelar decía que
      la familia recibe un aviso, y nada se lo manda, se quitó en la 8b, y el aviso se construye en la
      8b-2).
    - **El inventario, hecho el 2026-12-15 (8d-2)**, en [inventario de promesas](../inventario-de-promesas.md).
      De 219 promesas, 38 son falsas, unas por un fallo del código y otras por el texto, y 53 dependen de
      una plantilla, del número, del correo o de una persona, y 36 de ellas no lo dicen. Corrige lo que se
      dijo en la 8b-2 de «responde a este mensaje», que depende de que alguien mire.
    - **La guarda de las promesas** (decidido con el usuario el 2026-12-15). Las promesas entran en un
      registro (`backend/tests/promesas.py`) que vigila `backend/tests/test_promesas.py`. Una frase de
      promesa nueva sin registrar, un texto registrado que cambia, una verdadera sin su prueba o una
      pendiente sin su unidad hacen fallar el CI. Lo que depende de algo se pregunta a la API. El reparto
      de las 86 pendientes, en la 8d-3 (la tanda 1 y lo falso que leen las familias, justo antes de la 9)
      y en las unidades que tocan cada pantalla.
    - **La 8d-3, partida en cuatro y con su parte 1 hecha** (2026-12-16, decidido con el usuario ese
      día, con los textos de cada fila). Producción exige el correo, lo que no sale por falta del
      número o del correo queda «Sin enviar» y no «Enviado», un reporte sin correo queda fallido, el
      Inicio del administrador dice qué canal falta y la traza dice el sentido sin decir si salió. Al
      comprobar otra vez el inventario, IB-30 pasó a falsa (Meta da a la autenticación un texto fijo
      con un solo parámetro), IF-33 a medias (Wompi sí envía el comprobante) e IB-40 tiene cinco marcas.
    - **Hecha la parte 2 de la 8d-3** (2026-12-16). Las pantallas sin sesión preguntan qué canal sale
      a una ruta pública que solo dice sí o no, la recuperación deja elegir el canal (decidido con el
      usuario ese día), el código de ingreso usa el formato de autenticación de Meta, y el nuevo
      usuario, los reportes y el registro en línea dicen solo lo que sale.
    - **Hecha la parte 3 de la 8d-3** (2026-12-17), los textos falsos del portal, el registro en línea, la
      portada, el bot y el modelo del contrato, con los textos que decidió el usuario. De paso, cancelar
      una solicitud que TIMU acaba de agendar ya no cancela la cita (la API recibe el estado que vio la
      familia), «Arma tu plan» distingue el error y la tarifa que falta, lo autorizado sin fecha sale «Por
      confirmar» y su tarea se cierra al cancelarlo, y el saludo de un árbol del bot ya publicado se pone
      al día (migración 0092). Y una regla nueva del usuario, que a la familia no se le nombre un perfil
      del equipo, con su guarda.
    - **Hecha la parte 4 de la 8d-3** (2026-12-18), y con ella la 8d-3. Las marcas de avisado se
      siguen poniendo al encolar, y ahora un mensaje que no sale lo anuncia (`mensaje.no_salio`).
      El preventivo, la encuesta y el aviso de mora quitan su marca y se vuelven a intentar hasta tres
      veces, la encuesta al día siguiente y al tercer fallo «no enviada». Las dos de la parada solo se
      quitan (decidido con el usuario ese día, migraciones 0093 a 0096).
    - **Hecha la 8b-2** (2026-12-15, decidida con el usuario ese día). Al cancelar un servicio con fecha
      desde el panel, el equipo puede avisar a la familia con la plantilla `servicio_cancelado`, y el
      modal solo lo ofrece si la API dice que sale (plantilla aprobada y número conectado). Si no, la
      casilla sale gris con el porqué. Los cinco motivos de la ficha dicen su mínimo, y la API exige lo
      mismo. Al cerrarla se anotó en la 8d que la traza de mensajes de staging dice «Enviado» de lo que
      no salió, y en la 8c que nada recuerda escribirle a la familia cuya solicitud se rechaza.


## Tanda 17

Las Parcial y Falta que no están en ningún problema (sin las opcionales,
las Secciones 2 y 5, que resumen, ni las filas B, que toman el veredicto de su requisito):
4-06, 4-07, 4-10, 6.1-13, 6.1-14, 6.1-26, 6.2-02, 6.2-07, 6.5-09, 6.6-07, 6.7-03, 6.7-10, 6.8-05,
6.9-02, 6.10-11, 6.11-14, 6.11-15, 6.12-01, 6.13-07, 6.16-08, 6.16-13, 6.16-14, 6.16-15, 6.18-04,
6.18-11, 6.19-03, 6.20-08, 6.20-10, 6.20-12, 6.20-13, 6.20-15, 6.21-01, 6.22-07, 6.23-05, 8-02,
8-03, 8-05, 8-06, 8-07, 8-14, 8-19, 8-20, 8-21, 9-01, 9-11, 10-02, 10-04, 10-06, 11-01, 11-02,
11-03, 11-06, 11-08, 11-09, 11-13, 11-14, 11-16, 11-17, 13-01, 13-02, 13-04, 13-07, 13-09, C-06,
C-08, D-01, D-04, D-05, E-01, E-02, E-03, I-05, I-15, I-20, I-21, I-22, I-24, I-26, I-29, M-01,
M-02, M-03, P-01, P-02, P-03, P-04, P-07, P-11, P-13, P-15, P-18 y R-01.

**Decidido el 2026-11-30**, con el usuario:
- **Ya resueltas por otra decisión**: 6.9-02 y 6.13-07 (problema 3), 6.10-11 (2), 6.23-05 (1 y la
  respuesta 10), 6.22-07 (12 y la 16), 6.6-07 (12: programar desde el pendiente y dejarlos unidos),
  6.19-03 y 9-01 (13), I-15 y D-01 (4), C-08, I-29, 11-09 y 11-17 (15), R-01 (todos), 4-07 (13-01 a
  13-04), D-05 (la validación de TIMU) y M-03 (E-01 a E-03).
- **Cartera** (6.2-02 y 6.2-07): reglas «días antes» que se disparan, con 3 días provisionales
  (respuesta 2), y vista «Por vencer».
- **Dashboard** (8-02, 8-03, 8-05, 8-06, 8-07, 8-14, 8-19 y 8-20): los ocho, a la vista de Gerencia y
  con filtro por plan; 8-04 y 8-08 esperan la 33 y la 34.
- **Segmentos y campañas** (6.16-08, 6.16-13 a 6.16-15 y 6.18-04): por servicio, seguimiento con
  tareas, exportación e interesados. 6.18-11 (correo) espera la 39.
- **Encuestas** (6.20-08, 6.20-10, 6.20-12, 6.20-13, 6.20-15, 6.21-01 e I-05): el profesional de la
  clínica, tres preguntas editables (37), comentario clasificado, exportación y seguimiento por tipo.
- **Ficha** (6.1-13, 6.1-14 y 6.1-26): orientaciones en el historial, documentos en la mascota y su
  prueba.
- **Rutas** (6.7-10, I-20 a I-22, I-26 y P-01 a P-03): lo prometido primero, Routes API, topes en
  Administración, cuotas y mapa; las claves, con el acceso de Google. 6.5-09 y 6.7-03 esperan la 27.
- **Bot y productos** (6.11-14, 6.11-15 y 6.8-05): esperan la 20 y la 22.
- **Exportar** (11-13 y 11-14): Excel o CSV de los listados principales, por perfil y auditado. 4-06 y
  9-11 y el calendario de M-01 esperan la 46.
- **Guion del bot y casos de la IA sin JSON** (13-04): por formulario.
- **Esperan a otro**: I-24 y P-04 (Gemini), D-04, M-02, 10-02, 10-04 y 10-06 (la 41), 6.12-01 (sandbox
  de Wompi).
- **Van en «Estado de la plataforma»** (problema 16): 4-10, 8-21, 11-01 a 11-03, 11-06, 11-08, 11-16,
  13-07 y 13-09.
- **Capacitación** (E-01 a E-03, 13-01 y 13-02): con los arreglos hechos y el visto bueno de TIMU.
- **C-06 pasa a Decidido**: Wompi, elegida el 2026-11-16; la promesa decía «Wompi o PayU».
- **Lo prometido el 2026-12-01** (P-07, P-09, P-11, P-13 y P-15): el [alcance
  adicional](../alcance-adicional.md), la unidad 59 (perfiles; P-09 cumple desde el 2026-12-09), la 62 (bienvenida), y con Maps y Gemini,
  las 53 y 54 y el conector. P-08, P-10, P-12, P-16 y P-17, en sus problemas.
- **P-18** (añadida el 2026-12-02, cuando TIMU eligió 360dialog y dejó de ser Externo): la pregunta por
  escrito a 360dialog, antes de que TIMU contrate.
- **12-07 y 12-09** (añadidas el 2026-12-03, Parcial por las respuestas 50 y 51): la unidad 59.
  12-07 cumple desde el 2026-12-08 (el auxiliar veterinario), y 12-09 desde el 2026-12-09 (una persona
  con varios perfiles).
- **Respuestas de TIMU del 2026-12-04** ([lo que respondió](respuestas-de-timu.md#lo-que-respondió-el-2026-12-04)):
  la 46 decide el calendario (A y C: unidad 67, también para M-01), las hojas de cálculo (A: 11-13,
  11-14 y la migración), los formularios (A), las redes (A y C: el origen en la unidad 45 y los
  formularios de anuncios en la 68) y las demás herramientas (C y A, y B solo si hace falta: la
  conexión estándar es la 69); la portada y el dominio siguen por definir. La 41 y la 56 dicen de dónde
  sale cada dato que se migra (10-02, 10-04 y 10-06 ya no esperan la 41: esperan las exportaciones de
  TIMU). Y la 52 añade a 6.12-01 la aprobación de Comercial antes de activar (unidad 66, **hecha el
  2026-12-05**: el registro queda por aprobar con la ficha y el portal creados, Comercial lo aprueba o
  lo rechaza con motivo desde la ficha, la cobertura cuenta desde la aprobación, y el rechazo da de baja
  la ficha, avisa a la familia si su plantilla está aprobada y pide a cartera devolver el pago).
- **Respuesta 65 de TIMU del 2026-12-04**: un sector es un grupo de barrios o varias comunas, y en sí
  los dividen en sur, norte, oriente y occidente. 6.7-03 deja de esperar. **Decidido con el usuario el
  2026-12-05**: unidad 71, con la 53 y la 54; un catálogo de sectores por ciudad que edita
  Administración (al empezar, esos cuatro), el sector en la dirección de la familia, y la ruta que se
  planea y se filtra por sector (**TIMU lo confirmó el 2026-12-05**). 6.23-05 (Retirado y Fallecido) suma
  el titular que fallece (62 y 66): unidad 60, con lo decidido en el problema 1.
- **Mensajes de TIMU del 2026-12-14** ([lo que
  respondió](respuestas-de-timu.md#la-58-de-vuelta-el-dominio-y-la-portada-recibidos-el-2026-12-14)). La
  portada pasa a la **opción A** (el dominio cambia cuando la portada esté lista y revisada), y el
  dominio se administra en Hostinger, con una cuenta que TIMU maneja. **Decidido con el usuario ese
  día**, la composición de staging no es la definitiva (el diseño lo entrega una diseñadora y TIMU
  puede pedir cambios de textos, fotos, composición o secciones), la política de datos la sube
  Administración a la plataforma (opción A, fila en lo que falta en el código), y el alojamiento de la
  web anterior se cancela cuando nosotros avisemos. 9-07 sigue en Cumple e I-30 como Externo.
