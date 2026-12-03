"""End-to-end API behaviour against real PostgreSQL, storage and FFmpeg."""

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import create_app
from app.services import analyses
from app.workers.cleanup import remove_orphans
from tests.integration.conftest import Api

pytestmark = pytest.mark.integration


def error(response, status, code):
    assert response.status_code == status, response.text
    assert response.json()["error"]["code"] == code


def stored_files(settings):
    return sorted(p for p in settings.storage_dir.rglob("*") if p.is_file())


def analyzed(api, worker, audio, name="a.wav"):
    track = api.upload(name, audio[name]).json()
    job = api.post(f"/tracks/{track['id']}/analyses").json()
    assert worker.run_once()
    return track, job


# Accounts ------------------------------------------------------------------------------


def test_register_login_profile(client, alice):
    me = alice.get("/users/me").json()
    assert me["email"] == "alice@example.com"
    assert "password" not in str(me)
    updated = alice.request("PATCH", "/users/me", json={"display_name": " New "})
    assert updated.json()["display_name"] == "New"


def test_duplicate_email_is_case_insensitive(client, alice):
    body = {"email": " ALICE@example.com", "password": "x" * 12, "display_name": "A"}
    error(client.post("/api/v1/auth/register", json=body), 409, "email_taken")


@pytest.mark.parametrize(
    "change",
    [
        {"email": "nope"},
        {"password": "short"},
        {"display_name": "  "},
        {"display_name": "a\u0000b"},
        {"is_admin": True},
    ],
)
def test_registration_validation(client, change):
    body = {"email": "a@example.com", "password": "x" * 12, "display_name": "A"} | change
    error(client.post("/api/v1/auth/register", json=body), 422, "validation_error")


@pytest.mark.parametrize("email", ["alice@example.com", "ghost@example.com", "a\u0000@b.co"])
def test_bad_login(client, alice, email):
    response = client.post("/api/v1/auth/login", json={"email": email, "password": "wrong"})
    error(response, 401, "invalid_credentials")


@pytest.mark.parametrize("header", [None, "Bearer junk", "Basic abc"])
def test_protected_endpoints_require_a_token(client, header):
    headers = {"Authorization": header} if header else {}
    for path in ("/users/me", "/tracks", "/analyses", "/comparisons"):
        error(client.get(f"/api/v1{path}", headers=headers), 401, "unauthorized")


def test_password_change_invalidates_tokens(alice):
    wrong = {"current_password": "nope", "new_password": "another long password"}
    error(alice.request("PUT", "/users/me/password", json=wrong), 422, "wrong_password")
    right = wrong | {"current_password": alice.password}
    assert alice.request("PUT", "/users/me/password", json=right).status_code == 204
    error(alice.get("/users/me"), 401, "unauthorized")
    alice.password = "another long password"
    alice.login()
    assert alice.get("/users/me").status_code == 200


def test_rate_limit(settings):
    limited = settings.model_copy(update={"auth_attempts_per_minute": 3})
    with TestClient(create_app(limited)) as client:
        body = {"email": "a@example.com", "password": "x"}
        codes = [client.post("/api/v1/auth/login", json=body).status_code for _ in range(5)]
    assert codes == [401, 401, 401, 429, 429]


# Uploads -------------------------------------------------------------------------------


@pytest.mark.parametrize("name", ["a.wav", "b.flac", "c.mp3"])
def test_upload_each_format(alice, audio, settings, name):
    response = alice.upload(name, audio[name], title="My song")
    assert response.status_code == 201, response.text
    track = response.json()
    assert track["file_format"] == name.split(".")[1]
    assert track["channel_count"] == 2
    assert track["title"] == "My song"
    assert "storage_key" not in track
    assert [p.stem for p in stored_files(settings)] == [track["id"]]


def test_client_filename_is_only_text(alice, audio, settings):
    track = alice.upload("../../etc/evil.wav", audio["a.wav"]).json()
    assert track["original_filename"] == "evil.wav"
    assert stored_files(settings)[0].is_relative_to(settings.storage_dir)


@pytest.mark.parametrize(
    ("name", "data", "status", "code"),
    [
        ("x.ogg", b"OggS" + b"0" * 100, 415, "unsupported_format"),
        ("x.wav", b"hello world" * 10, 415, "unsupported_format"),
        ("x.wav", b"", 422, "empty_file"),
        ("x.wav", b"RIFF\x00\x00\x00\x00WAVE" + b"\x01" * 500, 422, "corrupt_audio"),
    ],
)
def test_rejected_uploads_leave_nothing(alice, settings, name, data, status, code):
    error(alice.upload(name, data), status, code)
    assert alice.get("/tracks").json()["total"] == 0
    assert stored_files(settings) == []


