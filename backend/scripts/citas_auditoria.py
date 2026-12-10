"""Pone al dia las citas `fichero:linea` de la documentacion.

Las filas de la auditoria citan el codigo y las pruebas por linea (`backend/tests/test_x.py:54`,
o `:166` para el mismo fichero), y el codigo se mueve: el 2026-12-10 se desfasaron unas 650.
Para cada cita:

1. La historia: lo que habia en esa linea en el commit que introdujo la cita en el documento
   (`git log -S`), buscado en el codigo de hoy. Si sale una sola linea igual (o la de contexto
   mas parecido), esa es. Acerto 278 de 283 donde se pudo contrastar con el nombre, y en las
   otras cinco la historia tenia razon (la cita iba dentro de la funcion, o el nombre cercano era
   el de la otra prueba de un par «`a` y `b`, `f:N` y `:M`»).
2. Si la historia no resuelve, el nombre que la precede (`test_x`, `funcion`, `CONSTANTE`).
3. Lo demas se lista para revisarlo a mano, con lo que habia al citar y lo que hay hoy: una cita
   relativa sin fichero en su fila, o una linea cuyo contenido ya no existe (el codigo cambio, y a
   veces la fila tambien dice algo que ya no es cierto).

No se infiere el fichero de filas anteriores: casi siempre acierta, y cuando no, mueve la cita a
una linea cualquiera. `docs/registros/` no se toca: es el registro de como estaba el codigo.

Uso (desde la raiz del repositorio, con los cambios en commit: la historia se lee de git):
    python backend/scripts/citas_auditoria.py docs/auditoria-requisitos/*.md            # informe
    python backend/scripts/citas_auditoria.py --aplicar docs/auditoria-requisitos/*.md  # y mueve

Despues de aplicar, volver a correrlo no sirve para comprobar: las citas nuevas no estan aun en la
historia. Se comprueba que cada prueba citada por nombre caiga en su `def` y se revisa el diff.
"""

import difflib
import re
import subprocess  # noqa: S404 - solo git, con argumentos fijos
import sys
from functools import cache
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
# La ultima puesta al dia completa: una cita anterior se lee aqui, no en el commit en que se
# escribio. Se cambia al volver a ponerlas todas al dia.
BASE = "778b614"
REF = re.compile(
    r"`(?P<path>[\w./\-]+\.(?:py|tsx|ts|css|md|html|json|mjs)):(?P<n>\d+)`|`:(?P<rel>\d+)`"
)
NOMBRE = re.compile(r"`([A-Za-z_][\w.]*(?:\(\))?)`,?\s*(?:y\s+)?(?:panel\s+)?$")
SUELTO = re.compile(r"`([\w./\-]+\.(?:py|tsx|ts))`")


def git(*args: str) -> str:
    return subprocess.run(  # noqa: S603 - git con argumentos del propio script
        ["git", *args],  # noqa: S607
        cwd=RAIZ,
        capture_output=True,
        text=True,
    ).stdout


@cache
def ficheros() -> tuple[str, ...]:
    return tuple(git("ls-files").splitlines())


@cache
def hoy(path: str) -> tuple[str, ...]:
    return tuple((RAIZ / path).read_text(encoding="utf-8").splitlines())


@cache
def en_commit(commit: str, path: str) -> tuple[str, ...] | None:
    r = subprocess.run(  # noqa: S603
        ["git", "show", f"{commit}:{path}"],  # noqa: S607
        cwd=RAIZ,
        capture_output=True,
        text=True,
    )
    return tuple(r.stdout.splitlines()) if r.returncode == 0 else None


@cache
def commit_de_la_cita(doc: str, token: str) -> str | None:
    """Donde se lee la cita: el primer commit en que aparece tal como esta en el documento, o la
    ultima puesta al dia completa (`BASE`), si es posterior."""
    salida = git("log", "--reverse", "--format=%H", "-S", token, "--", doc).split()
    if not salida:
        return None
    anterior = subprocess.run(  # noqa: S603
        ["git", "merge-base", "--is-ancestor", salida[0], BASE],  # noqa: S607
        cwd=RAIZ,
        capture_output=True,
    )
    return BASE if anterior.returncode == 0 else salida[0]


def resolver(path: str, vistos: list[str]) -> str | None:
    for c in (path, f"backend/{path}", f"frontend/{path}", f"docs/{path}"):
        if c in ficheros():
            return c
    for p in reversed(vistos):
        if p.endswith("/" + path):
            return p
    cands = [f for f in ficheros() if f.endswith("/" + path)]
    return cands[0] if len(cands) == 1 else None


@cache
def definen(nombre: str) -> tuple[str, ...]:
    corto = nombre.rstrip("()").split(".")[-1]
    if not re.fullmatch(r"\w+", corto):
        return ()
    patron = rf"(def|class|function|const|let) {corto}\b|^\s*{corto}\s*(:[^=]*)?="
    salida = git("grep", "-lE", patron).split()
    return tuple(f for f in salida if f.endswith((".py", ".ts", ".tsx")))


def por_nombre(nombre: str, lineas: tuple[str, ...]) -> int | None:
    corto = re.escape(nombre.rstrip("()").split(".")[-1])
    for patron in (
        rf"^\s*(async\s+)?def {corto}\(",
        rf"^\s*class {corto}\b",
        rf"^\s*(export\s+)?(async\s+)?function {corto}\b",
        rf"^\s*{corto}\s*(:[^=]*)?=",
        rf"^\s*(export\s+)?(const|let) {corto}\b",
    ):
        hits = [i + 1 for i, linea in enumerate(lineas) if re.search(patron, linea)]
        if len(hits) == 1:
            return hits[0]
    return None


