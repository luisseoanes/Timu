# Auditoría de cumplimiento del documento de requerimientos

Empezada el 2026-11-24, decidida con el usuario, y cerrada el 2026-11-29. Contrasta **cada obligación** del [documento de
requerimientos](../documento-requerimientos-funcionales.md) con lo que hace la plataforma, para
partir de una versión que cumple antes de cerrar la deuda y las integraciones, y antes de que el
equipo de TIMU revise staging.

## La base: el documento, comprobado contra el PDF

El 2026-11-24 se comparó palabra a palabra el `.md` con el PDF original
(`~/Descargas/documento-requerimientos-funcionales.pdf`, 24 páginas, extraído con `pdftotext`):
las 3133 palabras coinciden en el mismo orden. La única diferencia son cuatro viñetas «○» de la
sublista de periodicidades de 6.2, que en el `.md` son viñetas de markdown. **El `.md` es una copia
fiel y se audita sobre él.**

## Método

1. **Primero se audita todo, después se arregla.** Durante la auditoría no se cambia código: se
   anota. Los arreglos se diseñan cuando el mapa está completo, en orden de dependencia, para no
   arreglar un requisito sin saber qué piden los otros de lo mismo.
2. **La unidad es la obligación atómica**: cada cosa que el documento pide, con un ID
   (`6.10-05`) y su texto. Un requisito tiene varias.
3. **Ningún «Cumple» sin evidencia**: el `fichero:línea` que lo hace y la prueba que lo afirma, o
   una comprobación con fecha, contra el stack o contra `db-test` con una prueba temporal (como en
   el punto 6). Sin prueba, como mucho «Parcial».
4. **Los agentes solo buscan evidencia** (en lectura); ningún veredicto suyo entra sin que se
   verifique en el código, y «Contradice» y «Parcial» se revisan con el usuario.
5. **Al arreglar, cada obligación queda atada a la prueba que lleva su ID**, y una guarda hará
   fallar el CI si una fila «Cumple» no apunta a una prueba que existe: así un arreglo posterior
   no afloja uno anterior sin que se vea.
   **Cómo se construye** (decidido con el usuario el 2026-11-30): la prueba lleva su ID
   (`@pytest.mark.obligacion("…")` en el backend y `obligacion('…')` en el panel), y
   `backend/tests/test_auditoria.py` exige que toda fila que **pase** a Cumple tenga la suya; las de
   hoy sin atar (83 de 248 no citan ninguna prueba por su nombre) van en una lista que solo encoge.
   Las de tipo Propuesta valen con un documento que exista. Vigila además el recuento, que cada
   Parcial, Falta o Contradice esté en un problema o en la tanda 17 y que los ID citados existan. Las
   líneas de las filas se leen al commit `c4247a1`; las nuevas citan el símbolo.
6. **Lo que se sospecha grave se reproduce**, no se da por bueno leyendo el código. La prueba
   temporal se escribe en el scratchpad, se copia a `backend/tests/` solo para correrla
   (`pytest tests/<fichero> -s --no-cov`; sin `db-test` arriba no corre) y se borra en el mismo
   comando: no queda en el repositorio. La fila dice que se reprodujo, contra qué y con qué fecha.
   En la fase de arreglos, esa reproducción es la prueba que falla sin el arreglo.
7. **Cómo se trabaja con el usuario** (decidido el 2026-11-24): se audita sin pararse a preguntar,
   salvo que un requisito admita dos lecturas y el veredicto dependa de cuál es la buena. Si la
   respuesta es de TIMU, la fila queda «Por decidir» y su evidencia da el veredicto de cada lectura
   (6.3 y 6.16-07). Por cada requisito, un commit y un resumen corto (recuento y hallazgos graves).
   Al cerrar cada bloque, la tanda de [preguntas para TIMU](preguntas-para-timu.md). Las decisiones se toman al final,
   agrupadas por problema de diseño (abajo), no requisito a requisito.

### Tipo de cada obligación

| Tipo | Cuándo | Cómo se audita |
| --- | --- | --- |
| **Exige** | «deberá», «debe permitir», lo que el documento pide sin matiz | Tiene que cumplirse. |
| **Ejemplo** | Lo pone como ejemplo de lo que exige («por ejemplo», «como») | Se audita igual, porque es lo que TIMU va a probar, pero se puede cumplir con algo equivalente. |
| **Opcional** | «podrá contemplarse», «información potencial» | No cumplirlo no incumple; se anota qué hay. |
| **Propuesta** | Pide al proveedor que **indique** algo (6.19, Secciones 3 y 4) | Se responde con documentación; se audita que lo indicado sea verdad en el código. |

