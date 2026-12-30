import json

import pytest
import sentry_sdk
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from sentry_sdk.transport import Transport

from api.reporting import start_reporting

DSN = "https://0123456789abcdef0123456789abcdef@issues.example/1"


class Outbox(Transport):
    def __init__(self):
        super().__init__()
        self.events = []

    def capture_envelope(self, envelope):
        self.events += [item.payload.json for item in envelope.items if item.type == "event"]


@pytest.fixture
def outbox():
    outbox = Outbox()
    start_reporting(dsn=DSN, release="abc123", transport=outbox)
    yield outbox
    sentry_sdk.get_global_scope().set_client(None)


def crashing_app():
    app = FastAPI()

    @app.post("/api/crash")
    async def crash(request: Request):
        photo = await request.body()
        raise RuntimeError(f"cannot read {len(photo)} bytes")

    return TestClient(app, raise_server_exceptions=False)


def test_a_crash_is_reported_once_with_its_place_in_the_code(outbox):
    response = crashing_app().post("/api/crash", content=b"photo")

    assert response.status_code == 500
    assert len(outbox.events) == 1
    event = outbox.events[0]
    error = event["exception"]["values"][-1]
    assert (error["type"], error["value"]) == ("RuntimeError", "cannot read 5 bytes")
    assert error["stacktrace"]["frames"][-1]["function"] == "crash"
    assert event["release"] == "abc123"
    assert event["tags"]["component"] == "api"


def test_a_report_says_nothing_about_the_visitor(outbox):
    crashing_app().post(
        "/api/crash?from=secret-query",
        content=b"secret-photo",
        headers={"X-Forwarded-For": "203.0.113.7", "Cookie": "id=secret-cookie", "User-Agent": "secret-agent"},
    )

    report = json.dumps(outbox.events)
    assert "RuntimeError" in report
    for private in ("secret-", "203.0.113.7", "testclient"):
        assert private not in report


def test_a_refused_request_is_not_an_error(outbox):
    app = FastAPI()

    @app.get("/api/number/{number}")
    def number(number: int):
        return number

    assert TestClient(app).get("/api/number/x").status_code == 422
    assert outbox.events == []


@pytest.mark.parametrize("dsn", [None, "", " "])
def test_nothing_starts_without_a_dsn(dsn):
    assert start_reporting(dsn=dsn, release=None) is False
    assert not sentry_sdk.is_initialized()
