from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import update

from app.db.models import ChatRun, ToolCall


@pytest.mark.integration
def test_interactive_window_and_token_coverage(client, db_session):
    # Move pre-existing interactive rows outside the window in this rolled-back transaction.
    db_session.execute(
        update(ChatRun)
        .where(ChatRun.origin == "interactive")
        .values(started_at=datetime.now(UTC) - timedelta(days=32))
    )
    path = "/api/v1/metrics/overview"
    empty = client.get(path).json()
    assert empty["runs"] == 0 and empty["mean_ms"] is None and empty["input_tokens"] is None
    assert empty["tools"] == []
    now = datetime.now(UTC) - timedelta(minutes=1)
    for age, origin, duration, tokens, status in (
        (0, "interactive", 100, 4, "success"),
        (0, "interactive", 300, None, "error"),
        (2, "interactive", 400, 1, "cancelled"),
        (0, "evaluation", 900, 9, "success"),
    ):
        run_id = uuid4()
        db_session.add(
            ChatRun(
                run_id=run_id,
                origin=origin,
                model="fixture",
                started_at=now - timedelta(days=age),
                duration_ms=duration,
                status=status,
                input_tokens=tokens,
                output_tokens=None,
            )
        )
        db_session.flush()
        db_session.add(
            ToolCall(
                run_id=run_id,
                sequence=1,
                name="check_availability",
                status="success",
                duration_ms=12,
                evidence_ids=[],
            )
        )
        if origin == "interactive" and age == 0 and status == "success":
            db_session.add(
                ToolCall(
                    run_id=run_id,
                    sequence=2,
                    name="search_technical_docs",
                    status="success",
                    duration_ms=15,
                    evidence_ids=["a100:tensor-cores-and-mig"],
                )
            )
    db_session.flush()
    data = client.get(path).json()
    assert (data["runs"], data["errors"], data["cancelled"]) == (2, 1, 0)
    assert (data["mean_ms"], data["p95_ms"]) == (200, 290)
    assert (data["input_tokens"], data["input_reporting_runs"]) == (4, 1)
    assert (data["output_tokens"], data["output_reporting_runs"]) == (None, 0)
    assert data["tools"] == [
        {"name": "check_availability", "calls": 2},
        {"name": "search_technical_docs", "calls": 1},
    ]
    assert client.get(path, params={"hours": 168}).json()["cancelled"] == 1
    assert client.get(path, params={"hours": 721}).status_code == 422
