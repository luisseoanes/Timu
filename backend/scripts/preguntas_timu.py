"""Comprueba que un mensaje para TIMU no pregunta lo que TIMU ya respondio.

Lee el estado de cada pregunta en la tabla de `docs/auditoria-requisitos/preguntas-para-timu.md` y
las preguntas del mensaje y de sus adjuntos (.txt, .md, .docx o .pdf), por su numero. Sale con 1 si
alguna ya esta respondida o no tiene fila. De las que estan en parte o abiertas ensena lo que TIMU
ya dijo, para que el mensaje lo tenga en cuenta.

El 2026-12-29 TIMU se quejo de que le preguntabamos lo ya respondido: el mensaje llevaba solo lo
pendiente, pero adjuntaba entero un documento con 13 preguntas respondidas. Por eso mira tambien los
adjuntos. Una duda que va sin numero no la ve: esa se busca a mano en todo lo recibido.

Uso (desde la raiz del repositorio):
    python backend/scripts/preguntas_timu.py <mensaje.txt> [<adjunto.pdf> ...]
"""

import re
import subprocess  # noqa: S404 - solo pdftotext, con argumentos fijos
import sys
import zipfile
from html import unescape
from pathlib import Path
from typing import NamedTuple

RAIZ = Path(__file__).resolve().parents[2]
TABLA = RAIZ / "docs" / "auditoria-requisitos" / "preguntas-para-timu.md"

RESPONDIDA = "Respondida"
ESTADOS = (RESPONDIDA, "En parte", "Abierta", "Sin enviar")

_FILA = re.compile(r"^\| (\d+) \| (?P<depende>.*?) \| (?P<estado>[^|]*) \| (?P<dijo>.*) \|$", re.M)
# «• *1 y 2.* ¿Cuántos…» en un mensaje y «12. ¿Qué…» en un documento. Un titulo numerado («*3. El
# correo*») no es una pregunta: lo es si en su parrafo hay un signo de apertura.
_PREGUNTA = re.compile(
    r"^[\s•*\-–]*(?P<numeros>\d{1,2}(?:(?:, | y )\d{1,2})*)\.\*?\s+(?P<texto>.*)$"
)


class Pregunta(NamedTuple):
    depende: str
    estado: str
    dijo: str


def estados(tabla: str) -> dict[int, Pregunta]:
    return {
        int(f.group(1)): Pregunta(f["depende"], f["estado"].strip(), f["dijo"].strip())
        for f in _FILA.finditer(tabla)
    }


def preguntadas(texto: str) -> set[int]:
    """Los numeros de las preguntas que hace un texto. La pregunta puede empezar en una linea y
    abrir el signo en la siguiente, asi que se mira hasta la linea en blanco o el numero de otra."""
    numeros: set[int] = set()
    abiertos: list[int] = []
    for linea in texto.splitlines():
        if m := _PREGUNTA.match(linea):
            abiertos = [int(n) for n in re.findall(r"\d+", m["numeros"])]
        elif not linea.strip():
            abiertos = []
        if abiertos and "¿" in linea:
            numeros.update(abiertos)
    return numeros


def leer(fichero: Path) -> str:
    if fichero.suffix == ".docx":
        with zipfile.ZipFile(fichero) as z:
            xml = z.read("word/document.xml").decode("utf-8")
        return unescape(re.sub(r"<[^>]+>", "", re.sub(r"</w:p>", "\n", xml)))
    if fichero.suffix == ".pdf":
        return subprocess.run(  # noqa: S603 - pdftotext sobre un fichero que pasa quien lo corre
            ["pdftotext", "-layout", str(fichero), "-"],  # noqa: S607
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    return fichero.read_text(encoding="utf-8")


def revisar(texto: str, tabla: dict[int, Pregunta]) -> tuple[list[str], list[str]]:
    """Lo que impide enviarlo y lo que hay que tener en cuenta."""
    sobran, avisos = [], []
    for n in sorted(preguntadas(texto)):
        pregunta = tabla.get(n)
        if pregunta is None:
            sobran.append(f"{n}. No está en la tabla: se añade con lo que TIMU ya dijo de ella.")
        elif pregunta.estado == RESPONDIDA:
            sobran.append(f"{n}. YA RESPONDIDA. {pregunta.dijo}")
        else:
            avisos.append(f"{n}. {pregunta.estado}. {pregunta.dijo}")
    return sobran, avisos


def main(rutas: list[str]) -> int:
    if not rutas:
        print(__doc__)
        return 2
    tabla = estados(TABLA.read_text(encoding="utf-8"))
    falla = False
    for ruta in rutas:
        sobran, avisos = revisar(leer(Path(ruta)), tabla)
        print(f"\n{ruta}\n  {len(sobran) + len(avisos)} preguntas numeradas")
        for titulo, lineas in (("NO SE ENVIA", sobran), ("Lo que TIMU ya dijo", avisos)):
            if lineas:
                print(f"  {titulo}")
                print(*(f"    {linea}" for linea in lineas), sep="\n")
        falla = falla or bool(sobran)
    return int(falla)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
