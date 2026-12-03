# Alcance adicional: lo que TIMU pide fuera del documento

Lo que TIMU describió en el documento 03 (2026-11-30) y no está en el [documento de
requerimientos](documento-requerimientos-funcionales.md), la fuente de verdad de lo que hay que
construir junto con lo que TIMU responde a nuestras preguntas. El usuario decidió el 2026-12-01 **hacerlo sin costo**, y así se le dijo a TIMU ese día.

**Las reglas**, las mismas que se le dijeron a TIMU:

1. **No se construye nada sin acordar antes, por escrito, qué incluye su primera versión.** Sin costo no
   es sin alcance.
2. **Va después de lo que pide el documento de requerimientos.** No hay fechas.
3. El orden lo da TIMU (pregunta 57 de la [lista](auditoria-requisitos/preguntas-para-timu.md)).

Cuando uno se acuerde: se escribe aquí qué incluye, entra como unidad en el [plan de
arreglos](auditoria-requisitos/plan-de-arreglos.md) y sus pruebas llevan su ID. Los ID son `AD-01`: la
[guarda de la auditoría](../backend/tests/test_requisitos.py) no los confunde con los suyos, y por eso
**tampoco los vigila**; cómo se vigila se decide con el primero que se construya.

Este documento no describe la operación interna de TIMU, porque el repositorio es público: eso está en
la transcripción, en `entregas-timu/recibidos/`. Los apartados se citan como `doc. 03, I.2`.

## Los procesos

| ID | Proceso | Doc. 03 | Qué hay hoy | Qué falta acordar | Se apoya en |
| --- | --- | --- | --- | --- | --- |
| AD-01 | Reembolsos: autorización con código, documentos, cálculo, recibo, plazos y pago | I.2, III.7 | Nada. La remisión a una aliada se parece en el código, pero es otra cosa | Todo, y quién califica según dónde vive (53) | B1, B2, B4 |
| AD-02 | Servicios particulares y sus listas de precios | I.1.1, II.3, III.12 | Solo se agenda con una afiliación vigente (`elegibilidad`, `servicios/service.py`), y los tipos de servicio no tienen precio | Si el particular tiene ficha, quién fija los precios, y si cada plan tiene su lista (Colita Feliz no se nombra). La respuesta 48 (2026-12-02) le da un uso más: el afiliado que espera a que vuelva su cobertura puede pedir el servicio como particular y pagarlo | B1 |
| AD-03 | Cartera de servicios particulares, separada de las mensualidades | I.1.9, I.4, III.6 | La cartera es solo de cuotas | Estados y recordatorios. Quién cobra lo dijo la respuesta 51 (2026-12-02): una persona de Administración registra las deudas de servicios y las cobra por WhatsApp, y otra recibe los pagos que llegan por WhatsApp | B1, B5, AD-02 |
| AD-04 | Inventario de vacunas y medicamentos, con mínimos | I.3, III.8 | Nada | Si la aplicación de un preventivo descuenta sola | AD-07 |
| AD-05 | Facturas y pagos a IPS aliadas y proveedores | I.5, III.9 | La liquidación de aliadas por periodo, sin facturas ni pagos | Si la liquidación es la factura, y quién marca el pago | B4 |
| AD-06 | Directorios de especialistas y de proveedores | II.1, II.2, III.12 | Solo las clínicas aliadas | Qué datos, y si la familia ve alguno | — |
| AD-07 | Novedades de la ruta y su reporte consolidado: efectivo, saldos, exámenes por recoger | I.1.7, III.4 | Lo hecho, lo no hecho con su motivo, la nota de cada parada y los pendientes | Quién lo revisa. Lo llena quien hace la ruta, el auxiliar veterinario o el médico (respuesta 50, 2026-12-02) | B3, B5 |
| AD-08 | Tablero mensual: lo contable, el costo de adquisición, ferias, alianzas y marca | I.8, III.11 | Los indicadores de la Sección 8 | Qué sale de la plataforma y qué se escribe a mano | B5 |
| AD-09 | Registro de retirados y fallecidos para consultar | II.4, III.13 | La baja con su motivo en texto | Los motivos cerrados (55). El estado «Retirado» sí está en el documento (6.23-05) | — |
| AD-10 | Segunda revisión de cada afiliación antes de activarla | I.1.3 | La afiliación en línea se activa sola (6.12) | Si la quieren (52). **Cambiaría 6.12, que sí está en el documento** | B3 |

**Fuera, por ahora:** la facturación electrónica de Alegra y la contabilidad. A TIMU se le dijo que
entendimos que siguen como están, y que si quieren conectarlas o moverlas se define con la pregunta 56.

## Las bases que comparten

Conviene hacerlas una vez y antes: varias cosas del documento de requerimientos también las necesitan.

| Base | Qué es | Quién más la necesita |
| --- | --- | --- |
| B1 | **Precio por servicio y por plan** | El valor en la confirmación de una cita (6.5-13) y el valor de un pendiente (6.6-03) |
| B2 | **Calendario de días hábiles con los festivos de Colombia** | La espera al reactivar (6.2-06, 6.23-08) |
| B3 | **Los perfiles de la organización real** | 12-07 y 12-09, y todo lo que asigna trabajo |
| B4 | **Documentos y soportes de un trámite** | Los adjuntos de hoy son de la historia clínica y de la familia |
| B5 | **Pagos que no son de una cuota** (efectivo en ruta, abonos, saldos) | Hoy un pago se aplica a cuotas de un contrato (`aplicar_pago`, `cartera/service.py`) |