def test_upload_needs_a_file_and_a_token(client, alice):
    error(alice.post("/tracks", data={"title": "x"}), 422, "missing_file")
    error(client.post("/api/v1/tracks", files={"file": ("a.wav", b"1")}), 401, "unauthorized")


@pytest.mark.parametrize(
    ("setting", "code"),
    [("max_upload_bytes", "file_too_large"), ("user_quota_bytes", "quota_exceeded")],
)
def test_size_limits(settings, audio, setting, code):
    small = settings.model_copy(update={setting: 100_000})
    with TestClient(create_app(small)) as client:
        error(Api(client, "s@example.com").upload("a.wav", audio["a.wav"]), 413, code)
    assert stored_files(settings) == []


def test_chunked_oversized_body_is_stopped(settings):
    small = settings.model_copy(update={"max_upload_bytes": 10_000})
    with TestClient(create_app(small)) as client:
        api = Api(client, "s@example.com")
        headers = api.headers | {"Content-Type": "multipart/form-data; boundary=x"}

        def body():
            yield b'--x\r\nContent-Disposition: form-data; name="file"; filename="a.wav"\r\n\r\n'
            for _ in range(100):
                yield b"0" * 4096

        response = client.post("/api/v1/tracks", content=body(), headers=headers)
    assert response.status_code == 413


def test_pagination(alice, audio):
    ids = [alice.upload("a.wav", audio["a.wav"], title=f"t{i}").json()["id"] for i in range(3)]
    page = alice.get("/tracks?limit=2&offset=2").json()
    assert (page["total"], page["limit"], page["offset"]) == (3, 2, 2)
    assert [t["id"] for t in page["items"]] == [ids[0]]
    for query in ("limit=0", "limit=101", "offset=-1"):
        error(alice.get(f"/tracks?{query}"), 422, "validation_error")


def test_playback_supports_ranges(client, alice, audio):
    track = alice.upload("a.wav", audio["a.wav"]).json()
    url = alice.post(f"/tracks/{track['id']}/playback-url").json()["url"]
    full = client.get(url)
    assert full.content == audio["a.wav"]
    assert full.headers["content-type"] == "audio/wav"
    part = client.get(url, headers={"Range": "bytes=10-19"})
    assert part.status_code == 206
    assert part.content == audio["a.wav"][10:20]
    # The token works for this track only, and is not an access token.
    token = url.split("token=")[1]
    other = alice.upload("a.wav", audio["a.wav"]).json()
    error(client.get(f"/api/v1/tracks/{other['id']}/audio?token={token}"), 404, "not_found")
    bearer = {"Authorization": f"Bearer {token}"}
    error(client.get("/api/v1/users/me", headers=bearer), 401, "unauthorized")


# Analysis ------------------------------------------------------------------------------


def test_analysis_flow(alice, audio, worker):
    track = alice.upload("a.wav", audio["a.wav"]).json()
    started = alice.post(f"/tracks/{track['id']}/analyses")
    assert started.status_code == 202
    job = started.json()
    assert job["status"] == "queued"
    error(alice.post(f"/tracks/{track['id']}/analyses"), 409, "analysis_already_active")
    error(alice.get(f"/analyses/{job['id']}/result"), 409, "result_not_ready")

    assert worker.run_once()
    assert not worker.run_once()
    assert alice.get(f"/analyses/{job['id']}").json()["status"] == "succeeded"

    result = alice.get(f"/analyses/{job['id']}/result").json()
    assert result["bpm"] == pytest.approx(120, rel=0.02)
    assert result["key"] == "A minor"
    assert result["integrated_lufs"] < 0
    assert result["sample_peak_dbfs"] >= result["rms_dbfs"]
    assert result["bass_ratio"] + result["mid_ratio"] + result["treble_ratio"] == pytest.approx(1)
    assert "artifact_storage_key" not in result

    chart = alice.get(f"/analyses/{job['id']}/visualization").json()
    assert len(chart["waveform_peaks"]) == 1200
    assert len(chart["spectrogram_db"][0]) == len(chart["frequencies_hz"])

    listed = alice.get("/tracks").json()["items"][0]
    assert listed["latest_job"]["status"] == "succeeded"
    assert listed["latest_result"]["key"] == "A minor"
    stats = alice.get("/users/me/stats").json()
    assert (stats["track_count"], stats["analyzed_track_count"]) == (1, 1)


