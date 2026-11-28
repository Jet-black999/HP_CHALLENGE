from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, HttpUrl

Topic = Literal[
    "specifications", "inference", "training", "fine-tuning", "mig", "quantization", "memory"
]


class TechnicalSource(BaseModel):
    chunk_id: str
    title: str
    url: HttpUrl
    revision: str
    excerpt: str
    similarity: float = Field(allow_inf_nan=False)


class TechnicalData(BaseModel):
    queried_at: datetime
    chunks: list[TechnicalSource]


class TechnicalEvidence(BaseModel):
    tool_name: Literal["search_technical_docs"] = "search_technical_docs"
    source: Literal["technical_corpus"] = "technical_corpus"
    status: Literal["success"] = "success"
    arguments: dict
    data: TechnicalData
