from app.repositories.inventory import InventoryRepository
from app.schemas.inventory import (
    AvailabilityQuery,
    AvailabilityResponse,
    DeviceResponse,
    DevicesResponse,
    InventoryFilters,
    ModelsResponse,
    SummaryResponse,
)


class InventoryService:
    def __init__(self, repository: InventoryRepository):
        self.repository = repository

    def list_models(self) -> ModelsResponse:
        return ModelsResponse(
            models=self.repository.models(), queried_at=self.repository.queried_at()
        )

    def summary(self) -> SummaryResponse:
        models = self.repository.models()
        return SummaryResponse(
            models=models,
            total=sum(model.total for model in models),
            available=sum(model.available for model in models),
            in_use=sum(model.in_use for model in models),
            maintenance=sum(model.maintenance for model in models),
            queried_at=self.repository.queried_at(),
        )

    def search(self, filters: InventoryFilters) -> DevicesResponse:
        devices = self.repository.devices(filters)
        return DevicesResponse(
            count=len(devices),
            devices=[
                DeviceResponse(
                    identifier=device.identifier,
                    model=device.gpu_model.model,
                    memory_gb=device.gpu_model.memory_gb,
                    status=device.status,
                    available_from=device.available_from,
                    updated_at=device.updated_at,
                )
                for device in devices
            ],
            queried_at=self.repository.queried_at(),
        )

    def check_availability(self, query: AvailabilityQuery) -> AvailabilityResponse:
        canonical, total, available, eligible = self.repository.availability(query)
        return AvailabilityResponse(
            quantity=query.quantity,
            model=canonical,
            min_memory_gb=query.min_memory_gb,
            total=total,
            available=available,
            can_allocate=available >= query.quantity,
            eligible_identifiers=eligible,
            queried_at=self.repository.queried_at(),
        )
