from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest

from crypto_probability_engine.adapters import public_market
from crypto_probability_engine.adapters.http_client import PublicHttpClient
from crypto_probability_engine.adapters.mappers import (
    map_interval,
    parse_binance_candles,
    parse_binance_symbol_universe,
    parse_okx_candles,
    parse_okx_symbol_universe,
)
from crypto_probability_engine.adapters.public_market import BinancePublicAdapter, OkxPublicAdapter
from crypto_probability_engine.adapters.types import ProviderError
from crypto_probability_engine.config.defaults import min_history_for
from crypto_probability_engine.config.settings import Settings
from crypto_probability_engine.normalizers.symbols import normalize_symbol
from crypto_probability_engine.validation.market_data import (
    DataValidationError,
    validate_market_snapshot,
)
from tests.fixtures.market_data import FIXED_NOW, make_snapshot


def public_client(handler: httpx.MockTransport) -> PublicHttpClient:
    return PublicHttpClient(
        timeout_seconds=8.0,
        max_retries=0,
        rate_limit_per_min=60,
        client=httpx.Client(transport=handler),
        sleep_func=lambda _: None,
    )


def epoch_millis(value: datetime) -> int:
    return int(value.timestamp() * 1000)


def binance_rows(*, count: int = 202, timeframe_seconds: int = 14_400) -> list[list[Any]]:
    start = datetime.now(UTC) - timedelta(seconds=count * timeframe_seconds)
    rows: list[list[Any]] = []
    for idx in range(count):
        open_time = start + timedelta(seconds=idx * timeframe_seconds)
        close_time = open_time + timedelta(seconds=timeframe_seconds)
        close = "99999.0" if idx == count - 1 else str(100.05 + idx * 0.1)
        rows.append(
            [
                epoch_millis(open_time),
                str(100.0 + idx * 0.1),
                str(101.0 + idx * 0.1),
                str(99.0 + idx * 0.1),
                close,
                str(1000.0 + idx),
                epoch_millis(close_time) - 1,
                "0",
                0,
                "0",
                "0",
                "0",
            ]
        )
    return rows


def okx_payload(*, count: int = 202, timeframe_seconds: int = 14_400) -> dict:
    start = datetime.now(UTC) - timedelta(seconds=count * timeframe_seconds)
    rows: list[list[Any]] = []
    for idx in range(count):
        open_time = start + timedelta(seconds=idx * timeframe_seconds)
        confirm = "0" if idx == count - 1 else "1"
        close = "99999.0" if confirm == "0" else str(100.05 + idx * 0.1)
        rows.append(
            [
                str(epoch_millis(open_time)),
                str(100.0 + idx * 0.1),
                str(101.0 + idx * 0.1),
                str(99.0 + idx * 0.1),
                close,
                str(1000.0 + idx),
                "0",
                "0",
                confirm,
            ]
        )
    return {"code": "0", "data": list(reversed(rows))}


def test_interval_mapping_is_provider_specific() -> None:
    assert map_interval("1H", "binance") == "1h"
    assert map_interval("4H", "binance") == "4h"
    assert map_interval("1M", "binance") == "1M"
    assert map_interval("1H", "okx") == "1H"
    assert map_interval("4H", "okx") == "4H"
    assert map_interval("1D", "okx") == "1Dutc"
    assert map_interval("1W", "okx") == "1Wutc"
    assert map_interval("1M", "okx") == "1Mutc"
    with pytest.raises(ProviderError):
        map_interval("2H", "binance")


def test_binance_mapper_drops_last_in_progress_row() -> None:
    candles = parse_binance_candles(binance_rows(), timeframe="4H")
    assert len(candles) == 201
    assert candles[-1].close != 99999.0
    assert candles[-1].close_time_utc == candles[-1].open_time_utc + timedelta(hours=4)


def test_okx_mapper_reverses_and_drops_unconfirmed_row() -> None:
    candles = parse_okx_candles(okx_payload(), timeframe="4H")
    assert len(candles) == 201
    assert candles[-1].close != 99999.0
    assert candles == tuple(sorted(candles, key=lambda candle: candle.open_time_utc))
    assert candles[-1].close_time_utc == candles[-1].open_time_utc + timedelta(hours=4)


