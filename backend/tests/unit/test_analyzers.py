"""Analyzer tests on synthetic signals whose correct values are known."""

import math

import numpy as np
import pytest

from app.analyzers import key, levels, loader, loudness, spectral, tempo, visualization
from app.analyzers.pipeline import analyze_file
from tests.fixtures import generate as g

RATE = g.RATE


def stereo(mono):
    return np.stack([mono, mono], axis=1).astype(np.float32)


def test_sine_levels():
    meter = levels.LevelMeter()
    signal = stereo(g.sine(1000, 1.0, 0.5))
    for block in np.array_split(signal, 7):
        meter.add(block)
    assert meter.peak == pytest.approx(0.5, abs=1e-4)
    assert meter.rms == pytest.approx(0.5 / math.sqrt(2), abs=1e-4)


def test_empty_meter():
    meter = levels.LevelMeter()
    assert (meter.rms, meter.peak) == (0.0, 0.0)


@pytest.mark.parametrize("frequency", [100, 1000, 8000])
def test_sine_centroid_and_band(frequency):
    result = spectral.analyze_spectrum(stereo(g.sine(frequency, 2.0)), RATE)
    assert result.centroid_hz == pytest.approx(frequency, rel=0.02)
    assert result.bandwidth_hz < 50
    shares = [result.bass_ratio, result.mid_ratio, result.treble_ratio]
    assert shares[{100: 0, 1000: 1, 8000: 2}[frequency]] > 0.999
    assert sum(shares) == pytest.approx(1)


def test_two_tones_split_power_between_bands():
    mix = g.sine(100, 2.0, 0.4) + g.sine(1000, 2.0, 0.4)
    result = spectral.analyze_spectrum(stereo(mix), RATE)
    assert result.bass_ratio == pytest.approx(0.5, abs=0.01)
    assert result.centroid_hz == pytest.approx(550, rel=0.02)


def test_out_of_phase_stereo_is_not_cancelled():
    tone = g.sine(1000, 2.0)
    result = spectral.analyze_spectrum(np.stack([tone, -tone], axis=1).astype(np.float32), RATE)
    assert result.centroid_hz == pytest.approx(1000, rel=0.02)


def test_silence_has_no_spectral_values():
    result = spectral.analyze_spectrum(stereo(g.silence(1.0)), RATE)
    assert result.centroid_hz is None
    assert result.bass_ratio is None
    assert max(result.spectrum_db) == spectral.FLOOR_DB


def test_short_signal_and_display_shapes():
    result = spectral.analyze_spectrum(stereo(g.sine(440, 0.01)), RATE)
    assert len(result.spectrum_db) == len(result.frequencies_hz) == spectral.DISPLAY_BINS
    assert len(result.spectrogram_db) == 1


