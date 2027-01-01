"""Las migraciones tienen que describir exactamente los modelos.

Sin esta prueba, la deriva aparece en el despliegue: alguien anade una columna,
las pruebas pasan porque el esquema se construye desde las migraciones... pero la
migracion que falta no existe y produccion se queda sin esa columna.
"""

import json
import warnings
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, make_url, select, text
from sqlalchemy.exc import DBAPIError, IntegrityError, SAWarning
from sqlalchemy.orm import Session

from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from app.core.database import Base
from app.modules.aliadas.horario import en_palabras
from app.modules.comercial.conversacion import ARBOL_POR_DEFECTO
from app.modules.planes.models import Beneficio, Plan
from tests.conftest import URL_ASYNC, URL_SYNC, config_alembic

pytestmark = pytest.mark.integration


@pytest.mark.obligacion("4-04")
def test_no_hay_deriva_entre_modelos_y_migraciones():
    """Compara el esquema real —levantado por las migraciones en la fixture de
    sesion— contra los metadatos de SQLAlchemy. Cualquier diferencia es un modelo
    sin migracion, o una migracion que no corresponde a ningun modelo."""
    engine = create_engine(URL_SYNC)
    try:
        with engine.connect() as conn:
            # compare_server_default: un DEFAULT de servidor que el modelo no declara es deriva
            # (la 0015 y la 0019 quitaron 26 que habian quedado del relleno de columnas).
            contexto = MigrationContext.configure(
                conn, opts={"compare_server_default": True, "compare_type": True}
            )
            diferencias = compare_metadata(contexto, Base.metadata)
    finally:
        engine.dispose()

    assert diferencias == [], (
        "El esquema y los modelos no coinciden. Genera la migracion que falta:\n"
        "  alembic revision --autogenerate -m 'descripcion'\n"
        f"Diferencias: {diferencias}"
    )


def test_los_modelos_se_ordenan_sin_ciclos():
    """Dos tablas que se referencian entre si (directa o en cadena) no tienen orden de
    creacion: SQLAlchemy lo avisa al comparar el modelo con la base ("Cannot correctly sort
    tables") y anuncia que en una version futura sera un error. Cada ciclo se rompe con
    `use_alter=True` en la llave que lo cierra; el esquema de la base no cambia."""
    with warnings.catch_warnings():
        warnings.simplefilter("error", SAWarning)
        assert Base.metadata.sorted_tables


# --- 0014: UUIDv7 sobre datos existentes ------------------------------------------------------
# Una migracion que reescribe datos no se prueba sobre la base vacia de la suite: se levanta
# una base aparte hasta la revision anterior, se llena con IDs v4 enlazados como los deja la
# aplicacion (llaves foraneas, IDs en texto y en JSON) y se migra.

_BASE_MIGRACION = "timu_migracion_uuidv7"


@pytest.fixture
def base_en_0013():
    yield from _base_en("0013")


def _base_en(revision: str):
    """Base aparte llevada hasta `revision`, para llenarla y migrar sobre datos."""
    url_async = make_url(URL_ASYNC).set(database=_BASE_MIGRACION)
    servidor = create_engine(URL_SYNC, isolation_level="AUTOCOMMIT")
    with servidor.connect() as conn:
        conn.execute(text(f"DROP DATABASE IF EXISTS {_BASE_MIGRACION}"))
        conn.execute(text(f"CREATE DATABASE {_BASE_MIGRACION}"))
    cfg = config_alembic()
    cfg.set_main_option("sqlalchemy.url", url_async.render_as_string(hide_password=False))
    command.upgrade(cfg, revision)
    engine = create_engine(
        url_async.set(drivername="postgresql+psycopg").render_as_string(hide_password=False)
    )
    try:
        yield cfg, engine
    finally:
        engine.dispose()
        with servidor.connect() as conn:
            conn.execute(text(f"DROP DATABASE IF EXISTS {_BASE_MIGRACION} WITH (FORCE)"))
        servidor.dispose()


def _fks(conn) -> dict[str, str]:
    filas = conn.execute(
        text(
            "SELECT conname, pg_get_constraintdef(oid) FROM pg_constraint"
            " WHERE contype = 'f' AND connamespace = 'public'::regnamespace"
        )
    )
    return dict(filas.tuples().all())


def test_0014_reescribe_los_ids_existentes_sin_romper_referencias(base_en_0013):
    cfg, engine = base_en_0013
    usuario, token = uuid4(), uuid4()
    familias = [uuid4() for _ in range(3)]
    mascota = uuid4()
    ajeno = uuid4()  # un UUID que no es id de nada: no se toca
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO usuarios (id, nombre, hashed_password, rol, activo)"
                " VALUES (:u, 'Ana', 'x', 'familia', true)"
            ),
            {"u": usuario},
        )
        for i, f in enumerate(familias):
            conn.execute(
                text(
                    "INSERT INTO familias (id, titular_nombre, documento, telefono, ciudad,"
                    " estado, usuario_portal_id, created_at)"
                    " VALUES (:f, 'T', :doc, '573000000000', 'Bogotá', 'activa', :u,"
                    " now() - make_interval(days => :dias))"
                ),
                {"f": f, "doc": str(i), "u": usuario if i == 0 else None, "dias": 30 - i},
            )
        conn.execute(
            text(
                "INSERT INTO mascotas (id, familia_id, nombre, especie)"
                " VALUES (:m, :f, 'Luna', 'canino')"
            ),
            {"m": mascota, "f": familias[0]},
        )
        conn.execute(
            text(
                "INSERT INTO auditoria (id, entidad, entidad_id, accion, cambios)"
                " VALUES (:a, 'mascotas', :texto, 'crear', CAST(:cambios AS jsonb))"
            ),
            {
                "a": uuid4(),
                "texto": str(mascota),
                "cambios": f'{{"familia_id": [null, "{familias[0]}"]}}',
            },
        )
        conn.execute(
            text(
                "INSERT INTO eventos_salientes (id, nombre, datos, intentos)"
                " VALUES (:e, 'familia.ubicacion', CAST(:datos AS jsonb), 0)"
            ),
            {"e": uuid4(), "datos": f'{{"familia_id": "{familias[1]}", "externo": "{ajeno}"}}'},
        )
        conn.execute(
            text(
                "INSERT INTO tareas (id, titulo, area, prioridad, estado, clave)"
                " VALUES (:t, 'Renovar', 'comercial', 'media', 'abierta', :clave)"
            ),
            {"t": uuid4(), "clave": f"renovacion:{familias[2]}:2026-12-01"},
        )
        conn.execute(
            text(
                "INSERT INTO tokens_uso_unico (id, usuario_id, proposito, token_hash, expira_en)"
                " VALUES (:t, :u, 'codigo', 'h', now() + interval '10 minutes')"
            ),
            {"t": token, "u": usuario},
        )
        fks_antes = _fks(conn)

    command.upgrade(cfg, "0014")

    with engine.connect() as conn:

        def uno(sql: str, **p):
            return conn.execute(text(sql), p).scalar_one()

        # Ningun id queda en v4, en ninguna de las 64 tablas.
        tablas = conn.execute(
            text(
                "SELECT relname FROM pg_class WHERE relnamespace = 'public'::regnamespace"
                " AND relkind = 'r' AND relname <> 'alembic_version'"
            )
        ).scalars()
        for t in tablas:
            assert uno(f"SELECT count(*) FROM {t} WHERE uuid_extract_version(id) <> 7") == 0, t
        assert uno("SELECT count(*) FROM familias WHERE id = ANY(:v)", v=familias) == 0

        # Las llaves foraneas siguieron al padre y volvieron a su definicion original.
        nueva_familia = uno("SELECT familia_id FROM mascotas")
        nueva_mascota = uno("SELECT id FROM mascotas")
        nuevo_usuario = uno("SELECT id FROM usuarios")
        assert uno("SELECT usuario_portal_id FROM familias WHERE id = :f", f=nueva_familia) == (
            nuevo_usuario
        )
        assert _fks(conn) == fks_antes

        # El orden cronologico se conserva: los v7 nuevos salen de created_at.
        por_id = conn.execute(text("SELECT created_at FROM familias ORDER BY id")).scalars()
        assert list(por_id) == sorted(
            conn.execute(text("SELECT created_at FROM familias")).scalars()
        )

        # IDs en texto y en JSON, reemplazados; el UUID ajeno, intacto.
        auditoria = conn.execute(text("SELECT entidad_id, cambios FROM auditoria")).one()
        assert auditoria.entidad_id == str(nueva_mascota)
        assert auditoria.cambios == {"familia_id": [None, str(nueva_familia)]}
        datos = uno("SELECT datos FROM eventos_salientes")
        assert datos["externo"] == str(ajeno)
        assert datos["familia_id"] != str(familias[1])
        assert (
            uno("SELECT count(*) FROM familias WHERE id = CAST(:f AS uuid)", f=datos["familia_id"])
            == 1
        )
        clave = uno("SELECT clave FROM tareas")
        assert str(familias[2]) not in clave
        assert (
            uno(
                "SELECT count(*) FROM familias WHERE :clave LIKE 'renovacion:' || id || ':%'",
                clave=clave,
            )
            == 1
        )

        # El codigo pendiente caduca: su hash dependia del id viejo.
        assert uno("SELECT expira_en <= now() FROM tokens_uso_unico")

    # A partir de aqui la base genera v7 y rechaza cualquier otra version.
    with engine.begin() as conn:
        generado = conn.execute(
            text(
                "INSERT INTO especies (codigo, nombre, activa) VALUES ('ave', 'Ave', true)"
                " RETURNING id"
            )
        ).scalar_one()
        assert generado.version == 7
    with pytest.raises(IntegrityError, match="ck_especies_id_uuidv7"), engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO especies (id, codigo, nombre, activa) VALUES (:i, 'pez', 'Pez', true)"
            ),
            {"i": uuid4()},
        )

    command.downgrade(cfg, "0013")
    with engine.connect() as conn:
        assert (
            conn.execute(
                text("SELECT count(*) FROM pg_constraint WHERE conname LIKE '%\\_id\\_uuidv7'")
            ).scalar_one()
            == 0
        )


def test_las_migraciones_de_persistencia_se_revierten_y_se_vuelven_a_aplicar(base_en_0013):
    """Ida y vuelta desde antes del plan de persistencia (0012) hasta head: cada migracion
    nueva tiene un downgrade que funciona y deja la base lista para volver a subir."""
    cfg, engine = base_en_0013
    command.upgrade(cfg, "head")
    command.downgrade(cfg, "0012")
    with engine.connect() as conn:
        assert conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == "0012"
        tipos = conn.execute(
            text(
                "SELECT count(*) FROM pg_type"
                " WHERE typtype = 'e' AND typnamespace = 'public'::regnamespace"
            )
        ).scalar_one()
        assert tipos == 0
    command.upgrade(cfg, "head")


# --- 0032: tarifas y ciudades de los planes existentes ----------------------------------------


@pytest.fixture
def base_en_0031():
    yield from _base_en("0031")


def test_0032_da_tarifas_y_ciudades_a_los_planes_existentes(base_en_0031):
    """Cada plan recibe cuatro tarifas con su valor mensual y sus ciudades: la suya o, si no
    tenia, todas las activas. Un plan de valor 0 no tiene tarifa que dar (el CHECK la exige
    positiva): queda sin tarifas y no se puede cotizar hasta que se le pongan."""
    cfg, engine = base_en_0031
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO ciudades (codigo, nombre, departamento, activa) VALUES"
                " ('11001', 'Bogotá', 'Bogotá', true), ('05001', 'Medellín', 'Antioquia', true),"
                " ('76001', 'Cali', 'Valle', false)"
            )
        )
        conn.execute(
            text(
                "INSERT INTO planes (codigo, nombre, ciudad, valor_mensual, cupos_mascotas,"
                " especies, activo) VALUES"
                " ('todas', 'Todas', NULL, 45000, 1, '[]', true),"
                " ('paisa', 'Paisa', 'Medellín', 69000, 2, '[]', true),"
                " ('gratis', 'Gratis', 'Bogotá', 0, 1, '[]', true)"
            )
        )
    command.upgrade(cfg, "0032")
    with engine.connect() as conn:
        tarifas = conn.execute(
            text(
                "SELECT p.codigo, array_agg(t.peludos ORDER BY t.peludos),"
                " min(t.valor), max(t.valor)"
                " FROM tarifas_plan t JOIN planes p ON p.id = t.plan_id GROUP BY p.codigo"
            )
        ).all()
        assert {c: (n, int(a), int(b)) for c, n, a, b in tarifas} == {
            "todas": ([1, 2, 3, 4], 45000, 45000),
            "paisa": ([1, 2, 3, 4], 69000, 69000),
        }
        ciudades = conn.execute(
            text(
                "SELECT p.codigo, array_agg(c.ciudad ORDER BY c.ciudad) FROM ciudades_plan c"
                " JOIN planes p ON p.id = c.plan_id WHERE c.activa GROUP BY p.codigo"
            )
        ).all()
        assert dict(ciudades) == {
            "todas": ["Bogotá", "Medellín"],
            "paisa": ["Medellín"],
            "gratis": ["Bogotá"],
        }


