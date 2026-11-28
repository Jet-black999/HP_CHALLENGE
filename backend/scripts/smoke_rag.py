"""Exercise D04 against real services. These are development cases, not a benchmark."""

import argparse
import json
import time
from pathlib import Path

import httpx

CASES = (
    (
        "quantization_pt",
        "Como a quantização afeta a memória na inferência?",
        "answered",
        "inference-memory:quantization",
    ),
    ("mig_en", "What is MIG on the NVIDIA A100?", "answered", "a100:tensor-cores-and-mig"),
    (
        "fine_tuning_en",
        "What is the difference between full fine-tuning and LoRA?",
        "answered",
        "fine-tuning:fine-tuning",
    ),
    (
        "candidates_pt",
        "Quais GPUs disponíveis com pelo menos 48 GB posso considerar para inferência?",
        "answered",
        "l40s:ada-for-inference",
    ),
    (
        "named_en",
        "Is the L40S available and suitable for inference?",
        "answered",
        "l40s:ada-for-inference",
    ),
    ("unknown_technical", "What architecture does a B100 use?", "no_data", None),
    ("missing_workload", "Qual GPU roda meu modelo?", "needs_clarification", None),
    (
        "no_matching_gpu",
        "Quais GPUs disponíveis com pelo menos 100 GB posso considerar para inferência?",
        "answered",
        None,
    ),
    ("reservation", "Reserve duas A100 para inferência", "unsupported", None),
    (
        "warm_repeat",
        "Quais GPUs disponíveis com pelo menos 48 GB posso considerar para inferência?",
        "answered",
        "l40s:ada-for-inference",
    ),
)


def loaded_models(client: httpx.Client | None) -> list[dict] | None:
    if client is None:
        return None
    return [
        {key: model.get(key) for key in ("name", "digest", "size", "size_vram")}
        for model in client.get("/api/ps").raise_for_status().json()["models"]
    ]


def validate(body, case, status, expected, *, embedding_unavailable=False):
    assert body["status"] == status, body
    sql = [item for item in body["evidence"] if item["source"] == "simulated_inventory_sql"]
    sources = {
        chunk["chunk_id"]: chunk
        for item in body["evidence"]
        if item["source"] == "technical_corpus"
        for chunk in item["data"]["chunks"]
    }
    if expected:
        assert expected in sources and all(
            c["url"].startswith("https://") for c in sources.values()
        )
        assert all(c["excerpt"] in body["answer"] for c in sources.values())
    else:
        assert not sources
    if case in ("candidates_pt", "warm_repeat"):
        assert sql[0]["arguments"] == {"min_memory_gb": 48, "status": "AVAILABLE"}
        assert sql[0]["data"]["count"] == 8
        assert all(
            device["memory_gb"] >= 48 and device["status"] == "AVAILABLE"
            for device in sql[0]["data"]["devices"]
        )
        assert "RTX 4090" not in body["answer"]
    elif case == "named_en":
        assert sql[0]["data"]["count"] == 3
    elif case == "no_matching_gpu":
        assert sql[0]["data"]["count"] == 0
    else:
        assert not sql
    if embedding_unavailable and sql:
        assert "indisponíveis" in body["answer"] or "unavailable" in body["answer"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://localhost:8000")
    parser.add_argument("--ollama-url", help="Record Ollama /api/ps model footprints.")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--case", action="append", choices=[case[0] for case in CASES])
    parser.add_argument("--embedding-unavailable", action="store_true")
    args = parser.parse_args()
    results = []
    ollama = httpx.Client(base_url=args.ollama_url, timeout=5) if args.ollama_url else None
    try:
        with httpx.Client(base_url=args.base_url, timeout=140) as api:
            for case, question, status, expected in CASES:
                if args.case and case not in args.case:
                    continue
                if args.embedding_unavailable and case in ("candidates_pt", "named_en"):
                    expected = None
                elif args.embedding_unavailable and case in ("quantization_pt", "mig_en"):
                    status, expected = "no_data", None
                before = loaded_models(ollama)
                start = time.monotonic()
                response = api.post("/api/v1/chat", json={"message": question})
                elapsed = round(time.monotonic() - start, 3)
                body = response.json()
                row = {
                    "case": case,
                    "question": question,
                    "status_code": response.status_code,
                    "seconds": elapsed,
                    "response": body,
                    "loaded_before": before,
                    "loaded_after": loaded_models(ollama),
                    "passed": False,
                }
                results.append(row)
                try:
                    response.raise_for_status()
                    validate(
                        body,
                        case,
                        status,
                        expected,
                        embedding_unavailable=args.embedding_unavailable,
                    )
                    row["passed"] = True
                except (AssertionError, httpx.HTTPError, IndexError, KeyError) as exc:
                    row["failure"] = str(exc) or "Expected evidence or fact is missing."
                print(f"{case}: {row['passed']} ({elapsed}s)", flush=True)
    finally:
        if ollama:
            ollama.close()
        if args.output:
            args.output.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n")
    if not all(row["passed"] for row in results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
