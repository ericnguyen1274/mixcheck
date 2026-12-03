"""Tempo estimate from the autocorrelation of librosa's onset-strength envelope."""

import librosa
import numpy as np
from scipy.ndimage import gaussian_filter1d

from app.analyzers.types import TempoEstimate

HOP = 512
MIN_BPM, MAX_BPM = 40.0, 240.0
PRIOR_BPM, PRIOR_OCTAVES = 120.0, 1.0
MIN_SECONDS = 5.0
# Normalised autocorrelation below this means no clear periodicity.
MIN_STRENGTH = 0.1
SILENCE_RMS = 1e-3
SMOOTHING_FRAMES = 1.0


def _refine(ac: np.ndarray, lag: int) -> float:
    """Fit a parabola through a peak for sub-frame precision."""
    if not 0 < lag < len(ac) - 1:
        return float(lag)
    left, centre, right = ac[lag - 1], ac[lag], ac[lag + 1]
    curve = left - 2 * centre + right
    if curve >= 0:
        return float(lag)
    return lag + float(np.clip(0.5 * (left - right) / curve, -0.5, 0.5))


def _peak_near(ac: np.ndarray, lag: float, radius: int) -> int:
    low = max(1, int(round(lag)) - radius)
    high = min(len(ac) - 1, int(round(lag)) + radius + 1)
    return low + int(np.argmax(ac[low:high]))


def estimate_tempo(mono: np.ndarray, sample_rate: int) -> TempoEstimate:
    nothing = TempoEstimate(None, [])
    if len(mono) < MIN_SECONDS * sample_rate or np.sqrt(np.mean(mono**2)) < SILENCE_RMS:
        return nothing
    onset = librosa.onset.onset_strength(y=mono, sr=sample_rate, hop_length=HOP)
    # Slight smoothing: otherwise a beat period between two frames weakens its own
    # peak and favours half time.
    onset = gaussian_filter1d(onset, SMOOTHING_FRAMES)
    onset = onset - onset.mean()
    energy = float(np.dot(onset, onset))
    if energy <= 1e-9:
        return nothing
    frames_per_minute = 60.0 * sample_rate / HOP
    longest = int(np.ceil(frames_per_minute / MIN_BPM))
    shortest = max(1, int(np.floor(frames_per_minute / MAX_BPM)))
    ac = librosa.autocorrelate(onset, max_size=min(len(onset), longest * 4 + 8))
    # Compensate for the shrinking overlap at long lags, then normalise to lag zero.
    ac = ac / (len(onset) - np.arange(len(ac))) / (energy / len(onset))

    lags = np.arange(shortest, min(longest + 1, len(ac) - 1))
    if lags.size == 0:
        return nothing
    peaks = lags[(ac[lags] >= ac[lags - 1]) & (ac[lags] >= ac[lags + 1])]
    if peaks.size == 0:
        return nothing
    bpms = frames_per_minute / peaks
    prior = np.exp(-0.5 * (np.log2(bpms / PRIOR_BPM) / PRIOR_OCTAVES) ** 2)
    best = int(peaks[int(np.argmax(ac[peaks] * prior))])
    if ac[best] < MIN_STRENGTH:
        return nothing

    def measure(lag: int) -> tuple[float, float]:
        precise = _refine(ac, lag)
        # A peak several beats later pins the period down more accurately.
        for multiple in (4, 3, 2):
            if precise * multiple + 3 < len(ac):
                far = _peak_near(ac, precise * multiple, 2)
                if ac[far] >= MIN_STRENGTH:
                    precise = _refine(ac, far) / multiple
                    break
        return frames_per_minute / precise, float(np.clip(ac[lag], 0, 1))

    bpm, strength = measure(best)
    candidates = [{"bpm": round(bpm, 1), "strength": round(strength, 3)}]
    # Half and double time are the usual ambiguities, so always report them.
    for factor in (0.5, 2.0):
        other = bpm * factor
        if MIN_BPM <= other <= MAX_BPM:
            lag = _peak_near(ac, frames_per_minute / other, 2)
            candidates.append(
                {"bpm": round(other, 1), "strength": round(float(np.clip(ac[lag], 0, 1)), 3)}
            )
    return TempoEstimate(round(bpm, 1), candidates)
