"""Read-only usage statistics for interactive chat requests persisted in PostgreSQL."""

from datetime import datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import ChatRun, ToolCall
from app.db.session import get_session

router = APIRouter(prefix="/api/v1/metrics", tags=["Usage metrics"])


class ToolCount(BaseModel):
    name: str
    calls: int


class UsageOverview(BaseModel):
    period_start: datetime
    period_end: datetime
    runs: int
    errors: int
    cancelled: int
    mean_ms: float | None
    p95_ms: float | None
    input_tokens: int | None
    output_tokens: int | None
    input_reporting_runs: int
    output_reporting_runs: int
    tools: list[ToolCount]


@router.get("/overview", response_model=UsageOverview)
def usage_overview(
    session: Annotated[Session, Depends(get_session)],
    hours: Annotated[int, Query(ge=1, le=720)] = 24,
) -> UsageOverview:
    end = session.scalar(select(func.current_timestamp()))
    start = end - timedelta(hours=hours)
    period = (
        ChatRun.origin == "interactive",
        ChatRun.started_at >= start,
        ChatRun.started_at < end,
    )
    row = (
        session.execute(
            select(
                func.count().label("runs"),
                func.count().filter(ChatRun.status == "error").label("errors"),
                func.count().filter(ChatRun.status == "cancelled").label("cancelled"),
                func.avg(ChatRun.duration_ms).label("mean_ms"),
                func.percentile_cont(0.95).within_group(ChatRun.duration_ms).label("p95_ms"),
                func.sum(ChatRun.input_tokens).label("input_tokens"),
                func.sum(ChatRun.output_tokens).label("output_tokens"),
                func.count(ChatRun.input_tokens).label("input_reporting_runs"),
                func.count(ChatRun.output_tokens).label("output_reporting_runs"),
            ).where(*period)
        )
        .mappings()
        .one()
    )
    count = func.count(ToolCall.id)
    tools = session.execute(
        select(ToolCall.name, count.label("calls"))
        .join(ChatRun, ChatRun.run_id == ToolCall.run_id)
        .where(*period)
        .group_by(ToolCall.name)
        .order_by(count.desc(), ToolCall.name)
    ).mappings()
    return UsageOverview(period_start=start, period_end=end, tools=list(tools), **row)
