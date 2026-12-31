"""Answers are compressed on the way to a phone, and nothing else about them changes (OV-BE-1).

One analysis is about 57 KB of JSON and an overview sends thirty. The requests below go to the real
application as a server sends them, so the exact status, headers and bytes are compared.
"""

from __future__ import annotations

import asyncio
import gzip
import json
from dataclasses import dataclass, field
from types import SimpleNamespace
from urllib.parse import urlsplit

import pytest
from fastapi.testclient import TestClient

from crypto_probability_engine.api import analysis_service, save_receipt
from crypto_probability_engine.api import app as app_module
from crypto_probability_engine.api.app import (
    COMPRESS_FROM_BYTES,
    PLAIN_PATHS,
    SmallerAnswersMiddleware,
    create_app,
)
from crypto_probability_engine.api.auth import dev_limiter, hash_code, session_limiter
from crypto_probability_engine.api.request_guard import HUMAN_BODY_MAX_BYTES, SECURITY_HEADERS
from crypto_probability_engine.automation.contract import render
from crypto_probability_engine.automation.service import AutomationResult
from crypto_probability_engine.config.settings import Settings
from crypto_probability_engine.telemetry.events import EVENTS_SINK
from tests.api.test_cadence_runtime_primitives import _selection
from tests.api.test_save_receipt import InlineExecutor, Store, rest, state

ALLOWED_ORIGIN = "https://operator.example"
AUTOMATION = "/v1/automation/radar-evidence"
GZIP = {"accept-encoding": "gzip, deflate, br, zstd"}
ANALYZE = json.dumps({"symbol": "AVAX", "timeframe": "4H"}).encode()
JSON_TYPE = {"content-type": "application/json"}


@dataclass
class Answer:
    status: int = 0
    headers: list[tuple[str, str]] = field(default_factory=list)
    body: bytes = b""
    seen_at_last_byte: int | None = None

    def all(self, name: str) -> list[str]:
        return [value for key, value in self.headers if key == name]

    def text(self) -> bytes:
        return gzip.decompress(self.body) if self.all("content-encoding") else self.body

    def other_headers(self) -> list[tuple[str, str]]:
        """Every header but the ones that compression is about, in the order they were sent."""

        about = {"content-encoding", "content-length", "transfer-encoding", "vary"}
        return [(name, value) for name, value in self.headers if name not in about]

    def vary(self) -> set[str]:
        return {part.strip().lower() for value in self.all("vary") for part in value.split(",")}


def send(app, method: str, target: str, body: bytes = b"", watch=lambda: 0, **headers) -> Answer:
    """One request straight to the application; ``watch`` is read as the last byte leaves."""

    answer, url, waiting = Answer(), urlsplit(target), [body]
    sent = {name.replace("_", "-"): value for name, value in headers.items()}
    if body:
        sent["content-length"] = str(len(body))
    scope = {
        "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": method,
        "scheme": "http", "path": url.path, "raw_path": url.path.encode(),
        "query_string": url.query.encode(), "root_path": "", "client": ("test", 1),
        "server": ("test", 80),
        "headers": [(name.encode(), value.encode()) for name, value in sent.items()],
    }

    async def receive() -> dict:
        if waiting:
            return {"type": "http.request", "body": waiting.pop(), "more_body": False}
        return {"type": "http.disconnect"}

    async def take(message: dict) -> None:
        if message["type"] == "http.response.start":
            answer.status = message["status"]
            answer.headers = [(n.decode(), v.decode()) for n, v in message["headers"]]
        else:
            answer.body += message.get("body", b"")
            if not message.get("more_body"):
                assert answer.seen_at_last_byte is None, "one last byte"
                answer.seen_at_last_byte = watch()

    asyncio.run(app(scope, receive, take))
    return answer