# --- 0033: cada peludo con su plan en el contrato ---------------------------------------------


@pytest.fixture
def base_en_0032():
    yield from _base_en("0032")


def test_0033_reparte_cada_contrato_en_lineas_por_peludo_sin_cambiar_su_precio(base_en_0032):
    """Contrato vigente: una linea por mascota activa con el plan que tenia y el valor
    mensual repartido (el resto en la primera), asi que la suma no cambia. Contrato
    cancelado: lineas inactivas que conservan su plan. Las solicitudes reciben sus peludos,
    las cuotas pasan a `cuota` de 1 mes y las reglas `plan.mascota` se desactivan."""
    cfg, engine = base_en_0032
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO ciudades (codigo, nombre, departamento, activa)"
                " VALUES ('76001', 'Cali', 'Valle', true);"
                "INSERT INTO especies (codigo, nombre, activa) VALUES ('canino', 'Perro', true);"
                "INSERT INTO planes (codigo, nombre, valor_mensual, cupos_mascotas, especies,"
                " activo) VALUES ('viejo', 'Viejo', 40000, 3, '[]', true);"
            )
        )
        plan = conn.execute(text("SELECT id FROM planes")).scalar_one()
        familias = []
        for doc in ("1001", "1002"):
            familias.append(
                conn.execute(
                    text(
                        "INSERT INTO familias (titular_nombre, documento, telefono, ciudad,"
                        " estado, tipo_documento, origen, barrio) VALUES ('Ana', :d,"
                        " '+573001112233', 'Cali', 'activa', 'CC', 'panel', 'Centro') RETURNING id"
                    ),
                    {"d": doc},
                ).scalar_one()
            )
        vigente, cancelada = familias
        for familia, nombre, activa in (
            (vigente, "Luna", True),
            (vigente, "Max", True),
            (vigente, "Toby", False),
            (cancelada, "Kira", True),
        ):
            conn.execute(
                text(
                    "INSERT INTO mascotas (familia_id, nombre, especie, activa, dada_de_baja_en)"
                    " VALUES (:f, :n, 'canino', :a, CASE WHEN :a THEN NULL ELSE now() END)"
                ),
                {"f": familia, "n": nombre, "a": activa},
            )
        contratos = {}
        for familia, numero, estado, valor in (
            (vigente, "C1", "activa", "100000.01"),
            (cancelada, "C2", "cancelada", "40000"),
        ):
            contratos[numero] = conn.execute(
                text(
                    "INSERT INTO contratos (familia_id, numero, plan_id, fecha_inicio,"
                    " fecha_renovacion, fecha_fin, dia_corte, estado, valor_plan,"
                    " mascotas_adicionales, valor_adicional_mascota, valor_mensual,"
                    " saldo_a_favor, evidencia_aceptacion) VALUES (:f, :n, :p, '2026-01-10',"
                    " '2027-01-10', CASE WHEN CAST(:e AS text) = 'cancelada'"
                    " THEN date '2026-06-01' END, 10,"
                    " CAST(:e AS estado_afiliacion), :v, 0, 0, :v, 0, '{}') RETURNING id"
                ),
                {"f": familia, "n": numero, "p": plan, "e": estado, "v": valor},
            ).scalar_one()
        conn.execute(
            text(
                "INSERT INTO cuotas (contrato_id, periodo, tipo, fecha_vencimiento, valor,"
                " valor_pagado, estado, dias_mora) VALUES"
                " (:c, '2026-01', 'mensual', '2026-01-10', 100000.01, 0, 'pendiente', 0)"
            ),
            {"c": contratos["C1"]},
        )
        conn.execute(
            text(
                "INSERT INTO solicitudes_afiliacion (familia_id, plan_id, valor_inicial,"
                " referencia_pago, estado, origen, aceptacion) VALUES"
                " (:f, :p, 80000, 'AFI-1', 'pendiente_pago', 'asistida', '{}')"
            ),
            {"f": vigente, "p": plan},
        )
        conn.execute(
            text(
                "INSERT INTO reglas (codigo, nombre, evento, condicion, accion, prioridad,"
                " detener, activa) VALUES ('cupo', 'Cupo', 'plan.mascota', '{}',"
                ' \'{"tipo": "rechazar", "motivo": "x"}\', 1, true, true)'
            )
        )
    command.upgrade(cfg, "0033")
    with engine.connect() as conn:
        lineas = conn.execute(
            text(
                "SELECT c.numero, m.nombre, a.plan_id = :p, a.valor_mensual, a.activa"
                " FROM afiliaciones_mascota a JOIN contratos c ON c.id = a.contrato_id"
                " JOIN mascotas m ON m.id = a.mascota_id ORDER BY c.numero, m.created_at"
            ),
            {"p": plan},
        ).all()
        # El centavo que sobra va a una de las dos (la primera por alta): lo que importa es
        # que la suma sea exactamente el valor que tenia el contrato.
        vigentes = [f for f in lineas if f[0] == "C1"]
        assert sorted((f[1], f[2], f[4]) for f in vigentes) == [
            ("Luna", True, True),
            ("Max", True, True),
        ]
        assert sorted(f[3] for f in vigentes) == [Decimal("50000.00"), Decimal("50000.01")]
        assert sum(f[3] for f in vigentes) == Decimal("100000.01")
        assert [tuple(f) for f in lineas if f[0] == "C2"] == [
            ("C2", "Kira", True, Decimal("40000.00"), False)
        ]
        contrato = conn.execute(
            text(
                "SELECT periodicidad::text, valor_mensual, valor_periodo FROM contratos"
                " WHERE numero = 'C1'"
            )
        ).one()
        assert tuple(contrato) == ("mensual", Decimal("100000.01"), Decimal("100000.01"))
        assert tuple(conn.execute(text("SELECT tipo, meses FROM cuotas")).one()) == ("cuota", 1)
        peludos = conn.execute(
            text("SELECT posicion, nombre, valor_mensual FROM peludos_solicitud ORDER BY posicion")
        ).all()
        assert [tuple(p) for p in peludos] == [
            (1, "Luna", Decimal("40000.00")),
            (2, "Max", Decimal("40000.00")),
        ]
        assert (
            conn.execute(text("SELECT activa FROM reglas WHERE codigo = 'cupo'")).scalar_one()
            is False
        )


# --- 0048: las ciudades con sus tildes ----------------------------------------------------------


@pytest.fixture
def base_en_0047():
    yield from _base_en("0047")


def test_0048_pone_tildes_a_las_ciudades_y_las_propaga(base_en_0047):
    """La ciudad del catalogo cambia de nombre y la llave foranea lo lleva a la familia; lo que
    no es llave (la ciudad del interesado, la lista de un segmento, el valor de una regla) lo
    corrige la migracion. Una ciudad que TIMU ya renombro se respeta, y el downgrade lo deja
    todo como estaba."""
    cfg, engine = base_en_0047
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO ciudades (codigo, nombre, departamento, activa) VALUES"
                " ('11001', 'Bogota', 'Bogota D.C.', true), ('05001', 'Medellin', 'Antioquia',"
                " true), ('76001', 'Cali', 'Valle del Cauca', true),"
                " ('54001', 'San José de Cúcuta', 'Norte de Santander', true)"
            )
        )
        conn.execute(
            text(
                "INSERT INTO familias (titular_nombre, documento, telefono, ciudad, estado,"
                " tipo_documento, origen, barrio) VALUES ('Ana Ruiz', '1020304050',"
                " '+573001112233', 'Bogota', 'activa', 'CC', 'panel', 'Chapinero')"
            )
        )
        conn.execute(
            text(
                "INSERT INTO interesados (telefono, ciudad, origen, etapa, datos) VALUES"
                " ('+573005551234', 'Medellin', 'whatsapp', 'nuevo', '{}')"
            )
        )
        conn.execute(
            text(
                "INSERT INTO segmentos (nombre, filtros) VALUES"
                ' (\'Norte\', \'{"ciudades": ["Bogota", "Cali"], "estados": ["activa"]}\')'
            )
        )
        conn.execute(
            text(
                "INSERT INTO reglas (codigo, nombre, evento, condicion, accion, prioridad,"
                " detener, activa) VALUES ('paisa', 'Paisa', 'plan.recomendacion',"
                ' \'{"campo": "familia.ciudad", "op": "eq", "valor": "Medellin"}\','
                " '{}', 1, false, true)"
            )
        )

    def leer() -> tuple:
        with engine.connect() as conn:
            return (
                conn.execute(text("SELECT nombre FROM ciudades ORDER BY codigo")).scalars().all(),
                conn.execute(
                    text("SELECT departamento FROM ciudades WHERE codigo = '11001'")
                ).scalar(),
                conn.execute(text("SELECT ciudad FROM familias")).scalar(),
                conn.execute(text("SELECT ciudad FROM interesados")).scalar(),
                conn.execute(text("SELECT filtros FROM segmentos")).scalar()["ciudades"],
                conn.execute(text("SELECT condicion FROM reglas")).scalar()["valor"],
            )

    command.upgrade(cfg, "0048")
    assert leer() == (
        ["Medellín", "Bogotá", "San José de Cúcuta", "Cali"],
        "Bogotá D.C.",
        "Bogotá",
        "Medellín",
        ["Bogotá", "Cali"],
        "Medellín",
    )
    command.downgrade(cfg, "0047")
    assert leer() == (
        ["Medellin", "Bogota", "San José de Cúcuta", "Cali"],
        "Bogota D.C.",
        "Bogota",
        "Medellin",
        ["Bogota", "Cali"],
        "Medellin",
    )


@pytest.fixture
def base_en_0049():
    yield from _base_en("0049")


def test_0050_pasa_el_puntaje_del_seguimiento_a_como_sigue(base_en_0049):
    """Un seguimiento respondido con puntaje pasa a `como_sigue` (hasta 3, novedad; mas, bien) y
    la satisfaccion conserva su puntaje. El downgrade devuelve un puntaje al seguimiento."""
    cfg, engine = base_en_0049
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO ciudades (codigo, nombre, departamento, activa) VALUES"
                " ('11001', 'Bogotá', 'Bogotá D.C.', true)"
            )
        )
        conn.execute(
            text(
                "INSERT INTO tipos_servicio (codigo, nombre, modalidad, duracion_min,"
                " requiere_autorizacion, pasos, activo) VALUES ('consulta_domiciliaria',"
                " 'Consulta domiciliaria', 'domiciliario', 60, false, '[]', true)"
            )
        )
        familia = conn.execute(
            text(
                "INSERT INTO familias (titular_nombre, documento, telefono, ciudad, estado,"
                " tipo_documento, origen, barrio) VALUES ('Ana Ruiz', '1020304050',"
                " '+573001112233', 'Bogotá', 'activa', 'CC', 'panel', 'Chapinero') RETURNING id"
            )
        ).scalar()
        for n, (tipo, puntaje) in enumerate(
            [("satisfaccion", 2), ("seguimiento", 2), ("seguimiento", 5)]
        ):
            servicio = conn.execute(
                text(
                    "INSERT INTO servicios (familia_id, tipo_codigo, tipo, ciudad, estado,"
                    " requiere_autorizacion, autorizado) VALUES (:f, 'consulta_domiciliaria',"
                    " 'domiciliario', 'Bogotá', 'completado', false, true) RETURNING id"
                ),
                {"f": familia},
            ).scalar()
            conn.execute(
                text(
                    "INSERT INTO encuestas (servicio_id, familia_id, tipo, token, programada_para,"
                    " enviada_en, respondida_en, puntaje, estado) VALUES (:s, :f, :t, :k, now(),"
                    " now(), now(), :p, 'respondida')"
                ),
                {"s": servicio, "f": familia, "t": tipo, "k": f"token-{n}", "p": puntaje},
            )

    def leer() -> list[tuple]:
        with engine.connect() as conn:
            columnas = "tipo, puntaje" + (
                ", como_sigue::text"
                if conn.execute(
                    text(
                        "SELECT 1 FROM information_schema.columns"
                        " WHERE table_name = 'encuestas' AND column_name = 'como_sigue'"
                    )
                ).scalar()
                else ""
            )
            return [
                tuple(f)
                for f in conn.execute(text(f"SELECT {columnas} FROM encuestas ORDER BY token"))
            ]

    command.upgrade(cfg, "0050")
    assert leer() == [
        ("satisfaccion", 2, None),
        ("seguimiento", None, "novedad"),
        ("seguimiento", None, "bien"),
    ]
    with engine.begin() as conn, pytest.raises(IntegrityError):
        conn.execute(text("UPDATE encuestas SET puntaje = 4 WHERE tipo = 'seguimiento'"))
    command.downgrade(cfg, "0049")
    assert leer() == [("satisfaccion", 2), ("seguimiento", 1), ("seguimiento", 5)]


