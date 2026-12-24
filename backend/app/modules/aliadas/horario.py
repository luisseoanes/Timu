"""El horario de un aliado por dias, y su texto, que se arma solo (docs/portada-publica.md, «El
editor de aliados, lo decidido»). Se guarda como JSON en la aliada: nada lo consulta por partes."""

from typing import Annotated, Any, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.core.tiempo import con_punto

Dia = Literal["lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo", "festivos"]
SEMANA: tuple[Dia, ...] = (
    "lunes",
    "martes",
    "miercoles",
    "jueves",
    "viernes",
    "sabado",
    "domingo",
)
Hora = Annotated[str, Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")]

# En un tramo («lunes a sábado») y solos («sábados de…»).
_EN_TRAMO = dict(
    zip(
        SEMANA,
        ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"),
        strict=True,
    )
)
_SOLO = {**_EN_TRAMO, "sabado": "sábados", "domingo": "domingos", "festivos": "festivos"}


class FranjaHorario(BaseModel):
    """De una hora a otra. Si termina antes de empezar, cierra al dia siguiente."""

    desde: Hora
    hasta: Hora


class DiaHorario(BaseModel):
    como: Literal["franjas", "cerrado", "todo_el_dia"]
    franjas: list[FranjaHorario] = Field(default_factory=list, max_length=6)


def _revisar(dia: Dia, dato: DiaHorario) -> None:
    """Las franjas quedan en orden. Lo que no cuadra se dice con su dia: lo lee quien lo escribe."""
    cuando = "los festivos" if dia == "festivos" else f"el {_EN_TRAMO[dia]}"
    if dato.como == "franjas" and not dato.franjas:
        raise ValueError(f"Falta a qué hora abre y cierra {cuando}")
    if dato.como != "franjas" and dato.franjas:
        raise ValueError(f"Sobran las horas {cuando}: está cerrado o abierto todo el día")
    dato.franjas.sort(key=lambda f: f.desde)
    for i, f in enumerate(dato.franjas):
        if f.desde == f.hasta:
            raise ValueError(f"Abre y cierra a la misma hora {cuando}")
        siguiente = dato.franjas[i + 1] if i + 1 < len(dato.franjas) else None
        if siguiente and (f.hasta < f.desde or siguiente.desde < f.hasta):
            raise ValueError(f"Dos horarios se cruzan {cuando}")


class HorarioAliada(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Las 24 horas, todos los dias.
    siempre: bool = False
    # Un dia que no esta no se nombra: no se sabe. Cerrado es otra cosa, y se dice.
    dias: dict[Dia, DiaHorario] = Field(default_factory=dict)
    nota: Annotated[str, Field(max_length=300)] | None = None

    @model_validator(mode="after")
    def _coherente(self) -> Self:
        if self.siempre and self.dias:
            raise ValueError("Con las 24 horas todos los días no hay horario por día")
        for dia, dato in self.dias.items():
            _revisar(dia, dato)
        self.nota = (self.nota or "").strip() or None
        return self


def para_guardar(horario: HorarioAliada | None) -> dict[str, Any] | None:
    """Uno sin nada escrito es no tener horario."""
    if horario is None or not (horario.siempre or horario.dias or horario.nota):
        return None
    return horario.model_dump(mode="json")


def es_24_horas(dato: dict[str, Any] | None) -> bool:
    if dato is None:
        return False
    h = HorarioAliada.model_validate(dato)
    dias = [h.dias.get(d) for d in SEMANA]
    if "festivos" in h.dias:
        dias.append(h.dias["festivos"])
    return h.siempre or all(d is not None and d.como == "todo_el_dia" for d in dias)


def _hora(texto: str) -> str:
    hora, minutos = int(texto[:2]), texto[3:]
    # El mediodia es «12:00 m.» en Colombia: «12:00 p. m.» se lee como la medianoche.
    tramo = "m." if texto == "12:00" else "a. m." if hora < 12 else "p. m."
    return f"{hora % 12 or 12}:{minutos} {tramo}"


def _cuando(dia: DiaHorario) -> str:
    if dia.como == "cerrado":
        return "cerrado"
    if dia.como == "todo_el_dia":
        return "las 24 horas"
    return " y ".join(f"de {_hora(f.desde)} a {_hora(f.hasta)}" for f in dia.franjas)


def _nombres(dias: list[Dia]) -> str:
    """«lunes a viernes», «lunes y miércoles», «sábados, domingos y festivos»."""
    tramos: list[list[Dia]] = []
    for d in dias:
        seguido = tramos and d in SEMANA and SEMANA.index(d) == SEMANA.index(tramos[-1][-1]) + 1
        if seguido:
            tramos[-1].append(d)
        else:
            tramos.append([d])
    partes: list[str] = []
    for t in tramos:
        if len(t) > 2:
            partes.append(f"{_EN_TRAMO[t[0]]} a {_EN_TRAMO[t[-1]]}")
        else:
            partes += [_SOLO[d] for d in t]
    return " y ".join([", ".join(partes[:-1]), partes[-1]] if len(partes) > 1 else partes)


def en_palabras(dato: dict[str, Any] | None) -> str | None:
    """«Lunes a viernes de 8:00 a. m. a 5:00 p. m., sábados de…», con la nota al final."""
    if dato is None:
        return None
    h = HorarioAliada.model_validate(dato)
    if h.siempre:
        texto = "24 horas"
    else:
        # Los dias con el mismo horario van juntos, en el orden de la semana.
        grupos: dict[str, list[Dia]] = {}
        for d in (*SEMANA, "festivos"):
            if d in h.dias:
                grupos.setdefault(_cuando(h.dias[d]), []).append(d)
        texto = ", ".join(f"{_nombres(dias)} {cuando}" for cuando, dias in grupos.items())
        texto = texto[:1].upper() + texto[1:]
    return " ".join(p for p in (con_punto(texto) if texto and h.nota else texto, h.nota) if p)
