import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.api import evaluations
from app.core.config import Settings
from app.evaluation_scoring import Dataset, Turn, score_turn, summarize
from app.main import create_app
from app.schemas.telemetry import CallRecord

ROOT = Path(__file__).resolve().parents[2]


def test_frozen_dataset_is_balanced():
    dataset = Dataset.model_validate_json((ROOT / "evaluation" / "reduced-v1.json").read_bytes())
    counts = {case.category: 0 for case in dataset.cases}
    for case in dataset.cases:
        counts[case.category] += 1
    assert counts == {
        "inventory": 2,
        "availability": 2,
        "filters": 2,
        "conversation": 2,
        "abstention": 2,
    }
    assert len({case.id for case in dataset.cases}) == len(dataset.cases)


def test_correct_evidence_alone_is_insufficient_and_aliases_are_equivalent():
    gold = Turn(
        question="Are two RTX 4090s available?",
        status="answered",
        required_text=["^Yes", r"\b2\b"],
        tool="check_availability",
        arguments={"model": "RTX4090", "quantity": 2},
        facts={"available": 2},
    )
    evidence = [{"tool_name": "check_availability", "data": {"available": 2}}]
    calls = [
        CallRecord(
            sequence=1,
            name="check_availability",
            arguments={"model": "NVIDIA RTX 4090", "quantity": 2},
        )
    ]
    wrong_text = score_turn(
        gold,
        answer="No",
        response_status="answered",
        evidence=evidence,
        calls=calls,
        tool_mode=True,
    )
    assert wrong_text == {
        "rubric": False,
        "task": False,
        "tool": True,
        "arguments": True,
        "abstention": None,
    }
    assert score_turn(
        gold,
        answer="Yes, 2 are available.",
        response_status="answered",
        evidence=evidence,
        calls=calls,
        tool_mode=True,
    )["task"]
    missing = score_turn(
        gold,
        answer="Yes, 2 are available.",
        response_status="answered",
        evidence=[],
        calls=[],
        tool_mode=True,
    )
    assert missing["rubric"] and not missing["task"] and missing["arguments"] is False


def test_case_and_turn_denominators_include_failed_required_calls():
    turns = [
        {
            "rubric": True,
            "task": True,
            "tool": True,
            "arguments": True,
            "abstention": None,
            "error": None,
            "elapsed_ms": 100,
        },
        {
            "rubric": False,
            "task": False,
            "tool": False,
            "arguments": False,
            "abstention": None,
            "error": "timeout",
            "elapsed_ms": 1000,
        },
    ]
    summary = summarize("EXP-03", [turns])
    assert summary.task.model_dump() == {"passed": 0, "total": 1}
    assert summary.tools.model_dump() == {"passed": 0, "total": 1}
    assert summary.arguments.model_dump() == {"passed": 1, "total": 2}
    assert (summary.errors, summary.timed_turns, summary.p95_ms) == (1, 1, 100)


def test_evaluation_without_an_artifact_and_corrupt_artifact(monkeypatch, tmp_path):
    report = tmp_path / "summary.json"
    monkeypatch.setattr(evaluations, "SUMMARY_PATH", report)
    with TestClient(create_app(Settings(_env_file=None))) as client:
        assert client.get("/api/v1/evaluations/latest").json() == {"status": "not_run"}
        report.write_text(json.dumps({"status": "measured"}))
        assert client.get("/api/v1/evaluations/latest").status_code == 503