### Veredictos

| Veredicto | Significa |
| --- | --- |
| **Cumple** | Hace lo que pide, con `fichero:línea` y una prueba que lo afirma. |
| **Equivalente** | Lo cumple con otro nombre u otra forma (el estado `agendado` por «Programado»). Solo vale si el usuario aprobó la equivalencia y está escrita aquí; hasta entonces, **Por decidir**. |
| **Parcial** | Hace una parte, o lo hace sin prueba que lo afirme. |
| **Falta** | No existe. |
| **Contradice** | Está construido de una forma que va contra lo que pide. El más grave: no basta añadir, hay que cambiar. |
| **Decidido** | Se apartó del documento con el visto bueno del usuario (fecha y motivo). |
| **Externo** | Depende de TIMU o de un tercero ([pendientes externos](../pendientes-externos.md)). |
| **Por decidir** | Hace falta una decisión del usuario (o una pregunta a TIMU) para dar el veredicto. |
| **Sin auditar** | Aún no se revisó. |

## Orden de la auditoría

Por dependencia, no por número: lo que todo lo demás usa va primero.

| Bloque | Requisitos | Fichero | Estado |
| --- | --- | --- | --- |
| 1. Estados y ciclo de vida | 6.10, 6.23, 6.1, 6.12 | [bloque-1-estados-y-ciclo-de-vida](bloque-1-estados-y-ciclo-de-vida.md) | Auditado (2026-11-24) |
| 2. Cartera, planes y renovación | 6.2, 6.3, 6.4 | [bloque-2-cartera-planes-y-renovacion](bloque-2-cartera-planes-y-renovacion.md) | Auditado (2026-11-25) |
| 3. Servicios y preventivos | 6.5, 6.6, 6.7, 6.8, 6.9, 6.13 | [bloque-3-servicios-y-preventivos](bloque-3-servicios-y-preventivos.md) | Auditado (2026-11-25) |
| 4. Lo clínico | 6.14, 6.15, 6.17 | [bloque-4-clinico](bloque-4-clinico.md) | Auditado (2026-11-27) |
| 5. Comunicación y seguimiento | 6.11, 6.16, 6.18, 6.19, 6.20, 6.21 | [bloque-5-comunicacion-y-seguimiento](bloque-5-comunicacion-y-seguimiento.md) | Auditado (2026-11-27) |
| 6. Clínicas aliadas | 6.22 | [bloque-6-clinicas-aliadas](bloque-6-clinicas-aliadas.md) | Auditado (2026-11-29) |
| 7. Transversales | 7, 8, 12, 13 | [bloque-7-transversales](bloque-7-transversales.md) | Auditado (2026-11-29) |
| 8. Técnicas y externas | 9, 10, 11, 14, y 2 a 5 | [bloque-8-tecnicas-y-externas](bloque-8-tecnicas-y-externas.md) | Auditado (2026-11-29) |
| Anexo | Lo que se le prometió a TIMU: la [propuesta](../propuesta-timu-puntos-15-19.md) (A a E, tabla B, modelo económico y sección 18), [las integraciones](../integraciones-timu.md) y las promesas fechadas | [anexo-propuesta](anexo-propuesta.md) | Auditado (2026-11-29) |

### Cómo se extraen los bloques 7, 8 y el anexo

Decidido con el usuario el 2026-11-29, como se extrajo la Sección 6:

- **Cada viñeta y cada «deberá» es una obligación**, con un ID `<sección>-NN` (`7-03`, `11-05`),
  su texto y su tipo. Una lista sin «por ejemplo» es Exige, como en 6.1.
- **La extracción va en su propio commit**, con todo «Sin auditar», y el usuario la revisa antes
  de auditar: lo que se queda fuera no se audita nunca.
- **Las Secciones 3 y 4 se extraen del documento**, no de los [estándares de
  calidad](../estandares-calidad.md). Cada obligación se audita contra la regla y la guarda que
  ese documento le da, comprobando que la guarda existe y que falla cuando debe.
