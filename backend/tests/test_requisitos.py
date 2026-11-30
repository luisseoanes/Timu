"""Guarda de la auditoria del documento de requerimientos (docs/auditoria-requisitos).

El README de la auditoria (metodo, punto 5) promete que cada obligacion arreglada queda atada
a la prueba que lleva su ID, para que un arreglo posterior no afloje uno anterior sin que se
vea. Se comprueba leyendo los documentos y las pruebas, sin ejecutarlas ni tocar la base:

- `@pytest.mark.obligacion("6.10-05")` en el backend, como decorador de la prueba y con los ID
  escritos; `obligacion('6.10-05')` en el panel (`frontend/src/test/obligacion.ts`), de opciones
  detras del titulo. Varios ID, si la misma prueba los afirma.
- Con `parte="..."` la prueba afirma una parte de una obligacion que aun no cumple, y no la ata:
  cuando la fila pase a Cumple hara falta otra que la afirme entera.

Lo que esto no puede ver: que la prueba afirme de verdad lo que dice su ID. Eso se revisa al
marcarla, y al cambiar la fila.
"""

import ast
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from functools import cache
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

TESTS = Path(__file__).resolve().parent
REPO = TESTS.parents[1]
DOCS = REPO / "docs"
AUDITORIA = DOCS / "auditoria-requisitos"
FRONTEND = REPO / "frontend"

TIPOS = {"Exige", "Ejemplo", "Opcional", "Propuesta"}
CUMPLEN = {"Cumple", "Equivalente"}
ABIERTOS = {"Parcial", "Falta", "Contradice"}

# Cumplen y todavia no llevan su prueba. Solo encoge: una fila que pasa a Cumple no entra aqui,
# y al atar una se borra y se baja el tope. Quien suba el tope o cambie una por otra se salta
# la guarda, y se ve en el diff de este fichero.
TOPE_SIN_ATAR = 234
SIN_ATAR = frozenset(
    """
    3-01 3-02 3-03 3-04 3-05 3-06 3-07 3-11 3-13 4-01 4-02 4-04 4-08 4-09 6.1-01 6.1-02 6.1-04
    6.1-05 6.1-06 6.1-07 6.1-08 6.1-09 6.1-10 6.1-11 6.1-12 6.1-15 6.1-16 6.1-17 6.1-18 6.1-19
    6.1-20 6.1-21 6.1-22 6.1-23 6.1-24 6.1-25 6.2-03 6.2-04 6.2-08 6.2-11 6.2-12 6.2-13 6.2-14
    6.2-15 6.2-16 6.2-17 6.2-18 6.2-19 6.4-01 6.4-02 6.4-05 6.5-01 6.5-04 6.5-05 6.5-08 6.5-10
    6.5-12 6.6-06 6.7-01 6.7-02 6.7-04 6.7-05 6.7-06 6.7-07 6.7-08 6.7-09 6.7-11 6.8-02 6.8-03
    6.8-04 6.8-06 6.8-07 6.8-08 6.8-09 6.8-10 6.8-11 6.8-15 6.8-16 6.9-03 6.10-04 6.10-06
    6.10-07 6.10-08 6.11-01 6.11-03 6.11-06 6.11-10 6.11-11 6.11-12 6.11-13 6.11-16 6.11-17
    6.11-18 6.12-02 6.12-03 6.12-04 6.12-05 6.12-07 6.14-01 6.14-02 6.14-03 6.14-04 6.14-05
    6.14-06 6.14-10 6.14-13 6.15-01 6.15-02 6.15-03 6.15-04 6.15-05 6.15-07 6.16-01 6.16-02
    6.16-03 6.16-04 6.16-05 6.16-06 6.16-09 6.16-10 6.16-11 6.16-12 6.17-01 6.17-03 6.17-04
    6.17-05 6.17-07 6.17-08 6.17-09 6.18-01 6.18-02 6.18-03 6.18-05 6.18-06 6.18-07 6.18-08
    6.18-09 6.18-10 6.18-12 6.18-13 6.19-01 6.19-02 6.19-05 6.19-06 6.19-07 6.20-01 6.20-03
    6.20-04 6.20-05 6.20-06 6.20-07 6.20-09 6.20-11 6.20-14 6.21-02 6.21-03 6.21-04 6.21-05
    6.21-06 6.21-07 6.22-03 6.22-04 6.22-05 6.22-09 6.23-01 6.23-02 6.23-03 6.23-04 7-08 7-11
    8-01 8-09 8-10 8-12 8-13 8-15 8-17 8-18 9-02 9-03 9-04 9-06 9-08 9-10 10-05 11-10 12-01
    12-02 12-03 12-04 12-05 12-06 12-07 12-08 12-09 13-03 14-01 14-03 14-04 14-05 14-06 14-07
    14-08 14-09 14-10 14-11 14-13 A-01 A-02 A-03 A-04 B-24 B-25 B-26 B-28 B-29 B-30 C-01 C-02
    C-03 C-04 C-05 C-07 D-02 D-03 I-03 I-06 I-08 I-09 I-18 I-23 I-25 I-27 I-28
    """.split()
)


