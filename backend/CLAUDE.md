# CLAUDE.md — backend

Reglas del backend (FastAPI, SQLAlchemy, Celery), una línea cada una. Lo transversal —comandos,
stack con un solo comando, invariante del CI, commits— está en el [`CLAUDE.md` de la raíz](../CLAUDE.md).
El porqué y el detalle de cada regla: [arquitectura](../docs/backend/arquitectura.md),
[persistencia](../docs/backend/persistencia.md) y [pruebas](../docs/backend/pruebas.md); si una
regla cambia, cambia aquí y allí a la vez. Las rutas son relativas a `backend/`.

## Arquitectura

Un directorio por dominio en `app/modules/<dominio>/`: `models.py` · `schemas.py` · `service.py`
(lógica y consultas) · `router.py` (HTTP). `app/modules/familias/` es la referencia del patrón. Las
capas y la prohibición de ciclos entre dominios están en
[`docs/estandares-calidad.md`](../docs/estandares-calidad.md); las vigila `tests/test_arquitectura.py`,
que además exige los imports de `app` en la cabecera (ninguno dentro de una función; los de terceros
pesados, como `ortools`, sí). Lo HTTP que conoce dominios vive en `app/api/` (`deps.py`, `salud.py`);
los registros que agregan dominios (`app/models.py`, `app/transiciones.py`), en `app/`.

- **`app/models.py` es el registro único de modelos**: lo que no se importa ahí no llega a las migraciones.
- **El esquema se aplica con `alembic upgrade head`**, nunca con `create_all`.
- **Un modelo nuevo llega con su migración**; índices y restricciones con `CONVENCION_NOMBRES`
  (`app/core/database.py`). `tests/test_migraciones.py` compara el resultado con los metadatos.
- **Los servicios son síncronos** (`Session`): el router los llama con `await db.run_sync(...)` y una
  tarea de Celery dentro de `with sesion_worker() as db:` (nunca `asyncio.run()` en una tarea).
- **La transacción la cierra `get_db`**: los servicios hacen `flush()`, nunca `commit()`.
- **Autorización con `requiere`** (`app/api/deps.py`): ningún endpoint queda abierto por omisión; uno
  público declara `Depends(publico)`. Lo vigila `tests/test_permisos.py` (Sección 11). Una ruta
  nueva entra ahí con sus perfiles en `MATRIZ` (las letras), o en `PUBLICAS_ESPERADAS`.
- **Enums de dominio en `app/core/enums.py`** (`StrEnum`); la columna es `EnumDb(Clase)`.
- **Los estados de servicio pasan por `servicios/state_machine.py`** (`aplicar()`): nadie reimplementa
  el grafo ni asigna `servicio.estado` a mano; `aplicar` valida y publica el evento (6.10).
- **Una arista que solo hace una acción propia (programar, autorizar, rechazar) se cierra en
  `POST /estado`** (`CON_SU_ACCION`, `A_LA_AGENDA` en `servicios/router.py`), con su prueba. El grafo
  la permite y el atajo no debe.
- **Lo programado son dos estados**, `agendado` y `confirmado`, y se consulta con `PROGRAMADOS`
  (`app/core/enums.py`), también en una función SQL. La 9a encontró siete sitios que olvidaban uno.
- **Los listados devuelven `Page[T]`** (`app/schemas/common.py`), con filtros combinables.
- **Los schemas de lectura no revalidan formatos** (`EmailStr`, `DocumentoCO`, `TelefonoCO` son `str`
  al leer); se valida al escribir. Referencia: `FamiliaRead` y `UsuarioRead`.
- **Un tope de Pydantic (`max_length`, `pattern`) va sobre el `str` de un opcional**: sobre
  `str | None` falla con `None` y da 500 (`planes/router.py`, `Texto2000`).
- **El mensaje de un validador de Pydantic lo lee quien llena el formulario** (`_mensaje`,
  `app/core/errores.py`): en español, con tildes y diciendo qué dato es. La 422 trae la ruta de cada
  campo (`errores[].campo`), con la que el panel lo marca.