- **Las de tipo Propuesta de las Secciones 8 a 11 y 13 se auditan en su bloque** contra lo que
  respondió la propuesta, como 6.19. El anexo recoge lo que se le prometió a TIMU de más: de la
  propuesta, la tabla B con sus observaciones, sus secciones A, C, D y E, lo que su modelo
  económico da por incluido y su sección 18; lo que el documento de integraciones dice que la
  plataforma hace y que haremos; y las promesas fechadas de lo que falta en el código. Sin
  precios, plazos, soporte ni garantía (ampliado con el usuario el 2026-11-29).
- **Fuera de la auditoría**: la Sección 1, que es contexto, y las 16 a 19, que piden la forma de
  la propuesta y dicen cómo se evalúa. **Las Secciones 2 y 5 resumen lo demás**: su veredicto sale
  de las obligaciones que resumen, citadas por su ID, en lugar de un `fichero:línea` y una prueba
  propios.
- **Orden**: el bloque 7, después el 8 y al final el anexo, que depende de todo lo anterior.

## Recuento

| Sección | Obligaciones | Cumple | Equivalente | Parcial | Falta | Contradice | Decidido | Externo | Por decidir | Sin auditar |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2 | 12 | 2 | 0 | 10 | 0 | 0 | 0 | 0 | 0 | 0 |
| 3 | 14 | 12 | 0 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| 4 | 10 | 5 | 0 | 5 | 0 | 0 | 0 | 0 | 0 | 0 |
| 5 | 11 | 0 | 0 | 11 | 0 | 0 | 0 | 0 | 0 | 0 |
| 6 | 267 | 150 | 4 | 67 | 27 | 9 | 0 | 1 | 9 | 0 |
| 7 | 11 | 2 | 0 | 9 | 0 | 0 | 0 | 0 | 0 | 0 |
| 8 | 21 | 8 | 0 | 8 | 3 | 0 | 0 | 0 | 2 | 0 |
| 9 | 11 | 8 | 0 | 3 | 0 | 0 | 0 | 0 | 0 | 0 |
| 10 | 6 | 2 | 0 | 1 | 3 | 0 | 0 | 0 | 0 | 0 |
| 11 | 17 | 2 | 0 | 9 | 6 | 0 | 0 | 0 | 0 | 0 |
| 12 | 9 | 9 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 13 | 11 | 5 | 0 | 4 | 2 | 0 | 0 | 0 | 0 | 0 |
| 14 | 13 | 11 | 0 | 1 | 1 | 0 | 0 | 0 | 0 | 0 |
| Anexo | 92 | 28 | 0 | 35 | 10 | 6 | 1 | 10 | 2 | 0 |

De las «Falta», 5 son obligaciones opcionales, que no incumplen el documento: 6.11-04, 05, 07 y 09
(lo que el bot comercial no pregunta) y 14-02 (la PWA). También es opcional una «Parcial»: 14-12.

## Problemas de diseño que van apareciendo

Hallazgos de varios requisitos que tienen la misma causa. Se arreglan con una sola pieza, no
requisito a requisito, y son la base de la sesión de decisiones del final. Cada bloque añade los
suyos o amplía los que ya están.

