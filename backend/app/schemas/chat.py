from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from app.db.models import DeviceStatus
from app.schemas.inventory import (
    AvailabilityResponse,
    DevicesResponse,
    ModelsResponse,
    NonNegativeInt,
    PositiveInt,
    SummaryResponse,
)
from app.schemas.knowledge import TechnicalEvidence


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ChatRequest(StrictModel):
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
    session_id: UUID | None = None


class ChatIntent(StrictModel):
    operation: Literal["list_models", "summary", "search", "availability", "clarify", "unsupported"]
    language: Literal["pt", "en"] = "pt"
    model: str | None = Field(default=None, min_length=1, max_length=128)
    quantity: PositiveInt | None = None
    min_memory_gb: NonNegativeInt | None = None
    status: DeviceStatus | None = None
    reason: Literal["ambiguous", "future", "scope"] | None = None
    inherited_fields: list[Literal["model", "quantity", "min_memory_gb", "status"]] = Field(
        default_factory=list
    )


class EmptyArguments(StrictModel):
    pass


class SearchArguments(StrictModel):
    model: str | None = Field(default=None, min_length=1, max_length=128)
    min_memory_gb: NonNegativeInt | None = None
    status: DeviceStatus | None = None


class AvailabilityArguments(StrictModel):
    quantity: PositiveInt
    model: str | None = Field(default=None, min_length=1, max_length=128)
    min_memory_gb: NonNegativeInt | None = None


class ToolProposal(StrictModel):
    tool_name: str
    arguments: dict


class EvidenceBase(StrictModel):
    arguments: dict
    status: Literal["success"] = "success"
    source: Literal["simulated_inventory_sql"] = "simulated_inventory_sql"


class ModelsEvidence(EvidenceBase):
    tool_name: Literal["list_gpu_models"] = "list_gpu_models"
    data: ModelsResponse


class SummaryEvidence(EvidenceBase):
    tool_name: Literal["get_inventory_summary"] = "get_inventory_summary"
    data: SummaryResponse


class DevicesEvidence(EvidenceBase):
    tool_name: Literal["search_gpu_devices"] = "search_gpu_devices"
    data: DevicesResponse


class AvailabilityEvidence(EvidenceBase):
    tool_name: Literal["check_availability"] = "check_availability"
    data: AvailabilityResponse


class UnknownModelData(StrictModel):
    model: str
    queried_at: datetime
    simulated: Literal[True] = True


class UnknownEvidence(EvidenceBase):
    tool_name: Literal["unknown_model"] = "unknown_model"
    status: Literal["unknown_model"] = "unknown_model"
    attempted_tool: Literal["search_gpu_devices", "check_availability"]
    data: UnknownModelData


ToolEvidence = Annotated[
    ModelsEvidence
    | SummaryEvidence
    | DevicesEvidence
    | AvailabilityEvidence
    | UnknownEvidence
    | TechnicalEvidence,
    Field(discriminator="tool_name"),
]


class ChatResponse(StrictModel):
    answer: str
    session_id: UUID
    run_id: UUID
    status: Literal["answered", "needs_clarification", "no_data", "unsupported"]
    evidence: list[ToolEvidence] = Field(default_factory=list)

    @field_validator("answer")
    @classmethod
    def nonempty_answer(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Answer must not be empty")
        return value
