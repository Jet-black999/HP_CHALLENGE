"""Score the frozen automated rubric and actual tool evidence."""

import re
from statistics import mean, quantiles
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.agent.validation import model_key
from app.schemas.evaluation import Experiment, ExperimentSummary, Score


class Turn(BaseModel):
    question: str
    status: Literal["answered", "needs_clarification", "no_data", "unsupported"]
    required_text: list[str] = Field(min_length=1)
    tool: str | None = None
    arguments: dict[str, Any] = Field(default_factory=dict)
    facts: dict[str, Any] = Field(default_factory=dict)
    model_memories: dict[str, int] = Field(default_factory=dict)


class Case(BaseModel):
    id: str
    category: str
    turns: list[Turn] = Field(min_length=1)


class Dataset(BaseModel):
    version: str
    fixture: str
    cases: list[Case] = Field(min_length=1)


def normalized(values: dict) -> dict:
    result = {key: value for key, value in values.items() if value is not None}
    if isinstance(result.get("model"), str):
        result["model"] = model_key(result["model"])
    return result


def score_turn(gold: Turn, *, answer: str, response_status, evidence, calls, tool_mode) -> dict:
    rubric = all(re.search(pattern, answer, flags=re.IGNORECASE) for pattern in gold.required_text)
    behavior = rubric and (not tool_mode or response_status == gold.status)
    selection = arguments = None
    if tool_mode and gold.tool:
        selection = [call.name for call in calls] == [gold.tool]
        arguments = selection and normalized(calls[0].arguments or {}) == normalized(gold.arguments)
        matched = next(
            (
                item
                for item in evidence
                if (item.get("attempted_tool") or item["tool_name"]) == gold.tool
            ),
            None,
        )
        data = matched["data"] if matched else {}
        facts = normalized({key: data.get(key) for key in gold.facts}) == normalized(gold.facts)
        memories = {row["model"]: row["memory_gb"] for row in data.get("models", [])}
        grounded = matched is not None and (
            not gold.model_memories or memories == gold.model_memories
        )
        behavior = behavior and arguments and facts and grounded
    return {
        "rubric": rubric,
        "task": behavior,
        "tool": selection,
        "arguments": arguments,
        "abstention": behavior if gold.status in {"needs_clarification", "no_data"} else None,
    }


def summarize(mode: Experiment, cases: list[list[dict]]) -> ExperimentSummary:
    def score(values: list[bool]) -> Score | None:
        return Score(passed=sum(values), total=len(values)) if values else None

    turns = [turn for case in cases for turn in case]
    latencies = [turn["elapsed_ms"] for turn in turns if not turn["error"]]

    def case_scores(name: str) -> list[bool]:
        scores = [[turn[name] for turn in case if turn[name] is not None] for case in cases]
        return [all(values) for values in scores if values]

    if len(latencies) > 1:
        percentiles = quantiles(latencies, n=100, method="inclusive")
        p50, p95 = percentiles[49], percentiles[94]
    else:
        p50 = p95 = next(iter(latencies), None)

    return ExperimentSummary(
        mode=mode,
        cases=len(cases),
        rubric=Score(passed=sum(case_scores("rubric")), total=len(cases)),
        task=Score(passed=sum(case_scores("task")), total=len(cases)),
        tools=score(case_scores("tool")),
        arguments=score([turn["arguments"] for turn in turns if turn["arguments"] is not None]),
        abstention=score(case_scores("abstention")),
        errors=sum(bool(turn["error"]) for turn in turns),
        timed_turns=len(latencies),
        mean_ms=mean(latencies) if latencies else None,
        p50_ms=p50,
        p95_ms=p95,
    )
