"""The chances display travels with an analysis or its refusal."""

from __future__ import annotations

import time
from dataclasses import asdict, replace
from datetime import timedelta
from threading import Event
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import UUID

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from crypto_probability_engine.adapters import long_candles
from crypto_probability_engine.adapters.long_candles import LongCandles
from crypto_probability_engine.adapters.provider_selection import ProviderSelectionError
from crypto_probability_engine.api import analysis_service as service
from crypto_probability_engine.api import app as api_app
from crypto_probability_engine.api.app import create_app
from crypto_probability_engine.api.errors import error_payload
from crypto_probability_engine.api.schemas import AnalysisRequest, Chances, ErrorCode
from crypto_probability_engine.automation import config as automation_config
from crypto_probability_engine.automation import service as automation_service
from crypto_probability_engine.automation.credentials import CREDENTIAL_HEADER
from crypto_probability_engine.automation.ledger import InMemoryAutomationLedger
from crypto_probability_engine.automation.service import RadarEvidenceService
from crypto_probability_engine.config.settings import Settings
from crypto_probability_engine.detail import chances
from crypto_probability_engine.persistence.run_store import InMemoryRunStore
from crypto_probability_engine.quant.shares_constants import load_shares_constants
from crypto_probability_engine.telemetry import events
from tests.api.test_analysis_live_data_wiring import login, make_live_client
from tests.api.test_lean_reference_wiring import _response_validator, _setup
from tests.api.test_risk_line_wiring import RecordingStore
from tests.api.test_save_receipt import InlineExecutor, rest
from tests.automation.conftest import AUTOMATION_PATH, credential_env, registry, request_body, token
from tests.fixtures.market_data import make_order_book

REQUEST = AnalysisRequest(symbol="XRP", timeframe="4H", analysis_mode="METRICS_ONLY")
LIVE = Settings(data_mode="live", provider_priority=("binance", "okx"))


@pytest.fixture
def market(monkeypatch):
    snapshot = _setup(monkeypatch, symbol="XRP/USDT")
    monkeypatch.setattr(service, "LEAN_REFERENCE_ENABLED", False)
    monkeypatch.setattr(service, "_PERSISTENCE_EXECUTOR", InlineExecutor())
    for name in (
        "_PENDING_PREDICTION_ROWS",
        "_PENDING_FEATURE_SNAPSHOT_ROWS",
        "_PENDING_DERIVATIVES_SNAPSHOT_ROWS",
        "_PENDING_DERIVATIVES_SNAPSHOT_REQUIRED",
    ):
        monkeypatch.setattr(service, name, {})

    def start(_symbol, timeframe, *, provider, settings):
        result = LongCandles(provider, timeframe, snapshot.candles, {})
        return SimpleNamespace(result=lambda: result)

    monkeypatch.setattr(service, "start_long_candles", start)
    return snapshot


def only_binance_answers(monkeypatch, answer):
    def start(_symbol, _timeframe, *, provider, settings):
        return SimpleNamespace(result=lambda: answer if provider == "binance" else None)

    monkeypatch.setattr(service, "start_long_candles", start)


@pytest.mark.parametrize("shape", ["ordinary", "thin", "okx", "stale_snapshot"])
def test_switch_keeps_the_hash_forecast_and_gate(monkeypatch, market, shape):
    selected = service.select_market_data

    def select(*args, **kwargs):
        choice = selected(*args, **kwargs)
        if shape == "thin":
            choice.snapshot = replace(market, order_book=make_order_book(bid=119.0, ask=121.0))
        elif shape == "okx":
            choice.snapshot = replace(market, provider="okx")
            choice.data_quality.update(data_source="OKX_PUBLIC")
            choice.provider_state.update(active_provider="okx", providers={"okx": {"status": "OK"}})
        elif shape == "stale_snapshot":
            choice.snapshot = replace(market, as_of_utc=market.as_of_utc + timedelta(days=2))
        return choice

    monkeypatch.setattr(service, "select_market_data", select)
    answers = []
    for enabled in (False, True):
        monkeypatch.setattr(service, "CHANCES_ENABLED", enabled)
        answer = service.analyze_request(REQUEST, settings=LIVE, run_store=InMemoryRunStore())
        work = service._persistence_work(answer, "STATELESS")
        assert len(work.prediction_rows) == 1
        answers.append((answer, work))
    (off, previous), (on, current) = answers
    _response_validator().validate(on)
    block = on.pop("chances")
    assert block["raw"]["band"] == on["execution_realism"]["round_trip_cost_frac"]
    assert ("OTHER_VENUE" in block["raw"]["flags"]) == (shape == "okx")
    assert ("STALE" in block["raw"]["flags"]) == (shape == "stale_snapshot")
    if shape == "thin":
        assert "LIQUIDITY_NOT_VIABLE" in on["gate_result"]["hard_blocks"]
    assert "chances" not in off
    assert on == off
    assert on["analysis_hash"] == off["analysis_hash"]
    assert on["gate_result"] == off["gate_result"]
    assert current == previous
    assert "chances" not in repr(asdict(current))