# --- Las filas ----------------------------------------------------------------------------------

# 6.10-05, 8-03, I-04. Una fecha (2026-11-30) no casa: lleva un guion o un digito delante.
_ID = r"(?<![\w.\-])(?:6\.\d{1,2}|\d{1,2}|[A-Z])-\d{2}(?![\d\-])"


@dataclass(frozen=True)
class Fila:
    id: str
    pide: str
    tipo: str
    veredicto: str
    evidencia: str
    sitio: str

    @property
    def requisito(self) -> str:
        return self.id.rsplit("-", 1)[0]

    @property
    def seccion(self) -> str:
        if self.requisito.startswith("6."):
            return "6"
        return self.requisito if self.requisito.isdigit() else "Anexo"

    @property
    def resume(self) -> bool:
        """Las Secciones 2 y 5 resumen lo demas: su veredicto sale de las que citan."""
        return self.seccion in {"2", "5"}

    @property
    def excluida(self) -> bool:
        """Abierta y sin problema de diseno a proposito (la tanda 17 lo dice): las opcionales no
        incumplen, y las Secciones 2 y 5 y las filas B toman el veredicto de otras."""
        return self.tipo == "Opcional" or self.resume or self.requisito == "B"


def _ficheros_de_filas() -> list[Path]:
    return sorted([*AUDITORIA.glob("bloque-*.md"), *AUDITORIA.glob("anexo-*.md")])


@cache
def _lineas_de_filas() -> list[tuple[str, list[str]]]:
    lineas = []
    for fichero in _ficheros_de_filas():
        for n, linea in enumerate(fichero.read_text(encoding="utf-8").splitlines(), 1):
            if re.match(rf"\|\s*\**{_ID}", linea):
                celdas = [c.strip() for c in re.split(r"(?<!\\)\|", linea.strip())[1:-1]]
                lineas.append((f"{fichero.name}:{n}", celdas))
    return lineas


@cache
def _filas() -> dict[str, Fila]:
    filas = {}
    for sitio, celdas in _lineas_de_filas():
        if len(celdas) == 5:
            clave, pide, tipo, veredicto, evidencia = celdas
            filas[clave.strip("*")] = Fila(
                clave.strip("*"), pide, tipo, veredicto.strip("*"), evidencia, sitio
            )
    return filas


def _ids(texto: str) -> set[str]:
    """Los ID que cita un texto, con los de en medio de «6.13-01 a 6.13-06»."""
    citados = set()
    for m in re.finditer(rf"({_ID})(?:\s+a\s+({_ID}))?", texto):
        desde, hasta = m.group(1), m.group(2)
        citados |= {desde, hasta} if hasta else {desde}
        if hasta and desde.rsplit("-", 1)[0] == hasta.rsplit("-", 1)[0]:
            requisito = desde.rsplit("-", 1)[0]
            rango = range(int(desde[-2:]), int(hasta[-2:]) + 1)
            citados |= {f"{requisito}-{n:02d}" for n in rango}
    return citados