- **Un PATCH con `exclude_unset` recibe también los `null` que se mandan**: un campo obligatorio no
  admite `None` en su schema (`sin_vacios`, `app/schemas/cambios.py`) o el servicio lo ignora; si no,
  Python da 500 o la base un 409 que dice «ya existe» (`editar_plantilla`).
- **Toda consulta pasa por `restringir()`** (`app/core/scope.py`) con un `Alcance`; cada modelo
  visible desde el portal declara `__columna_familia__`. Se falla cerrado.
- **Ningún `tarea.delay()` dentro de una transacción**: se publica con `app.core.outbox.publicar()`,
  el manejador va en `app/workers/tasks/<dominio>.py` con `@al_ocurrir`, y el nombre se declara con
  `declarar_evento` en el dominio que publica. Un evento que agota `MAX_INTENTOS` queda como
  `outbox.abandonado`. Lo que no admite procesarse a la vez ni desordenado (el webhook de
  WhatsApp) se declara `en_orden=True`: lo despacha `outbox.drenar_en_orden`, de uno en uno.
- **Una plantilla de WhatsApp que envía el código se declara** con `declarar_plantilla(código, título,
  uso)` (`app/core/plantillas.py`) en el dominio que la envía, nunca escrita a mano en
  `encolar_plantilla`: así el Inicio del administrador dice cuáles faltan y qué deja de salir. Su texto no
  empieza ni termina en una variable, porque Meta la rechaza.
- **Ningún dominio orquesta lo que no es suyo**: `familias` es la ficha; la baja, las altas y bajas de
  mascotas y la anonimización las orquesta `afiliaciones/ciclo.py`; la vida del contrato es de
  `cartera/contratos.py`.
- **Un schema que leen dos routers va en `<dominio>/schemas.py`**, con sus `Literal` (al revés se
  cierra un import circular).
- **Inyecciones entre dominios**: el de abajo no importa al de arriba; el de arriba le conecta su
  función al importarse (`conectar_*`), y sin conectar falla. Cuáles hay y qué hace cada una, en
  [arquitectura](../docs/backend/arquitectura.md); una nueva se añade allí.
- **Cada `turno.decir` del bot es un mensaje de WhatsApp** (cuenta en 360dialog y en las pruebas de
  orden): lo que va junto se une en un solo `decir`.
- **Lo que se le dice a la familia de la atención en casa sale de `catalogos.atencion_en_casa_de`**
  (portal, web pública y bot), con la ciudad de la clínica que el llamador lee de `institucional`
  (catalogos no puede: cerraría un ciclo), y en el contrato, de `servicios.donde_se_atiende`, que la usa y
  añade dónde es la consulta: nunca escrito en el panel ni en un documento.
- **El cupo del plan se cuenta por beneficio, nunca por tipo de servicio**: el tipo dice cuál gasta
  (`TipoServicioCatalogo.beneficio_codigo`), y la consulta médica la gastan tres (unidad 72b). **Y en el mes o
  el año de la fecha de la cita, no en el de hoy**: solo lo cuenta `servicios/cobertura.py` (unidad 13).
  Quien va a gastarlo toma antes el turno del peludo (`cobertura.tomar_turno`), y después bloquea lo demás.
  Todo lo de la cobertura, en [`docs/cobertura.md`](../docs/cobertura.md), que cambia con ella.
- **La carencia cuenta desde `AfiliacionMascota.afiliado_desde`**, nunca desde `created_at`. Quien cree una línea
  por fuera de `cartera/contratos.py` (una importación, la unidad 60) la pone. No se carga ningún valor hasta
  cerrar la 14 y la 60 (unidad 13, parte 3).
- **Un plan sin beneficios no cubre nada ni se vende**: `planes.crear` lo deja inactivo. Una prueba que crea un
  plan le pone los suyos, y `fabricas.plan` da todos sin tope si no se dice nada (con `[]`, ninguno).
- **La fecha de un servicio de una clínica aliada es la de emitir su remisión** (con ella se cuenta el cupo),
  no la de una cita. Lo que lea `programado_para` como agenda deja fuera `TipoServicio.ALIADA` o usa la
  remisión (`vence_en`, `fecha_atencion`). Salía vencido al día siguiente en cuatro sitios (unidad 72b).
