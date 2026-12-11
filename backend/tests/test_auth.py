import os
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, delete
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.session import get_session
from app.main import app
from app.modules.auth.models import LoginSession, User
from app.modules.auth.permissions import PERMISSIONS, Role
from app.modules.auth.security import hash_password, token_hash


@pytest.fixture
def auth_client():
    url = os.getenv("TEST_DATABASE_URL", "sqlite://")
    engine = create_engine(
        url,
        **(
            {"connect_args": {"check_same_thread": False}, "poolclass": StaticPool}
            if url == "sqlite://"
            else {}
        ),
    )
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.execute(delete(LoginSession))
        db.execute(delete(User))
        for i, role in enumerate(Role):
            db.add(
                User(
                    id=str(i),
                    username=f"role{i}",
                    role=role,
                    password_hash=hash_password("Test-only-password-42"),
                )
            )
        db.commit()

    def override():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_session] = override
    with TestClient(app) as client:
        client.headers.update({"Origin": "http://localhost:5173", "X-Requested-With": "Apcotex"})
        yield client, engine
    app.dependency_overrides.clear()
    engine.dispose()


@pytest.mark.parametrize("index,role", list(enumerate(Role)))
def test_each_role_matrix_login_logout(auth_client, index, role):
    client, _ = auth_client
    assert client.get("/api/v1/auth/me").status_code == 401
    assert client.get("/api/v1/users").status_code == 401
    assert (
        client.post(
            "/api/v1/auth/login", json={"username": f"role{index}", "password": "wrong"}
        ).status_code
        == 401
    )
    response = client.post(
        "/api/v1/auth/login", json={"username": f"role{index}", "password": "Test-only-password-42"}
    )
    assert response.status_code == 200
    assert "httponly" in response.headers["set-cookie"].lower()
    assert "samesite=strict" in response.headers["set-cookie"].lower()
    assert client.get("/api/v1/auth/me").json()["role"] == role
    for permission in {
        "overview",
        "complaints",
        "communications",
        "investigations",
        "approvals",
        "reports",
        "analytics",
        "chat",
        "settings",
        "approve",
        "send_email",
    }:
        assert client.get(f"/api/v1/access/{permission}").status_code == (
            200 if permission in PERMISSIONS[role] else 403
        )
    assert client.get("/api/v1/users").status_code == (200 if role == Role.ADMIN else 403)
    if role != Role.ADMIN:
        assert (
            client.post(
                "/api/v1/users",
                json={
                    "username": "forbidden",
                    "password": "Forbidden-test-password",
                    "role": "Admin",
                },
            ).status_code
            == 403
        )
    token = client.cookies.get("apcotex_session")
    assert client.post("/api/v1/auth/logout").status_code == 200
    client.cookies.set("apcotex_session", token, path="/api")
    assert client.get("/api/v1/auth/me").status_code == 401


def test_csrf_expiry_lockout_and_user_management(auth_client):
    client, engine = auth_client
    credentials = {"username": "role0", "password": "Test-only-password-42"}
    assert (
        client.post(
            "/api/v1/auth/login", json=credentials, headers={"Origin": "https://evil.invalid"}
        ).status_code
        == 403
    )
    client.post("/api/v1/auth/login", json=credentials)
    created = client.post(
        "/api/v1/users",
        json={
            "username": "new-user",
            "password": "Another-test-password",
            "role": "Quality Officer",
        },
    )
    assert created.status_code == 201
    assert (
        client.post(
            "/api/v1/users",
            json={"username": "new-user", "password": "Another-test-password", "role": "Admin"},
        ).status_code
        == 409
    )
    assert (
        client.patch(
            "/api/v1/users/0", json={"role": "Quality Officer", "active": False}
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/v1/users/{created.json()['id']}",
            json={"role": "Quality Manager", "active": False},
        ).status_code
        == 200
    )
    with Session(engine) as db:
        session = db.get(LoginSession, token_hash(client.cookies.get("apcotex_session")))
        session.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
        db.commit()
    assert client.get("/api/v1/auth/me").status_code == 401
    for _ in range(5):
        assert (
            client.post(
                "/api/v1/auth/login", json={"username": "role1", "password": "wrong"}
            ).status_code
            == 401
        )
    assert (
        client.post(
            "/api/v1/auth/login", json={"username": "role1", "password": "Test-only-password-42"}
        ).status_code
        == 401
    )
