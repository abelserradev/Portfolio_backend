import uuid
from unittest.mock import AsyncMock

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select

from app.core.dependencies import get_contact_notifier
from app.main import app
from app.models.chat import QuoteLead


def _headers_ip_aislada() -> dict[str, str]:
    octetos = uuid.uuid4().bytes
    return {"X-Forwarded-For": f"198.51.100.{octetos[0]}.{octetos[1]}"}


def _payload(**overrides: str) -> dict[str, str]:
    datos = {
        "name": "Ana Pérez",
        "email": "ana.visitante@example.com",
        "subject": "Quiero un sitio",
        "message": "Necesito una landing para el taller.",
    }
    datos.update(overrides)
    return datos


def _notifier(ok: bool = True) -> AsyncMock:
    notifier = AsyncMock()
    notifier.enviar_mensaje = AsyncMock(return_value=ok)
    return notifier


@pytest.mark.asyncio
async def test_contact_valido_responde_ok_y_entrega_los_cuatro_datos(
    client: AsyncClient, caplog: pytest.LogCaptureFixture
) -> None:
    notifier = _notifier(True)
    app.dependency_overrides[get_contact_notifier] = lambda: notifier

    with caplog.at_level("INFO", logger="buildforge.analytics"):
        resp = await client.post(
            "/api/v1/contact",
            json=_payload(),
            headers=_headers_ip_aislada(),
        )

    assert resp.status_code == 200
    assert resp.json() == {"ok": True}
    notifier.enviar_mensaje.assert_awaited_once_with(
        nombre="Ana Pérez",
        correo="ana.visitante@example.com",
        asunto="Quiero un sitio",
        mensaje="Necesito una landing para el taller.",
    )
    texto = caplog.text
    assert "contact.submitted" in texto
    assert "an***@example.com" in texto
    assert "ana.visitante@example.com" not in texto


@pytest.mark.asyncio
async def test_contact_acepta_nombre_al_limite_con_espacio_final(
    client: AsyncClient,
) -> None:
    notifier = _notifier(True)
    app.dependency_overrides[get_contact_notifier] = lambda: notifier
    nombre = "A" * 120

    resp = await client.post(
        "/api/v1/contact",
        json=_payload(name=f"{nombre} "),
        headers=_headers_ip_aislada(),
    )

    assert resp.status_code == 200
    assert notifier.enviar_mensaje.await_args.kwargs["nombre"] == nombre


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "cuerpo",
    [
        {"email": "ana@example.com", "subject": "Asunto", "message": "Hola"},
        {"name": "Ana", "subject": "Asunto", "message": "Hola"},
        {"name": "Ana", "email": "ana@example.com", "message": "Hola"},
        {"name": "Ana", "email": "ana@example.com", "subject": "Asunto"},
        {
            "name": "   ",
            "email": "ana@example.com",
            "subject": "Asunto",
            "message": "Hola",
        },
        {
            "name": "Ana",
            "email": "no-es-correo",
            "subject": "Asunto",
            "message": "Hola",
        },
        {
            "name": "A" * 121,
            "email": "ana@example.com",
            "subject": "Asunto",
            "message": "Hola",
        },
        {
            "name": "Ana",
            "email": "ana@example.com",
            "subject": "   ",
            "message": "Hola",
        },
        {
            "name": "Ana",
            "email": "ana@example.com",
            "subject": "S" * 161,
            "message": "Hola",
        },
        {
            "name": "Ana",
            "email": "ana@example.com",
            "subject": "Asunto",
            "message": "M" * 4001,
        },
    ],
)
async def test_contact_invalido_no_llama_al_notificador(
    client: AsyncClient, cuerpo: dict[str, str]
) -> None:
    notifier = _notifier(True)
    app.dependency_overrides[get_contact_notifier] = lambda: notifier

    resp = await client.post(
        "/api/v1/contact",
        json=cuerpo,
        headers=_headers_ip_aislada(),
    )

    assert resp.status_code == 422
    notifier.enviar_mensaje.assert_not_called()


@pytest.mark.asyncio
async def test_contact_sin_clave_responde_error_sin_afirmar_envio(
    client: AsyncClient,
) -> None:
    from app.core.config import Settings
    from app.services.contact_notifier import ContactNotifier

    notifier = ContactNotifier(
        Settings(
            RESEND_API_KEY=None,
            RESEND_NOTIFY_TO="abelserra.wtl@gmail.com",
            CONTACT_NOTIFY_TO="aj_serra@hotmail.com",
        )
    )
    app.dependency_overrides[get_contact_notifier] = lambda: notifier

    resp = await client.post(
        "/api/v1/contact",
        json=_payload(),
        headers=_headers_ip_aislada(),
    )

    assert resp.status_code == 503
    cuerpo = resp.text.lower()
    assert "enviado" not in cuerpo
    assert resp.json().get("ok") is not True


@pytest.mark.asyncio
async def test_contact_fallo_resend_responde_error(client: AsyncClient) -> None:
    notifier = _notifier(False)
    notifier.tiene_clave = True
    app.dependency_overrides[get_contact_notifier] = lambda: notifier

    resp = await client.post(
        "/api/v1/contact",
        json=_payload(),
        headers=_headers_ip_aislada(),
    )

    assert resp.status_code == 502
    assert "enviado" not in resp.text.lower()
    assert resp.json().get("ok") is not True


@pytest.mark.asyncio
async def test_contact_no_guarda_lead_ni_escribe_al_visitante(
    client: AsyncClient,
) -> None:
    from app.db.session import get_db

    notifier = _notifier(True)
    app.dependency_overrides[get_contact_notifier] = lambda: notifier

    override = app.dependency_overrides[get_db]
    session = None
    async for item in override():
        session = item
        break
    assert session is not None
    antes = await session.scalar(select(func.count()).select_from(QuoteLead))

    resp = await client.post(
        "/api/v1/contact",
        json=_payload(),
        headers=_headers_ip_aislada(),
    )

    despues = await session.scalar(select(func.count()).select_from(QuoteLead))
    assert resp.status_code == 200
    assert despues == antes
    kwargs = notifier.enviar_mensaje.await_args.kwargs
    assert kwargs["correo"] == "ana.visitante@example.com"


@pytest.mark.asyncio
async def test_contact_rate_limit_retorna_429(client: AsyncClient) -> None:
    notifier = _notifier(True)
    app.dependency_overrides[get_contact_notifier] = lambda: notifier
    headers = _headers_ip_aislada()

    for _ in range(5):
        ok = await client.post("/api/v1/contact", json=_payload(), headers=headers)
        assert ok.status_code == 200

    bloqueado = await client.post("/api/v1/contact", json=_payload(), headers=headers)
    assert bloqueado.status_code == 429
    assert notifier.enviar_mensaje.await_count == 5
