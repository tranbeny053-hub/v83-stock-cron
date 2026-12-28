"""Release checks with fake build-info, real public adapters and no network."""

import hashlib
import json
import logging
import os
import sys
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest

from crypto_probability_engine.adapters import http_client, provider_selection, public_market
from crypto_probability_engine.adapters.symbol_universe import clear_symbol_universe_cache
from crypto_probability_engine.api import analysis_service as service
from crypto_probability_engine.persistence.run_store import InMemoryRunStore
from scripts import app_check as app
from tests.api.test_two_venue_selection import responses
from tests.fixtures.market_data import FIXED_NOW

ROOT = Path(__file__).resolve().parents[2]
SHA = "a" * 40
RELEASE = "UCPE-TEST"
SENTINELS = ("83172.654321", "0.326714", "9.984521")
PRIVATE = " ".join(SENTINELS)
ROW = [123456, *SENTINELS, "1", "2"]


@pytest.fixture
def run(monkeypatch, tmp_path, capsys, caplog):
    caplog.set_level(logging.INFO)
    monkeypatch.setattr(os, "environ", {app.EXPIRY: "2024-01-01T00:00Z"})
    baseline = tmp_path / "baseline"
    baseline.write_text(json.dumps({"hf_main_sha": SHA, "release_id": RELEASE}))
    known = tmp_path / "known"
    known.write_text(json.dumps({"as_of": "2026-12-28", "count": 0, "digests": []}))
    out = tmp_path / "output"
    monkeypatch.setattr(app.subprocess, "check_output", lambda *a, **kw: SHA.encode())
    calls, sleeps = [], []
    monkeypatch.setattr(app.time, "sleep", sleeps.append)
    monkeypatch.setattr(http_client, "_environment_proxies", lambda: {})
    http_client.close_pool()
    provider_selection.clear_provider_cache()
    clear_symbol_universe_cache()

    def invoke(*, build=RELEASE, bad=None, drill=False, tree=ROOT, status=0):
        def handle(request):
            url = str(request.url)
            calls.append(url)
            if url == app.BUILD:
                if build is None:
                    raise httpx.ReadError(PRIVATE)
                return httpx.Response(200, json={"release_id": build, "other": PRIVATE})
            if url not in app.PROBES:
                pytest.fail("unexpected probe")
            if request.url.host == bad:
                return httpx.Response(200, json={"code": "0", "data": [[PRIVATE]]})
            body = [ROW] if request.url.host == app.BINANCE else {"code": "0", "data": [ROW]}
            return httpx.Response(200, json=body)

        args = [
            "--baseline",
            str(baseline),
            "--known",
            str(known),
            "--released-tree",
            str(tree),
            "--out",
            str(out),
        ]
        if drill:
            args += ["--drill", "provider"]
        code = app.main(args, transport=httpx.MockTransport(handle))
        stdout, stderr = capsys.readouterr()
        raw = out.read_text() if out.exists() else ""
        for sentinel in SENTINELS:
            assert sentinel not in stdout + stderr + raw + caplog.text
        assert not stderr
        assert code == status, stdout
        if drill:
            assert all(line.startswith("DRILL ") for line in stdout.splitlines())
        data = json.loads(raw) if not code else None
        if data:
            assert stdout.splitlines() == [
                ("DRILL " if drill else "") + line for line in app.lines(data)
            ]
        return data, calls, sleeps, stdout

    yield invoke
    http_client.close_pool()
    provider_selection.clear_provider_cache()
    clear_symbol_universe_cache()


