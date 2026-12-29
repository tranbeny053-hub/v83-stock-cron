"""The loss line and first screen belong only to the current human analysis response."""

from __future__ import annotations

import hashlib
import json
from copy import deepcopy
from dataclasses import replace
from unittest.mock import Mock, create_autospec
from uuid import UUID, uuid4

import pytest
from jsonschema import Draft202012Validator
from pydantic import ValidationError

from crypto_probability_engine.api import analysis_service as service
from crypto_probability_engine.api import save_receipt
from crypto_probability_engine.automation.contract import RadarEvidenceRequest, build_radar_evidence
from crypto_probability_engine.oos.pair_context import OOSArm, build_oos_pair_context
from tests.api.test_lean_reference_wiring import _analyze, _response_validator, _setup
from tests.api.test_save_receipt import (
    FORECAST,
    Acknowledging,
    InlineExecutor,
    Store,
    client_with,
    rest,
)
from tests.detail.test_decision_view import BUILD_INFO

# Pins the entire frozen OFF response. Update only for a deliberate response change.
BASE_RESPONSE_SHA256 = {
    "BTC": "856058b54978565ede005bd59de1fe035ed51f55984a4778be07a710f6b9c9b3",
    "XRP": "fbc76a8b06f4e9842614a7ee5f5ee958a6ecf9846c8fbd323d280dc27c76dd99",
}
# What the board gets only beside an available loss line.
BESIDE_THE_FIGURE = ("example", "loss_note")


@pytest.fixture(autouse=True)
def frozen_market(monkeypatch):
    # The shared setup freezes the market, run ID, stamp clock and stage timings.
    snapshot = _setup(monkeypatch)
    monkeypatch.setattr(service, "_reference_history_adapter", lambda settings: None)
    monkeypatch.setattr(service, "_PERSISTENCE_EXECUTOR", InlineExecutor())
    monkeypatch.setattr(save_receipt, "SAVE_RECEIPTS", save_receipt.SaveReceipts())
    for name in (
        "_PENDING_PREDICTION_ROWS",
        "_PENDING_FEATURE_SNAPSHOT_ROWS",
        "_PENDING_DERIVATIVES_SNAPSHOT_ROWS",
        "_PENDING_DERIVATIVES_SNAPSHOT_REQUIRED",
    ):
        monkeypatch.setattr(service, name, {})
    return snapshot


@pytest.mark.parametrize("symbol", ["BTC", "XRP"])
def test_default_off_and_whole_response_unchanged(monkeypatch, symbol):
    assert service.RISK_LINE_ENABLED is True
    # The pinned response hashes cover the OFF baseline.
    monkeypatch.setattr(service, "RISK_LINE_ENABLED", False)
    off = _analyze(symbol=symbol)
    assert "risk_line" not in off
    baseline = off.copy()
    assert baseline.pop("first_screen")["schema"] == "first-screen.v1"
    board = baseline.pop("board_display")
    assert board["schema"] == "board-display.v1"
    assert [board[part] for part in BESIDE_THE_FIGURE] == [None, None]
    canonical = json.dumps(baseline, sort_keys=True, separators=(",", ":")).encode()
    assert hashlib.sha256(canonical).hexdigest() == BASE_RESPONSE_SHA256[symbol]
    monkeypatch.setattr(service, "RISK_LINE_ENABLED", True)
    on = _analyze(symbol=symbol)
    _response_validator().validate(on)
    assert on["analysis_hash"] == off["analysis_hash"]
    assert on["decision_brief"]["action"] == "NO_TRADE"
    assert on["gate_result"]["hard_blocks"]
    assert on.pop("risk_line")["status"] == "AVAILABLE"
    # The board's example and note stand beside the line's figure; nothing else follows.
    assert on["board_display"]["example"]["amount_vnd"] == 1_000_000
    for part in BESIDE_THE_FIGURE:
        assert on["board_display"].pop(part) and off["board_display"].pop(part) is None
    assert on == off


@pytest.mark.parametrize("symbol", ["BTC", "XRP"])
def test_persistence_work_and_held_payload_unchanged(monkeypatch, symbol):
    analyze = Mock(wraps=service.analyze_request)
    monkeypatch.setattr(service, "analyze_request", analyze)

    def run():
        payload = _analyze(symbol=symbol)
        store = analyze.call_args.kwargs["run_store"]
        held = deepcopy(store.get(payload["run_id"]))
        work = service._persistence_work(payload, payload["debug"]["persistence_status"])
        return payload, held, work

    monkeypatch.setattr(service, "RISK_LINE_ENABLED", False)
    off, held_off, work_off = run()
    monkeypatch.setattr(service, "RISK_LINE_ENABLED", True)
    on, held_on, work_on = run()
    assert work_on == work_off
    assert held_on.pop("risk_line") == on.pop("risk_line")
    for payload in (held_on, held_off, on, off):
        for part in BESIDE_THE_FIGURE:
            payload["board_display"].pop(part)
    assert held_on == held_off
    assert on == off


