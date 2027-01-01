# Despliegue de staging en Railway

Staging es el entorno de pruebas desplegado: el proyecto `timu` del workspace «Luis Seoanes's
Projects» de Railway, entorno `staging`. Lo usa el equipo para ver la plataforma fuera de local, con
los datos de demostración. El entorno `production` del mismo proyecto está vacío: dónde va producción
está por decidir ([costos de infraestructura](costos-infraestructura.md) recomienda Google Cloud).

| Qué | Dónde |
| --- | --- |
| Panel, portal y páginas públicas | <https://web-staging-8bfb.up.railway.app> |
| API (salud) | <https://api-staging-744d.up.railway.app/health> |

## Cómo llega un cambio: autodeploy desde `main`

> **Conectado el 2026-11-19**: Luis instaló la app de GitHub de Railway y conectó los tres
> servicios. Comprobado con `c8ae0ea`: los despliegues esperaron en `WAITING` hasta que el CI salió
> en verde y luego se construyeron solos; con `9a00165`, que solo tocaba `frontend/`, `api` y
> `worker` quedaron en `SKIPPED` por sus *watch patterns*.

Cada servicio con código está conectado al repositorio `luisseoanes/Timu`, rama `main`, con
**«Wait for CI»**: Railway ve el empuje, espera a que el CI de ese commit termine en verde y solo
entonces construye y despliega. Así a staging no llega nada que no haya pasado la batería completa,
igual que el release. Si el CI sale rojo, staging se queda como estaba.

Cada servicio solo se vuelve a desplegar si el empuje toca su carpeta (*watch patterns*): un cambio
del panel no reinicia la API.

- **Espera también al release**: con `b8332f5` (2026-11-20) el despliegue se creó en el empuje
  (02:21:58), esperó en `WAITING` y empezó a construir a las 02:40:25, diez segundos después de que
  terminara «Publicar» (02:40:15).
- **Un servicio puede quedarse atrás**: las *watch patterns* miran solo el commit que llega, no lo
  que no se desplegó antes. Si un commit que toca `frontend/` sale con el CI rojo y el siguiente
  verde solo toca `backend/`, `web` queda en `SKIPPED` y staging sirve el panel viejo contra la API
  nueva (pasó con `9c54fe6` y `b8332f5`). Tras un CI rojo, compara el commit del último despliegue
  `SUCCESS` de cada servicio con `main` y despliega a mano el que se quedó atrás.
- **Pasa también con el CI en verde**, si el último commit del empuje no toca la carpeta del servicio. Un empuje
  que termina en documentación o en pruebas del panel deja `api` y `worker` en `SKIPPED`, aunque los anteriores
  traigan una migración (el 2026-12-22 y el 2026-12-24). Se despliegan a mano, primero `api`, que es quien migra:

  ```bash
  railway redeploy -p $P -s api -e staging --commit <sha completo> -y      # con el corto, «No commit found»
  railway redeploy -p $P -s worker -e staging --commit <sha completo> -y   # cuando `api` esté en SUCCESS
  ```

| Servicio | Carpeta raíz | Imagen | Arranque | Se despliega si cambia |
| --- | --- | --- | --- | --- |
| `api` | `/backend` | `Dockerfile` | `uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips=*`, con `python -m scripts.inicializar` antes (*pre-deploy*) y healthcheck en `/health/live` | `/backend/**` |
| `worker` | `/backend` | `Dockerfile` con `REQUIREMENTS=requirements-worker.txt` (OR-Tools) | `celery -A app.workers.celery_app.celery_app worker -B -l info --pool=solo` | `/backend/**` |
| `web` | `/frontend` | `Dockerfile.despliegue`: `npm run build` y Caddy sirve `dist/` | el de la imagen (Caddy, en `PORT`); healthcheck en `/` | `/frontend/**` |
| `Postgres` | — | `ghcr.io/railwayapp-templates/postgres-ssl:18`, con volumen y copia diaria de Railway (desde el 2026-12-06) | — | — |
| `Redis` | — | `redis:8.2`, con volumen | — | — |

- **El panel se sirve compilado** (`frontend/Dockerfile.despliegue` y `frontend/Caddyfile`), no con el
  servidor de Vite del compose. Caddy manda `/api/*` a la API por la red privada
  (`API_INTERNA=http://${{api.RAILWAY_PRIVATE_DOMAIN}}:8000`), así que la cookie de sesión es del
  mismo dominio que el panel, como en local. El job «Stack con un solo comando» del CI construye esa
  imagen y comprueba que sirve una ruta del panel y una de la API: un fallo suyo se ve antes de
  desplegar.
- **`beat` no tiene despliegue**: el programador va dentro del `worker` (`-B`, con un solo proceso).
  En staging alcanza; con más de una réplica del worker habría que volver a separarlo.