def test_reanalysis_keeps_history(alice, audio, worker):
    track, first = analyzed(alice, worker, audio)
    second = alice.post(f"/tracks/{track['id']}/analyses").json()
    worker.run_once()
    history = alice.get(f"/analyses?track_id={track['id']}&status=succeeded").json()
    assert [item["id"] for item in history["items"]] == [second["id"], first["id"]]
    assert history["items"][0]["summary"]["bpm"]
    assert alice.get(f"/analyses/{first['id']}/result").status_code == 200
    error(alice.get("/analyses?status=bogus"), 422, "validation_error")


def test_missing_file_fails_the_job(alice, audio, worker, settings):
    track = alice.upload("a.wav", audio["a.wav"]).json()
    job = alice.post(f"/tracks/{track['id']}/analyses").json()
    stored_files(settings)[0].unlink()
    worker.run_once()
    status = alice.get(f"/analyses/{job['id']}").json()
    assert (status["status"], status["error_code"]) == ("failed", "file_missing")
    error(alice.get(f"/analyses/{job['id']}/result"), 409, "analysis_failed")


@pytest.mark.parametrize(("content", "code"), [(b"junk" * 100, "decode_failed")])
def test_damaged_file_fails_the_job(alice, audio, worker, settings, content, code):
    track = alice.upload("a.wav", audio["a.wav"]).json()
    job = alice.post(f"/tracks/{track['id']}/analyses").json()
    stored_files(settings)[0].write_bytes(content)
    worker.run_once()
    assert alice.get(f"/analyses/{job['id']}").json()["error_code"] == code


def slow_analysis(path, file_format):
    import time

    time.sleep(30)


def crashing_analysis(path, file_format):
    import os

    os._exit(3)


@pytest.mark.parametrize(
    ("analyze", "code"), [(slow_analysis, "timeout"), (crashing_analysis, "worker_crashed")]
)
def test_hangs_and_crashes_are_contained(alice, audio, worker, analyze, code):
    track = alice.upload("a.wav", audio["a.wav"]).json()
    job = alice.post(f"/tracks/{track['id']}/analyses").json()
    worker.analyze = analyze
    worker.settings = worker.settings.model_copy(update={"job_timeout_seconds": 3})
    worker.run_once()
    assert alice.get(f"/analyses/{job['id']}").json()["error_code"] == code


def make_stale(sessions):
    with sessions() as session:
        session.execute(text("UPDATE analysis_jobs SET heartbeat_at = now() - interval '1 hour'"))
        session.commit()


def test_stale_jobs_are_retried_then_failed(alice, audio, sessions):
    track = alice.upload("a.wav", audio["a.wav"]).json()
    job = alice.post(f"/tracks/{track['id']}/analyses").json()
    for attempt in (1, 2, 3):
        with sessions() as session:
            assert analyses.claim(session)[1] == attempt
        make_stale(sessions)
        with sessions() as session:
            assert analyses.recover_stale(session, 60, 3) == 1
    status = alice.get(f"/analyses/{job['id']}").json()
    assert (status["status"], status["error_code"]) == ("failed", "worker_lost")


def test_superseded_worker_cannot_save(alice, audio, worker, sessions, settings):
    track = alice.upload("a.wav", audio["a.wav"]).json()
    alice.post(f"/tracks/{track['id']}/analyses")
    with sessions() as session:
        job_id, first, key, file_format = analyses.claim(session)
    output = worker.analyze(worker.storage.local_path(key), file_format)
    make_stale(sessions)
    with sessions() as session:
        analyses.recover_stale(session, 60, 3)
        _, second, _, _ = analyses.claim(session)
    with sessions() as session:
        assert not analyses.heartbeat(session, job_id, first)
        assert not analyses.complete(session, worker.storage, job_id, first, output)
    assert len(stored_files(settings)) == 1  # no artifact left behind
    with sessions() as session:
        assert analyses.complete(session, worker.storage, job_id, second, output)


