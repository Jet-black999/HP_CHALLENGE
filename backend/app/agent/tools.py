from datetime import UTC, datetime

from llama_index.core.tools import FunctionTool
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session

from app.core.errors import UnknownModelError
from app.db.models import DeviceStatus
from app.repositories.inventory import InventoryRepository
from app.schemas.chat import (
    AvailabilityArguments,
    AvailabilityEvidence,
    DevicesEvidence,
    EmptyArguments,
    ModelsEvidence,
    SearchArguments,
    SummaryEvidence,
    ToolProposal,
    UnknownEvidence,
    UnknownModelData,
)
from app.schemas.inventory import AvailabilityQuery, InventoryFilters
from app.services.inventory import InventoryService

ARGUMENT_SCHEMAS = {
    "list_gpu_models": EmptyArguments,
    "get_inventory_summary": EmptyArguments,
    "search_gpu_devices": SearchArguments,
    "check_availability": AvailabilityArguments,
}


def list_gpu_models() -> dict:
    """List GPU model names, per-device memory and inventory counts."""
    raise RuntimeError("Tools must run through the validated dispatcher")


def get_inventory_summary() -> dict:
    """Get overall and per-model counts of simulated GPU devices and their states."""
    raise RuntimeError("Tools must run through the validated dispatcher")


def search_gpu_devices(
    model: str | None = None,
    min_memory_gb: int | None = None,
    status: DeviceStatus | None = None,
) -> dict:
    """Find devices matching model, inclusive per-device minimum memory and state."""
    raise RuntimeError("Tools must run through the validated dispatcher")


def check_availability(
    quantity: int, model: str | None = None, min_memory_gb: int | None = None
) -> dict:
    """Check whether at least quantity matching devices are AVAILABLE; does not reserve."""
    raise RuntimeError("Tools must run through the validated dispatcher")


def tool_definitions() -> list[FunctionTool]:
    functions = [list_gpu_models, get_inventory_summary, search_gpu_devices, check_availability]
    return [
        FunctionTool.from_defaults(fn=fn, fn_schema=ARGUMENT_SCHEMAS[fn.__name__])
        for fn in functions
    ]


class InventoryToolExecutor:
    def __init__(self, engine: Engine):
        self.engine = engine

    def execute(self, proposal: ToolProposal):
        schema = ARGUMENT_SCHEMAS[proposal.tool_name]
        arguments = schema.model_validate(proposal.arguments).model_dump(exclude_none=True)
        with Session(self.engine) as session:
            session.execute(text("SET TRANSACTION READ ONLY"))
            service = InventoryService(InventoryRepository(session))
            try:
                match proposal.tool_name:
                    case "list_gpu_models":
                        return ModelsEvidence(arguments=arguments, data=service.list_models())
                    case "get_inventory_summary":
                        return SummaryEvidence(arguments=arguments, data=service.summary())
                    case "search_gpu_devices":
                        return DevicesEvidence(
                            arguments=arguments, data=service.search(InventoryFilters(**arguments))
                        )
                    case "check_availability":
                        return AvailabilityEvidence(
                            arguments=arguments,
                            data=service.check_availability(AvailabilityQuery(**arguments)),
                        )
            except UnknownModelError:
                return UnknownEvidence(
                    arguments=arguments,
                    attempted_tool=proposal.tool_name,
                    data=UnknownModelData(model=arguments["model"], queried_at=datetime.now(UTC)),
                )
        raise ValueError("Unsupported tool")
