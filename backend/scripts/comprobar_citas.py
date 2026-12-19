"""Comprueba los movimientos que propone `citas_auditoria.py`, sin aplicar nada.

    python backend/scripts/citas_auditoria.py docs/auditoria-requisitos/*.md > citas.txt
    python backend/scripts/comprobar_citas.py citas.txt

Desde la raiz, con todo en commits. Un movimiento vale si la linea citada en `origin/main` (las
citas estan al dia en cada empuje), o en el commit donde se escribio su fila, es la misma que la
nueva en HEAD. Lista las demas y lo que va a mano, y sale con 1 si queda alguna dudosa.
"""

import re
import subprocess
import sys
from functools import cache
from pathlib import Path

_MOVER = re.compile(r"MOVER (\S+?):(\d+): (\S+?):(\d+) -> (\d+)")


def _git(*args: str) -> list[str]:
    r = subprocess.run(["git", *args], capture_output=True, text=True, check=False)  # noqa: S603, S607
    return r.stdout.split("\n") if r.returncode == 0 else []


@cache
def _lineas(commit: str, fichero: str) -> list[str]:
    return _git("show", f"{commit}:{fichero}")


@cache
def _autores(documento: str) -> list[str]:
    return [x.split(" ")[0].lstrip("^") for x in _git("blame", "-l", "-s", "HEAD", "--", documento)]


def _linea(commit: str, fichero: str, numero: int) -> str | None:
    lineas = _lineas(commit, fichero)
    return lineas[numero - 1].strip() if numero <= len(lineas) else None


def main() -> int:
    buenos, dudosos = 0, 0
    for linea in Path(sys.argv[1]).read_text(encoding="utf8").splitlines():
        if linea.startswith("A MANO"):
            print(linea[:230])
        if not (m := _MOVER.match(linea)):
            continue
        documento, fila, fichero = m[1], int(m[2]), m[3]
        antes, despues = int(m[4]), int(m[5])
        nueva = _linea("HEAD", fichero, despues)
        bases = ("origin/main", _autores(documento)[fila - 1])
        if any(_linea(base, fichero, antes) == nueva for base in bases):
            buenos += 1
        else:
            dudosos += 1
            print(f"DUDOSA {documento}:{fila}: {fichero}:{antes} -> {despues}: {nueva}")
    print(f"Buenas: {buenos}; dudosas: {dudosos}")
    return 1 if dudosos else 0


if __name__ == "__main__":
    raise SystemExit(main())
