"""Audit finding F5 (2026-12-29): a remembered market answer ends when its open candle closes.

The app remembers each exchange's answer for five minutes. An analysis one minute after a candle
closed was given the answer from before the close: the older candle was shown as the newest, and the
descriptive reference, whose history is always fetched fresh, was refused for not matching it.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

from crypto_probability_engine.adapters import candle_history, provider_selection, public_market
from crypto_probability_engine.adapters.provider_selection import clear_provider_cache
from crypto_probability_engine.adapters.types import MarketCandle, MarketSnapshot, ProviderStatus
from crypto_probability_engine.api import analysis_service
from crypto_probability_engine.api.schemas import AnalysisRequest
from crypto_probability_engine.config.settings import Settings
from crypto_probability_engine.normalizers.bar_time import bar_close
from crypto_probability_engine.normalizers.symbols import normalize_symbol
from crypto_probability_engine.persistence.run_store import InMemoryRunStore

TTL_SECONDS = 300
BTC = normalize_symbol("BTC")


class Clock:
    def __init__(self) -> None:
        self.now = datetime(2027, 1, 5, tzinfo=UTC)

    def utc(self) -> datetime:
        return self.now

    def monotonic(self) -> float:
        return self.now.timestamp()


@pytest.fixture
def clock(monkeypatch) -> Iterator[Clock]:
    clock = Clock()
    monkeypatch.setattr(provider_selection, "utc_now", clock.utc)
    monkeypatch.setattr(provider_selection, "time", SimpleNamespace(monotonic=clock.monotonic))
    clear_provider_cache()
    yield clock
    clear_provider_cache()


class Exchange:
    """Answers with the candles closed by now, less the ``lag`` newest ones."""

    name = "binance"

    def __init__(self, clock: Clock, opens: datetime, *, lag: int = 0) -> None:
        self.clock, self.opens, self.lag, self.calls = clock, opens, lag, 0

    def fetch_market_snapshot(self, symbol, timeframe: str) -> MarketSnapshot:
        self.calls += 1
        candles, opened = [], self.opens
        while bar_close(opened, timeframe) <= self.clock.now:
            closed = bar_close(opened, timeframe)
            candles.append(MarketCandle(opened, closed, 1.0, 1.0, 1.0, 1.0, 1.0))
            opened = closed
        return MarketSnapshot(
            provider=self.name, normalized_symbol=symbol.display, timeframe=timeframe,
            candles=tuple(candles[: len(candles) - self.lag]), order_book=None,
            as_of_utc=self.clock.now, source_status=ProviderStatus.OK,
        )


def ask(exchange: Exchange, timeframe: str, ttl: int = TTL_SECONDS) -> MarketSnapshot:
    return provider_selection._fetch_with_cache(  # noqa: SLF001
        exchange, BTC, timeframe, ttl_seconds=ttl
    )


# (time frame, a candle's opening long before, the close that is crossed)
CLOSES = [
    ("15m", datetime(2027, 1, 4, 18, tzinfo=UTC), datetime(2027, 1, 5, 7, 15, tzinfo=UTC)),
    ("1H", datetime(2026, 12, 31, 12, tzinfo=UTC), datetime(2027, 1, 1, tzinfo=UTC)),
    ("4H", datetime(2027, 1, 1, tzinfo=UTC), datetime(2027, 1, 5, 8, tzinfo=UTC)),
    ("1D", datetime(2026, 12, 20, tzinfo=UTC), datetime(2027, 1, 5, tzinfo=UTC)),
    ("1W", datetime(2026, 11, 2, tzinfo=UTC), datetime(2027, 1, 4, tzinfo=UTC)),
    ("1M", datetime(2026, 1, 1, tzinfo=UTC), datetime(2027, 1, 1, tzinfo=UTC)),
    ("1M", datetime(2026, 1, 1, tzinfo=UTC), datetime(2027, 3, 1, tzinfo=UTC)),
    ("1M", datetime(2026, 1, 1, tzinfo=UTC), datetime(2027, 5, 1, tzinfo=UTC)),
]


@pytest.mark.parametrize(("timeframe", "opens", "close"), CLOSES)
def test_the_answer_from_before_a_close_is_not_used_after_it(
    clock, timeframe, opens, close
) -> None:
    exchange = Exchange(clock, opens)
    clock.now = close - timedelta(minutes=1)
    before = ask(exchange, timeframe)
    assert before.candles[-1].close_time_utc < close
    clock.now = close + timedelta(minutes=1)
    after = ask(exchange, timeframe)
    assert exchange.calls == 2, "two minutes later, well inside the five-minute memory"
    assert after.candles[-1].close_time_utc == close


@pytest.mark.parametrize(("timeframe", "opens", "close"), CLOSES)
def test_inside_one_candle_the_answer_is_remembered_for_the_five_minutes(
    clock, timeframe, opens, close
) -> None:
    exchange = Exchange(clock, opens)
    clock.now = close + timedelta(minutes=1)
    first = ask(exchange, timeframe)
    clock.now = close + timedelta(minutes=5, seconds=59)
    assert ask(exchange, timeframe) is first and exchange.calls == 1
    clock.now = close + timedelta(minutes=6)
    ask(exchange, timeframe)
    assert exchange.calls == 2, "the five minutes still end it"


def test_the_memory_ends_at_the_close_itself(clock) -> None:
    exchange = Exchange(clock, datetime(2027, 1, 4, tzinfo=UTC))
    close = datetime(2027, 1, 5, 8, tzinfo=UTC)
    clock.now = close - timedelta(minutes=2)
    first = ask(exchange, "1H")
    clock.now = close - timedelta(microseconds=1)
    assert ask(exchange, "1H") is first
    clock.now = close
    assert ask(exchange, "1H").candles[-1].close_time_utc == close


def test_an_answer_that_already_lacks_the_newest_candle_is_not_remembered(clock) -> None:
    """Just after a close an exchange may answer without the candle that closed. The next analysis
    asks again instead of keeping that answer for five minutes."""

    exchange = Exchange(clock, datetime(2027, 1, 4, tzinfo=UTC), lag=1)
    clock.now = datetime(2027, 1, 5, 8, 0, 5, tzinfo=UTC)
    assert ask(exchange, "1H").candles[-1].close_time_utc == datetime(2027, 1, 5, 7, tzinfo=UTC)
    exchange.lag = 0
    clock.now = datetime(2027, 1, 5, 8, 0, 20, tzinfo=UTC)
    assert ask(exchange, "1H").candles[-1].close_time_utc == datetime(2027, 1, 5, 8, tzinfo=UTC)


def test_an_answer_without_candles_is_not_remembered_and_zero_still_means_never(clock) -> None:
    empty = Exchange(clock, clock.now)
    assert ask(empty, "1H").candles == ()
    ask(empty, "1H")
    assert empty.calls == 2
    exchange = Exchange(clock, datetime(2027, 1, 4, tzinfo=UTC))
    ask(exchange, "1H", ttl=0)
    ask(exchange, "1H", ttl=0)
    assert exchange.calls == 2


@pytest.mark.parametrize(
    ("timeframe", "seconds", "close"),
    [
        ("1H", 3600, datetime(2027, 1, 1, tzinfo=UTC)),
        ("15m", 900, datetime(2027, 1, 5, 7, 15, tzinfo=UTC)),
    ],
)
def test_the_reference_is_served_on_both_sides_of_a_close(
    clock, monkeypatch, timeframe, seconds, close
) -> None:
    """The audit's own case, end to end: BTC, one minute before and one minute after a close."""

    def answer(self, *, path, params, **_other):
        if path.endswith("exchangeInfo"):
            return {"symbols": [{"baseAsset": "BTC", "quoteAsset": "USDT", "status": "TRADING"}]}
        if path.endswith("klines"):
            forming = int(clock.now.timestamp()) // seconds
            first = forming - params["limit"] + 1
            return [
                [bar * seconds * 1000, "1", "1", "1", "1", "9"] for bar in range(first, forming + 1)
            ]
        return {"bids": [["1", "200"]], "asks": [["1.001", "200"]]}

    monkeypatch.setattr(public_market.PublicHttpClient, "get_json", answer)
    for module in (public_market, candle_history, analysis_service):
        monkeypatch.setattr(module, "utc_now", clock.utc)
    monkeypatch.setattr(analysis_service, "_stamp_clock", clock.utc)
    settings = Settings(
        data_mode="live", provider_priority=("binance",), candle_cache_ttl_seconds=TTL_SECONDS
    )
    seen = []
    for minutes in (-1, 1):
        clock.now = close + timedelta(minutes=minutes)
        payload = analysis_service.analyze_request(
            AnalysisRequest(symbol="BTC", timeframe=timeframe),
            settings=settings, run_store=InMemoryRunStore(),
        )
        state = payload["reference_state"]
        work = analysis_service._persistence_work(payload, "OK")  # noqa: SLF001
        seen.append((state["status"], state["reason"], len(work.prediction_rows)))
    assert seen == [("SERVED", None, 0), ("SERVED", None, 0)]