def test_cada_fila_de_la_auditoria_esta_bien_formada():
    columnas, _ = _tabla_del_readme()
    problemas = [
        f"{sitio}: {len(celdas)} celdas, y son cinco"
        for sitio, celdas in _lineas_de_filas()
        if len(celdas) != 5
    ]
    veces = Counter(celdas[0].strip("*") for _, celdas in _lineas_de_filas())
    problemas += [f"{clave}: {n} filas con el mismo ID" for clave, n in veces.items() if n > 1]
    for fila in _filas().values():
        if fila.tipo not in TIPOS:
            problemas.append(f"{fila.sitio} {fila.id}: el tipo «{fila.tipo}» no existe")
        if fila.veredicto not in columnas:
            problemas.append(f"{fila.sitio} {fila.id}: el veredicto «{fila.veredicto}» no existe")
    assert problemas == []
    assert len(_filas()) > 500, "la guarda dejo de leer las filas de la auditoria"


# --- Los recuentos ------------------------------------------------------------------------------


def _tabla_del_readme() -> tuple[list[str], dict[str, list[int]]]:
    """Los veredictos de la cabecera del recuento y, por seccion, sus numeros."""
    texto = (AUDITORIA / "README.md").read_text(encoding="utf-8")
    recuento = texto[texto.index("## Recuento") :]
    cabecera: list[str] = []
    cuerpo = {}
    for linea in recuento.splitlines():
        celdas = [c.strip() for c in linea.strip().split("|")[1:-1]]
        if celdas[:2] == ["Sección", "Obligaciones"]:
            cabecera = celdas[2:]
        elif cabecera and celdas and all(c.isdigit() for c in celdas[1:]):
            cuerpo[celdas[0]] = [int(c) for c in celdas[1:]]
        elif cabecera and not linea.startswith("|"):
            break
    return cabecera, cuerpo


def test_el_recuento_del_readme_es_el_de_las_filas():
    veredictos, escrito = _tabla_del_readme()
    por_seccion: dict[str, Counter[str]] = defaultdict(Counter)
    for fila in _filas().values():
        por_seccion[fila.seccion][fila.veredicto] += 1
    real = {s: [c.total(), *(c[v] for v in veredictos)] for s, c in por_seccion.items()}
    desfases = [
        f"Seccion {s}: el README dice {escrito.get(s)} y son {real.get(s)}"
        for s in sorted(escrito.keys() | real.keys())
        if escrito.get(s) != real.get(s)
    ]
    assert desfases == [], f"el recuento va en el mismo commit que la fila; columnas: {veredictos}"


def test_el_readme_nombra_las_opcionales_abiertas():
    texto = (AUDITORIA / "README.md").read_text(encoding="utf-8")
    parrafo = re.search(r"\*\*Opcionales abiertas\*\*.*?(?=\n\n)", texto, re.S)
    assert parrafo, "falta el parrafo «Opcionales abiertas» del recuento"
    abiertas = {f.id for f in _filas().values() if f.tipo == "Opcional" and f.veredicto in ABIERTOS}
    assert _ids(parrafo[0]) == abiertas


_CUENTA = re.compile(
    r"de (?P<n>\d+)(?: \(sin las opcionales\))?, cumplen? (?P<m>\d+)"
    r"|ninguna de sus (?P<nada>\d+) obligaciones cumple"
)
_DESGLOSE = re.compile(
    r"(\d+) (?:son |están )?(parcial|falta|contradice|por decidir|extern|decidid)"
)
_VEREDICTO_DE = {
    "parcial": "Parcial",
    "falta": "Falta",
    "contradice": "Contradice",
    "por decidir": "Por decidir",
    "extern": "Externo",
    "decidid": "Decidido",
}


def _cuenta_mal(fila: Fila, filas: list[Fila]) -> str | None:
    """Lo que dice una fila que cuenta otras («6.1: de 27, cumplen 22») frente a lo que hay."""
    m = _CUENTA.search(fila.evidencia)
    if m is None:
        return "no dice cuantas cumplen («de N, cumplen M»)"
    antes = fila.evidencia[: m.start()]
    requisitos = set(re.findall(r"(?<![\w.\-])6\.\d+(?![\d\-])", antes))
    requisitos |= set(re.findall(r"Sección (\d+)", antes))
    suyas = [f for f in filas if f.requisito in requisitos and f.tipo != "Opcional"]
    real = Counter(f.veredicto for f in suyas)
    cumplen = sum(real[v] for v in CUMPLEN)
    dice = (int(m["nada"]), 0) if m["nada"] else (int(m["n"]), int(m["m"]))
    if dice != (len(suyas), cumplen):
        return f"dice de {dice[0]}, cumplen {dice[1]}, y son de {len(suyas)}, cumplen {cumplen}"
    frase = fila.evidencia[m.end() :].split(".")[0]
    desglose = {_VEREDICTO_DE[v]: int(n) for n, v in _DESGLOSE.findall(frase)}
    resto = {v: n for v, n in real.items() if v not in CUMPLEN}
    if desglose and desglose != resto:
        return f"desglosa {desglose}, y son {resto}"
    return None


