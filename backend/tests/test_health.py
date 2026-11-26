from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.core.config import Settings
from app.main import create_app
from app.services.telemetry import NullTelemetry


class UnavailableEngine:
    def connect(self):
        raise OperationalError("hidden-query", {}, Exception("secret-password"))


def test_health_does_not_require_database_and_readiness_hides_internals():
    app = create_app(telemetry_sink=NullTelemetry(), settings=Settings(_env_file=None))
    with TestClient(app) as client:
        assert client.get("/health").json() == {"status": "ok"}
        original = app.state.engine
        app.state.engine = UnavailableEngine()
        response = client.get("/ready")
        app.state.engine = original
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "database_unavailable"
    assert response.headers["X-Request-ID"] == response.json()["error"]["request_id"]
    assert "secret-password" not in response.text
    assert "hidden-query" not in response.text


def test_unknown_route_has_error_contract():
    with TestClient(
        create_app(telemetry_sink=NullTelemetry(), settings=Settings(_env_file=None))
    ) as client:
        response = client.get("/nonexistent")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "http_error"


def test_unexpected_error_is_sanitized():
    app = create_app(telemetry_sink=NullTelemetry(), settings=Settings(_env_file=None))

    @app.get("/broken")
    def broken():
        raise RuntimeError("private details")

    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.get("/broken")
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_error"
    assert "private details" not in response.text
