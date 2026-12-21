# La portada pública

La raíz de `timu.com.co` (`/`) y la página de cada plan (`/planes/<plan>`): el punto de acceso a todo
(afiliarse, el portal de familias, el panel del equipo y el de la clínica aliada) y lo que decía la
web de WordPress que sustituye. Cruza cinco dominios (`planes`, `aliadas`, `institucional`,
`comercial` y `publico`) y los dos lados, y ninguno de los dos lo cuenta entero. La composición está
en [`DESIGN.md`](../DESIGN.md) («La portada pública y la página de cada plan»), las decisiones en su
contrato (`.impeccable/surfaces/frontend-src-features-publico-portadapage-tsx.md`) y su historia en
la [hoja de ruta](hoja-de-ruta-rediseno.md) (`R3-PUB-04`).

## De dónde sale cada cosa

Nada de lo que dice la portada está escrito en el panel: todo lo edita Administración y lo lee la
API pública, sin sesión.

| Sección | Lo que muestra | Lo escribe | API pública |
| --- | --- | --- | --- |
| Primera pantalla | Las fotos del equipo, los planes en su color con lo menos que paga un peludo y «Arma tu plan» (ciudad, perros y gatos) | Administración → Planes (tarifas y color) | `GET /afiliaciones/registro/ciudades` y `/planes?ciudad=` |
| Planes | El comparador: precio, cada servicio, los adicionales y las condiciones | Administración → Planes: cada beneficio con su tope por episodio, carencia y detalle, y el bloque «Beneficios adicionales» | `GET /afiliaciones/registro/planes?ciudad=` |
| La red TIMU | Una estación por barrio, la clínica de TIMU como intercambio, el ramal a casa y los servicios sin sede | Administración → Aliadas, bloque «En la portada» de cada una (si sale, tipo, 24 horas, barrio, horario, presentación, orden y logo) | `GET /aliadas/publicas` |
| Quiénes somos y el pie | Presentación, misión, visión, valores, razón social y NIT | Administración → Datos de TIMU | `GET /institucional` |
| Contacto | WhatsApp, teléfonos, correo, la clínica, horarios, redes y el formulario | Administración → Datos de TIMU | `GET /institucional` y `POST /comercial/contacto` |
| Cada plan | Su línea con un servicio por estación, lo que cubre, los adicionales, lo que paga por peludos y por adelantado en cada ciudad y sus condiciones | Administración → Planes | `GET /afiliaciones/registro/planes?ciudad=` |

Una sección sin datos no se inventa: un campo de Datos de TIMU vacío no se muestra, sin aliadas en
la portada no hay red, y en una ciudad sin planes se dice «Aún no vendemos planes en esta ciudad».

## Lo que manda la API

- **Las reglas de la red** (`redTimu`, `frontend/src/features/publico/portada.ts`): las aliadas salen
  en el orden de Administración, y las seguidas del mismo barrio comparten estación. Un municipio
  sin barrios en la red es una estación; en uno que ya los tiene, una aliada sin barrio va con los
  servicios. Los especialistas, la farmacia y la funeraria no tienen sede abierta y van aparte. La
  clínica de TIMU es la estación cuyo barrio aparece en el suyo («Los Conquistadores, Laureles» está
  en «Laureles»), o una propia al principio. El ramal a casa sale si algún plan trae
  `consulta_domiciliaria`.
- **El precio**: lo menos que paga un peludo al mes con los peludos de la familia (desde 4, la
  tarifa de 4), de las tarifas del catálogo; el total exacto lo da después la cotización del
  registro.
- **Del contacto a Comercial**: `POST /comercial/contacto` crea o actualiza el interesado (origen
  «web»), guarda el mensaje (los últimos veinte, en `datos.mensajes_web`) y la autorización de datos
  con su texto y su fecha, y deja la tarea «Responder el mensaje de la web de…». Exige celular o
  correo; con el campo trampa lleno responde lo mismo y no guarda nada. La ficha del interesado en
  Comercial muestra lo que escribió.
- **A la afiliación con lo elegido**: «Ver mis planes» y «Afiliar a mi peludo con…» abren
  `/afiliacion?ciudad=…&perros=…&gatos=…&plan=<id>`, y el registro arranca con esa manada.

