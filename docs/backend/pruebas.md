# Backend: pruebas

Cómo se prueba el backend contra PostgreSQL y las trampas conocidas de la suite. Las reglas, en una línea cada una, están en [`backend/CLAUDE.md`](../../backend/CLAUDE.md),
que es lo que lee cada sesión de Claude Code; aquí está el detalle completo, con el porqué de cada
una. Si una regla cambia, cambia en los dos sitios a la vez. Las rutas de código son relativas a
`backend/`.

## Pruebas

Las del backend corren **contra PostgreSQL**, no contra SQLite: el esquema usa JSONB,
UUID nativo y `FOR UPDATE SKIP LOCKED`, y ninguna de las tres existe en SQLite; una
suite verde sobre SQLite no diría nada sobre producción. `docker compose up -d db-test`
levanta una base efímera en tmpfs en el puerto 5433, y `tests/conftest.py` aborta con
instrucciones si no la encuentra.

Las pruebas se conectan como `timu_app`, igual que la aplicación: el esquema lo monta el
dueño (`TEST_DATABASE_URL`) y todo lo demás corre con el rol sin privilegios, para que una
restricción o una política de la base que falle se vea en la suite. El fixture `db` actúa
como `SISTEMA`; cada petición de `client` empieza como `"publico"`, pasa al usuario que se
autentique y al terminar vuelve a `SISTEMA`.

Cada prueba corre dentro de una transacción que se revierte al terminar, así que no se
ven entre sí y no hay que limpiar tablas. Los marcadores `unit` e `integration` los pone
`conftest.py` solo: la prueba que usa el fixture `db` es de integración y el resto,
unitaria. `pytest -m unit` y `pytest -m integration` suman la suite entera. Una prueba
marcada `unit` que usa la base, o con las dos marcas, es un error de colección
(`--strict-markers` rechaza además los inventados). Ojo: `-m unit` también necesita
`db-test`, porque el fixture `esquema` aplica las migraciones al arrancar la sesión.

Trampas conocidas:

