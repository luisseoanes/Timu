# CLAUDE.md

Lo transversal del repositorio. Las reglas de cada lado viven junto a su código y se cargan al
trabajar allí: [`backend/CLAUDE.md`](backend/CLAUDE.md) (una línea por regla; el porqué, en
[`docs/backend/`](docs/backend/)) y [`frontend/CLAUDE.md`](frontend/CLAUDE.md). Un cambio que cruza los
dos lados (un schema nuevo, una regla de sesión) lee los dos.

## Qué es este repositorio

TIMU, plataforma de gestión veterinaria por afiliación. **La fuente de verdad de lo que hay que
construir es el [documento de requerimientos](docs/documento-requerimientos-funcionales.md)**, copia
literal del PDF de TIMU, que no se edita; la
[propuesta](docs/propuesta-timu-puntos-15-19.md) le responde. **Lo que TIMU responde a nuestras
preguntas también es fuente de verdad** (decidido con el usuario el 2026-12-02): precisa o cambia lo que
pide el documento y manda sobre lo provisional y lo decidido sin ella, y **una respuesta nueva manda sobre
una anterior** que diga otra cosa (2026-12-04). **Su web y el plegable no lo son** (2026-12-25). Dan un
valor provisional o una pregunta, nunca deciden el modelo. La parte III de su documento 03 es alcance aprobado desde
su respuesta 57 (2026-12-04), y cada proceso se acuerda antes de construirlo
([alcance adicional](docs/alcance-adicional.md)).

- **Cómo se citan.** Un requisito (`6.10`) o una sección por número (`Sección 8`): el documento de
  requerimientos (la propuesta repite los `6.x` en su tabla B y los números 15 a 19 porque responde a
  esos puntos, pero lo que se pide está en el documento). Una sección por letra (`sección A` a `E`): la
  sección 15 de la propuesta.
- **«Unidad 14» o «pregunta 14», nunca «la 14»**, al hablar con el usuario. Las unidades del plan de arreglos y
  las preguntas a TIMU usan los mismos números.
- **Al implementar, se parte del requisito del documento**, no de un resumen intermedio, y se cita su
  número en el código y en el commit.
- **Lo que falta.** Dentro del código, [`docs/pendiente-en-el-codigo.md`](docs/pendiente-en-el-codigo.md),
  con el trabajo concreto ya identificado; el mapa completo de lo que no cumple es la auditoría. El
  antiguo backlog por unidades se retiró el 2026-11-19 porque se había alejado de los requisitos.
  Fuera (sandbox de Wompi, plantillas de Meta, decisiones de TIMU),
  [`docs/pendientes-externos.md`](docs/pendientes-externos.md): allí **un valor provisional sigue
  pendiente aunque funcione**, y no se marca resuelto hasta que se informe explícitamente que TIMU dio
  el valor oficial.
- **Lo que cumple y lo que no.** La [auditoría del documento](docs/auditoria-requisitos/README.md)
  (del 2026-11-24 al 2026-11-29, cerrada) contrasta cada obligación con el código, con su evidencia:
  su README tiene el método y el recuento, y aparte están los [problemas de diseño con sus
  decisiones](docs/auditoria-requisitos/problemas-de-diseno.md) (tomadas el 2026-11-30), las [preguntas
  para TIMU](docs/auditoria-requisitos/preguntas-para-timu.md), enviadas ese día, y [lo que
  respondió](docs/auditoria-requisitos/respuestas-de-timu.md) (los documentos 03 y 04 y las respuestas
  que van llegando). Se arregla por
  unidades ([plan](docs/auditoria-requisitos/plan-de-arreglos.md)): antes de una se lee la decisión de
  su problema, y en el mismo commit cambian la fila y el recuento. Al arreglar, cada obligación queda
  atada a la prueba que lleva su ID (punto 5 de su método), y se busca ese ID en toda la auditoría,
  porque otra fila puede contar lo de antes (pasó con la 6.5-10 en la unidad 72b).