@pytest.fixture
def base_en_0059():
    yield from _base_en("0059")


def test_0060_deja_activas_solo_las_ciudades_con_operacion(base_en_0059):
    """Bogota y Medellin con su area metropolitana quedan activas; las demas, desactivadas. El
    downgrade las deja todas activas, como estaban."""
    cfg, engine = base_en_0059
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO ciudades (codigo, nombre, departamento, activa) VALUES"
                " ('11001', 'Bogotá', 'Bogotá D.C.', true), ('05266', 'Envigado', 'Antioquia',"
                " true), ('76001', 'Cali', 'Valle del Cauca', true)"
            )
        )
    command.upgrade(cfg, "0060")

    def activas():
        with engine.connect() as conn:
            filas = conn.execute(text("SELECT nombre, activa FROM ciudades")).all()
            return dict(filas)

    assert activas() == {"Bogotá": True, "Envigado": True, "Cali": False}
    command.downgrade(cfg, "0059")
    assert activas() == {"Bogotá": True, "Envigado": True, "Cali": True}


@pytest.fixture
def base_en_0065():
    yield from _base_en("0065")


# Las reglas de mora como se sembraron hasta la 0065: (codigo, nombre, evento, condicion, accion,
# prioridad, detener).
_MORA_ANTES = [
    (
        "cartera_congelada",
        "Congelar a los 30 días de mora",
        "cartera.estado",
        {"campo": "dias_mora", "op": "gte", "valor": 30},
        {"tipo": "estado", "estado": "congelada"},
        10,
        True,
    ),
    (
        "cartera_en_mora",
        "En mora desde 5 días de vencida la cuota",
        "cartera.estado",
        {"campo": "dias_mora", "op": "gte", "valor": 5},
        {"tipo": "estado", "estado": "en_mora"},
        20,
        True,
    ),
    *[
        (
            f"alerta_mora_{dias}",
            f"Aviso de mora a los {dias} días",
            "cartera.alerta",
            {"campo": "dias_mora", "op": "gte", "valor": dias},
            {"tipo": "notificar", "plantilla": plantilla, "clave": f"mora_{dias}"},
            100 - dias,
            False,
        )
        for dias, plantilla in ((5, "aviso_mora"), (15, "aviso_mora"), (25, "aviso_congelamiento"))
    ],
]


def test_0066_pone_la_mora_de_timu_sin_pisar_lo_editado(base_en_0065):
    """Respuesta 47 de TIMU: en mora desde el dia 1, congelada desde el 6; los avisos, antes de
    congelar y antes de cancelar. `sembrar` solo crea las que faltan, asi que donde ya estaban
    sembradas las cambia la migracion, salvo las que Administracion edito (aqui, la de en mora,
    que puso a 7 dias). El downgrade las devuelve como estaban."""
    cfg, engine = base_en_0065
    with engine.begin() as conn:
        for codigo, nombre, evento, condicion, accion, prioridad, detener in _MORA_ANTES:
            if codigo == "cartera_en_mora":
                condicion = {**condicion, "valor": 7}
            conn.execute(
                text(
                    "INSERT INTO reglas (codigo, nombre, evento, condicion, accion, prioridad,"
                    " detener, activa) VALUES (:codigo, :nombre, :evento, CAST(:condicion AS"
                    " jsonb), CAST(:accion AS jsonb), :prioridad, :detener, true)"
                ),
                {
                    "codigo": codigo,
                    "nombre": nombre,
                    "evento": evento,
                    "condicion": json.dumps(condicion),
                    "accion": json.dumps(accion),
                    "prioridad": prioridad,
                    "detener": detener,
                },
            )

    def leer():
        with engine.connect() as conn:
            filas = conn.execute(
                text("SELECT codigo, condicion, accion, activa FROM reglas ORDER BY codigo")
            ).all()
        return {
            codigo: (cond.get("valor"), acc.get("estado") or acc.get("plantilla"), activa)
            for codigo, cond, acc, activa in filas
        }

    antes = leer()
    command.upgrade(cfg, "0066")
    assert leer() == {
        "alerta_mora_15": (15, "aviso_mora", False),
        "alerta_mora_25": (25, "aviso_cancelacion", True),
        "alerta_mora_5": (5, "aviso_congelamiento", True),
        "cartera_congelada": (6, "congelada", True),
        "cartera_en_mora": (7, "en_mora", True),
    }
    command.downgrade(cfg, "0065")
    assert leer() == antes


# --- 0069: los dos numeros de WhatsApp de TIMU --------------------------------------------------


@pytest.fixture
def base_en_0068():
    yield from _base_en("0068")


def test_0069_da_su_numero_a_los_mensajes_y_las_conversaciones_que_ya_hay(base_en_0068):
    """Antes habia un solo numero, el del bot: los mensajes y las conversaciones que ya existen
    pasan al de Comercial, salvo las plantillas, que desde la 63f salen por Atencion. El correo no
    tiene numero. El downgrade deja una conversacion por telefono, la mas reciente."""
    cfg, engine = base_en_0068
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO mensajes (canal, direccion, estado, destino, contenido, plantilla,"
                " variables, intentos, masivo) VALUES"
                " ('whatsapp', 'entrante', 'recibido', '+573001112233', 'hola', NULL, '[]', 0,"
                " false), ('whatsapp', 'saliente', 'enviado', '+573001112233', 'aviso',"
                " 'aviso_mora', '[]', 1, false), ('email', 'saliente', 'enviado', 'ana@x.co',"
                " 'correo', NULL, '[]', 1, false)"
            )
        )
        conn.execute(
            text(
                "INSERT INTO conversaciones_whatsapp (telefono, ultimo_entrante_en) VALUES"
                " ('+573001112233', now())"
            )
        )

    def leer():
        with engine.connect() as conn:
            return (
                conn.execute(
                    text("SELECT contenido, linea::text FROM mensajes ORDER BY contenido")
                ).all(),
                conn.execute(text("SELECT linea::text FROM conversaciones_whatsapp")).all(),
            )

    command.upgrade(cfg, "0069")
    mensajes, conversaciones = leer()
    assert mensajes == [("aviso", "atencion"), ("correo", None), ("hola", "comercial")]
    assert conversaciones == [("comercial",)]
    with engine.begin() as conn:
        # Con dos numeros, la misma persona puede tener una conversacion en cada uno.
        conn.execute(
            text(
                "INSERT INTO conversaciones_whatsapp (telefono, linea, ultimo_entrante_en) VALUES"
                " ('+573001112233', 'atencion', now() + interval '1 hour')"
            )
        )
    command.downgrade(cfg, "0068")
    with engine.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM conversaciones_whatsapp")).scalar() == 1


# --- 0074: los periodos sin cobertura -----------------------------------------------------------


@pytest.fixture
def base_en_0073():
    yield from _base_en("0073")


def test_0074_abre_el_periodo_de_los_congelados_y_pone_al_dia_las_plantillas_de_demo(
    base_en_0073,
):
    """Un contrato ya congelado abre su periodo desde que se congelo (la auditoria o, sin ella,
    su ultima modificacion); uno activo no. Las plantillas con el texto que sembro datos_demo
    pasan al nuevo, con la fecha de vuelta; la que edito Administracion no se toca. El downgrade
    deja las plantillas como estaban."""
    cfg, engine = base_en_0073
    congelada_en = "2026-11-20 05:00:00+00"
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO ciudades (codigo, nombre, departamento, activa) VALUES"
                " ('76001', 'Cali', 'Valle del Cauca', true)"
            )
        )
        familias = [
            conn.execute(
                text(
                    "INSERT INTO familias (titular_nombre, documento, telefono, ciudad, estado,"
                    " tipo_documento, origen, barrio) VALUES ('Ana', :d, :t, 'Cali', :e, 'CC',"
                    " 'panel', 'Centro') RETURNING id"
                ),
                {"d": f"10203040{i}", "t": f"+57300111223{i}", "e": estado},
            ).scalar_one()
            for i, estado in enumerate(("congelada", "congelada", "activa"))
        ]
        contratos = [
            conn.execute(
                text(
                    "INSERT INTO contratos (numero, familia_id, fecha_inicio, fecha_renovacion,"
                    " dia_corte, periodicidad, valor_mensual, valor_periodo, saldo_a_favor,"
                    " estado, evidencia_aceptacion) VALUES (:n, :f, '2026-09-01', '2027-09-01',"
                    " 1, 'mensual', 45000, 45000, 0, CAST(:e AS estado_afiliacion), '{}')"
                    " RETURNING id"
                ),
                {"n": f"C-{i}", "f": f, "e": estado},
            ).scalar_one()
            for i, (f, estado) in enumerate(
                zip(familias, ("congelada", "congelada", "activa"), strict=True)
            )
        ]
        conn.execute(
            text(
                "INSERT INTO auditoria (entidad, entidad_id, accion, cambios, created_at)"
                " VALUES ('contratos', :c, 'cambio_estado',"
                ' CAST(\'{"estado": ["en_mora", "congelada"]}\' AS jsonb), :en)'
            ),
            {"c": str(contratos[0]), "en": congelada_en},
        )
        conn.execute(
            text(
                "INSERT INTO plantillas_whatsapp (nombre, idioma, version, categoria, cuerpo,"
                " variables, estado_aprobacion, activa) VALUES"
                " ('afiliacion_reactivada', 'es', 1, 'utility', :demo, '[\"titular\"]',"
                " 'aprobada', true),"
                " ('afiliacion_congelada', 'es', 1, 'utility', :editada, '[\"titular\"]',"
                " 'aprobada', true)"
            ),
            {
                "demo": "Hola {{1}}, recibimos tu pago: tu plan TIMU está activo otra vez."
                " ¡Gracias!",
                "editada": "Hola {{1}}, tu plan quedó en pausa.",
            },
        )

    def plantillas():
        with engine.connect() as conn:
            return dict(
                conn.execute(text("SELECT nombre, variables FROM plantillas_whatsapp"))
                .tuples()
                .all()
            )

    command.upgrade(cfg, "0074")
    with engine.connect() as conn:
        periodos = dict(
            conn.execute(
                text("SELECT contrato_id, desde FROM periodos_sin_cobertura WHERE hasta IS NULL")
            )
            .tuples()
            .all()
        )
        modificado = conn.execute(
            text("SELECT updated_at FROM contratos WHERE id = :c"), {"c": contratos[1]}
        ).scalar_one()
        cuerpos = dict(
            conn.execute(text("SELECT nombre, cuerpo FROM plantillas_whatsapp")).tuples().all()
        )
    assert set(periodos) == {contratos[0], contratos[1]}
    assert periodos[contratos[0]].isoformat() == "2026-11-20T05:00:00+00:00"
    assert periodos[contratos[1]] == modificado
    assert plantillas() == {
        "afiliacion_reactivada": ["titular", "desde"],
        "afiliacion_congelada": ["titular"],
    }
    assert "{{2}}" in cuerpos["afiliacion_reactivada"]
    assert cuerpos["afiliacion_congelada"] == "Hola {{1}}, tu plan quedó en pausa."

    command.downgrade(cfg, "0073")
    assert plantillas() == {
        "afiliacion_reactivada": ["titular"],
        "afiliacion_congelada": ["titular"],
    }