def test_binance_public_adapter_fetches_keyless_public_snapshot() -> None:
    rows = binance_rows()
    seen_paths: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_paths.append(request.url.path)
        assert request.url.host == "data-api.binance.vision"
        if request.url.path == "/api/v3/klines":
            assert request.url.params["symbol"] == "BTCUSDT"
            assert request.url.params["interval"] == "4h"
            return httpx.Response(200, json=rows)
        if request.url.path == "/api/v3/depth":
            assert request.url.params["symbol"] == "BTCUSDT"
            assert request.url.params["limit"] == "100"
            return httpx.Response(
                200,
                json={
                    "lastUpdateId": 1,
                    "bids": [["120.0", "2.0"]],
                    "asks": [["120.5", "2.5"]],
                },
            )
        if request.url.path == "/api/v3/ticker/24hr":
            assert request.url.params["symbol"] == "BTCUSDT"
            return httpx.Response(
                200,
                json={
                    "lastPrice": "120.25",
                    "bidPrice": "120.0",
                    "askPrice": "120.5",
                    "volume": "10000",
                    "quoteVolume": "1200000",
                },
            )
        if request.url.path == "/api/v3/trades":
            assert request.url.params["symbol"] == "BTCUSDT"
            return httpx.Response(
                200,
                json=[
                    {
                        "id": 1,
                        "price": "120.2",
                        "qty": "0.4",
                        "quoteQty": "48.08",
                        "time": epoch_millis(datetime.now(UTC)),
                        "isBuyerMaker": False,
                        "isBestMatch": True,
                    }
                ],
            )
        return httpx.Response(404)

    adapter = BinancePublicAdapter(
        settings=Settings(data_mode="live"),
        http_client=public_client(httpx.MockTransport(handler)),
    )
    snapshot = adapter.fetch_market_snapshot(normalize_symbol("BTC"), "4H")
    validate_market_snapshot(snapshot, min_bars=200)

    assert snapshot.provider == "binance"
    assert snapshot.normalized_symbol == "BTC/USDT"
    assert seen_paths == [
        "/api/v3/klines",
        "/api/v3/depth",
        "/api/v3/ticker/24hr",
        "/api/v3/trades",
    ]
    assert snapshot.resource_statuses["ticker"]["status"] == "OK"
    assert snapshot.resource_statuses["trades"]["status"] == "OK"
    assert snapshot.derived_metrics["spread_bps"]["status"] == "OK"
    assert snapshot.derived_metrics["recent_trade_buy_sell_pressure"]["status"] == "OK"


def test_okx_public_adapter_fetches_keyless_public_snapshot() -> None:
    payload = okx_payload()
    seen_paths: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_paths.append(request.url.path)
        assert request.url.host == "www.okx.com"
        if request.url.path == "/api/v5/market/candles":
            assert request.url.params["instId"] == "BTC-USDT"
            assert request.url.params["bar"] == "4H"
            return httpx.Response(200, json=payload)
        if request.url.path == "/api/v5/market/books":
            assert request.url.params["instId"] == "BTC-USDT"
            assert request.url.params["sz"] == "100"
            return httpx.Response(
                200,
                json={
                    "code": "0",
                    "data": [
                        {
                            "bids": [["120.0", "2.0", "0", "1"]],
                            "asks": [["120.5", "2.5", "0", "1"]],
                        }
                    ],
                },
            )
        if request.url.path == "/api/v5/market/ticker":
            assert request.url.params["instId"] == "BTC-USDT"
            return httpx.Response(
                200,
                json={
                    "code": "0",
                    "data": [
                        {
                            "instId": "BTC-USDT",
                            "last": "120.25",
                            "bidPx": "120.0",
                            "askPx": "120.5",
                            "vol24h": "10000",
                            "volCcy24h": "1200000",
                            "ts": str(epoch_millis(datetime.now(UTC))),
                        }
                    ],
                },
            )
        if request.url.path == "/api/v5/market/trades":
            assert request.url.params["instId"] == "BTC-USDT"
            return httpx.Response(
                200,
                json={
                    "code": "0",
                    "data": [
                        {
                            "instId": "BTC-USDT",
                            "tradeId": "1",
                            "px": "120.2",
                            "sz": "0.4",
                            "side": "buy",
                            "ts": str(epoch_millis(datetime.now(UTC))),
                        }
                    ],
                },
            )
        return httpx.Response(404)

    adapter = OkxPublicAdapter(
        settings=Settings(data_mode="live"),
        http_client=public_client(httpx.MockTransport(handler)),
    )
    snapshot = adapter.fetch_market_snapshot(normalize_symbol("BTC"), "4H")
    validate_market_snapshot(snapshot, min_bars=200)

    assert snapshot.provider == "okx"
    assert snapshot.normalized_symbol == "BTC/USDT"
    assert seen_paths == [
        "/api/v5/market/candles",
        "/api/v5/market/books",
        "/api/v5/market/ticker",
        "/api/v5/market/trades",
    ]
    assert snapshot.resource_statuses["ticker"]["status"] == "OK"
    assert snapshot.resource_statuses["trades"]["status"] == "OK"
    assert snapshot.derived_metrics["spread_bps"]["status"] == "OK"
    assert snapshot.derived_metrics["recent_trade_buy_sell_pressure"]["status"] == "OK"