def test_las_filas_que_cuentan_otras_cuentan_bien():
    filas = list(_filas().values())
    cuentan = [
        f
        for f in filas
        if _CUENTA.search(f.evidencia)
        or (f.requisito == "B" and f.pide.startswith("6."))
        or (f.requisito == "5" and f.id != "5-11")
    ]
    assert len(cuentan) >= 33, "la guarda dejo de ver las filas que cuentan otras"
    mal = [f"{f.sitio} {f.id}: {m}" for f in cuentan if (m := _cuenta_mal(f, filas))]
    assert mal == [], "cambia su numero en el mismo commit que la fila que cuentan"


def test_lo_que_una_fila_dice_de_otras_es_su_veredicto():
    """«(12-01 a 12-09, todos Cumple)»."""
    filas = _filas()
    mal = []
    for fila in filas.values():
        for lista, veredicto in re.findall(r"\(([^()]*), todos (Cumple|Parcial)\)", fila.evidencia):
            admite = CUMPLEN if veredicto == "Cumple" else {veredicto}
            mal += [
                f"{fila.sitio} {fila.id}: {i} es {filas[i].veredicto}, no {veredicto}"
                for i in sorted(_ids(lista) & filas.keys())
                if filas[i].veredicto not in admite
            ]
    assert mal == []


# --- Nada abierto se pierde, y lo citado existe -------------------------------------------------


def _en_problemas_o_tanda_17() -> set[str]:
    """Los ID de las listas «Obligaciones:» de los problemas y de la lista de la tanda 17. Lo que
    solo se nombra en el texto de una decision no cuenta: asi quedo huerfana 6.10-01."""
    texto = (AUDITORIA / "problemas-de-diseno.md").read_text(encoding="utf-8")
    problemas, tanda = texto.split("## Tanda 17")
    listas = re.findall(r"Obligaciones:(.*?)(?=\*\*Decidido)", problemas, re.S)
    assert len(listas) == 16, "cada problema de diseno lleva su lista «Obligaciones:»"
    return _ids("\n".join(listas)) | _ids(tanda.split("**Decidido")[0])


def test_cada_fila_abierta_esta_en_un_problema_o_en_la_tanda_17():
    tratadas = _en_problemas_o_tanda_17()
    huerfanas = [
        f"{f.sitio} {f.id} ({f.veredicto}): {f.pide}"
        for f in _filas().values()
        if f.veredicto in ABIERTOS and not f.excluida and f.id not in tratadas
    ]
    assert huerfanas == [], "ponlas en la lista «Obligaciones:» de su problema o en la tanda 17"


def test_los_id_citados_existen():
    citan = [
        DOCS / "pendiente-en-el-codigo.md",
        DOCS / "pendientes-externos.md",
        *AUDITORIA.glob("*.md"),
    ]
    assert len(citan) >= 14, "la guarda dejo de ver los documentos que citan obligaciones"
    inexistentes = []
    for fichero in citan:
        for n, linea in enumerate(fichero.read_text(encoding="utf-8").splitlines(), 1):
            perdidos = sorted(_ids(linea) - _filas().keys())
            inexistentes += [f"{fichero.relative_to(REPO)}:{n} cita {i}" for i in perdidos]
    assert inexistentes == []


# --- Las marcas ---------------------------------------------------------------------------------


@dataclass(frozen=True)
class Marca:
    id: str
    parte: str | None
    sitio: str


def _es_marca(nodo: ast.AST) -> bool:
    return isinstance(nodo, ast.Attribute) and nodo.attr == "obligacion"


