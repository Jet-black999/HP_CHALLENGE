from datetime import datetime
from enum import StrEnum
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, func
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from app.db.vector import Vector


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


# Separate from inventory state: metadata only, no prompts or generated text.
class ChatRun(Base):
    __tablename__ = "chat_runs"
    __table_args__ = (
        CheckConstraint("origin IN ('interactive', 'evaluation')", name="ck_chat_runs_origin"),
        CheckConstraint("status IN ('success', 'error', 'cancelled')", name="ck_chat_runs_status"),
    )

    run_id: Mapped[UUID] = mapped_column(primary_key=True)
    session_id: Mapped[UUID | None]
    origin: Mapped[str] = mapped_column(String(16))
    model: Mapped[str] = mapped_column(String(128))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    duration_ms: Mapped[float]
    status: Mapped[str] = mapped_column(String(16))
    outcome: Mapped[str | None] = mapped_column(String(32))
    error_code: Mapped[str | None] = mapped_column(String(64))
    input_tokens: Mapped[int | None]
    output_tokens: Mapped[int | None]


class CallColumns:
    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[UUID] = mapped_column(ForeignKey("chat_runs.run_id"), index=True)
    sequence: Mapped[int]
    name: Mapped[str] = mapped_column(String(64))
    duration_ms: Mapped[float]
    status: Mapped[str] = mapped_column(String(16))
    arguments: Mapped[dict | None] = mapped_column(JSONB)
    evidence_ids: Mapped[list[str]] = mapped_column(JSONB)
    prompt_eval_count: Mapped[int | None]
    eval_count: Mapped[int | None]
    load_duration_ms: Mapped[float | None]
    prompt_eval_duration_ms: Mapped[float | None]
    eval_duration_ms: Mapped[float | None]


class ToolCall(CallColumns, Base):
    __tablename__ = "tool_calls"


class LLMCall(CallColumns, Base):
    __tablename__ = "llm_calls"


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    title: Mapped[str] = mapped_column(String(256))
    source_url: Mapped[str] = mapped_column(String(2048))
    source_version: Mapped[str] = mapped_column(String(128))
    checksum: Mapped[str] = mapped_column(String(64))
    embedding_digest: Mapped[str] = mapped_column(String(64))


class DocumentChunk(Base):
    __tablename__ = "document_chunks"

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"))
    content_en: Mapped[str]
    content_pt: Mapped[str]
    models: Mapped[list[str]] = mapped_column(ARRAY(String(32)))
    topics: Mapped[list[str]] = mapped_column(ARRAY(String(32)))
    embedding: Mapped[list[float]] = mapped_column(Vector())
