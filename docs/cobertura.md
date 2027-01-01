# Qué cubre un plan

Qué da el plan de un peludo, en qué periodo, desde cuándo, dónde y quién lo pregunta (6.5-06, 6.5-07 y 6.22-08).
Lo construyeron las unidades 72b y 13, y por qué se decidió cada cosa está en el [problema de diseño
12](auditoria-requisitos/problemas-de-diseno.md). Los valores que aún no son de TIMU, en [pendientes
externos](pendientes-externos.md).

**La regla que sostiene todo.** La cobertura se calcula en un solo sitio, `backend/app/modules/servicios/cobertura.py`.
Nadie más cuenta usos ni deduce lo que queda, y el panel y el portal lo preguntan.

## Qué da un plan

- **Un plan da beneficios, y un servicio los gasta.** El beneficio (`tipos_beneficio`) es una cosa distinta del tipo de
  servicio, que dice cuál gasta (`TipoServicioCatalogo.beneficio_codigo`). Eso lo cambia el Administrador de la
  plataforma en Configuración, en «Qué gasta».
- **La consulta médica es una sola** (respuesta 68 de TIMU). La gastan la de casa, la de la clínica y la de una clínica
  aliada. El control post atención y la atención en clínica aliada tienen su propio cupo.
- **De cada beneficio el plan dice** cuántas veces y cada cuánto, qué porcentaje cubre, el copago, el tope por episodio,
  desde cuántos días aplica y un detalle en palabras (`Beneficio`, `planes/models.py`). Sin número de veces, no tiene
  tope de usos. Nunca se dice «ilimitado».
- **Los beneficios adicionales son texto** (`BeneficioAdicional`). El servicio fúnebre, la cirugía, los exámenes o la
  peluquería se dicen con su porcentaje y su espera, y la plataforma no los agenda ni comprueba nada de ellos.
- **Un plan sin beneficios no cubre nada ni se vende.** Nace inactivo, no se activa vacío y no pierde el último estando
  activo.

## En qué periodo

| Qué | Cómo |
| --- | --- |
| Un cupo «al mes» | Es el mes calendario, en hora de Colombia |
| Un cupo «al año» | Va de enero a diciembre, para todos los planes, **provisional hasta la respuesta 11**. El otro valor de `CUPO_ANUAL_EMPIEZA` es `afiliacion`, que lo cuenta desde cada aniversario del contrato. Solo lo lee `cobertura.py`, también para decirlo en el contrato |
| Qué mes o qué año gasta una cita | El de la fecha de la cita, no el de hoy. Lo gasta desde que se programa |
| Lo cancelado | No gasta |
| Lo que no se usa | No pasa al mes ni al año siguiente (respuesta 69) |
| Una cita que cambia de mes | Gasta el nuevo y libera el que tenía, la mueva la familia o TIMU. Lo segundo es lectura nuestra, porque la 69 no lo dice |
| Una atención en una aliada | El de la fecha en que se emitió su remisión. Si vence sin usarse, el cupo vuelve |

**Dos citas a la vez no gastan el mismo uso.** Quien va a gastar toma antes el turno del peludo (`tomar_turno`, un candado
de la transacción), y después bloquea la franja o la solicitud, siempre en ese orden.

## Desde cuándo

- **La carencia** cuenta desde `AfiliacionMascota.afiliado_desde`, que es el inicio del contrato o el día en que se
  agregó ese peludo. Son días enteros. Cambiar de plan no la reinicia, y quien vuelve después de cancelar empieza de
  nuevo (documento 03 de TIMU, I.1.10).
- **Mientras dura no agenda, no remite y no mueve nadie**, tampoco el equipo. A la familia se le dice desde qué día y que
  mientras tanto puede pedirlo como servicio particular (lectura nuestra de la respuesta 48).
- **Hoy ningún beneficio tiene carencia cargada.** Los días los tiene que decir TIMU (pregunta 12), y antes de cargar uno
  se cierran las unidades 14 y 60. Un valor nuevo vale desde que se guarda, también para quien ya firmó, hasta que la 19
  le guarde a cada contrato sus beneficios.