- **Una fila que deja de cumplir** (también a Decidido, que no cuenta como cumplida) cambia en el mismo
  commit: sus marcas pasan a `parte=`, se corrigen las filas que la cuentan (B, 2-xx, 5-xx) y, si
  queda abierta, entra en la lista «Obligaciones:» de un problema o en la tanda 17.
- **Lo que se le dice a TIMU se comprueba antes**: un documento, una respuesta o una promesa a la
  cliente no afirma nada de la plataforma sin su `fichero:línea` o su prueba, y lo que aún no existe
  se dice como pendiente (problema de diseño 16 de la auditoría).
- **Una respuesta de TIMU no solo se anota: se revisa contra lo hecho, lo que está en construcción y lo
  planeado**, y se propone qué cambia, se ajusta o se elimina para quedar alineado con ella
  (2026-12-04).
- **Una respuesta de TIMU se anota en cuatro sitios**, y no solo en [lo que
  respondió](docs/auditoria-requisitos/respuestas-de-timu.md): su obligación, el valor en pendientes
  externos (que sigue pendiente hasta que TIMU lo dé por oficial), la decisión de su problema de diseño,
  y una fila en lo que falta en el código. **Y ese día cambia su estado en la [tabla de
  preguntas](docs/auditoria-requisitos/preguntas-para-timu.md#qué-está-respondido)**. Si cambia algo que se
  le pide a TIMU, también [`docs/integraciones-timu.md`](docs/integraciones-timu.md) (su tabla y su sección 5).
- **A TIMU no se le pregunta lo que ya respondió**, tampoco dentro de un adjunto (2027-01-01). Antes de
  cada envío, la tabla de preguntas y `backend/scripts/preguntas_timu.py` con el mensaje y sus adjuntos,
  que falla si alguna ya está respondida.
- **Las citas `fichero:línea` se ponen al día después del commit**, nunca sobre cambios sin commit, y
  cada movimiento se comprueba, porque la herramienta propone alguno falso. El procedimiento, en el
  [punto 5 del método](docs/auditoria-requisitos/README.md#método).
- **Una numeración nueva en `docs/` no usa una letra y dos cifras** (`P-10`), porque `test_requisitos`
  la lee como ID de la auditoría. Se usan dos letras, como el inventario de promesas (`IP-`, `IF-`, `IB-`).
- **Lo que TIMU manda con nombres de personas** se cita por su función en lo que va en git: el
  repositorio es público. El texto literal se queda en `entregas-timu/`.
- **Lo que TIMU pide fuera del documento se hace sin costo** (2026-12-01), y no se construye sin acordar
  antes qué incluye: [`docs/alcance-adicional.md`](docs/alcance-adicional.md).
- **Nombres de los perfiles** (unidad 59, 2026-12-08): `administracion` es la Administración de TIMU
  (cartera, cobro, estados, agenda y rutas; antes se llamaba Operaciones); `admin` es el «Administrador
  de la plataforma», que solo configura, y su módulo es «Configuración». En lo escrito antes de esa
  fecha, «Administración» es casi siempre `admin`. El detalle, en [perfiles y
  permisos](docs/perfiles-y-permisos.md).
- **Diseño.** El frontend se rediseñó con la marca real de TIMU por unidades (`R0-…` a `R4-…`, en la
  [hoja de ruta](docs/hoja-de-ruta-rediseno.md)). La identidad está en el
  [manual de marca](docs/manual-de-marca.md), el sistema en [`DESIGN.md`](DESIGN.md) y el producto en
  [`PRODUCT.md`](PRODUCT.md). Lo gobierna la skill `/impeccable` (`.claude/skills/`, con su hook en
  `.claude/settings.json`).

## Comandos

```bash
# Todo el stack (api, worker, beat, db, pgbouncer, redis, almacenamiento S3, web). `inicializar` migra,
# carga catálogos, crea admin@timu.co / cambiar123 y el bucket antes de api, worker y beat. Sin copiar
# ningún .env: backend/.env.example es la base y backend/.env (si existe) la sobrescribe. Puertos del
# host ocupados por otro proyecto → .env de la raíz (ver .env.example).
docker compose up --build
docker compose exec api python -m scripts.datos_demo   # usuarios, familias, ruta… de prueba (local y staging, nunca producción; solo crea lo que falta)
docker compose exec api python -m scripts.operacion_demo   # después: ocho semanas de operación (~10 min, en segundo plano; si ya sembró, nada)
                                      # Qué deja cada uno, cómo se amplían y sus límites: docs/datos-de-demostracion.md
docker compose run --rm inicializar   # tras traer o escribir una migración, sin reiniciar el stack
docker compose up -d api              # tras cambiar backend/.env.example: el entorno se lee al crear el contenedor;
                                      # --reload no lo recarga (worker y beat, si leen la variable)
docker compose up -d --build -V       # tras traer dependencias nuevas: el código va montado, las librerías
                                      # van en la imagen, y -V renueva el node_modules anónimo de `web`
# `exec api` trabaja en /app, que es backend/ montado: un script de prueba copiado ahí aparece en el
# repositorio. Va al /tmp del contenedor: `exec -T -w /app -e PYTHONPATH=/app api python /tmp/x.py`
# (con `import app.models` arriba si usa el ORM; si no, falla con NoReferencedTableError). En local
# imprime además todo el SQL: con `exec -e DEBUG=false` sale solo lo suyo

# Backend sin Docker
cd backend && pip install -r requirements-dev.txt
uvicorn app.main:app --reload

docker compose up -d db-test        # PostgreSQL de pruebas (puerto 5433, perfil `test`: el up general no la levanta). Sin esto, pytest aborta.
pytest                              # suite completa, con cobertura y umbral del 92%
scripts/suite_en_dos.sh             # la misma, en dos mitades con dos bases: unos 12 min en vez de 16
scripts/verificar_commits.sh ../../timu-verif <logs> <sha>...   # cada commit sobre su propio estado, en un worktree (uso, en su cabecera)
pytest -m unit --no-cov             # sólo lo que no toca la base de datos
pytest tests/test_alcance.py::test_una_familia_solo_se_ve_a_si_misma --no-cov   # una sola prueba
                                    # Sin --no-cov, una parte de la suite sale con 1 aunque pase: el umbral mide toda la app
ruff format . && ruff check . && mypy app
python scripts/generar_tipos_frontend.py   # regenera frontend/src/types/api.ts y el contrato de las pruebas del panel
                                           # (frontend/src/test/contrato-api.json) desde el OpenAPI; no se editan a mano.
                                           # Solo exporta los schemas de su lista ESQUEMAS: uno nuevo, o un enum que use uno exportado, se añade ahí

# Frontend
cd frontend && npm install
npm run dev                         # 5173, con proxy /api → localhost:8000
npm run verificar                   # lint + typecheck + cobertura + build (lo mismo que CI)
npm run test:watch                  # pruebas de componentes en vigilancia
npm run test:e2e                    # Playwright con la API interceptada (requiere: npx playwright install chromium)
npm run test:e2e:stack              # recorridos contra el stack real: docker compose up + datos_demo antes

# CI: log de un job (`gh run view --log-failed` a veces sale vacío)
gh api --allow-escape-sequences repos/{owner}/{repo}/actions/jobs/<id>/logs | sed 's/\x1b\[[0-9;]*m//g'
gh run watch <id> --exit-status --interval 60 && gh run view <id> --json jobs --jq '.jobs[] | "\(.name): \(.conclusion)"'
# `gh run watch` puede salir con 1 a mitad del run: confírmalo con `gh run view <id> --json status,conclusion`
```

- `npm run verificar 2>&1 | tail` o `pytest | tail` devuelven el código de `tail`, no el de la prueba:
  guarda el log, mira el `$?` del propio comando y lee el resultado en el log.
- `docker compose down -v` no baja `db-test` (va en el perfil `test`): sigue arriba con su base efímera.
- **Prueba de carga**: mide el volumen proyectado a 12 meses (Sección 14) y mete datos sintéticos, así
  que se corre en un proyecto aparte ([`docs/prueba-de-carga.md`](docs/prueba-de-carga.md)). El CI corre
  una versión reducida en el job del stack.

## Entorno de desarrollo: un solo comando

**Desde un clon limpio, `docker compose up --build` deja el stack completo funcionando, sin pasos
manuales ni ficheros que copiar.** Es una invariante: ningún cambio (de infraestructura, backend,
frontend o dependencias) se da por terminado si la rompe, y el compose se actualiza en el mismo cambio
que lo hace necesario.

| Si el cambio… | …también tiene que |
| --- | --- |
| añade una variable de entorno | ir en `backend/.env.example` con un valor que funcione en local (o vacía si la función se apaga sin ella). Si depende del host (un puerto, una URL que abre el navegador), va en el `environment` del compose, derivada de `TIMU_*_PORT`, como `STORAGE_PUBLIC_ENDPOINT_URL`. |
| añade una dependencia | ir con versión fija en `requirements.txt` (API) o `requirements-worker.txt` (solo worker), o en `package.json` con su lockfile. Si una transitiva rompe el arranque, se fija también, con un comentario del porqué (ver `kombu`). |
| necesita un paso de preparación (datos base, un bucket, un recurso externo) | ir en `backend/scripts/inicializar.py`, idempotente. Nunca como «después ejecuta X» en la documentación. |
| añade una migración | nada más: `inicializar` aplica `upgrade head` en cada arranque. |
| añade un servicio | ir en el compose con `healthcheck` si otros dependen de él, `depends_on` con condición (`service_healthy`, `service_completed_successfully`), puerto del host configurable (`TIMU_<SERVICIO>_PORT`, documentado en el `.env.example` de la raíz) y `profiles` si no es del día a día (como `db-test` y `respaldos`). |
| toca un Dockerfile, el contexto de build o la estructura de directorios que montan los volúmenes | comprobarse con `--build`, no con la imagen que ya estaba. |

Si el cambio toca alguna de esas filas, se verifica en un proyecto aparte, para no borrar los datos del
habitual. En una terminal propia y con sus puertos, los dos conviven (unos 2,2 GB más de memoria):

```bash
export TIMU_API_PORT=8011 TIMU_WEB_PORT=5183 TIMU_DB_PORT=5444 \
  TIMU_REDIS_PORT=6389 TIMU_PGBOUNCER_PORT=6442 TIMU_S3_PORT=9012
docker compose -p timu-verificacion up --build -d
docker compose -p timu-verificacion ps -a        # inicializar «Exited (0)», el resto en marcha
curl -fsS "$(docker compose -p timu-verificacion port api 8000)/health"   # db, redis y workers en «ok»
# recién levantado responde 503 unos segundos, hasta que los workers se registran: reintenta
docker compose -p timu-verificacion down -v --rmi local
```

Si no se hizo, se dice explícitamente al entregar el cambio. El job **Stack con un solo comando** de
`ci.yml` repite lo mismo en cada empuje a `main` y bloquea el release, pero para entonces el commit ya
está en `main`: la verificación local es la que evita romperlo.

## Staging en Railway: cada empuje verde se despliega solo

Railway (proyecto `timu`, entorno `staging`) despliega `api`, `worker` y `web` desde `main` en cuanto el
CI de ese commit sale en verde («Wait for CI»). Configuración de cada servicio y cómo volver a sembrar:
[`docs/despliegue-staging.md`](docs/despliegue-staging.md).

- **Las migraciones llegan solas** (el *pre-deploy* de la API corre `inicializar`): nunca a mano, y
  escritas como si hubiera datos reales; una que solo funciona sobre una base vacía rompe el despliegue.
- **Una variable que `Settings` exige desplegado se pone en Railway antes de empujar** el cambio que la
  pide; si no, `inicializar` no arranca.
- **El panel de staging es el compilado** (`frontend/Dockerfile.despliegue`, Caddy): un cambio que toca
  su build, el `Caddyfile` o cómo llega a `/api` se prueba con esa imagen, no con `npm run dev`.
- **Tras empujar se comprueba el despliegue** de los servicios que el cambio toca (`railway deployment
  list -p <proyecto> -s <servicio> -e staging --json`, con el id del proyecto de `despliegue-staging.md`:
  sin `-p` responde «No linked project found»; o el panel de Railway). Uno fallido deja staging en la
  versión anterior sin que el CI lo diga. **Si el último commit del empuje no toca `backend/`, `api` y `worker`
  salen `SKIPPED` y se despliegan a mano** ([cómo](docs/despliegue-staging.md#cómo-llega-un-cambio-autodeploy-desde-main)),
  con la migración incluida. `api` y `web` pueden salir como `SLEEPING`: Railway las
  duerme sin tráfico; están desplegadas, no fallidas.

## Estándares de calidad (Secciones 3 y 4)

El documento pide una solución modular que crezca sin reemplazar su base, con escalabilidad, seguridad,
integridad, trazabilidad, interoperabilidad, capacidad de integración y sostenibilidad.
[`docs/estandares-calidad.md`](docs/estandares-calidad.md) traduce cada una a reglas, con su guarda y la
deuda que queda. **Un cambio que toque una de sus tablas cumple la regla o cierra la deuda; no relaja la
guarda.** Las tres que más se tropiezan:

- **Capas**: `core` y `schemas` no importan ningún dominio, `integrations` solo la base, y un dominio no
  importa `api` ni `workers` (salvo su `router.py`, que usa `app.api.deps`). Ninguna dependencia nueva
  entre dominios cierra un ciclo: se invierte con un evento del outbox o inyectando la función, como
  `comunicaciones.conectar_entrantes`.
- **Eventos**: todo nombre que se publica o se escucha se declara con `declarar_evento` en el dominio que
  lo emite.
- **Dependencias**: ninguna vulnerabilidad publicada en lo que se despliega; sin versión corregida,
  `--ignore-vuln` en el job con motivo y fecha (en las herramientas de npm, `EXCEPCIONES_POR_PAQUETE`
  de `.github/scripts/auditar-npm.mjs`, la lista de su paquete).

## Invariante: el CI ejecuta todas las pruebas, y todas pasan

Ninguna prueba existe sin que el CI la ejecute en cada empuje a `main`, y ningún cambio se da por
terminado si la deja fuera, saltada o en rojo. Lo vigilan guardas que forman parte de las propias
suites, y **ninguna se desactiva**: qué hace fallar cada una (`conftest.py`, `test_persistencia`,
`test_requisitos`, `test_arquitectura`, `tokens.test.ts`, el barrido de `responsive.spec.ts`…) está en
[las guardas del CI](docs/estandares-calidad.md#las-guardas-del-ci). Cuando una falla, se lee allí qué
vigila antes de tocar nada.

Reglas que mantienen esto vivo:

- **El CI corre las suites enteras**: `pytest`, `npm run test:coverage`, `npm run test:e2e` y, en el job
  del stack, `npm run test:e2e:stack`, sin `-m`, `-k`, rutas ni filtros. En local se filtra para ir
  rápido; el CI nunca. La única excepción, a propósito, es la prueba de carga: el CI corre el mismo
  escenario con menos volumen, usuarios y duración, y la completa se corre en local.
- **Hay dos e2e y no se sustituyen**: `e2e/` intercepta la API y prueba el panel aislado, rápido y
  determinista; `e2e-stack/` recorre panel, portal y clínica aliada contra el stack real con los
  usuarios de `scripts.datos_demo`, en el job «Stack con un solo comando». Un recorrido nuevo que
  dependa de datos los crea `datos_demo`, no la prueba. Las sesiones, los cupos
  y qué hacer cuando la base de demostración está gastada, en [`docs/frontend/e2e-stack.md`](docs/frontend/e2e-stack.md).
- **Una prueba que no puede pasar se arregla o se borra**, con la razón en el cuerpo del commit. No se
  salta, no se marca `xfail` y no se comenta.
- **Un tipo de prueba nuevo llega cableado al CI en el mismo cambio** (un runner, una carpeta fuera de
  los patrones, un proyecto de Playwright o un servicio que necesiten), con `ci.yml`, su guarda y la
  [tabla de las guardas](docs/estandares-calidad.md#las-guardas-del-ci) actualizados. Si no, esas pruebas no las corre nadie.
- **Todo cambio de comportamiento llega con sus pruebas**, y toda corrección con la prueba que habría
  detectado el fallo, que falla sin el arreglo.
- **Antes de empujar se corre en local lo que el cambio toca**: no hay pull requests, y el CI llega
  cuando el commit ya está en `main`.

**Umbrales de cobertura**: backend **92 %** combinando líneas y ramas (`--cov-fail-under` en
`pytest.ini`; las ramas, activadas en `pyproject.toml`), y panel **93 %** de líneas, **92 %** de
sentencias, **91 %** de funciones y **83 %** de ramas (`vitest.config.ts`). Están justo por debajo
de lo medido para que no se degraden solos, no como objetivo: cuando la cobertura sube, se suben en
el mismo commit, y bajarlos requiere una razón en el cuerpo del commit. La del backend varía unos 0,5
puntos entre ejecuciones del mismo código, así que una subida menor no obliga a subir el umbral (a
ras de lo medido, el CI fallaría por azar). Se mide con `concurrency = greenlet` porque los servicios corren dentro de `db.run_sync`: sin
eso, coverage deja de contar las líneas posteriores a la primera consulta y el informe miente.

`.github/workflows/ci.yml` ejecuta formato, análisis estático (con las reglas de seguridad `S` de Ruff),
tipos, todas las pruebas, la auditoría de vulnerabilidades y el job del stack; el release depende de
todos, así que no sale una versión sin la batería completa.

## Commits y publicación de versiones

Todo está en [`CONTRIBUTING.md`](CONTRIBUTING.md): **léelo antes de cada commit**. Fija qué va en cada
commit, el formato `tipo(scope): descripción`, los scopes, la longitud, los pies permitidos (ningún
`Co-Authored-By` ni enlace de sesión de Claude) y cómo `semantic-release` decide la versión.
`commits-sin-convencion.mjs` no mide los 72 caracteres: compruébalo con un comando que falle (exit ≠ 0)
encadenado con `&&` antes de `git push`. Con mucho trabajo sin commit, los commits se construyen en un
worktree aparte, con sus trampas ([`CONTRIBUTING.md` §2](CONTRIBUTING.md#tamaño)), y allí está también
cómo fundir un `fixup!` o corregir un mensaje sin editor. El mensaje va con `git commit -F - <<'EOF'`
(delimitador entre comillas): sin ellas, bash ejecuta las comillas invertidas de los identificadores y el
cuerpo sale con huecos.

## Convenciones de escritura

Todo el repositorio está en español: identificadores de dominio (`familias`, `mascotas`, `cartera`),
clases CSS en singular (`.tarjeta`, `.distintivo-alerta`), docstrings, mensajes de error de la API y
commits (`feat(backend): …`). Los ficheros de `docs/` van en **kebab-case** (`manual-de-marca.md`); el
código sigue la convención de su lenguaje (`snake_case` en Python, `PascalCase` en los componentes de
React). El backend evita tildes en docstrings y comentarios; el frontend y la documentación sí las usan.
Sigue lo que ya haga cada fichero.