## Las direcciones

- **El panel del equipo vive en `/panel`**; sus direcciones viejas (`/familias/…`, `/cartera`…)
  llevan a `/panel/…` (`AlPanel`, `src/routes/modulos.ts`).
- **La web de WordPress** (`DeLaWebVieja`, `src/routes/WebVieja.tsx`): `/planes/`, `/aliados/`,
  `/nosotros/` y `/contactanos/` llevan a su sección de la portada (`/#planes`, `/#aliadas`…), y
  `/service/plan-<plan>/` a `/planes/<plan>`. La ruta de un plan es su código con guiones
  (`colita_feliz` → `/planes/colita-feliz`).
- **`/` es pública por comparación exacta** en `PAGINAS_PUBLICAS` (`src/api/client.ts`): como
  prefijo, lo sería todo.

## Lo provisional

**La composición de hoy no es la definitiva** (decidido con el usuario el 2026-12-14). El diseño lo
entrega una diseñadora y se aplica después, con los cambios que pida TIMU (textos, fotos, composición o
secciones, también una sección propia para la clínica). TIMU eligió ese día cambiar el dominio cuando la
portada esté lista y revisada (opción A de [integraciones para TIMU](integraciones-timu.md)). Lo que
sigue describe la de hoy.

En local y en staging, `datos_demo` siembra lo que dice hoy la web de TIMU (`backend/scripts/datos_portada.py`,
ver [datos de demostración](datos-de-demostracion.md)). En producción todo empieza vacío y lo escribe
Administración. **Antes de publicarla en el dominio** hace falta lo de TIMU, en
[pendientes externos](pendientes-externos.md): confirmar esos valores (el horario de la clínica
llegó con dos versiones), las aliadas vigentes y sus logos, el WhatsApp real y volver
a alojar la política de datos, cuyo enlace actual muere con WordPress (la subirá Administración a la
plataforma, decidido el 2026-12-14, en [lo que falta en el código](pendiente-en-el-codigo.md)). El permiso de las personas
de las fotos del equipo y la licencia de las fotos de las piezas impresas están resueltos
(2026-11-24). Las fotos y su procedencia:
`frontend/src/assets/portada/README.md`.

## Los 18 aliados de la página nueva

