import re
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session, contains_eager

from app.core.errors import UnknownModelError
from app.db.models import DeviceStatus, GPUDevice, GPUModel
from app.schemas.inventory import AvailabilityQuery, InventoryFilters, ModelInventory


class InventoryRepository:
    def __init__(self, session: Session):
        self.session = session

    def queried_at(self) -> datetime:
        return self.session.scalar(select(func.statement_timestamp()))

    def resolve_model(self, alias: str) -> GPUModel:
        normalized = " ".join(alias.split()).lower()
        normalized = re.sub(r"\brtx(?=\d)", "rtx ", normalized)
        model = self.session.scalar(
            select(GPUModel).where(
                func.lower(GPUModel.model).in_([normalized, f"nvidia {normalized}"])
            )
        )
        if model is None:
            raise UnknownModelError
        return model

    def models(self) -> list[ModelInventory]:
        stmt = (
            select(
                GPUModel.model,
                GPUModel.manufacturer,
                GPUModel.memory_gb,
                func.count(GPUDevice.id).label("total"),
                func.count(GPUDevice.id)
                .filter(GPUDevice.status == DeviceStatus.AVAILABLE)
                .label("available"),
                func.count(GPUDevice.id)
                .filter(GPUDevice.status == DeviceStatus.IN_USE)
                .label("in_use"),
                func.count(GPUDevice.id)
                .filter(GPUDevice.status == DeviceStatus.MAINTENANCE)
                .label("maintenance"),
            )
            .outerjoin(GPUDevice, GPUDevice.model_id == GPUModel.id)
            .group_by(GPUModel.id)
            .order_by(GPUModel.model)
        )
        return [
            ModelInventory.model_validate(dict(row))
            for row in self.session.execute(stmt).mappings()
        ]

    def devices(self, filters: InventoryFilters) -> list[GPUDevice]:
        stmt = (
            select(GPUDevice).join(GPUDevice.gpu_model).options(contains_eager(GPUDevice.gpu_model))
        )
        if filters.model is not None:
            stmt = stmt.where(GPUDevice.model_id == self.resolve_model(filters.model).id)
        if filters.min_memory_gb is not None:
            stmt = stmt.where(GPUModel.memory_gb >= filters.min_memory_gb)
        if filters.status is not None:
            stmt = stmt.where(GPUDevice.status == filters.status)
        return list(self.session.scalars(stmt.order_by(GPUDevice.identifier)))

    def availability(self, query: AvailabilityQuery) -> tuple[str | None, int, int, list[str]]:
        model = self.resolve_model(query.model) if query.model is not None else None
        conditions = []
        if model is not None:
            conditions.append(GPUDevice.model_id == model.id)
        if query.min_memory_gb is not None:
            conditions.append(GPUModel.memory_gb >= query.min_memory_gb)
        total, available = self.session.execute(
            select(
                func.count(GPUDevice.id),
                func.count(GPUDevice.id).filter(GPUDevice.status == DeviceStatus.AVAILABLE),
            )
            .join(GPUModel, GPUDevice.model_id == GPUModel.id)
            .where(*conditions)
        ).one()
        identifiers = list(
            self.session.scalars(
                select(GPUDevice.identifier)
                .join(GPUModel, GPUDevice.model_id == GPUModel.id)
                .where(*conditions, GPUDevice.status == DeviceStatus.AVAILABLE)
                .order_by(GPUDevice.identifier)
            )
        )
        return model.model if model else None, total, available, identifiers
