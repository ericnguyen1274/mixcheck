"""Parses the summary printed by FFmpeg's ebur128 filter (ITU-R BS.1770 / EBU R128)."""

import re

from app.analyzers.types import Loudness

# The gating's absolute threshold. A reading at it means nothing passed the gate.
ABSOLUTE_GATE_LUFS = -70.0
MINIMUM_SECONDS = 0.4
NUMBER = r"(-?(?:\d+(?:\.\d+)?|inf)|nan)"


def parse_report(report: str, duration_seconds: float) -> Loudness:
    start = report.rfind("Summary:")
    if start < 0:
        raise ValueError("No loudness summary found")
    summary = report[start:]

    def find(pattern: str) -> float | None:
        match = re.search(pattern, summary)
        if not match or match.group(1) in ("inf", "-inf", "nan"):
            return None
        return float(match.group(1))

    integrated = find(rf"\bI:\s+{NUMBER} LUFS")
    true_peak = find(rf"True peak:\s+Peak:\s+{NUMBER} dBFS")
    if integrated is not None and (
        duration_seconds < MINIMUM_SECONDS or integrated <= ABSOLUTE_GATE_LUFS
    ):
        integrated = None
    return Loudness(integrated, true_peak)