@pytest.mark.parametrize(
    "scenario,enabled_block",
    [
        ("few", True),
        ("gap", True),
        ("stale", True),
        ("both", True),
        ("binance_empty", True),
        ("okx", True),
        ("okx_with_a_hole", True),
        ("no_book_anywhere", True),
        ("stopped_pair", True),
        ("listed", True),
        ("unknown", False),
        ("invalid", False),
        ("unsupported", False),
    ],
)
def test_refusals_keep_status_code_message_and_batch_detail(
    monkeypatch, caplog, market, scenario, enabled_block
):
    code = ErrorCode.PROVIDER_DEGRADED
    availability = "BINANCE_ONLY"
    provider_failures = {"binance": "INSUFFICIENT_DATA: Insufficient candle history."}
    snapshots = (replace(market, candles=market.candles[-20:]),)
    if scenario == "gap":
        # The long answer contains the same hole, so the estimator can report it.
        with_gap = replace(market, candles=market.candles[:10] + market.candles[11:])
        snapshots = (with_gap,)
        provider_failures["binance"] = "SCHEMA_VALIDATION_FAILED: Candles must be exactly adjacent."
        long = LongCandles("binance", "4H", with_gap.candles, {})
        monkeypatch.setattr(
            service, "start_long_candles", lambda *a, **k: SimpleNamespace(result=lambda: long)
        )
    elif scenario == "stale":
        snapshots = (replace(market, as_of_utc=market.as_of_utc + timedelta(days=2)),)
        provider_failures["binance"] = "STALE_CANDLES: Latest candle is stale."
    elif scenario == "both":
        availability = "BOTH_PROVIDERS"
        snapshots += (replace(market, provider="okx"),)
        provider_failures["okx"] = "STALE_CANDLES: Latest candle is stale."
    elif scenario == "binance_empty":
        availability = "BOTH_PROVIDERS"
        snapshots = (
            replace(market, candles=()),
            replace(market, provider="okx", candles=market.candles[-20:]),
        )
        provider_failures["okx"] = "INSUFFICIENT_DATA: Insufficient candle history."
    elif scenario == "okx":
        availability = "OKX_ONLY"
        snapshots = (replace(market, provider="okx", order_book=None),)
        provider_failures = {"okx": "STALE_CANDLES: Latest candle is stale."}
        only_binance_answers(monkeypatch, None)
    elif scenario == "okx_with_a_hole":
        availability = "OKX_ONLY"
        with_gap = replace(
            market, provider="okx", candles=market.candles[:10] + market.candles[11:]
        )
        snapshots = (with_gap,)
        provider_failures = {"okx": "SCHEMA_VALIDATION_FAILED: Candles must be exactly adjacent."}
    elif scenario in {"no_book_anywhere", "stopped_pair"}:
        stopped = scenario == "stopped_pair"
        snapshots, availability = (), "OKX_ONLY" if stopped else "TO_VERIFY"
        # The hole is an old one: the check stopped for the order book.
        candles = market.candles[:10] + market.candles[11:]
        only_binance_answers(monkeypatch, LongCandles("binance", "4H", candles, {}))
        now = candles[-1].close_time_utc + timedelta(hours=5 if stopped else 4, minutes=2)
        monkeypatch.setattr(service, "_stamp_clock", lambda: now)
    elif scenario in {"listed", "unknown", "invalid", "unsupported"}:
        snapshots = ()
        only_binance_answers(monkeypatch, None)
        availability = {
            "listed": "BINANCE_ONLY",
            "unknown": "TO_VERIFY",
            "invalid": "BINANCE_ONLY",
            "unsupported": "UNSUPPORTED",
        }[scenario]
        if scenario == "invalid":
            code = ErrorCode.INVALID_SYMBOL

    def refuse(*_args, **_kwargs):
        raise ProviderSelectionError(
            code,
            "No live public provider produced valid data.",
            {"status": "PROVIDER_DEGRADED"},
            {"provider_failures": provider_failures, "symbol_availability": availability},
            snapshots,
        )

    monkeypatch.setattr(service, "select_market_data", refuse)
    client = make_live_client(monkeypatch)
    login(client)
    body = {"symbol": "XRP", "timeframe": "4H"}
    monkeypatch.setattr(service, "CHANCES_ENABLED", False)
    before = client.post("/v1/analyze", json=body)
    monkeypatch.setattr(service, "CHANCES_ENABLED", True)
    after = client.post("/v1/analyze", json=body)
    status = 400 if code == ErrorCode.INVALID_SYMBOL else 503
    assert before.status_code == after.status_code == status
    detail = after.json()["detail"]
    assert detail["error"]["code"] == code.value
    assert detail["error"]["message"] == "No live public provider produced valid data."
    batch = client.post("/v1/analyze_batch", json={"requests": [body]}).json()
    assert batch["errors"][0]["detail"] == batch["items"][0]["detail"] == detail
    assert batch["results"] == []
    assert client.app.state.run_store.list_runs() == []
    assert service._PENDING_PREDICTION_ROWS == {}
    assert "chances" not in caplog.text
    assert "chances" not in before.json()["detail"]
    if not enabled_block:
        assert after.content == before.content
        return

    block = detail.pop("chances")
    Chances.model_validate(block)
    assert detail == before.json()["detail"]
    if scenario in {"few", "both"}:
        assert block["raw"]["provider"] == "binance"
        assert block["raw"]["K_used"] > 0
        assert block["join_line"] is None
    elif scenario == "binance_empty":
        assert block["raw"]["provider"] == "okx"
        assert "GENERAL" not in block["raw"]["flags"] and block["age"] is not None
    elif scenario == "gap":
        assert "GAPS" in block["raw"]["flags"]
        assert block["join_line"] == (
            "Phần kiểm tra ở trên dừng lại vì thiếu một đoạn giá. "
            "Ba số dưới đây vẫn tính từ chính coin này."
        )
    elif scenario == "stale":
        assert block["join_line"] == "Phần kiểm tra ở trên dừng lại vì giá đã cũ."
        assert block["title_over"].endswith(": đã qua")
    elif scenario == "okx":
        assert block["raw"]["provider"] == "okx"
        assert {"NO_SPREAD", "OTHER_VENUE", "SHORT_REQUEST"} <= set(block["raw"]["flags"])
    elif scenario == "okx_with_a_hole":
        assert block["raw"]["provider"] == "okx" and block["raw"]["K_used"] > 0
        assert "SHORT_REQUEST" not in block["raw"]["flags"]
    elif scenario == "stopped_pair":
        assert "GENERAL" in block["raw"]["flags"] and block["raw"]["provider"] == "okx"
    elif scenario == "no_book_anywhere":
        assert block["raw"]["K_used"] > 0 and block["age"] is not None
        assert "GAPS" in block["raw"]["flags"] and block["join_line"] is None
        assert block["raw"]["band"] == 0.002 and "NO_SPREAD" in block["raw"]["flags"]
        assert "Đến lúc phân tích" not in block["span_line"]
    elif scenario == "listed":
        assert "GENERAL" in block["raw"]["flags"]
        assert block["span_line"] == "Ở khung 4 giờ, app nhìn xa 24 giờ."
        assert block["age"] is None and block["board"]["over_from_utc"]


