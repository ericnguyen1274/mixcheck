from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class TempoEstimate:
    bpm: float | None
    candidates: list[dict[str, float]]


@dataclass(frozen=True)
class KeyEstimate:
    tonic: int | None
    mode: str | None
    confidence: float | None
    candidates: list[dict[str, Any]]


@dataclass(frozen=True)
class Loudness:
    integrated_lufs: float | None
    true_peak_dbtp: float | None


@dataclass(frozen=True)
class SpectralFeatures:
    centroid_hz: float | None
    bandwidth_hz: float | None
    bass_ratio: float | None
    mid_ratio: float | None
    treble_ratio: float | None
    # Log-spaced band centres, average level in dB, and a time-frequency grid in dB.
    frequencies_hz: list[float]
    spectrum_db: list[float]
    spectrogram_db: list[list[int]]


@dataclass(frozen=True)
class AnalysisOutput:
    """Everything one analysis produces. Field names match the results table."""

    metrics: dict[str, Any]
    artifact: dict[str, Any]
    parameters: dict[str, Any]
    warnings: list[str]
    analyzer_version: str
