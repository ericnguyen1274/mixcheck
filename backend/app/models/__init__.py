"""Importing this package registers every table on Base.metadata."""

from app.models.analysis_job import AnalysisJob, JobStatus
from app.models.analysis_result import AudioAnalysisResult
from app.models.base import Base
from app.models.comparison import TrackComparison
from app.models.lyrics_job import LyricsJob
from app.models.track import Track
from app.models.user import User

__all__ = [
    "AnalysisJob",
    "AudioAnalysisResult",
    "Base",
    "JobStatus",
    "LyricsJob",
    "Track",
    "TrackComparison",
    "User",
]
