"""Turns database rows into response models, deriving values that are not stored."""

import math

from app.models import AnalysisJob, AudioAnalysisResult, Track
from app.schemas.analysis import ResultOut, ResultSummary

PITCHES = ("C", "C♯", "D", "E♭", "E", "F", "F♯", "G", "A♭", "A", "B♭", "B")


def key_name(tonic: int | None, mode: str | None) -> str | None:
    if tonic is None or mode is None:
        return None
    return f"{PITCHES[tonic]} {mode}"


def to_dbfs(amplitude: float) -> float | None:
    """Digital silence has no decibel value."""
    return 20 * math.log10(amplitude) if amplitude > 0 else None


def summary(result: AudioAnalysisResult) -> ResultSummary:
    return ResultSummary(
        job_id=result.job_id,
        bpm=result.bpm,
        key=key_name(result.key_tonic, result.key_mode),
        key_confidence=result.key_confidence,
        integrated_lufs=result.integrated_lufs,
    )


def result_out(track: Track, job: AnalysisJob, result: AudioAnalysisResult) -> ResultOut:
    stored = {
        column.name: getattr(result, column.name)
        for column in AudioAnalysisResult.__table__.columns
        if column.name in ResultOut.model_fields
    }
    return ResultOut(
        **stored,
        track_id=track.id,
        track_title=track.title,
        duration_seconds=track.duration_seconds,
        sample_rate_hz=track.sample_rate_hz,
        channel_count=track.channel_count,
        rms_dbfs=to_dbfs(result.rms_amplitude),
        sample_peak_dbfs=to_dbfs(result.sample_peak_amplitude),
        key=key_name(result.key_tonic, result.key_mode),
    )