def test_track_deleted_during_analysis(alice, audio, worker, sessions, settings):
    track = alice.upload("a.wav", audio["a.wav"]).json()
    alice.post(f"/tracks/{track['id']}/analyses")
    with sessions() as session:
        job_id, attempt, key, file_format = analyses.claim(session)
    output = worker.analyze(worker.storage.local_path(key), file_format)
    assert alice.delete(f"/tracks/{track['id']}").status_code == 204
    with sessions() as session:
        assert not analyses.complete(session, worker.storage, job_id, attempt, output)
    assert stored_files(settings) == []


# Comparisons, ownership and deletion ---------------------------------------------------


def test_comparison(alice, audio, worker):
    _, job_a = analyzed(alice, worker, audio, "a.wav")
    track_b, job_b = analyzed(alice, worker, audio, "b.flac")
    body = {"job_a_id": job_a["id"], "job_b_id": job_b["id"]}
    created = alice.post("/comparisons", json=body)
    assert created.status_code == 201, created.text
    comparison = created.json()
    differences = comparison["differences"]
    assert differences["bpm"] == pytest.approx(comparison["b"]["bpm"] - comparison["a"]["bpm"])
    assert differences["duration_seconds"] == pytest.approx(2, abs=0.1)
    again = alice.post("/comparisons", json=body)
    assert (again.status_code, again.json()["id"]) == (200, comparison["id"])
    listed = alice.get("/comparisons").json()
    assert listed["items"][0]["track_b_title"] == track_b["title"]
    assert alice.get(f"/comparisons/{comparison['id']}").status_code == 200
    assert alice.delete(f"/comparisons/{comparison['id']}").status_code == 204
    error(alice.get(f"/comparisons/{comparison['id']}"), 404, "not_found")


def test_comparison_rules(alice, audio, worker):
    track, job_a = analyzed(alice, worker, audio)
    again = alice.post(f"/tracks/{track['id']}/analyses").json()
    worker.run_once()
    same = {"job_a_id": job_a["id"], "job_b_id": again["id"]}
    error(alice.post("/comparisons", json=same), 422, "same_track")
    other = alice.upload("b.flac", audio["b.flac"]).json()
    pending = alice.post(f"/tracks/{other['id']}/analyses").json()
    body = {"job_a_id": job_a["id"], "job_b_id": pending["id"]}
    error(alice.post("/comparisons", json=body), 409, "result_not_ready")


def test_users_cannot_reach_each_other(alice, bob, audio, worker):
    track, job = analyzed(alice, worker, audio)
    _, own = analyzed(bob, worker, audio, "b.flac")
    paths = [
        f"/tracks/{track['id']}",
        f"/analyses/{job['id']}",
        f"/analyses/{job['id']}/result",
        f"/analyses/{job['id']}/visualization",
    ]
    for path in paths:
        error(bob.get(path), 404, "not_found")
    error(bob.post(f"/tracks/{track['id']}/analyses"), 404, "not_found")
    error(bob.post(f"/tracks/{track['id']}/playback-url"), 404, "not_found")
    error(bob.delete(f"/tracks/{track['id']}"), 404, "not_found")
    body = {"job_a_id": own["id"], "job_b_id": job["id"]}
    error(bob.post("/comparisons", json=body), 404, "not_found")
    assert bob.get(f"/analyses?track_id={track['id']}").json()["total"] == 0
    assert bob.get("/tracks").json()["total"] == 1
    error(alice.get(f"/tracks/{uuid.uuid4()}"), 404, "not_found")


def test_delete_removes_records_and_files(alice, audio, worker, settings):
    track_a, job_a = analyzed(alice, worker, audio, "a.wav")
    _, job_b = analyzed(alice, worker, audio, "b.flac")
    alice.post("/comparisons", json={"job_a_id": job_a["id"], "job_b_id": job_b["id"]})
    assert len(stored_files(settings)) == 4
    assert alice.delete(f"/tracks/{track_a['id']}").status_code == 204
    assert len(stored_files(settings)) == 2
    assert alice.get("/comparisons").json()["total"] == 0
    error(alice.get(f"/analyses/{job_a['id']}"), 404, "not_found")


def test_cleanup_removes_only_orphans(alice, audio, sessions, worker, settings):
    analyzed(alice, worker, audio)
    worker.storage.write_bytes("audio/orphan/file.wav", b"x")
    with sessions() as session:
        assert remove_orphans(session, worker.storage, 3600) == []
        assert remove_orphans(session, worker.storage, 0, dry_run=True) == ["audio/orphan/file.wav"]
        remove_orphans(session, worker.storage, 0)
    assert len(stored_files(settings)) == 2