def _marcas_de_python(texto: str, nombre: str) -> tuple[list[Marca], list[str]]:
    """Las marcas de un fichero de pruebas y las que la guarda no puede leer."""
    arbol = ast.parse(texto)
    marcas: list[Marca] = []
    mal: list[str] = []
    leidas = set()
    for funcion in ast.walk(arbol):
        if not isinstance(funcion, ast.FunctionDef | ast.AsyncFunctionDef):
            continue
        for llamada in funcion.decorator_list:
            if not (isinstance(llamada, ast.Call) and _es_marca(llamada.func)):
                continue
            leidas.add(llamada.func)
            sitio = f"{nombre}:{llamada.lineno}"
            valores = [a.value if isinstance(a, ast.Constant) else None for a in llamada.args]
            partes = [
                k.value.value
                for k in llamada.keywords
                if k.arg == "parte" and isinstance(k.value, ast.Constant)
            ]
            bien = (
                funcion.name.startswith("test_")
                and valores
                and all(isinstance(v, str) for v in valores)
                and len(partes) == len(llamada.keywords)
                and all(isinstance(p, str) and p for p in partes)
            )
            if not bien:
                mal.append(sitio)
                continue
            parte = partes[0] if partes else None
            marcas += [Marca(str(v), parte, sitio) for v in valores]
    for nodo in ast.walk(arbol):
        if _es_marca(nodo) and nodo not in leidas:
            mal.append(f"{nombre}:{nodo.lineno}")  # type: ignore[attr-defined]
    return marcas, mal


_CADENA = r"""(?:'(?:\\.|[^'\\])*'|"(?:\\.|[^"\\])*"|`(?:\\.|[^`\\])*`)"""
# `it('titulo', ` o `it.each([...])('titulo', `, hasta justo antes de `obligacion(`.
_DETRAS_DEL_TITULO = re.compile(
    rf"(?<![.\w])(?:it|test)(?:\.each\s*\(.{{0,3000}}?\)|\.each`[^`]*`)?\s*\(\s*{_CADENA}\s*,\s*\Z",
    re.S,
)
_ARGUMENTOS = re.compile(
    rf"obligacion\(\s*(?P<ids>{_CADENA}|\[\s*{_CADENA}(?:\s*,\s*{_CADENA})*\s*,?\s*\])"
    rf"(?:\s*,\s*(?P<parte>{_CADENA}))?\s*,?\s*\)\s*,"
)


def _sin_comentarios(texto: str) -> str:
    """Sin las lineas comentadas, con los mismos saltos. Un `//` a mitad de linea no se toca:
    puede ser de una URL."""
    texto = re.sub(r"^[ \t]*/\*.*?\*/", lambda m: "\n" * m[0].count("\n"), texto, flags=re.S | re.M)
    return re.sub(r"^[ \t]*//.*$", "", texto, flags=re.M)


def _marcas_de_ts(texto: str, nombre: str) -> tuple[list[Marca], list[str]]:
    texto = _sin_comentarios(texto)
    marcas: list[Marca] = []
    mal: list[str] = []
    for m in re.finditer(r"(?<![.\w])obligacion\s*\(", texto):
        sitio = f"{nombre}:{texto.count(chr(10), 0, m.start()) + 1}"
        llamada = _ARGUMENTOS.match(texto, m.start())
        detras = _DETRAS_DEL_TITULO.search(texto[max(0, m.start() - 4000) : m.start()])
        if not (llamada and detras):
            mal.append(sitio)
            continue
        parte = llamada["parte"][1:-1] if llamada["parte"] else None
        ids = [c[1:-1] for c in re.findall(_CADENA, llamada["ids"])]
        marcas += [Marca(i, parte, sitio) for i in ids]
    return marcas, mal


@cache
def _pruebas_del_panel() -> list[Path]:
    """Los mismos patrones que vigila `frontend/src/test/suite.test.ts`."""
    ficheros = [
        f
        for carpeta in ("src", "e2e", "e2e-stack")
        for f in (FRONTEND / carpeta).rglob("*")
        if re.search(r"\.(test|spec)\.tsx?$", f.name)
    ]
    assert len(ficheros) > 70, "la guarda dejo de ver las pruebas del panel"
    return ficheros


