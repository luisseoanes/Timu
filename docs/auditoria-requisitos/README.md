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
   (`@pytest.mark.obligacion("…")` en el backend; en el panel, `obligacion('…')` de
   `frontend/src/test/obligacion.ts`, detrás del título), y `backend/tests/test_requisitos.py` exige
   que toda fila Cumple o Equivalente tenga la suya, menos las de su lista `SIN_ATAR`, que solo
   encoge. Lo lee sin ejecutarlo: comprueba que la prueba existe, no que afirme lo que dice su ID.
   - Una prueba que afirma **una parte** de una obligación que aún no cumple lo dice
     (`parte="…"`) y no la ata: si no, la prueba de un texto bastaría para dar por cumplida una
     fila que ese texto solo tocaba. Una marca entera en una fila que no cumple falla.
   - Las de tipo **Propuesta** valen también con un documento del repositorio que citen y exista,
     sin contar esta auditoría ni las listas de lo que falta. Donde la fila afirma un
     comportamiento, se ata a su prueba. Las **Secciones 2 y 5** no piden prueba: resumen otras.
   - **Vigila además**: el recuento del README y los de las filas que cuentan otras (B, 5, 2-08 y
     2-11); que cada Parcial, Falta o Contradice esté en la lista «Obligaciones:» de un problema o
     en la tanda 17, menos las opcionales, las Secciones 2 y 5 y las filas B; que existan los ID
     que citan esta carpeta, lo que falta en el código y los pendientes externos; y que exista toda
     prueba que nombra una fila que cumple.

   **Las citas `fichero:línea` se desfasan** cuando el código se mueve: el 2026-12-10 había unas
   650 corridas, y cinco filas afirmaban algo que el código ya no hacía. Se ponen al día con
   `python backend/scripts/citas_auditoria.py [--aplicar] docs/auditoria-requisitos/*.md`, que
   busca lo que había en cada línea cuando se escribió la cita y lista para revisar a mano lo que
   no resuelve solo; una cita que va a otra cosa se corrige con su fila, no solo con su número.
   Las líneas se leen al commit `778b614` (la última puesta al día completa) o al de la cita, si es
   posterior. Una cita lleva su fichero en su fila, o la de una prueba su nombre (`test_x`,
   `:54`): una relativa sin ninguno de los dos no se puede comprobar.

   El procedimiento, desde la raíz y después del commit. Sobre cambios sin commit, o al volver a
   correrlo tras aplicar, propone movimientos falsos, y a veces también en la primera pasada.
   1. `backend/.venv/bin/python backend/scripts/citas_auditoria.py docs/auditoria-requisitos/*.md > citas.txt`
      (sin los ficheros no revisa nada).
   2. `python3 backend/scripts/comprobar_citas.py citas.txt` compara la línea citada en `origin/main`, o
      en el commit donde se escribió la fila, con la nueva, y lista solo las dudosas.
   3. La misma orden con `--aplicar`. Una falsa se corrige en su fila, nunca con un reemplazo global del
      número, que pisa otra cita legítima con el mismo (pasó el 2026-12-18). La fila 6.5-06 del bloque 3
      ha salido falsa dos veces.
   4. Se funden con `--fixup`, en el último commit si la fila cambió después, o el rebase choca.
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
   agrupadas por [problema de diseño](problemas-de-diseno.md), no requisito a requisito.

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
| 6 | 267 | 159 | 5 | 61 | 27 | 5 | 0 | 1 | 9 | 0 |
| 7 | 11 | 2 | 0 | 9 | 0 | 0 | 0 | 0 | 0 | 0 |
| 8 | 21 | 9 | 0 | 8 | 2 | 0 | 0 | 0 | 2 | 0 |
| 9 | 11 | 8 | 0 | 3 | 0 | 0 | 0 | 0 | 0 | 0 |
| 10 | 6 | 2 | 0 | 1 | 3 | 0 | 0 | 0 | 0 | 0 |
| 11 | 17 | 2 | 0 | 9 | 6 | 0 | 0 | 0 | 0 | 0 |
| 12 | 9 | 9 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 13 | 11 | 5 | 0 | 4 | 2 | 0 | 0 | 0 | 0 | 0 |
| 14 | 13 | 11 | 0 | 1 | 1 | 0 | 0 | 0 | 0 | 0 |
| Anexo | 105 | 32 | 0 | 36 | 16 | 5 | 4 | 10 | 2 | 0 |

**Opcionales abiertas**, que no incumplen el documento: de las «Falta», 6.11-04, 6.11-05, 6.11-07 y
6.11-09 (lo que el bot comercial no pregunta) y 14-02 (la PWA); de las «Parcial», 6.11-08 y 14-12.

Las filas que cuentan otras (B, 5, 2-08 y 2-11) dicen «cumplen» de las Cumple y las Equivalente, sin
las opcionales.

## Problemas de diseño y decisiones

Los hallazgos de varios requisitos que tienen la misma causa se arreglan con una sola pieza. Los 16,
con la decisión del usuario de cada uno (2026-11-30), y la tanda 17 de las obligaciones sueltas están
en [problemas de diseño](problemas-de-diseno.md). El [plan de arreglos](plan-de-arreglos.md) los
convierte en unidades.

## Preguntas para TIMU

Las ocho tandas, una por bloque, están en [preguntas para TIMU](preguntas-para-timu.md). Se unieron
en una sola lista el 2026-11-30, con las peticiones. Lo que TIMU ha contestado, y lo que cambia, está en
[lo que respondió TIMU](respuestas-de-timu.md).
