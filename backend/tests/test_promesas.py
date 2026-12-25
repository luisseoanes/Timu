"""Problema de diseno 16: ninguna promesa entra sin que alguien la mire (unidad 8d-2, decidido con
el usuario el 2026-12-15).

Una promesa es un texto que afirma que algo pasa: un aviso, un mensaje, un plazo, alguien que
escribe o revisa. El inventario del 2026-12-15 (`docs/inventario-de-promesas.md`) encontro 38 falsas
y 36 que dependen de algo sin decirlo, porque la regla escrita (`frontend/CLAUDE.md`) no la
comprobaba nadie. Esta guarda la comprueba.

- Toda frase de promesa del panel, del portal, de las paginas publicas, del bot, de las plantillas
  y de los textos del backend esta en el registro (`tests/promesas.py`), con su veredicto.
- Cada texto registrado sigue en su fichero: si cambia, cambia su entrada en el mismo commit.
- Lo verdadero nombra la prueba que lo demuestra, y esa prueba existe.
- Lo falso, lo dudoso y lo que depende de algo sin decirlo nombran su fila del inventario y la
  unidad del plan que lo arregla.

La busqueda es por frases, no por sentido: una promesa dicha con otras palabras se escapa hasta que
su frase entre en `PROMESA`. Lo que no es promesa se registra como tal, con el porque.
"""

import ast
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import pytest

from tests.promesas import PROMESAS, Promesa

pytestmark = pytest.mark.unit

RAIZ = Path(__file__).resolve().parents[2]
INVENTARIO = RAIZ / "docs" / "inventario-de-promesas.md"
PLAN = RAIZ / "docs" / "auditoria-requisitos" / "plan-de-arreglos.md"

# Las frases que prometen algo. Una nueva entra aqui, y lo que encuentre, en el registro.
PROMESA = re.compile(
    r"\b(?:te|le|les) (?:avis\w+|escrib(?:imos|iremos|e)\b|contact\w+|cont(?:amos|aremos)\b"
    r"|confirm(?:amos|aremos)\b|envi(?:amos|aremos)\b|notific\w+|llama(?:mos|remos)\b"
    r"|respond\w+|llega\w*)"
    r"|\brecib(?:e|en|es|irá|irán|irás|imos)\b"
    r"|\bse (?:le |les )?(?:envía|enviará|envían|notifica|avisa)\b"
    r"|\b(?:enviamos|avisamos|notificamos)\b"
    r"|\bautomáticamente\b|\bun asesor\b",
    re.IGNORECASE,
)

VEREDICTOS = {"verdad", "verdad_sin_prueba", "depende", "falsa", "dudosa", "no_es_promesa"}


@dataclass(frozen=True)
class Hallazgo:
    fichero: str
    linea: int
    texto: str


def _sin_comentarios(texto: str) -> str:
    """Quita los comentarios de TypeScript sin mover las lineas."""
    texto = re.sub(r"/\*.*?\*/", lambda m: "\n" * m.group(0).count("\n"), texto, flags=re.S)
    return re.sub(r"(^|[^:])//.*", r"\1", texto)


def _ficheros_ts() -> list[Path]:
    salida = []
    for f in sorted((RAIZ / "frontend" / "src").rglob("*.ts*")):
        ruta = str(f)
        if ".test." in ruta or "/test/" in ruta or ruta.endswith("types/api.ts"):
            continue
        salida.append(f)
    return salida


def _ficheros_py() -> list[Path]:
    return sorted((RAIZ / "backend" / "app").rglob("*.py")) + [
        RAIZ / "backend" / "scripts" / nombre for nombre in ("datos_demo.py", "seed.py")
    ]


def _textos_py(fichero: Path) -> list[tuple[int, str]]:
    """Las cadenas del fichero, sin docstrings ni comentarios: lo que puede leer alguien."""
    arbol = ast.parse(fichero.read_text())
    docstrings = set()
    for nodo in ast.walk(arbol):
        cuerpo = getattr(nodo, "body", None)
        if (
            isinstance(nodo, ast.Module | ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef)
            and cuerpo
            and isinstance(cuerpo[0], ast.Expr)
            and isinstance(cuerpo[0].value, ast.Constant)
        ):
            docstrings.add(id(cuerpo[0].value))
    return [
        (nodo.lineno, nodo.value)
        for nodo in ast.walk(arbol)
        if isinstance(nodo, ast.Constant)
        and isinstance(nodo.value, str)
        and id(nodo) not in docstrings
    ]


def _relativo(fichero: Path) -> str:
    return str(fichero.relative_to(RAIZ))


