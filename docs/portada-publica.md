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

## Los 22 aliados de la página nueva

La ficha de cada uno, reunida el 2026-12-20 para cargarla con el diseño definitivo. Sale del mensaje de
TIMU del 2026-12-16, que manda donde los dos dicen algo, y de su
[página de aliados](https://timu.com.co/aliados/), leída el 2026-12-20. Va en el orden de la red, de norte
a sur, y al final los que no tienen sede abierta. La columna «Siembra» dice qué hacer con
`ALIADAS` (`backend/scripts/datos_portada.py`).

| Aliado | Tipo | Dónde | Teléfono | Horario | Siembra |
| --- | --- | --- | --- | --- | --- |
| The Dog's Club | Hotel y guardería | Girardota, con ruta de transporte. Sin dirección | 301 336 5229 | Falta | Ya está. TIMU lo llama guardería |
| Clínica veterinaria Catper | Clínica | Diagonal 53 # 43-54, Ciudad Niquía, Bello | 323 281 3374 | Lunes a sábado de 10:00 a. m. a 8:00 p. m. | **Nueva** |
| Clínica Veterinaria Cabañitas | Clínica | Calle 23 # 57a-16, Bello | 304 222 3956 | Lunes a viernes de 10:00 a. m. a 7:00 p. m., sábados de 10:00 a. m. a 6:00 p. m. | Ya está |
| Hospital Veterinario Universidad de Antioquia | Clínica | Carrera 75 # 65-87, bloque 41, sede Robledo, Medellín | 301 553 1096 | Lunes a viernes de 8:00 a. m. a 5:00 p. m., sábados de 8:00 a. m. a 4:00 p. m. | **Nueva** |
| Centro Veterinario Buenos Aires | Clínica | Calle 49 # 30-45, avenida Ayacucho, diagonal a la estación del tranvía de Buenos Aires, Medellín | (604) 269 3066 | Falta | Ya está |
| CVA Centro Veterinario La América | Clínica | Carrera 84 # 44c-40, La América, Medellín | 313 467 2337 | Lunes a viernes de 9:00 a. m. a 8:00 p. m., sábados de 9:00 a. m. a 6:00 p. m., domingos de 9:00 a. m. a 3:00 p. m. | **Nueva** |
| Clínica Veterinaria Mira Bosques | Clínica | Carrera 86 # 34-4, Laureles, detrás de la Universidad Adventista, Medellín | (604) 253 6999 y 300 430 5499 | 24 horas | **Cambia**, faltan las 24 horas y el celular. Tiene especialista en dermatología |
| Consultorio médico Macarena | Clínica | Calle 35 # 73a-22, Laureles, Medellín | 310 595 5825 | Lunes a sábado de 10:00 a. m. a 7:00 p. m., domingos de 10:00 a. m. a 2:00 p. m. | Ya está |
| Consultorio médico y spa Cosmo Pets | Consultorio y peluquería | Circular 74a # 39b-147, interior 102, Medellín | 312 217 7872 y (604) 421 4382 | Lunes a sábado de 10:00 a. m. a 6:00 p. m. | Ya está, sin el fijo |
| Clínica Veterinaria Integral Vet | Clínica | Calle 15 sur # 48-144, Aguacatala, cerca de la estación del metro, Medellín | (604) 506 0790 y 305 227 6909 | 24 horas | Ya está, sin el fijo |
| Clínica veterinaria La Vete | Clínica | Carrera 56 # 34-47, Samaria, Itagüí | (604) 281 2058 | 24 horas | **Cambia la dirección**. La web dice Calle 34a # 54-40, Las Margaritas. Por confirmar |
| Centro Veterinario Agrosanti | Clínica | Calle 77 # 50-30, Santa María, Itagüí, cerca de la entrada peatonal de la Mayorista | (604) 433 4974 | Lunes a sábado de 10:00 a. m. a 7:00 p. m. | **Cambia el horario**, que decía «12 horas» |
| Clínica Veterinaria Vida Animal | Clínica | Calle 39 sur # 43a-26, Alcalá, Envigado | 314 723 4881 | 24 horas | Ya está |
| Clínica Veterinaria Elemental | Clínica | «v. 36 Sur # 29-92», La Sebastiana, Envigado. Falta saber si es diagonal, transversal o calle | 313 798 1817 | 24 horas | **Nueva** |
| Amascotas | Tienda veterinaria | Calle 39a sur # 46-24, Alcalá, Envigado | 350 627 6400 | Lunes a sábado de 10:00 a. m. a 7:00 p. m. | **Cambia el tipo**, en la web es peluquería. Por confirmar si sigue siéndolo |
| Clínica veterinaria LIVET | Clínica | Calle 75 sur # 38a-17, vía a la doctora, primer piso del edificio Jordania Real, Sabaneta | (604) 494 9277 y WhatsApp 300 407 4393 | Lunes a sábado de 9:00 a. m. a 6:00 p. m. | **Nueva** |
| Clínica veterinaria Kahuana | Clínica | Carrera 57 # 76b sur-12, La Estrella | 300 388 9231 | Lunes a viernes de 10:00 a. m. a 7:00 p. m., sábados de 10:00 a. m. a 5:00 p. m. | Ya está |
| Safari campamento de mascotas | Guardería | Santa Elena, Medellín, con ruta de transporte. Sin dirección | 302 261 1480 | Falta | Ya está |
| Dr. Henry González | Especialista | Medicina interna y cirugía de pequeñas especies, con diplomado en oftalmología de perros y gatos | Falta | Falta | Ya está |
| AnesVet | Especialista | Anestesia segura | Falta | Falta | Ya está |
| Berny | Farmacia veterinaria | A domicilio, si es la farmacia de la web, que no da su nombre. Por confirmar | 301 709 9052, si es la misma | Lunes a viernes de 8:00 a. m. a 8:00 p. m., sábados de 8:00 a. m. a 5:00 p. m., si es la misma | Está como «Farmacia veterinaria domiciliaria», **cambia el nombre** |
| Trafunpet | Funeraria | Transporte y funeraria para mascotas. Sin dirección | 305 356 4555 | Falta | Ya está |

- **Pueden ser 23** si Berny y la farmacia domiciliaria son dos y las dos siguen.
- **El fijo lleva el 604**, que el mensaje omite en La Vete y LIVET. La Vete lo trae en la web, y el de
  LIVET se completa por estar en Sabaneta.
- **Lo que hoy no cabe en la aliada.** Guarda un solo teléfono (cuatro traen dos), y no hay tipo para una
  tienda veterinaria (`TipoAliada`).
- **`datos_demo` solo crea las que faltan.** Donde ya están sembradas, un cambio se hace en
  Administración, Aliadas, o volviendo a sembrar.
- **Los logos** son marcas de terceros y no van al repositorio. Se guardan en
  `entregas-timu/recibidos/2026-12-19-logos-aliados/` y los sube Administración.
- **La aliada de Bogotá** no está en la lista. Falta saber si sale.

### Los logos, lo que se sabe

Primera revisión del usuario, el 2026-12-20. Los demás no se han revisado, y se retoma al cargar los
aliados. El que no tenga logo sale con su nombre.

| Aliado | Su logo |
| --- | --- |
| Consultorio médico Macarena | **No aparece**, pendiente de conseguir |
| Consultorio médico y spa Cosmo Pets | En muy mala resolución, hace falta uno mejor |
| Clínica veterinaria La Vete | En muy mala resolución, hace falta uno mejor |
| Centro Veterinario Agrosanti | En muy mala resolución, hace falta uno mejor |
| Amascotas | En muy mala calidad. Además, **Google Maps lo da por cerrado permanentemente**, así que antes de buscar otro se confirma con TIMU que sigue abierto |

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