# --- 0076: la ficha sabe cuando vuelve la cobertura -----------------------------------------------


@pytest.fixture
def base_en_0075():
    yield from _base_en("0075")


def test_0076_da_a_la_familia_en_la_espera_cuando_vuelve_la_cobertura(base_en_0075):
    """Solo la que esta en la espera (periodo cerrado en el futuro, contrato ya activo) toma la
    fecha; la congelada (periodo abierto) y la que ya volvio (fecha pasada), no."""
    cfg, engine = base_en_0075
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO ciudades (codigo, nombre, departamento, activa) VALUES"
                " ('76001', 'Cali', 'Valle del Cauca', true)"
            )
        )
        casos = {}
        for i, (estado, hasta) in enumerate(
            [
                ("activa", "now() + interval '1 day'"),
                ("congelada", "NULL"),
                ("activa", "now() - interval '1 day'"),
            ]
        ):
            familia = conn.execute(
                text(
                    "INSERT INTO familias (titular_nombre, documento, telefono, ciudad, estado,"
                    " tipo_documento, origen, barrio) VALUES ('Ana', :d, :t, 'Cali', :e, 'CC',"
                    " 'panel', 'Centro') RETURNING id"
                ),
                {"d": f"10203040{i}", "t": f"+57300111223{i}", "e": estado},
            ).scalar_one()
            contrato = conn.execute(
                text(
                    "INSERT INTO contratos (numero, familia_id, fecha_inicio, fecha_renovacion,"
                    " dia_corte, periodicidad, valor_mensual, valor_periodo, saldo_a_favor,"
                    " estado, evidencia_aceptacion) VALUES (:n, :f, '2026-09-01', '2027-09-01',"
                    " 1, 'mensual', 45000, 45000, 0, CAST(:e AS estado_afiliacion), '{}')"
                    " RETURNING id"
                ),
                {"n": f"C-{i}", "f": familia, "e": estado},
            ).scalar_one()
            conn.execute(
                text(
                    "INSERT INTO periodos_sin_cobertura (contrato_id, familia_id, desde, hasta)"
                    f" VALUES (:c, :f, now() - interval '5 days', {hasta})"
                ),
                {"c": contrato, "f": familia},
            )
            casos[i] = familia

    command.upgrade(cfg, "0076")
    with engine.connect() as conn:
        vuelve = dict(
            conn.execute(text("SELECT id, cobertura_vuelve IS NOT NULL FROM familias"))
            .tuples()
            .all()
        )
    assert vuelve == {casos[0]: True, casos[1]: False, casos[2]: False}
    command.downgrade(cfg, "0075")


@pytest.fixture
def base_en_0076():
    yield from _base_en("0076")


@pytest.mark.obligacion("6.5-06", parte="la atención según el municipio")
def test_0077_deja_sin_domicilio_girardota_y_barbosa_y_copacabana_en_su_zona_centrica(
    base_en_0076,
):
    """Respuesta 63 de TIMU, oficial desde el 2026-12-05: en Girardota y Barbosa no hay personal
    domiciliario y en Copacabana solo la zona centrica. Las demas siguen a domicilio. Se busca
    por el codigo DANE, que no cambia aunque se corrija el nombre."""
    cfg, engine = base_en_0076
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO ciudades (codigo, nombre, departamento, activa) VALUES"
                " ('05001', 'Medellín', 'Antioquia', true), ('05212', 'Copacabana',"
                " 'Antioquia', true), ('05308', 'Girardota', 'Antioquia', true),"
                " ('05079', 'Barbosa', 'Antioquia', false)"
            )
        )
    command.upgrade(cfg, "0077")
    with engine.connect() as conn:
        modos = dict(conn.execute(text("SELECT nombre, modo_atencion::text FROM ciudades")).all())
    assert modos == {
        "Medellín": "a_domicilio",
        "Copacabana": "zona_centrica",
        "Girardota": "sin_domicilio",
        "Barbosa": "sin_domicilio",
    }
    command.downgrade(cfg, "0076")
    with engine.connect() as conn:
        columnas = conn.execute(
            text(
                "SELECT count(*) FROM information_schema.columns"
                " WHERE table_name = 'ciudades' AND column_name = 'modo_atencion'"
            )
        ).scalar_one()
    assert columnas == 0


@pytest.fixture
def base_en_0077():
    yield from _base_en("0077")


def test_0078_las_familias_del_valle_de_aburra_van_a_la_clinica(base_en_0077):
    """La clinica de TIMU esta en Medellin (Laureles), y sus franjas eran de la ciudad de la
    familia: Envigado no veia sus cupos. Van a ella los diez municipios del Valle de Aburra donde
    TIMU afilia (respuesta 53); Bogota no, porque TIMU no ha dicho que tenga clinica alli.
    Provisional hasta que TIMU lo confirme. Se buscan por el codigo DANE."""
    cfg, engine = base_en_0077
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO ciudades (codigo, nombre, departamento, activa, modo_atencion)"
                " SELECT c, n, d, a, 'a_domicilio' FROM (VALUES ('05001', 'Medellín', 'Antioquia',"
                " true), ('05266', 'Envigado', 'Antioquia', true), ('05079', 'Barbosa',"
                " 'Antioquia', true), ('11001', 'Bogotá', 'Bogotá D.C.', true), ('76001', 'Cali',"
                " 'Valle del Cauca', false)) AS v (c, n, d, a)"
            )
        )
    command.upgrade(cfg, "0078")
    with engine.connect() as conn:
        van = dict(conn.execute(text("SELECT nombre, a_la_clinica FROM ciudades")).all())
    assert van == {
        "Medellín": True,
        "Envigado": True,
        "Barbosa": True,
        "Bogotá": False,
        "Cali": False,
    }
    command.downgrade(cfg, "0077")


# --- 0082 y 0083: varios perfiles por persona (unidad 59, 12-09) --------------------------------


@pytest.fixture
def base_en_0081():
    yield from _base_en("0081")


def _politicas_en_base(conn) -> dict[str, str]:
    filas = conn.execute(
        text(
            "SELECT p.policyname, obj_description(o.oid, 'pg_policy') FROM pg_policies p"
            " JOIN pg_policy o ON o.polname = p.policyname"
            " AND o.polrelid = (p.schemaname || '.' || p.tablename)::regclass"
            " WHERE p.schemaname = 'public'"
        )
    )
    return dict(filas.tuples().all())


def _existe(conn, sql: str) -> bool:
    return bool(conn.execute(text(f"SELECT EXISTS ({sql})")).scalar())


def test_0082_y_0083_suben_bajan_y_vuelven_a_subir_con_datos(base_en_0081):
    """Sobre usuarios que ya existen: cada uno queda con su perfil de siempre y las politicas
    pasan a la union de perfiles. El downgrade devuelve las politicas exactas de la 0081 (las
    congeladas en la 0082), quita la columna, sus CHECK y sus funciones, y el reparto comercial
    vuelve a mirar el perfil; quien llevaba otro perfil se queda con el principal. Y se puede volver
    a subir."""
    import runpy
    from pathlib import Path

    from app.core.permisos_db import descripcion, politicas

    cfg, engine = base_en_0081
    m0082 = runpy.run_path(
        str(
            Path(cfg.get_main_option("script_location"))
            / "versions/0082_varios_perfiles_por_persona.py"
        )
    )
    anteriores = {n: descripcion(*viejas) for n, _, viejas, _ in m0082["CAMBIOS"]}
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO usuarios (nombre, email, hashed_password, rol, activo) VALUES"
                " ('Valentina', 'v@timu.co', 'h', 'comercial', true),"
                " ('Carlos', 'c@timu.co', 'h', 'administracion', true),"
                " ('Admin', 'a@timu.co', 'h', 'admin', true)"
            )
        )
        assert _politicas_en_base(conn) == anteriores

    command.upgrade(cfg, "0083")
    with engine.begin() as conn:
        perfiles = dict(conn.execute(text("SELECT email, perfiles::text FROM usuarios")).all())
        assert perfiles == {
            "v@timu.co": "{comercial}",
            "c@timu.co": "{administracion}",
            "a@timu.co": "{admin}",
        }
        # Las tablas de entonces: las que llegaron despues (como la historia de estados del
        # servicio, 0085) no estaban en la 0083.
        de_entonces = set(
            conn.execute(text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'"))
            .scalars()
            .all()
        )
        esperadas = {
            nombre: descripcion(usar, comprobar)
            for nombre, _, _, _, usar, comprobar in politicas(
                [t for t in Base.metadata.tables if t in de_entonces]
            )
        }
        # Y las politicas como estaban: las que cambia una migracion posterior (su `CAMBIOS`, como
        # la agenda del medico en la 0086) vuelven a su expresion anterior, de la mas nueva a la
        # mas vieja.
        versiones = Path(cfg.get_main_option("script_location")) / "versions"
        posteriores = sorted(
            f for f in versiones.glob("0*.py") if f.name[:4].isdigit() and f.name[:4] > "0083"
        )
        for fichero in reversed(posteriores):
            for nombre, _, anterior, _ in runpy.run_path(str(fichero)).get("CAMBIOS", []):
                esperadas[nombre] = descripcion(*anterior)
        assert _politicas_en_base(conn) == esperadas
        # Carlos lleva ademas Comercial: el reparto por carga lo cuenta (va despues de Valentina
        # por antiguedad, asi que se le da carga a ella).
        conn.execute(
            text(
                "UPDATE usuarios SET perfiles = ARRAY['administracion', 'comercial']::rol[]"
                " WHERE email = 'c@timu.co'"
            )
        )
        conn.execute(
            text(
                "INSERT INTO interesados (telefono, origen, etapa, responsable_id, datos)"
                " SELECT '+573001234567', 'web', 'nuevo', id, '{}' FROM usuarios"
                " WHERE email = 'v@timu.co'"
            )
        )
        elegido = conn.execute(text("SELECT comercial_con_menos_carga(ARRAY['nuevo'])")).scalar()
        carlos = conn.execute(text("SELECT id FROM usuarios WHERE email = 'c@timu.co'")).scalar()
        assert elegido == carlos

    command.downgrade(cfg, "0081")
    with engine.begin() as conn:
        assert _politicas_en_base(conn) == anteriores
        columna = "SELECT 1 FROM information_schema.columns WHERE table_name = 'usuarios'"
        assert not _existe(conn, f"{columna} AND column_name = 'perfiles'")
        assert not _existe(
            conn, "SELECT 1 FROM pg_constraint WHERE conname LIKE 'ck_usuarios_perfiles%'"
        )
        for funcion in ("app_roles", "sin_repetidos"):
            assert not _existe(conn, f"SELECT 1 FROM pg_proc WHERE proname = '{funcion}'")
        # Sin la columna, Carlos vuelve a ser solo Administracion: el reparto ya no lo cuenta.
        elegido = conn.execute(text("SELECT comercial_con_menos_carga(ARRAY['nuevo'])")).scalar()
        valentina = conn.execute(text("SELECT id FROM usuarios WHERE email = 'v@timu.co'")).scalar()
        assert elegido == valentina

    command.upgrade(cfg, "0083")
    with engine.begin() as conn:
        assert _politicas_en_base(conn) == esperadas
        assert (
            conn.execute(
                text("SELECT perfiles::text FROM usuarios WHERE email = 'c@timu.co'")
            ).scalar()
            == "{administracion}"
        )


@pytest.fixture
def base_en_0083():
    yield from _base_en("0083")


def test_0084_el_grafo_del_servicio_autoriza_antes_de_programar(base_en_0083):
    """Unidad 6a (problemas de diseno 9 y 2): el servicio gana `autorizado`, `confirmado` y
    `no_autorizado`, se cierra el atajo de la espera a la agenda, y el pendiente rechazado pasa
    a llamarse `no_autorizado`, con lo que ya estaba en la base. El downgrade lo devuelve."""
    cfg, engine = base_en_0083
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO ciudades (codigo, nombre, departamento, activa, modo_atencion,"
                " a_la_clinica) VALUES ('11001', 'Bogotá', 'Bogotá D.C.', true, 'a_domicilio',"
                " false)"
            )
        )
        conn.execute(
            text(
                "INSERT INTO tipos_servicio (codigo, nombre, modalidad, duracion_min,"
                " requiere_autorizacion, pasos, activo) VALUES ('vacunacion', 'Vacunación',"
                " 'preventivo', 30, true, '[]', true)"
            )
        )
        familia = conn.execute(
            text(
                "INSERT INTO familias (titular_nombre, documento, telefono, ciudad, estado,"
                " tipo_documento, origen, barrio) VALUES ('Ana Ruiz', '1020304050',"
                " '+573001112233', 'Bogotá', 'activa', 'CC', 'panel', 'Chapinero') RETURNING id"
            )
        ).scalar()

        def servicio(estado: str):
            return conn.execute(
                text(
                    "INSERT INTO servicios (familia_id, tipo_codigo, tipo, ciudad, estado,"
                    " requiere_autorizacion, autorizado) VALUES (:f, 'vacunacion', 'preventivo',"
                    " 'Bogotá', :e, true, false) RETURNING id"
                ),
                {"f": familia, "e": estado},
            ).scalar()

        antes, espera = servicio("pendiente_autorizacion"), servicio("pendiente_autorizacion")
        atendido = servicio("completado")
        conn.execute(
            text(
                "INSERT INTO pendientes (servicio_origen_id, descripcion, requiere_autorizacion,"
                " estado) VALUES (:s, 'Control', true, 'rechazado')"
            ),
            {"s": atendido},
        )

    def estado_del_pendiente() -> str:
        with engine.connect() as conn:
            return conn.execute(text("SELECT estado::text FROM pendientes")).scalar()

    def pasar(estado: str, cual=espera) -> None:
        with engine.begin() as conn:
            conn.execute(
                text("UPDATE servicios SET estado = CAST(:e AS estado_servicio) WHERE id = :s"),
                {"e": estado, "s": cual},
            )

    pasar("agendado", antes)  # Antes de la 0084, el atajo existe.

    command.upgrade(cfg, "0084")
    assert estado_del_pendiente() == "no_autorizado"
    with pytest.raises(DBAPIError):
        pasar("agendado")
    pasar("autorizado")
    pasar("agendado")
    pasar("confirmado")

    command.downgrade(cfg, "0083")
    assert estado_del_pendiente() == "rechazado"

    command.upgrade(cfg, "0084")
    assert estado_del_pendiente() == "no_autorizado"


