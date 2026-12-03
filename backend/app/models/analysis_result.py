import uuid
from typing import TYPE_CHECKING, Any

from sqlalchemy import CheckConstraint, ForeignKey, SmallInteger, String, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import FINITE_FLOAT, Base, Timestamps

if TYPE_CHECKING:
    from app.models.analysis_job import AnalysisJob

EMPTY_ARRAY = text("'[]'::jsonb")


class AudioAnalysisResult(Timestamps, Base):
    """Measurements from one successful job. None means "not measurable"."""

    __tablename__ = "audio_analysis_results"
    __table_args__ = (
        UniqueConstraint("artifact_storage_key", name="uq_results_artifact_key"),
        CheckConstraint(
            "rms_amplitude >= 0 AND sample_peak_amplitude >= 0 "
            "AND rms_amplitude <= sample_peak_amplitude * 1.000001",
            name="ck_results_levels",
        ),
        CheckConstraint("bpm > 0", name="ck_results_bpm"),
        CheckConstraint(
            "num_nulls(key_tonic, key_mode, key_confidence) IN (0, 3) "
            "AND key_tonic BETWEEN 0 AND 11 "
            "AND key_mode IN ('major', 'minor') "
            "AND key_confidence BETWEEN 0 AND 1",
            name="ck_results_key",
        ),
        CheckConstraint(
            "spectral_centroid_hz >= 0 AND spectral_bandwidth_hz >= 0",
            name="ck_results_spectral",
        ),
        CheckConstraint("zero_crossing_rate BETWEEN 0 AND 1", name="ck_results_zcr"),
        CheckConstraint(
            "num_nulls(bass_ratio, mid_ratio, treble_ratio) IN (0, 3) "
            "AND bass_ratio BETWEEN 0 AND 1 "
            "AND mid_ratio BETWEEN 0 AND 1 "
            "AND treble_ratio BETWEEN 0 AND 1 "
            "AND abs(bass_ratio + mid_ratio + treble_ratio - 1) < 0.001",
            name="ck_results_bands",
        ),
        CheckConstraint(
            "jsonb_typeof(parameters) = 'object' "
            "AND jsonb_typeof(bpm_candidates) = 'array' "
            "AND jsonb_typeof(key_candidates) = 'array' "
            "AND jsonb_typeof(warnings) = 'array'",
            name="ck_results_json",
        ),
    )

    job_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("analysis_jobs.id", ondelete="CASCADE"), primary_key=True
    )
    analyzer_version: Mapped[str] = mapped_column(String(32))
    parameters: Mapped[dict[str, Any]] = mapped_column(JSONB)

    rms_amplitude: Mapped[float] = mapped_column(FINITE_FLOAT)
    sample_peak_amplitude: Mapped[float] = mapped_column(FINITE_FLOAT)
    true_peak_dbtp: Mapped[float | None] = mapped_column(FINITE_FLOAT)
    integrated_lufs: Mapped[float | None] = mapped_column(FINITE_FLOAT)

    bpm: Mapped[float | None] = mapped_column(FINITE_FLOAT)
    bpm_candidates: Mapped[list[Any]] = mapped_column(JSONB, server_default=EMPTY_ARRAY)

    key_tonic: Mapped[int | None] = mapped_column(SmallInteger)
    key_mode: Mapped[str | None] = mapped_column(String(5))
    key_confidence: Mapped[float | None] = mapped_column(FINITE_FLOAT)
    key_candidates: Mapped[list[Any]] = mapped_column(JSONB, server_default=EMPTY_ARRAY)

    spectral_centroid_hz: Mapped[float | None] = mapped_column(FINITE_FLOAT)
    spectral_bandwidth_hz: Mapped[float | None] = mapped_column(FINITE_FLOAT)
    zero_crossing_rate: Mapped[float] = mapped_column(FINITE_FLOAT)

    bass_ratio: Mapped[float | None] = mapped_column(FINITE_FLOAT)
    mid_ratio: Mapped[float | None] = mapped_column(FINITE_FLOAT)
    treble_ratio: Mapped[float | None] = mapped_column(FINITE_FLOAT)

    warnings: Mapped[list[Any]] = mapped_column(JSONB, server_default=EMPTY_ARRAY)
    artifact_storage_key: Mapped[str] = mapped_column(String(512))

    job: Mapped["AnalysisJob"] = relationship(back_populates="result")