@pytest.mark.parametrize("drill", [False, True])
def test_real_analysis_and_size_bound(run, monkeypatch, drill):
    routes = responses(False, FIXED_NOW)
    seen = []
    for key, field in [
        ((app.BINANCE, "/api/v3/exchangeInfo"), "symbols"),
        ((app.OKX, "/api/v5/public/instruments"), "data"),
    ]:
        listing = json.dumps(routes[key][field][0])
        routes[key][field] = [json.loads(listing.replace("SOL", s)) for s in ("AVAX", "PAXG")]
    routes[app.BINANCE, "/api/v3/exchangeInfo"]["private"] = PRIVATE

    def exchange(request):
        key = request.url.host, request.url.path
        seen.append(key)
        if key not in routes:
            pytest.fail(f"unexpected exchange route {key}")
        name = request.url.params.get("instId", "AVAX-USDT").split("-")[0]
        return httpx.Response(200, content=json.dumps(routes[key]).replace("SOL", name))

    monkeypatch.setattr(http_client, "_POOL_FACTORY", lambda: httpx.MockTransport(exchange))
    monkeypatch.setattr(public_market, "utc_now", lambda: FIXED_NOW)
    monkeypatch.setattr(service, "utc_now", lambda: FIXED_NOW)
    monkeypatch.setattr(service, "_reference_history_adapter", lambda settings: None)
    monkeypatch.setattr(http_client, "MAX_RESPONSE_BYTES", 64000)
    pending = set(service._PENDING_PREDICTION_ROWS)
    data, calls, sleeps, _ = run(drill=drill)
    assert set(service._PENDING_PREDICTION_ROWS) == pending
    assert http_client.MAX_RESPONSE_BYTES == 64000
    assert (app.BINANCE, "/api/v3/exchangeInfo") in seen
    assert (app.OKX, "/api/v5/public/instruments") in seen
    if drill:
        assert data["result"] == "DEFECT" and data["drill"] == "provider"
        assert calls == [app.BUILD, *app.PROBES] and 90 in sleeps
        assert data["size"] == "NEAR_LIMIT" and data["percent"] >= 100
        assert data["new_names"] is None
    else:
        assert data["result"] == "OK", data
        assert calls == [app.BUILD]
        assert data["names"] == ["AVAX", "PAXG"]
        assert data["size"] == "OK"
        assert data["percent"] == max(len(json.dumps(routes[k]).encode()) for k in seen) // 640


@pytest.fixture
def fake_analysis(monkeypatch):
    pending = {"existing": object()}
    monkeypatch.setattr(service, "_PENDING_PREDICTION_ROWS", pending)
    popped, requests, venues = [], [], []

    def pop(payload):
        popped.append(payload["run_id"])
        pending.pop(payload["run_id"])

    def listing(adapter):
        venues.append(type(adapter).__name__)
        return SimpleNamespace(symbols={"AVAX/USDT", "PAXG/USDT"})

    monkeypatch.setattr(service, "_pop_prediction_persistence", pop)
    for cls in (public_market.BinancePublicAdapter, public_market.OkxPublicAdapter):
        monkeypatch.setattr(cls, "fetch_symbol_universe", listing)

    def install(fault, *, recover=False):
        def analyze(request, **kwargs):
            symbol = request.symbol
            requests.append(
                (
                    symbol,
                    request.timeframe,
                    request.analysis_mode,
                    kwargs,
                    os.environ["UCPE_DATA_MODE"],
                )
            )
            run_id = str(len(requests))
            pending[run_id] = object()
            print(PRIVATE)
            print(PRIVATE, file=sys.stderr)
            logging.error(PRIVATE)
            line = {"status": "AVAILABLE", "loss": SENTINELS[2]}
            if symbol == "PAXG":
                line = {"status": "UNAVAILABLE", "reason": "PEGGED_COIN"}
            action = "NO_TRADE"
            if not recover or run_id == "1":
                if fault == symbol:
                    raise RuntimeError(PRIVATE)
                if fault == "action":
                    action = PRIVATE
                elif fault == "refusal" and symbol == "PAXG":
                    line["reason"] = "OTHER"
                elif symbol == "AVAX" and fault in ("VENUE_NOT_BINANCE", "NOT_LIVE_DATA", PRIVATE):
                    line = {"status": "UNAVAILABLE", "reason": fault}
            return {
                "risk_line": line,
                "decision_brief": {"action": action},
                "run_id": run_id,
                "price": SENTINELS[0],
                "probability": SENTINELS[1],
            }

        monkeypatch.setattr(service, "analyze_request", analyze)
        return requests

    yield install
    assert set(pending) == {"existing"}
    assert popped == [str(i + 1) for i in range(len(requests))]
    assert venues == ["BinancePublicAdapter", "OkxPublicAdapter"]
    for symbol, timeframe, mode, kwargs, live in requests:
        assert symbol in ("AVAX", "PAXG")
        assert (timeframe, mode, live) == ("4H", "METRICS_ONLY", "live")
        assert kwargs["settings"].data_mode == "live"
        assert isinstance(kwargs["run_store"], InMemoryRunStore)
        assert kwargs["persistence_status"] == "STATELESS"
        assert kwargs["prediction_origin"] == "USER_REQUESTED"


