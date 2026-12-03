"""Reads audio files for the analyzers."""

from pathlib import Path

import numpy as np
from scipy.signal import resample_poly

from app.utils import ffmpeg

SPECTRAL_RATE = 44_100
RHYTHM_RATE = 22_050


def load_for_spectrum(path: Path, file_format: str, channels: int) -> np.ndarray:
    return ffmpeg.decode(path, file_format, channels, SPECTRAL_RATE)


def to_rhythm_mono(samples: np.ndarray) -> np.ndarray:
    mono = samples.mean(axis=1)
    return resample_poly(mono, 1, SPECTRAL_RATE // RHYTHM_RATE).astype(np.float32)