1. **Los cambios de estado no se propagan a los procesos que dependen de ellos.** Una familia
   cancelada sigue en la ruta, en la bandeja de preventivos y con sus tareas abiertas; una
   congelada conserva lo que ya tenía agendado; un peludo retirado sigue en la bandeja. Y un peludo
   retirado de su contrato conserva su remisión a una clínica aliada: la clínica lo atiende y TIMU
   lo paga, aunque la baja de la familia sí la corta (reproducido el 2026-11-29). El docstring de
   `familias.cambiar_estado` promete unos enganches que no existen. Obligaciones: 6.23-06,
   6.23-07, 6.23-08, 6.2-05, 6.8-01 y 6.22-06.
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
2. **No se registra la gestión con la familia.** Ni el servicio, ni el pendiente, ni el preventivo
   guardan que se la contactó, qué respondió o que no contestó; «no autorizado» se resuelve de tres
   formas distintas; y el portal le dice «Confirmada» a una cita que nadie confirmó, después de
   prometerle al agendarla que se la confirman por WhatsApp, cosa que nada hace. En cartera,
   queda lo que la plataforma le escribe a la familia, pero no que alguien del equipo la llamó ni
   qué prometió. Al programar, lo que la familia pide sin fecha no queda en ninguna parte, la
   autorización del servicio es la del médico y no la de la familia, y no hay confirmación.
   En los preventivos, la familia solo puede autorizar o no: «más adelante» o «no contestó» no
   caben. Obligaciones: 6.10-02, 6.10-05, 6.10-09, 6.10-10, 6.2-20, 6.5-02, 6.5-03, 6.5-11,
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
   2026-11-27). Obligaciones: 6.1-27, 6.12-06, 6.8-06, 6.9-01, 6.13-01 a 6.13-06, 6.15-06,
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
     (`test_formulario_completa_sin_sobrescribir`, `backend/tests/test_familias.py`).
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
   el estado o le escribe a la familia (comprobado el 2026-11-29). Obligaciones: 6.2-01, 6.2-09,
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
5. **El periodo congelado no tiene política.** Congelada, la afiliación deja de emitir cuotas,
   pero la emisión retoma desde la última emitida: al reactivarse se cobran de golpe los meses
   congelados, ya vencidos, y la familia vuelve a congelarse al día siguiente (reproducido el
   2026-11-25). Ni el código ni el documento dicen si esos meses se cobran, se perdonan o corren la
   renovación. Obligaciones: 6.2-05, 6.2-06 y 6.2-14 (junto con 6.23-03 y 6.23-08).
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
6. **La renovación es solo una fecha.** Renovar mueve `fecha_renovacion` un año y nada más: no
   aplica ninguna regla, no actualiza el precio, no deja un registro que se vea y no cierra su
   tarea. El precio, en cambio, se vuelve a cotizar con la lista del día cada vez que entra o sale
   un peludo. Y no renovar solo impide agendar: la familia con el plan vencido sigue recibiendo
   cuotas, cobros y avisos de mora. Como renovar no deja un registro propio, el dashboard tampoco
   puede contar las renovaciones hechas. Obligaciones: 6.4-03, 6.4-04, 6.4-06, 6.3-04 y 8-11.
   Visto al decidir (2026-11-30): cambiar una tarifa sobrescribe su valor
   (`backend/app/modules/planes/service.py:92`), así que hoy no hay lista anterior que conservar.
   **Decidido el 2026-11-30**, con el usuario:
   - **La lista de precios tiene vigencia**: cambiar un precio crea una lista nueva, y el contrato
     cotiza con la suya hasta que renueva. Un peludo nuevo entra con la del contrato (provisional).
   - **Renovar aplica una regla editable** (lista vigente, porcentaje o conservar; la inicial, lista
     vigente, provisional hasta la respuesta 6), enseña lo que paga y lo que pagará antes de
     confirmar, rige desde la siguiente cuota, queda registrada, cierra su tarea y se cuenta en el
     dashboard (8-11). Ninguna renovación sube el precio sola.
   - **Quien no renueva y sigue al día conserva el servicio** (provisional hasta la 7), con tarea a
     Comercial y vista de vencidas sin renovar: cobrar lo que no se da no lo pide ningún requisito.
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
   6.3-07, 6.4-06, 6.4-07, 6.5-14, 6.6-08, 6.22-11, 8-16, 4-05 y 11-07.
   **Decidido el 2026-11-30**, con el usuario:
   - **Una línea de tiempo en palabras** del contrato, el servicio, el pendiente y la remisión (estados,
     cambios de plan, avisos, renovaciones, gestiones), con el permiso de su ficha, **y un visor de
     auditoría** solo de Administración (4-05 y 11-07). Lo clínico no se ve en la historia de otro
     perfil.
   - **La historia de estados del servicio es una tabla** que solo crece, llenada desde la auditoría:
     alimenta la línea y cuenta los reprogramados (8-16). Un indicador no lee el JSON de la auditoría.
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
   Obligaciones: 6.5-02, 6.5-11, 6.5-15 y 6.6-09 (junto con 6.10-03).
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
    - Límites propuestos con la decisión y no rebatidos: un veterinario de TIMU revisa los campos
      antes de producción, y el portal muestra las órdenes pero no el kardex.
