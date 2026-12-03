import numpy as np

PEAK_BUCKETS = 1200


def waveform_peaks(samples: np.ndarray, buckets: int = PEAK_BUCKETS) -> list[float]:
    """Largest absolute value across channels in each of up to `buckets` time slices."""
    if len(samples) == 0:
        return []
    envelope = np.abs(samples).max(axis=1) if samples.ndim == 2 else np.abs(samples)
    count = min(buckets, len(envelope))
    edges = np.linspace(0, len(envelope), count + 1).astype(int)
    peaks = np.maximum.reduceat(envelope, edges[:-1])
    return [round(float(value), 4) for value in peaks]