def test_spectrogram_follows_time():
    signal = np.concatenate([g.silence(2.0), g.sine(1000, 2.0)])
    grid = np.array(spectral.analyze_spectrum(stereo(signal), RATE).spectrogram_db)
    assert grid.shape[0] <= spectral.MAX_COLUMNS
    assert grid[: len(grid) // 3].max() < grid[-len(grid) // 3 :].max() - 40


def test_zero_crossing_rate():
    assert spectral.zero_crossing_rate(stereo(g.sine(1000, 1.0))) == pytest.approx(
        2000 / RATE, rel=0.01
    )
    assert spectral.zero_crossing_rate(stereo(g.silence(1.0))) == 0
    assert spectral.zero_crossing_rate(stereo(g.noise(1.0))) == pytest.approx(0.5, abs=0.02)


@pytest.mark.parametrize("bpm", [75, 92, 120, 140, 160])
def test_click_track_tempo(bpm):
    mono = loader.to_rhythm_mono(stereo(g.click_track(bpm, 20)))
    result = tempo.estimate_tempo(mono, loader.RHYTHM_RATE)
    assert result.bpm == pytest.approx(bpm, rel=0.015)
    assert result.candidates[0]["bpm"] == result.bpm


@pytest.mark.parametrize("signal", [g.silence(10), g.click_track(120, 2)], ids=["silent", "short"])
def test_tempo_unavailable(signal):
    mono = loader.to_rhythm_mono(stereo(signal))
    assert tempo.estimate_tempo(mono, loader.RHYTHM_RATE).bpm is None


@pytest.mark.parametrize(
    ("midi", "minor", "tonic"), [(60, False, 0), (57, True, 9), (55, False, 7), (54, True, 6)]
)
def test_key_of_chord_progression(midi, minor, tonic):
    mono = loader.to_rhythm_mono(stereo(g.progression(midi, minor)))
    result = key.estimate_key(mono, loader.RHYTHM_RATE)
    assert (result.tonic, result.mode) == (tonic, "minor" if minor else "major")
    assert 0 <= result.confidence <= 1
    assert len(result.candidates) == 3


@pytest.mark.parametrize("signal", [g.silence(5), g.noise(8)], ids=["silent", "noise"])
def test_key_unavailable(signal):
    mono = loader.to_rhythm_mono(stereo(signal))
    assert key.estimate_key(mono, loader.RHYTHM_RATE).tonic is None


def test_waveform_peaks():
    signal = stereo(np.concatenate([g.silence(1.0), g.sine(100, 1.0, 0.8)]))
    peaks = visualization.waveform_peaks(signal, buckets=10)
    assert peaks[:5] == [0.0] * 5
    assert peaks[5:] == pytest.approx([0.8] * 5, abs=0.001)


REPORT = """[Parsed_ebur128_0 @ 0x1] Summary:

  Integrated loudness:
    I:         {i} LUFS
    Threshold: -33.0 LUFS

  Loudness range:
    LRA:         0.0 LU

  True peak:
    Peak:       {peak} dBFS
"""


@pytest.mark.parametrize(
    ("integrated", "peak", "duration", "expected"),
    [
        ("-14.2", "-0.3", 10, (-14.2, -0.3)),
        ("-70.0", "-inf", 10, (None, None)),
        ("-20.0", "1.2", 0.2, (None, 1.2)),
    ],
)
def test_loudness_report(integrated, peak, duration, expected):
    result = loudness.parse_report(REPORT.format(i=integrated, peak=peak), duration)
    assert (result.integrated_lufs, result.true_peak_dbtp) == expected


def test_loudness_report_without_summary():
    with pytest.raises(ValueError):
        loudness.parse_report("nothing", 1)


def test_reference_loudness(tmp_path):
    """EBU Tech 3341 case 1: a stereo 1 kHz sine at -23 dBFS reads -23 LUFS."""
    tone = g.sine(1000, 20, 10 ** (-23 / 20), rate=48_000)
    path = g.write(tmp_path / "ref.wav", stereo(tone), 48_000)
    metrics = analyze_file(path, "wav").metrics
    assert metrics["integrated_lufs"] == pytest.approx(-23.0, abs=0.1)
    assert metrics["true_peak_dbtp"] == pytest.approx(-23.0, abs=0.3)


@pytest.mark.parametrize("file_format", ["wav", "flac", "mp3"])
def test_pipeline_on_each_format(tmp_path, file_format):
    path = g.write(tmp_path / f"song.{file_format}", g.demo_song(120, 57, True, 16))
    output = analyze_file(path, file_format)
    assert output.metrics["bpm"] == pytest.approx(120, rel=0.02)
    assert (output.metrics["key_tonic"], output.metrics["key_mode"]) == (9, "minor")
    assert output.artifact["duration_seconds"] == pytest.approx(16, abs=0.1)
    assert len(output.artifact["waveform_peaks"]) == visualization.PEAK_BUCKETS


def test_pipeline_on_silence(tmp_path):
    output = analyze_file(g.write(tmp_path / "s.wav", g.silence(6)), "wav")
    for name in ("integrated_lufs", "true_peak_dbtp", "bpm", "key_tonic", "spectral_centroid_hz"):
        assert output.metrics[name] is None, name
    assert output.metrics["rms_amplitude"] == 0
    assert output.warnings