- **El plan tiene que estar vigente y con cobertura.** En los días de gracia la hay, congelada no, y después de pagar
  vuelve 24 horas hábiles más tarde (respuestas 47, 48 y 59). En esa espera se agenda solo para después. Pasada la fecha
  de renovación sin renovar, no se agenda.

## Dónde

Depende del municipio de la familia, y lo cambia el Administrador de la plataforma en «Ciudades con cobertura».

| Municipio | En casa | Consulta en clínica |
| --- | --- | --- |
| Medellín y el Valle de Aburrá | Sí | En la de TIMU, en Laureles |
| Copacabana | Solo la zona céntrica, con cita. La juzga quien agenda | En la de TIMU |
| Girardota y Barbosa | No hay personal. Por reembolso, que aún no está en la plataforma | En la de TIMU |
| Bogotá | Sí | En una clínica aliada, si hay una con convenio. Se pide a TIMU, que la gestiona |

## Quién lo pregunta

| Quién | Con qué | Para qué |
| --- | --- | --- |
| Agendar, programar y autorizar, en el panel y en el portal | `servicios.elegibilidad`, con `del_tipo` | Dice todos los motivos por los que no, cada uno con su texto para el equipo y para la familia, y desde qué día sí |
| Reprogramar | `servicios.al_mover` | A un periodo gastado la familia no la mueve, y el equipo sí, sabiéndolo, y queda en la auditoría. Dentro del mismo periodo no gasta otro uso |
| El calendario del portal y del panel | `primer_dia` y `vuelve_a_haber` | Se abre en el primer día con cupo y con la carencia cumplida |
| Una remisión a un aliado | `elegibilidad`, sin fecha | Mira el cupo de hoy. **La consulta la cubre el plan**, con su porcentaje y su tope, y lo demás, todavía el convenio ([aliados](aliados.md)) |
| «Su plan» en el portal y la ficha de la familia | `del_plan` | Lo usado y lo que queda en el periodo en curso |

## Cómo se dice

Las mismas palabras en todas partes, porque salen de las mismas funciones (`texto_beneficio`, `texto_cupo`, `texto_cubre`
y `en_frases`, en `planes/service.py`).

| Dónde | Qué dice |
| --- | --- |
| La página de cada plan y el registro en línea | Cada beneficio con su cupo, lo que cubre y, debajo, desde cuándo y qué lo limita. El registro pliega los adicionales |
| El contrato y su modelo (`afiliaciones/documento.py`) | Lo mismo, y además cómo se cuentan los cupos, dónde se atiende en el municipio de la familia, qué se cobra al agregar un peludo o cambiar de plan, y que el contrato no se actualiza |
| El portal | Lo que le queda a cada peludo («le queda 1 de 2 este mes») y desde cuándo cubre lo que está en carencia |
| El panel | Lo que cubre el plan el día elegido, y qué mes gasta y cuál libera al mover una cita |

**El contrato es una foto.** Su PDF es la prueba de lo que se aceptó y no se rehace. Cada uno lleva la versión de las
condiciones (`TERMINOS_VERSION`), que cambia cada vez que cambia lo que dice. Un contrato creado por fuera de la
afiliación no tiene PDF, y el portal no ofrece abrirlo.

## Lo que todavía no lo mira

| Qué | Unidad |
| --- | --- |
| Los preventivos y la orientación virtual. La bandeja, el recordatorio y la orientación no preguntan si el plan los da ni si están en carencia | 14 |
| Lo que se atiende en una aliada y no es una consulta. Se cubre con el porcentaje del convenio, y el contrato dice el del plan (6.22-10) | 15 |
| El copago. El plan y el contrato lo dicen, y nada lo cobra ni lo resta en una remisión. Hoy es cero en todos | 15 |
| Los beneficios que cada contrato firmó. Editar un plan cambia enseguida lo que cubre a todos sus peludos | 19 |
| Quien retoma el plan de un titular que falleció, que conserva su fecha de afiliación (respuesta 66) | 60 |
| El documento de cada cambio, al agregar un peludo o cambiar de plan | 76 |

Lo demás que falta, con su detalle, en [lo que falta en el código](pendiente-en-el-codigo.md).
