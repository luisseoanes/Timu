# Estándares de calidad: qué se exige y qué lo comprueba

Las secciones 3 y 4 del [documento de requerimientos](documento-requerimientos-funcionales.md)
piden una solución **modular, escalable y preparada para crecer sin reemplazar su base**, y
que garantice escalabilidad, seguridad, integridad de la información, trazabilidad,
interoperabilidad, capacidad de integración y sostenibilidad tecnológica.

Dicho así no se puede verificar. Este documento traduce cada estándar a reglas concretas y
dice qué prueba o paso del CI falla si se incumplen. **Una regla sin guarda es una
intención**: aquí solo entran las que algo hace cumplir, y lo que todavía no cumple va en la
columna de deuda, con nombre, en lugar de darse por resuelto.

Las reglas detalladas viven junto al código ([`backend/CLAUDE.md`](../backend/CLAUDE.md),
[`frontend/CLAUDE.md`](../frontend/CLAUDE.md)); este documento es el mapa. Auditoría inicial:
2026-11-09.

## Cómo se usa

- **Al cambiar código**: si el cambio toca una fila de las tablas, cumple su regla. Si la
  guarda falla, se arregla el código; no se relaja la guarda.
- **Al añadir una excepción** (una arista en `CICLOS_CONOCIDOS`, una tabla en `_ACOTADAS`, un
  `--ignore-vuln`, un aviso en `EXCEPCIONES_POR_PAQUETE` de `.github/scripts/auditar-npm.mjs`):
  solo con el motivo escrito al lado. Las listas de excepciones solo
  encogen; las que tienen guarda de «ya no hace falta» fallan cuando sobra una entrada.
- **Al cerrar deuda**: se borra de la columna y, si nace una regla, se añade su guarda en el
  mismo cambio.

## Modularidad y crecimiento sin reemplazar la base

| Regla | Guarda |
| --- | --- |
| Capas de abajo arriba: `core` y `schemas` (base) → `integrations` → `modules.<dominio>` → `api`, `workers` y registros (`main`, `models`, `transiciones`). Cada capa importa solo de las de abajo. | `tests/test_arquitectura.py::test_cada_capa_solo_importa_de_las_de_abajo` |
| Los imports de la aplicación van en la cabecera del fichero, nunca dentro de una función: diferido, un nombre mal escrito no falla hasta que se ejecuta esa rama. Solo los de terceros que no siempre están instalados o pesan (`ortools`, `openpyxl`, `sentry_sdk`, `redis`) van dentro de la función que los usa. | `test_los_imports_de_la_aplicacion_van_en_la_cabecera` |
| Del resto del sistema, un dominio solo ve el `service`, los `models` y los `schemas` de otro, nunca su `router`. Su propio `router.py` es lo único del módulo que usa `app.api.deps`. | `test_un_dominio_no_usa_el_router_de_otro` y la regla anterior |
| No hay ciclos entre dominios del backend (`CICLOS_CONOCIDOS` está vacío) y ninguna dependencia nueva puede cerrar uno. Un efecto sobre otro dominio va por evento del outbox; lo que un dominio de abajo necesita del de arriba se le inyecta (`comunicaciones.conectar_entrantes`; `tareas.conectar_servicios`, para nombrar el servicio de cada tarea); un caso de uso que cruza dominios lo orquesta el de arriba, con sus rutas (`afiliaciones.ciclo` para la vida de la familia afiliada). | `test_ninguna_dependencia_nueva_entre_dominios_cierra_un_ciclo`, `test_los_ciclos_conocidos_que_ya_no_existen_salen_de_la_lista` |
| Panel: entre dominios solo se importa `@/features/<dominio>` (su `index.ts`); la base (`api`, `components`, `lib`, `types`) no conoce dominios, `auth` y `catalogos` no dependen de otros, `admin`, `portal` y `publico` solo los monta `App.tsx`, y no hay ciclos. | ESLint (`no-restricted-imports`) y `frontend/src/test/arquitectura.test.ts` |
| Un dominio nuevo es un directorio en `app/modules/` y otro en `src/features/`, su router en `app/api/v1/router.py` y sus modelos en `app/models.py`; no toca la base. | Las guardas de capas y de persistencia (`test_persistencia.py`) |

