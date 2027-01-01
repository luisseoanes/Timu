"""La lista de preguntas a TIMU dice el estado de cada una, y nada respondido se vuelve a preguntar.

El 2026-12-25 se le envio, con un mensaje que llevaba solo lo pendiente, un adjunto con 13 preguntas
que ya habia respondido. TIMU se quejo el 2026-12-29. `scripts/preguntas_timu.py` lo comprueba antes
de escribirle."""

import zipfile

import pytest

from scripts.preguntas_timu import (
    ESTADOS,
    RESPONDIDA,
    TABLA,
    Pregunta,
    estados,
    leer,
    main,
    preguntadas,
    revisar,
)

pytestmark = pytest.mark.unit


def test_cada_pregunta_tiene_su_estado_y_lo_que_timu_ya_dijo():
    tabla = estados(TABLA.read_text(encoding="utf-8"))
    assert list(tabla) == list(range(1, len(tabla) + 1))
    for numero, pregunta in tabla.items():
        assert pregunta.estado in ESTADOS, f"{numero}: {pregunta.estado}"
        assert pregunta.dijo, f"{numero} no dice que respondio TIMU"
        if pregunta.estado == "En parte":
            assert "**Falta**" in pregunta.dijo, f"{numero} no dice que falta"


@pytest.mark.parametrize(
    ("texto", "numeros"),
    [
        ("• *11.* Cuando un beneficio es «al año», ¿se cuenta desde enero?", {11}),
        ("• *1 y 2.* ¿Cuántos días antes?\n• *33, 34 y 35.* ¿Qué cuentan?", {1, 2, 33, 34, 35}),
        # El signo de apertura puede venir en la linea siguiente del mismo parrafo.
        ("14. En una hospitalización\no una urgencia, ¿la familia va con una orden?", {14}),
        # Un titulo numerado o una pregunta que se nombra no es preguntarla.
        ("*2. La pregunta 69*\n\nMuchas gracias. ¿Les parece bien?", set()),
        ("Las que más nos ayudan son la 11, la 12 y la 13.", set()),
    ],
)
def test_encuentra_las_preguntas_numeradas_de_un_texto(texto: str, numeros: set[int]):
    assert preguntadas(texto) == numeros


def test_lo_respondido_no_sale_y_lo_demas_recuerda_lo_que_ya_dijo():
    tabla = {
        3: Pregunta("6.2-05", RESPONDIDA, "49"),
        4: Pregunta("6.2-10", "En parte", "Cobran por WhatsApp. **Falta** el débito"),
    }
    sobran, avisos = revisar("3. ¿Se cobran?\n\n4. ¿Hay débito?\n\n99. ¿Y esta?", tabla)
    assert [linea.split(".")[0] for linea in sobran] == ["3", "99"]
    assert avisos == ["4. En parte. Cobran por WhatsApp. **Falta** el débito"]


def test_mira_tambien_los_adjuntos(tmp_path):
    mensaje = tmp_path / "mensaje.txt"
    mensaje.write_text("Hola. Les dejamos lo que falta.", encoding="utf-8")
    adjunto = tmp_path / "preguntas.docx"
    with zipfile.ZipFile(adjunto, "w") as z:
        z.writestr("word/document.xml", "<w:p><w:t>47. ¿Se congela al quinto día?</w:t></w:p>")
    assert "47. ¿Se congela" in leer(adjunto)
    assert main([str(mensaje)]) == 0
    assert main([str(mensaje), str(adjunto)]) == 1
