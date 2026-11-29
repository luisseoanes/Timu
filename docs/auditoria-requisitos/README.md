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
6. **Lo que se sospecha grave se reproduce**, no se da por bueno leyendo el código. La prueba
   temporal se escribe en el scratchpad, se copia a `backend/tests/` solo para correrla
   (`pytest tests/<fichero> -s --no-cov`; sin `db-test` arriba no corre) y se borra en el mismo
   comando: no queda en el repositorio. La fila dice que se reprodujo, contra qué y con qué fecha.
   En la fase de arreglos, esa reproducción es la prueba que falla sin el arreglo.
7. **Cómo se trabaja con el usuario** (decidido el 2026-11-24): se audita sin pararse a preguntar,
   salvo que un requisito admita dos lecturas y el veredicto dependa de cuál es la buena. Si la
   respuesta es de TIMU, la fila queda «Por decidir» y su evidencia da el veredicto de cada lectura
   (6.3 y 6.16-07). Por cada requisito, un commit y un resumen corto (recuento y hallazgos graves).
   Al cerrar cada bloque, la tanda de preguntas para TIMU. Las decisiones se toman al final,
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
| 6 | 267 | 150 | 0 | 66 | 27 | 9 | 0 | 1 | 14 | 0 |
| 7 | 11 | 2 | 0 | 9 | 0 | 0 | 0 | 0 | 0 | 0 |
| 8 | 21 | 8 | 0 | 8 | 3 | 0 | 0 | 0 | 2 | 0 |
| 9 | 11 | 8 | 0 | 3 | 0 | 0 | 0 | 0 | 0 | 0 |
| 10 | 6 | 2 | 0 | 1 | 3 | 0 | 0 | 0 | 0 | 0 |
| 11 | 17 | 2 | 0 | 9 | 6 | 0 | 0 | 0 | 0 | 0 |
| 12 | 9 | 9 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 13 | 11 | 5 | 0 | 4 | 2 | 0 | 0 | 0 | 0 | 0 |
| 14 | 13 | 11 | 0 | 1 | 1 | 0 | 0 | 0 | 0 | 0 |
| Anexo | 92 | 28 | 0 | 36 | 7 | 6 | 0 | 10 | 5 | 0 |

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
2. **No se registra la gestión con la familia.** Ni el servicio, ni el pendiente, ni el preventivo
   guardan que se la contactó, qué respondió o que no contestó; «no autorizado» se resuelve de tres
   formas distintas; y el portal le dice «Confirmada» a una cita que nadie confirmó, después de
   prometerle al agendarla que se la confirman por WhatsApp, cosa que nada hace. En cartera,
   queda lo que la plataforma le escribe a la familia, pero no que alguien del equipo la llamó ni
   qué prometió. Al programar, lo que la familia pide sin fecha no queda en ninguna parte, la
   autorización del servicio es la del médico y no la de la familia, y no hay confirmación.
   En los preventivos, la familia solo puede autorizar o no: «más adelante» o «no contestó» no
   caben. Obligaciones: 6.10-02, 6.10-05, 6.10-09, 6.10-10, 6.2-20, 6.5-02, 6.5-03, 6.5-11,
   6.5-13, 6.8-12 y 6.8-13.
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
5. **El periodo congelado no tiene política.** Congelada, la afiliación deja de emitir cuotas,
   pero la emisión retoma desde la última emitida: al reactivarse se cobran de golpe los meses
   congelados, ya vencidos, y la familia vuelve a congelarse al día siguiente (reproducido el
   2026-11-25). Ni el código ni el documento dicen si esos meses se cobran, se perdonan o corren la
   renovación. Obligaciones: 6.2-05, 6.2-06 y 6.2-14 (junto con 6.23-03 y 6.23-08).