Cerrada el 2026-11-10 la deuda de los ciclos: en la auditoría 11 dominios formaban un solo
ciclo y no queda ninguno. Cómo se hizo, en [`deuda-ciclos-dominios.md`](registros/deuda-ciclos-dominios.md).

**Deuda**: el formateador de pesos está repetido. `planes` no puede importar `cartera` (`cartera`
depende de `planes` y cerraría un ciclo), así que `planes.service._pesos` copia
`cartera.periodos.formato_cop` (R3-PUB-02). Se cierra subiendo `formato_cop` a `app/core` y
haciendo que los dos lo usen.

## Escalabilidad

| Regla | Guarda |
| --- | --- |
| Lo que crece con el negocio se consulta por índice: toda clave foránea indexada y ningún listado ni tarea del beat recorre entera una tabla que crece. | `test_toda_llave_foranea_tiene_indice`, `test_los_caminos_calientes_no_recorren_tablas_enteras` |
| Todo listado pagina con `Page[T]` y un máximo de 200 por página. | `ParamsListado` en `app/schemas/common.py` |
| Lo pesado o lo que llama a terceros corre en el worker, nunca en un endpoint (`OR-Tools`, IA, envíos). | Revisión; `requirements-worker.txt` separa las dependencias |
| La API no guarda estado entre peticiones: sesión en base y cookies, límites en Redis cuando está desplegada; se puede escalar en horizontal. | `RateLimitMiddleware` con `ContadorRedis` fuera de local |
| Volumen proyectado a 12 meses con p95 bajo 500 ms (2 s el dashboard). | Prueba de carga (`infra/carga/`), reducida en el job del stack |

## Seguridad

| Regla | Guarda |
| --- | --- |
| Ningún endpoint abierto por omisión; las rutas públicas son una lista cerrada. La guarda recorre todas las rutas que publica el OpenAPI, no `app.routes` (FastAPI ≥ 0.137 las incluye de forma diferida). | `tests/test_permisos.py` |
| La base decide qué filas ve y escribe cada perfil (RLS) y la aplicación se conecta con un rol sin privilegios. | `test_toda_tabla_tiene_rls_y_las_politicas_de_la_matriz`, arranque que se niega con rol privilegiado |
| Ningún valor de desarrollo llega a un ambiente desplegado: claves, contraseñas, token de verificación de Meta, CORS, cookies. El administrador inicial fuera de local exige `ADMIN_PASSWORD_INICIAL`. | `test_produccion_con_valores_inseguros_no_arranca`, `test_el_seed_no_crea_el_admin_con_la_clave_de_desarrollo_fuera_de_local` |
| Ninguna vulnerabilidad publicada en lo que se despliega (dependencias de API, worker y panel). | Job **Vulnerabilidades conocidas** del CI (`pip-audit`, `npm audit --omit=dev`), del que depende el release |
| Las herramientas de desarrollo y de publicación corren en el CI con sus permisos: ninguna vulnerabilidad en las de Python y ninguna alta o crítica en las de npm (las moderadas quedan listadas en el registro del paso). | Mismo job: `pip-audit -r requirements-dev.txt` y `.github/scripts/auditar-npm.mjs` en el panel y en la raíz (`npm audit` con las excepciones escritas en el script: solo avisos sin versión corregida, con motivo y fecha; falla si una sobra) |
| Sin patrones inseguros en el código: `subprocess`, `eval`, `pickle`, SQL armado con cadenas, secretos literales. | `ruff` con las reglas `S`; cada excepción lleva `noqa` con motivo |
| La sesión no es legible por JavaScript (cookies httpOnly), ni el panel usa `fetch` o `localStorage`. | ESLint del panel, `e2e/sesion.spec.ts` |
| Datos personales (Ley 1581): anonimizar una familia no deja datos suyos en ninguna tabla ni en la bitácora, y lo clínico se conserva sin las menciones exactas a la familia. El contacto de un registro en línea que nunca se pagó se borra a los seis meses. | `test_anonimizar_no_deja_datos_personales` (recorre todas las tablas; las excepciones van en `CONSERVAN_DATOS` con su motivo), `test_a_los_seis_meses_se_borra_el_contacto_de_lo_que_nunca_se_pago` |