- **Todo motivo de `servicios.elegibilidad` lleva su texto para la familia** (`Motivo(equipo, familia)`),
  y se mantiene al día con el del equipo. El portal se lo muestra a la familia, y una regla que impide
  agendar pide «Lo que ve la familia». **Si depende de la fecha, dice de qué (`por_fecha`) y desde qué día ya
  no lo impide (`desde`)**, porque el portal y el panel abren ahí el calendario. Sin él, dan por hecho que
  ninguna fecha lo arregla (unidad 13).
- **Un texto que promete algo entra en el registro de promesas** (`tests/promesas.py`), venga del panel,
  del portal, del bot, de una plantilla, de un correo, de un PDF o de la API, con su veredicto. Uno
  verdadero nombra su prueba, y uno falso o pendiente, su fila del inventario y su unidad
  (`test_promesas.py`).
- **Una cadena que le llega a la familia no nombra un perfil del equipo** (bot, portal, registro en línea,
  sus enlaces, el contrato): «el equipo de TIMU» o «TIMU» (2026-12-17). Un fichero nuevo que le escribe
  va en `FICHEROS_PY` de `tests/test_textos_de_la_familia.py`.
- **Un aviso que se marca al encolar guarda su mensaje y escucha `mensaje.no_salio`**, que quita la marca
  y, si su proceso lo reintenta, lo vuelve a avisar hasta `comunicaciones.TOPE_AVISOS` (IB-40, como el
  preventivo, la encuesta, la parada y la mora, con el detalle en [arquitectura](../docs/backend/arquitectura.md)).
- **La traza de mensajes tapa los tokens de un solo uso** (`MensajeRead`); un script que necesite uno
  lo lee de la base con `sesion_worker`.
- **Cada evento de reglas declara lo que da y lo que admite**: su contexto es una dataclass en
  `reglas/contextos.py` (quien evalúa la construye: `reglas.evaluar(db, CarteraAlerta(...))`) y sus
  acciones, en `reglas/acciones.py`; un campo, estado o evento nuevo lleva además su nombre en
  `_CAMPOS`, `_VALORES` o `_NOMBRES_EVENTOS` de `motor.py` (lo exige `test_reglas.py`).
- **Cambiar una regla de `reglas/datos.py` no cambia las ya sembradas** (`sembrar` solo crea las que
  faltan): donde ya existen hace falta una migración de datos que no pise lo que editó Administración.
- **Cambiar las variables de una plantilla que envía el código** rompe el envío donde ya está sembrada
  (`encolar_plantilla` exige el mismo número): una migración cambia solo las que conservan el texto de
  `datos_demo` (patrón de la 0074) y deja las que editó Administración.
- **Las cadenas que la API devuelve para mostrarse llevan tildes**; los docstrings y comentarios, no.
  Los mensajes de error aún no las llevan (deuda, no norma).
- **Un tercero con efectos (cobrar, enviar) se llama fuera de la transacción del lote**
  (`cartera.pasarela.cobrar_recurrentes`); los procesos diarios aíslan cada registro en un savepoint.
- **Los campos JSON usan `JSONTipo`**, nunca el `JSON` de SQLAlchemy.
- **La sesión son dos cookies httpOnly** (acceso corto con `sid`; renovación opaca que rota y solo
  viaja a `/api/v1/auth`); reusar una rotada cierra todas las sesiones del usuario.
- **Tokens con PyJWT y algoritmo explícito**; nunca `python-jose`.
- **OR-Tools solo en `requirements-worker.txt`** y solo desde el worker (`app/integrations/routing.py`).
- **Registros con `structlog`** y `X-Request-ID`; Sentry solo con `SENTRY_DSN`.
- **Adjuntos por `app/integrations/storage.py`** (S3), siempre con `url_firmada()`.
- **Los PDF usan `app/core/marca_pdf.py`** (`PdfMarca` y sus piezas) y dicen las cosas en palabras.
- **Un dato del equipo que la familia ve en el portal se guarda como constancia en la fila**
  (`aplicado_por_nombre`): RLS no le deja leer `usuarios`.
- **Webhooks públicos validados por cabecera secreta (WhatsApp por 360dialog, que no firma a un
  cliente directo) o firma HMAC (pasarela)**, nunca por JWT: responden 200 enseguida y encolan.
  `@pasarela.al_aprobar(PREFIJO)` se registra al importar su módulo, que tiene que importarse en
  la API y en el worker.