@pytest.fixture
def base_en_0084():
    yield from _base_en("0084")


def test_0085_la_historia_de_estados_sale_de_la_auditoria(base_en_0084):
    """Unidad 6b (problema de diseno 7): la historia de estados de cada servicio se llena con lo
    que ya registro la auditoria, y desde la 0085 la escribe la base en cada cambio. El
    downgrade la quita; volver a subir la reconstruye, tambien con lo hecho entre medias."""
    cfg, engine = base_en_0084
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO ciudades (codigo, nombre, departamento, activa, modo_atencion,"
                " a_la_clinica) VALUES ('11001', 'Bogotá', 'Bogotá D.C.', true, 'a_domicilio',"
                " false)"
            )
        )
        conn.execute(
            text(
                "INSERT INTO tipos_servicio (codigo, nombre, modalidad, duracion_min,"
                " requiere_autorizacion, pasos, activo) VALUES ('consulta_domiciliaria',"
                " 'Consulta domiciliaria', 'domiciliario', 60, false, '[]', true)"
            )
        )
        familia = conn.execute(
            text(
                "INSERT INTO familias (titular_nombre, documento, telefono, ciudad, estado,"
                " tipo_documento, origen, barrio) VALUES ('Ana Ruiz', '1020304050',"
                " '+573001112233', 'Bogotá', 'activa', 'CC', 'panel', 'Chapinero') RETURNING id"
            )
        ).scalar()
        servicio = conn.execute(
            text(
                "INSERT INTO servicios (familia_id, tipo_codigo, tipo, ciudad, estado,"
                " requiere_autorizacion, autorizado) VALUES (:f, 'consulta_domiciliaria',"
                " 'domiciliario', 'Bogotá', 'agendado', false, false) RETURNING id"
            ),
            {"f": familia},
        ).scalar()

    def pasar(estado: str) -> None:
        with engine.begin() as conn:
            conn.execute(
                text("UPDATE servicios SET estado = CAST(:e AS estado_servicio) WHERE id = :s"),
                {"e": estado, "s": servicio},
            )

    def historia() -> list[tuple]:
        with engine.connect() as conn:
            return [
                tuple(f)
                for f in conn.execute(
                    text(
                        "SELECT desde::text, hacia::text FROM historial_estados_servicio"
                        " WHERE servicio_id = :s ORDER BY en, id"
                    ),
                    {"s": servicio},
                )
            ]

    pasar("reprogramado")
    pasar("agendado")
    command.upgrade(cfg, "0085")
    antes = [(None, "agendado"), ("agendado", "reprogramado"), ("reprogramado", "agendado")]
    assert historia() == antes
    pasar("en_ruta")  # Desde la 0085 la escribe la base.
    assert historia() == [*antes, ("agendado", "en_ruta")]

    command.downgrade(cfg, "0084")
    with engine.connect() as conn:
        assert not conn.execute(text("SELECT to_regclass('historial_estados_servicio')")).scalar()
    command.upgrade(cfg, "0085")
    assert historia() == [*antes, ("agendado", "en_ruta")]


@pytest.fixture
def base_en_0085():
    yield from _base_en("0085")


def test_0086_las_dos_autorizaciones_con_lo_que_ya_estaba(base_en_0085):
    """Unidad 7 (problema de diseno 9). Lo agendado sin la autorizacion que pedia (entro por el
    atajo que cerro la 6a) vuelve a esperarla y sale de su ruta si no ha arrancado; lo que ya la
    tenia se queda (decidido con el usuario el 2026-12-11: la autorizacion vieja cuenta), y lo
    de una ruta en curso no se toca. La regla sembrada que manda toda espera al medico pasa a
    mirar si falta la del profesional. El downgrade quita las columnas y devuelve la regla."""
    import json

    cfg, engine = base_en_0085
    viejo = {"campo": "estado_nuevo", "op": "eq", "valor": "pendiente_autorizacion"}
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO ciudades (codigo, nombre, departamento, activa, modo_atencion,"
                " a_la_clinica) VALUES ('11001', 'Bogotá', 'Bogotá D.C.', true, 'a_domicilio',"
                " false)"
            )
        )
        conn.execute(
            text(
                "INSERT INTO tipos_servicio (codigo, nombre, modalidad, duracion_min,"
                " requiere_autorizacion, pasos, activo) VALUES ('vacunacion', 'Vacunación',"
                " 'preventivo', 20, true, '[]', true)"
            )
        )
        conn.execute(
            text(
                "INSERT INTO reglas (codigo, nombre, evento, condicion, accion, prioridad, detener,"
                " activa) VALUES ('servicio_requiere_autorizacion', 'Autorizar servicio pendiente',"
                " 'servicio.transicion', CAST(:c AS jsonb), '{}', 100, false, true)"
            ),
            {"c": json.dumps(viejo)},
        )
        familia = conn.execute(
            text(
                "INSERT INTO familias (titular_nombre, documento, telefono, ciudad, estado,"
                " tipo_documento, origen, barrio) VALUES ('Ana Ruiz', '1020304050',"
                " '+573001112233', 'Bogotá', 'activa', 'CC', 'panel', 'Chapinero') RETURNING id"
            )
        ).scalar()

        def ruta(estado: str):
            return conn.execute(
                text(
                    "INSERT INTO rutas (fecha, ciudad, estado, inicio_real) VALUES (current_date,"
                    " 'Bogotá', CAST(:e AS estado_ruta), CASE WHEN :e = 'en_curso' THEN now() END)"
                    " RETURNING id"
                ),
                {"e": estado},
            ).scalar()

        def servicio(autorizado: bool, ruta_id=None):
            return conn.execute(
                text(
                    "INSERT INTO servicios (familia_id, tipo_codigo, tipo, ciudad, estado,"
                    " requiere_autorizacion, autorizado, ruta_id) VALUES (:f, 'vacunacion',"
                    " 'preventivo', 'Bogotá', 'agendado', true, :a, :r) RETURNING id"
                ),
                {"f": familia, "a": autorizado, "r": ruta_id},
            ).scalar()

        def parada(ruta_id, servicio_id, orden: int):
            conn.execute(
                text(
                    "INSERT INTO paradas_ruta (ruta_id, servicio_id, orden, estado) VALUES"
                    " (:r, :s, :o, 'pendiente')"
                ),
                {"r": ruta_id, "s": servicio_id, "o": orden},
            )

        planificada, en_curso = ruta("planificada"), ruta("en_curso")
        sin_autorizar, autorizado = servicio(False, planificada), servicio(True, planificada)
        parada(planificada, sin_autorizar, 1)
        parada(planificada, autorizado, 2)
        suelto_autorizado = servicio(True)
        en_ruta_ya = servicio(False, en_curso)
        parada(en_curso, en_ruta_ya, 1)

    def estado(servicio_id) -> tuple:
        with engine.connect() as conn:
            return tuple(
                conn.execute(
                    text("SELECT estado::text, ruta_id IS NOT NULL FROM servicios WHERE id = :s"),
                    {"s": servicio_id},
                ).one()
            )

    def paradas() -> list[tuple]:
        with engine.connect() as conn:
            return [
                tuple(f)
                for f in conn.execute(
                    text(
                        "SELECT servicio_id, orden, estado::text FROM paradas_ruta"
                        " WHERE ruta_id = :r ORDER BY orden"
                    ),
                    {"r": planificada},
                )
            ]

    def condicion():
        with engine.connect() as conn:
            return conn.execute(
                text("SELECT condicion FROM reglas WHERE codigo = 'servicio_requiere_autorizacion'")
            ).scalar()

    command.upgrade(cfg, "0086")
    assert estado(sin_autorizar) == ("pendiente_autorizacion", False)
    assert estado(autorizado) == ("agendado", True)
    assert estado(suelto_autorizado) == ("agendado", False)
    assert estado(en_ruta_ya) == ("agendado", True)
    assert paradas() == [(autorizado, 1, "pendiente"), (sin_autorizar, 2, "omitida")]
    assert condicion() == {
        "todas": [viejo, {"campo": "falta_autorizacion_profesional", "op": "eq", "valor": True}]
    }

    command.downgrade(cfg, "0085")
    assert condicion() == viejo
    with engine.connect() as conn:
        assert not conn.execute(
            text(
                "SELECT 1 FROM information_schema.columns WHERE table_name = 'servicios'"
                " AND column_name = 'pide_autorizacion_familia'"
            )
        ).scalar()
    command.upgrade(cfg, "0086")
    assert estado(sin_autorizar) == ("pendiente_autorizacion", False)


# --- 0089 y 0090: lo que no salio por falta de canal (unidad 8d-3) ----------------------------


@pytest.fixture
def base_en_0088():
    yield from _base_en("0088")