6. **La renovación es solo una fecha.** Renovar mueve `fecha_renovacion` un año y nada más: no
   aplica ninguna regla, no actualiza el precio, no deja un registro que se vea y no cierra su
   tarea. El precio, en cambio, se vuelve a cotizar con la lista del día cada vez que entra o sale
   un peludo. Y no renovar solo impide agendar: la familia con el plan vencido sigue recibiendo
   cuotas, cobros y avisos de mora. Como renovar no deja un registro propio, el dashboard tampoco
   puede contar las renovaciones hechas. Obligaciones: 6.4-03, 6.4-04, 6.4-06, 6.3-04 y 8-11.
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
9. **La autorización es una marca que se revisa tarde.** El servicio que la requiere se programa
   primero: toma su fecha y su cupo, y después espera. La autorización es la del médico, no la de
   la familia, y solo se exige para salir en ruta o atender. Antes de eso, «Confirmar agenda» lo
   pasa a `agendado` sin ella, y el planificador lo mete en una ruta (reproducido el 2026-11-25).
   Obligaciones: 6.5-02, 6.5-11, 6.5-15 y 6.6-09 (junto con 6.10-03).
10. **Lo que TIMU tendría que poder ajustar está en el código o en variables de entorno.** El
    motor de reglas y las tarifas se editan sin desplegar, pero otras cosas no: el flujo de cada
    tipo de servicio (su duración, si requiere autorización y sus pasos) y los tipos nuevos; los
    tramos de peludos y su máximo; la ventana de renovación de 90 días; y la jornada y el máximo de
    atenciones de una ruta. Y el motor mismo tiene siete momentos fijos, con sus datos y sus
    acciones: una automatización sobre otra fecha, un pago, una respuesta, la edad de la mascota,
    el barrio o un segmento necesita un desarrollador. Las Secciones 3 y 4 piden reglas que se
    modifiquen sin reconstruir la plataforma. Obligaciones: 6.3-09, 6.5-15, 6.7-12, 6.16-10, 7-01 a
    7-07, 7-09, 7-10 y 14-12 (y lo fijo de 6.4-02 y 6.7-06).
11. **Lo clínico son consultas sueltas y texto libre.** La historia es una lista de consultas
    firmadas, bien protegida, pero sin episodios: una evolución, un control o un seguimiento son
    otra consulta, sin vínculo con la que los originó. Un procedimiento, una orden de examen o un
    pendiente son texto dentro de un apartado, y no hay kardex. Solo la fórmula médica es una
    orden con datos. Obligaciones: 6.6-01, 6.14-07, 6.14-08, 6.14-09, 6.14-11 y 6.14-12.
12. **Lo que cubre el plan solo se mira al agendar un servicio.** La elegibilidad de `agendar`
    comprueba el beneficio y su cupo, aunque mal contado (6.5-07) y sin la carencia. En los demás
    sitios nadie mira el plan: ni el calendario preventivo y su bandeja, que piden autorizar
    preventivos que el plan no incluye; ni el pendiente de una atención, que no dice qué servicio
    es; ni la orientación virtual, que se acepta sin el beneficio y sin contar su cupo. La
    remisión a una clínica aliada usa la misma elegibilidad, también sin la carencia, pero lo que
    cubre no sale del plan: aplica el porcentaje y el tope del convenio con la clínica aunque el
    contrato de la familia diga otro, y la tarifa del convenio no limita lo que la clínica reporta
    (reproducido el 2026-11-29). El porcentaje, el copago y el tope por episodio del plan solo se
    le dicen a la familia: nada los aplica. Obligaciones: 6.5-06, 6.6-02, 6.8-01, 6.17-01, 6.22-08
    y 6.22-10.
13. **WhatsApp tiene una sola puerta, la de ventas.** Todo mensaje que entra, salvo la
    respuesta a una encuesta, lo atiende el bot comercial. Una familia afiliada que escribe por su
    mascota recibe el menú de planes y acaba en una tarea comercial (reproducido el 2026-11-27).
    La orientación virtual por WhatsApp la tiene que registrar el médico a mano, y nada lleva lo
    que escribe un cliente a servicio al cliente. Y cuando un asesor le contesta a una familia, su
    respuesta se guarda sin la familia y no sale en su ficha, aunque a TIMU se le dijo que cada
    conversación queda en ella (reproducido el 2026-11-27). Obligaciones: 6.11-02, 6.17-01 y
    6.19-08.
