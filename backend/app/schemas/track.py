import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.schemas.analysis import JobOut, ResultSummary


class TrackOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    original_filename: str
    file_format: str
    size_bytes: int
    sha256: str
    duration_seconds: float
    sample_rate_hz: int
    channel_count: int
    created_at: datetime


class TrackWithAnalysis(TrackOut):
    latest_job: JobOut | None = None
    # From the most recent successful analysis.
    latest_result: ResultSummary | None = None


class PlaybackUrl(BaseModel):
    url: str
    expires_in: int