La ficha de cada uno, reunida el 2026-12-20 y puesta al día con lo que TIMU respondió el
2026-12-21. Sale de sus mensajes, que mandan donde dicen algo, y de su
[página de aliados](https://timu.com.co/aliados/), leída el 2026-12-20, sin los cuatro que TIMU dio de baja el
2026-12-21. Va en el orden de la red, de norte
a sur, y al final los que no tienen sede abierta. La columna «Siembra» dice cómo está en
`ALIADAS` (`backend/scripts/datos_portada.py`).

| Aliado | Tipo | Dónde | Teléfono | Horario | Siembra |
| --- | --- | --- | --- | --- | --- |
| The Dog's Club | Hotel y guardería | Girardota, con ruta de transporte. Sin dirección | 301 336 5229 | Falta | Sembrada. TIMU lo llama guardería |
| Clínica veterinaria Catper | Clínica | Diagonal 53 # 43-54, Ciudad Niquía, Bello | 323 281 3374 | Lunes a sábado de 10:00 a. m. a 8:00 p. m. | Sembrada |
| Hospital Veterinario Universidad de Antioquia | Clínica | Carrera 75 # 65-87, bloque 41, sede Robledo, Medellín | 301 553 1096 | Lunes a viernes de 8:00 a. m. a 5:00 p. m., sábados de 8:00 a. m. a 4:00 p. m. | Sembrada |
| CVA Centro Veterinario La América | Clínica | Carrera 84 # 44c-40, La América, Medellín | 313 467 2337 | Lunes a viernes de 9:00 a. m. a 8:00 p. m., sábados de 9:00 a. m. a 6:00 p. m., domingos de 9:00 a. m. a 3:00 p. m. | Sembrada |
| Clínica Veterinaria Mira Bosques | Clínica | Carrera 86 # 34-4, Laureles, detrás de la Universidad Adventista, Medellín | (604) 253 6999 y 300 430 5499 | 24 horas | Sembrada, sin el celular. Tiene especialista en dermatología |
| Clínica Veterinaria Integral Vet | Clínica | Calle 15 sur # 48-144, Aguacatala, cerca de la estación del metro, Medellín | (604) 506 0790 y 305 227 6909 | 24 horas | Sembrada, sin el fijo |
| Clínica veterinaria La Vete | Clínica | Carrera 56 # 34-47, Samaria, Itagüí | (604) 281 2058 | 24 horas | Sembrada. TIMU confirmó esta dirección y no la de la web |
| Centro Veterinario Agrosanti | Clínica | Calle 77 # 50-30, Santa María, Itagüí, cerca de la entrada peatonal de la Mayorista | (604) 433 4974 | Lunes a sábado de 10:00 a. m. a 7:00 p. m. | Sembrada |
| Clínica Veterinaria Vida Animal | Clínica | Calle 39 sur # 43a-26, Alcalá, Envigado | 314 723 4881 | 24 horas | Sembrada |
| Amascotas | Peluquería y tienda veterinaria | Calle 39a sur # 46-24, Alcalá, Envigado | 350 627 6400 | Lunes a sábado de 10:00 a. m. a 7:00 p. m. | Sembrada como peluquería, y su presentación dice las dos cosas |
| Clínica Veterinaria Elemental | Clínica | Transversal 36 sur # 29-92, La Sebastiana, Envigado | 313 798 1817 | 24 horas | Sembrada |
| Clínica veterinaria LIVET | Clínica | Calle 75 sur # 38a-17, vía a la doctora, primer piso del edificio Jordania Real, Sabaneta | (604) 494 9277 y WhatsApp 300 407 4393 | Lunes a sábado de 9:00 a. m. a 6:00 p. m. | Sembrada, sin el celular |
| Clínica veterinaria Kahuana | Clínica | Carrera 57 # 76b sur-12, La Estrella | 300 388 9231 | Lunes a viernes de 10:00 a. m. a 7:00 p. m., sábados de 10:00 a. m. a 5:00 p. m. | Sembrada |
| Safari campamento de mascotas | Guardería | Santa Elena, Medellín, con ruta de transporte. Sin dirección | 302 261 1480 | Falta | Sembrada |
| Dr. Henry González | Especialista | Oftalmología de perros y gatos. La web dice medicina interna y cirugía de pequeñas especies, con diplomado en oftalmología | Falta | Lunes a viernes de 8:00 a. m. a 6:00 p. m. | Sembrado |
| AnesVet | Especialista | Anestesia segura | Falta | Lunes a sábado de 9:00 a. m. a 7:00 p. m. | Sembrado |
| Berny | Farmacia veterinaria | Sin dirección | 304 460 5955 | Falta | Sembrada. La ciudad (Medellín) es la de la farmacia sin nombre de la web, a la que sustituye |
| Trafunpet | Funeraria | Transporte y funeraria para mascotas. Sin dirección | 305 356 4555 | 24 horas | Sembrada |

- **Lo que falta no se le vuelve a pedir a TIMU** (decidido con el usuario el 2026-12-21). Los horarios de
  The Dog's Club, Safari y Berny, y los teléfonos del Dr. Henry González y de AnesVet, los escribe quien
  administre los aliados en el editor. Mientras, salen sin ellos.
- **El fijo lleva el 604**, que el mensaje omite en La Vete y LIVET. La Vete lo trae en la web, y el de
  LIVET se completa por estar en Sabaneta.
- **Lo que hoy no cabe en la aliada.** Guarda un solo teléfono (tres traen dos) y un solo
  tipo, sin «tienda» (Amascotas es peluquería y tienda). Lo resuelve el [editor de aliados](#el-editor-de-aliados-lo-decidido).
- **`datos_demo` solo crea las que faltan, por su nombre.** Donde ya están sembradas, un cambio se hace en
  Administración, Aliadas, o volviendo a sembrar. «Peluquería Amascotas» y «Farmacia veterinaria
  domiciliaria» cambiaron de nombre, así que se renombran antes (Amascotas y Berny) o salen duplicadas.
- **Los logos** son marcas de terceros y no van al repositorio. Se guardan en
  `entregas-timu/recibidos/2026-12-19-logos-aliados/` y los sube Administración.
- **Las cuatro que TIMU dio de baja** están desactivadas en local y en staging desde el 2026-12-21.
- **La aliada de Bogotá** no está en la lista. Falta saber si sale.

### Los logos, lo que se sabe

Primera revisión del usuario, el 2026-12-20. Los demás no se han revisado, y se retoma al cargar los
aliados. El que no tenga logo sale con su nombre.

| Aliado | Su logo |
| --- | --- |
| Clínica veterinaria La Vete | En muy mala resolución, hace falta uno mejor |
| Centro Veterinario Agrosanti | En muy mala resolución, hace falta uno mejor |
| Amascotas | En muy mala calidad. Google Maps lo daba por cerrado el 2026-12-20, y TIMU lo confirmó como aliado el 2026-12-21 |

## El editor de aliados, lo decidido

Aprobado por el usuario el 2026-12-21 y sin construir. Va después de la parte 4 de la unidad 72b, en esa
sesión o en otra. Existe para que TIMU administre sus aliados sin pasar por nosotros, así que contempla
todos los casos de cada campo. Cuando esté, el usuario lo prueba y se ajusta lo que haga falta.

| Qué | Lo decidido |
| --- | --- |
| Quién | El perfil Administración, que ya lleva los convenios (`redAliadas`), y no el Administrador de la plataforma |
| Dónde | Una sola ventana «Editar aliado» con apartados. Sustituye a «Editar cómo sale en la portada» |
| Todos los campos | También los que hoy no se corrigen en el panel (nombre, dirección, teléfono, correo y servicios) ni en la API (ciudad y NIT) |
| Teléfonos | Varios, cada uno fijo o celular, con la marca de WhatsApp |
| Horario | Por días, con varias franjas, cerrado, 24 horas, festivos y una nota. El texto se arma solo |
| Qué es | Varios tipos a la vez, con «tienda» incluida |
| Dónde atiende | En su sede, a domicilio o sin sede. Hoy se deduce del tipo (`SIN_SEDE`, `portada.ts`) |
| Dirección | El barrio y cómo llegar, aparte |
| Logo | Subir, cambiar y quitar, como hoy, y un aviso si la imagen es pequeña |
| Eliminar | Sale de todas las listas, se cierra el acceso de su usuario y se conserva el historial (la base no borra datos de negocio). Con remisiones por usar no deja, y dice cuántas. **Antes, una ventana advierte de lo que va a pasar** y pide confirmarlo |
| Partes | Primero los datos y la API, después la pantalla |

La portada sigue como está hasta el rediseño, y la API entrega los datos separados.

### Para el rediseño, los aliados cambian solos

**Lo que hay que mirar al aplicar el diseño de la diseñadora** (pedido por el usuario el 2026-12-21). La
lista ya no es fija. Administración agrega, quita y edita aliados cuando quiera, y el diseño tiene que
aguantarlo sin romperse.

- **Un carrusel de logos**, probable, solo toma los logos. Falta decidir qué hace con el que no tiene.
- **La sección propia de los aliados** es la delicada. Se prueba con pocos y con muchos, con nombres,
  direcciones y horarios largos, con varios teléfonos y tipos, y con los que no tienen logo, dirección,
  teléfono, horario ni sede.

## Dónde se prueba

- **Vitest**: `frontend/src/features/publico/portada.test.tsx` (la red, los precios, «Arma tu plan»,
  el contacto y la página del plan), `registro.test.tsx` (el registro con la manada de la portada),
  `src/routes/WebVieja.test.tsx` y `src/api/client.test.ts` (`/` y `/planes` públicas). En
  Administración, `planes-adicionales.test.tsx`, `datos-timu.test.tsx` y
  `aliadas-en-portada.test.tsx`.
- **Backend**: `test_institucional.py`, `test_aliadas.py` (las públicas y el logo) y
  `test_comercial.py` (el contacto de la web).
- **Contra el stack**: el barrido responsive mide `/` y `/planes/:plan`, y un recorrido va de la
  portada al registro con la manada armada y de la dirección vieja de un plan a su página
  (`e2e-stack/recorridos.spec.ts`).