def test_0090_pasa_a_sin_enviar_lo_que_se_simulo_antes(base_en_0088):
    """Antes de la 0089, sin la clave del numero o sin servidor de correo, el mensaje quedaba
    «enviado» con `id_externo = 'no_configurado'`. La 0090 los pasa a `sin_configurar` con su
    porque, y deja lo que si salio. Sube de la 0088 a la 0090 de una vez, como el despliegue: el
    valor que anade la 0089 tiene que poder usarse en la misma corrida."""
    cfg, engine = base_en_0088
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO mensajes (canal, linea, direccion, estado, destino, contenido,"
                " variables, intentos, masivo, id_externo, enviado_en) VALUES"
                " ('whatsapp', 'atencion', 'saliente', 'enviado', '+573001112233', 'simulado',"
                " '[]', 1, false, 'no_configurado', now()),"
                " ('email', NULL, 'saliente', 'enviado', 'ana@x.co', 'correo simulado', '[]', 1,"
                " false, 'no_configurado', now()),"
                " ('whatsapp', 'atencion', 'saliente', 'enviado', '+573001112233', 'salio', '[]',"
                " 1, false, 'wamid.1', now())"
            )
        )

    def leer():
        with engine.connect() as conn:
            return conn.execute(
                text(
                    "SELECT contenido, estado::text, id_externo, enviado_en IS NULL, error"
                    " FROM mensajes ORDER BY contenido"
                )
            ).all()

    command.upgrade(cfg, "0090")
    sin = "La plataforma no tenía con qué enviarlo. "
    assert leer() == [
        (
            "correo simulado",
            "sin_configurar",
            None,
            True,
            sin + "Faltaba configurar el correo de la plataforma.",
        ),
        ("salio", "enviado", "wamid.1", False, None),
        ("simulado", "sin_configurar", None, True, sin + "Faltaba conectar el número de WhatsApp."),
    ]
    # Al bajar, lo que no salio queda como fallido (tampoco salio), y vuelve a subir.
    command.downgrade(cfg, "0088")
    assert [fila[1] for fila in leer()] == ["fallido", "enviado", "fallido"]
    command.upgrade(cfg, "0090")


# --- 0091: la plantilla del codigo, con el formato de Meta (unidad 8d-3, IB-30) -----------------


@pytest.fixture
def base_en_0090():
    yield from _base_en("0090")


def test_0091_pasa_la_plantilla_del_codigo_al_texto_fijo_de_meta(base_en_0090):
    """La que sembro datos_demo llevaba nombre y codigo, y Meta da a la autenticacion un texto fijo
    con el codigo como unica variable. Una ya editada por Administracion no se toca."""
    cfg, engine = base_en_0090
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO plantillas_whatsapp (nombre, titulo, idioma, version, categoria,"
                " cuerpo, variables, ejemplos, estado_aprobacion, activa) VALUES"
                " ('codigo_ingreso', 'Código de ingreso', 'es', 1, 'authentication',"
                " 'Hola {{1}}, tu código para entrar a TIMU es {{2}}. No lo compartas.',"
                " '[\"nombre\", \"codigo\"]', '[]', 'aprobada', true),"
                " ('codigo_ingreso', 'Código de ingreso', 'es', 2, 'authentication',"
                " 'Otro texto {{1}} {{2}}', '[\"nombre\", \"codigo\"]', '[]', 'borrador',"
                " false)"
            )
        )

    def leer():
        with engine.connect() as conn:
            return conn.execute(
                text("SELECT version, cuerpo, variables FROM plantillas_whatsapp ORDER BY version")
            ).all()

    command.upgrade(cfg, "0091")
    fija = "Tu código de verificación es *{{1}}*. Por tu seguridad, no lo compartas."
    assert leer() == [(1, fija, ["codigo"]), (2, "Otro texto {{1}} {{2}}", ["nombre", "codigo"])]
    command.downgrade(cfg, "0090")
    assert leer()[0][2] == ["nombre", "codigo"]
    command.upgrade(cfg, "0091")


@pytest.fixture
def base_en_0091():
    yield from _base_en("0091")


def test_0092_pone_al_dia_el_saludo_del_arbol_publicado(base_en_0091):
    """IB-1 (unidad 8d-3): el arbol activo con el saludo de antes pasa al que no promete la
    atencion en casa, igual al del codigo. Una version vieja no se toca, ni un saludo editado por
    Administracion. El downgrade lo devuelve."""
    cfg, engine = base_en_0091
    menu = (
        "\n1. Conocer el plan ideal para mi familia\n2. Ciudades donde atendemos\n3. Hablar con"
        " un asesor"
    )
    antes = "Hola, soy el asistente de TIMU. Cuidamos a tus mascotas en casa con planes mensuales."
    otro = {"inicio": {"mensaje": "Saludo que escribió Administración", "opciones": {}}}

    def arbol(mensaje: str) -> str:
        return json.dumps({"inicio": {"mensaje": mensaje, "opciones": {"1": "x"}}, "x": {}})

    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO arboles_conversacion (version, nodos, activo) VALUES"
                " (1, CAST(:viejo AS jsonb), false), (2, CAST(:activo AS jsonb), true)"
            ),
            {"viejo": arbol(antes + menu), "activo": arbol(antes + menu)},
        )

    def saludos():
        with engine.connect() as conn:
            return conn.execute(
                text(
                    "SELECT version, nodos #>> '{inicio,mensaje}', nodos #>> '{x}'"
                    " FROM arboles_conversacion ORDER BY version"
                )
            ).all()

    command.upgrade(cfg, "0092")
    nuevo = ARBOL_POR_DEFECTO["inicio"]["mensaje"]
    assert "en casa" not in nuevo
    assert saludos() == [(1, antes + menu, "{}"), (2, nuevo, "{}")]
    command.downgrade(cfg, "0091")
    assert saludos()[1][1] == antes + menu

    # Uno editado por Administracion no se toca.
    with engine.begin() as conn:
        conn.execute(
            text("UPDATE arboles_conversacion SET nodos = CAST(:n AS jsonb) WHERE version = 2"),
            {"n": json.dumps(otro)},
        )
    command.upgrade(cfg, "0092")
    assert saludos()[1][1] == "Saludo que escribió Administración"


@pytest.fixture
def base_en_0093():
    yield from _base_en("0093")


def test_0094_la_encuesta_no_enviada_vuelve_a_omitida_al_bajar(base_en_0093):
    """IB-40 (unidad 8d-3, parte 4): la 0094 anade `no_enviada` y sus aristas desde `enviada`. El
    downgrade deja en `omitida` lo que quedo no enviado, con el trigger de transiciones apagado
    (la arista no existe en el grafo de antes), y quita las aristas."""
    cfg, engine = base_en_0093
    command.upgrade(cfg, "0094")
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO ciudades (codigo, nombre, departamento, activa, modo_atencion,"
                " a_la_clinica) VALUES ('11001', 'Bogotá', 'Bogotá D.C.', true, 'a_domicilio',"
                " false)"
            )
        )
        conn.execute(
            text(
                "INSERT INTO tipos_servicio (codigo, nombre, modalidad, duracion_min,"
                " requiere_autorizacion, autorizacion_familia, pasos, activo) VALUES"
                " ('vacunacion', 'Vacunación', 'preventivo', 30, false, false, '[]', true)"
            )
        )
        familia = conn.execute(
            text(
                "INSERT INTO familias (titular_nombre, documento, telefono, ciudad, estado,"
                " tipo_documento, origen, barrio) VALUES ('Ana Ruiz', '1020304050',"
                " '+573001112233', 'Bogotá', 'activa', 'CC', 'panel', 'Chapinero') RETURNING id"
            )
        ).scalar()
        servicio = conn.execute(
            text(
                "INSERT INTO servicios (familia_id, tipo_codigo, tipo, ciudad, estado,"
                " requiere_autorizacion, pide_autorizacion_familia, autorizado) VALUES"
                " (:f, 'vacunacion', 'preventivo', 'Bogotá', 'completado', false, false, false)"
                " RETURNING id"
            ),
            {"f": familia},
        ).scalar()
        conn.execute(
            text(
                "INSERT INTO encuestas (servicio_id, familia_id, tipo, token, programada_para,"
                " estado, envios_sin_salir) VALUES (:s, :f, 'satisfaccion', 'secreto', now(),"
                " 'no_enviada', 3)"
            ),
            {"s": servicio, "f": familia},
        )

    def aristas() -> set[str]:
        with engine.connect() as conn:
            return set(
                conn.scalars(
                    text(
                        "SELECT hacia FROM transiciones_estado WHERE tabla = 'encuestas'"
                        " AND desde = 'enviada'"
                    )
                )
            )

    assert aristas() == {"respondida", "pendiente", "no_enviada"}
    command.downgrade(cfg, "0093")
    with engine.connect() as conn:
        assert conn.scalar(text("SELECT estado::text FROM encuestas")) == "omitida"
    assert aristas() == {"respondida"}
    command.upgrade(cfg, "0094")


@pytest.fixture
def base_en_0100():
    yield from _base_en("0100")


def test_0101_funde_los_dos_beneficios_de_consulta_de_cada_plan(base_en_0100):
    """Unidad 72b (decidido con el usuario el 2026-12-20): queda entera la fila que da mas consultas
    al ano y, si dan lo mismo, la de casa. Lo historico y los demas beneficios no cambian, y el
    downgrade devuelve cada plan como estaba."""
    cfg, engine = base_en_0100
    casa, clinica = "consulta_domiciliaria", "consulta_clinica"
    detalle = "A domicilio o en nuestra clínica, según tu municipio."
    # (tipo, cupo, periodo, porcentaje, vigente) de cada plan.
    planes = {
        "mi_amigo_fiel": [(casa, 1, "mensual", 100, True), (clinica, 4, "anual", 100, True)],
        "colita_feliz": [(casa, 6, "anual", 100, True), (clinica, 4, "anual", 100, True)],
        "clinica_gana": [(casa, 1, "mensual", 100, True), (clinica, 20, "anual", 50, True)],
        "sin_tope_gana": [(casa, 2, "mensual", 100, True), (clinica, None, "anual", 80, True)],
        "empate": [(casa, 1, "mensual", 90, True), (clinica, 12, "anual", 100, True)],
        "casa_en_cero": [(casa, 0, "anual", 100, True), (clinica, 4, "anual", 100, True)],
        "solo_clinica": [(clinica, 3, "anual", 100, True)],
        # Administracion ya habia quitado la de la clinica: no vuelve al bajar.
        "retirada_antes": [(casa, 2, "mensual", 100, True), (clinica, 9, "anual", 100, False)],
        "sin_consulta": [("vacunacion", 4, "anual", 100, True)],
    }
    with engine.begin() as conn:
        for codigo, nombre, modalidad in (
            (casa, "Consulta domiciliaria", "domiciliario"),
            (clinica, "Consulta clínica", "clinico"),
            ("vacunacion", "Vacunación", "preventivo"),
        ):
            conn.execute(
                text(
                    "INSERT INTO tipos_servicio (codigo, nombre, modalidad, duracion_min,"
                    " requiere_autorizacion, autorizacion_familia, pasos, activo) VALUES"
                    " (:c, :n, CAST(:m AS tipo_servicio), 30, false, false, '[]', true)"
                ),
                {"c": codigo, "n": nombre, "m": modalidad},
            )
        for codigo, beneficios in planes.items():
            plan = conn.execute(
                text(
                    "INSERT INTO planes (codigo, nombre, especies, activo, color)"
                    " VALUES (:c, :c, '[]', true, 'verde') RETURNING id"
                ),
                {"c": codigo},
            ).scalar()
            for tipo, cupo, periodo, pct, vigente in beneficios:
                conn.execute(
                    text(
                        "INSERT INTO beneficios_plan (plan_id, tipo_servicio_codigo, cupo,"
                        " periodo_cupo, cobertura_pct, copago, activo) VALUES (:p, :t, :c,"
                        " CAST(:m AS periodo_cupo), :pct, 0, :v)"
                    ),
                    {"p": plan, "t": tipo, "c": cupo, "m": periodo, "pct": pct, "v": vigente},
                )

        conn.execute(
            text(
                "UPDATE beneficios_plan SET detalle = 'Lo que escribió Administración' WHERE"
                " tipo_servicio_codigo = :t AND plan_id = (SELECT id FROM planes WHERE codigo ="
                " 'empate')"
            ),
            {"t": casa},
        )

    def detalles() -> dict[str, str | None]:
        with engine.connect() as conn:
            return dict(
                conn.execute(
                    text(
                        "SELECT p.codigo, b.detalle FROM beneficios_plan b JOIN planes p"
                        " ON p.id = b.plan_id WHERE b.activo AND b.detalle IS NOT NULL"
                    )
                ).all()
            )

    def vigentes(codigo: str) -> dict[str, list[tuple]]:
        with engine.connect() as conn:
            filas = conn.execute(
                text(
                    f"SELECT p.codigo, b.{codigo}, b.cupo, b.periodo_cupo::text, b.cobertura_pct"
                    " FROM beneficios_plan b JOIN planes p ON p.id = b.plan_id WHERE b.activo"
                    f" ORDER BY p.codigo, b.{codigo} DESC"
                )
            ).all()
        salida: dict[str, list[tuple]] = {}
        for plan, *fila in filas:
            salida.setdefault(plan, []).append(tuple(fila))
        return salida

    antes = vigentes("tipo_servicio_codigo")
    command.upgrade(cfg, "0101")
    consulta = "consulta_medica"
    assert vigentes("beneficio_codigo") == {
        "mi_amigo_fiel": [(consulta, 1, "mensual", 100)],
        "colita_feliz": [(consulta, 6, "anual", 100)],
        "clinica_gana": [(consulta, 20, "anual", 50)],
        "sin_tope_gana": [(consulta, None, "anual", 80)],
        "empate": [(consulta, 1, "mensual", 90)],
        "casa_en_cero": [(consulta, 4, "anual", 100)],
        "solo_clinica": [(consulta, 3, "anual", 100)],
        "retirada_antes": [(consulta, 2, "mensual", 100)],
        "sin_consulta": [("vacunacion", 4, "anual", 100)],
    }
    # Donde habia dos filas que decian donde se presta, lo dice el detalle; lo escrito, se queda.
    fundidos = {"mi_amigo_fiel", "colita_feliz", "clinica_gana", "sin_tope_gana", "casa_en_cero"}
    escrito = {"empate": "Lo que escribió Administración"}
    assert detalles() == {**dict.fromkeys(fundidos, detalle), **escrito}
    with engine.connect() as conn:
        # Nada se borra, y cada tipo dice lo que gasta.
        assert conn.scalar(text("SELECT count(*) FROM beneficios_plan")) == sum(
            len(b) for b in planes.values()
        )
        assert dict(
            conn.execute(text("SELECT codigo, beneficio_codigo FROM tipos_servicio")).all()
        ) == {casa: consulta, clinica: consulta, "vacunacion": "vacunacion"}
        assert dict(conn.execute(text("SELECT codigo, nombre FROM tipos_beneficio")).all()) == {
            consulta: "Consulta médica",
            "vacunacion": "Vacunación",
        }
    # Lo que Administracion escribe despues no lleva tipo: al bajar, la consulta es la de casa. Y el
    # catalogo, que se carga tras la migracion, crea la consulta en aliada.
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO tipos_servicio (codigo, nombre, modalidad, duracion_min,"
                " requiere_autorizacion, autorizacion_familia, pasos, activo, beneficio_codigo)"
                " VALUES ('consulta_aliada', 'Consulta en clínica aliada', 'aliada', 60, true,"
                " false, '[]', true, 'consulta_medica')"
            )
        )
        conn.execute(
            text(
                "INSERT INTO beneficios_plan (plan_id, beneficio_codigo, cupo, periodo_cupo,"
                " cobertura_pct, copago, activo) SELECT id, 'consulta_medica', 7, 'anual', 100, 0,"
                " true FROM planes WHERE codigo = 'sin_consulta'"
            )
        )
    command.downgrade(cfg, "0100")
    antes["sin_consulta"].append((casa, 7, "anual", 100))
    assert vigentes("tipo_servicio_codigo") == antes
    assert detalles() == escrito
    command.upgrade(cfg, "0101")
    with engine.connect() as conn:
        assert (
            conn.scalar(
                text("SELECT beneficio_codigo FROM tipos_servicio WHERE codigo = 'consulta_aliada'")
            )
            == consulta
        )
    assert vigentes("beneficio_codigo")["clinica_gana"] == [(consulta, 20, "anual", 50)]


