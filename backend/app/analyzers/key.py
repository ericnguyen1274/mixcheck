"""Key estimate: average chroma correlated with Krumhansl-Kessler key profiles."""

import librosa
import numpy as np

from app.analyzers.types import KeyEstimate

PITCHES = ("C", "C♯", "D", "E♭", "E", "F", "F♯", "G", "A♭", "A", "B♭", "B")
PROFILES = {
    "major": np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88]),
    "minor": np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17]),
}
SILENCE_RMS = 1e-3
MIN_SECONDS = 2.0
MIN_CORRELATION = 0.5
# Variation across pitch classes below this means no tonal centre (for example noise).
MIN_CHROMA_VARIATION = 0.15
# A lead of this size over the runner-up counts as full heuristic confidence.
FULL_MARGIN = 0.2


def rank_keys(chroma: np.ndarray) -> list[tuple[float, int, str]]:
    """Return (correlation, tonic, mode) for all 24 keys, best first."""
    scores = [
        (float(np.corrcoef(chroma, np.roll(profile, tonic))[0, 1]), tonic, mode)
        for mode, profile in PROFILES.items()
        for tonic in range(12)
    ]
    return sorted(scores, reverse=True)


def estimate_key(mono: np.ndarray, sample_rate: int) -> KeyEstimate:
    nothing = KeyEstimate(None, None, None, [])
    if len(mono) < MIN_SECONDS * sample_rate or np.sqrt(np.mean(mono**2)) < SILENCE_RMS:
        return nothing
    # Percussion smears pitch information, so use the harmonic-friendly CQT chroma
    # without per-frame normalisation: louder frames count for more.
    chroma = librosa.feature.chroma_cqt(y=mono, sr=sample_rate, norm=None)
    average = chroma.mean(axis=1)
    if average.mean() <= 0 or average.std() / average.mean() < MIN_CHROMA_VARIATION:
        return nothing
    ranked = rank_keys(average)
    best, runner_up = ranked[0], ranked[1]
    if best[0] < MIN_CORRELATION:
        return nothing
    margin = float(np.clip((best[0] - runner_up[0]) / FULL_MARGIN, 0, 1))
    confidence = margin * float(np.clip(best[0], 0, 1))
    candidates = [
        {"tonic": tonic, "mode": mode, "name": f"{PITCHES[tonic]} {mode}", "score": round(score, 3)}
        for score, tonic, mode in ranked[:3]
    ]
    return KeyEstimate(best[1], best[2], round(confidence, 3), candidates)