- **Nunca dos `pytest` a la vez contra `db-test`**: el fixture `esquema` borra y recrea el esquema al arrancar y rompe la otra ejecución. Vale también para un subagente: el 2026-11-18 el revisor final de la skill lanzó `pytest tests/test_clinica.py` con la suite completa en marcha, y esa suite hubo que repetirla entera. Al encargarle algo mientras corre, se le prohíbe en el encargo. Y vale para un `pytest` suelto con `-k`: el 2026-12-05, con la suite completa en segundo plano, una prueba de `test_registro.py` lanzada para ver un fallo dejó la otra con errores desde el 23 % (`ps -eo pid,args | grep '[.]venv/bin/pytest'` antes de lanzar cualquiera, porque `pgrep -af bin/pytest` se encuentra a sí mismo). Vale también para una guarda marcada `unit` (`test_promesas`), porque el `conftest` prepara `db-test` al arrancar, y para una suite que corre en otro worktree, porque la base es una sola. El 2026-12-16 pasó con las dos, una dio un deadlock contra la suite del worktree y la otra la llenó de errores.
- **Dos suites a la vez piden dos bases**, nunca dos contra la misma. Sirve para verificar una tanda de commits, cada uno en su worktree. La segunda es un contenedor igual que `db-test` en otro puerto, `docker run -d --name timu-verif-db --tmpfs /var/lib/postgresql -e POSTGRES_USER=timu -e POSTGRES_PASSWORD=timu -e POSTGRES_DB=timu_test -p 127.0.0.1:5436:5432 postgres:18-alpine`, y la suite va con `TEST_DATABASE_URL=postgresql+asyncpg://timu:timu@localhost:5436/timu_test`. Como mucho dos, con la memoria libre mirada antes, y el contenedor se borra al terminar. Se hizo el 2026-12-19, con la unidad 9.
- **La suite entera, en dos mitades**, con `backend/scripts/suite_en_dos.sh`. En un worktree usa el entorno de su propia raíz, así que antes `ln -s <repo>/backend/.venv backend/.venv`. Levanta esa segunda base, reparte todos los ficheros de prueba entre las dos y junta la cobertura, que tiene que llegar al umbral de `pytest.ini`. El 2026-12-20 tardó 9 minutos en vez de 16. Mientras corre no se lanza otro `pytest` contra esas dos bases. Uno suelto sí cabe en una tercera (el mismo contenedor de arriba, en el puerto 5437), lanzado cuando la suite ya arrancó, porque el script no empieza si ve otro en marcha. Se hizo el 2026-12-25 durante cuatro suites, sin un fallo que no fuera del cambio.
- **Una suite que cruza la medianoche falla en `test_dashboard` y `test_preventivos`**: fijan «hoy» al empezar y lo comparan después. El 2026-12-05 una suite lanzada a las 23:55 dio 7 fallos que pasaron solos al repetirlos; se repiten solas antes de investigar y la suite se relanza entera.
- Dentro de una prueba todo comparte transacción y `created_at`: no se compara orden por fecha de creación; se comparan conjuntos.
- **Para seguir editando mientras corre la suite**, se corre en un worktree fijado en el commit que se verifica (`git worktree add --detach ../timu-verif <sha>`, y en él `<repo>/backend/.venv/bin/pytest`). La copia de trabajo queda libre, y la suite prueba el código de ese commit y no lo que se edite. El panel se verifica igual, con el enlace a `node_modules` (`CONTRIBUTING.md` §2). Así se verificó cada commit de la 8d-3. `backend/scripts/verificar_commits.sh` lo hace con una tanda, uno tras otro, y para en el primero que falla.
- **Mientras corre la suite no se cambia lo que una guarda lee al ejecutarse**: `test_requisitos` lee las marcas `obligacion` de los ficheros de prueba y las filas de la auditoría en ese momento, y `test_base_tecnica` lee `.env.example` y `test_promesas` lee `app/` y `frontend/src`. Las demás pruebas se cargan al arrancar y editarlas no cambia la ejecución en curso. El 2026-12-03 una marca entera añadida a mitad de la suite (de la unidad siguiente, con su fila aún Parcial) dio un fallo que no era del cambio que se verificaba.
- **La suite lee `backend/.env`**: `Settings` lo carga también en las pruebas. El 2026-12-04, con la clave del entorno de pruebas de 360dialog puesta allí, fallaron 16 pruebas (con WhatsApp conectado, la aprobación de una plantilla ya no se marca a mano) y algunas llamaron de verdad a 360dialog. Con una clave real en ese fichero, `pytest` se lanza con la variable vacía delante (`WHATSAPP_API_KEY_COMERCIAL= pytest`). Que la configuración de las pruebas no dependa del `.env` local está en lo que falta en el código.
- **La sesión `db` de la prueba y la del cliente son la misma**: lo que la prueba cambió con `db` (como `SISTEMA`) y no escribió se escribe dentro de la siguiente petición, ya con el perfil de esa petición. Si la base no le deja actualizar esa tabla, la petición falla con `StaleDataError` («expected to update 1 row(s); 0 were matched»). Se hace `await db.flush()` antes de la petición (`test_sin_saldo_el_mensaje_falla_sin_reintentos_y_avisa_a_administracion`).
- Clientes de terceros: se sustituye `httpx.Client` por uno con `httpx.MockTransport` (fixture `red` en `tests/test_integraciones.py`); tareas de Celery con la sesión de la prueba: fixture `en_worker` en `tests/conftest.py`. Para probar una rama que depende del número de reintento (`self.request.retries`), la petición se abre **dentro** de lo que ejecuta `en_worker` y se llama a `tarea.run`, no a la tarea: Celery guarda la petición por greenlet, `run_sync` corre en otro, y llamar a la tarea abre una nueva con `retries=0` (`test_un_archivo_que_no_se_pudo_descargar_se_reintenta_y_al_final_se_dice`, `tests/test_tareas_celery.py`).
- Tras `await db.commit()` los objetos ORM caducan: leer un atributo en una prueba async da `MissingGreenlet`. Guarda los ids antes del `commit`. Pasa lo mismo tras una petición de la prueba que falla (un 4xx revierte la sesión que comparte con la prueba): guarda los ids antes de la petición, como `Ids` en `tests/test_servicios.py`.
- asyncpg no acepta dos sentencias en un mismo `text()`: una `db.execute` por sentencia.
- Un servicio (o cualquier fila con estado) en un estado avanzado se inserta ya en él: el trigger de transiciones solo valida `UPDATE` (ver `_atendido` en `tests/test_encuestas.py`).
- `mypy` del CI cubre solo `app/`. Los scripts de datos pasan sin errores y se comprueban a mano al tocarlos: `mypy scripts/datos_demo.py scripts/operacion_demo.py`.
- `dict(db.execute(...).tuples())` falla (TupleResult tiene `keys()`): usa `.tuples().all()`.
- asyncpg quiere un parámetro `text[]` o `uuid[]` como lista de Python, no como tupla.
- En SQL, `fecha + time '11:30' AT TIME ZONE 'America/Bogota'` aplica la zona a la hora sola: va entre paréntesis, `(fecha + time '11:30') AT TIME ZONE …`.
- Un CHECK de fechas (`ck_contratos_renovacion_posterior`) impide insertar un contrato «del pasado» en una prueba: se mueve el reloj con `monkeypatch` sobre el `hoy` del servicio.
- Los diagnósticos de Pyright del editor («Import could not be resolved») son ruido del entorno: mandan `ruff` y `mypy` con `backend/.venv`.
- **`POST /auth/restablecer` abre la sesión** de quien activa o restablece (desde `R3-PUB-01`): un script que lo llame con el cliente del administrador se queda con las cookies de la familia, y sus peticiones siguientes dan 404 o 403. `datos_demo` lo hace con una petición aparte, sin cookies.
- **Los scripts de datos no escriben por debajo de la API**, salvo dos excepciones con su motivo en el código: `datos_demo` lee de la base el token de activación (la API lo tapa), y `operacion_demo` corre al pasado las fechas de lo que creó, con la conexión del dueño del esquema (la única que puede fechar una consulta firmada). Lo que la API no permite hacer (llevar un interesado a «afiliado» sin pasarela) no se fuerza por SQL.
- **`operacion_demo` drena el outbox y llama a tareas del beat en el propio proceso** (`outbox.drenar`, `cartera.generar_cuotas`, `revisar_mora`, `encuestas.enviar_pendientes`, `campanas.lanzar_programadas` y `despachar`): por eso importa al arrancar los mismos módulos de tareas que el worker (`celery_app.conf.include`); sin ellos, un evento sin declarar hace fallar el drenado.
- **Los Datos de TIMU de la base de pruebas están vacíos** (la migración 0053 crea la fila sin nada):
  la consulta en la clínica se agenda con la agenda de la ciudad de la clínica (`clinica_ciudad`, desde
  el 2026-12-08), así que una prueba que agenda o espera la clínica la fija antes, como `_clinica` en
  `tests/test_agenda_clinica.py` o `_clinica_en_medellin` en `tests/test_portal.py`. Sin ella, la
  elegibilidad dice que falta la ciudad de la clínica y el portal no la ofrece.
