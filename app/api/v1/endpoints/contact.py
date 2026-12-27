from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status

from app.common.privacy import enmascarar_email
from app.core.config import get_settings
from app.core.dependencies import get_contact_notifier
from app.schemas.contact import ContactSubmitRequest, ContactSubmitResponse
from app.security.rate_limit import limiter
from app.services.analytics_logger import registrar_evento_analytics
from app.services.contact_notifier import ContactNotifier

router = APIRouter(prefix="/contact", tags=["contact"])
_settings = get_settings()


@router.post("", response_model=ContactSubmitResponse)
@limiter.limit(_settings.CONTACT_RATE_LIMIT)
async def enviar_contacto(
    request: Request,
    response: Response,
    body: ContactSubmitRequest,
    notifier: Annotated[ContactNotifier, Depends(get_contact_notifier)],
) -> ContactSubmitResponse:
    correo_visible = enmascarar_email(str(body.email))
    if not notifier.clave_configurada:
        registrar_evento_analytics(
            "contact.failed",
            request=request,
            metadata={"email": correo_visible, "reason": "missing_key"},
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="El envío de correo no está configurado.",
        )

    entregado = await notifier.enviar_mensaje(
        nombre=body.name,
        correo=str(body.email),
        asunto=body.subject,
        mensaje=body.message,
    )
    if not entregado:
        registrar_evento_analytics(
            "contact.failed",
            request=request,
            metadata={"email": correo_visible, "reason": "resend"},
        )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="No se pudo enviar el mensaje.",
        )

    registrar_evento_analytics(
        "contact.submitted",
        request=request,
        metadata={
            "email": correo_visible,
            "message_chars": len(body.message),
        },
    )
    return ContactSubmitResponse(ok=True)
