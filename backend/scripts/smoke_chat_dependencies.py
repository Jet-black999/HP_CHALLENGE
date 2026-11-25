"""Opt-in checks of real dependency failures; no mutation of the application inventory."""

import argparse
import json

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output")
    args = parser.parse_args()
    cases = [
        ("ollama_unreachable", {"ollama_base_url": "http://127.0.0.1:1"}, "model_unavailable"),
        (
            "missing_model",
            {"llm_model": "gpu-assistant-d01-missing-model:latest"},
            "model_unavailable",
        ),
        (
            "database_unreachable",
            {"database_url": "postgresql+psycopg://unused:unused@127.0.0.1:1/gpu_assistant"},
            "database_unavailable",
        ),
        ("deadline", {"chat_timeout_seconds": 1}, "chat_timeout"),
    ]
    results = []
    try:
        for name, changes, code in cases:
            with TestClient(create_app(Settings(_env_file=None, **changes))) as client:
                response = client.post(
                    "/api/v1/chat", json={"message": "Existem duas A100 disponíveis?"}
                )
                expected_status = 504 if code == "chat_timeout" else 503
                item = {
                    "case": name,
                    "http_status": response.status_code,
                    "response": response.json(),
                }
                item["passed"] = (
                    response.status_code == expected_status
                    and response.json().get("error", {}).get("code") == code
                    and "answer" not in response.json()
                    and not client.app.state.chat_service.busy
                    and not client.app.state.chat_service.sessions.sessions
                )
                results.append(item)
                print(json.dumps(item), flush=True)
                if not item["passed"]:
                    raise SystemExit(f"Dependency scenario failed: {name}")
    finally:
        if args.output:
            with open(args.output, "w") as file:
                json.dump(results, file, indent=2)


if __name__ == "__main__":
    main()