- **Lo que dice un PDF** no se lee de sus bytes (fpdf2 comprime el texto): se envuelve
  `marca.parrafo` (o la pieza de `marca_pdf` que lo escribe) con `monkeypatch` y se comprueba lo
  recogido, como `test_el_modelo_del_contrato_dice_lo_elegido_y_las_condiciones_del_plan`
  (`tests/test_documentos.py`). Para mirarlo a mano en local, `pdftotext -layout fichero.pdf -`.
- **La prueba que afirma una obligación de la auditoría lleva su ID**, como decorador y escrito:
  `@pytest.mark.obligacion("6.10-05")`, o con `parte="…"` si solo afirma una parte y la fila aún no
  cumple. Lo vigila `tests/test_requisitos.py` ([método, punto 5](../auditoria-requisitos/README.md)).

## El equipo en las pruebas (Sección 12)

Desde el 2026-11-19 cada perfil del equipo hace lo suyo ([perfiles y permisos](../perfiles-y-permisos.md)),
así que ninguna sesión sirve para todo. El fixture `headers` no es una sesión: es una marca que el
cliente de pruebas cambia, petición a petición, por la cookie del perfil al que la ruta le toca, leído
de las guardas de la API (`app/api/perfiles.py`, la misma lectura que congela `test_permisos.py`). Si
varios perfiles la admiten, el primero de `PREFERENCIA_EQUIPO` (Atención, Administración, Comercial,
médico, administrador, Gerencia, auxiliar). El fixture `equipo` da el usuario de cada perfil, para
comprobar quién hizo algo (`equipo[Rol.ATENCION_CLIENTE].id`). **Un perfil nuevo va al final** de
`PREFERENCIA_EQUIPO` y de `PREFERENCIA` en `scripts/datos_demo.py`: delante, las pruebas y la siembra
que hoy salen con otro perfil pasarían a salir con él.

- Las sesiones se crean con `sesiones.crear`, sin pasar por el ingreso: no gastan el límite de
  ingresos ni repiten el hash de la contraseña en cada prueba.
- El médico solo ve y mueve sus servicios: una prueba que registra pasos o pendientes con `headers` se
  lo asigna antes con `del_medico`.
- Las tareas se filtran por área: con `headers`, `/tareas` sale como Atención y solo ve
  `servicio_cliente`; las de `cartera` y `operaciones` son de Administración (unidad 59), así que una
  prueba sobre ellas entra con ese perfil.
- Una prueba de permisos no usa `headers`: entra con el perfil que mira (`crear_usuario` y `login`).
- **Una persona con varios perfiles** (12-09): `crear_usuario(db, email, Rol.COMERCIAL,
  perfiles=[Rol.COMERCIAL, Rol.ADMINISTRACION])`; en una prueba de RLS por SQL, `ContextoDb(rol=…,
  ademas=(…,))`. Un `INSERT INTO usuarios` a mano lleva `perfiles` (`ARRAY[rol]`): la columna no
  tiene valor por defecto en la base (el ORM lo pone solo). Pruébala con el principal y con el
  otro perfil: un permiso que mira `usuario.rol` solo falla con uno de los dos.
- **Dos negativas de RLS en la misma prueba**: cada una en su `async with db.begin_nested():`. La
  primera aborta la transacción, y la segunda recibe «current transaction is aborted» en lugar de
  su error.
