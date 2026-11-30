import asyncio
import json
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session
from test_chat import ControlledExecutor, ControlledModel

from app.agent.validation import expected_proposal
from app.core.config import Settings
from app.core.errors import ChatError
from app.db.models import ChatRun, LLMCall, ToolCall
from app.main import create_app
from app.schemas.chat import ChatRequest, ToolProposal
from app.schemas.telemetry import RunRecord
from app.services.chat import ChatService
from app.services.telemetry import SQLTelemetry, record_usage


class MemorySink:
    def __init__(self):
        self.runs = []

    def write(self, run):
        self.runs.append(run)

    def get(self, run_id):
        return next((r for r in self.runs if r.run_id == run_id), None)


class MeteredModel(ControlledModel):
    async def interpret(self, message, context):
        record_usage({"prompt_eval_count": 10, "eval_count": 5, "eval_duration": 2_000_000})
        return await super().interpret(message, context)

    async def select(self, intent, correction=False):
        record_usage({"prompt_eval_count": 20, "eval_count": 3})
        return await super().select(intent, correction)


def run_with(sink, model=None, executor=None, **settings):
    return ChatService(
        Settings(_env_file=None, **settings),
        model or MeteredModel(),
        executor or ControlledExecutor(),
        sink,
    )


def test_metadata_totals_and_actual_tools_only():
    async def scenario():
        sink = MemorySink()
        model = MeteredModel(
            proposals=[
                ToolProposal(tool_name="shell", arguments={}),
                ToolProposal(
                    tool_name="check_availability", arguments={"model": "A100", "quantity": 2}
                ),
            ]
        )
        response = await run_with(sink, model).run(ChatRequest(message="Existem duas A100?"))
        run = sink.runs[0]
        assert run.run_id == response.run_id
        assert [c.name for c in run.llm_calls] == ["interpretation", "selection", "correction"]
        assert run.llm_calls[1].status == "error"
        assert run.input_tokens == 50 and run.output_tokens == 11
        assert run.llm_calls[0].eval_duration_ms == 2
        assert len(run.tool_calls) == 1
        assert run.tool_calls[0].evidence_ids == ["A100-01", "A100-02"]
        assert run.status == "success" and run.outcome == "answered"
        assert run.duration_ms > 0
        serialized = run.model_dump_json()
        assert response.answer not in serialized
        assert "Existem duas A100?" not in serialized
        assert "prompt" not in serialized.replace("prompt_eval", "usage")

    asyncio.run(scenario())


def test_no_model_is_zero_and_missing_usage_is_null():
    async def scenario():
        sink = MemorySink()
        chat = run_with(sink, ControlledModel())
        await chat.run(ChatRequest(message="Reserve duas A100"))
        assert sink.runs[-1].input_tokens == 0
        assert sink.runs[-1].llm_calls == sink.runs[-1].tool_calls == []
        await chat.run(ChatRequest(message="Existem duas A100?"), origin="evaluation")
        assert sink.runs[-1].origin == "evaluation"
        assert sink.runs[-1].input_tokens is None and sink.runs[-1].output_tokens is None

    asyncio.run(scenario())


@pytest.mark.parametrize("code,status", [("model_unavailable", 503), ("chat_timeout", 504)])
def test_provider_errors_keep_trace(code, status):
    async def scenario():
        sink = MemorySink()
        with pytest.raises(ChatError) as caught:
            await run_with(
                sink, ControlledModel(failure=ChatError(code, "Unavailable", status))
            ).run(ChatRequest(message="Existem duas A100?"))
        run = sink.runs[0]
        assert run.error_code == code and run.status == "error"
        assert run.run_id == caught.value.run_id
        assert len(run.llm_calls) == 1 and run.llm_calls[0].status == "error"
        assert run.input_tokens is None and not run.tool_calls

    asyncio.run(scenario())


def test_unknown_session_and_capacity_are_traced():
    async def scenario():
        sink = MemorySink()
        chat = run_with(sink, chat_max_sessions=1)
        for payload in (ChatRequest(message="A100?", session_id=uuid4()),):
            with pytest.raises(ChatError):
                await chat.run(payload)
        assert sink.runs[-1].error_code == "session_unknown"
        chat.sessions.get(None)
        with pytest.raises(ChatError):
            await chat.run(ChatRequest(message="A100?"))
        assert sink.runs[-1].error_code == "session_capacity"
        assert sink.runs[-1].input_tokens == 0

    asyncio.run(scenario())


def test_cancelled_request_is_recorded():
    class BlockingModel(ControlledModel):
        async def interpret(self, message, context):
            started.set()
            await asyncio.sleep(10)

    async def scenario():
        nonlocal started
        started = asyncio.Event()
        sink = MemorySink()
        chat = run_with(sink, BlockingModel())
        task = asyncio.create_task(chat.run(ChatRequest(message="A100?")))
        await started.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert sink.runs[0].status == "cancelled"
        assert sink.runs[0].llm_calls[0].status == "cancelled"
        assert not chat.busy

    started = None
    asyncio.run(scenario())


