"""Lo que comparten los schemas de un PATCH."""

from pydantic import BaseModel


def sin_vacios[M: BaseModel](datos: M, obligatorios: tuple[str, ...]) -> M:
    """Un campo que no se manda no cambia, y uno obligatorio no admite un null: sin esto la base lo
    rechaza con un «ya existe». Va en un `model_validator(mode="after")` del schema."""
    vacios = [c for c in obligatorios if c in datos.model_fields_set and getattr(datos, c) is None]
    if vacios:
        raise ValueError(f"No puede quedar vacío ({', '.join(vacios)})")
    return datos