14. **Solo queda registrado lo que se aprueba.** La solicitud no existe por sí misma: lo que pasa
    la validación nace ya aprobado, y lo que no la pasa no deja nada. Pasa al agendar un servicio
    (6.5-03, también en el problema 2) y con las clínicas aliadas, donde además la solicitud va al
    revés que en el documento: no la pide la clínica, la emite TIMU, y la clínica solo valida un
    código que ya existe. Una clínica con un paciente de TIMU que necesita hospitalización no tiene
    cómo pedirla en la plataforma, y si TIMU la rechaza no queda constancia de que se pidió ni de
    por qué se negó (reproducido el 2026-11-29). Obligaciones: 6.5-03, 6.22-01, 6.22-02 y 6.22-11.
15. **Producción no existe, y lo que se prometió de ella no corre en ningún entorno.** El
    respaldo diario existe y el CI lo restaura en cada empuje, pero staging no lo tiene. El
    repositorio y staging están en cuentas del proveedor, aunque la propuesta dijo que quedaban
    bajo control de TIMU desde el primer día. Y no hay un objetivo de disponibilidad, ni alta
    disponibilidad desplegada, ni alertas. Se arregla montando producción en cuentas de TIMU, con
    su respaldo, su restauración probada y sus alertas, antes de que entren datos reales.
    Obligaciones: 3-14, 4-03, 11-04, 11-05, 11-12 y 11-15.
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

## Preguntas para TIMU

Lo que el documento deja abierto y solo TIMU puede aclarar. Se juntan aquí para mandarlas por
tandas, sin esperar al final de la auditoría.

### Primera tanda (bloque 1, 2026-11-24)

- **6.23-05.** El documento pide los estados «Cancelado» y «Retirado». ¿En qué se diferencian para
  TIMU? Por ejemplo: ¿«Cancelado» lo decide TIMU (por mora, por política) y «Retirado» es la familia
  que se va por decisión propia? ¿O «Retirado» es el integrante que sale de un plan grupal (6.3)?
- **6.12-06 y 6.13.** ¿Qué preguntan hoy en su formulario de afiliación sobre vacunas y
  desparasitaciones (producto, fecha, peso)? ¿Nos pueden compartir ese formulario, y los demás que
  usen hoy con las familias? Con eso se decide qué pide la afiliación y qué formularios tiene que
  recibir la plataforma (6.1-27).
- **6.1-03.** ¿Quiénes de una familia necesitan entrar al portal? Hoy entra solo el titular, y hasta
  tres contactos más quedan registrados pero sin acceso.

### Segunda tanda (bloque 2, 2026-11-25)

- **6.3 y 6.16-07. Necesitamos que TIMU aclare qué es un «plan grupal»** (y, con él, el «grupo
  familiar» por el que se segmenta). ¿Es la afiliación de una familia con varios peludos, en la que
  cada uno paga menos según cuántos son (como la escala de precios de hoy)? ¿O es un plan que
  agrupa a varias personas o familias, por ejemplo de una empresa o de un grupo familiar con
  varios titulares? Si es lo segundo, ¿cómo funciona hoy: quién paga, cómo se reparte el valor y
  qué pasa cuando alguien sale? Hasta que respondan, 6.3 y 6.16-07 quedan «Por decidir» y se
  auditan con las dos lecturas.
- **6.3, si es la familia con varios peludos.** Cuando un peludo sale del plan (fallece, se da en
  adopción), ¿desde cuándo cambia lo que paga la familia? ¿Se le devuelve o se le abona lo que ya
  pagó del periodo en curso? Hoy cambia desde la siguiente cuota y no se devuelve nada: en un pago
  anual, puede ser casi un año.
- **6.2. La política de mora.** Hoy, de forma provisional, se avisa a la familia el día 1, el 5, el
  15 y el 25 después del vencimiento, la afiliación pasa a «en mora» el día 5 y se congela el día
  30. ¿Son esos los momentos de TIMU? ¿Después del congelamiento llega un momento en que se
  cancela? ¿Y qué dice cada aviso? (Hay que registrar esos textos en Meta.)
- **6.2-02.** ¿Cuántos días antes del vencimiento recuerdan hoy el pago, y qué le dicen a la
  familia?
- **6.2-05 y 6.2-06.** Mientras una afiliación está congelada, ¿se siguen causando sus cuotas?
  Cuando la familia se pone al día, ¿paga solo lo que debía al congelarse o también los meses
  congelados? ¿La fecha de renovación se corre por el tiempo congelado?
