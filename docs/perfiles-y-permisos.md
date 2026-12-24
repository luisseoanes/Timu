# Perfiles y permisos

Qué hace cada perfil y qué ve, según la [Sección 12 del documento de
requerimientos](documento-requerimientos-funcionales.md): «Cada perfil deberá contar con permisos
diferenciados de acuerdo con sus funciones». Decidido con el usuario el 2026-11-19: **cada perfil hace
lo suyo y nada más**, cerrado en la API y en la base, no solo ocultando el menú. Cuando TIMU dé su
opinión se verá qué se junta; de inicio queda así.

> **Unidad 59, hecha.** TIMU describió su organización (documento 03, y las [respuestas 50 y
> 51](auditoria-requisitos/respuestas-de-timu.md#respuestas-47-a-51-recibidas-el-2026-12-02) del
> 2026-12-02). El 2026-12-08, Operaciones pasó a llamarse Administración, que lleva la cartera, el
> cobro, los estados de los afiliados y el registro de retirados y fallecidos, y llegó el auxiliar
> veterinario, que sale a la ruta y aplica vacunas y desparasitantes. El 2026-12-09, **una persona
> puede tener varios perfiles** (tres comparten Administración y llevan además otra función cada
> una): abajo, «Una persona con varios perfiles». La contabilidad sigue fuera de la plataforma. 12-09
> cumple desde el 2026-12-09.

**Nombres** (unidad 59): `administracion` es la Administración de TIMU, que hasta el 2026-12-08 se
llamaba Operaciones (`operaciones`); `admin` se muestra como «Administrador de la plataforma» y su
módulo como «Configuración»; `atencion_cliente`, como «Atención al Afiliado». En la documentación
anterior a esa fecha, «Administración» es casi siempre `admin` y «Operaciones» es la Administración
de hoy.

Antes de esto el equipo tenía cuatro perfiles que leían casi todo (cada endpoint de lectura admitía a
`admin`, `comercial`, `operaciones` y `medico`), y solo las escrituras iban por perfil.

## Los perfiles

| Perfil | Código | Para qué (requisitos) |
| --- | --- | --- |
| Administrador de la plataforma | `admin` | Configura la plataforma: usuarios, planes, reglas, catálogos, plantillas de WhatsApp, IA y Datos de TIMU (12, 6.3, 6.5, 6.11, 6.19, 7, 11). **No ve nada operativo.** |
| Gerencia | `gerencia` | Mide: el tablero de la Sección 8, los exportables, los reportes programados, las encuestas y la liquidación de aliadas como informe (8, 6.20). Solo cifras agregadas; ninguna ficha. |
| Comercial | `comercial` | Capta, afilia y renueva: interesados y conversaciones, afiliación asistida, renovaciones, campañas y segmentos (6.4, 6.11, 6.12, 6.16, 6.18). |
| Atención al Afiliado | `atencion_cliente` | La familia afiliada en su día a día: ficha (con sus documentos, contactos y portal), el contrato y el estado de cuenta para informarle (sin cobrar), solicitudes y pendientes por autorizar, autorizaciones preventivas, remisiones a aliadas, encuestas con novedad (6.1, 6.3, 6.5, 6.6, 6.9, 6.20, 6.21, 6.22). |
| Administración | `administracion` | La cartera y el cobro: pagos, devoluciones, la pasarela, el cambio de plan y el cobro por WhatsApp; los estados de la afiliación y las bajas de familias y peludos (retirados y fallecidos); agenda y rutas: franjas, programación de lo autorizado, rutas, red de aliadas y su liquidación (6.2, 6.3, 6.5, 6.7, 6.8, 6.22, 6.23). Hasta el 2026-12-08 se llamaba Operaciones (`operaciones`), y la cartera era de Atención: en TIMU, Administración organiza las rutas, factura, cobra y lleva los estados (respuesta 51; documento 03, I.1.4 a I.1.11; unidad 59). |
| Personal médico | `medico` | Atiende: su ruta y sus servicios, historia clínica, atención virtual, validación profesional, pendientes de una atención, aplicación de preventivos (6.5, 6.6, 6.8, 6.14, 6.17). |
| Auxiliar veterinario | `auxiliar` | Sale a la ruta: recorre la suya, atiende sus vacunas y desparasitaciones, las aplica y lo registra en el carné; sin historia clínica, consultas ni validación profesional (6.7, 6.8, 6.15; respuesta 50, unidad 59). |
| Familia | `familia` | Su portal (Sección 14). Sin cambios. |
| Clínica aliada | `aliada` | Valida sus remisiones y reporta la atención (6.22). Su usuario lo crea el Administrador, que de la red solo ve los nombres, y deja de entrar cuando Administración elimina el aliado (2026-12-24). |

## Qué ve cada perfil del equipo

| Módulo | Administrador de la plataforma | Gerencia | Comercial | Atención | Administración | Médico | Auxiliar |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Inicio | estado de la configuración | tablero (Sección 8) y reportes | embudo y renovaciones | autorizaciones y novedades | la mora y la operación del día, y su tablero | su jornada | su jornada |
| Familias | — | — | para afiliar y renovar | ficha completa, sin historia clínica ni cobro | la cartera, el estado, las bajas y los datos de la visita | — | — |
| Cartera | — | — | renovaciones | en lectura | ✓, con la pasarela de pagos | — | — |
| Servicios | — | — | — | solicitudes y pendientes | agenda y franjas | los suyos | los suyos (preventivos) |
| Rutas | — | — | — | — | las planea; no las recorre | la suya | la suya |
| Preventivos | — | — | — | autorizaciones | agendar en ruta | aplicar | aplicar |
| Clínica | — | — | — | — | — | ✓, con las respuestas aprobadas | — |
| Tareas | — | — | área comercial | área servicio al cliente | áreas operaciones y cartera | área médico | — |
| Comercial | — | — | ✓ | — | — | — | — |
| Campañas y segmentos | — | — | ✓ | — | — | — | — |
| Mensajes y bajas de WhatsApp | — | — | ✓ (da de baja) | ✓ (y quita la baja) | ✓ (cobra; ve las bajas) | — | — |
| Encuestas | configuración | análisis: satisfacción del mes y todas las respuestas | — | respuestas con novedad (entra en las de 3 o menos) | — | — | — |
| Aliadas | — | liquidación (informe) | — | remisiones | clínicas, convenios y liquidación | — | — |
| Configuración | ✓, con plantillas de WhatsApp y supresión de datos | — | — | — | — | — | — |

Decisiones del 2026-11-19, a pregunta del usuario:

- **El Administrador no ve nada operativo**: ni familias, ni cartera, ni historia clínica.
- **Cartera pasa de Comercial a Atención al Afiliado**; Comercial conserva las renovaciones (6.4).
  Desde el 2026-12-08 es de Administración (abajo).
- **La liquidación de aliadas es de Administración**; Gerencia la ve como informe.
- **Las remisiones las emite y anula Atención al Afiliado**: la remisión depende del estado de pago
  (6.22), que es de Cartera.
- **Las plantillas de WhatsApp las registra el Administrador** (6.19); Comercial las elige al
  crear una campaña.
- **Las respuestas de la atención virtual las aprueba el médico** (6.17: «aprobadas por el equipo
  médico»).
- **La supresión de datos (Ley 1581) la hace el Administrador sin ver la ficha**: busca por documento,
  ve solo el nombre del titular y confirma en rojo. Con un contrato vigente no se ofrece: la base no lo
  deja anonimizar y el contrato lo cancela antes Atención al Afiliado.
- **Los usuarios se vuelven a sembrar** con los perfiles nuevos (`datos_demo`).
- **Quitar una baja de WhatsApp lo hace Atención al Afiliado**, a pedido de la familia; Comercial da de
  baja pero no reactiva. Por eso Mensajes (los mensajes y las bajas) sale de Campañas a un módulo propio
  para Comercial y Atención.
- **El Inicio de Comercial, Atención al Afiliado y Administración es la línea de hoy de cada uno**: lo
  vencido, Hoy y lo que viene, con solo su trabajo, una sola acción verde y encima sus cifras del mes
  (la composición del Inicio de `R2-PAN-04`). La agenda de servicios solo entra en la de Administración.
  Gerencia conserva el tablero de la Sección 8 y el médico su jornada.
- **Las cifras de cada perfil, por función** (decidido el mismo día): Comercial, vigentes y
  afiliaciones con sus retiros (6.4, 6.12); Atención, recaudo, mora y satisfacción (6.2, 6.9, 6.20);
  Administración, rutas, satisfacción y servicios completados (6.7, 6.8). La API solo les sirve esas
  (`INDICADORES_POR_ROL` en `dashboard/service.py`); los exportables y los filtros siguen siendo de
  Gerencia.
- **El carnet de vacunas (6.15) lo ven Atención al Afiliado y el médico** (2026-11-20): Atención lo emite
  a la familia y el médico lo consulta; Administración agenda desde la bandeja de preventivos, que ya le
  dice qué toca. La historia clínica sigue siendo solo del médico: la ficha de la mascota solo
  enlaza a lo que el perfil puede abrir.
- **El Inicio del Administrador dice lo que falta configurar**: lo que impide que algo funcione
  (plantillas de WhatsApp que envía la plataforma o citan las reglas y no están aprobadas en el
  catálogo, con lo que deja de salir sin cada una; Datos de TIMU incompletos; usuarios inactivos),
  cada fila con su pestaña. Las acciones van todas iguales, sin verde (2026-11-20); la plantilla que no
  está registrada se registra desde ahí, con su código y su nombre ya puestos.

Decisiones de la unidad 59 (2026-12-08, propuestas al usuario y confirmadas):

- **Operaciones pasa a ser Administración**, y recibe de Atención la cartera, el cobro (también el
  de WhatsApp), el cambio de plan, el estado de la afiliación, las bajas de familias y peludos y la
  cancelación del contrato (respuesta 51; documento 03, I.1.4 a I.1.11). Atención sigue leyendo el
  contrato y el estado de cuenta, para informar a la familia.
- **El perfil `admin` sigue configurando y no ve nada operativo**; se muestra como «Administrador de
  la plataforma» y su módulo como «Configuración», para no chocar con Administración.
- **El auxiliar veterinario** (respuesta 50): recorre su ruta, atiende y aplica vacunas y
  desparasitantes y lo registra en el carné; el médico hace además lo suyo. Administración planea
  las rutas y ya no las recorre. Su Inicio es su jornada, sin consultas por firmar ni tareas (no
  tiene bandeja de tareas). La toma de muestras queda fuera: no tiene dónde registrarse, ni para el
  médico.
- **Las remisiones siguen en Atención**, y las tareas de cartera (mora, congelamiento) van a
  Administración. Administración ve las bajas de WhatsApp, pero darlas y quitarlas sigue en Comercial
  y Atención.

## Una persona con varios perfiles

Decidido con el usuario el 2026-12-08 y el 2026-12-09 (unidad 59, 12-09; respuesta 51: tres personas
llevan Administración y además otra función cada una):

- **Tiene la unión de sus perfiles**, no un perfil activo que se cambia. `usuarios.perfiles` guarda
  todos; `rol` es el principal, que abre su pestaña del Inicio y su barra del celular. La base exige
  el principal entre ellos, sin repetidos, y que el Administrador de la plataforma, la familia y la
  aliada vayan solos: el primero no ve nada operativo, y las otras dos solo sus filas.
- **Se cumple en las tres capas**: la base da la unión (`app_roles()`, [persistencia](backend/persistencia.md)),
  `requiere` deja pasar con cualquiera de ellos, y el panel muestra lo de todos (`tienePerfil`).
  Autorizar con el principal (`usuario.rol`) lo vigila
  `test_los_permisos_miran_todos_los_perfiles_y_no_solo_el_principal`.
- **Lo que se filtra por fila** usa también todos: las tareas de sus áreas, las cifras de cada
  perfil, y «solo lo suyo» de quien sale a campo, que se aplica salvo que lleve otro perfil que esa
  ruta admita y no salga a campo (abajo).
- **En Usuarios**, la fila dice el principal y los demás, y «Cambiar perfiles» abre una ventana con
  una casilla por perfil y cuál es el principal. Cambiarlos cierra sus sesiones.
- **Su Inicio** tiene una pestaña por perfil, abierta en el principal (`?perfil=`), y quien lleva
  Administración tiene además la pestaña «Tablero», con sus cifras, sin exportar ni reportes, que
  siguen siendo de Gerencia.
- **Los usuarios de demostración** son como las personas de TIMU: `comercial@timu.co` lleva Comercial
  y Administración, `atencion@timu.co` Atención y Administración, y `administracion@timu.co`
  Administración sola ([datos de demostración](datos-de-demostracion.md)).

## Quién confirma una cita

La familia, con el botón del mensaje o en el portal. Si responde por otro medio, la registran Atención
al Afiliado o Administración en la ficha del servicio, y las mismas escriben las indicaciones (unidad
9b). La tarea de lo que sigue sin confirmar es de Atención.

## Lo que se filtra por fila

Además de qué rutas puede llamar cada perfil:

- **Médico y auxiliar** (quien sale a campo, `PERFILES_DE_CAMPO`): los servicios cuyo
  `profesional_id` es él y las rutas cuyo `responsable_id` es él. El médico lee la historia clínica
  de cualquier mascota: la atención virtual necesita los antecedentes de quien escribe (6.17). El
  auxiliar solo atiende lo preventivo (`MODALIDADES_DEL_AUXILIAR`): una consulta a su nombre no la
  puede empezar ni completar, y al planear las rutas una consulta solo va a la de un médico.
  **Con otro perfil** (12-09, unidad 59): el filtro se aplica salvo que la persona lleve otro perfil
  que esa misma ruta admita y que no salga a campo (`solo_lo_suyo` en `app/api/deps.py`). Un médico
  que lleva Administración ve la agenda y todas las rutas, y recorre y completa solo lo suyo.
- **Tareas**: cada perfil ve las de su área (`comercial` → Comercial; `servicio_cliente` → Atención
  al Afiliado; `operaciones` y `cartera` → Administración, que recibe las de mora y congelamiento que
  crean las reglas; `medico` → Médico).
  Una persona con varios perfiles ve las áreas de todos (`areas_de`), y las cifras del Inicio, las
  de todos (`de_su_funcion`). Una tarea solo se asigna a quien ve su área. Guarda quién la pidió (o qué regla la creó) y lo dice en
  la bandeja; quien la pide a otra área la sigue en «Pedidas por mí», sin trabajarla (2026-11-20).

## Pantallas que cruzan dominios

| Pantalla | Cómo cambia |
| --- | --- |
| Ficha de familia | Atención: todas las pestañas; edita el titular, los contactos, los datos y la foto de los peludos y los documentos, y habilita el portal. Administración: datos, mascotas, cartera, servicios, comunicaciones e historial; cobra, cambia el plan, el estado y da de baja a la familia o a un peludo. Comercial: datos, mascotas, cartera (contrato y renovación) e historial; edita el titular y agrega peludos. |
| La línea de la familia | Solo las estaciones del perfil: cuotas para Comercial, Atención y Administración (solo Administración las cobra), servicios y preventivos para Atención y Administración. |
| Inicio | Uno por perfil; con varios, una pestaña por perfil y, con Administración, su tablero. |
| Buscador de la barra | Solo para quien tiene Familias. |
| Configuración (antes Administración) | Pierde «Reportes y pasarela»: los reportes van al Inicio de Gerencia y la pasarela a Cartera. Gana «Plantillas de WhatsApp» y «Supresión de datos». |
| Campañas | Pierde «Encuestas» (a Atención y Gerencia) y «Plantillas de WhatsApp» (a Administración). |

## Cómo se hace cumplir

- **API**: cada ruta declara sus perfiles con `requiere(...)`. `tests/test_permisos.py` compara la
  matriz real con la esperada, ruta por ruta (`MATRIZ`): un perfil de más o de menos falla.
- **Base**: la matriz de RLS (`app/core/permisos_db.py`) da a cada perfil solo las tablas que tocan sus
  rutas, derivada con `TIMU_REGISTRO_ACCESOS`, y una migración congela sus políticas.
- **Panel**: el menú, las pestañas y las acciones salen de `lib/permisos.ts`, el mismo mapa que la API.

## Cómo se añade un perfil

Lo que tocó el auxiliar veterinario (unidad 59, migración 0081). Las guardas fallan si falta casi
todo; lo que no vigila ninguna va en cursiva.

| Dónde | Qué |
| --- | --- |
| `app/core/enums.py` | El valor en `Rol`, en el orden en que la migración lo añade (`ADD VALUE ... AFTER`). |
| `app/core/permisos_db.py` y su migración | Su fila en `PERMISOS` y su condición de `sesiones` en `CONDICIONES`, con la receta de [persistencia](backend/persistencia.md). |
| Routers y `app/api/deps.py` | Sus rutas en `requiere(...)`, y `INTERNOS` si es del equipo. |
| `tests/test_permisos.py` | Una letra en `_LETRAS` y en cada ruta de `MATRIZ`. |
| `tests/conftest.py` y `scripts/datos_demo.py` | *Al final* de `PREFERENCIA_EQUIPO` y de `PREFERENCIA`, y su usuario de demostración en `EQUIPO`. |
| `frontend/src/lib/permisos.ts` | `NOMBRE_ROL`, `PERFILES_EQUIPO` y sus acciones en `PERMISOS`; *`PRINCIPALES`* en `AppLayout.tsx` y *su Inicio* en `DashboardPage.tsx`. |
| `e2e-stack/` | Su sesión en `sesiones.ts`, y su Inicio (y lo que use) en el barrido de `responsive.spec.ts`. |
| Esta página y la auditoría | Su fila arriba, su columna en «Qué ve cada perfil» y la fila de 12-xx que lo cuente. |
