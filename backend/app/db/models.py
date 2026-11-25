from datetime import datetime
from enum import StrEnum

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class DeviceStatus(StrEnum):
    AVAILABLE = "AVAILABLE"
    IN_USE = "IN_USE"
    MAINTENANCE = "MAINTENANCE"


class Base(DeclarativeBase):
    pass


class GPUModel(Base):
    __tablename__ = "gpu_models"
    __table_args__ = (CheckConstraint("memory_gb > 0", name="ck_gpu_models_memory"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    manufacturer: Mapped[str] = mapped_column(String(64))
    model: Mapped[str] = mapped_column(String(128), unique=True)
    memory_gb: Mapped[int]


class GPUDevice(Base):
    __tablename__ = "gpu_devices"
    __table_args__ = (
        CheckConstraint(
            "status IN ('AVAILABLE', 'IN_USE', 'MAINTENANCE')", name="ck_gpu_devices_status"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    model_id: Mapped[int] = mapped_column(ForeignKey("gpu_models.id"), index=True)
    identifier: Mapped[str] = mapped_column(String(64), unique=True)
    status: Mapped[str] = mapped_column(String(16))
    available_from: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    gpu_model: Mapped[GPUModel] = relationship(lazy="raise")
