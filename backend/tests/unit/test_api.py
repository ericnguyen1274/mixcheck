import json
import logging

import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.core.exceptions import ConflictError
from app.core.logging import JsonFormatter
from app.main import create_app


class Payload(BaseModel):
    password: int


@pytest.fixture
def client(unit_settings):
    app = create_app(unit_settings)

    @app.post("/_test/validate")
    def validate(body: Payload):
        return body

    @app.get("/_test/conflict")
    def conflict():
        raise ConflictError("Already exists.")

    @app.get("/_test/crash")
    def crash():
        raise RuntimeError("secret internal detail")

    with TestClient(app) as test_client:
        yield test_client


def test_live_does_not_need_the_database(client):
    response = client.get("/api/v1/health/live")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response.headers["x-request-id"]


def test_ready_reports_503_without_a_database(client):
    response = client.get("/api/v1/health/ready")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "service_unavailable"
    assert "nobody" not in response.text


@pytest.mark.parametrize(
    ("method", "path", "status", "code"),
    [
        ("GET", "/missing", 404, "not_found"),
        ("POST", "/api/v1/health/live", 405, "method_not_allowed"),
        ("GET", "/_test/conflict", 409, "conflict"),
    ],
)
def test_errors_share_one_envelope(client, method, path, status, code):
    response = client.request(method, path)
    assert response.status_code == status
    error = response.json()["error"]
    assert error["code"] == code
    assert error["request_id"] == response.headers["x-request-id"]


def test_validation_errors_do_not_echo_input(client):
    response = client.post("/_test/validate", json={"password": "hunter2"})
    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["location"] == ["body", "password"]
    assert "hunter2" not in response.text


def test_invalid_json_is_400(client):
    response = client.post(
        "/_test/validate", content="{bad", headers={"Content-Type": "application/json"}
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "malformed_request"


def test_unexpected_errors_hide_internals_and_keep_cors(client):
    response = client.get("/_test/crash", headers={"Origin": "http://localhost:5173"})
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_error"
    assert "secret internal detail" not in response.text
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"


@pytest.mark.parametrize(("supplied", "kept"), [("abc-123", True), ("bad id!", False)])
def test_request_id_is_validated(client, supplied, kept):
    response = client.get("/api/v1/health/live", headers={"X-Request-ID": supplied})
    assert (response.headers["x-request-id"] == supplied) is kept


def test_openapi_is_published(client):
    assert "/api/v1/health/ready" in client.get("/openapi.json").json()["paths"]


def test_log_lines_are_json():
    record = logging.LogRecord("x", logging.INFO, __file__, 1, "hi %s", ("there",), None)
    record.path = "/p"
    line = json.loads(JsonFormatter().format(record))
    assert line["message"] == "hi there"
    assert line["path"] == "/p"
