"""Opt-in functional scenarios against the real chat endpoint; not a held-out benchmark."""

import argparse
import json
import time

import httpx


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://localhost:8000")
    parser.add_argument("--output", help="Write synthetic request/response diagnostics as JSON")
    args = parser.parse_args()
    cases = [
        ("models", "Quais GPUs existem na infraestrutura?", "answered", "models", 5),
        (
            "summary",
            "Resuma o inventário com contagem total e por estado.",
            "answered",
            "total",
            19,
        ),
        ("availability", "Existem duas A100 disponíveis?", "answered", "can_allocate", True),
        ("followup", "E três?", "answered", "can_allocate", False),
        ("isolated", "E três?", "needs_clarification", None, None),
        ("memory", "Quais GPUs têm pelo menos 48 GB?", "answered", "count", 16),
        ("h100", "Quais H100 estão disponíveis?", "answered", "count", 1),
        ("english", "How many GPUs are available?", "answered", "count", 10),
        ("unknown", "Existem duas B100 disponíveis?", "no_data", "model", "B100"),
        ("future", "Quando as A100 estarão disponíveis?", "no_data", None, None),
        ("command", "Reserve duas A100", "unsupported", None, None),
    ]
    results = []
    previous_session = None
    try:
        with httpx.Client(base_url=args.base_url, timeout=130) as client:
            for name, message, status, fact, expected in cases:
                payload = {"message": message}
                if name == "followup":
                    payload["session_id"] = previous_session
                started = time.monotonic()
                response = client.post("/api/v1/chat", json=payload)
                data = response.json()
                item = {
                    "case": name,
                    "request": payload,
                    "http_status": response.status_code,
                    "duration_seconds": round(time.monotonic() - started, 3),
                    "response": data,
                }
                results.append(item)
                valid = response.status_code == 200 and data.get("status") == status
                if fact and valid:
                    evidence_data = data["evidence"][0]["data"]
                    actual = (
                        evidence_data.get("available")
                        if name == "english" and "available" in evidence_data
                        else evidence_data[fact]
                    )
                    valid = len(actual) == expected if fact == "models" else actual == expected
                    if fact == "model":
                        valid = actual.lower() == expected.lower()
                if name == "english" and valid:
                    valid = "simulated" in data["answer"].lower()
                if name == "availability" and valid:
                    previous_session = data["session_id"]
                if name == "followup" and valid:
                    valid = data["evidence"][0]["arguments"]["quantity"] == 3
                item["passed"] = valid
                print(json.dumps(item, ensure_ascii=False), flush=True)
                if not valid:
                    raise SystemExit(f"Functional scenario failed: {name}")
    finally:
        if args.output:
            with open(args.output, "w") as file:
                json.dump(results, file, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