- **Celery**: `worker` ejecuta y `beat` programa (`celery_app.py`, zona `America/Bogota`); las tareas
  llevan nombre explícito (`cartera.revisar_mora`).
- **Configuración** con `Settings` (`pydantic-settings`): `DATABASE_URL` y `DATABASE_URL_PROPIETARIO`
  salen de `POSTGRES_*` y `APP_DB_PASSWORD`; los `*_OVERRIDE` las sustituyen.
- **Un valor de `.env.example` que solo vale en local** (token, número ficticio) se rechaza desplegado
  en `Settings._validar_ambiente`, con su caso en `test_produccion_con_valores_inseguros_no_arranca`.

## Persistencia: la base garantiza, Python explica

Toda regla que PostgreSQL puede hacer cumplir se hace cumplir en PostgreSQL; Python valida antes
para dar el mensaje. Una regla nueva entra aquí en una línea y con su detalle en
[persistencia](../docs/backend/persistencia.md).

- **Dos roles**: `timu` (dueño, solo Alembic e `inicializar`) y `timu_app` (API, workers, scripts y
  pruebas). API, worker y suite se niegan a arrancar con superusuario o `BYPASSRLS`.
- **Cada transacción lleva su contexto** (`ContextoDb` en `session.info`, fijado con `set_config`
  local): `get_db` empieza en `publico`, `get_current_user` pasa al usuario; `sesion_worker` y los
  scripts usan `SISTEMA`; a mitad de transacción, `fijar_contexto`.
- **Todo conjunto cerrado es un enum de PostgreSQL** (`EnumDb`); cambiar sus valores exige migración a
  mano. Guardas: `test_cada_enum_del_modelo_coincide_con_el_de_la_base` y
  `test_ningun_conjunto_cerrado_queda_como_texto_libre` (`_ABIERTAS`). Ordenar o comparar un enum como
  texto lleva `cast(col, String)`; un `CHECK` con un valor recién añadido compara `estado::text`.
- **Toda referencia a un catálogo es una clave foránea** (`onupdate="CASCADE"`); las ciudades por su
  nombre canónico con tildes («Bogotá», `catalogos.ciudad_valida`). Guarda:
  `test_toda_referencia_a_un_catalogo_tiene_llave_foranea` (`_REFERENCIAS_SIN_LLAVE`).
- **Las invariantes de fila son `__checks__` y las de «solo uno», `__unicos__`** en el modelo; su
  migración se escribe a mano, comprobando antes los datos. Guarda:
  `test_cada_check_y_cada_unico_del_modelo_estan_en_la_base`. Teléfonos en E.164 (`normalizar_telefono`).
- **Dos filas iguales cuyas fechas se cruzan las impide un `EXCLUDE`** (`ex_convenios_aliadas_sin_repetir`,
  0110). El autogenerate no lo ve y su guarda es la prueba que intenta insertar la segunda.
- **Los cambios de estado los valida la base** (`app/transiciones.py`, tabla `transiciones_estado`,
  trigger `validar_transicion`): una transición nueva lleva su migración. Guarda:
  `test_los_grafos_de_la_base_son_los_del_codigo`.
- **La auditoría la escribe la base** (`Auditable`, trigger `tr_<tabla>_auditoria`); lo de
  `INMUTABLES` no cambia. Guarda: `test_cada_tabla_auditable_e_inmutable_tiene_su_trigger`.
- **La historia de estados del servicio la escribe la base** (`tr_servicios_estado`, tabla
  `historial_estados_servicio`): un indicador lee de ahí, no del JSON de la auditoría.
- **Nada de negocio se borra**: `DELETE` solo en `BORRABLES`; una baja es un estado o una marca. El
  único borrado es `anonimizar_familia()` (Ley 1581). Guardas: `test_anonimizar_no_deja_datos_personales`
  (`CONSERVAN_DATOS`) y `test_la_aplicacion_solo_borra_estado_tecnico`.
