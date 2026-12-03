"""Spectral features from a short-time Fourier transform.

Power is computed per channel and then averaged, so out-of-phase stereo content is not
cancelled. Frames are processed in batches to keep memory bounded.
"""

import numpy as np
from scipy.signal import get_window

from app.analyzers.types import SpectralFeatures

N_FFT = 4096
HOP = 1024
BATCH = 256
SILENCE_DBFS = -60.0
BANDS_HZ = {"bass": (20.0, 250.0), "mid": (250.0, 4000.0), "treble": (4000.0, 20000.0)}
DISPLAY_BINS = 96
MAX_COLUMNS = 600
FLOOR_DB = -90.0


def _display_bands(frequencies: np.ndarray) -> tuple[list[np.ndarray], np.ndarray]:
    """Log-spaced bands from 20 Hz to 20 kHz, each containing at least one FFT bin."""
    top = min(20000.0, frequencies[-1])
    edges = np.geomspace(20.0, top, DISPLAY_BINS + 1)
    centres = np.sqrt(edges[:-1] * edges[1:])
    groups = []
    for low, high, centre in zip(edges[:-1], edges[1:], centres, strict=True):
        inside = np.flatnonzero((frequencies >= low) & (frequencies < high))
        if inside.size == 0:  # narrow low band: use the nearest bin
            inside = np.array([int(np.argmin(np.abs(frequencies - centre)))])
        groups.append(inside)
    return groups, centres


def analyze_spectrum(samples: np.ndarray, sample_rate: int) -> SpectralFeatures:
    """`samples` is float audio shaped (frames, channels)."""
    if samples.ndim == 1:
        samples = samples[:, None]
    if len(samples) < N_FFT:
        padding = np.zeros((N_FFT - len(samples), samples.shape[1]), samples.dtype)
        samples = np.concatenate([samples, padding])

    window = get_window("hann", N_FFT).astype(np.float32)
    frequencies = np.fft.rfftfreq(N_FFT, 1 / sample_rate)
    groups, centres = _display_bands(frequencies)
    frame_count = 1 + (len(samples) - N_FFT) // HOP
    columns = min(MAX_COLUMNS, frame_count)

    band_masks = {
        name: (frequencies >= low) & (frequencies < high) for name, (low, high) in BANDS_HZ.items()
    }
    band_power = dict.fromkeys(BANDS_HZ, 0.0)
    total_power = np.zeros(frequencies.size)
    column_power = np.zeros((columns, DISPLAY_BINS))
    column_frames = np.zeros(columns)
    centroid_sum = bandwidth_sum = 0.0
    voiced_count = 0
    silence_power = 10 ** (SILENCE_DBFS / 10)

    for first in range(0, frame_count, BATCH):
        indices = np.arange(first, min(first + BATCH, frame_count))
        offsets = indices[:, None] * HOP + np.arange(N_FFT)
        frames = samples[offsets]  # (batch, N_FFT, channels)
        mean_square = np.mean(frames.astype(np.float64) ** 2, axis=(1, 2))
        spectra = np.fft.rfft(frames * window[None, :, None], axis=1)
        power = np.mean(np.abs(spectra) ** 2, axis=2)  # (batch, bins)
        total_power += power.sum(axis=0)

        column = indices * columns // frame_count
        grouped = np.stack([power[:, group].mean(axis=1) for group in groups], axis=1)
        np.add.at(column_power, column, grouped)
        np.add.at(column_frames, column, 1)

        voiced = power[(mean_square > silence_power)]
        sums = voiced.sum(axis=1)
        voiced, sums = voiced[sums > 0], sums[sums > 0]
        if sums.size:
            centroid = voiced @ frequencies / sums
            spread = np.sum(voiced * (frequencies[None, :] - centroid[:, None]) ** 2, axis=1)
            centroid_sum += float(centroid.sum())
            bandwidth_sum += float(np.sqrt(spread / sums).sum())
            voiced_count += sums.size
            for name, mask in band_masks.items():
                band_power[name] += float(voiced[:, mask].sum())

    # dB relative to a full-scale sine's peak bin.
    reference = (window.sum() / 2) ** 2

    def decibels(power: np.ndarray) -> np.ndarray:
        return np.clip(10 * np.log10(power / reference + 1e-20), FLOOR_DB, 0)

    average = total_power / frame_count
    spectrum_db = decibels(np.array([average[group].mean() for group in groups]))
    grid_db = decibels(column_power / column_frames[:, None])

    in_bands = sum(band_power.values())
    measurable = voiced_count > 0
    ratios = {
        name: (value / in_bands if in_bands > 0 else None) for name, value in band_power.items()
    }
    return SpectralFeatures(
        centroid_hz=centroid_sum / voiced_count if measurable else None,
        bandwidth_hz=bandwidth_sum / voiced_count if measurable else None,
        bass_ratio=ratios["bass"],
        mid_ratio=ratios["mid"],
        treble_ratio=ratios["treble"],
        frequencies_hz=[round(float(f), 1) for f in centres],
        spectrum_db=[round(float(v), 2) for v in spectrum_db],
        spectrogram_db=np.rint(grid_db).astype(int).tolist(),
    )


def zero_crossing_rate(samples: np.ndarray) -> float:
    """Fraction of adjacent sample pairs that change sign, averaged over channels."""
    if len(samples) < 2:
        return 0.0
    negative = np.signbit(samples) & (samples != 0)
    return float(np.mean(negative[1:] != negative[:-1]))