@cache
def _marcas() -> tuple[list[Marca], list[str]]:
    marcas: list[Marca] = []
    mal: list[str] = []
    for fichero in sorted(TESTS.glob("test_*.py")):
        nuevas, ilegibles = _marcas_de_python(fichero.read_text(encoding="utf-8"), fichero.name)
        marcas += nuevas
        mal += ilegibles
    for fichero in _pruebas_del_panel():
        ruta = str(fichero.relative_to(FRONTEND))
        nuevas, ilegibles = _marcas_de_ts(fichero.read_text(encoding="utf-8"), ruta)
        marcas += nuevas
        mal += ilegibles
    return marcas, mal


def test_toda_marca_se_puede_leer():
    _, mal = _marcas()
    assert mal == [], (
        'la marca va como decorador de la prueba, @pytest.mark.obligacion("6.10-05"), y en el '
        "panel detras del titulo, it('...', obligacion('6.10-05'), ...), con los ID escritos"
    )


def test_toda_marca_lleva_un_id_que_existe():
    marcas, _ = _marcas()
    perdidas = [f"{m.sitio} {m.id}" for m in marcas if m.id not in _filas()]
    assert perdidas == []


def test_una_marca_entera_solo_va_en_una_fila_que_cumple():
    """Si la prueba afirma la obligacion entera, la fila cambia de veredicto en el mismo commit;
    si afirma solo una parte, la marca dice cual. Sin esto, la prueba de un texto ataria
    despues la fila que ese texto solo tocaba."""
    marcas, _ = _marcas()
    filas = _filas()
    mal = [
        f"{m.sitio} {m.id}: la fila es {filas[m.id].veredicto}"
        for m in marcas
        if m.parte is None and m.id in filas and filas[m.id].veredicto not in CUMPLEN
    ]
    assert mal == [], "cambia el veredicto de la fila, o di la parte: obligacion(ID, parte=...)"


def _documentos_citados(fila: Fila) -> list[Path]:
    """Los documentos del repositorio que cita una fila Propuesta, sin la propia auditoria ni las
    listas de lo que falta: lo que se le dijo a TIMU esta en otro sitio."""
    rutas = [REPO / r for r in re.findall(r"docs/[\w\-/]+\.md", fila.evidencia)]
    rutas += [
        (AUDITORIA / r).resolve() for r in re.findall(r"\]\(([^)#]+\.md)[^)]*\)", fila.evidencia)
    ]
    ajenas = {DOCS / "pendiente-en-el-codigo.md", DOCS / "pendientes-externos.md"}
    return [r for r in rutas if r not in ajenas and AUDITORIA not in r.parents]


def _atadas() -> set[str]:
    marcas, _ = _marcas()
    con_prueba = {m.id for m in marcas if m.parte is None}
    con_documento = {
        f.id
        for f in _filas().values()
        if f.tipo == "Propuesta" and any(d.is_file() for d in _documentos_citados(f))
    }
    return con_prueba | con_documento


def test_cada_fila_que_cumple_lleva_su_prueba():
    atadas = _atadas()
    sueltas = [
        f"{f.sitio} {f.id}: {f.pide}"
        for f in _filas().values()
        if f.veredicto in CUMPLEN and not f.resume and f.id not in atadas | SIN_ATAR
    ]
    assert sueltas == [], (
        "marca la prueba que lo afirma con su ID; una Propuesta vale tambien con el documento "
        "que cita. SIN_ATAR solo encoge"
    )


def test_la_lista_de_lo_que_no_esta_atado_solo_encoge():
    filas, atadas = _filas(), _atadas()
    sobran = sorted(
        i
        for i in SIN_ATAR
        if i in atadas or i not in filas or filas[i].veredicto not in CUMPLEN or filas[i].resume
    )
    assert sobran == [], "ya no hacen falta en SIN_ATAR: borralas y baja el tope"
    assert len(SIN_ATAR) == TOPE_SIN_ATAR, "el tope baja con la lista, y no sube"