**Deuda**: avisos moderados sin versión corregida en herramientas de desarrollo: `minimatch`
en la cadena de ESLint y el `npm` que trae `semantic-release`; se ven en el registro del job.
La excepción alta de `picomatch` (GHSA-fc5q-39xc-vjpf, del 2026-11-17) se cerró el 2026-11-18,
cuando dejó de aparecer en la auditoría; la lista de excepciones está vacía.
La auditoría corre en cada empuje, no en un horario (decidido: un aviso nuevo sin empujes se
ve en el siguiente).

**Deuda (datos personales)**: en el texto libre clínico, una mención indirecta (un apodo,
solo el nombre de pila) no se detecta al anonimizar. El nombre de la mascota tampoco se quita de
los textos libres (reproducido el 2026-12-19, unidad 73, antes del primer dato real). Las familias anonimizadas antes de la
migración `0036` no se reprocesaron: si producción tiene alguna, se limpia a mano.

## Integridad de la información

| Regla | Guarda |
| --- | --- |
| La base garantiza, Python explica: enums nativos, claves foráneas a catálogos, `CHECK`, únicos parciales, transiciones de estado por trigger, nada de negocio se borra. | `tests/test_persistencia.py`, `tests/test_migraciones.py` |
| Un efecto externo no ocurre si la transacción que lo origina se revierte (outbox). | `tests/test_outbox.py` |
| Todo evento publicado o escuchado está declarado (`declarar_evento`): un nombre mal escrito falla en el acto, no deja el efecto sin hacer. | `test_publicar_un_evento_sin_declarar_falla_en_el_acto`, `test_suscribirse_a_un_evento_sin_declarar_falla_al_importar` |
| Toda plantilla de WhatsApp que envía el código está declarada (`declarar_plantilla`): el Inicio del administrador dice cuáles faltan en el catálogo y qué deja de salir sin cada una. | `test_cada_plantilla_que_envia_el_codigo_esta_declarada` |
| Lo que no admite procesarse a la vez ni desordenado se declara `declarar_evento(..., en_orden=True)` y lo despacha solo `outbox.drenar_en_orden`, de uno en uno, en el orden de publicación y con un candado de PostgreSQL (hoy, el webhook de WhatsApp). | `test_el_drenado_general_no_toca_los_eventos_en_orden`, `test_los_eventos_en_orden_se_procesan_uno_tras_otro`, `test_dos_drenados_en_orden_no_corren_a_la_vez` |
| Un evento que agota sus reintentos se registra como error (llega a Sentry) y la fila conserva su `ultimo_error`. | `test_un_evento_que_agota_los_intentos_avisa_como_error` |
| Respaldo diario restaurable, verificado en una base nueva. | Paso **Respaldo y restauración verificada** del job del stack |

**Deuda**: las rutas de edición que aplican `model_dump(exclude_unset=True)` campo a campo (planes,
aliadas, familias y otras once) aceptan un `null` en un campo obligatorio. La base lo frena, y nada
se guarda, pero responde 409 «El registro ya existe o entra en conflicto con otro», que no dice lo
que pasó. Comprobado el 2026-11-18 en planes, aliadas y familias. Se cierra con la regla de
`backend/CLAUDE.md` (el schema no admite `None` en lo obligatorio, o el servicio lo ignora), como
ya hace `editar_plantilla`.

**Deuda**: el respaldo diario es solo de la base y no corre en ningún entorno desplegado. Los archivos
del almacenamiento no se respaldan, y el Postgres de staging solo tiene la copia diaria propia de Railway,
sin restauración probada (desde el 2026-12-06). Lo cierra la unidad 55, que espera al acceso a Google
Cloud y va antes de salir a producción (decidido con el usuario el 2026-12-06; las condiciones, en
[lo que falta en el código](pendiente-en-el-codigo.md)).

## Trazabilidad

| Regla | Guarda |
| --- | --- |
| Cada alta, edición, cambio de estado y borrado de lo auditable lo registra la base, con usuario y petición, aunque se haga por SQL; la bitácora no se edita. | `test_cada_tabla_auditable_e_inmutable_tiene_su_trigger`, `tests/test_auditoria.py` |
| Cada petición lleva `X-Request-ID`, que viaja a los registros y a la auditoría. | `tests/test_base_tecnica.py` |
| Cada mensaje enviado queda trazado por destinatario con su estado de entrega. | `tests/test_comunicaciones.py` |
| Los errores de la API y de los workers llegan a Sentry cuando hay `SENTRY_DSN`. | `configurar_sentry` en API y worker |