def test_analysis_completed_event_unchanged(monkeypatch):
    emit = Mock()
    monkeypatch.setattr(service, "emit", emit)

    def run():
        payload = _analyze()
        emit.reset_mock()
        service.record_analysis_event(payload, prediction_origin="USER_REQUESTED")
        emit.assert_called_once()
        assert emit.call_args.args == ("analysis_completed",)
        return payload, emit.call_args.kwargs

    monkeypatch.setattr(service, "RISK_LINE_ENABLED", False)
    _, off = run()
    monkeypatch.setattr(service, "RISK_LINE_ENABLED", True)
    payload, on = run()
    assert on.keys() == off.keys() == {
        "request_id", "run_id", "symbol", "timeframe", "prediction_origin", "data_source",
        "is_live_data", "persistence_status", "provider_ms", "quant_ms", "gate_ms", "news_ms",
        "present_ms", "total_ms", "provider_exchanges", "provider_coalesced", "provider_retries",
        "provider_deadline_hits", "provider_exchange_max_ms",
    }
    assert on == off
    assert_absent(on, payload["risk_line"])


def test_same_line_for_lean_heuristic_and_distributional(monkeypatch):
    monkeypatch.setattr(service, "RISK_LINE_ENABLED", True)
    lean = _analyze()
    assert lean["reference_state"]["status"] == "SERVED"
    distributional = _analyze(methodology="distributional-v1")
    monkeypatch.setattr(service, "LEAN_REFERENCE_ENABLED", False)
    heuristic = _analyze()
    assert lean["risk_line"] == heuristic["risk_line"] == distributional["risk_line"]


def test_provider_degraded_does_not_change_the_line_or_gates(monkeypatch):
    select = service.select_market_data

    def degraded(*args, **kwargs):
        selection = select(*args, **kwargs)
        selection.provider_state["status"] = "PROVIDER_DEGRADED"
        return selection

    monkeypatch.setattr(service, "select_market_data", degraded)
    monkeypatch.setattr(service, "RISK_LINE_ENABLED", False)
    off = _analyze(symbol="XRP")
    monkeypatch.setattr(service, "RISK_LINE_ENABLED", True)
    on = _analyze(symbol="XRP")
    assert on["provider_state"]["status"] == "PROVIDER_DEGRADED"
    assert on.pop("risk_line")["status"] == "AVAILABLE"
    for part in BESIDE_THE_FIGURE:
        assert on["board_display"].pop(part) and off["board_display"].pop(part) is None
    assert on == off


@pytest.mark.parametrize(
    "kwargs",
    [
        {"timeframe": "15m", "symbol": "XRP"},
        {"timeframe": "1H", "symbol": "XRP"},
        {"isolated": True},
        {"deterministic": True},
        {"origin": "SCHEDULED_SHADOW_EVIDENCE", "deterministic": True},
        {"origin": "CONTROLLED_SMOKE"},
    ],
)
def test_out_of_scope_has_no_key(monkeypatch, kwargs):
    _setup(monkeypatch, timeframe=kwargs.get("timeframe", "4H"))
    monkeypatch.setattr(service, "RISK_LINE_ENABLED", True)
    response = _analyze(**kwargs)
    assert "risk_line" not in response
    if "timeframe" not in kwargs:
        assert "first_screen" not in response
        assert "board_display" not in response


def test_non_usdt_quote(monkeypatch):
    # Normalization currently rejects BTC/USDC before the service reaches the scope check.
    symbol = replace(service.normalize_symbol("BTC"), quote="USDC", display="BTC/USDC")
    monkeypatch.setattr(service, "normalize_symbol", lambda raw: symbol)
    monkeypatch.setattr(service, "RISK_LINE_ENABLED", True)
    assert "risk_line" not in _analyze(symbol="BTC/USDC")


def test_oos_arm(monkeypatch, frozen_market):
    monkeypatch.setattr(service, "RISK_LINE_ENABLED", True)
    selected = service.select_market_data(service.normalize_symbol("BTC"), "4H", settings=None)
    pair = build_oos_pair_context(
        market_snapshot=frozen_market,
        provider_state=selected.provider_state,
        data_quality=selected.data_quality,
        resolved_skill_evidence={
            "verdict": "INSUFFICIENT_EVIDENCE",
            "n": 0,
            "observed_directional_rate": None,
        },
        information_cutoff=frozen_market.as_of_utc,
        decision_band_frac=0.002,
    )
    response = _analyze(origin="SCHEDULED_SHADOW_EVIDENCE", pair_context=pair, arm=OOSArm.BASELINE)
    assert "risk_line" not in response
    assert "first_screen" not in response
    assert "board_display" not in response