def monthly_payloads(as_of: datetime, *, closed: int = 29) -> tuple[list[list[Any]], dict]:
    """Walk backwards from the open month, keeping each venue's row order and flags."""
    rows = binance_rows(count=closed + 1)
    payload = okx_payload(count=closed + 1)
    current = datetime(as_of.year, as_of.month, 1, tzinfo=UTC)
    end = (current + timedelta(days=31)).replace(day=1)
    for row, candle in zip(reversed(rows), payload["data"], strict=True):
        row[0] = epoch_millis(current)
        row[6] = epoch_millis(end) - 1
        candle[0] = str(row[0])
        end = current
        current = (current - timedelta(days=1)).replace(day=1)
    return rows, payload


@pytest.mark.parametrize(
    "now",
    [
        datetime(2026, 12, 28, tzinfo=UTC),
        datetime(2027, 3, 1, 0, 0, 5, tzinfo=UTC),
        datetime(2028, 2, 29, 23, 59, tzinfo=UTC),
        datetime(2027, 1, 31, tzinfo=UTC),
    ],
)
def test_monthly_public_adapter_limits_use_per_timeframe_history(monkeypatch, now) -> None:
    monkeypatch.setattr(public_market, "utc_now", lambda: now)
    rows, payload = monthly_payloads(now)
    seen_limits: dict[str, str] = {}

    def binance_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v3/klines":
            seen_limits["binance"] = request.url.params["limit"]
            assert request.url.params["interval"] == "1M"
            return httpx.Response(200, json=rows)
        if request.url.path == "/api/v3/depth":
            return httpx.Response(
                200,
                json={"bids": [["120.0", "2.0"]], "asks": [["120.5", "2.5"]]},
            )
        return httpx.Response(404)

    def okx_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v5/market/candles":
            seen_limits["okx"] = request.url.params["limit"]
            assert request.url.params["bar"] == "1Mutc"
            return httpx.Response(200, json=payload)
        if request.url.path == "/api/v5/market/books":
            return httpx.Response(
                200,
                json={
                    "code": "0",
                    "data": [
                        {
                            "bids": [["120.0", "2.0", "0", "1"]],
                            "asks": [["120.5", "2.5", "0", "1"]],
                        }
                    ],
                },
            )
        return httpx.Response(404)

    symbol = normalize_symbol("BTC")
    binance = BinancePublicAdapter(
        settings=Settings(data_mode="live"),
        http_client=public_client(httpx.MockTransport(binance_handler)),
    )
    okx = OkxPublicAdapter(
        settings=Settings(data_mode="live"),
        http_client=public_client(httpx.MockTransport(okx_handler)),
    )

    binance_snapshot = binance.fetch_market_snapshot(symbol, "1M")
    okx_snapshot = okx.fetch_market_snapshot(symbol, "1M")

    assert seen_limits == {
        "binance": str(min_history_for("1M") + 5),
        "okx": str(min_history_for("1M") + 5),
    }
    validate_market_snapshot(binance_snapshot)
    validate_market_snapshot(okx_snapshot)
    for snapshot in (binance_snapshot, okx_snapshot):
        assert snapshot.as_of_utc == now
        assert len(snapshot.candles) == len(rows) - 1
        for candle, row, following in zip(snapshot.candles, rows[:-1], rows[1:], strict=True):
            assert candle.open_time_utc == datetime.fromtimestamp(row[0] / 1000, UTC)
            assert candle.close_time_utc == datetime.fromtimestamp(following[0] / 1000, UTC)
        assert snapshot.candles[-1].close_time_utc == datetime(now.year, now.month, 1, tzinfo=UTC)


@pytest.mark.parametrize("grid", ["missing-month", "30-day", "utc-plus-eight"])
def test_monthly_snapshot_refuses_nonadjacent_bars(grid: str) -> None:
    _, payload = monthly_payloads(FIXED_NOW)
    rows = payload["data"]
    if grid == "missing-month":
        del rows[10]
    elif grid == "30-day":
        current = datetime(FIXED_NOW.year, FIXED_NOW.month, 1, tzinfo=UTC)
        for index, row in enumerate(rows):
            row[0] = str(epoch_millis(current - timedelta(days=30 * index)))
    else:
        for row in rows:
            row[0] = str(int(row[0]) - 8 * 60 * 60 * 1000)

    snapshot = replace(
        make_snapshot(provider="okx", timeframe="1M"),
        candles=parse_okx_candles(payload, timeframe="1M"),
    )
    with pytest.raises(DataValidationError, match="exactly adjacent"):
        validate_market_snapshot(snapshot)


