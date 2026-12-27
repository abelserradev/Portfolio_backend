import html
import logging

import httpx

from app.core.config import Settings

logger = logging.getLogger(__name__)


class ContactNotifier:
    """Entrega el formulario de contacto a los buzones del titular. No escribe al visitante."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    @property
    def clave_configurada(self) -> bool:
        return bool((self._settings.RESEND_API_KEY or "").strip())

    def destinatarios(self) -> list[str]:
        vistos: list[str] = []
        for crudo in (
            self._settings.CONTACT_NOTIFY_TO,
            self._settings.RESEND_NOTIFY_TO,
        ):
            correo = (crudo or "").strip()
            if correo and correo.lower() not in {item.lower() for item in vistos}:
                vistos.append(correo)
        return vistos

    async def enviar_mensaje(
        self,
        *,
        nombre: str,
        correo: str,
        asunto: str,
        mensaje: str,
    ) -> bool:
        api_key = (self._settings.RESEND_API_KEY or "").strip()
        if not api_key:
            return False

        destinos = self.destinatarios()
        if not destinos:
            return False

        payload = {
            "from": self._settings.RESEND_FROM_EMAIL,
            "to": destinos,
            "reply_to": correo,
            "subject": f"Contacto portfolio — {asunto}",
            "html": self._plantilla(nombre, correo, asunto, mensaje),
        }
        try:
            async with httpx.AsyncClient(timeout=20.0) as client:
                resp = await client.post(
                    "https://api.resend.com/emails",
                    headers={
                        "Authorization": f"Bearer {api_key}",
                        "Content-Type": "application/json",
                    },
                    json=payload,
                )
                resp.raise_for_status()
            return True
        except Exception as exc:
            # No registrar la clave ni el cuerpo: solo el tipo de fallo
            status = getattr(getattr(exc, "response", None), "status_code", None)
            logger.warning(
                "Resend contact send failed status=%s err=%s",
                status,
                type(exc).__name__,
            )
            return False

    def _plantilla(self, nombre: str, correo: str, asunto: str, mensaje: str) -> str:
        filas = [
            ("Nombre", nombre),
            ("Correo", correo),
            ("Asunto", asunto),
            ("Mensaje", mensaje),
        ]
        cuerpo = "".join(
            f"<tr><td>{html.escape(etiqueta)}</td><td>{html.escape(valor)}</td></tr>"
            for etiqueta, valor in filas
        )
        return (
            "<h2>Nuevo mensaje del formulario de contacto</h2>"
            f'<table border="1" cellpadding="6">{cuerpo}</table>'
        )
