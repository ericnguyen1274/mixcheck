"""Runs every analyzer on one file. No web, database or settings code belongs here."""

import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from app.analyzers import key, levels, loader, loudness, spectral, tempo, visualization
from app.analyzers.types import AnalysisOutput
from app.utils import ffmpeg

ANALYZER_VERSION = "1.0.0"
WORKER_THREADS = max(2, min(4, os.cpu_count() or 2))

PARAMETERS = {
    "spectral": {
        "sample_rate_hz": loader.SPECTRAL_RATE,
        "n_fft": spectral.N_FFT,
        "hop_length": spectral.HOP,
        "silence_threshold_dbfs": spectral.SILENCE_DBFS,
        "bands_hz": {name: list(edges) for name, edges in spectral.BANDS_HZ.items()},
    },
    "tempo": {
        "sample_rate_hz": loader.RHYTHM_RATE,
        "hop_length": tempo.HOP,
        "bpm_range": [tempo.MIN_BPM, tempo.MAX_BPM],
        "prior_bpm": tempo.PRIOR_BPM,
    },
    "key": {"sample_rate_hz": loader.RHYTHM_RATE, "profiles": "Krumhansl-Kessler"},
    "loudness": {"engine": "ffmpeg ebur128", "standard": "ITU-R BS.1770"},
}


def _levels(path: Path, file_format: str, info) -> tuple[levels.LevelMeter, float]:
    meter = levels.LevelMeter()
    frames = 0
    for block in ffmpeg.decode_blocks(path, file_format, info.channels):
        meter.add(block)
        frames += len(block)
    if frames == 0:
        raise ffmpeg.MediaError("The file contains no audio")
    return meter, frames / info.sample_rate


def analyze_file(path: Path, file_format: str) -> AnalysisOutput:
    info = ffmpeg.probe(path, file_format)

    # The stages are independent. FFmpeg runs in its own process and NumPy and SciPy
    # release the interpreter lock, so threads use the other CPU cores.
    with ThreadPoolExecutor(max_workers=WORKER_THREADS) as pool:
        level_job = pool.submit(_levels, path, file_format, info)
        report_job = pool.submit(ffmpeg.ebur128_report, path, file_format)

        samples = loader.load_for_spectrum(path, file_format, info.channels)
        spectrum_job = pool.submit(spectral.analyze_spectrum, samples, loader.SPECTRAL_RATE)
        zcr_job = pool.submit(spectral.zero_crossing_rate, samples)
        peaks = visualization.waveform_peaks(samples)
        mono = loader.to_rhythm_mono(samples)
        # A mono downmix far quieter than the channels means they cancel each other.
        channel_energy = float(np.mean(samples**2))
        cancels = (
            info.channels == 2
            and channel_energy > 1e-8
            and float(np.mean(samples.mean(axis=1) ** 2)) < 0.1 * channel_energy
        )
        del samples
        tempo_job = pool.submit(tempo.estimate_tempo, mono, loader.RHYTHM_RATE)
        key_job = pool.submit(key.estimate_key, mono, loader.RHYTHM_RATE)

        meter, duration = level_job.result()
        loud = loudness.parse_report(report_job.result(), duration)
        features = spectrum_job.result()
        zcr = zcr_job.result()
        beat = tempo_job.result()
        tonality = key_job.result()

    warnings = []
    if meter.peak == 0:
        warnings.append("The file is digital silence, so most measurements are unavailable.")
    if meter.peak >= 0.999:
        warnings.append("Some samples are at or above full scale. This may indicate clipping.")
    if loud.integrated_lufs is None and meter.peak > 0:
        warnings.append("Integrated loudness is unavailable: the audio is too short or too quiet.")
    if beat.bpm is None:
        warnings.append("No reliable tempo was found.")
    if tonality.tonic is None:
        warnings.append("No reliable key was found.")
    if cancels:
        warnings.append(
            "The stereo channels largely cancel in mono, which affects tempo and key estimates."
        )
    if info.sample_rate < loader.SPECTRAL_RATE:
        warnings.append("The source sample rate limits high-frequency content.")
    if file_format == "mp3":
        warnings.append("MP3 is lossy: peaks and high frequencies differ from the original.")

    metrics = {
        "rms_amplitude": meter.rms,
        "sample_peak_amplitude": meter.peak,
        "true_peak_dbtp": loud.true_peak_dbtp,
        "integrated_lufs": loud.integrated_lufs,
        "bpm": beat.bpm,
        "bpm_candidates": beat.candidates,
        "key_tonic": tonality.tonic,
        "key_mode": tonality.mode,
        "key_confidence": tonality.confidence,
        "key_candidates": tonality.candidates,
        "spectral_centroid_hz": features.centroid_hz,
        "spectral_bandwidth_hz": features.bandwidth_hz,
        "zero_crossing_rate": zcr,
        "bass_ratio": features.bass_ratio,
        "mid_ratio": features.mid_ratio,
        "treble_ratio": features.treble_ratio,
    }
    artifact = {
        "duration_seconds": duration,
        "waveform_peaks": peaks,
        "frequencies_hz": features.frequencies_hz,
        "spectrum_db": features.spectrum_db,
        "spectrogram_db": features.spectrogram_db,
    }
    return AnalysisOutput(metrics, artifact, PARAMETERS, warnings, ANALYZER_VERSION)
