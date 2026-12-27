from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.core.config import Settings
from app.services.contact_notifier import ContactNotifier


def _settings(**overrides: object) -> Settings:
    datos = {
        "RESEND_API_KEY": "re_test_key_not_real",
        "RESEND_FROM_EMAIL": "onboarding@resend.dev",
        "RESEND_NOTIFY_TO": "abelserra.wtl@gmail.com",
        "CONTACT_NOTIFY_TO": "aj_serra@hotmail.com",
    }
    datos.update(overrides)
    return Settings(**datos)


def _cliente_resend() -> AsyncMock:
    mock_resp = MagicMock()
    mock_resp.raise_for_status = MagicMock()
    mock_client = AsyncMock()
    mock_client.post = AsyncMock(return_value=mock_resp)
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)
    return mock_client


@pytest.mark.asyncio
async def test_enviar_contacto_publica_ambos_destinatarios_y_reply_to() -> None:
    notifier = ContactNotifier(_settings())
    mock_client = _cliente_resend()

    with patch(
        "app.services.contact_notifier.httpx.AsyncClient", return_value=mock_client
    ):
        ok = await notifier.enviar_mensaje(
            nombre="Ana <script>",
            correo="ana@example.com",
            asunto="Proyecto",
            mensaje="Hola <b>mundo</b>",
        )

    assert ok is True
    assert mock_client.post.await_count == 1
    payload = mock_client.post.await_args.kwargs["json"]
    assert payload["to"] == ["aj_serra@hotmail.com", "abelserra.wtl@gmail.com"]
    assert payload["reply_to"] == "ana@example.com"
    assert "ana@example.com" not in payload["to"]
    html = payload["html"]
    assert "Ana &lt;script&gt;" in html
    assert "Hola &lt;b&gt;mundo&lt;/b&gt;" in html
    assert "<script>" not in html
    assert "Proyecto" in html
    assert "ana@example.com" in html
    assert mock_client.post.await_args.args[0] == "https://api.resend.com/emails"


@pytest.mark.asyncio
async def test_enviar_contacto_sin_clave_no_llama_resend() -> None:
    notifier = ContactNotifier(_settings(RESEND_API_KEY=None))
    mock_client = _cliente_resend()

    with patch(
        "app.services.contact_notifier.httpx.AsyncClient", return_value=mock_client
    ):
        ok = await notifier.enviar_mensaje(
            nombre="Ana",
            correo="ana@example.com",
            asunto="Proyecto",
            mensaje="Hola",
        )

    assert ok is False
    mock_client.post.assert_not_called()


@pytest.mark.asyncio
async def test_enviar_contacto_falla_si_resend_rechaza() -> None:
    notifier = ContactNotifier(_settings())
    mock_client = _cliente_resend()
    mock_client.post.return_value.raise_for_status.side_effect = RuntimeError(
        "resend down"
    )

    with patch(
        "app.services.contact_notifier.httpx.AsyncClient", return_value=mock_client
    ):
        ok = await notifier.enviar_mensaje(
            nombre="Ana",
            correo="ana@example.com",
            asunto="Proyecto",
            mensaje="Hola",
        )

    assert ok is False
    assert mock_client.post.await_count == 1