def test_las_pruebas_que_cita_una_fila_que_cumple_existen():
    """Las lineas de una fila se leen al commit de la auditoria; los nombres, hoy. Una prueba que
    se renombra o se borra deja la fila sin su evidencia."""
    funciones = {
        n.name
        for f in TESTS.glob("test_*.py")
        for n in ast.walk(ast.parse(f.read_text(encoding="utf-8")))
        if isinstance(n, ast.FunctionDef | ast.AsyncFunctionDef)
    }
    ficheros = {f.name for f in TESTS.glob("*.py")} | {f.name for f in _pruebas_del_panel()}
    perdidas = []
    for fila in _filas().values():
        if fila.veredicto not in CUMPLEN:
            continue
        for cita in re.findall(
            r"\btest_\w+(?:\.py)?|[\w.\-]+\.(?:test|spec)\.tsx?", fila.evidencia
        ):
            if cita not in (
                funciones if cita.startswith("test_") and "." not in cita else ficheros
            ):
                perdidas.append(f"{fila.sitio} {fila.id}: {cita}")
    assert perdidas == [], "la fila cita una prueba que ya no existe: corrige su evidencia"


# --- La guarda lee lo que tiene que leer --------------------------------------------------------


def test_la_guarda_lee_las_marcas_de_python():
    marcas, mal = _marcas_de_python(
        '@pytest.mark.obligacion("6.1-01", "6.1-02")\n'
        '@pytest.mark.obligacion("6.5-13", parte="el texto")\n'
        "async def test_a():\n    pass\n",
        "t.py",
    )
    assert [(m.id, m.parte) for m in marcas] == [
        ("6.1-01", None),
        ("6.1-02", None),
        ("6.5-13", "el texto"),
    ]
    assert mal == []


@pytest.mark.parametrize(
    "texto",
    [
        'pytestmark = pytest.mark.obligacion("6.1-01")',
        '@pytest.mark.obligacion("6.1-01")\nclass TestA:\n    pass',
        '@pytest.mark.obligacion("6.1-01")\ndef ayuda():\n    pass',
        "@pytest.mark.obligacion(ID)\ndef test_a():\n    pass",
        "@pytest.mark.obligacion()\ndef test_a():\n    pass",
        '@pytest.mark.obligacion("6.1-01", parte=P)\ndef test_a():\n    pass',
        '@pytest.mark.obligacion("6.1-01", motivo="x")\ndef test_a():\n    pass',
        'CASO = pytest.param(1, marks=pytest.mark.obligacion("6.1-01"))',
    ],
)
def test_la_guarda_rechaza_una_marca_de_python_que_no_puede_leer(texto: str):
    marcas, mal = _marcas_de_python(texto, "t.py")
    assert (marcas, len(mal)) == ([], 1)


@pytest.mark.parametrize(
    ("texto", "esperadas"),
    [
        ("it('dice (bien) algo', obligacion('6.1-01'), () => {})", [("6.1-01", None)]),
        ("test(\n  'x',\n  obligacion('6.1-01'),\n  async () => {})", [("6.1-01", None)]),
        ("it(`x`, obligacion(['6.1-01', '6.1-02']), f)", [("6.1-01", None), ("6.1-02", None)]),
        ("it('x', obligacion('6.5-13', 'el texto'), f)", [("6.5-13", "el texto")]),
        ("it.each([['a', 1]])('x %s', obligacion('6.1-01'), f)", [("6.1-01", None)]),
        ("  // it('x', obligacion('6.1-01'), f)", []),
        ("/*\nit('x', obligacion('6.1-01'), f)\n*/", []),
    ],
)
def test_la_guarda_lee_las_marcas_del_panel(texto: str, esperadas: list[tuple[str, str | None]]):
    marcas, mal = _marcas_de_ts(texto, "t.test.ts")
    assert ([(m.id, m.parte) for m in marcas], mal) == (esperadas, [])


@pytest.mark.parametrize(
    "texto",
    [
        "describe('x', obligacion('6.1-01'), () => {})",
        "it('x', () => { obligacion('6.1-01') })",
        "it('x', obligacion(ID), f)",
        "it('x', obligacion(), f)",
        "const marca = obligacion('6.1-01')",
        "it('x', f, obligacion('6.1-01'))",
        "it('x', obligacion('6.1-01'))",
    ],
)
def test_la_guarda_rechaza_una_marca_del_panel_que_no_puede_leer(texto: str):
    marcas, mal = _marcas_de_ts(texto, "t.test.ts")
    assert (marcas, len(mal)) == ([], 1)