@pytest.fixture
def signed_in(monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    session_limiter.reset()
    dev_limiter.reset()
    monkeypatch.setattr(save_receipt, "SAVE_RECEIPTS", save_receipt.SaveReceipts())
    monkeypatch.setattr(analysis_service, "select_market_data", _selection())
    monkeypatch.setattr(analysis_service, "_PERSISTENCE_EXECUTOR", InlineExecutor())
    settings = Settings(
        access_code_hash=hash_code("operator-test-code"),
        session_signing_key="test-signing-key",
        session_cookie_secure=False,
        data_mode="fixture",
        strict_cors_origins=(ALLOWED_ORIGIN,),
    )
    client = TestClient(create_app(settings))
    assert client.post("/v1/auth/login", json={"code": "operator-test-code"}).status_code == 200
    cookie = "; ".join(f"{name}={value}" for name, value in client.cookies.items())
    return SimpleNamespace(app=client.app, client=client, cookie={"cookie": cookie})


def turn_off(monkeypatch: pytest.MonkeyPatch) -> None:
    """The application as it was: the same layers, and this one only passes on."""

    async def pass_on(self, scope, receive, send) -> None:
        await self.app(scope, receive, send)

    monkeypatch.setattr(SmallerAnswersMiddleware, "__call__", pass_on)


# ---------------------------------------------------------------------------- the analysis


def test_an_analysis_is_a_fraction_of_its_size_and_reads_the_same(signed_in) -> None:
    small = send(signed_in.app, "POST", "/v1/analyze", ANALYZE,
                 **GZIP, **JSON_TYPE, **signed_in.cookie)
    assert small.status == 200
    assert small.all("content-encoding") == ["gzip"] and "accept-encoding" in small.vary()
    assert small.all("content-length") == [str(len(small.body))]
    assert small.all("cache-control") == ["no-store"]
    payload = json.loads(small.text())
    assert payload["normalized_symbol"] == "AVAX/USDT"
    assert payload["detail_view"] and payload["gate_result"]
    assert len(small.body) * 3 < len(small.text())


def test_the_save_still_runs_after_the_last_byte_and_the_event_is_sent_once(
    signed_in, monkeypatch
) -> None:
    store = Store()
    signed_in.app.state.persistence_repository = rest(store)
    order: list[str] = []
    submit = analysis_service._submit_persistence_work  # noqa: SLF001
    monkeypatch.setattr(
        analysis_service, "_submit_persistence_work",
        lambda *args: (order.append("save"), submit(*args)),
    )
    EVENTS_SINK.events.clear()

    def requests() -> list[dict]:
        return [event for event in EVENTS_SINK.events if event["event"] == "http_request"]

    def last_byte() -> int:
        order.append("last byte")
        return len(requests())

    answer = send(signed_in.app, "POST", "/v1/analyze", ANALYZE, last_byte,
                  **GZIP, **JSON_TYPE, **signed_in.cookie)

    assert answer.all("content-encoding") == ["gzip"]
    assert order == ["last byte", "save"]
    assert answer.seen_at_last_byte == 0, "the event follows the last byte"
    (event,) = requests()
    assert (event["route"], event["status"]) == ("/v1/analyze", 200)
    assert state(signed_in.client, json.loads(answer.text())["run_id"]) == "SAVED"


# ---------------------------------------------------------------------------- the rest is the same


def requests_to_compare(cookie: dict[str, str]) -> dict[str, tuple]:
    origin = {"origin": ALLOWED_ORIGIN}
    return {
        "page": ("GET", "/", b"", {}),
        "script": ("GET", "/app.js", b"", {}),
        "styles": ("GET", "/styles.css", b"", {}),
        "script_head": ("HEAD", "/app.js", b"", {}),
        "script_part": ("GET", "/app.js", b"", {"range": "bytes=0-4095"}),
        "icon": ("GET", "/assets/icon-180.png", b"", {}),
        "unknown": ("GET", "/no-such-path", b"", {}),
        "build": ("GET", "/v1/build-info", b"", {}),
        "schema": ("GET", "/openapi.json", b"", {}),
        "history": ("GET", "/v1/runs", b"", cookie),
        "history_of_an_allowed_site": ("GET", "/v1/runs", b"", {**cookie, **origin}),
        "history_of_another_site": ("GET", "/v1/runs", b"",
                                    {**cookie, "origin": "https://other.example"}),
        "signed_out": ("GET", "/v1/runs", b"", {}),
        "preflight": ("OPTIONS", "/v1/analyze", b"",
                      {**origin, "access-control-request-method": "POST"}),
        "refused_preflight": ("OPTIONS", "/v1/analyze", b"",
                              {"origin": "https://other.example",
                               "access-control-request-method": "POST"}),
        "cross_site": ("POST", "/v1/analyze", ANALYZE,
                       {**cookie, **JSON_TYPE, "sec-fetch-site": "cross-site"}),
        "too_large": ("POST", "/v1/analyze", b"x" * (HUMAN_BODY_MAX_BYTES + 1),
                      {**cookie, **JSON_TYPE}),
        "bad_symbol": ("POST", "/v1/analyze", b'{"symbol": "$NOPE"}', {**cookie, **JSON_TYPE}),
    }


EXPECTED_STATUS = {
    "script_part": 206, "unknown": 404, "signed_out": 401, "refused_preflight": 400,
    "cross_site": 403, "too_large": 413, "bad_symbol": 400,
}
COMPRESSED = {"page", "script", "styles", "schema", "history", "history_of_an_allowed_site",
              "history_of_another_site"}


@pytest.mark.parametrize("name", list(requests_to_compare({})))
def test_status_headers_and_content_are_what_they_were(signed_in, monkeypatch, name) -> None:
    store = signed_in.app.state.run_store
    held = signed_in.client.post("/v1/analyze", json={"symbol": "AVAX"}).json()
    for number in range(20):  # enough rows for a history that is worth compressing
        run = {**held, "run_id": f"run-{number}"}
        store.put(run["run_id"], run, prediction_origin="USER_REQUESTED")
    method, target, body, headers = requests_to_compare(signed_in.cookie)[name]

    small = send(signed_in.app, method, target, body, **{**headers, **GZIP})
    plain = send(signed_in.app, method, target, body, **headers)
    turn_off(monkeypatch)
    before = send(signed_in.app, method, target, body, **headers)

    assert before.status == EXPECTED_STATUS.get(name, 200)
    for answer in (small, plain):
        assert answer.status == before.status
        assert answer.other_headers() == before.other_headers()
        for header, value in SECURITY_HEADERS:
            assert answer.all(header.decode()) == [value.decode()]
        assert "content-length" not in dict(answer.headers) or method == "HEAD" or (
            answer.all("content-length") == [str(len(answer.body))])
    # Without `Accept-Encoding: gzip` the bytes are the same bytes, and their length is stated.
    assert plain.body == before.body
    assert plain.all("content-length") == before.all("content-length")
    assert plain.all("content-encoding") == []
    assert small.text() == before.body
    assert (small.all("content-encoding") == ["gzip"]) == (name in COMPRESSED)
    if name in COMPRESSED:
        # Both forms say that they differ by this header, beside what CORS says.
        assert small.vary() == plain.vary() == before.vary() | {"accept-encoding"}
    else:
        assert small.body == before.body and small.headers == before.headers


def test_a_script_the_phone_already_has_is_not_sent_again(signed_in) -> None:
    (tag,) = send(signed_in.app, "GET", "/app.js", **GZIP).all("etag")
    again = send(signed_in.app, "GET", "/app.js", **{**GZIP, "if-none-match": tag})
    assert again.status == 304 and again.body == b"" and again.all("content-encoding") == []


@pytest.mark.parametrize("encoding", ["identity", "br", "deflate", ""])
def test_a_client_that_takes_no_gzip_gets_none(signed_in, encoding) -> None:
    answer = send(signed_in.app, "GET", "/app.js", **{"accept-encoding": encoding})
    assert answer.all("content-encoding") == []
    assert answer.body == (app_module.FRONTEND_DIR / "app.js").read_bytes()


# ---------------------------------------------------------------------------- never compressed


@pytest.mark.parametrize("asks", [{}, GZIP], ids=["plain", "gzip"])
def test_the_automation_routes_bytes_and_headers_are_untouched(signed_in, asks) -> None:
    evidence = {"evidence": [{"name": f"field-{number}", "value": "x" * 40}
                             for number in range(90)]}
    governed = AutomationResult(200, evidence, {"X-Governed": "yes", "Cache-Control": "no-store"})
    signed_in.app.state.automation_service = SimpleNamespace(
        monotonic_now=lambda: 0.0, admit=lambda **_kwargs: governed
    )
    expected = render(evidence)
    assert len(expected) > 4 * COMPRESS_FROM_BYTES

    answer = send(signed_in.app, "POST", AUTOMATION, b"{}", **JSON_TYPE, **asks)

    assert answer.body == expected
    untouched = [
        ("x-governed", "yes"), ("cache-control", "no-store"),
        ("content-length", str(len(expected))), ("content-type", "application/json"),
    ]
    # CORS may add its own header (Starlette 1.7, the locked one, on every answer), and no other.
    assert answer.headers in (untouched, [*untouched, ("vary", "Origin")])


@pytest.mark.parametrize(
    ("path", "compressed"),
    [
        ("/healthcheck", False),
        ("/v1/auth/login", False),
        ("/v1/auth/logout", False),
        ("/v1/auth/dev", False),
        (AUTOMATION, False),
        ("/v1/analyze", True),
        ("/v1/runs", True),
        ("/", True),
    ],
)
def test_no_sign_in_probe_or_automation_answer_is_compressed_whatever_its_size(
    path: str, compressed: bool
) -> None:
    body = b"a long answer " * 1000

    async def answers(_scope, _receive, send_on) -> None:
        length = (b"content-length", str(len(body)).encode())
        await send_on({"type": "http.response.start", "status": 200, "headers": [length]})
        await send_on({"type": "http.response.body", "body": body})

    layer = SmallerAnswersMiddleware(answers, minimum_size=COMPRESS_FROM_BYTES)
    answer = send(layer, "GET", path, **GZIP)
    assert path.startswith(PLAIN_PATHS) is not compressed
    if compressed:
        assert answer.all("content-encoding") == ["gzip"] and answer.text() == body
    else:
        assert answer.headers == [("content-length", str(len(body)))] and answer.body == body


def test_a_real_sign_in_and_the_probe_stay_plain(signed_in) -> None:
    code = json.dumps({"code": "operator-test-code"}).encode()
    login = send(signed_in.app, "POST", "/v1/auth/login", code, **JSON_TYPE, **GZIP)
    assert login.status == 200 and login.body == b'{"ok":true}'
    assert len(login.all("set-cookie")) == 1
    probe = send(signed_in.app, "GET", "/healthcheck", **GZIP)
    assert json.loads(probe.body)["status"] == "OK"
    for answer in (login, probe):
        assert answer.all("content-encoding") == [] and "accept-encoding" not in answer.vary()
