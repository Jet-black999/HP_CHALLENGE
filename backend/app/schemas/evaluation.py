from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

Experiment = Literal["EXP-01", "EXP-02", "EXP-03", "EXP-04"]


class Score(BaseModel):
    passed: int = Field(ge=0)
    total: int = Field(gt=0)


class ExperimentSummary(BaseModel):
    mode: Experiment
    cases: int
    rubric: Score
    task: Score
    tools: Score | None
    arguments: Score | None
    abstention: Score | None
    errors: int
    timed_turns: int
    mean_ms: float | None
    p50_ms: float | None
    p95_ms: float | None


class EvaluationSummary(BaseModel):
    status: Literal["measured"] = "measured"
    dataset_version: str
    dataset_sha256: str
    suite: str
    fixture: str
    fixture_sha256: str
    finished_at: datetime
    model: str
    model_digest: str
    ollama_version: str
    runtime: dict[str, str]
    modes: list[ExperimentSummary]


class EvaluationNotRun(BaseModel):
    status: Literal["not_run"] = "not_run"
