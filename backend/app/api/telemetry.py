from uuid import UUID

from fastapi import APIRouter, HTTPException, Request

from app.schemas.telemetry import PublicRunRecord

router = APIRouter(prefix="/api/v1/telemetry", tags=["Telemetry"])


@router.get("/runs/{run_id}", response_model=PublicRunRecord)
def get_run(run_id: UUID, request: Request):
    record = request.app.state.telemetry_sink.get(run_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Execution record not found.")
    return record