## Interoperabilidad y capacidad de integración

| Regla | Guarda |
| --- | --- |
| API REST versionada (`/api/v1`) y descrita por OpenAPI; el panel consume los mismos tipos. | `scripts/generar_tipos_frontend.py`, `npm run typecheck` |
| Formatos estándar: fechas ISO 8601 con zona, teléfonos E.164, UUID, JSON; exportables en CSV y Excel. | `CHECK` de teléfono en la base, `tests/test_dashboard.py` |
| Cada tercero detrás de un cliente en `app/integrations/`, configurado solo por variables; ningún dominio llama a una API externa por su cuenta. | Guarda de capas (las integraciones solo usan la base) |
| Los webhooks entrantes se validan por firma, responden rápido y encolan. **Excepción decidida con el usuario el 2026-12-03**: el de WhatsApp por 360dialog, que a un cliente directo no le firma ni le da direcciones fijas, se valida con una cabecera secreta larga, solo por HTTPS, comparada en tiempo constante y que se rota (unidad 63). | `tests/test_comunicaciones.py`, `tests/test_cartera.py` |
| `eventos_declarados()` es el catálogo de lo que el sistema emite: el punto de enganche de una integración nueva. | `test_cada_dominio_declara_los_eventos_que_publica` |

**Deuda**: no hay acceso para sistemas (credenciales de servicio o claves de API) ni
webhooks salientes; la API solo admite sesiones de personas. Es lo que pedirían la página
web, las hojas de cálculo, Google Calendar o las «APIs externas» de la Sección 9. Hay una
sola pasarela de pagos (`PAYMENTS_PROVIDER` solo admite `wompi`), y ya no es deuda: Wompi es la
pasarela decidida con el usuario el 2026-11-16. Ninguna integración se ha
validado contra el proveedor real desde el repositorio ([integraciones](integraciones.md); lo
que falta, en [pendientes externos](pendientes-externos.md)).

**Deuda (pruebas del panel)**: las peticiones de las pruebas se validan contra la API
(`src/test/contrato.ts`), pero las **respuestas simuladas no**: una simulación con un campo que la
API ya no devuelve deja pasar una pantalla que lo lee. Medido el 2026-12-10, de 5003 respuestas
simuladas, 49 campos que la API no tiene (en tareas, preventivos, adjuntos y recuentos de
interesados), que el panel no lee hoy. Validarlas en modo estricto pide antes limpiarlas.

## Sostenibilidad tecnológica

| Regla | Guarda |
| --- | --- |
| Dependencias con versión fija y lockfile; una transitiva que importa (seguridad, arranque) también se fija, con su motivo (`starlette`, `kombu`). | Revisión; `docker compose up --build` desde un clon limpio |
| Nada sin mantenimiento ni dependencias muertas (`python-jose` fuera; `zod` se quitó por no usarse). | Revisión; job de vulnerabilidades |
| Todo cambio llega con sus pruebas, la suite entera corre en el CI y la cobertura no baja. | Guardas de la sección *Invariante: el CI ejecuta todas las pruebas* del [`CLAUDE.md`](../CLAUDE.md) |
| El stack completo levanta con un comando desde un clon limpio. | Job **Stack con un solo comando** |
| Tecnología abierta y portable: PostgreSQL, Redis, almacenamiento compatible S3, contenedores; los datos de TIMU se exportan con `pg_dump` y los ficheros con cualquier cliente S3. | `infra/respaldos/` |

## Las guardas del CI

