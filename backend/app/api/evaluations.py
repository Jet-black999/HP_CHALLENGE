from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import ValidationError

from app.schemas.evaluation import EvaluationNotRun, EvaluationSummary

router = APIRouter(prefix="/api/v1/evaluations", tags=["Offline evaluation"])
SUMMARY_PATH = Path(__file__).parents[1] / "data" / "evaluation_summary.json"


@router.get("/latest", response_model=EvaluationSummary | EvaluationNotRun)
def latest_evaluation():
    try:
        return EvaluationSummary.model_validate_json(SUMMARY_PATH.read_bytes())
    except FileNotFoundError:
        return EvaluationNotRun()
    except (ValidationError, OSError) as exc:
        raise HTTPException(status_code=503, detail="Evaluation summary unavailable.") from exc