12. **Lo que cubre el plan solo se mira al agendar un servicio.** La elegibilidad de `agendar`
    comprueba el beneficio y su cupo, aunque mal contado (6.5-07) y sin la carencia. En los demás
    sitios nadie mira el plan: ni el calendario preventivo y su bandeja, que piden autorizar
    preventivos que el plan no incluye; ni el pendiente de una atención, que no dice qué servicio
    es; ni la orientación virtual, que se acepta sin el beneficio y sin contar su cupo. La
    remisión a una clínica aliada usa la misma elegibilidad, también sin la carencia, pero lo que
    cubre no sale del plan: aplica el porcentaje y el tope del convenio con la clínica aunque el
    contrato de la familia diga otro, y la tarifa del convenio no limita lo que la clínica reporta
    (reproducido el 2026-11-29). El porcentaje, el copago y el tope por episodio del plan solo se
    le dicen a la familia: nada los aplica. Obligaciones: 6.5-06, 6.5-07, 6.6-02, 6.6-03 (traída
    de la tanda 17), 6.8-01, 6.17-01, 6.22-08 y 6.22-10.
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
13. **WhatsApp tiene una sola puerta, la de ventas.** Todo mensaje que entra, salvo la
    respuesta a una encuesta, lo atiende el bot comercial. Una familia afiliada que escribe por su
    mascota recibe el menú de planes y acaba en una tarea comercial (reproducido el 2026-11-27).
    La orientación virtual por WhatsApp la tiene que registrar el médico a mano, y nada lleva lo
    que escribe un cliente a servicio al cliente. Y cuando un asesor le contesta a una familia, su
    respuesta se guarda sin la familia y no sale en su ficha, aunque a TIMU se le dijo que cada
    conversación queda en ella (reproducido el 2026-11-27). Obligaciones: 6.11-02, 6.17-01 y
    6.19-08.
    Se añade 6.17-02, de la tanda 17: la conversación no se asocia al paciente.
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
      app: provisional, se acuerda con TIMU.
14. **Solo queda registrado lo que se aprueba.** La solicitud no existe por sí misma: lo que pasa
    la validación nace ya aprobado, y lo que no la pasa no deja nada. Pasa al agendar un servicio
    (6.5-03, también en el problema 2) y con las clínicas aliadas, donde además la solicitud va al
    revés que en el documento: no la pide la clínica, la emite TIMU, y la clínica solo valida un
    código que ya existe. Una clínica con un paciente de TIMU que necesita hospitalización no tiene
    cómo pedirla en la plataforma, y si TIMU la rechaza no queda constancia de que se pidió ni de
    por qué se negó (reproducido el 2026-11-29). Obligaciones: 6.5-03, 6.22-01, 6.22-02 y 6.22-11.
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
      sea verdad.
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

## Orden de las decisiones

El [plan de arreglos](plan-de-arreglos.md) las convierte en unidades.

Decidido con el usuario el 2026-11-30, por dependencia y por gravedad: 1, 9, 2, 14, 12, 5, 6, 3, 10,
4, 7, 13, 8, 11, 15 y 16, y al final una tanda 17 con las obligaciones sueltas. El primer arreglo es
la guarda del punto 5 del método, y justo después, los textos de la interfaz que no son verdad
(problema 16). Las que esperan a TIMU van en la [lista de preguntas](preguntas-para-timu.md).

**Tanda 17, las sueltas.** Las Parcial y Falta que no están en ningún problema (sin las opcionales,
las Secciones 2 y 5, que resumen, ni las filas B, que toman el veredicto de su requisito):
4-06, 4-07, 4-10, 6.1-13, 6.1-14, 6.1-26, 6.2-02, 6.2-07, 6.5-09, 6.6-07, 6.7-03, 6.7-10, 6.8-05,
6.9-02, 6.10-11, 6.11-14, 6.11-15, 6.12-01, 6.13-07, 6.16-08, 6.16-13, 6.16-14, 6.16-15, 6.18-04,
6.18-11, 6.19-03, 6.20-08, 6.20-10, 6.20-12, 6.20-13, 6.20-15, 6.21-01, 6.22-07, 6.23-05, 8-02,
8-03, 8-05, 8-06, 8-07, 8-14, 8-19, 8-20, 8-21, 9-01, 9-11, 10-02, 10-04, 10-06, 11-01, 11-02,
11-03, 11-06, 11-08, 11-09, 11-13, 11-14, 11-16, 11-17, 13-01, 13-02, 13-04, 13-07, 13-09, C-06,
C-08, D-01, D-04, D-05, E-01, E-02, E-03, I-05, I-15, I-20, I-21, I-22, I-24, I-26, I-29, M-01,
M-02, M-03, P-01, P-02, P-03, P-04 y R-01.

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

## Preguntas para TIMU

Las ocho tandas, una por bloque, están en [preguntas para TIMU](preguntas-para-timu.md). Se unieron
en una sola lista el 2026-11-30, con las peticiones.
