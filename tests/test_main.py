# supervaize_hello_world/tests/test_main.py
"""main.py is the Vercel entrypoint; importing it must not break on an SDK upgrade."""

from contextlib import asynccontextmanager
from unittest.mock import AsyncMock

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import (
    Encoding,
    NoEncryption,
    PrivateFormat,
)
from fastapi.testclient import TestClient
from supervaizer import Account
from supervaizer.__version__ import VERSION
from supervaizer.common import ApiError, ApiSuccess
from supervaizer.contracts import WorkspaceAuthorizationSettings

from supervaizer_control import AGENT_VERSION


STUDIO_AUDIENCE = "supervaizer-server:studio-server"


def test_main_imports_and_serves_context(client):
    import main

    assert main.app is client.app
    resp = client.get("/api/context")
    assert resp.status_code == 200
    body = resp.json()
    assert body["version"] == VERSION
    assert body["agent_version"] == AGENT_VERSION
    assert "\n" not in body["base"]


@pytest.fixture
def vercel_app(monkeypatch):
    import main

    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setenv("VERCEL_ENV", "production")
    server = main.sv_server
    monkeypatch.setattr(
        server,
        "workspace_authorization",
        WorkspaceAuthorizationSettings(
            enabled=True,
            issuer="https://studio.example.test",
            jwks_url="https://studio.example.test/jwks",
        ),
    )
    for agent in server.agents:
        monkeypatch.setattr(agent, "server_agent_id", None)
    return main.app, server


def _studio_registration_response(server, missing_last_agent=False):
    agents = server.agents[:-1] if missing_last_agent else server.agents
    return ApiSuccess(
        message="Controller registered",
        detail={
            "object": {
                "supervaizer_handshake": {
                    "controller_api_key_match": True,
                    "workspace_authorization": {
                        "audience": STUDIO_AUDIENCE,
                        "agents": [
                            {"id": f"studio-{agent.slug}", "slug": agent.slug}
                            for agent in agents
                        ],
                    },
                }
            }
        },
    )


def test_vercel_loads_studio_agent_ids_before_serving(vercel_app, monkeypatch):
    import main

    app, server = vercel_app
    register = AsyncMock(return_value=_studio_registration_response(server))
    monkeypatch.setattr(Account, "register_server", register)
    lifecycle = []

    @asynccontextmanager
    async def controller_lifespan(application):
        assert application is app
        register.assert_awaited_once_with(server)
        lifecycle.append("started")
        try:
            yield {"controller_ready": True}
        finally:
            lifecycle.append("stopped")

    monkeypatch.setattr(main, "_controller_lifespan", controller_lifespan)

    register.assert_not_awaited()
    with TestClient(app) as client:
        assert len(server.agents) == 2
        for agent in server.agents:
            assert agent.server_agent_id == f"studio-{agent.slug}"
        assert server.workspace_authorization.audience == STUDIO_AUDIENCE
        assert client.app_state["controller_ready"] is True
        assert client.get("/api/context").status_code == 200
    assert lifecycle == ["started", "stopped"]


def test_vercel_rejects_unsuccessful_studio_registration(vercel_app, monkeypatch):
    app, _ = vercel_app
    register = AsyncMock(return_value=ApiError(message="Registration rejected"))
    monkeypatch.setattr(Account, "register_server", register)

    with pytest.raises(
        RuntimeError, match="Vercel controller registration with Studio failed"
    ):
        with TestClient(app):
            pytest.fail("App served requests after Studio rejected registration")

    register.assert_awaited_once()


def test_vercel_rejects_missing_studio_agent_id(vercel_app, monkeypatch):
    app, server = vercel_app
    register = AsyncMock(
        return_value=_studio_registration_response(server, missing_last_agent=True)
    )
    monkeypatch.setattr(Account, "register_server", register)

    with pytest.raises(RuntimeError, match=r"did not return Studio agent id\(s\)"):
        with TestClient(app):
            pytest.fail("App served requests before all Studio agent IDs were loaded")

    register.assert_awaited_once()


def test_local_asgi_startup_does_not_register_with_studio(monkeypatch):
    import main

    monkeypatch.delenv("VERCEL", raising=False)
    register = AsyncMock()
    monkeypatch.setattr(Account, "register_server", register)

    with TestClient(main.app) as client:
        assert client.get("/api/context").status_code == 200

    register.assert_not_awaited()


