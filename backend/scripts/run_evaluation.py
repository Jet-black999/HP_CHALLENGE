"""Run the reduced GPU inventory benchmark offline against an unchanged fixture."""

import argparse
import asyncio
import csv
import hashlib
import json
import platform
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path
from time import perf_counter

import httpx
from llama_index.core.base.llms.types import ChatMessage
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session

from app.agent.tools import InventoryToolExecutor
from app.agent.workflow import OllamaAdapter
from app.core.config import Settings
from app.core.errors import ChatError
from app.db.models import DeviceStatus
from app.db.seed import FIXTURE, FIXTURE_VERSION
from app.db.session import build_engine
from app.evaluation_scoring import Case, Dataset, score_turn, summarize
from app.repositories.inventory import InventoryRepository
from app.schemas.chat import ChatRequest
from app.schemas.evaluation import EvaluationSummary, Experiment
from app.schemas.inventory import InventoryFilters
from app.schemas.telemetry import RunRecord
from app.services.chat import ChatService
from app.services.knowledge import KnowledgeService, OllamaEmbedder
from app.services.telemetry import finish, record_usage, span

MODES = ("EXP-01", "EXP-02", "EXP-03", "EXP-04")
ROOT = Path(__file__).resolve().parents[2]
SYSTEM = (
    "Answer in the user's language as a concise assistant for a simulated GPU inventory. "
    "Include the requested model, capacity, count, device IDs or availability. "
    "Use the context from this conversation for follow-ups. State when you lack information."
)


class EvaluationTrace:
    def __init__(self):
        self.last: RunRecord | None = None

    def write(self, run: RunRecord) -> None:
        self.last = run

    def get(self, run_id):
        if self.last and self.last.run_id == run_id:
            return self.last
        return None


def snapshot(engine: Engine) -> str:
    expected_devices = {}
    expected_models = {}
    for model, prefix, memory, available, in_use, maintenance in FIXTURE:
        expected_models[model] = memory
        states = (
            [DeviceStatus.AVAILABLE] * available
            + [DeviceStatus.IN_USE] * in_use
            + [DeviceStatus.MAINTENANCE] * maintenance
        )
        for index, state in enumerate(states, 1):
            expected_devices[f"{prefix}-{index:02}"] = (model, memory, state, None)
    with Session(engine) as session:
        session.execute(text("SET TRANSACTION READ ONLY"))
        repo = InventoryRepository(session)
        models = repo.models()
        devices = repo.devices(InventoryFilters())
        if {item.model: item.memory_gb for item in models} != expected_models or {
            item.identifier: (
                item.gpu_model.model,
                item.gpu_model.memory_gb,
                item.status,
                item.available_from,
            )
            for item in devices
        } != expected_devices:
            raise ValueError(f"The benchmark requires the unchanged {FIXTURE_VERSION} seed.")
        payload = {
            "simulated": True,
            "models": [item.model_dump(mode="json") for item in models],
            "devices": [
                {
                    "identifier": item.identifier,
                    "model": item.gpu_model.model,
                    "memory_gb": item.gpu_model.memory_gb,
                    "status": item.status,
                    "available_from": item.available_from,
                }
                for item in devices
            ],
        }
    return json.dumps(payload, sort_keys=True, separators=(",", ":"))


async def ollama_identity(settings: Settings) -> tuple[str, str]:
    tag = settings.llm_model
    if ":" not in tag.rsplit("/", 1)[-1]:
        tag += ":latest"
    async with httpx.AsyncClient(
        base_url=settings.ollama_base_url, timeout=5, trust_env=False
    ) as client:
        models = (await client.get("/api/tags")).raise_for_status().json()["models"]
        digest = next((row["digest"] for row in models if row["name"] == tag), None)
        if not digest:
            raise ValueError("Pull the configured model in Ollama before running the evaluation.")
        return digest, (await client.get("/api/version")).raise_for_status().json()["version"]


async def run_case(
    mode: Experiment,
    case: Case,
    model: OllamaAdapter,
    service: ChatService,
    sink: EvaluationTrace,
    system: str,
) -> list[dict]:
    rows = []
    session_id = None
    history = [ChatMessage(role="system", content=system)]
    for index, gold in enumerate(case.turns, 1):
        started = perf_counter()
        answer, status, error, evidence = "", None, None, []
        trace = RunRecord(model=service.settings.llm_model, origin="evaluation")
        sink.last = None
        try:
            if rows and rows[-1]["error"]:
                error = "prior_turn_failed"
            elif mode in ("EXP-01", "EXP-02"):
                history.append(ChatMessage(role="user", content=gold.question))
                with span(trace.llm_calls, "offline_baseline"):
                    response = await model.llm.achat(history)
                    record_usage(response.raw)
                answer = response.message.content or ""
                if not answer.strip():
                    error = "empty_response"
                else:
                    history.append(ChatMessage(role="assistant", content=answer))
            else:
                result = await service.run(
                    ChatRequest(message=gold.question, session_id=session_id), origin="evaluation"
                )
                session_id = result.session_id
                answer, status = result.answer, result.status
                evidence = [item.model_dump(mode="json") for item in result.evidence]
        except ChatError as exc:
            error = exc.code
        except (httpx.TimeoutException, TimeoutError):
            error = "model_timeout"
        except Exception as exc:
            error = type(exc).__name__
        elapsed_ms = (perf_counter() - started) * 1000
        if sink.last is not None:
            trace = sink.last
        else:
            finish(trace, started)
        score = score_turn(
            gold,
            answer=answer,
            response_status=status,
            evidence=evidence,
            calls=trace.tool_calls,
            tool_mode=mode in ("EXP-03", "EXP-04"),
        )
        rows.append(
            {
                "mode": mode,
                "case_id": case.id,
                "category": case.category,
                "turn": index,
                "question": gold.question,
                "answer": answer,
                "response_status": status,
                "elapsed_ms": elapsed_ms,
                "error": error,
                "expected": gold.model_dump(),
                "evidence": evidence,
                "trace": trace.model_dump(mode="json", exclude={"session_id"}),
                **score,
            }
        )
    return rows