def test_radar_evidence_is_byte_identical(monkeypatch):
    monkeypatch.setattr(service, "uuid4", lambda: UUID(int=101))

    def body():
        analysis = _analyze(isolated=True)
        assert "risk_line" not in analysis
        assert "first_screen" not in analysis
        assert "board_display" not in analysis
        evidence = build_radar_evidence(
            analysis,
            request=RadarEvidenceRequest(
                "BTC/USDT", "4H", "ec1dbb40-bf38-4fa9-9121-a08d0e21b960", 30000
            ),
            build_info=BUILD_INFO,
            issued_at_utc="2026-06-06T12:00:03Z",
        )
        return json.dumps(evidence, separators=(",", ":"), allow_nan=False).encode()

    monkeypatch.setattr(service, "RISK_LINE_ENABLED", False)
    off = body()
    monkeypatch.setattr(service, "RISK_LINE_ENABLED", True)
    assert body() == off


def test_unexpected_failure_only_affects_the_line(monkeypatch):
    def fail(**kwargs):
        raise RuntimeError("unexpected calculation error")

    monkeypatch.setattr(service, "RISK_LINE_ENABLED", False)
    off = _analyze()
    monkeypatch.setattr(service, "RISK_LINE_ENABLED", True)
    monkeypatch.setattr(service, "build_risk_line", fail)
    on = _analyze()
    _response_validator().validate(on)
    block = on.pop("risk_line")
    assert block["status"] == "UNAVAILABLE"
    assert block["reason"] == "IMPLAUSIBLE_SCALE"
    assert on == off


def test_malformed_block_only_affects_the_line(monkeypatch):
    monkeypatch.setattr(service, "RISK_LINE_ENABLED", False)
    off = _analyze()
    monkeypatch.setattr(service, "RISK_LINE_ENABLED", True)
    monkeypatch.setattr(service, "build_risk_line", lambda **kwargs: {"status": "AVAILABLE"})
    on = _analyze()
    _response_validator().validate(on)
    assert on.pop("risk_line") == service.unavailable_risk_line("IMPLAUSIBLE_SCALE")
    assert on == off


@pytest.mark.parametrize("symbol", ["BTC", "XRP"])
def test_single_and_batch(monkeypatch, symbol):
    monkeypatch.setattr(service, "RISK_LINE_ENABLED", True)
    monkeypatch.setattr(service, "uuid4", uuid4)
    client = client_with(None)
    request = {"symbol": symbol, "timeframe": "4H"}
    single = client.post("/v1/analyze", json=request)
    batch = client.post("/v1/analyze_batch", json={"requests": [request]})
    assert single.status_code == batch.status_code == 200
    for response in (single.json(), batch.json()["results"][0]):
        assert response["normalized_symbol"] == f"{symbol}/USDT"
        assert (response["reference_state"]["status"] == "SERVED") == (symbol == "BTC")
        assert response["risk_line"]["status"] == "AVAILABLE"
        assert response["first_screen"]["schema"] == "first-screen.v1"
        assert (response["first_screen"]["old_chances"] is None) == (symbol == "BTC")


class RecordingStore(Store):
    def __init__(self):
        super().__init__()
        self.bodies = []
        self.raw_bodies = []

    def __call__(self, request):
        if request.content:
            self.bodies.append(json.loads(request.content))
            self.raw_bodies.append(request.content)
        return super().__call__(request)


def record_writes(monkeypatch, repository):
    writes = []

    def instrument(name, method):
        def capture(*args, **kwargs):
            writes.append((name, deepcopy(args), deepcopy(kwargs)))
            return method(*args, **kwargs)

        monkeypatch.setattr(repository, name, create_autospec(method, side_effect=capture))

    for name in dir(repository):
        if name.startswith("save_"):
            instrument(name, getattr(repository, name))
    return writes


def assert_absent(value, block):
    if isinstance(value, dict):
        for key, child in value.items():
            assert_absent(key, block)
            assert_absent(child, block)
    elif isinstance(value, (list, tuple)):
        for item in value:
            assert_absent(item, block)
    elif isinstance(value, str):
        for token in ("risk_line", *block["display"].values(), str(block["loss_frac"])):
            assert token not in value
    else:
        assert value != block["loss_frac"]