def test_long_request_timeout_is_bounded_and_used_after_the_forecast(monkeypatch, market):
    worker_started = Event()
    release_worker = Event()
    worker_done = Event()
    budget = 0.09

    def never_replies(*_args):
        worker_started.set()
        try:
            release_worker.wait(3)
        finally:
            worker_done.set()

    steps = []
    original_result = long_candles.PendingLongCandles.result
    original_stamp = service.stamp_v1

    def result(pending):
        steps.append("long result")
        return original_result(pending)

    def stamp(*args, **kwargs):
        steps.append("forecast")
        return original_stamp(*args, **kwargs)

    monkeypatch.setattr(long_candles, "_collect", never_replies)
    monkeypatch.setattr(long_candles.PendingLongCandles, "result", result)
    monkeypatch.setattr(service, "stamp_v1", stamp)
    monkeypatch.setattr(
        service,
        "start_long_candles",
        lambda *args, **kwargs: long_candles.start_long_candles(
            *args, **kwargs, limit_seconds=budget
        ),
    )
    start = time.monotonic()
    try:
        answer = service.analyze_request(REQUEST, settings=LIVE, run_store=InMemoryRunStore())
        elapsed = time.monotonic() - start
        assert worker_started.is_set() and not worker_done.is_set()
        assert elapsed < 1
        assert "SHORT_REQUEST" in answer["chances"]["raw"]["flags"]
        assert steps == ["forecast", "long result"]
    finally:
        release_worker.set()
        assert worker_done.wait(1)


