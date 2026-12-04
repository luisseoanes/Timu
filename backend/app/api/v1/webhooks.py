"""Webhooks entrantes de terceros: WhatsApp (por 360dialog) y pasarela de pagos.

Ambos endpoints son publicos por diseno (los llama el proveedor), asi que la
validacion es por cabecera secreta (360dialog no firma a un cliente directo) o por firma (la
pasarela), no por JWT. Responden rapido y encolan el procesamiento.
"""

import json

import structlog
from fastapi import APIRouter, Depends, HTTPException, Request, status

from app.api.deps import DbSession, publico
from app.core.database import SISTEMA, fijar_contexto
from app.core.enums import LineaWhatsApp
from app.core.eventos import EventoDominio
from app.core.outbox import publicar
from app.integrations.payments import verificar_evento_wompi
from app.integrations.whatsapp import verificar_webhook
from app.modules.cartera import pasarela
from app.modules.comunicaciones import service as comunicaciones

logger = structlog.get_logger(__name__)
router = APIRouter(prefix="/webhooks", tags=["webhooks"], dependencies=[Depends(publico)])


@router.post("/whatsapp/{linea}", status_code=status.HTTP_200_OK)
async def recibir_whatsapp(db: DbSession, request: Request, linea: LineaWhatsApp) -> dict[str, str]:
    """Mensajes entrantes y estados de entrega (6.19) de un numero de TIMU: cada uno tiene su
    direccion (unidad 63f). Se guarda en el outbox y se responde: 360dialog solo cuenta un 200
    en menos de 5 segundos como entregado (si no, se reintenta hasta 7 dias), y el procesamiento
    corre en el worker."""
    if not verificar_webhook(request.headers.get("authorization", "")):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Cabecera invalida")
    raw = await request.body()
    # Cabecera de 360dialog validada: lo que sigue lo hace el sistema, no un visitante anonimo.
    await db.run_sync(fijar_contexto, SISTEMA)
    datos = {"payload": json.loads(raw), "linea": linea.value}
    publicar(db, EventoDominio(comunicaciones.EVENTO_WEBHOOK, datos))
    return {"status": "encolado"}


@router.post("/pagos", status_code=status.HTTP_200_OK)
async def recibir_pago(db: DbSession, request: Request) -> dict[str, str]:
    """6.2 Conciliacion: el evento se guarda (una sola vez aunque llegue repetido) y
    se procesa en segundo plano. Wompi reintenta si no recibe 200."""
    try:
        evento = json.loads(await request.body())
    except ValueError as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Cuerpo invalido") from e
    if not verificar_evento_wompi(evento):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Firma invalida")
    # Firma de la pasarela validada: el registro lo hace el sistema.
    await db.run_sync(fijar_contexto, SISTEMA)
    _, nuevo = await db.run_sync(pasarela.registrar_evento, evento)
    return {"status": "encolado" if nuevo else "duplicado"}
