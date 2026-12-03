"""Compiles the numba functions the analyzers use, so the first real job is not slow.

Run while building the container image: python -m app.analyzers.warmup
"""

import numpy as np

from app.analyzers import key, loader, spectral, tempo


def main() -> None:
    rate = loader.SPECTRAL_RATE
    time = np.arange(8 * rate) / rate
    tone = 0.3 * np.sin(2 * np.pi * 440 * time)
    tone[:: rate // 2] = 0.9  # a click twice a second
    samples = np.stack([tone, tone], axis=1).astype(np.float32)
    spectral.analyze_spectrum(samples, rate)
    spectral.zero_crossing_rate(samples)
    mono = loader.to_rhythm_mono(samples)
    tempo.estimate_tempo(mono, loader.RHYTHM_RATE)
    key.estimate_key(mono, loader.RHYTHM_RATE)


if __name__ == "__main__":
    main()
