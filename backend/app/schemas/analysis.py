import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    track_id: uuid.UUID
    status: str
    attempts: int
    error_code: str | None
    error_message: str | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None


class ResultSummary(BaseModel):
    job_id: uuid.UUID
    bpm: float | None
    key: str | None
    key_confidence: float | None
    integrated_lufs: float | None


class HistoryItem(JobOut):
    track_title: str
    summary: ResultSummary | None = None


class TempoCandidate(BaseModel):
    bpm: float
    strength: float


class KeyCandidate(BaseModel):
    tonic: int
    mode: str
    name: str
    score: float


class ResultOut(BaseModel):
    """Measurements and estimates. null means "not measurable", never zero."""

    job_id: uuid.UUID
    track_id: uuid.UUID
    track_title: str
    analyzer_version: str
    parameters: dict[str, Any]
    created_at: datetime

    duration_seconds: float
    sample_rate_hz: int
    channel_count: int

    rms_amplitude: float
    rms_dbfs: float | None
    sample_peak_amplitude: float
    sample_peak_dbfs: float | None
    true_peak_dbtp: float | None
    integrated_lufs: float | None

    bpm: float | None
    bpm_candidates: list[TempoCandidate]

    key: str | None
    key_tonic: int | None
    key_mode: str | None
    key_confidence: float | None
    key_candidates: list[KeyCandidate]

    spectral_centroid_hz: float | None
    spectral_bandwidth_hz: float | None
    zero_crossing_rate: float
    bass_ratio: float | None
    mid_ratio: float | None
    treble_ratio: float | None

    warnings: list[str]
