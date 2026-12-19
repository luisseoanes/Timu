"""Las plantillas de WhatsApp que envia la plataforma por su codigo (6.19).

Fuera de la ventana de 24 h, WhatsApp solo deja escribir con una plantilla registrada y aprobada en
Meta, y el codigo la cita por su nombre. Cada dominio declara aqui las que envia y para que, como
los eventos (`core/eventos.py`): asi Administracion puede decir cuales faltan en el catalogo y que
deja de enviarse sin ellas (`reglas.plantillas_faltantes`). Las que citan las reglas se leen de las
reglas; las de una campana las elige el equipo entre las aprobadas.
"""

from dataclasses import dataclass, field


@dataclass
class PlantillaDeclarada:
    codigo: str
    # Nombre para el equipo hasta que la plantilla se registre con el suyo (valor provisional).
    titulo: str
    # Lo que deja de enviarse por WhatsApp sin ella, en minuscula: «la bienvenida al afiliarse».
    usos: list[str] = field(default_factory=list)
    # Los botones de respuesta rapida que lleva en Meta (unidad 9c). Van en el codigo y no en el
    # catalogo: quien la declara es quien sabe que hacer cuando la persona toca uno.
    botones: tuple[str, ...] = ()


_DECLARADAS: dict[str, PlantillaDeclarada] = {}

# Unidad 8d-3: las que prometen las pantallas sin sesion (el ingreso con codigo, la recuperacion y
# el registro en linea). Las declara su dominio; aqui solo se nombran para que
# `GET /comunicaciones/canales` diga si salen sin importar esos dominios.
PLANTILLAS_DE_PANTALLAS_PUBLICAS = ("codigo_ingreso", "recuperar_clave", "completar_afiliacion")


# Lo que admite Meta en el texto de un boton de respuesta rapida.
MAX_TEXTO_BOTON = 25


def declarar_plantilla(codigo: str, titulo: str, uso: str, *, botones: tuple[str, ...] = ()) -> str:
    """Declara una plantilla que el dominio envia y devuelve su codigo para usarlo como constante:
    `PLANTILLA_BIENVENIDA = declarar_plantilla("bienvenida", "Bienvenida", "la bienvenida")`. Con
    `botones`, se registra en Meta con ellos, y lo que la persona toque llega a quien se conecte
    con `comunicaciones.conectar_botones`."""
    largos = [b for b in botones if len(b) > MAX_TEXTO_BOTON]
    if largos:
        raise ValueError(f"Un boton admite {MAX_TEXTO_BOTON} caracteres: {largos}")
    declarada = _DECLARADAS.setdefault(codigo, PlantillaDeclarada(codigo, titulo, botones=botones))
    if uso not in declarada.usos:
        declarada.usos.append(uso)
    return codigo


def botones_de(codigo: str) -> tuple[str, ...]:
    """Los botones de una plantilla declarada; ninguno si no la declara el codigo."""
    declarada = _DECLARADAS.get(codigo)
    return declarada.botones if declarada else ()


def plantillas_declaradas() -> dict[str, PlantillaDeclarada]:
    return dict(_DECLARADAS)
