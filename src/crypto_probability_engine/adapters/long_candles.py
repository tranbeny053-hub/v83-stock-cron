"""Fetch the candles an exchange lists for the display-only percentages.

The strict candle history adapter deliberately refuses holes and short lists. Both are
useful for percentages.
The 15 daemon slots cover one board press (five coins, three timeframes), with no queue or
shutdown join. An expired worker keeps its slot until its in-flight HTTP call unwinds.
The public client uses its normal connection pooling. Each worker clears provider stats and
disables single-flight so human analyses never wait to share a background request.
"""

from __future__ import annotations

import threading
import time
from collections import OrderedDict, deque
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from crypto_probability_engine.adapters.http_client import PROVIDER_COALESCING, PublicHttpClient
from crypto_probability_engine.adapters.mappers import (
    BINANCE_BASE_URL,
    OKX_BASE_URL,
    map_interval,
    parse_binance_candles,
    parse_okx_candles,
    provider_symbol,
)
from crypto_probability_engine.adapters.types import MarketCandle
from crypto_probability_engine.config.settings import Settings
from crypto_probability_engine.normalizers.bar_time import bar_close
from crypto_probability_engine.normalizers.symbols import NormalizedSymbol
from crypto_probability_engine.telemetry.events import CURRENT_PROVIDER_STATS

LONG_BARS = 800
LONG_TIMEFRAMES = frozenset({"15m", "1H", "4H"})
LONG_LIMIT_SECONDS = 2.0

_PLACES = threading.BoundedSemaphore(15)
_OKX_PAGE_SIZE = 300
# OKX counts about 40 candle requests in two seconds for one address, and the analyses of a press
# need up to 30 of them. Three long requests of three pages, one coin's worth, are what is left:
# a request asks for no page after two seconds, so any two seconds see those of the last four. Only
# a page whose connection takes longer than that to open leaves later.
_OKX_STARTS: deque[float] = deque(maxlen=3)
_OKX_STARTS_SECONDS = 4.0
_OKX_LOCK = threading.Lock()
# Whole answers are kept until their timeframe's next close, because till then the same request can
# bring nothing new. A second press then waits for nothing and counts over the same history, and on
# OKX the next coins get their turn. Four boards of five coins, three timeframes each.
_KEPT_ANSWERS = 60
_KEPT: OrderedDict[tuple[str, str, str], LongCandles] = OrderedDict()
_KEPT_LOCK = threading.Lock()


@dataclass(frozen=True)
class LongCandles:
    provider: str
    timeframe: str
    candles: tuple[MarketCandle, ...]
    finer: Mapping[str, tuple[MarketCandle, ...]]


class PendingLongCandles:
    def __init__(self, deadline: float) -> None:
        self._deadline = deadline
        self._done = threading.Event()
        self._lock = threading.Lock()
        self._answer: LongCandles | None = None

    def result(self) -> LongCandles | None:
        """Wait until the request's time is over at most; return what is there by then."""
        self._done.wait(max(0.0, self._deadline - time.monotonic()))
        with self._lock:
            return self._answer

    def _publish(self, answer: LongCandles) -> None:
        with self._lock:
            self._answer = answer


def start_long_candles(
    symbol: NormalizedSymbol,
    timeframe: str,
    *,
    provider: str,
    settings: Settings,
    limit_seconds: float = LONG_LIMIT_SECONDS,
) -> PendingLongCandles:
    """Start one background fetch immediately if a slot is free."""
    deadline = time.monotonic() + min(limit_seconds, LONG_LIMIT_SECONDS)
    pending = PendingLongCandles(deadline)
    if (
        provider not in {"binance", "okx"}
        or timeframe not in LONG_TIMEFRAMES
        or limit_seconds <= 0
        or _from_kept(pending, (provider, symbol.display, timeframe))
        or (provider == "okx" and not _okx_has_room())
        or not _PLACES.acquire(blocking=False)
    ):
        pending._done.set()
        return pending

    def work() -> None:
        CURRENT_PROVIDER_STATS.set(None)
        PROVIDER_COALESCING.set(False)
        try:
            _collect(pending, symbol, timeframe, provider, settings, deadline)
        except Exception:
            # An optional finer series can fail after the main series has been published.
            pass
        finally:
            _PLACES.release()
            pending._done.set()

    try:
        threading.Thread(target=work, name="ucpe-long-candles", daemon=True).start()
    except RuntimeError:
        _PLACES.release()
        pending._done.set()
    return pending