@pytest.mark.parametrize("thin", [False, True])
def test_asking_again_when_the_loss_figure_is_old_counts_from_the_next_close(
    clock, monkeypatch, thin
) -> None:
    """The page offers a new analysis from ``age.old_from_utc`` on. The answer remembered from a
    minute before the close must not come back then. Only an exchange that has no row for the new
    candle yet (``thin``) can still give the older close, and then the answer says itself that its
    figure is old already."""

    seconds, rows_missing = 4 * 3600, 0

    def answer(self, *, path, params, **_other):
        if path.endswith("exchangeInfo"):
            return {"symbols": [{"baseAsset": "SOL", "quoteAsset": "USDT", "status": "TRADING"}]}
        if path.endswith("klines"):
            newest = int(clock.now.timestamp()) // seconds - rows_missing
            return [
                [bar * seconds * 1000, *[str(100 + bar % 3)] * 4, "9"]
                for bar in range(newest - params["limit"] + 1, newest + 1)
            ]
        return {"bids": [["1", "200"]], "asks": [["1.001", "200"]]}

    monkeypatch.setattr(public_market.PublicHttpClient, "get_json", answer)
    for module in (public_market, candle_history, analysis_service):
        monkeypatch.setattr(module, "utc_now", clock.utc)
    monkeypatch.setattr(analysis_service, "_stamp_clock", clock.utc)
    settings = Settings(
        data_mode="live", provider_priority=("binance",), candle_cache_ttl_seconds=TTL_SECONDS
    )

    def age() -> dict:
        payload = analysis_service.analyze_request(
            AnalysisRequest(symbol="SOL", timeframe="4H"),
            settings=settings, run_store=InMemoryRunStore(),
        )
        assert payload["risk_line"]["status"] == "AVAILABLE"
        return payload["board_display"]["age"]

    clock.now = datetime(2027, 1, 5, 7, 59, tzinfo=UTC)
    before = age()
    assert before == {
        "from_utc": "2027-01-05T04:00:00Z", "old_from_utc": "2027-01-05T08:03:00Z",
        "over_from_utc": "2027-01-06T04:00:00Z",
    }
    clock.now = datetime.fromisoformat(before["old_from_utc"])
    rows_missing = int(thin)
    after = age()
    if thin:
        assert after == before and datetime.fromisoformat(after["old_from_utc"]) <= clock.now
        rows_missing = 0  # The row is there: the very next question gets it.
        after = age()
    assert after["from_utc"] == "2027-01-05T08:00:00Z"
    assert datetime.fromisoformat(after["old_from_utc"]) > clock.now