def barrer() -> list[Hallazgo]:
    hallazgos = []
    for f in _ficheros_ts():
        for n, linea in enumerate(_sin_comentarios(f.read_text()).split("\n"), 1):
            if PROMESA.search(linea):
                hallazgos.append(Hallazgo(_relativo(f), n, linea.strip()))
    for f in _ficheros_py():
        for n, texto in _textos_py(f):
            if PROMESA.search(texto):
                hallazgos.append(Hallazgo(_relativo(f), n, texto))
    return hallazgos


def _contenido(fichero: str) -> str:
    """Lo que se compara con el registro: el codigo sin comentarios (en Python, sus cadenas)."""
    ruta = RAIZ / fichero
    if fichero.endswith(".py"):
        return "\n".join(t for _, t in _textos_py(ruta))
    return _sin_comentarios(ruta.read_text())


def _cubierto(h: Hallazgo) -> bool:
    return any(p.fichero == h.fichero and p.texto in h.texto for p in PROMESAS)


def test_toda_frase_de_promesa_esta_en_el_registro():
    faltan = [f"{h.fichero}:{h.linea}: {h.texto[:100]}" for h in barrer() if not _cubierto(h)]
    assert not faltan, (
        "Estos textos prometen algo y no estan en tests/promesas.py. Comprueba cada uno contra el "
        "codigo y registralo con su veredicto (problema de diseno 16):\n" + "\n".join(faltan)
    )


def test_cada_promesa_registrada_sigue_en_su_fichero():
    perdidas = [
        f"{p.fichero}: «{p.texto}»"
        for p in PROMESAS
        if not (RAIZ / p.fichero).is_file() or p.texto not in _contenido(p.fichero)
    ]
    assert not perdidas, (
        "El texto cambio o desaparecio: actualiza su entrada en tests/promesas.py en el mismo "
        "commit, y su veredicto si cambio lo que promete:\n" + "\n".join(perdidas)
    )


def test_cada_entrada_tiene_un_veredicto_conocido():
    raros = [f"{p.fichero}: {p.veredicto}" for p in PROMESAS if p.veredicto not in VEREDICTOS]
    assert not raros, raros
    claves = Counter((p.fichero, p.texto) for p in PROMESAS)
    assert not [c for c, n in claves.items() if n > 1], "una promesa registrada dos veces"


def _existe_la_prueba(prueba: str) -> bool:
    fichero, _, nombre = prueba.partition("::")
    ruta = RAIZ / fichero
    if not ruta.is_file() or not nombre:
        return False
    texto = ruta.read_text()
    if fichero.endswith(".py"):
        return re.search(rf"def {re.escape(nombre)}\(", texto) is not None
    return re.search(rf"""(?:it|test)\(\s*['"`]{re.escape(nombre)}['"`]""", texto) is not None


def test_lo_verdadero_nombra_su_prueba():
    sin_prueba = [
        f"{p.fichero}: «{p.texto}» -> {p.prueba}"
        for p in PROMESAS
        if p.veredicto == "verdad" and not (p.prueba and _existe_la_prueba(p.prueba))
    ]
    assert not sin_prueba, (
        "Una promesa verdadera nombra la prueba que la demuestra (`fichero::nombre`, una funcion "
        "de pytest o el titulo de un it de Vitest), y esa prueba existe. Si no la tiene, va como "
        "`verdad_sin_prueba` con su fila del inventario:\n" + "\n".join(sin_prueba)
    )


def _pendiente(p: Promesa) -> bool:
    return p.veredicto in ("falsa", "dudosa") or (p.veredicto == "depende" and not p.dice)


def test_lo_pendiente_nombra_su_fila_y_su_unidad():
    inventario = INVENTARIO.read_text()
    plan = PLAN.read_text()
    malos = []
    for p in PROMESAS:
        if p.veredicto in ("falsa", "dudosa", "depende", "verdad_sin_prueba"):
            if not p.fila or not re.search(rf"\|\s*{re.escape(p.fila)}\s*\|", inventario):
                malos.append(f"{p.fichero}: «{p.texto}» sin fila del inventario ({p.fila})")
        if p.veredicto == "depende" and p.dice is None:
            malos.append(f"{p.fichero}: «{p.texto}» depende: di si el texto lo dice (`dice`)")
        if _pendiente(p) and not (p.unidad and re.search(rf"\b{re.escape(p.unidad)}\b", plan)):
            malos.append(f"{p.fichero}: «{p.texto}» sin unidad del plan que lo arregle")
    assert not malos, "\n".join(malos)


def test_lo_que_no_es_promesa_dice_por_que():
    sin_motivo = [
        f"{p.fichero}: «{p.texto}»"
        for p in PROMESAS
        if p.veredicto == "no_es_promesa" and not p.motivo
    ]
    assert not sin_motivo, sin_motivo