@pytest.mark.parametrize("provider", ["binance", "okx"])
def test_candle_mapper_preserves_unknown_timeframe_error(provider: str) -> None:
    with pytest.raises(ProviderError, match="Unsupported timeframe") as excinfo:
        if provider == "binance":
            parse_binance_candles(binance_rows(count=2), timeframe="2H")
        else:
            parse_okx_candles(okx_payload(count=2), timeframe="2H")
    assert excinfo.value.code == "SCHEMA_VALIDATION_FAILED"
    assert excinfo.value.provider == provider


def test_public_client_maps_429_to_typed_provider_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, json={"msg": "too many requests"})

    client = public_client(httpx.MockTransport(handler))
    with pytest.raises(ProviderError) as excinfo:
        client.get_json(
            base_url="https://data-api.binance.vision",
            path="/api/v3/klines",
            params={"symbol": "BTCUSDT"},
            provider="binance",
        )
    assert excinfo.value.code == "PROVIDER_DEGRADED"


def test_symbol_universe_mappers_keep_only_live_spot_usdt_pairs() -> None:
    binance = parse_binance_symbol_universe(
        {
            "symbols": [
                {
                    "symbol": "SOLUSDT",
                    "baseAsset": "SOL",
                    "quoteAsset": "USDT",
                    "status": "TRADING",
                },
                {"symbol": "SOLEUR", "baseAsset": "SOL", "quoteAsset": "EUR", "status": "TRADING"},
                {"symbol": "OLDUSDT", "baseAsset": "OLD", "quoteAsset": "USDT", "status": "BREAK"},
            ]
        }
    )
    okx = parse_okx_symbol_universe(
        {
            "code": "0",
            "data": [
                {
                    "instType": "SPOT",
                    "instId": "SOL-USDT",
                    "baseCcy": "SOL",
                    "quoteCcy": "USDT",
                    "state": "live",
                },
                {
                    "instType": "SPOT",
                    "instId": "SOL-EUR",
                    "baseCcy": "SOL",
                    "quoteCcy": "EUR",
                    "state": "live",
                },
                {
                    "instType": "SWAP",
                    "instId": "SOL-USDT-SWAP",
                    "baseCcy": "SOL",
                    "quoteCcy": "USDT",
                    "state": "live",
                },
            ],
        }
    )

    assert binance == frozenset({"SOL/USDT"})
    assert okx == frozenset({"SOL/USDT"})


def test_public_client_maps_timeout_to_typed_provider_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.TimeoutException("timeout", request=request)

    client = public_client(httpx.MockTransport(handler))
    with pytest.raises(ProviderError) as excinfo:
        client.get_json(
            base_url="https://data-api.binance.vision",
            path="/api/v3/klines",
            params={"symbol": "BTCUSDT"},
            provider="binance",
        )
    assert excinfo.value.code == "PROVIDER_DEGRADED"


def test_binance_malformed_payload_maps_to_typed_error() -> None:
    with pytest.raises(ProviderError) as excinfo:
        parse_binance_candles([["not enough fields"], ["dropped as progress"]], timeframe="4H")
    assert excinfo.value.code == "SCHEMA_VALIDATION_FAILED"


def test_okx_invalid_payload_maps_to_typed_error() -> None:
    with pytest.raises(ProviderError) as excinfo:
        parse_okx_candles({"code": "51001", "data": []}, timeframe="4H")
    assert excinfo.value.code == "INVALID_SYMBOL"


def test_okx_rate_limit_is_not_an_unknown_symbol() -> None:
    # 50011 is "too many requests": the page would tell the owner that the coin does not exist.
    with pytest.raises(ProviderError) as limited:
        parse_okx_candles({"code": "50011", "data": []}, timeframe="4H")
    assert limited.value.code == "PROVIDER_DEGRADED"


def test_binance_requests_trading_spot_universe_and_filters_usdt() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/v3/exchangeInfo"
        assert sorted(request.url.params.multi_items()) == [
            ("permissions", "SPOT"),
            ("showPermissionSets", "false"),
            ("symbolStatus", "TRADING"),
        ]
        symbols = [
            {"symbol": "SOLUSDT", "baseAsset": "SOL", "quoteAsset": "USDT", "status": "TRADING"},
            {"symbol": "SOLEUR", "baseAsset": "SOL", "quoteAsset": "EUR", "status": "TRADING"},
            {"symbol": "OLDUSDT", "baseAsset": "OLD", "quoteAsset": "USDT", "status": "BREAK"},
        ]
        return httpx.Response(200, json={"symbols": symbols})

    adapter = BinancePublicAdapter(
        settings=Settings(data_mode="live"),
        http_client=public_client(httpx.MockTransport(handler)),
    )
    assert adapter.fetch_symbol_universe().symbols == frozenset({"SOL/USDT"})
