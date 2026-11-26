"""Per-interaction tracing with bounded, best-effort storage."""

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from time import perf_counter
from typing import Protocol
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import ChatRun, LLMCall, ToolCall
from app.schemas.telemetry import CallRecord, RunRecord

logger = logging.getLogger(__name__)
_active_call: ContextVar[CallRecord | None] = ContextVar("llm_call", default=None)


class TelemetrySink(Protocol):
    def write(self, run: RunRecord) -> None: ...
    def get(self, run_id: UUID) -> RunRecord | None: ...


class NullTelemetry:
    """Explicit sink for isolated tests; production always uses SQLTelemetry."""

    def write(self, run: RunRecord) -> None:
        pass

    def get(self, run_id: UUID) -> RunRecord | None:
        return None


class SQLTelemetry:
    def __init__(self, engine):
        self.engine = engine

    def write(self, run: RunRecord) -> None:
        # Separate transaction: never reuse an inventory read-only session.
        with Session(self.engine) as session, session.begin():
            session.add(ChatRun(**run.model_dump(exclude={"tool_calls", "llm_calls"})))
            session.flush()
            for cls, calls in ((ToolCall, run.tool_calls), (LLMCall, run.llm_calls)):
                for call in calls:
                    session.add(cls(run_id=run.run_id, **call.model_dump()))

    def get(self, run_id: UUID) -> RunRecord | None:
        with Session(self.engine) as session:
            row = session.get(ChatRun, run_id)
            if row is None:
                return None
            fields = {col.name: getattr(row, col.name) for col in ChatRun.__table__.columns}
            for key, cls in (("tool_calls", ToolCall), ("llm_calls", LLMCall)):
                fields[key] = [
                    {
                        col.name: getattr(call, col.name)
                        for col in cls.__table__.columns
                        if col.name not in ("id", "run_id")
                    }
                    for call in session.scalars(
                        select(cls).where(cls.run_id == run_id).order_by(cls.sequence)
                    )
                ]
            return RunRecord.model_validate(fields)


def persist_safely(sink: TelemetrySink, run: RunRecord) -> None:
    try:
        sink.write(run)
    except Exception:
        # Never log SQL parameters, provider output, exception text or prompts.
        logger.warning("Telemetry persistence failed run_id=%s", run.run_id)


@contextmanager
def span(
    calls: list[CallRecord], name: str, *, arguments: dict | None = None
) -> Iterator[CallRecord]:
    call = CallRecord(sequence=len(calls) + 1, name=name, arguments=arguments)
    calls.append(call)
    token = _active_call.set(call)
    start = perf_counter()
    try:
        yield call
    except BaseException as exc:
        call.status = "cancelled" if not isinstance(exc, Exception) else "error"
        raise
    finally:
        call.duration_ms = (perf_counter() - start) * 1000
        _active_call.reset(token)


def record_usage(raw) -> None:
    call = _active_call.get()
    if call is None or not isinstance(raw, dict):
        return
    for key in ("prompt_eval_count", "eval_count"):
        value = raw.get(key)
        if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
            setattr(call, key, value)
    for key in ("load_duration", "prompt_eval_duration", "eval_duration"):
        value = raw.get(key)
        if isinstance(value, (int, float)) and not isinstance(value, bool) and value >= 0:
            setattr(call, key + "_ms", value / 1_000_000)


def finish(run: RunRecord, start: float) -> None:
    run.duration_ms = (perf_counter() - start) * 1000
    for target, source in (("input_tokens", "prompt_eval_count"), ("output_tokens", "eval_count")):
        values = [getattr(call, source) for call in run.llm_calls]
        setattr(run, target, sum(values) if all(v is not None for v in values) else None)
