"""Exercise both public adapters through the human analysis path, entirely offline."""

import httpx
import pytest

from crypto_probability_engine.adapters import http_client, provider_selection, public_market
from crypto_probability_engine.adapters.public_market import BinancePublicAdapter, OkxPublicAdapter
from crypto_probability_engine.adapters.symbol_universe import clear_symbol_universe_cache
from crypto_probability_engine.api import analysis_service as service
from crypto_probability_engine.config.settings import Settings
from tests.adapters.test_public_market_adapters import binance_rows, okx_payload
from tests.api.test_risk_line_wiring import _analyze
from tests.api.test_risk_line_wiring import frozen_market as frozen_market

BINANCE = "data-api.binance.vision"
OKX = "www.okx.com"


@pytest.fixture(autouse=True)
def clean_caches():
    provider_selection.clear_provider_cache()
    clear_symbol_universe_cache()
    try:
        yield
    finally:
        provider_selection.clear_provider_cache()
        clear_symbol_universe_cache()


def responses(oversized, as_of):
    listing = {
        "symbol": "SOLUSDT", "status": "TRADING", "baseAsset": "SOL", "quoteAsset": "USDT",
    }
    instrument = {
        "instId": "SOL-USDT", "instType": "SPOT", "state": "live",
        "baseCcy": "SOL", "quoteCcy": "USDT",
    }
    rows = binance_rows()
    candles = okx_payload()
    # Both venues close their last confirmed bar on the same UTC four-hour boundary.
    offset = rows[-1][0] - int(as_of.timestamp() * 1000)
    for row, candle in zip(rows, reversed(candles["data"]), strict=True):
        row[0] -= offset
        row[6] -= offset
        candle[0] = str(row[0])
    timestamp = rows[-1][0]
    depth = {"bids": [["120", "2"]], "asks": [["120.5", "2.5"]]}
    ticker = {
        "lastPrice": "120.25", "bidPrice": "120", "askPrice": "120.5",
        "volume": "10000", "quoteVolume": "1200000",
    }
    trade = {
        "id": 1, "price": "120.2", "qty": "0.4", "quoteQty": "48.08",
        "time": timestamp, "isBuyerMaker": False, "isBestMatch": True,
    }
    okx_ticker = {
        "instId": "SOL-USDT", "last": "120.25", "bidPx": "120", "askPx": "120.5",
        "vol24h": "10000", "volCcy24h": "1200000", "ts": str(timestamp),
    }
    okx_trade = {
        "instId": "SOL-USDT", "tradeId": "1", "px": "120.2", "sz": "0.4",
        "side": "buy", "ts": str(timestamp),
    }
    return {
        (BINANCE, "/api/v3/exchangeInfo"): {"symbols": [listing] * (1000 if oversized else 1)},
        (BINANCE, "/api/v3/klines"): rows,
        (BINANCE, "/api/v3/depth"): depth,
        (BINANCE, "/api/v3/ticker/24hr"): ticker,
        (BINANCE, "/api/v3/trades"): [trade],
        (OKX, "/api/v5/public/instruments"): {"code": "0", "data": [instrument]},
        (OKX, "/api/v5/market/candles"): candles,
        (OKX, "/api/v5/market/books"): {"code": "0", "data": [depth]},
        (OKX, "/api/v5/market/ticker"): {"code": "0", "data": [okx_ticker]},
        (OKX, "/api/v5/market/trades"): {"code": "0", "data": [okx_trade]},
    }


