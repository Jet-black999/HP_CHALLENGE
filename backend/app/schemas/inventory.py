from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from app.db.models import DeviceStatus

NonNegativeInt = Annotated[int, Field(ge=0, strict=True)]
PositiveInt = Annotated[int, Field(gt=0, strict=True)]


class InventoryFilters(BaseModel):
    model: str | None = Field(default=None, min_length=1, max_length=128)
    min_memory_gb: NonNegativeInt | None = None
    status: DeviceStatus | None = None


class AvailabilityQuery(BaseModel):
    quantity: PositiveInt
    model: str | None = Field(default=None, min_length=1, max_length=128)
    min_memory_gb: NonNegativeInt | None = None


class StateCounts(BaseModel):
    total: int
    available: int
    in_use: int
    maintenance: int


class ModelInventory(StateCounts):
    model: str
    manufacturer: str
    memory_gb: int


class EvidenceSnapshot(BaseModel):
    simulated: Literal[True] = True
    queried_at: datetime


class ModelsResponse(EvidenceSnapshot):
    models: list[ModelInventory]


class SummaryResponse(EvidenceSnapshot, StateCounts):
    models: list[ModelInventory]


class DeviceResponse(BaseModel):
    identifier: str
    model: str
    memory_gb: int
    status: DeviceStatus
    available_from: datetime | None
    updated_at: datetime


class DevicesResponse(EvidenceSnapshot):
    count: int
    devices: list[DeviceResponse]


class AvailabilityResponse(EvidenceSnapshot):
    quantity: int
    model: str | None
    min_memory_gb: int | None
    total: int
    available: int
    can_allocate: bool
    eligible_identifiers: list[str]