def test_persistence_failure_does_not_mask_answer_or_error(caplog):
    class FailingSink:
        def write(self, run):
            raise RuntimeError("private connection/password")

    async def scenario():
        response = await run_with(FailingSink()).run(ChatRequest(message="Existem duas A100?"))
        assert response.status == "answered"
        with pytest.raises(ChatError) as caught:
            await run_with(
                FailingSink(),
                ControlledModel(failure=ChatError("model_unavailable", "Unavailable", 503)),
            ).run(ChatRequest(message="A100?"))
        assert caught.value.code == "model_unavailable"

    asyncio.run(scenario())
    assert "Telemetry persistence failed run_id=" in caplog.text
    assert "password" not in caplog.text


def test_trace_http_lookup_and_public_origin_rejection():
    sink = MemorySink()
    with TestClient(
        create_app(
            Settings(_env_file=None),
            model_adapter=MeteredModel(),
            tool_executor=ControlledExecutor(),
            telemetry_sink=sink,
        )
    ) as client:
        response = client.post("/api/v1/chat", json={"message": "Existem duas A100?"})
        trace = client.get(f"/api/v1/telemetry/runs/{response.json()['run_id']}")
        assert trace.status_code == 200
        assert "session_id" not in trace.json()
        assert trace.json()["origin"] == "interactive"
        assert client.get(f"/api/v1/telemetry/runs/{uuid4()}").status_code == 404
        assert client.get("/api/v1/telemetry/runs/invalid").status_code == 422
        assert (
            client.post(
                "/api/v1/chat", json={"message": "A100?", "origin": "evaluation"}
            ).status_code
            == 422
        )


@pytest.mark.integration
def test_durable_trace_isolated_from_inventory_and_survives_new_sink(database_engine):
    sink = SQLTelemetry(database_engine)
    record = RunRecord(model="controlled-test", origin="evaluation")
    # Produce all child fields through the same tracing path, but only on TEST_DATABASE_URL.
    asyncio.run(run_with(sink).run(ChatRequest(message="Existem duas A100?"), origin="evaluation"))
    with Session(database_engine) as session:
        row = session.scalar(
            select(ChatRun)
            .where(ChatRun.model == Settings(_env_file=None).llm_model)
            .order_by(ChatRun.started_at.desc())
        )
        run_id = row.run_id
    try:
        restored = SQLTelemetry(database_engine).get(run_id)
        assert restored.input_tokens == 30 and restored.output_tokens == 8
        assert len(restored.tool_calls) == 1 and len(restored.llm_calls) == 2
        with database_engine.connect() as connection:
            # Migration added telemetry; inventory remains queryable.
            assert connection.scalar(text("SELECT count(*) FROM gpu_devices")) in (0, 19)
        assert "Existem" not in json.dumps(restored.model_dump(mode="json"))
    finally:
        with Session(database_engine) as session, session.begin():
            for cls in (ToolCall, LLMCall, ChatRun):
                session.query(cls).filter(cls.run_id == run_id).delete()
    assert sink.get(record.run_id) is None


def test_partial_usage_never_becomes_a_complete_total():
    class PartialModel(MeteredModel):
        async def select(self, intent, correction=False):
            record_usage({"eval_count": 3, "load_duration": 1_000_000})
            return expected_proposal(intent)

    async def scenario():
        sink = MemorySink()
        await run_with(sink, PartialModel()).run(ChatRequest(message="Existem duas A100?"))
        run = sink.runs[0]
        assert run.input_tokens is None and run.output_tokens == 8
        assert run.llm_calls[1].load_duration_ms == 1

    asyncio.run(scenario())


def test_tool_failure_and_clarification_are_distinct():
    async def scenario():
        sink = MemorySink()
        executor = ControlledExecutor()
        executor.failure = OperationalError("private SQL", {}, Exception("private"))
        with pytest.raises(ChatError):
            await run_with(sink, executor=executor).run(ChatRequest(message="Existem duas A100?"))
        assert sink.runs[-1].error_code == "database_unavailable"
        assert sink.runs[-1].tool_calls[0].status == "error"
        await run_with(sink).run(ChatRequest(message="Existem duas ou três A100?"))
        assert sink.runs[-1].outcome == "needs_clarification"
        assert not sink.runs[-1].tool_calls

    asyncio.run(scenario())


def test_trace_lookup_reports_database_failure_without_details():
    class UnavailableSink(MemorySink):
        def get(self, run_id):
            raise OperationalError("private SQL", {}, Exception("password"))

    with TestClient(
        create_app(
            Settings(_env_file=None),
            model_adapter=MeteredModel(),
            tool_executor=ControlledExecutor(),
            telemetry_sink=UnavailableSink(),
        )
    ) as client:
        response = client.get(f"/api/v1/telemetry/runs/{uuid4()}")
        assert response.status_code == 503
        assert "password" not in response.text and "private SQL" not in response.text
