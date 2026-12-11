from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_liveness_and_request_id():
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json()["phase"] == "foundation"
    assert response.headers["x-request-id"]


def test_allowed_origin_preflight():
    response = client.options(
        "/api/v1/health",
        headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"},
    )
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_unknown_routes_return_not_found():
    assert client.get("/api/v1/not-implemented").status_code == 404
