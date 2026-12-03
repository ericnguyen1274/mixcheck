"""RMS and sample peak, computed block by block at the original sample rate."""

import math

import numpy as np


class LevelMeter:
    def __init__(self) -> None:
        self._sum_squares = 0.0
        self._count = 0
        self._peak = 0.0

    def add(self, block: np.ndarray) -> None:
        if block.size == 0:
            return
        values = block.astype(np.float64)
        self._sum_squares += float(np.sum(values * values))
        self._count += values.size
        self._peak = max(self._peak, float(np.max(np.abs(values))))

    @property
    def rms(self) -> float:
        """Root mean square over all samples of all channels (linear amplitude)."""
        return math.sqrt(self._sum_squares / self._count) if self._count else 0.0

    @property
    def peak(self) -> float:
        return self._peak