def write_report(output_dir: Path, report: EvaluationSummary, rows: list[dict]) -> None:
    (output_dir / "summary.json").write_text(report.model_dump_json(indent=2) + "\n")
    fields = (
        "mode",
        "case_id",
        "category",
        "turn",
        "response_status",
        "error",
        "elapsed_ms",
        "rubric",
        "task",
        "tool",
        "arguments",
        "abstention",
    )
    with (output_dir / "turns.csv").open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


async def run(dataset_path: Path, output_dir: Path, modes: list[Experiment]) -> None:
    raw_dataset = dataset_path.read_bytes()
    dataset = Dataset.model_validate_json(raw_dataset)
    if dataset.fixture != FIXTURE_VERSION:
        raise ValueError(
            "The evaluation dataset and the application fixture have different versions."
        )
    if len({case.id for case in dataset.cases}) != len(dataset.cases):
        raise ValueError("The evaluation dataset contains duplicate case IDs.")
    settings = Settings()
    engine = build_engine(settings.database_url.get_secret_value())
    embedder = None
    model = None
    try:
        inventory = snapshot(engine)
        digest, ollama_version = await ollama_identity(settings)
        output_dir.mkdir(parents=True, exist_ok=False)
        model = OllamaAdapter(settings)
        sink = EvaluationTrace()
        if "EXP-04" in modes:
            embedder = OllamaEmbedder(
                settings.ollama_base_url, settings.embedding_model, timeout=25
            )
        results = []
        raw_rows = []
        with (output_dir / "turns.jsonl").open("w") as raw_file:
            for mode in modes:
                mode_settings = settings.model_copy(update={"rag_enabled": mode == "EXP-04"})
                knowledge = (
                    KnowledgeService(engine, embedder, settings.rag_top_k)
                    if mode == "EXP-04"
                    else None
                )
                system = SYSTEM
                if mode == "EXP-02":
                    system += "\nInventory snapshot:\n" + inventory
                service = ChatService(
                    mode_settings, model, InventoryToolExecutor(engine), sink, knowledge
                )
                warmup = Case(
                    id="WARMUP",
                    category="warmup",
                    turns=[
                        {
                            "question": "Are there GPUs in the simulated inventory?",
                            "status": "answered",
                            "required_text": ["GPU"],
                        }
                    ],
                )
                await run_case(mode, warmup, model, service, sink, system)
                completed = []
                for case in dataset.cases:
                    rows = await run_case(mode, case, model, service, sink, system)
                    completed.append(rows)
                    raw_rows.extend(rows)
                    for row in rows:
                        raw_file.write(json.dumps(row, ensure_ascii=False) + "\n")
                    raw_file.flush()
                    print(
                        f"{mode} {case.id} {sum(row['task'] for row in rows)}/{len(rows)} turns",
                        flush=True,
                    )
                if snapshot(engine) != inventory or await ollama_identity(settings) != (
                    digest,
                    ollama_version,
                ):
                    raise ValueError(
                        "Inventory or model changed during evaluation. Raw results are partial."
                    )
                results.append(summarize(mode, completed))
        report = EvaluationSummary(
            dataset_version=dataset.version,
            dataset_sha256=hashlib.sha256(raw_dataset).hexdigest(),
            suite="reduced_inventory",
            fixture=FIXTURE_VERSION,
            fixture_sha256=hashlib.sha256(inventory.encode()).hexdigest(),
            finished_at=datetime.now(UTC),
            model=settings.llm_model,
            model_digest=digest,
            ollama_version=ollama_version,
            runtime={
                "python": platform.python_version(),
                "platform": platform.platform(),
                "llama_index_ollama": version("llama-index-llms-ollama"),
                "temperature": "0",
                "context_window": "4096",
                "num_predict": "256",
                "timeout_seconds": str(settings.chat_timeout_seconds),
                "concurrency": "1",
            },
            modes=results,
        )
        write_report(output_dir, report, raw_rows)
    finally:
        if embedder is not None:
            await embedder.close()
        if model is not None:
            await model.close()
        engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=ROOT / "evaluation" / "reduced-v1.json")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--mode", action="append", choices=MODES)
    args = parser.parse_args()
    modes = list(dict.fromkeys(args.mode or MODES))
    asyncio.run(run(args.dataset, args.output_dir, modes))


if __name__ == "__main__":
    main()
