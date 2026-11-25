"""Opt-in real-model compatibility check; not the production chat implementation."""

import asyncio
import importlib.metadata
import json

import httpx
from llama_index.core.tools import FunctionTool
from llama_index.llms.ollama import Ollama
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.session import build_engine
from app.repositories.inventory import InventoryRepository
from app.schemas.inventory import AvailabilityQuery
from app.services.inventory import InventoryService


async def main() -> None:
    settings = Settings()
    engine = build_engine(settings.database_url.get_secret_value())

    def check_availability(model: str, quantity: int) -> dict:
        """Check how many simulated GPUs of a model are available for a requested quantity."""
        query = AvailabilityQuery(model=model, quantity=quantity)
        with Session(engine) as session:
            session.execute(text("SET TRANSACTION READ ONLY"))
            result = InventoryService(InventoryRepository(session)).check_availability(query)
            return result.model_dump(mode="json")

    llm = Ollama(
        model=settings.llm_model,
        base_url=settings.ollama_base_url,
        temperature=0,
        thinking=False,
        request_timeout=float(settings.chat_timeout_seconds),
        context_window=4096,
        keep_alive=0,
    )
    try:
        response = await asyncio.wait_for(
            llm.achat_with_tools(
                [FunctionTool.from_defaults(check_availability)],
                user_msg="Use check_availability to check whether two A100 GPUs are available.",
            ),
            timeout=settings.chat_timeout_seconds,
        )
        calls = llm.get_tool_calls_from_response(response, error_on_no_tool_call=True)
        if len(calls) != 1 or calls[0].tool_name != "check_availability":
            raise RuntimeError("Model did not select exactly the expected allowlisted tool")
        query = AvailabilityQuery.model_validate(calls[0].tool_kwargs)
        if query.model is None or " ".join(query.model.split()).lower() not in (
            "a100",
            "nvidia a100",
        ):
            raise RuntimeError("Model selected the wrong GPU")
        if query.quantity != 2:
            raise RuntimeError("Model selected the wrong quantity")
        evidence = check_availability(model=query.model, quantity=query.quantity)
        # Fixture-dependent expectations: run this check on inventory-v1.
        if evidence["total"] != 4 or evidence["available"] != 2 or not evidence["can_allocate"]:
            raise RuntimeError("SQL evidence differs from the expected development fixture")
        async with httpx.AsyncClient(timeout=5) as client:
            version = (await client.get(f"{settings.ollama_base_url}/api/version")).json()
            models = (await client.get(f"{settings.ollama_base_url}/api/tags")).json()
        digest = next(
            (m["digest"] for m in models.get("models", []) if m["name"] == settings.llm_model), None
        )
        print(
            json.dumps(
                {
                    "status": "passed",
                    "model": settings.llm_model,
                    "model_digest": digest,
                    "ollama": version,
                    "thinking": False,
                    "context_window": 4096,
                    "llama_index_core": importlib.metadata.version("llama-index-core"),
                    "llama_index_llms_ollama": importlib.metadata.version(
                        "llama-index-llms-ollama"
                    ),
                    "tool": calls[0].tool_name,
                    "arguments": query.model_dump(exclude_none=True),
                    "evidence": evidence,
                },
                indent=2,
            )
        )
    finally:
        engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