- **Lo que ve y escribe cada perfil lo decide la base (RLS)**, generado de `app/core/permisos_db.py`
  (`PERMISOS`, `CONDICIONES`, `CATALOGOS`). Una ruta nueva, o que toque otra tabla, actualiza la matriz
  y escribe la migración que congela sus políticas (patrón de la `0026`). Para derivar lo que toca una
  ruta: `TIMU_REGISTRO_ACCESOS=<fichero> pytest` (en ese modo
  `test_pedir_asesor_con_contexto_y_el_bot_se_calla` falla siempre y no es un fallo). Guarda:
  `test_toda_tabla_tiene_rls_y_las_politicas_de_la_matriz`.
- **La migración congela solo las políticas que cambian**: `politicas()` de la matriz anterior (`git show
  HEAD:backend/app/core/permisos_db.py`) frente a la nueva da su lista `CAMBIOS` (patrón de la 0079 a la
  0081); al mover una ruta de perfil, el registro de accesos se lee por ruta, no por perfil
  ([persistencia](../docs/backend/persistencia.md)).
- **Una persona con varios perfiles tiene la unión** (`app_roles()`, `ContextoDb.ademas`); `admin`,
  `familia`, `aliada`, `sistema` y `publico` van solos (`SOLOS` en `app/core/database.py`).
- **Una lectura que la base filtra no da error: devuelve menos filas.** Vale también para un catálogo:
  un perfil sin la tabla en `PERMISOS` la lee vacía (pasó con `especies` a la aliada, a Gerencia y a
  Operaciones; `test_todo_perfil_del_equipo_lee_los_catalogos_enteros`). Una escritura que la base
  niega sí falla, con un 500. Una ruta nueva se prueba por la API con su perfil, y un efecto nuevo en
  una función compartida (cerrar la tarea en `cambiar_estado`), con cada perfil que la llama (el portal).
- **Lo que un perfil no puede leer lo termina el worker** con el evento. Lo que cancelaba la familia
  seguía en la ruta, sin error, porque su perfil no ve `paradas_ruta` (unidad 9).
- **`publico` solo ve las filas de quien declara la petición** (`acotar_publico`, `LLAVES_PUBLICAS`;
  `usuario` identifica, `autenticado` abre sesión). Lo que necesite ver lo de todos, o un perfil
  contar en una tabla que no lee, va en una función `SECURITY DEFINER` que devuelva solo eso
  (`comercial_con_menos_carga()`, `whatsapp_sin_saldo()`, `hay_clinica_aliada()`). Escribir en
  lo que no es suyo, igual, si la función comprueba ella misma cuándo vale (`cerrar_acceso_aliada()`,
  solo con el aliado ya eliminado).
- **Lo que crece se consulta por índice**: toda clave foránea con `index=True`
  (`test_toda_llave_foranea_tiene_indice`); un listado o una tarea nueva entra en
  `test_los_caminos_calientes_no_recorren_tablas_enteras` (`_LISTADOS`; los de la aliada, en
  `_LISTADOS_DE_ALIADA`; las tablas acotadas en `_ACOTADAS` y los lotes a propósito en
  `_RECORRIDOS_A_PROPOSITO`). Sin índice en `created_at`, se ordena por `id` (UUIDv7).
- **Límites y pool**: `statement_timeout` 30 s, `lock_timeout` 10 s e
  `idle_in_transaction_session_timeout` 60 s para `timu_app` (`0024`); API, worker y beat por PgBouncer
  en modo transacción; migraciones directo.
- **Toda clave primaria es UUIDv7** (`UUIDMixin`, `nuevo_id()`, `DEFAULT uuidv7()` y
  `ck_<tabla>_id_uuidv7`). Guarda: `test_toda_tabla_tiene_id_uuidv7_generado_y_exigido_por_la_base`. Lo
  imposible de adivinar (tokens, referencias de pago) usa `uuid4` o `secrets`.
- **El `default=` de una columna llega en el flush**: un objeto recién creado tiene `None` en ese campo;
  no se compara antes de guardarlo, o se le da el valor a mano (`_encolar`).

## Migraciones

```bash
# generar, tras cambiar o anadir un modelo
docker compose exec api alembic revision --autogenerate -m "descripcion"
# aplicar
docker compose exec api alembic upgrade head
# deshacer la ultima
docker compose exec api alembic downgrade -1
```

