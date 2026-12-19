"""A la familia no se le nombra un perfil del equipo (decidido con el usuario el 2026-12-17).

«Atencion al Afiliado», «Comercial», «Administracion» o «Gerencia» son como se organiza TIMU por
dentro: la familia no los conoce ni sabe a quien escribirle con ese nombre. Lo que ve la familia
dice «el equipo de TIMU», «TIMU» o lo que encaje en la frase («nuestro equipo», «un asesor»). El
medico y la clinica aliada si se nombran: la familia los ve.

Se revisa lo que ve la familia: las pantallas del portal, las paginas publicas y el ingreso, y en
el backend los ficheros cuyas cadenas le llegan (el bot, el portal, el registro en linea, sus
enlaces y el modelo del contrato). Un fichero nuevo que le escribe a la familia entra en
`FICHEROS_PY`. Las cadenas del equipo que viven en un fichero compartido (`Motivo(equipo, familia)`
de `servicios.elegibilidad`) no se revisan aqui.
"""

import re
from pathlib import Path

import pytest

from tests.test_promesas import _sin_comentarios, _textos_py

pytestmark = pytest.mark.unit

RAIZ = Path(__file__).resolve().parents[2]

# Los nombres de los perfiles del equipo (`lib/permisos.ts`, `NOMBRE_PERFIL`) y los de antes.
PERFIL = re.compile(
    r"Atenci[oó]n al (?:Afiliado|[Cc]liente)|\bComercial\b|\bequipo comercial\b"
    r"|\bAdministraci[oó]n\b|Administrador de la plataforma|\bGerencia\b|\bOperaciones\b"
    r"|[Ss]ervicio al [Cc]liente"
)

CARPETAS_TS = ("features/portal", "features/publico", "features/auth")

FICHEROS_PY = (
    "backend/app/modules/portal/router.py",
    "backend/app/modules/portal/service.py",
    "backend/app/modules/comercial/conversacion.py",
    "backend/app/modules/servicios/confirmacion.py",
    "backend/app/modules/afiliaciones/registro.py",
    "backend/app/modules/afiliaciones/enlaces.py",
    "backend/app/modules/afiliaciones/documento.py",
)

# Lo que nombra un perfil y lo ve la familia a proposito, con el porque.
EXCEPCIONES: dict[tuple[str, str], str] = {}


def _ficheros_ts() -> list[Path]:
    salida = []
    for carpeta in CARPETAS_TS:
        for f in sorted((RAIZ / "frontend" / "src" / carpeta).rglob("*.ts*")):
            if ".test." not in f.name:
                salida.append(f)
    return salida


def _hallazgos() -> list[tuple[str, int, str]]:
    hallazgos = []
    for f in _ficheros_ts():
        relativo = str(f.relative_to(RAIZ))
        for n, linea in enumerate(_sin_comentarios(f.read_text()).split("\n"), 1):
            if PERFIL.search(linea):
                hallazgos.append((relativo, n, linea.strip()))
    for relativo in FICHEROS_PY:
        for n, texto in _textos_py(RAIZ / relativo):
            if PERFIL.search(texto):
                hallazgos.append((relativo, n, texto))
    return hallazgos


def _exceptuado(fichero: str, texto: str) -> bool:
    return any(f == fichero and fragmento in texto for f, fragmento in EXCEPCIONES)


def test_lo_que_ve_la_familia_no_nombra_un_perfil_del_equipo():
    nombran = [
        f"{fichero}:{linea}: {texto[:120]}"
        for fichero, linea, texto in _hallazgos()
        if not _exceptuado(fichero, texto)
    ]
    assert not nombran, (
        "Estos textos le nombran a la familia un perfil del equipo. Di «el equipo de TIMU», "
        "«TIMU» o lo que encaje en la frase (decidido con el usuario el 2026-12-17):\n"
        + "\n".join(nombran)
    )


def test_los_ficheros_revisados_existen():
    faltan = [f for f in FICHEROS_PY if not (RAIZ / f).is_file()]
    faltan += [c for c in CARPETAS_TS if not (RAIZ / "frontend" / "src" / c).is_dir()]
    assert not faltan, f"La guarda revisa ficheros que ya no existen: {faltan}"


def test_la_busqueda_encuentra_los_nombres_de_los_perfiles():
    for texto in (
        "Atención al Afiliado te escribe",
        "Con estos datos Comercial revisa tu afiliación",
        "lo aprueba Administración",
        "Gerencia lo revisa",
    ):
        assert PERFIL.search(texto), texto
    for texto in ("El equipo de TIMU te escribe", "la atención en casa", "nuestro equipo revisa"):
        assert not PERFIL.search(texto), texto