Sacada del [`CLAUDE.md`](../CLAUDE.md#invariante-el-ci-ejecuta-todas-las-pruebas-y-todas-pasan) el
2026-12-04, para aligerar lo que se carga en cada sesión. Son parte de las propias suites y ninguna se
desactiva; una nueva entra en esta tabla en el mismo cambio.

| Guarda | Qué hace fallar |
| --- | --- |
| `backend/tests/conftest.py` | Una prueba saltada o `xfail` (`pytest_sessionfinish`); una `unit` que usa la base o una con las dos marcas (`pytest_collection_modifyitems`); y, con `test_persistencia.py`, una suite conectada con un rol que salta las protecciones de la base (superusuario o `BYPASSRLS`): las pruebas usan `timu_app`, como la aplicación (`esquema`). |
| `backend/tests/test_persistencia.py` y `test_migraciones.py` | Que el modelo y la base dejen de decir lo mismo. Cada regla de «Persistencia» de `backend/CLAUDE.md` nombra su prueba (UUIDv7, enums y `CHECK`, conjuntos cerrados, claves foráneas a catálogos, grafos de estados, triggers de auditoría e inmutabilidad, `DELETE`, RLS y la matriz de `permisos_db.py`, caminos calientes de listados y del beat). Además: un valor por defecto de servidor que el modelo no declara, una migración que no se revierte, una llave de `publico` que ninguna política usa, un `restaurar.sh` que crea el rol distinto de las migraciones y un ciclo de llaves foráneas sin `use_alter` (`test_los_modelos_se_ordenan_sin_ciclos`). |
| `backend/tests/test_suite.py` | Una prueba del backend fuera de `tests/test_*.py`. |
| `backend/tests/test_promesas.py` | Una frase de promesa («te avisamos», «te escribimos», «recibe», «le llega», «se envía», «un asesor»…) del panel, del portal, del bot, de una plantilla o de una cadena del backend que no está en el registro (`backend/tests/promesas.py`), un texto registrado que ya no está en su fichero, una promesa verdadera sin una prueba que exista, y una falsa, dudosa o que depende de algo sin decirlo sin su fila del [inventario](inventario-de-promesas.md) y su unidad del plan (problema de diseño 16, unidad 8d-2). |
| `backend/tests/test_textos_de_la_familia.py` | Un texto que ve la familia y le nombra un perfil del equipo («Atención al Afiliado», «Comercial», «Administración», «Gerencia» y los nombres de antes): las pantallas del portal, las públicas y el ingreso, y las cadenas de los ficheros del backend que le llegan (`FICHEROS_PY`: el bot, el portal, el registro en línea, sus enlaces y el contrato). Se dice «el equipo de TIMU» o «TIMU» (decidido con el usuario el 2026-12-17). |
| `backend/tests/test_requisitos.py` | Una fila de la [auditoría](docs/auditoria-requisitos/README.md) que cumple sin una prueba con su ID (o sin su documento, si es Propuesta) y sin estar en `SIN_ATAR`, que solo encoge; un recuento desfasado; una fila abierta que no está en ningún problema ni en la tanda 17; un ID citado que no existe; una marca (`@pytest.mark.obligacion("6.10-05")`, o `obligacion('6.10-05')` en el panel) que no se puede leer, con un ID que no existe o entera en una fila que no cumple (lleva `parte`); y una prueba que una fila que cumple nombra y ya no existe (punto 5 del método). |
| `backend/tests/test_base_tecnica.py` | Un ajuste de `Settings` que no está en `backend/.env.example`, salvo los `*_OVERRIDE` (`test_cada_ajuste_de_la_configuracion_esta_en_el_env_de_ejemplo`). |
| `backend/tests/test_arquitectura.py` | Una capa que importa de otra superior, un dominio que usa el router de otro, una dependencia entre dominios que cierra un ciclo nuevo, una entrada de `CICLOS_CONOCIDOS` que ya no hace falta o un import de `app` dentro de una función. |
| `backend/tests/test_permisos.py` | Que la guarda de permisos deje de ver rutas que publica el OpenAPI (`test_la_guarda_recorre_todas_las_rutas_de_la_api`: pasó al subir a FastAPI 0.162, cuando `app.routes` dejó de listarlas). |
| Job **Vulnerabilidades conocidas** de `ci.yml` | Una dependencia de la API, el worker o el panel con una vulnerabilidad publicada; en las herramientas de npm, una alta o crítica fuera de `EXCEPCIONES_POR_PAQUETE` de `.github/scripts/auditar-npm.mjs` (con motivo y fecha, solo sin versión corregida), o una excepción que ya no hace falta. |
| `frontend/src/test/tokens.test.ts` | Un color escrito a mano en `frontend/src` fuera de `styles/tokens.css` (`#hex`, `rgb()`, `oklch()` o un nombre, también en `style={{}}` y en atributos SVG), un `var(--…)` sin definir, un `z-index` fuera de la escala `--capa-*`, o un radio o el espaciado de una etiqueta escritos a mano en lugar de `--r-…` y `--tracking-etiqueta`. |
| `frontend/e2e-stack/responsive.spec.ts` | Una ruta que a 375, 768, 900 o 1280 px desborda en horizontal, tiene un fallo de WCAG 2.2 A o AA según axe-core (contraste, nombre con el texto visible, enlaces solo por color, tamaño de los objetivos, teclado…) o salta un nivel de encabezado; o una pantalla de `App.tsx` que el recorrido no abre. Mide cada pestaña (`pestanas: true`), cada sección de un índice por su dirección (`secciones`) y cada ficha que la pantalla abre desde la URL (`fichas`, con un registro de `datos_demo`); ante un 429 espera a `Retry-After` y vuelve a cargar, y si persiste falla en vez de medir una pantalla de error. Sin lista de excepciones: un fallo se arregla. |
| `frontend/e2e/publicas.spec.ts` | La encuesta, la verificación del carnet o el registro en línea que, con la API interceptada, desbordan o tienen un fallo de WCAG 2.2 A o AA a 375 o 1280 px. |
| `frontend/e2e-stack/recorridos.spec.ts` (ficha de familia) | Barras o línea pintadas sobre una ventana abierta, un control que se estira junto a un campo con ayuda, el pie de una ventana recortado o más de una acción verde llena por pestaña. |
| `frontend/src/test/arquitectura.test.ts` y `no-restricted-imports` de ESLint | Un import a un fichero interno de otro dominio del panel (por alias o por ruta relativa), un `index.ts` que reexporta algo ajeno, la base o `auth`/`catalogos` dependiendo de un dominio, un espacio de entrada importado fuera de `App.tsx` o un ciclo entre dominios. |
| `frontend/src/test/suite.test.ts` | Una prueba del panel fuera de los patrones de Vitest (`src/**/*.{test,spec}.ts(x)`) o de Playwright (`e2e/`, `e2e-stack/`), o desactivada con `.only`, `.skip`, `.todo` o `.fixme`. |
| `frontend/src/test/setup.ts` | Una petición que ninguna prueba simuló con MSW: la prueba falla en lugar de seguir en verde con un error de red que nadie miró (los catálogos comunes van en `src/test/handlers.ts`). Al terminar cada prueba deja salir y responder lo que estaba en vuelo antes de restaurar los handlers; si no, se lo cobraba a la siguiente. |
| `frontend/src/test/setup.ts` con `contrato.ts` | Una petición de una prueba del panel que la API real rechaza o ignora en silencio: una ruta o un método que no tiene, un parámetro o un campo que no conoce, una lista con corchetes (`area[]=`), un valor fuera de los que admite o un campo obligatorio que falta. Valida contra `src/test/contrato-api.json`, que sale del OpenAPI; una simulación con MSW ya no tapa una petición mal armada (así se escapó el Inicio de Comercial, 2026-12-09). |
| `backend/tests/test_base_tecnica.py` (`test_los_tipos_y_el_contrato_del_panel_estan_al_dia`) | `frontend/src/types/api.ts` o `frontend/src/test/contrato-api.json` desfasados del OpenAPI: un schema, un parámetro o un valor que cambia sin correr `scripts/generar_tipos_frontend.py`. |
| `forbidOnly` de `frontend/playwright.config.ts` y `playwright.stack.config.ts` | Un `.only` en e2e cuando corre en CI. |
| Umbrales de cobertura | Que la cobertura baje del mínimo (los del [`CLAUDE.md`](../CLAUDE.md#invariante-el-ci-ejecuta-todas-las-pruebas-y-todas-pasan)). |
| Umbrales `count>0` de `infra/carga/recorrido.js` | Una prueba de carga que no llegó a hacer peticiones: sin muestras, k6 da por cumplido cualquier umbral de tiempos. |
| `MINIMOS` de `backend/scripts/operacion_demo.py` | Una siembra de la operación por debajo de sus mínimos (rutas, visitas, encuestas respondidas, remisiones atendidas…): `Cliente.post` solo avisa de un error y sigue, y sin esto un cambio en la API podría vaciar la operación sin que nadie lo viera. |
