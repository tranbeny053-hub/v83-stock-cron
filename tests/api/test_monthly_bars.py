"""Calendar months through public venue selection, HTTP analysis and prediction storage."""

from datetime import UTC, datetime

import httpx
import pytest

from crypto_probability_engine.adapters import http_client, provider_selection, public_market
from crypto_probability_engine.adapters.public_market import BinancePublicAdapter, OkxPublicAdapter
from crypto_probability_engine.api import analysis_service as service
from crypto_probability_engine.config.settings import Settings
from crypto_probability_engine.targets import contract_v1 as tc
from scripts.resolve_outcomes import EXACT_TIMEFRAMES
from tests.adapters.test_public_market_adapters import monthly_payloads
from tests.api.test_risk_line_wiring import frozen_market as frozen_market
from tests.api.test_save_receipt import Acknowledging, client_with
from tests.api.test_two_venue_selection import BINANCE, OKX, responses
from tests.api.test_two_venue_selection import clean_caches as clean_caches

NOW = datetime(2026, 12, 28, tzinfo=UTC)


def _analyze_monthly(
    monkeypatch: pytest.MonkeyPatch, *, closed: int
) -> tuple[httpx.Response, list[dict]]:
    monkeypatch.setattr(public_market, "utc_now", lambda: NOW)
    monkeypatch.setattr(service, "_stamp_clock", lambda: NOW)
    monkeypatch.setattr(service, "utc_now", lambda: NOW)
    routes = responses(False, NOW)
    rows, payload = monthly_payloads(NOW, closed=closed)
    routes[BINANCE, "/api/v3/klines"] = rows
    routes[OKX, "/api/v5/market/candles"] = payload
    saved: list[dict] = []

    class Repository(Acknowledging):
        def save_prediction(self, row):
            saved.append(dict(row))
            return super().save_prediction(row)

    def handler(request):
        return httpx.Response(200, json=routes[request.url.host, request.url.path])

    live = Settings(data_mode="live", provider_priority=("binance", "okx"))
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        public = http_client.PublicHttpClient(
            timeout_seconds=8, max_retries=0, rate_limit_per_min=60, client=client
        )
        providers = [
            BinancePublicAdapter(settings=live, http_client=public),
            OkxPublicAdapter(settings=live, http_client=public),
        ]

        def select(symbol, timeframe, *, settings):
            return provider_selection.select_market_data(
                symbol, timeframe, settings=live, providers=providers
            )

        monkeypatch.setattr(service, "select_market_data", select)
        response = client_with(Repository()).post(
            "/v1/analyze", json={"symbol": "SOL", "timeframe": "1M"}
        )
    return response, saved


def test_monthly_analysis_and_saved_horizon(monkeypatch: pytest.MonkeyPatch) -> None:
    response, saved = _analyze_monthly(monkeypatch, closed=24)
    assert response.status_code == 200, response.text
    payload = response.json()
    quality = payload["data_quality"]
    assert quality["data_source"] == "CROSS_PROVIDER"
    assert quality["cross_provider_state"] == "COHERENT"
    times = payload["decision_view"]["time"]
    assert times["reference_close_utc"] == "2026-12-01T00:00:00Z"
    assert times["horizon_end_utc"] == "2027-06-01T00:00:00Z"
    assert payload["decision_brief"]["action"] == "NO_TRADE"
    horizons = payload["probability_state"]["horizons"]
    assert "H_primary" in horizons
    for horizon in horizons.values():
        assert horizon["p_up_frac"] + horizon["p_down_frac"] + horizon["p_timeout_frac"] == 1.0
    assert "risk_line" not in payload
    assert (payload.get("reference_state") or {}).get("status") != "SERVED"

    (row,) = saved
    assert row["normalized_symbol"] == "SOL/USDT"
    assert row["timeframe"] == "1M"
    assert row["reference_close_utc"] == times["reference_close_utc"]
    assert row["horizon_end_utc"] == times["horizon_end_utc"]
    assert not set(tc.STAMP_FIELDS).intersection(row)
    assert tc.classify_row(row) == tc.CLASS_V0_LEGACY
    assert "1M" not in EXACT_TIMEFRAMES


def test_monthly_analysis_refuses_too_little_history(monkeypatch: pytest.MonkeyPatch) -> None:
    response, saved = _analyze_monthly(monkeypatch, closed=23)
    assert response.status_code == 503
    error = response.json()["detail"]["error"]
    assert error["code"] == "PROVIDER_DEGRADED"
    quality = error["provider_state_snapshot"]["data_quality"]
    assert quality["data_source"] == "UNAVAILABLE"
    assert quality["provider_failures"] == {
        "binance": "INSUFFICIENT_DATA: Insufficient candle history.",
        "okx": "INSUFFICIENT_DATA: Insufficient candle history.",
    }
    assert saved == []
