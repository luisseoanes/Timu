# Alcance adicional: lo que TIMU pide fuera del documento

Lo que TIMU describió en el documento 03 (2026-11-30) y no está en el [documento de
requerimientos](documento-requerimientos-funcionales.md), la fuente de verdad de lo que hay que
construir junto con lo que TIMU responde a nuestras preguntas. El usuario decidió el 2026-12-01 **hacerlo sin costo**, y así se le dijo a TIMU ese día.
**TIMU respondió el 2026-12-04** (respuesta 57) que toda la parte III de su documento 03 es prioritaria:
el alcance completo, sin excluir nada, y el orden técnico lo propone el equipo. Desde ese día toda la
parte III es alcance aprobado; lo que incluye cada proceso se sigue acordando antes de construirlo.

**Las reglas**, las mismas que se le dijeron a TIMU:

1. **No se construye nada sin acordar antes, por escrito, qué incluye su primera versión.** Sin costo no
   es sin alcance.
2. **Va después de lo que pide el documento de requerimientos.** No hay fechas.
3. El orden lo proponemos nosotros (respuesta 57, 2026-12-04: «el equipo de desarrollo podrá proponer el
   orden técnico»).

Cuando uno se acuerde: se escribe aquí qué incluye, entra como unidad en el [plan de
arreglos](auditoria-requisitos/plan-de-arreglos.md) y sus pruebas llevan su ID. Los ID son `AD-01`: la
[guarda de la auditoría](../backend/tests/test_requisitos.py) no los confunde con los suyos, y por eso
**tampoco los vigila**; cómo se vigila se decide con el primero que se construya.

Este documento no describe la operación interna de TIMU, porque el repositorio es público: eso está en
la transcripción, en `entregas-timu/recibidos/`. Los apartados se citan como `doc. 03, I.2`.

## Los procesos

