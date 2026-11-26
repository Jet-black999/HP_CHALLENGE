import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.agent.validation import expected_proposal
from app.core.config import Settings
from app.db.models import GPUDevice, GPUModel
from app.db.seed import seed_inventory
from app.main import create_app
from app.schemas.chat import ChatIntent
from app.services.telemetry import NullTelemetry

pytestmark = pytest.mark.integration


class IntentModel:
    def __init__(self, intent):
        self.intent = intent

    async def interpret(self, message, context):
        return self.intent.model_copy(deep=True)

    async def select(self, intent, correction=False):
        return expected_proposal(intent)

    async def close(self):
        pass


@pytest.fixture()
def chat_database(database_engine):
    with Session(database_engine) as session, session.begin():
        seed_inventory(session)
    return database_engine


@pytest.mark.parametrize(
    "message,intent,field,expected",
    [
        ("Quais GPUs existem?", ChatIntent(operation="list_models"), "models", 5),
        ("Resumo do inventário", ChatIntent(operation="summary"), "total", 19),
        (
            "Quais GPUs têm pelo menos 48 GB?",
            ChatIntent(operation="search", min_memory_gb=48),
            "count",
            16,
        ),
        (
            "Quais H100 estão disponíveis?",
            ChatIntent(operation="search", model="H100", status="AVAILABLE"),
            "count",
            1,
        ),
        (
            "Existem duas B100 disponíveis?",
            ChatIntent(operation="availability", model="B100", quantity=2),
            "model",
            "B100",
        ),
    ],
)
def test_chat_tools_query_real_postgresql(chat_database, message, intent, field, expected):
    url = chat_database.url.render_as_string(hide_password=False)
    with TestClient(
        create_app(
            telemetry_sink=NullTelemetry(),
            settings=Settings(database_url=url, _env_file=None),
            model_adapter=IntentModel(intent),
        )
    ) as client:
        response = client.post("/api/v1/chat", json={"message": message})
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == ("no_data" if intent.model == "B100" else "answered")
        actual = data["evidence"][0]["data"][field]
        assert (len(actual) if field == "models" else actual) == expected
        assert data["evidence"][0]["data"]["queried_at"]


def test_chat_requeries_committed_changes_and_switches_model(chat_database):
    url = chat_database.url.render_as_string(hide_password=False)
    model = IntentModel(ChatIntent(operation="availability", model="A100", quantity=2))
    with Session(chat_database) as session:
        a100 = session.scalar(select(GPUModel.id).where(GPUModel.model == "NVIDIA A100"))
        original = list(
            session.execute(
                select(GPUDevice.id, GPUDevice.status, GPUDevice.updated_at).where(
                    GPUDevice.model_id == a100
                )
            )
        )
    try:
        with TestClient(
            create_app(
                telemetry_sink=NullTelemetry(),
                settings=Settings(database_url=url, _env_file=None),
                model_adapter=model,
            )
        ) as client:
            first = client.post(
                "/api/v1/chat", json={"message": "Existem duas A100 disponíveis?"}
            ).json()
            assert first["evidence"][0]["data"]["available"] == 2
            with Session(chat_database) as session, session.begin():
                session.execute(
                    update(GPUDevice).where(GPUDevice.model_id == a100).values(status="IN_USE")
                )
            model.intent.quantity = 3
            second = client.post(
                "/api/v1/chat", json={"message": "E três?", "session_id": first["session_id"]}
            ).json()
            assert second["evidence"][0]["data"]["available"] == 0
            assert second["evidence"][0]["data"]["total"] == 4
            assert second["answer"].startswith("Não.")
            model.intent = ChatIntent(operation="search", model="H100", status="AVAILABLE")
            third = client.post(
                "/api/v1/chat",
                json={
                    "message": "Quais H100 estão disponíveis?",
                    "session_id": first["session_id"],
                },
            ).json()
            assert third["evidence"][0]["data"]["devices"][0]["identifier"] == "H100-01"
    finally:
        with Session(chat_database) as session, session.begin():
            for identifier, status, updated_at in original:
                session.execute(
                    update(GPUDevice)
                    .where(GPUDevice.id == identifier)
                    .values(status=status, updated_at=updated_at)
                )


def test_future_query_uses_recorded_timestamps(chat_database):
    url = chat_database.url.render_as_string(hide_password=False)
    model = IntentModel(ChatIntent(operation="search", model="A100", reason="future"))
    with TestClient(
        create_app(
            telemetry_sink=NullTelemetry(),
            settings=Settings(database_url=url, _env_file=None),
            model_adapter=model,
        )
    ) as client:
        data = client.post(
            "/api/v1/chat", json={"message": "Quando as A100 estarão disponíveis?"}
        ).json()
        assert data["status"] == "no_data"
        assert "previsão" in data["answer"]
        assert data["evidence"][0]["data"]["count"] == 4
        assert "status" not in data["evidence"][0]["arguments"]
