from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.models import DeviceStatus
from app.db.session import get_session
from app.repositories.inventory import InventoryRepository
from app.schemas.inventory import (
    AvailabilityQuery,
    AvailabilityResponse,
    DevicesResponse,
    InventoryFilters,
    ModelsResponse,
    SummaryResponse,
)
from app.services.inventory import InventoryService

router = APIRouter(prefix="/api/v1/gpus", tags=["Simulated GPU inventory"])


def get_inventory(session: Annotated[Session, Depends(get_session)]) -> InventoryService:
    return InventoryService(InventoryRepository(session))


Inventory = Annotated[InventoryService, Depends(get_inventory)]
ModelFilter = Annotated[str | None, Query(min_length=1, max_length=128)]
MemoryFilter = Annotated[int | None, Query(ge=0)]


@router.get("/models", response_model=ModelsResponse)
def list_models(service: Inventory) -> ModelsResponse:
    return service.list_models()


@router.get("/summary", response_model=SummaryResponse)
def summary(service: Inventory) -> SummaryResponse:
    return service.summary()


@router.get("/devices", response_model=DevicesResponse)
def devices(
    service: Inventory,
    model: ModelFilter = None,
    min_memory_gb: MemoryFilter = None,
    status: DeviceStatus | None = None,
) -> DevicesResponse:
    return service.search(InventoryFilters(model=model, min_memory_gb=min_memory_gb, status=status))


@router.get("/availability", response_model=AvailabilityResponse)
def availability(
    service: Inventory,
    quantity: Annotated[int, Query(gt=0)],
    model: ModelFilter = None,
    min_memory_gb: MemoryFilter = None,
) -> AvailabilityResponse:
    return service.check_availability(
        AvailabilityQuery(quantity=quantity, model=model, min_memory_gb=min_memory_gb)
    )