- **6.2-10.** ¿Qué tareas les genera hoy su plataforma de cobro, para quién y en qué momento? ¿Y
  alguna familia paga hoy con débito automático a una tarjeta, o todas pagan cada cuota?
- **6.4.** ¿Cómo se actualiza hoy el precio al renovar: con la lista de precios vigente, un
  porcentaje fijo, el IPC? ¿Cambia algo más (beneficios, carencias)? Cuando TIMU sube los precios,
  ¿las familias ya afiliadas conservan el suyo hasta renovar?
- **6.4.** ¿Qué pasa si una familia no renueva: se renueva sola, se cancela, o sigue pagando? Hoy
  sigue pagando pero no puede agendar servicios.

### Tercera tanda (bloque 3, 2026-11-25)

- **6.5-07.** Un beneficio con cupo «al año» (por ejemplo, cuatro consultas en la clínica), ¿se
  cuenta por año calendario o por año de afiliación? Hoy es el calendario: quien se afilia en
  noviembre usa su cupo en noviembre y diciembre, y tiene otro completo en enero.
- **6.5-06.** ¿Los beneficios tienen periodo de carencia (días desde la afiliación antes de poder
  usarlos)? ¿Cuáles y de cuántos días?
- **6.8-05.** ¿Qué productos preventivos aplican (Bravecto, pipetas, collares…) y cada cuánto se
  repite cada uno? ¿A los gatos también se les hace desparasitación externa?
- **6.8-14.** Cuando la familia dice «ahora no» a una vacuna o una desparasitación, ¿para cuándo se
  vuelve a ofrecer? ¿Y si dice que no la quiere nunca?
- **6.9.** ¿Cómo es hoy su formulario de autorización de preventivos: qué pregunta, lo llena la
  familia en línea y alguien del equipo lo revisa antes de agendar? (Va con la pregunta de los
  formularios de la primera tanda.)
- **6.6.** ¿Qué pendientes deja hoy una atención (laboratorio, ecografía, procedimiento,
  control)? Cuando el plan no lo cubre del todo, ¿cómo se le dice a la familia lo que paga
  (valor, copago, descuento)?
- **6.5-09 y 6.7.** ¿Necesitan llevar la disponibilidad de cada médico (horarios, días libres), o
  basta con cuántas atenciones caben en cada franja? ¿Organizan las rutas por zonas, o cada
  familia tiene un médico fijo?

### Cuarta tanda (bloque 4, 2026-11-27)

- **6.14.** ¿Cómo llevan hoy la historia clínica: en papel, en otro programa? ¿Hospitalizan o
  dejan pacientes en observación? Si es así, ¿cómo registran hoy lo que se le administra a cada
  uno (el kardex)? ¿Y los procedimientos, las órdenes de examen y las evoluciones: son una
  anotación de la consulta o un registro aparte?
- **6.17.** ¿La orientación virtual tiene un tope por plan? ¿Cómo llegan hoy esas consultas (por
  WhatsApp, por llamada) y cómo les hacen seguimiento? ¿El médico debe responder siempre con
  textos aprobados, o solo las consultas frecuentes y el resto con sus palabras?

### Quinta tanda (bloque 5, 2026-11-27)

- **6.11 y 6.19.** Hoy, cuando una familia ya afiliada escribe por WhatsApp (por su mascota, por un
  pago, por una cita), ¿quién le contesta: servicio al cliente, el médico, un asesor? La
  plataforma hoy le responde a todo el que escribe con el menú de ventas.
- **6.11.** Además de la ciudad y los peludos, ¿qué le preguntan hoy a un interesado (edad, sexo,
  necesidades) y cambia eso el plan que le recomiendan?
- **6.20.** ¿Qué preguntan hoy en la encuesta de satisfacción: una calificación o varias (el
  trato, la puntualidad, la explicación del médico)?
- **6.21.** ¿Después de qué atenciones hacen seguimiento y a los cuántos días?

### Sexta tanda (bloque 6, 2026-11-29)