def por_historia(commit: str | None, path: str, n: int, lineas: tuple[str, ...]) -> int | None:
    viejo = en_commit(commit, path) if commit else None
    if not viejo or n > len(viejo) or len(viejo[n - 1].strip()) < 4:
        return None
    objetivo = viejo[n - 1].strip()
    hits = [i + 1 for i, linea in enumerate(lineas) if linea.strip() == objetivo]
    if len(hits) == 1:
        return hits[0]

    def parecido(h: int) -> int:
        return sum(
            1
            for d in (-3, -2, -1, 1, 2, 3)
            if 0 < n + d <= len(viejo)
            and 0 < h + d <= len(lineas)
            and viejo[n + d - 1].strip() == lineas[h + d - 1].strip()
        )

    mejores = sorted(hits, key=parecido, reverse=True)
    if len(mejores) > 1 and parecido(mejores[0]) > parecido(mejores[1]):
        return mejores[0]
    return None


def sugerencia(commit: str | None, path: str, n: int, lineas: tuple[str, ...]) -> str:
    """Para revisar a mano: lo que habia al citar y la linea de hoy mas parecida."""
    viejo = en_commit(commit, path) if commit else None
    if not viejo or n > len(viejo):
        return "sin la linea en el commit de la cita"
    antes = viejo[n - 1].strip()
    if not antes:
        return "al citar, la linea estaba en blanco (la cita ya iba corrida)"
    mejor = max(
        range(1, len(lineas) + 1),
        key=lambda i: difflib.SequenceMatcher(None, antes, lineas[i - 1].strip()).ratio(),
    )
    parecida = lineas[mejor - 1].strip()[:80]
    return f"al citar: {antes[:80]!r}; hoy lo mas parecido, :{mejor}: {parecida!r}"


def revisar(doc: str, aplicar: bool) -> tuple[int, int, int]:
    texto = (RAIZ / doc).read_text(encoding="utf-8").splitlines()
    vistos: list[str] = []
    panel_doc = None
    bien = movidas = a_mano = 0
    for i, linea in enumerate(texto):
        decl = re.search(r"pruebas del panel est[aá]n en `([^`]+)`", linea)
        if decl:
            panel_doc = decl.group(1)
        previos: list[str] = []
        nueva, desplazamiento = linea, 0
        for m in REF.finditer(linea):
            antes = linea[: m.start()]
            nombre_m = NOMBRE.search(antes)
            nombre = nombre_m.group(1) if nombre_m else None
            token = m.group(0) if m["path"] else linea[max(0, m.start() - 40) : m.end()]
            path: str | None
            if m["path"]:
                n = int(m["n"])
                path = resolver(m["path"], previos + vistos)
            else:
                n = int(m["rel"])
                sueltos = [p for p in (resolver(s, vistos) for s in SUELTO.findall(antes)) if p]
                path = None
                if nombre:
                    commit = commit_de_la_cita(doc, token)
                    cands = previos[-1:] + sueltos[-1:] + list(definen(nombre))
                    corto = nombre.rstrip("()").split(".")[-1]
                    buenos = []
                    for c in dict.fromkeys(cands):
                        viejo = en_commit(commit, c) if commit else None
                        if viejo and n <= len(viejo) and re.search(rf"\b{corto}\b", viejo[n - 1]):
                            buenos.append(c)
                    path = buenos[0] if len(buenos) == 1 else None
                if path is None and antes.rstrip().endswith("panel"):
                    # Del panel: el de la fila o el que declara la seccion, nunca uno del backend.
                    del_panel = [p for p in previos if p.startswith("frontend/")]
                    path = del_panel[-1] if del_panel else panel_doc
                elif path is None and previos:
                    path = previos[-1]
            if path is None:
                print(f"A MANO {doc}:{i + 1}: {m.group(0)}: no se sabe de que fichero es")
                a_mano += 1
                continue
            previos.append(path)
            if path.startswith(("docs/documento-requerimientos", "docs/registros/")):
                bien += 1
                continue
            lineas = hoy(path)
            commit = commit_de_la_cita(doc, token) or None
            destino = por_historia(commit, path, n, lineas)
            if destino is None and nombre:
                destino = por_nombre(nombre, lineas)
            if destino is None:
                print(f"A MANO {doc}:{i + 1}: {path}:{n}: {sugerencia(commit, path, n, lineas)}")
                a_mano += 1
                continue
            if destino == n:
                bien += 1
                continue
            print(f"MOVER {doc}:{i + 1}: {path}:{n} -> {destino}")
            movidas += 1
            nuevo_txt = m.group(0).replace(f":{n}`", f":{destino}`")
            ini, fin = m.start() + desplazamiento, m.end() + desplazamiento
            nueva = nueva[:ini] + nuevo_txt + nueva[fin:]
            desplazamiento += len(nuevo_txt) - len(m.group(0))
        vistos.extend(previos)
        texto[i] = nueva
    if aplicar and movidas:
        (RAIZ / doc).write_text("\n".join(texto) + "\n", encoding="utf-8")
    return bien, movidas, a_mano


if __name__ == "__main__":
    aplicar = "--aplicar" in sys.argv
    totales = [0, 0, 0]
    for doc in (a for a in sys.argv[1:] if not a.startswith("--")):
        for k, v in enumerate(revisar(str(Path(doc).resolve().relative_to(RAIZ)), aplicar)):
            totales[k] += v
    print(f"Al dia: {totales[0]}; movidas: {totales[1]}; a mano: {totales[2]}")
