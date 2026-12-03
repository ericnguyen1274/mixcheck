import uuid
from datetime import datetime

from pydantic import BaseModel

from app.schemas.analysis import ResultOut
from app.schemas.auth import StrictModel


class ComparisonCreate(StrictModel):
    job_a_id: uuid.UUID
    job_b_id: uuid.UUID


class ComparisonSummary(BaseModel):
    id: uuid.UUID
    created_at: datetime
    job_a_id: uuid.UUID
    job_b_id: uuid.UUID
    track_a_title: str
    track_b_title: str


class ComparisonOut(BaseModel):
    id: uuid.UUID
    created_at: datetime
    a: ResultOut
    b: ResultOut
    # B minus A. null when either side could not be measured.
    differences: dict[str, float | None]
    warnings: list[str]