@pytest.mark.parametrize("refused", [False, True])
def test_estimator_exception_removes_only_the_optional_key(monkeypatch, market, refused):
    def fail(*_args):
        raise RuntimeError("test estimator failure")

    def refuse(*_args, **_kwargs):
        raise ProviderSelectionError(
            ErrorCode.INSUFFICIENT_DATA, "Insufficient candle history.", {}, {}, (market,)
        )

    monkeypatch.setattr(chances, "estimate_shares", fail)
    if refused:
        monkeypatch.setattr(service, "select_market_data", refuse)
        with pytest.raises(HTTPException) as error:
            service.analyze_request(REQUEST, settings=LIVE, run_store=InMemoryRunStore())
        assert error.value.status_code == 503
        assert error.value.detail == error_payload(
            ErrorCode.INSUFFICIENT_DATA,
            "Insufficient candle history.",
            provider_state_snapshot={"provider_state": {}, "data_quality": {}},
        )
    else:
        answer = service.analyze_request(REQUEST, settings=LIVE, run_store=InMemoryRunStore())
        assert "chances" not in answer
        assert service._persistence_work(answer, "STATELESS").prediction_rows


@pytest.mark.parametrize("case", ["fixture", "cadence", "other_quote", "wrong_constants"])
def test_ineligible_requests_omit_chances(monkeypatch, market, tmp_path, case):
    request, settings, kwargs = REQUEST, LIVE, {}
    if case == "fixture":
        settings = Settings(data_mode="fixture")
    elif case == "cadence":
        kwargs = {"deterministic_identity": True, "prediction_origin": "SCHEDULED_SHADOW_EVIDENCE"}
    elif case == "other_quote":
        request = REQUEST.model_copy(update={"symbol": "XRP/USDC"})
    else:
        path = tmp_path / "constants.json"
        path.write_text('{"changed": true}')
        monkeypatch.setattr(service, "load_shares_constants", lambda: load_shares_constants(path))
    start = Mock()
    monkeypatch.setattr(service, "start_long_candles", start)
    store = InMemoryRunStore()
    if case == "other_quote":
        with pytest.raises(HTTPException) as error:
            service.analyze_request(request, settings=settings, run_store=store, **kwargs)
        assert error.value.status_code == 400 and "chances" not in error.value.detail
    else:
        result = service.analyze_request(request, settings=settings, run_store=store, **kwargs)
        assert "chances" not in result
    start.assert_not_called()


def test_live_automation_omits_chances_before_building_evidence(monkeypatch, market):
    monkeypatch.setattr(service, "uuid4", lambda: UUID(int=17))
    isolated = service.analyze_request_isolated
    responses = []

    def analyze(*args, **kwargs):
        result = isolated(*args, **kwargs)
        responses.append(result)
        return result

    monkeypatch.setattr(automation_service, "analyze_request_isolated", analyze)
    app = create_app(LIVE)
    app.state.automation_service = RadarEvidenceService(
        settings=LIVE,
        ledger=InMemoryAutomationLedger(),
        registry=registry(),
        config_loader=lambda: automation_config.load_config(credential_env()),
    )
    response = TestClient(app).post(
        AUTOMATION_PATH, json=request_body(), headers={CREDENTIAL_HEADER: token()}
    )
    assert response.status_code == 200, response.text
    assert len(responses) == 1 and "chances" not in responses[0]
    assert "chances" not in response.text


def test_history_persistence_and_events_do_not_take_chances(monkeypatch, caplog, market):
    sink = events.TelemetrySink()
    monkeypatch.setattr(events, "EVENTS_SINK", sink)
    monkeypatch.setattr(api_app, "EVENTS_SINK", sink)
    store = RecordingStore()
    client = make_live_client(monkeypatch)
    client.app.state.persistence_repository = rest(store)
    login(client)
    current = client.post("/v1/analyze", json={"symbol": "XRP", "timeframe": "4H"})
    assert current.status_code == 200
    payload = current.json()
    run_id = payload["run_id"]
    assert client.app.state.run_store.get(run_id)["chances"] == payload["chances"]
    assert store.raw_bodies and b"chances" not in b"".join(store.raw_bodies)
    assert "chances" not in caplog.text
    assert {"http_request", "analysis_completed", "persistence_receipt"} <= {
        event["event"] for event in sink.events
    }
    assert "chances" not in repr(sink.events)
    for route in ("/v1/runs", f"/v1/analyze/detail/{run_id}"):
        response = client.get(route)
        assert response.status_code == 200
        assert "chances" not in response.text