Dónde se aplica `alembic upgrade head`:

| Entorno | Cuándo |
| --- | --- |
| Desarrollo | automático: el servicio `inicializar` en cada `docker compose up`; `docker compose run --rm inicializar` si llega una migración con el stack ya arriba |
| Pruebas | automático: `tests/conftest.py` levanta el esquema con las migraciones |
| Staging (Railway) | automático: el *pre-deploy* de `api` corre `inicializar` en cada despliegue desde `main` ([despliegue de staging](../docs/despliegue-staging.md)); nunca a mano |
| Producción | como paso del despliegue, **antes** de arrancar la API, con el servicio anterior aún sirviendo |

Alembic se conecta siempre como dueño del esquema (`DATABASE_URL_PROPIETARIO`). Sin Docker
se corre desde `backend/` con el `.env` apuntando a la base; para lanzarlo contra otra
distinta, `DATABASE_URL_PROPIETARIO_OVERRIDE` la sustituye sin tocar el `.env`.

Una migración que borra o renombra columnas necesita dos despliegues si no se quiere
cortar el servicio, porque corre con la versión anterior aún sirviendo. En el primero, la columna
sale del modelo (mientras esté en él, SQLAlchemy la lee en cada consulta) y, si es obligatoria, toma
un valor por defecto en la base. En el segundo se borra (la 0108 y la 0109). La primera migración no tiene ese problema porque parte de una base vacía.

- Editar una migración ya aplicada en la base del stack no la vuelve a aplicar. Antes de editarla,
  `docker compose exec api alembic downgrade -1`.
- Una migración de datos se prueba en `tests/test_migraciones.py` con `_base_en("<revisión anterior>")`:
  se llena la base, `upgrade`, se comprueba, `downgrade` y se vuelve a comprobar (`test_0048_…`). Si
  el catálogo crea filas después de ella, también un segundo `upgrade` con esas filas (`test_0101_…`).
- Una migración que redefine una función SQL (`anonimizar_familia`) copia la versión anterior
  de la migración previa con `runpy.run_path(...)["_ANONIMIZAR"]`: el `downgrade` queda exacto.
- Columna `NOT NULL` nueva en una tabla con filas: `server_default` para rellenarlas, que **se queda hasta el
  despliegue siguiente** y lo declara el modelo (0112). La versión anterior sigue sirviendo mientras corre la
  migración y no nombra la columna, así que quitarlo en la misma hace fallar cada alta.
- Lo que corre dentro de una función plpgsql no lo ve la guarda de caminos calientes (analiza
  `SELECT f()`): dentro, filtra `auditoria` por `entidad` para usar `ix_auditoria_entidad`.
- Una política de `SELECT` no lleva `WITH CHECK`: copia el `_alterar` de la `0049`, que admite `None`.
- Un `CHECK` se crea y se borra con `op.execute(...)` (`ADD`/`DROP CONSTRAINT ck_<tabla>_<nombre>`):
  `op.create_check_constraint` y `op.drop_constraint` sin `op.f()` le añaden otra vez el prefijo.
- Alembic aplica las migraciones pendientes en una sola transacción, y PostgreSQL no deja usar un
  valor de enum en la que lo añade. Un `ADD VALUE` que use una migración posterior va en
  `op.get_context().autocommit_block()` (0089), y el valor va al final del `StrEnum`
  ([persistencia](../docs/backend/persistencia.md)).
- Un valor de enum que lee una política RLS no se puede quitar en el downgrade (rehacer el tipo
  choca con la política): `ADD VALUE IF NOT EXISTS`, y el downgrade lo deja (0072, 0073).
- Un dato que una migración mueve fuera del grafo de estados (devolver servicios a la espera, 0086)
  apaga y enciende `tr_<tabla>_transicion_estado`, porque el trigger no exime al dueño.

## Pruebas