def _from_kept(pending: PendingLongCandles, key: tuple[str, str, str]) -> bool:
    with _KEPT_LOCK:
        answer = _KEPT.get(key)
        if answer is None:
            return False
        if datetime.now(UTC) >= bar_close(answer.candles[-1].close_time_utc, answer.timeframe):
            del _KEPT[key]
            return False
        _KEPT.move_to_end(key)
    pending._publish(answer)
    return True


def _keep(symbol: NormalizedSymbol, answer: LongCandles) -> None:
    if not answer.candles:
        return
    with _KEPT_LOCK:
        _KEPT[answer.provider, symbol.display, answer.timeframe] = answer
        _KEPT.move_to_end((answer.provider, symbol.display, answer.timeframe))
        if len(_KEPT) > _KEPT_ANSWERS:
            _KEPT.popitem(last=False)


def _okx_has_room() -> bool:
    now = time.monotonic()
    with _OKX_LOCK:
        if len(_OKX_STARTS) == 3 and now - _OKX_STARTS[0] < _OKX_STARTS_SECONDS:
            return False
        _OKX_STARTS.append(now)
        return True


def _collect(
    pending: PendingLongCandles,
    symbol: NormalizedSymbol,
    timeframe: str,
    provider: str,
    settings: Settings,
    deadline: float,
) -> None:
    client = PublicHttpClient.from_settings(settings)
    client.max_retries = 0
    fetch = _binance_candles if provider == "binance" else _okx_candles
    try:
        candles = fetch(client, symbol, timeframe, deadline)
        answer = LongCandles(provider, timeframe, candles, {})
        pending._publish(answer)
        # The estimator asks for them below 30 hourly returns; a jump or a halt takes some away.
        if timeframe == "1H" and len(candles) < 60:
            finer = fetch(client, symbol, "15m", deadline)
            answer = LongCandles(provider, timeframe, candles, {"15m": finer})
            pending._publish(answer)
        _keep(symbol, answer)
    finally:
        if client.client is not None:
            client.client.close()


def _binance_candles(
    client: PublicHttpClient, symbol: NormalizedSymbol, timeframe: str, deadline: float
) -> tuple[MarketCandle, ...]:
    payload = _get_json(
        client,
        deadline,
        base_url=BINANCE_BASE_URL,
        path="/api/v3/klines",
        params={
            "symbol": provider_symbol(symbol, "binance"),
            "interval": map_interval(timeframe, "binance"),
            "limit": LONG_BARS + 1,
        },
        provider="binance",
    )
    return parse_binance_candles(payload, timeframe=timeframe)[-LONG_BARS:]


def _okx_candles(
    client: PublicHttpClient, symbol: NormalizedSymbol, timeframe: str, deadline: float
) -> tuple[MarketCandle, ...]:
    instrument = provider_symbol(symbol, "okx")
    bar = map_interval(timeframe, "okx")
    after: int | None = None
    by_open: dict[datetime, MarketCandle] = {}
    for _ in range(3):
        params: dict[str, object] = {"instId": instrument, "bar": bar, "limit": _OKX_PAGE_SIZE}
        if after is not None:
            params["after"] = str(after)
        payload = _get_json(
            client,
            deadline,
            base_url=OKX_BASE_URL,
            path="/api/v5/market/candles",
            params=params,
            provider="okx",
        )
        for candle in parse_okx_candles(payload, timeframe=timeframe):
            if by_open.setdefault(candle.open_time_utc, candle) != candle:
                raise ValueError("OKX pages disagree about a candle.")
        rows = payload["data"]
        if rows:
            opens = [int(row[0]) for row in rows]
            if after is not None and max(opens) >= after:
                raise ValueError("OKX page is not strictly older.")
            after = min(opens)
        if len(rows) < _OKX_PAGE_SIZE or len(by_open) >= LONG_BARS:
            break
    else:
        raise ValueError("OKX pages ended before the requested history or the start of trading.")
    return tuple(by_open[opened] for opened in sorted(by_open)[-LONG_BARS:])


def _get_json(
    client: PublicHttpClient,
    deadline: float,
    *,
    base_url: str,
    path: str,
    params: Mapping[str, object],
    provider: str,
) -> Any:
    # Nothing is sent after the deadline. An answer on its way may still come: on a busy server the
    # analysis itself takes longer than that, and then it costs nobody a wait.
    if time.monotonic() >= deadline:
        raise TimeoutError
    return client.get_json(base_url=base_url, path=path, params=params, provider=provider)