- **Adjuntos** en el bucket de Railway del proyecto (`STORAGE_*`); `inicializar` comprueba que exista.
- **`api` y `web` duermen sin tráfico**: Railway las detiene y su último despliegue sale como `SLEEPING`
  (en `railway deployment list` y en el panel); están desplegadas, no fallidas, y la primera petición
  las despierta en unos segundos. Visto el 2026-12-06. Un monitor externo que consulte `/health` cada
  pocos minutos (unidad 56) las mantendría despiertas, y eso se paga.
- **Respaldos**: el volumen del `Postgres` tiene la copia diaria propia de Railway desde el 2026-12-06
  (en el panel, *Backups* del servicio; se restaura desde allí, y esa restauración no se prueba en el
  CI). El respaldo propio (base y archivos, con restauración probada) es la unidad 55,
  que espera al acceso a Google Cloud y no se montará aquí (decidido el 2026-12-06); los adjuntos no
  tienen copia. **Por eso en staging no entra ningún dato real**: solo los de `datos_demo`.
- **WhatsApp por 360dialog** (unidad 63): staging arranca sin él, porque sus variables solo las exige
  producción. Para probarlo con el entorno de pruebas de 360dialog (una clave que se pide escribiendo
  `START` a su número, con un solo destinatario y 25 peticiones), en las variables de `api` y de
  `worker`: `WHATSAPP_API_KEY_ATENCION` o `WHATSAPP_API_KEY_COMERCIAL` (la clave, en el número que
  se quiera probar), `WHATSAPP_PRUEBAS=true`, `WHATSAPP_WEBHOOK_SECRETO` (32
  caracteres o más, al azar) y `WHATSAPP_WEBHOOK_URL=https://api-staging-744d.up.railway.app/api/v1/webhooks/whatsapp`.
  En el siguiente despliegue, `inicializar` configura en 360dialog esa dirección más `/atencion` o
  `/comercial`. Las variables de la
  conexión directa con Meta (`WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_ACCESS_TOKEN`,
  `WHATSAPP_VERIFY_TOKEN`, `WHATSAPP_API_VERSION`, `WHATSAPP_APP_SECRET`) ya no se leen y se pueden
  borrar. **Comprobado el 2026-12-04**: el entorno de pruebas acepta la cabecera `Authorization` al
  configurar el webhook y la reenvía en cada llamada.
  **Pero no conviene probarlo en staging**: `datos_demo` deja aprobadas las plantillas de los avisos,
  y con la clave puesta los procesos diarios intentarían enviarlas a las familias de la siembra.
  El entorno de pruebas cuenta toda petición de envío, también las rechazadas (solo admite un
  destinatario), y sus 25 se gastarían solas. Se prueba en local, en un proyecto aparte sin la
  siembra (`docker compose -p timu-verificacion up --build -d`), con un túnel HTTPS hacia la API
  (`cloudflared tunnel --url http://localhost:<TIMU_API_PORT>`) y la clave del número
  (`WHATSAPP_API_KEY_COMERCIAL` para probar el bot),
  `WHATSAPP_PRUEBAS=true`, `WHATSAPP_WEBHOOK_SECRETO` y `WHATSAPP_WEBHOOK_URL` (la del túnel más
  `/api/v1/webhooks/whatsapp`) en un compose aparte para `api`, `worker` e `inicializar`. Mientras
  la clave esté en `backend/.env`, `pytest` se lanza con esa variable vacía delante: la suite lee
  ese fichero.

La configuración de cada servicio vive en Railway, no en el repositorio (decidido con el usuario el
2026-11-19: Railway retiró `railway.toml`, y la infraestructura como código se deja para cuando se
decida producción). Si se pierde o alguien la cambia en el panel, se rehace con
`railway environment edit` (CLI 5.75 o más reciente), servicio por servicio:

```bash
P=81bb4162-490d-4550-85a3-883a01332605   # proyecto timu
railway environment edit -p $P -e staging \
  -s api source.repo luisseoanes/Timu -s api source.branch main \
  -s api source.rootDirectory /backend -s api source.checkSuites true \
  -s api build.builder DOCKERFILE -s api build.dockerfilePath Dockerfile \
  -s api build.watchPatterns '["/backend/**"]' \
  -m "api desde GitHub con Wait for CI"
# worker: lo mismo con -s worker …; web: rootDirectory /frontend, dockerfilePath
# Dockerfile.despliegue, watchPatterns ["/frontend/**"] y la variable API_INTERNA.
```

Conectar un servicio al repositorio necesita la app de GitHub de Railway instalada en la cuenta
de `luisseoanes` con acceso a `Timu`, y la cuenta de Railway de quien conecta vinculada a GitHub.

## Migraciones: llegan solas, nunca a mano

El *pre-deploy* de `api` corre `python -m scripts.inicializar` antes de arrancar la versión nueva:
`alembic upgrade head`, el rol de la aplicación, los catálogos, el administrador y el bucket. Una
migración que se empuja a `main` llega a staging en el despliegue de ese commit, sin ningún paso
más. Si falla, el despliegue falla y la API anterior sigue sirviendo.

Por eso, desde que existe staging:

- **Una migración se escribe como si hubiera datos reales** ([plan de
  persistencia](registros/plan-persistencia.md)): staging tiene datos que no se regeneran en cada
  arranque, y una migración que solo funciona sobre una base vacía rompe el despliegue.
- **Nunca se aplica una migración a mano en staging** ni se edita una ya empujada: lo que está en
  `main` es lo que hay en la base.
- **Una variable que `Settings` exige en staging** (`OBLIGATORIAS`, `_validar_ambiente`) se pone en
  Railway antes de empujar el cambio que la pide: si no, `inicializar` no arranca y el despliegue
  falla.

## Datos: vaciar y volver a sembrar

Staging lleva los mismos datos de demostración que local: `datos_demo` y `operacion_demo`, que
corren en `local` y en `staging` y se niegan en cualquier otro ambiente. En staging el administrador
entra con `ADMIN_PASSWORD_INICIAL` (variable de `api`), no con la clave de desarrollo; el resto del
equipo de prueba, con `demo12345`, como en local. **Las claves de demostración son públicas**: en
staging no se guarda nada real.

Para empezar de cero (borra todo lo de staging). Hace falta una clave SSH registrada en Railway
(`railway ssh keys add`):

```bash
P=81bb4162-490d-4550-85a3-883a01332605
ssh_api() { railway ssh -p $P -e staging -s api -- "$@"; }
API=https://api-staging-744d.up.railway.app/api/v1
ssh_api python -m scripts.vaciar_staging --confirmar staging   # esquema public y bucket
ssh_api python -m scripts.inicializar                          # migraciones desde la 0001, admin
ssh_api sh -c "DEMO_API=$API python -m scripts.datos_demo"     # ~1 min
ssh_api sh -c "DEMO_API=$API nohup python -m scripts.operacion_demo > /tmp/operacion.log 2>&1 &"
ssh_api tail -n 3 /tmp/operacion.log   # ~10 min, hasta «Listo: … rutas, … visitas…» y sin «quedó corta»
```

- **`DEMO_API` va con la URL pública de la API, en HTTPS**: staging tiene `COOKIE_SECURE=true`, y
  contra `http://localhost:8000` el script ingresa pero su cliente no vuelve a mandar la cookie (todo
  da 401).
- **La primera petición a la API desplegada tras vaciar e `inicializar` da 500**
  (`InvalidCachedStatementError`: sus planes cacheados son del esquema anterior). SQLAlchemy
  descarta la caché al fallar, así que basta repetir `datos_demo`; o redesplegar la API antes de
  sembrar. Pasó el 2026-12-09.
- **Los planes los crea `datos_demo`**: desplegado, `seed` no los crea (los da de alta
  Administración). El script crea por la API el de TIMU que falte, completa y activa el que esté vacío, y
  devuelve a los activos los beneficios, adicionales, condiciones y ciudades de la siembra. **Pisa lo que TIMU haya
  editado en esos tres**, así que antes de correrlo se mira la auditoría de los planes.
- `operacion_demo` va en segundo plano porque la sesión SSH se corta antes de que termine. El
  contenedor no tiene `ps` ni `pgrep`: se sabe que terminó por el registro. «Listo» sale antes de
  comprobar los mínimos; si alguno queda corto, después escribe «La operación quedó corta» y el
  script termina con error.
- Todo comando `railway` lleva `-p $P`: este repositorio no tiene un proyecto enlazado.
- **`railway ssh` puede quedarse abierto después de terminar** el comando (2026-12-24), y lo que va detrás no
  corre. Va solo y con un tope, `timeout 90 railway ssh …`.
- **Un script propio** (corregir un dato sin vaciar) se manda en base64, porque las comillas anidadas se
  pierden por SSH. Primero uno que solo mire, y después el que cambia:

  ```bash
  B=$(base64 -w0 mi_script.py)   # con `import app.models` y `sesion_worker`, que audita el cambio
  ssh_api sh -c "echo $B | base64 -d > /tmp/x.py && cd /app && PYTHONPATH=/app python /tmp/x.py"
  ```
- **`datos_demo` reconoce lo sembrado por su nombre**: lo que cambió de nombre en la siembra se
  renombra antes en staging, o sale duplicado (los aliados, el 2026-12-21).
- Las fechas son relativas al día en que se siembra: la ruta de la médica de `datos_demo` cae en el
  primer día con cupo de esa semana, y con los días se queda en el pasado. Y la mora corre: Ana, que
  se siembra debiendo una semana, se congela, y a los 30 días la regla la cancela. Volver a correr
  `datos_demo` le da un contrato nuevo ([datos de demostración](datos-de-demostracion.md)).

## Lo que queda abierto

- **La IP de quien llega**: la API confía en cualquier `X-Forwarded-For` (`--forwarded-allow-ips=*`),
  y su dominio público sigue abierto, así que los límites por IP de ingreso se pueden saltar
  falseando esa cabecera. En staging se acepta; antes de producción, la API deja de tener dominio
  público y solo confía en el proxy del panel.
- **Producción**: el entorno `production` de Railway está vacío y no se despliega desde aquí.