@pytest.fixture
def base_en_0102():
    yield from _base_en("0102")


def test_0103_dice_la_aliada_en_la_consulta_y_aclara_la_otra_fila(base_en_0102):
    """Unidad 72b, parte 3 (decidido con el usuario el 2026-12-20): solo donde sigue el texto de la
    0101 y donde la atencion en aliada no dice nada, en los planes que dan la consulta medica."""
    cfg, engine = base_en_0102
    de_la_0101 = "A domicilio o en nuestra clínica, según tu municipio."
    escrito = "Lo que escribió Administración"
    filas = [  # (plan, beneficio, detalle, vigente)
        ("fiel", "consulta_medica", de_la_0101, True),
        ("fiel", "consulta_medica", de_la_0101, False),
        ("fiel", "atencion_aliada", None, True),
        ("editado", "consulta_medica", escrito, True),
        ("editado", "atencion_aliada", escrito, True),
        ("sin_consulta", "atencion_aliada", None, True),
    ]
    with engine.begin() as conn:
        for codigo in ("consulta_medica", "atencion_aliada"):
            conn.execute(
                text("INSERT INTO tipos_beneficio (codigo, nombre) VALUES (:c, :c)"), {"c": codigo}
            )
        for plan in ("fiel", "editado", "sin_consulta"):
            conn.execute(
                text(
                    "INSERT INTO planes (codigo, nombre, especies, activo, color)"
                    " VALUES (:c, :c, '[]', true, 'verde')"
                ),
                {"c": plan},
            )
        for plan, beneficio, detalle, vigente in filas:
            conn.execute(
                text(
                    "INSERT INTO beneficios_plan (plan_id, beneficio_codigo, periodo_cupo,"
                    " cobertura_pct, copago, detalle, activo) SELECT id, :b, 'anual', 100, 0,"
                    " :d, :v FROM planes WHERE codigo = :p"
                ),
                {"p": plan, "b": beneficio, "d": detalle, "v": vigente},
            )

    def detalles() -> set[tuple]:
        with engine.connect() as conn:
            return set(
                conn.execute(
                    text(
                        "SELECT p.codigo, b.beneficio_codigo, b.detalle, b.activo"
                        " FROM beneficios_plan b JOIN planes p ON p.id = b.plan_id"
                    )
                )
                .tuples()
                .all()
            )

    command.upgrade(cfg, "0103")
    cambiados = {
        ("fiel", "consulta_medica", de_la_0101, True): (
            "A domicilio, en nuestra clínica o en una clínica aliada, según tu municipio."
        ),
        ("fiel", "atencion_aliada", None, True): (
            "La consulta médica en una clínica aliada no va aquí, tiene su propio cupo."
        ),
    }
    assert detalles() == {(p, b, cambiados.get((p, b, d, v), d), v) for p, b, d, v in filas}
    command.downgrade(cfg, "0102")
    assert detalles() == set(filas)


@pytest.fixture
def base_en_0105():
    yield from _base_en("0105")


def test_0106_convierte_los_aliados_sin_perder_nada(base_en_0105):
    """El editor de aliados: los que hay (local y staging) pasan a varios telefonos y tipos, al
    horario por dias y a donde atienden. Lo que no se entiende queda entero, como estaba."""
    cfg, engine = base_en_0105
    semana = ["lunes", "martes", "miercoles", "jueves", "viernes"]
    h = {
        "ls": "Lunes a sábado de 10:00 a. m. a 8:00 p. m.",
        "partido": (
            "Lunes a viernes de 9:00 a. m. a 8:00 p. m.; sábados de 9:00 a. m. a 6:00 p. m.; "
            "domingos de 9:00 a. m. a 3:00 p. m."
        ),
        "raro": "Lunes a viernes de 8:00 a. m. a 5:00 p. m.; sábados con cita",
    }

    def franja(desde: str, hasta: str) -> dict:
        return {"como": "franjas", "franjas": [{"desde": desde, "hasta": hasta}]}

    # nombre -> (tipo, telefono, horario, 24h) y lo que queda: (telefonos, horario, sede).
    casos: dict[str, tuple[tuple, tuple]] = {
        "Catper": (
            ("clinica", "3232813374", h["ls"], False),
            (
                ["+573232813374"],
                {"dias": {d: franja("10:00", "20:00") for d in [*semana, "sabado"]}},
                True,
            ),
        ),
        "La America": (
            ("clinica", "(604) 253 6999 y 300 430 5499", h["partido"], False),
            (
                ["+576042536999", "+573004305499"],
                {
                    "dias": {
                        **{d: franja("09:00", "20:00") for d in semana},
                        "sabado": franja("09:00", "18:00"),
                        "domingo": franja("09:00", "15:00"),
                    }
                },
                True,
            ),
        ),
        "Vida Animal": (
            ("clinica", "+573147234881", "24 horas", True),
            (["+573147234881"], {"siempre": True}, True),
        ),
        "Trafunpet": (("funeraria", None, None, True), ([], {"siempre": True}, False)),
        "Berny": (("farmacia", None, None, False), ([], None, False)),
        "AnesVet": (
            ("especialista", None, h["raro"], False),
            ([], {"nota": h["raro"]}, False),
        ),
        # Un numero que no es de Colombia se queda como estaba, y se corrige al editarlo.
        "Raro": (
            ("hospedaje", "123 ext. 4", "Urgencias de noche", True),
            (["123 ext. 4"], {"siempre": True, "nota": "Urgencias de noche"}, True),
        ),
    }
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO ciudades (codigo, nombre, departamento, activa, modo_atencion,"
                " a_la_clinica) VALUES ('BEL', 'Bello', 'Antioquia', true, 'a_domicilio', true)"
            )
        )
        for nombre, ((tipo, telefono, horario, h24), _) in casos.items():
            conn.execute(
                text(
                    "INSERT INTO clinicas_aliadas (nombre, ciudad, activa, tipo, telefono, horario,"
                    " atiende_24h, en_portada, orden_portada) VALUES (:n, 'Bello', true,"
                    " CAST(:t AS tipo_aliada), :tel, :h, :h24, true, 1)"
                ),
                {"n": nombre, "t": tipo, "tel": telefono, "h": horario, "h24": h24},
            )

    def de_antes() -> set[tuple]:
        with engine.connect() as conn:
            return set(
                conn.execute(
                    text(
                        "SELECT nombre, tipo, telefono, horario, atiende_24h FROM clinicas_aliadas"
                    )
                )
                .tuples()
                .all()
            )

    antes = de_antes()
    command.upgrade(cfg, "0106")
    with engine.connect() as conn:
        filas = conn.execute(
            text(
                "SELECT nombre, tipos::text[], telefonos, horario_semanal, tiene_sede, a_domicilio"
                " FROM clinicas_aliadas"
            )
        ).all()
        # Ya no lee la columna vieja: con el tipo nuevo, la consulta en la aliada sigue saliendo.
        funcion = conn.scalar(text("SELECT prosrc FROM pg_proc WHERE proname='hay_clinica_aliada'"))
    assert "c.tipos" in funcion
    vacio = {"siempre": False, "dias": {}, "nota": None}
    for nombre, tipos, telefonos, horario, sede, domicilio in filas:
        (tipo, _, texto, _), (numeros, semanal, con_sede) = casos[nombre]
        assert (tipos, sede, domicilio) == ([tipo], con_sede, False), nombre
        assert telefonos == [{"numero": n, "whatsapp": False, "nota": None} for n in numeros]
        assert horario == (semanal and {**vacio, **semanal}), nombre
        # Lo que lee la gente no cambia, salvo el punto y coma.
        if texto and texto != "Urgencias de noche":
            igual = texto if nombre == "AnesVet" else texto.replace(";", ",")
            assert en_palabras(horario) == igual, nombre
    assert de_antes() == antes
    command.downgrade(cfg, "0105")
    assert de_antes() == antes
    command.upgrade(cfg, "0106")


@pytest.fixture
def base_en_0106():
    yield from _base_en("0106")


