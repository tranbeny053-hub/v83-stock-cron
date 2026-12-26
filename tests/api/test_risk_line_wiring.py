"""The optional loss line belongs only to the current human analysis response."""

from __future__ import annotations

import json
from copy import deepcopy
from dataclasses import replace
from unittest.mock import create_autospec
from uuid import UUID, uuid4

import pytest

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


@pytest.fixture(autouse=True)
def frozen_market(monkeypatch):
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
    assert service.RISK_LINE_ENABLED is False
    off = _analyze(symbol=symbol)
    assert "risk_line" not in off
    monkeypatch.setattr(service, "RISK_LINE_ENABLED", True)
    on = _analyze(symbol=symbol)
    _response_validator().validate(on)
    assert on["analysis_hash"] == off["analysis_hash"]
    assert on["decision_brief"]["action"] == "NO_TRADE"
    assert on["gate_result"]["hard_blocks"]
    assert on.pop("risk_line")["status"] == "AVAILABLE"
    assert on == off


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
    off = _analyze(symbol="XRP")
    monkeypatch.setattr(service, "RISK_LINE_ENABLED", True)
    on = _analyze(symbol="XRP")
    assert on["provider_state"]["status"] == "PROVIDER_DEGRADED"
    assert on.pop("risk_line")["status"] == "AVAILABLE"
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
    assert "risk_line" not in _analyze(**kwargs)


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


def test_radar_evidence_is_byte_identical(monkeypatch):
    monkeypatch.setattr(service, "uuid4", lambda: UUID(int=101))

    def body():
        analysis = _analyze(isolated=True)
        assert "risk_line" not in analysis
        evidence = build_radar_evidence(
            analysis,
            request=RadarEvidenceRequest(
                "BTC/USDT", "4H", "ec1dbb40-bf38-4fa9-9121-a08d0e21b960", 30000
            ),
            build_info=BUILD_INFO,
            issued_at_utc="2026-06-06T12:00:03Z",
        )
        return json.dumps(evidence, separators=(",", ":"), allow_nan=False).encode()

    off = body()
    monkeypatch.setattr(service, "RISK_LINE_ENABLED", True)
    assert body() == off


def test_unexpected_failure_only_affects_the_line(monkeypatch):
    def fail(**kwargs):
        raise RuntimeError("unexpected calculation error")

    off = _analyze()
    monkeypatch.setattr(service, "RISK_LINE_ENABLED", True)
    monkeypatch.setattr(service, "build_risk_line", fail)
    on = _analyze()
    _response_validator().validate(on)
    block = on.pop("risk_line")
    assert block["status"] == "UNAVAILABLE"
    assert block["reason"] == "IMPLAUSIBLE_SCALE"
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


class RecordingStore(Store):
    def __init__(self):
        super().__init__()
        self.bodies = []

    def __call__(self, request):
        if request.content:
            self.bodies.append(json.loads(request.content))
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