@pytest.mark.parametrize("symbol", ["BTC", "XRP"])
@pytest.mark.parametrize("use_rest", [False, True])
def test_all_writes_and_reopened_detail_exclude_risk_line(monkeypatch, symbol, use_rest):
    monkeypatch.setattr(service, "RISK_LINE_ENABLED", True)
    store = RecordingStore()
    repository = rest(store) if use_rest else Acknowledging()
    writes = record_writes(monkeypatch, repository)
    client = client_with(repository)
    response = client.post("/v1/analyze", json={"symbol": symbol, "timeframe": "4H"})
    assert response.status_code == 200
    payload = response.json()
    block = payload["risk_line"]
    assert block["status"] == "AVAILABLE"
    names = {name for name, _, _ in writes}
    if use_rest:
        # The REST writer's notes are sent beside its own methods (persistence/note_writes.py).
        assert store.sent("POST", "analysis_timeframe_results") == 1
        assert store.sent("POST", "provider_observations") == 1
    else:
        assert {"save_timeframe_result", "save_provider_observation"} <= names
    if use_rest and symbol == "XRP":
        assert "save_forecast_bundle" in names
        assert store.sent("POST", FORECAST) == 1
    else:
        assert {"save_run", "save_run_detail"} <= names
        if symbol == "XRP":
            assert {"save_prediction", "save_feature_snapshot"} <= names
    detail = client.get(f"/v1/analyze/detail/{payload['run_id']}")
    assert detail.status_code == 200
    assert detail.json()["run_id"] == payload["run_id"]
    if use_rest:
        assert store.bodies
    assert_absent((writes, store.bodies, detail.json()), block)

    assert "first_screen" not in detail.json() and "board_display" not in detail.json()
    assert payload.pop("first_screen")["schema"] == "first-screen.v1"

    # Same frozen run through a fresh repository, with only the optional builder absent.
    monkeypatch.setattr(service, "build_first_screen", lambda **kwargs: None)
    monkeypatch.setattr(save_receipt, "SAVE_RECEIPTS", save_receipt.SaveReceipts())
    other = RecordingStore()
    repo = rest(other) if use_rest else Acknowledging()
    without_writes = record_writes(monkeypatch, repo)
    second = client_with(repo).post("/v1/analyze", json={"symbol": symbol, "timeframe": "4H"})
    assert second.status_code == 200
    without = second.json()
    assert without["analysis_hash"] == payload["analysis_hash"]
    assert without == payload
    assert without_writes == writes
    assert other.raw_bodies == store.raw_bodies


@pytest.mark.parametrize("timeframe", ["15m", "1H", "4H", "1D", "1W", "1M"])
def test_first_screen_all_human_timeframes(monkeypatch, timeframe):
    _setup(monkeypatch, timeframe=timeframe)
    payload = _analyze(timeframe, symbol="XRP")
    _response_validator().validate(payload)
    assert payload["first_screen"]["schema"] == "first-screen.v1"
    assert "first_screen" not in payload["detail_view"]
    monkeypatch.setattr(service, "build_first_screen", lambda **kwargs: None)
    without = _analyze(timeframe, symbol="XRP")
    assert without["analysis_hash"] == payload["analysis_hash"]
    assert without == {key: value for key, value in payload.items() if key != "first_screen"}


@pytest.mark.parametrize("builder", [Mock(side_effect=RuntimeError), Mock(return_value={})])
def test_first_screen_failure_only_omits_the_display(monkeypatch, builder):
    expected = _analyze()
    expected.pop("first_screen")
    monkeypatch.setattr(service, "build_first_screen", builder)
    actual = _analyze()
    builder.assert_called_once()
    _response_validator().validate(actual)
    assert actual == expected


def test_first_screen_validators_reject_malformed_blocks():
    payload = _analyze(symbol="XRP")
    screen = payload["first_screen"]
    old = screen["old_chances"]
    validator = Draft202012Validator(_response_validator().schema["properties"]["first_screen"])
    validator.validate(screen)
    for invalid in (
        {**screen, "extra": True},
        {k: v for k, v in screen.items() if k != "no_trade"},
        {**screen, "schema": "first-screen.v2"},
        {**screen, "data": {**screen["data"], "tone": "neutral"}},
        {**screen, "data": {**screen["data"], "extra": 0}},
        {**screen, "no_trade": {**screen["no_trade"], "reason_lines": []}},
        {**screen, "no_trade": {**screen["no_trade"], "extra": True}},
        {**screen, "old_chances": {**old, "extra": True}},
        {**screen, "old_chances": {**old, "rows": old["rows"][:2]}},
        {**screen, "old_chances": {**old, "rows": [["one"]] * 3}},
        {**screen, "old_chances": {**old, "lines": ["only one"]}},
    ):
        assert not validator.is_valid(invalid)
        with pytest.raises(ValidationError):
            service.FirstScreen.model_validate(invalid)