| ID | Proceso | Doc. 03 | Qué hay hoy | Qué falta acordar | Se apoya en |
| --- | --- | --- | --- | --- | --- |
| AD-01 | Reembolsos: autorización con código, documentos, cálculo, recibo, plazos y pago | I.2, III.7 | Nada. La remisión a una aliada se parece en el código, pero es otra cosa | Todo. Dónde aplica lo dijo la respuesta 53 (2026-12-04): en Copacabana, Girardota y Barbosa la atención «podrá» ser por reembolso; la 63 (2026-12-04) dice que en Girardota y Barbosa no hay personal domiciliario y en Copacabana solo en la zona céntrica y con cita programada (dónde hay domicilio lo dice cada municipio desde la unidad 70, 2026-12-06); sin él, por reembolso, según el documento 03 (2.1). La respuesta 67 (2026-12-10): en Girardota y Barbosa es «generalmente» por reembolso, y quien quiera puede ir a consulta a la clínica de TIMU; en Bogotá, a quien le queda lejos la clínica aliada, también por reembolso (el documento 03, 2.1, ya decía que allí se evalúa cada caso). La respuesta 68 (2026-12-10): una consulta por reembolso **gasta la consulta médica del plan**, como la que se hace con TIMU o en una aliada (unidad 72b, el cupo único) | B1, B2, B4 |
| AD-02 | Servicios particulares y sus listas de precios | I.1.1, II.3, III.12 | Solo se agenda con una afiliación vigente (`elegibilidad`, `servicios/service.py`), y los tipos de servicio no tienen precio | Si el particular tiene ficha, quién fija los precios, y si cada plan tiene su lista (Colita Feliz no se nombra). La respuesta 48 (2026-12-02) le da un uso más: el afiliado que espera a que vuelva su cobertura puede pedir el servicio como particular y pagarlo; y la del 2026-12-04, otro: el congelado, que no tiene ningún servicio del plan, tampoco la orientación. Desde el 2026-12-25, un tercero: el que está en carencia, al que el portal ya le dice que lo pida así por WhatsApp (unidad 13, parte 3). Hasta construirlo, esa atención no pasa por la agenda, la ruta ni la cartera de la plataforma | B1 |
| AD-03 | Cartera de servicios particulares, separada de las mensualidades | I.1.9, I.4, III.6 | La cartera es solo de cuotas | Estados y recordatorios. Quién cobra lo dijo la respuesta 51 (2026-12-02): una persona de Administración registra las deudas de servicios y las cobra por WhatsApp, y otra recibe los pagos que llegan por WhatsApp | B1, B5, AD-02 |
| AD-04 | Inventario de vacunas y medicamentos, con mínimos | I.3, III.8 | Nada | Si la aplicación de un preventivo descuenta sola. Que reemplaza al Excel lo confirmó la respuesta 56 (2026-12-04) | AD-07 |
| AD-05 | Facturas y pagos a IPS aliadas y proveedores | I.5, III.9 | La liquidación de aliadas por periodo, sin facturas ni pagos | Si la liquidación es la factura, y quién marca el pago | B4 |
| AD-06 | Directorios de especialistas y de proveedores | II.1, II.2, III.12 | Solo las clínicas aliadas | Qué datos, y si la familia ve alguno | — |
| AD-07 | Novedades de la ruta y su reporte consolidado: efectivo, saldos, exámenes por recoger | I.1.7, III.4 | Lo hecho, lo no hecho con su motivo, la nota de cada parada y los pendientes | Quién lo revisa. Lo llena quien hace la ruta, el auxiliar veterinario o el médico (respuesta 50, 2026-12-02) | B3, B5 |
| AD-08 | Tablero mensual: lo contable, el costo de adquisición, ferias, alianzas y marca | I.8, III.11 | Los indicadores de la Sección 8 | Qué sale de la plataforma y qué se escribe a mano | B5 |
| AD-09 | Registro de retirados y fallecidos para consultar | II.4, III.13 | La baja con su motivo en texto | Los motivos cerrados. Qué es cada estado lo dijo la respuesta 55 (2026-12-04), con el fallecido que puede ser la mascota o el titular (unidad 60). El estado «Retirado» sí está en el documento (6.23-05) | — |
| ~~AD-10~~ | ~~Segunda revisión de cada afiliación antes de activarla~~ | I.1.3 | — | **Sale el 2026-12-04** (respuesta 52): Coordinación no revisa, y la aprobación de Comercial antes de activar pasa a 6.12, que la respuesta cambia (unidad 66) | — |
| AD-11 | Ingresos y egresos operativos | — (respuesta 56) | Los pagos de las familias, y la liquidación de aliadas | Todo: qué es un egreso operativo, quién lo registra y qué se cruza con la plataforma contable, que sigue con las facturas. Lo dijo la respuesta 56 (2026-12-04): «Nueva plataforma TIMU: gestionará los ingresos y egresos operativos» | B5, AD-05 |

**Fuera:** la facturación electrónica de Alegra y la contabilidad. La respuesta 56 (2026-12-04) lo
confirma: la plataforma contable sigue para las facturas.

## Las bases que comparten

Conviene hacerlas una vez y antes: varias cosas del documento de requerimientos también las necesitan.

| Base | Qué es | Quién más la necesita |
| --- | --- | --- |
| B1 | **Precio por servicio y por plan** | El valor en la confirmación de una cita (6.5-13) y el valor de un pendiente (6.6-03) |
| B2 | **Calendario de días hábiles con los festivos de Colombia** | La espera al reactivar (6.2-06, 6.23-08), confirmada por TIMU el 2026-12-04. **Hecho el 2026-12-05** (unidad 64b): `app/core/calendario.py` calcula los festivos de cualquier año con la Ley 51 de 1983 y la Ley 2578 de 2026 (la Virgen de Chiquinquirá, desde 2026); solo se toca si cambia la ley |
| B3 | **Los perfiles de la organización real** | 12-07 y 12-09, y todo lo que asigna trabajo |
| B4 | **Documentos y soportes de un trámite** | Los adjuntos de hoy son de la historia clínica y de la familia |
| B5 | **Pagos que no son de una cuota** (efectivo en ruta, abonos, saldos) | Hoy un pago se aplica a cuotas de un contrato (`aplicar_pago`, `cartera/service.py`) |