def _run_selection(
    monkeypatch, frozen_market, *, oversized=False, prices_down=False, conflict=False
):
    monkeypatch.setattr(http_client, "MAX_RESPONSE_BYTES", 64_000)
    monkeypatch.setattr(public_market, "utc_now", lambda: frozen_market.as_of_utc)
    routes = responses(oversized, frozen_market.as_of_utc)
    if conflict:
        # OKX sends the open candle first. Use the last confirmed bar's low as its close.
        closed = routes[OKX, "/api/v5/market/candles"]["data"][1]
        closed[4] = closed[3]
    seen = set()

    def handler(request):
        key = (request.url.host, request.url.path)
        if key not in routes:
            pytest.fail(f"Unexpected public request {key}")
        seen.add(key)
        if prices_down and key[0] == BINANCE and key[1] != "/api/v3/exchangeInfo":
            return httpx.Response(500, json={"msg": "unavailable"})
        return httpx.Response(200, json=routes[key])

    live = Settings(data_mode="live", provider_priority=("binance", "okx"))
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        public = http_client.PublicHttpClient(
            timeout_seconds=8, max_retries=0, rate_limit_per_min=60, client=client,
        )
        providers = [
            BinancePublicAdapter(settings=live, http_client=public),
            OkxPublicAdapter(settings=live, http_client=public),
        ]

        def select(symbol, timeframe, *, settings):
            selection = provider_selection.select_market_data(
                symbol, timeframe, settings=live, providers=providers
            )
            assert selection.snapshot.provider == ("okx" if prices_down else "binance")
            return selection

        monkeypatch.setattr(service, "select_market_data", select)
        payload = _analyze("4H", symbol="SOL", origin="USER_REQUESTED")

    quality = payload["data_quality"]
    assert quality["symbol_availability"] == ("TO_VERIFY" if oversized else "BOTH_PROVIDERS")
    if oversized:
        assert any("too large" in warning for warning in quality["warnings"])
    if prices_down:
        assert (BINANCE, "/api/v3/klines") in seen
    else:
        assert seen == set(routes)
    return payload


@pytest.mark.parametrize(
    ("oversized", "prices_down"),
    [(True, False), (False, False), (True, True)],
    ids=["oversized-list", "both-listed", "binance-prices-down"],
)
def test_two_venue_selection(monkeypatch, frozen_market, oversized, prices_down):
    payload = _run_selection(
        monkeypatch, frozen_market, oversized=oversized, prices_down=prices_down
    )
    quality = payload["data_quality"]
    if prices_down:
        assert payload["reference_state"]["reason"] == "VENUE_NOT_BINANCE"
        assert quality["data_source"] == "OKX_PUBLIC"
        assert payload["first_screen"]["data"]["text"] == (
            "Sàn chính không dùng được; giá lấy từ OKX."
        )
        assert payload["risk_line"]["reason"] == "VENUE_NOT_BINANCE"
        assert payload["decision_view"]["data"]["reason"] == "PRIMARY_VENUE_ABSENT"
    else:
        assert payload["reference_state"]["status"] == "SERVED"
        assert quality["data_source"] == "CROSS_PROVIDER"
        assert payload["decision_view"]["data"]["venue"] == "cross_provider"
        assert payload["first_screen"]["data"]["text"] == "Giá Binance, đã đối chiếu OKX."
        assert payload["risk_line"]["status"] == "AVAILABLE"


def test_two_venue_conflict(monkeypatch, frozen_market):
    baseline = _run_selection(monkeypatch, frozen_market)
    assert baseline["data_quality"]["data_source"] == "CROSS_PROVIDER"
    provider_selection.clear_provider_cache()
    clear_symbol_universe_cache()
    payload = _run_selection(monkeypatch, frozen_market, conflict=True)
    quality = payload["data_quality"]
    assert quality["cross_provider_state"] == "DATA_CONFLICT"
    assert quality["data_source"] == "BINANCE_PUBLIC"
    data = payload["decision_view"]["data"]
    assert data["state"] == "DEGRADED"
    assert data["venue"] == "binance"
    assert payload["first_screen"]["data"]["text"] == (
        "Hai sàn báo giá lệch nhau quá mức cho phép; app dùng giá của Binance."
    )
    assert data["reason"] == "CROSS_PROVIDER_CONFLICT"
    assert payload["risk_line"]["status"] == "AVAILABLE"
    assert payload["risk_line"] == baseline["risk_line"]
    assert payload["reference_state"]["status"] == "SERVED"
    assert payload["decision_brief"]["action"] == "NO_TRADE"
