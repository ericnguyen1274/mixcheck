"""Safe wrappers around the ffmpeg and ffprobe command line tools.

Every call forces the input format, allows local files only, uses no shell and has a
time limit, because uploaded media is untrusted.
"""

import json
import subprocess
import tempfile
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

import numpy as np

FORMATS = ("mp3", "wav", "flac")
BLOCK_FRAMES = 65536
DEFAULT_TIMEOUT = 180.0


class MediaError(Exception):
    """The file could not be read as the expected audio format."""


@dataclass(frozen=True)
class MediaInfo:
    codec: str
    sample_rate: int
    channels: int
    declared_duration: float | None


def _input_args(path: Path, file_format: str) -> list[str]:
    if file_format not in FORMATS:
        raise MediaError("Unsupported format")
    return ["-protocol_whitelist", "file,pipe", "-f", file_format, "-i", str(Path(path).resolve())]


def probe(path: Path, file_format: str) -> MediaInfo:
    command = [
        "ffprobe",
        "-v",
        "error",
        *_input_args(path, file_format),
        "-select_streams",
        "a:0",
        "-show_entries",
        "stream=codec_name,sample_rate,channels:format=duration",
        "-of",
        "json",
    ]
    try:
        done = subprocess.run(command, capture_output=True, timeout=30, check=True)  # noqa: S603
        data = json.loads(done.stdout)
        stream = data["streams"][0]
        duration = data.get("format", {}).get("duration")
        return MediaInfo(
            codec=stream["codec_name"],
            sample_rate=int(stream["sample_rate"]),
            channels=int(stream["channels"]),
            declared_duration=float(duration) if duration not in (None, "N/A") else None,
        )
    except (subprocess.SubprocessError, ValueError, KeyError, IndexError) as exc:
        raise MediaError("The file could not be read as audio") from exc


@dataclass
class DecodeLog:
    error_lines: int = 0


@contextmanager
def _process(command: list[str], timeout: float):
    with tempfile.TemporaryFile() as errors:
        process = subprocess.Popen(  # noqa: S603
            command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=errors
        )
        timer = threading.Timer(timeout, process.kill)
        timer.start()
        try:
            yield process, errors
        finally:
            timer.cancel()
            if process.poll() is None:
                process.kill()
            process.wait()
            if process.stdout:
                process.stdout.close()


def decode_blocks(
    path: Path,
    file_format: str,
    channels: int,
    *,
    sample_rate: int | None = None,
    strict: bool = False,
    log: DecodeLog | None = None,
    timeout: float = DEFAULT_TIMEOUT,
) -> Iterator[np.ndarray]:
    """Yield float32 blocks shaped (frames, channels). `strict` fails on any decode error."""
    command = ["ffmpeg", "-nostdin", "-v", "error"]
    if strict:
        command.append("-xerror")
    command += [*_input_args(path, file_format), "-map", "0:a:0", "-ac", str(channels)]
    if sample_rate:
        command += ["-ar", str(sample_rate)]
    command += ["-f", "f32le", "-acodec", "pcm_f32le", "pipe:1"]
    frame_bytes = 4 * channels
    with _process(command, timeout) as (process, errors):
        while chunk := process.stdout.read(BLOCK_FRAMES * frame_bytes):
            usable = len(chunk) - len(chunk) % frame_bytes
            if usable:
                block = np.frombuffer(chunk[:usable], dtype="<f4").reshape(-1, channels)
                # Corrupt float files can contain NaN or infinity.
                if not np.isfinite(block).all():
                    raise MediaError("The audio contains invalid sample values")
                yield block
        code = process.wait()
        errors.seek(0)
        error_lines = sum(1 for _ in errors)
        if log is not None:
            log.error_lines = error_lines
        if code != 0 or (strict and error_lines):
            raise MediaError("The audio could not be decoded completely")


def decode(path: Path, file_format: str, channels: int, sample_rate: int) -> np.ndarray:
    """Decode a whole file into memory. Callers must have limited its duration."""
    blocks = list(decode_blocks(path, file_format, channels, sample_rate=sample_rate))
    if not blocks:
        raise MediaError("The file contains no audio")
    return np.concatenate(blocks)


def ebur128_report(path: Path, file_format: str, timeout: float = DEFAULT_TIMEOUT) -> str:
    command = [
        "ffmpeg",
        "-nostdin",
        "-hide_banner",
        "-nostats",
        *_input_args(path, file_format),
        "-map",
        "0:a:0",
        "-af",
        "ebur128=peak=true:framelog=verbose",
        "-f",
        "null",
        "-",
    ]
    try:
        done = subprocess.run(command, capture_output=True, timeout=timeout, check=True)  # noqa: S603
    except subprocess.SubprocessError as exc:
        raise MediaError("Loudness measurement failed") from exc
    return done.stderr.decode("utf-8", errors="replace")