@pytest.mark.parametrize(
    ("fault", "code"),
    [
        ("VENUE_NOT_BINANCE", "AVAX_NO_BINANCE_PRICE"),
        ("NOT_LIVE_DATA", "AVAX_NO_LINE_NOT_LIVE_DATA"),
        (PRIVATE, "AVAX_NO_LINE_UNKNOWN"),
        ("AVAX", "AVAX_ERROR_RuntimeError"),
        ("PAXG", "PAXG_ERROR_RuntimeError"),
        ("refusal", "PAXG_NOT_REFUSED"),
        ("action", "ACTION_NOT_NO_TRADE"),
    ],
)
@pytest.mark.parametrize("bad", [None, app.BINANCE, app.OKX])
def test_wrong_answer_retries_then_probes_both(run, fake_analysis, fault, code, bad):
    requests = fake_analysis(fault)
    data, calls, sleeps, _ = run(bad=bad)
    assert data["codes"] == [code]
    assert data["result"] == ("OUTAGE" if bad else "DEFECT")
    assert data["size"] is None and data["token"] == "RENEW"
    assert [r[0] for r in requests[:2]] == ["AVAX", "PAXG"]
    assert len(requests) == (4 if fault == "action" else 3)
    assert sleeps == [90]
    assert calls == [
        app.BUILD,
        *[url for url in app.PROBES for _ in range(3 if httpx.URL(url).host == bad else 1)],
    ]


@pytest.mark.parametrize("fault", [None, "AVAX"])
def test_success_or_recovery_skips_probes(run, fake_analysis, fault):
    requests = fake_analysis(fault, recover=True)
    data, calls, sleeps, _ = run()
    assert data["result"] == "OK" and not data["codes"]
    assert [r[0] for r in requests] == (["AVAX", "PAXG", "AVAX"] if fault else ["AVAX", "PAXG"])
    assert calls == [app.BUILD] and sleeps == ([90] if fault else [])


@pytest.mark.parametrize("build", [None, PRIVATE])
def test_no_exchange_if_release_not_verified(run, monkeypatch, build):
    monkeypatch.setattr(app, "answers", lambda *_: pytest.fail("exchange was reached"))
    data, calls, sleeps, _ = run(build=build)
    assert data["size"] is None and data["new_names"] is None
    if build is None:
        assert data["result"] == "OUTAGE" and data["codes"] == ["APP_UNREACHABLE"]
        assert calls == [app.BUILD] * 3 and sleeps == [20, 20]
    else:
        assert data["result"] == "DEFECT" and data["codes"] == ["RELEASE_NOT_RECORDED"]
        assert calls == [app.BUILD] and not sleeps


@pytest.mark.parametrize(
    "name",
    [
        "supabase",
        "myKey",
        "TOKEN",
        "SECRET",
        "HASH",
        "DATABASE",
        "PASSWORD",
        "GITHUB_TOKEN",
        app.EXPIRY + "_EXTRA",
    ],
)
def test_refuse_environment_before_http(run, name):
    os.environ[name] = PRIVATE
    assert run(status=2)[1] == []