def test_0107_libera_el_nit_del_eliminado_y_se_deshace(base_en_0106):
    """Eliminado un aliado, su NIT vale para otro. Al bajar vuelve a ser unico, y se lo queda el
    que sigue en la red."""
    cfg, engine = base_en_0106
    command.upgrade(cfg, "0107")
    alta = text(
        "INSERT INTO clinicas_aliadas (nombre, nit, ciudad, activa, eliminada_en, tipos, telefonos,"
        " tiene_sede, a_domicilio, tipo, atiende_24h, en_portada, orden_portada) VALUES (:n, '900',"
        " 'Bello', :a, CASE WHEN :a THEN NULL ELSE now() END, '{clinica}', '[]', true, false,"
        " 'clinica', false, false, 0)"
    )
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO ciudades (codigo, nombre, departamento, activa, modo_atencion,"
                " a_la_clinica) VALUES ('BEL', 'Bello', 'Antioquia', true, 'a_domicilio', true)"
            )
        )
        for nombre, activa in (("Uno", False), ("Dos", False), ("Tres", True)):
            conn.execute(alta, {"n": nombre, "a": activa})
    with pytest.raises(IntegrityError), engine.begin() as conn:
        conn.execute(alta, {"n": "Cuatro", "a": True})
    command.downgrade(cfg, "0106")
    with engine.connect() as conn:
        nits = dict(conn.execute(text("SELECT nombre, nit FROM clinicas_aliadas")).tuples().all())
    assert nits == {"Uno": None, "Dos": None, "Tres": "900"}
    command.upgrade(cfg, "0107")


@pytest.fixture
def base_en_0107():
    yield from _base_en("0107")


_ALIADO = text(
    "INSERT INTO clinicas_aliadas (nombre, ciudad, activa, tipos, telefonos, horario_semanal,"
    " tiene_sede, a_domicilio, en_portada, orden_portada) VALUES (:n, 'Bello', true,"
    " '{farmacia,tienda}', '[{\"numero\": \"+573232813374\"}]', CAST(:h AS jsonb), true, false,"
    " false, 0)"
)
_BELLO = text(
    "INSERT INTO ciudades (codigo, nombre, departamento, activa, modo_atencion, a_la_clinica)"
    " VALUES ('BEL', 'Bello', 'Antioquia', true, 'a_domicilio', true)"
)


def test_0108_se_crea_un_aliado_sin_nombrar_las_columnas_de_antes(base_en_0107):
    """El paso previo a borrarlas: el codigo de esa version ya no las escribe. Al bajar, la anterior
    las encuentra al dia, como las dejaba ella."""
    cfg, engine = base_en_0107
    command.upgrade(cfg, "0108")
    with engine.begin() as conn:
        conn.execute(_BELLO)
        conn.execute(_ALIADO, {"n": "Uno", "h": '{"siempre": true, "dias": {}, "nota": null}'})
    command.downgrade(cfg, "0107")
    with engine.connect() as conn:
        assert conn.execute(
            text("SELECT tipo::text, telefono, horario, atiende_24h FROM clinicas_aliadas")
        ).all() == [("farmacia", "+573232813374", "24 horas", True)]
    command.upgrade(cfg, "0108")


@pytest.fixture
def base_en_0108():
    yield from _base_en("0108")


def test_0109_borra_las_columnas_de_antes_y_se_deshace(base_en_0108):
    cfg, engine = base_en_0108
    viejas = {"tipo", "telefono", "horario", "atiende_24h"}

    def columnas() -> set[str]:
        with engine.connect() as conn:
            return set(
                conn.scalars(
                    text(
                        "SELECT column_name FROM information_schema.columns"
                        " WHERE table_name = 'clinicas_aliadas'"
                    )
                )
            )

    with engine.begin() as conn:
        conn.execute(_BELLO)
        conn.execute(_ALIADO, {"n": "Uno", "h": None})
    command.upgrade(cfg, "0109")
    assert not viejas & columnas()
    with engine.connect() as conn:
        assert conn.scalar(text("SELECT telefonos->0->>'numero' FROM clinicas_aliadas"))
    command.downgrade(cfg, "0108")
    assert viejas <= columnas()
    with engine.connect() as conn:
        assert conn.execute(
            text("SELECT tipo::text, telefono, atiende_24h FROM clinicas_aliadas")
        ).all() == [("farmacia", "+573232813374", False)]
    command.upgrade(cfg, "0109")


@pytest.fixture
def base_en_0109():
    yield from _base_en("0109")


def test_0110_no_deja_dos_convenios_iguales_y_conserva_el_ultimo(base_en_0109):
    """Los que ya estaban repetidos: cual se aplicaba era cuestion de suerte. Queda el ultimo que se
    registro, y los demas, terminados."""
    cfg, engine = base_en_0109
    convenio = text(
        "INSERT INTO convenios_aliadas (clinica_id, beneficio, cobertura_pct, tarifa,"
        " vigente_desde, vigente_hasta, activo) SELECT id, :b, :c, 10, CAST(:d AS date),"
        " CAST(:h AS date), true FROM clinicas_aliadas"
    )
    filas = [
        {"b": "Radiografía", "c": 10, "d": "2026-01-01", "h": None},
        {"b": " radiografía", "c": 20, "d": "2026-06-01", "h": None},
        {"b": "Radiografía", "c": 30, "d": "2025-01-01", "h": "2025-12-31"},
        {"b": "Ecografía", "c": 40, "d": "2026-01-01", "h": None},
        {"b": "Cirugía", "c": 50, "d": "2099-01-01", "h": "2099-12-31"},
        {"b": "Cirugía", "c": 60, "d": "2099-06-01", "h": None},
    ]
    with engine.begin() as conn:
        conn.execute(_BELLO)
        conn.execute(_ALIADO, {"n": "Uno", "h": None})
        for fila in filas:
            conn.execute(convenio, fila)
    command.upgrade(cfg, "0110")
    with engine.connect() as conn:
        activos = conn.scalars(text("SELECT cobertura_pct FROM convenios_aliadas WHERE activo"))
        assert set(activos) == {20, 30, 40, 60}
        # Con su ultimo dia, el de hoy, y sin ninguno el que no llego a empezar: la ficha lo dice.
        terminados = conn.execute(
            text(
                "SELECT cobertura_pct, vigente_hasta = (now() AT TIME ZONE 'America/Bogota')::date"
                " FROM convenios_aliadas WHERE NOT activo"
            )
        )
        assert dict(terminados.tuples().all()) == {10: True, 50: None}
    with pytest.raises(IntegrityError), engine.begin() as conn:
        conn.execute(convenio, filas[1])
    command.downgrade(cfg, "0109")
    with engine.begin() as conn:
        conn.execute(convenio, filas[1])


@pytest.fixture
def base_en_0110():
    yield from _base_en("0110")


def test_0111_deja_de_vender_los_planes_sin_beneficios(base_en_0110):
    """El que esta activo sin ninguno vigente: uno con los suyos quitados cuenta igual."""
    cfg, engine = base_en_0110
    with engine.begin() as conn:
        for codigo in ("lleno", "vacio", "vaciado"):
            conn.execute(
                text(
                    "INSERT INTO planes (codigo, nombre, especies, activo, color)"
                    " VALUES (:c, :c, '[]', true, 'verde')"
                ),
                {"c": codigo},
            )
        conn.execute(text("INSERT INTO tipos_beneficio (codigo, nombre) VALUES ('v', 'V')"))
        conn.execute(
            text(
                "INSERT INTO beneficios_plan (plan_id, beneficio_codigo, periodo_cupo,"
                " cobertura_pct, copago, activo)"
                " SELECT id, 'v', 'anual', 100, 0, codigo = 'lleno' FROM planes"
                " WHERE codigo <> 'vacio'"
            )
        )
    command.upgrade(cfg, "0111")
    with engine.connect() as conn:
        activos = conn.execute(text("SELECT codigo, activo FROM planes")).tuples().all()
    assert dict(activos) == {"lleno": True, "vacio": False, "vaciado": False}


@pytest.fixture
def base_en_0111():
    yield from _base_en("0111")


def test_0112_rellena_desde_cuando_esta_afiliado_cada_peludo(base_en_0111):
    """El que entro despues, desde su alta, y los demas, desde el inicio del contrato. Nunca desde
    que se creo la fila, que en un contrato registrado tarde es otro dia."""
    cfg, engine = base_en_0111
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO planes (codigo, nombre, especies, activo, color)"
                " VALUES ('p', 'P', '[]', true, 'verde')"
            )
        )
        conn.execute(
            text("INSERT INTO especies (codigo, nombre, activa) VALUES ('canino', 'Perro', true)")
        )
        conn.execute(_BELLO)
        conn.execute(
            text(
                "INSERT INTO familias (titular_nombre, tipo_documento, documento, telefono, ciudad,"
                " estado, origen, barrio) VALUES ('Ana', 'CC', '1', '+573001112233', 'Bello',"
                " 'activa', 'manual', 'Centro')"
            )
        )
        conn.execute(
            text(
                "INSERT INTO contratos (numero, familia_id, fecha_inicio, fecha_renovacion,"
                " dia_corte, periodicidad, valor_mensual, valor_periodo, estado, saldo_a_favor,"
                " evidencia_aceptacion) SELECT 'C1', id, '2026-03-05', '2027-03-05', 5, 'mensual',"
                " 1, 1, 'activa', 0, '{}' FROM familias"
            )
        )
        for nombre in ("primero", "despues"):
            conn.execute(
                text(
                    "INSERT INTO mascotas (familia_id, nombre, especie, activa)"
                    " SELECT id, :n, 'canino', true FROM familias"
                ),
                {"n": nombre},
            )
        conn.execute(
            text(
                "INSERT INTO afiliaciones_mascota (familia_id, contrato_id, mascota_id, plan_id,"
                " valor_mensual, activa) SELECT c.familia_id, c.id, m.id, p.id, 1, true"
                " FROM contratos c, mascotas m, planes p"
            )
        )
        # El alta del segundo, y un cambio de plan del primero, que no cuenta.
        for tipo, nombre, fecha in (
            ("mascota_alta", "despues", "2026-08-20"),
            ("cambio_plan", "primero", "2026-09-01"),
        ):
            conn.execute(
                text(
                    "INSERT INTO cambios_plan (contrato_id, mascota_id, tipo, valor_anterior,"
                    " valor_nuevo, ajuste, fecha_efectiva, aplicado) SELECT c.id, m.id,"
                    " CAST(:t AS tipo_cambio_plan), 1, 2, 0, CAST(:f AS date), true"
                    " FROM contratos c, mascotas m WHERE m.nombre = :n"
                ),
                {"t": tipo, "n": nombre, "f": fecha},
            )
    command.upgrade(cfg, "0112")
    with engine.connect() as conn:
        filas = conn.execute(
            text(
                "SELECT m.nombre, a.afiliado_desde::text FROM afiliaciones_mascota a"
                " JOIN mascotas m ON m.id = a.mascota_id"
            )
        )
        assert dict(filas.tuples().all()) == {"primero": "2026-03-05", "despues": "2026-08-20"}
    command.downgrade(cfg, "0111")


@pytest.fixture
def base_en_0112():
    yield from _base_en("0112")


def test_0113_borra_lo_que_quedo_sin_uso_y_se_deshace(base_en_0112):
    """Una linea sin `afiliado_desde` tomaba la fecha de ese dia y entraba en carencia en silencio:
    ahora no entra. Y los planes funcionan sin la columna del tipo de servicio."""
    cfg, engine = base_en_0112

    def columnas() -> set[str]:
        with engine.connect() as conn:
            return set(
                conn.scalars(
                    text(
                        "SELECT column_name FROM information_schema.columns"
                        " WHERE table_name = 'beneficios_plan'"
                    )
                )
            )

    def por_defecto() -> str | None:
        with engine.connect() as conn:
            return conn.scalar(
                text(
                    "SELECT column_default FROM information_schema.columns WHERE table_name ="
                    " 'afiliaciones_mascota' AND column_name = 'afiliado_desde'"
                )
            )

    assert "tipo_servicio_codigo" in columnas() and por_defecto()
    command.upgrade(cfg, "0113")
    assert "tipo_servicio_codigo" not in columnas() and por_defecto() is None
    with engine.begin() as conn:
        conn.execute(text("INSERT INTO tipos_beneficio (codigo, nombre) VALUES ('v', 'V')"))
    with Session(engine) as db:
        plan = Plan(codigo="p", nombre="P", especies=[])
        plan.beneficios = [Beneficio(beneficio_codigo="v")]
        db.add(plan)
        db.commit()
        [beneficio] = db.scalars(select(Plan)).one().beneficios
        beneficio.cupo = 3
        db.commit()
        assert db.scalar(select(Beneficio.cupo)) == 3
    command.downgrade(cfg, "0112")
    assert "tipo_servicio_codigo" in columnas() and por_defecto()
    command.upgrade(cfg, "0113")
