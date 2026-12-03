"""End-to-end check of a running stack: register, upload, analyze, play and delete.

Usage: python scripts/smoke_test.py [BASE_URL]    (default http://localhost:8080)

Only the standard library is used. The test tone is generated here.
"""

import io
import json
import math
import struct
import sys
import time
import urllib.error
import urllib.request
import uuid
import wave

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8080").rstrip("/")
API = f"{BASE}/api/v1"


def call(method, url, token=None, body=None, headers=None):
    headers = dict(headers or {})
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if isinstance(body, dict):
        body = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            data = response.read()
            is_json = response.headers.get_content_type() == "application/json"
            return response.status, json.loads(data) if is_json else data
    except urllib.error.HTTPError as error:
        raise SystemExit(
            f"{method} {url.split('?')[0]} -> {error.code}: {error.read()[:300]}"
        ) from None


def tone(seconds=4, rate=44_100):
    """A 440 Hz sine at half of full scale."""
    output = io.BytesIO()
    with wave.open(output, "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(rate)
        samples = (
            int(16_384 * math.sin(2 * math.pi * 440 * i / rate)) for i in range(seconds * rate)
        )
        file.writeframes(b"".join(struct.pack("<h", sample) for sample in samples))
    return output.getvalue()


def main():
    _, page = call("GET", f"{BASE}/")
    assert b"MixCheck" in page, "web page not served"

    email = f"smoke-{uuid.uuid4().hex[:10]}@example.com"
    password = uuid.uuid4().hex
    account = {"email": email, "password": password, "display_name": "Smoke test"}
    call("POST", f"{API}/auth/register", body=account)
    _, login = call("POST", f"{API}/auth/login", body={"email": email, "password": password})
    token = login["access_token"]

    boundary = uuid.uuid4().hex
    body = (
        (
            f'--{boundary}\r\nContent-Disposition: form-data; name="file"; '
            f'filename="tone.wav"\r\nContent-Type: audio/wav\r\n\r\n'
        ).encode()
        + tone()
        + f"\r\n--{boundary}--\r\n".encode()
    )
    content_type = {"Content-Type": f"multipart/form-data; boundary={boundary}"}
    _, track = call("POST", f"{API}/tracks", token, body, content_type)

    _, job = call("POST", f"{API}/tracks/{track['id']}/analyses", token)
    deadline = time.monotonic() + 180
    while job["status"] in ("queued", "running"):
        assert time.monotonic() < deadline, "analysis did not finish; is the worker running?"
        time.sleep(1)
        _, job = call("GET", f"{API}/analyses/{job['id']}", token)
    assert job["status"] == "succeeded", job

    _, result = call("GET", f"{API}/analyses/{job['id']}/result", token)
    # A sine at amplitude 0.5 peaks at -6.02 dBFS and has an RMS level of -9.03 dBFS.
    assert abs(result["sample_peak_dbfs"] + 6.02) < 0.1, result["sample_peak_dbfs"]
    assert abs(result["rms_dbfs"] + 9.03) < 0.1, result["rms_dbfs"]
    assert abs(result["spectral_centroid_hz"] - 440) < 15, result["spectral_centroid_hz"]

    _, playback = call("POST", f"{API}/tracks/{track['id']}/playback-url", token)
    status, chunk = call("GET", BASE + playback["url"], headers={"Range": "bytes=0-3"})
    assert (status, chunk) == (206, b"RIFF"), (status, chunk)

    status, _ = call("DELETE", f"{API}/tracks/{track['id']}", token)
    assert status == 204
    print("Smoke test passed.")


if __name__ == "__main__":
    main()
