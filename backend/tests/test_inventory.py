import pytest
from sqlalchemy import select, text, update
from sqlalchemy.exc import DBAPIError, IntegrityError
from starlette.requests import Request

from app.db.models import GPUDevice, GPUModel
from app.db.seed import seed_inventory
from app.db.session import get_session
from app.repositories.inventory import InventoryRepository
from app.schemas.inventory import AvailabilityQuery
from app.services.inventory import InventoryService

pytestmark = pytest.mark.integration


def test_fixture_summary_and_per_model_memory(client):
    response = client.get("/api/v1/gpus/summary")
    assert response.status_code == 200
    data = response.json()
    assert {key: data[key] for key in ("total", "available", "in_use", "maintenance")} == {
        "total": 19,
        "available": 10,
        "in_use": 8,
        "maintenance": 1,
    }
    assert data["simulated"] is True
    assert data["queried_at"].endswith(("Z", "+00:00"))
    expected = {
        "NVIDIA A100": (4, 80),
        "NVIDIA L40S": (6, 48),
        "NVIDIA RTX 4090": (3, 24),
        "NVIDIA H100": (2, 80),
        "NVIDIA A40": (4, 48),
    }
    assert {m["model"]: (m["total"], m["memory_gb"]) for m in data["models"]} == expected
    assert len(client.get("/api/v1/gpus/models").json()["models"]) == 5


@pytest.mark.parametrize("alias", ["A100", "nvidia a100", "  NVIDIA   A100  "])
def test_model_aliases(client, alias):
    response = client.get("/api/v1/gpus/devices", params={"model": alias})
    assert response.status_code == 200
    assert response.json()["count"] == 4
    assert [d["identifier"] for d in response.json()["devices"]] == [
        "A100-01",
        "A100-02",
        "A100-03",
        "A100-04",
    ]


@pytest.mark.parametrize("alias", ["rtx4090", "NVIDIA RTX4090", "RTX 4090"])
def test_rtx_inventory_and_corpus_aliases(client, alias):
    result = client.get("/api/v1/gpus/availability", params={"model": alias, "quantity": 2})
    assert result.status_code == 200
    data = result.json()
    assert (data["model"], data["available"], data["total"]) == ("NVIDIA RTX 4090", 2, 3)


@pytest.mark.parametrize("memory,count", [(0, 19), (24, 19), (48, 16), (80, 6), (81, 0)])
def test_inclusive_memory_filter(client, memory, count):
    response = client.get("/api/v1/gpus/devices", params={"min_memory_gb": memory})
    assert response.status_code == 200
    assert response.json()["count"] == count


def test_filters_intersect_and_maintenance_is_excluded(client):
    response = client.get(
        "/api/v1/gpus/devices", params={"model": "H100", "min_memory_gb": 80, "status": "AVAILABLE"}
    )
    assert [d["identifier"] for d in response.json()["devices"]] == ["H100-01"]
    assert (
        client.get(
            "/api/v1/gpus/devices", params={"model": "RTX 4090", "min_memory_gb": 48}
        ).json()["count"]
        == 0
    )
    assert client.get("/api/v1/gpus/devices", params={"status": "MAINTENANCE"}).json()["count"] == 1


@pytest.mark.parametrize("alias", ["B100", "%", "A100' OR 1=1 --", "   "])
def test_unknown_model_never_becomes_wildcard(client, alias):
    response = client.get("/api/v1/gpus/devices", params={"model": alias})
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "unknown_model"


@pytest.mark.parametrize(
    "params", [{"min_memory_gb": -1}, {"status": "BROKEN"}, {"model": ""}, {"min_memory_gb": 1.5}]
)
def test_invalid_filters(client, params):
    assert client.get("/api/v1/gpus/devices", params=params).status_code == 422


@pytest.mark.parametrize("quantity,expected", [(2, True), (3, False)])
def test_availability(client, quantity, expected):
    response = client.get(
        "/api/v1/gpus/availability", params={"model": "A100", "quantity": quantity}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 4
    assert data["available"] == 2
    assert data["can_allocate"] is expected
    assert data["eligible_identifiers"] == ["A100-01", "A100-02"]
    assert data["model"] == "NVIDIA A100"


def test_availability_memory_is_per_device(client):
    data = client.get(
        "/api/v1/gpus/availability", params={"min_memory_gb": 160, "quantity": 1}
    ).json()
    assert data["total"] == 0
    assert data["can_allocate"] is False


@pytest.mark.parametrize("quantity", [0, -1, "true", 1.5])
def test_invalid_availability_quantity(client, quantity):
    assert client.get("/api/v1/gpus/availability", params={"quantity": quantity}).status_code == 422


def test_zero_free_differs_from_unknown_and_seed_preserves_changes(client, db_session):
    a100 = db_session.scalar(select(GPUModel.id).where(GPUModel.model == "NVIDIA A100"))
    db_session.execute(update(GPUDevice).where(GPUDevice.model_id == a100).values(status="IN_USE"))
    seed_inventory(db_session)
    seed_inventory(db_session)
    data = client.get("/api/v1/gpus/availability", params={"model": "A100", "quantity": 1}).json()
    assert data["available"] == 0
    assert data["total"] == 4
    assert data["can_allocate"] is False
    assert client.get("/api/v1/gpus/devices").json()["count"] == 19
    assert (
        client.get("/api/v1/gpus/availability", params={"model": "B100", "quantity": 1}).status_code
        == 404
    )


def test_availability_can_be_used_without_http(db_session):
    service = InventoryService(InventoryRepository(db_session))
    assert service.check_availability(AvailabilityQuery(quantity=10)).can_allocate is True


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE gpu_devices SET status='INVALID' WHERE identifier='A100-01'",
        "UPDATE gpu_models SET memory_gb=0 WHERE model='NVIDIA A100'",
        "INSERT INTO gpu_devices(model_id,identifier,status) VALUES (-1,'INVALID-01','AVAILABLE')",
    ],
)
def test_database_enforces_domain_constraints(db_session, statement):
    with pytest.raises(IntegrityError), db_session.begin_nested():
        db_session.execute(text(statement))


def test_postgres_read_only_transaction_rejects_writes(database_engine):
    from types import SimpleNamespace

    app = SimpleNamespace(state=SimpleNamespace(engine=database_engine))
    sessions = get_session(Request({"type": "http", "app": app}))
    session = next(sessions)
    try:
        with pytest.raises(DBAPIError):
            session.execute(text("DELETE FROM gpu_devices WHERE false"))
    finally:
        sessions.close()


def test_vector_extension_and_readiness(database_engine):
    with database_engine.connect() as connection:
        assert connection.scalar(text("SELECT '[1,2,3]'::vector <=> '[1,2,3]'::vector")) == 0
    from fastapi.testclient import TestClient

    from app.core.config import Settings
    from app.main import create_app
    from app.services.telemetry import NullTelemetry

    url = database_engine.url.render_as_string(hide_password=False)
    with TestClient(
        create_app(
            telemetry_sink=NullTelemetry(), settings=Settings(database_url=url, _env_file=None)
        )
    ) as client:
        assert client.get("/ready").status_code == 200