def test_wrong_head_and_existing_output(run, tmp_path, monkeypatch):
    monkeypatch.setattr(app.subprocess, "check_output", lambda *a, **kw: b"b" * 40)
    assert run(status=2)[1] == []
    out = tmp_path / "output"
    out.write_text("untouched")
    assert "FileExistsError" in run(status=2)[3]
    assert out.read_text() == "untouched"


def test_wrong_import_origin_is_a_wiring_fault(run, tmp_path):
    assert "ImportError" in run(tree=tmp_path, status=2)[3]


@pytest.mark.parametrize(
    "url",
    [
        "https://example.invalid",
        "http://www.okx.com",
        "https://www.okx.com:8080",
        "https://x@www.okx.com",
        "https://www.okx.com/?instId=eth-USDT",
        "https://data-api.binance.vision/?symbol=AVAXUSDT&symbol=%42TCUSDT",
        "https://data-api.binance.vision/?symbols=%5B%22ETHUSDT%22%5D",
    ],
)
def test_guard_blocks_before_transport_including_redirects(url):
    calls = []

    def redirect(request):
        calls.append(str(request.url))
        return httpx.Response(302, headers={"Location": url})

    with httpx.Client(transport=httpx.MockTransport(redirect), follow_redirects=True) as client:
        with app.measure_exchange(http_client, False), pytest.raises(ValueError):
            client.get(app.PROBES[0])
    assert calls == [app.PROBES[0]]


@pytest.mark.parametrize(
    ("length", "percent", "status"),
    [(799, 79, "OK"), (800, 80, "NEAR_LIMIT"), (1020, 102, "NEAR_LIMIT")],
)
def test_size_counts_decoded_body(run, monkeypatch, length, percent, status):
    import gzip

    monkeypatch.setattr(http_client, "MAX_RESPONSE_BYTES", 1000)
    body = gzip.compress(b"{}" + b" " * (length - 2))

    def exchange(request):
        return httpx.Response(
            200, headers={"Content-Encoding": "gzip"}, stream=httpx.ByteStream(body)
        )

    monkeypatch.setattr(http_client, "_POOL_FACTORY", lambda: httpx.MockTransport(exchange))

    def unavailable(*args, **kwargs):
        raise RuntimeError(PRIVATE)

    monkeypatch.setattr(service, "analyze_request", unavailable)
    data = run()[0]
    assert (data["percent"], data["size"]) == (percent, status)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("", ("DATE_MISSING", None)),
        ("2026-02-29T00:00Z", ("DATE_MISSING", None)),
        ("2026-1-01T00:00Z", ("DATE_MISSING", None)),
        ("2026-01-08T00:01Z", ("OK", 7)),
        ("2026-01-08T00:00Z", ("RENEW", 7)),
        ("2025-12-31T23:59Z", ("RENEW", -1)),
    ],
)
def test_token_status(value, expected):
    assert app.token_status(value, datetime(2026, 1, 1, tzinfo=UTC)) == expected


def test_listing_digest_case_quote_count_cap_and_unreadable(tmp_path):
    known = tmp_path / "known"
    digest = hashlib.sha256(b"OLD").hexdigest()[:16]
    names = {f"N{i:02}/USDT" for i in range(23)} | {"old/USDT", "OTHER/USDC"}
    for invalid in (None, "bad json", '{"count":1,"digests":[]}', '{"count":1,"digests":["x"]}'):
        if invalid:
            known.write_text(invalid)
        assert app.new_names(names, known) == (None, [])
    known.write_text(json.dumps({"count": 1, "digests": [digest], "as_of": "2026-12-28"}))
    assert app.new_names(names, known) == (23, [f"N{i:02}" for i in range(20)])
    assert app.new_names({"OLD/USDT"}, known) == (0, [])
    assert app.new_names(None, known) == (None, [])