Contra **PostgreSQL** (`docker compose up -d db-test`, puerto 5433), nunca SQLite, y con el rol
`timu_app`. Cada prueba corre en una transacción que se revierte; las marcas `unit` e `integration` las
pone `conftest.py` (`-m unit` también necesita `db-test`). Fixtures: `db` (actúa como `SISTEMA`),
`client` (empieza en `publico`), `tareas` (drena el outbox con sus manejadores reales),
`almacenamiento` (S3 en memoria), `en_worker` y `login(client, email)`. **`headers` es el equipo**: cada
petición sale con la sesión del perfil al que la ruta le toca (`equipo` da un usuario por perfil); una
prueba que mira un perfil concreto entra con el suyo (`login`), y una ruta solo del médico sobre un
servicio necesita `del_medico(db, servicio_id, medico)`. Las trampas conocidas, en
[pruebas](../docs/backend/pruebas.md); las que más se tropiezan:

- **Nunca dos `pytest` a la vez contra `db-test`**, tampoco el de un subagente (un revisor), uno
  suelto con `-k` ni uno marcado `unit` mientras otra suite corre, también en un worktree
  (`ps -eo pid,args | grep '[.]venv/bin/pytest' | grep -v 'bash -c'` antes, porque sin el último filtro
  la orden se encuentra a sí misma): el fixture `esquema` recrea el esquema al
  arrancar y la otra suite deja de valer. Con base propia, `TEST_DATABASE_URL=… pytest` en la misma
  orden, porque un `export` no pasa a la siguiente de Claude Code. La suite entera va en dos mitades con
  dos bases, en la mitad de tiempo, con `scripts/suite_en_dos.sh`.
- **Lo que cambia quién puede agendar (elegibilidad, cupo, carencia, franjas) se prueba también con
  `operacion_demo` en un stack limpio.** `pytest` no la corre, y sale con 1 si se queda corta. El
  2026-12-25 la suite pasó entera y el CI habría caído.
- Una suite que cruza la medianoche falla en `test_dashboard` y `test_preventivos` (fijan «hoy» al
  empezar): se repiten solas antes de investigar, y la suite se relanza entera.
- Para ver que una prueba de RLS falla sin el arreglo, quita la matriz **y** la migración: la base de
  pruebas se crea con las migraciones, y con la migración puesta la prueba sigue pasando.
- Dentro de una prueba todo comparte `created_at`: se comparan conjuntos, no órdenes por fecha.
- Mientras corre la suite con cobertura no se edita `app/`: el informe lee los ficheros al terminar y
  mide otro código. Tampoco una marca `obligacion` ni una fila de la auditoría ni `.env.example`:
  `test_requisitos` y `test_base_tecnica` los leen al ejecutarse, y `test_promesas` lee `app/` y
  `frontend/src`. Para seguir editando, la suite corre en un worktree fijado en el commit
  ([pruebas](../docs/backend/pruebas.md)). El resto de las pruebas, sí.
- Antes de una petición con un perfil del equipo, `await db.flush()` lo que la prueba cambió con
  `db`: si no, se escribe en la petición con ese perfil y la base lo niega (`StaleDataError`).
- Un campo nuevo en una respuesta de la API rompe las pruebas que la comparan entera
  (`== {"elegible": …}`): se buscan todas con `grep` antes de lanzar la suite.
- Tras `await db.commit()`, o tras una petición de la prueba que falla (4xx), los objetos ORM
  caducan (`MissingGreenlet`): guarda los ids antes.
- Una fila con estado avanzado se inserta ya en él: el trigger de transiciones solo valida `UPDATE`.
- **La suite lee `backend/.env`**: con una clave real puesta (WhatsApp, Wompi…), `pytest` se lanza con
  esa variable vacía delante (`WHATSAPP_API_KEY_COMERCIAL= pytest`); si no, fallan pruebas y alguna
  llama al tercero de verdad.
- `mypy` del CI cubre solo `app/`: los scripts de datos se comprueban a mano
  (`mypy scripts/datos_demo.py scripts/operacion_demo.py`).
- `POST /auth/restablecer` abre la sesión de quien activa: un script lo llama sin cookies.
- Los scripts de datos no escriben por debajo de la API, salvo las dos excepciones con su motivo en el
  código (el token de activación de `datos_demo` y las fechas al pasado de `operacion_demo`).
- Los Datos de TIMU de la base de pruebas están vacíos: una prueba que agenda en la clínica fija
  `clinica_ciudad` (su agenda es la de esa ciudad), como `_clinica` en `test_agenda_clinica.py`.