@pytest.fixture
def isolated_workspace_authorization(monkeypatch):
    for suffix in (
        "REQUIRED",
        "ISSUER",
        "JWKS_URL",
        "PUBLIC_KEY",
        "AUDIENCE",
        "LEEWAY_SECONDS",
    ):
        monkeypatch.delenv(f"SUPERVAIZER_WORKSPACE_AUTH_{suffix}", raising=False)


def test_production_studio_workspace_authorization_defaults(
    isolated_workspace_authorization,
):
    from supervaizer.server_config import _resolve_workspace_authorization_settings

    account = Account(
        api_key="test-key",
        api_url="https://app.supervaize.com",
        workspace_id="hello-world",
    )

    settings = _resolve_workspace_authorization_settings(
        None, studio_account=account
    )

    assert settings.enabled
    assert settings.issuer == "https://studio.supervaize.com"
    assert settings.jwks_url == (
        "https://app.supervaize.com/w/hello-world/api/v1/workspace-agent-grants/jwks/"
    )


@pytest.mark.parametrize(
    ("api_url", "issuer"),
    [
        ("https://staging.example.test", None),
        ("https://app.supervaize.com", "https://custom.example.test"),
    ],
)
def test_explicit_or_nonproduction_workspace_auth_env_overrides_sdk_defaults(
    isolated_workspace_authorization, monkeypatch, api_url, issuer
):
    from supervaizer.server_config import _resolve_workspace_authorization_settings

    if issuer:
        monkeypatch.setenv("SUPERVAIZER_WORKSPACE_AUTH_ISSUER", issuer)
    account = Account(api_key="test-key", api_url=api_url, workspace_id="hello-world")

    settings = _resolve_workspace_authorization_settings(
        None, studio_account=account
    )

    if issuer:
        assert settings.issuer == issuer
        assert settings.jwks_url is None
    else:
        assert settings.enabled is False
        assert settings.issuer is None


@pytest.fixture
def vercel_identity(monkeypatch):
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.delenv("SUPERVAIZER_LOCAL_MODE", raising=False)
    monkeypatch.setenv("SUPERVAIZE_API_KEY", "test-studio-key")
    monkeypatch.setenv("SUPERVAIZE_WORKSPACE_ID", "hello-world")
    monkeypatch.setenv("SUPERVAIZER_PUBLIC_URL", "https://controller.example.test")
    monkeypatch.setenv("SUPERVAIZER_SERVER_ID", "stable-server-id")
    monkeypatch.setenv("SUPERVAIZER_API_KEY", "test-callback-key")
    monkeypatch.delenv("SUPERVAIZER_PRIVATE_KEY", raising=False)


def test_vercel_reuses_configured_rsa_key(vercel_identity, monkeypatch):
    from supervaizer_control import _vercel_private_key

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem = key.private_bytes(Encoding.PEM, PrivateFormat.PKCS8, NoEncryption())
    monkeypatch.setenv("SUPERVAIZER_PRIVATE_KEY", pem.decode())

    loaded_key = _vercel_private_key()

    assert loaded_key is not None
    assert loaded_key.private_numbers() == key.private_numbers()


@pytest.mark.parametrize(
    ("private_key", "error"),
    [
        (None, "Vercel Studio registration requires SUPERVAIZER_PRIVATE_KEY"),
        ("invalid-pem", "SUPERVAIZER_PRIVATE_KEY must be an unencrypted RSA PEM"),
    ],
)
def test_vercel_refuses_to_generate_replacement_key(
    vercel_identity, monkeypatch, private_key, error
):
    from supervaizer_control import _vercel_private_key

    if private_key is not None:
        monkeypatch.setenv("SUPERVAIZER_PRIVATE_KEY", private_key)

    with pytest.raises(RuntimeError, match=error):
        _vercel_private_key()


def test_vercel_rejects_placeholder_server_id(vercel_identity, monkeypatch):
    from supervaizer_control import _vercel_private_key

    monkeypatch.setenv("SUPERVAIZER_SERVER_ID", "TBD")
    monkeypatch.setenv("SUPERVAIZER_PRIVATE_KEY", "unused")

    with pytest.raises(RuntimeError, match="Set SUPERVAIZER_SERVER_ID to a stable"):
        _vercel_private_key()