- **6.22.** Hoy, ¿cómo le llega a una clínica aliada un paciente de TIMU: la familia va con una
  orden de TIMU, o llega a la clínica (por ejemplo, de urgencia o de noche) y la clínica los llama?
  ¿La clínica debería poder registrar ella misma la solicitud en la plataforma, o basta con que la
  registre el equipo? Cuando TIMU no la aprueba (mora, sin cupo), ¿qué pasa con la atención?
- **6.22-10.** Lo que TIMU cubre en una clínica aliada, ¿lo dice el plan de la familia (el
  plegable: el 40 % o el 80 % de la hospitalización) o lo pactado con cada clínica? Si no
  coinciden, ¿cuál manda? ¿Cada convenio tiene una tarifa máxima por atención, o la clínica cobra
  lo que facture y TIMU cubre un porcentaje hasta un tope?
- **6.22-08.** La hospitalización, las imágenes, la cirugía y la consulta especializada en una
  aliada, ¿son un solo beneficio con un cupo común o cada una tiene el suyo? ¿Hay un tope en pesos
  al año, además del número de usos? ¿Tienen carencia?
- **6.22-07.** ¿Se puede remitir a una familia con una cuota vencida hace pocos días, antes de los
  cinco que hoy la ponen en mora?
- **6.22-06.** Si a un peludo con una remisión emitida se le da de baja (fallece, se da en
  adopción), ¿la remisión deja de servir, como cuando se da de baja la familia?
- **6.22.** Van en esta misma tanda las preguntas que ya están en [pendientes
  externos](../pendientes-externos.md): por dónde le llega el código a la familia, qué pasa con
  una remisión si la familia cae en mora o se congela, si la vigencia de 30 días y los 7 días para
  reportar son los que quiere TIMU, y si lo atendido antes de una baja y reportado después se paga
  siempre.

### Séptima tanda (bloque 7, 2026-11-29)

- **7.** ¿Qué automatizaciones usan hoy (en su plataforma de cobro, en WhatsApp o a mano) y cuáles
  quisieran crear ustedes mismos? Por ejemplo: un mensaje en el cumpleaños de la mascota, una
  llamada a los diez días de mora o una tarea cuando una familia se congela.
- **8-04.** ¿Qué cuentan como una venta: una familia que se afilia, cada peludo que entra a un
  plan o el valor vendido? ¿Cuentan las renovaciones y los cambios a un plan mayor?
- **8-08.** Cuando hablan de usuarios activos, ¿son todas las familias con un plan vigente o solo
  las que están al día?
- **8.** ¿Qué cifras revisa hoy la gerencia y cada cuánto? ¿Quién más necesita las cifras
  comerciales (interesados, conversión, de dónde llegan)?
- **12.** ¿Quién hace qué hoy en el equipo? ¿Alguien tiene dos funciones, por ejemplo atención al
  cliente y cartera, o comercial y atención? ¿El administrador de la plataforma debe poder verlo
  todo, o solo configurarla?
- **13.** ¿Quiénes del equipo van a usar la plataforma, y desde qué dispositivo? ¿Quién
  mantendría los mensajes del asistente comercial de WhatsApp?

### Octava tanda (bloque 8, 2026-11-29)

- **10.** ¿Qué información quieren traer a la plataforma y dónde está hoy (hojas de cálculo, la
  plataforma de cobro, el programa de la historia clínica)? ¿Solo las familias, sus mascotas y
  sus contratos, o también el historial de pagos, de servicios y de vacunas? (Va con el
  inventario que ya se les pidió en el documento de integraciones.)
- **11.** ¿A nombre de quién abrimos las cuentas de producción (la nube y el repositorio de
  código)? ¿Su asesor legal ve algún problema en que los datos se guarden fuera de Colombia,
  en Estados Unidos, donde están las regiones que se cotizaron?
- **4 y 11.** ¿En qué horario tiene que estar disponible la plataforma: todo el día o en horario
  laboral? Si se cae, ¿cuánto tiempo pueden estar sin ella, y cuántos datos podrían perder como
  máximo (un día, una hora)?
- **9.** Siguen pendientes las decisiones del documento de integraciones: el calendario, las
  hojas de cálculo, los formularios, las redes sociales y las demás herramientas.
