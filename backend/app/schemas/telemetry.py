"""Metadata only: never persist conversation text or raw provider responses."""

from datetime import UTC, datetime
from typing import Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class CallRecord(BaseModel):
    sequence: int
    name: str
    duration_ms: float = 0
    status: Literal["success", "error", "cancelled"] = "success"
    arguments: dict | None = None
    evidence_ids: list[str] = Field(default_factory=list)
    prompt_eval_count: int | None = None
    eval_count: int | None = None
    load_duration_ms: float | None = None
    prompt_eval_duration_ms: float | None = None
    eval_duration_ms: float | None = None


class PublicRunRecord(BaseModel):
    run_id: UUID = Field(default_factory=uuid4)
    origin: Literal["interactive", "evaluation"] = "interactive"
    model: str
    started_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    # Orchestration time: excludes persistence and HTTP transport.
    duration_ms: float = 0
    status: Literal["success", "error", "cancelled"] = "success"
    outcome: str | None = None
    error_code: str | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    tool_calls: list[CallRecord] = Field(default_factory=list)
    llm_calls: list[CallRecord] = Field(default_factory=list)


class RunRecord(PublicRunRecord):
    session_id: UUID | None = None
