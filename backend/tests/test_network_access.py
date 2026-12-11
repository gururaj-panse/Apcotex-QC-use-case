import json
from pathlib import Path

from test_auth import auth_client as shared_auth_client

from app.core.config import settings

auth_client = shared_auth_client


def test_network_launcher_allows_lan_login_without_wildcard_origins(auth_client, monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    import run_local

    env = run_local.server_environment({"database_url": "sqlite://"}, ["192.168.10.20"])
    origins = json.loads(env["CORS_ORIGINS"])
    assert "*" not in origins
    monkeypatch.setattr(settings, "cors_origins", origins)
    client, _ = auth_client
    response = client.post(
        "/api/v1/auth/login",
        json={"username": "role0", "password": "Test-only-password-42"},
        headers={"Origin": "http://192.168.10.20:5173"},
    )
    assert response.status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 200
    assert (
        client.post(
            "/api/v1/auth/logout", headers={"Origin": "http://unapproved.example.com:5173"}
        ).status_code
        == 403
    )
