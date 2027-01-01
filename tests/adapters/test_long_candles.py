from __future__ import annotations

import subprocess
import sys
import threading
import time
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import httpx
import pytest

from crypto_probability_engine.adapters import http_client, long_candles
from crypto_probability_engine.adapters.long_candles import start_long_candles
from crypto_probability_engine.config.settings import Settings
from crypto_probability_engine.normalizers.symbols import normalize_symbol
from crypto_probability_engine.telemetry.events import CURRENT_PROVIDER_STATS, new_provider_stats

BTC = normalize_symbol("BTC")
SETTINGS = Settings(provider_max_retries=3)
START_MS = 1_700_000_000_000
STEP_MS = 900_000


def _open(index: int) -> int:
    return START_MS + index * STEP_MS


def _binance_rows(indices) -> list[list]:
    return [[_open(i), "10", "11", "9", "10", "0", _open(i + 1) - 1] for i in indices]


def _okx_rows(indices, *, unconfirmed: int | None = None) -> list[list[str]]:
    return [
        [str(_open(i)), "10", "11", "9", "10", "0", "0", "0", "0" if i == unconfirmed else "1"]
        for i in indices
    ]


def _okx_page(rows: list) -> httpx.Response:
    return httpx.Response(200, json={"code": "0", "data": rows})


@pytest.fixture(autouse=True)
def nothing_asked_of_okx_yet():
    long_candles._OKX_STARTS.clear()


@pytest.fixture
def use_pool(monkeypatch):
    monkeypatch.setattr(http_client, "_POOL", None)
    monkeypatch.setattr(http_client, "_environment_proxies", lambda: {})

    def install(handler):
        seen = []

        def record(request):
            seen.append((request.url.host, request.url.path, dict(request.url.params)))
            return handler(len(seen))

        monkeypatch.setattr(http_client, "_POOL_FACTORY", lambda: httpx.MockTransport(record))
        return seen

    yield install
    http_client.close_pool()


def test_binance_requests_801_once_and_keeps_holes_and_zero_volume(use_pool) -> None:
    rows = _binance_rows(i for i in range(802) if i != 3)
    seen = use_pool(lambda _: httpx.Response(200, json=rows))

    result = start_long_candles(BTC, "15m", provider="binance", settings=SETTINGS).result()

    assert seen == [
        (
            "data-api.binance.vision",
            "/api/v3/klines",
            {
                "symbol": "BTCUSDT",
                "interval": "15m",
                "limit": "801",
            },
        ),
    ]
    assert result is not None
    assert (result.provider, result.timeframe, result.finer) == ("binance", "15m", {})
    assert len(result.candles) == 800
    assert result.candles[-1].open_time_utc.timestamp() * 1000 == _open(800)
    assert result.candles[3].open_time_utc - result.candles[2].open_time_utc == timedelta(
        minutes=30
    )
    assert all(candle.volume == 0 for candle in result.candles)


def test_okx_requests_three_strictly_older_pages_and_keeps_the_latest_800(use_pool) -> None:
    pages = [
        _okx_rows(range(899, 599, -1), unconfirmed=899),
        _okx_rows(range(599, 299, -1)),
        _okx_rows(range(299, -1, -1)),
    ]
    seen = use_pool(lambda count: _okx_page(pages[count - 1]))

    result = start_long_candles(BTC, "15m", provider="okx", settings=SETTINGS).result()

    params = {"instId": "BTC-USDT", "bar": "15m", "limit": "300"}
    url = ("www.okx.com", "/api/v5/market/candles")
    assert seen == [
        (*url, params),
        (*url, {**params, "after": str(_open(600))}),
        (*url, {**params, "after": str(_open(300))}),
    ]
    assert result is not None
    assert [candle.open_time_utc.timestamp() * 1000 for candle in result.candles] == [
        _open(index) for index in range(99, 899)
    ]


@pytest.mark.parametrize("count", [0, 5])
def test_okx_short_or_empty_first_page_is_a_complete_answer(use_pool, count) -> None:
    seen = use_pool(lambda _: _okx_page(_okx_rows(range(count * 2, 0, -2))))

    result = start_long_candles(BTC, "15m", provider="okx", settings=SETTINGS).result()

    assert len(seen) == 1
    assert result is not None
    assert len(result.candles) == count
    if count:
        assert result.candles[0].volume == 0
        assert result.candles[1].open_time_utc - result.candles[0].open_time_utc == timedelta(
            minutes=30
        )


@pytest.mark.parametrize("count", [0, 5])
def test_okx_stops_if_a_later_page_marks_the_beginning(use_pool, count) -> None:
    first = _okx_rows(range(399, 99, -1))
    last = _okx_rows(range(99, 99 - count, -1))
    seen = use_pool(lambda page: _okx_page(first if page == 1 else last))

    result = start_long_candles(BTC, "15m", provider="okx", settings=SETTINGS).result()

    assert len(seen) == 2
    assert result is not None
    assert len(result.candles) == 300 + count


@pytest.mark.parametrize("failure", ["http", "refused", "same_page", "disagree"])
def test_okx_discards_the_whole_answer_when_a_later_page_fails(use_pool, failure) -> None:
    first = _okx_rows(range(399, 99, -1))
    overlapping = _okx_rows(range(100, -1, -1))
    overlapping[0][4] = "10.5"
    later = {
        "http": httpx.Response(503),
        "refused": httpx.Response(200, json={"code": "51001", "data": []}),
        "same_page": _okx_page(first),
        "disagree": _okx_page(overlapping),
    }
    seen = use_pool(lambda count: _okx_page(first) if count == 1 else later[failure])

    assert start_long_candles(BTC, "15m", provider="okx", settings=SETTINGS).result() is None
    assert len(seen) == 2


def test_okx_gets_three_long_requests_in_four_seconds_and_binance_all(
    use_pool, monkeypatch
) -> None:
    seen = use_pool(lambda _: _okx_page(_okx_rows(range(5, 0, -1))))
    clock = [100.0]
    monkeypatch.setattr(long_candles, "time", SimpleNamespace(monotonic=lambda: clock[0]))

    def start(provider="okx"):
        pending = start_long_candles(BTC, "4H", provider=provider, settings=SETTINGS)
        assert pending._done.wait(1.0)
        return pending.result()

    assert all(start() is not None for _ in range(3))
    assert start() is None and len(seen) == 3
    clock[0] += 3.9
    assert start() is None and len(seen) == 3
    clock[0] += 0.2
    assert start() is not None and len(seen) == 4
    assert [start("binance") for _ in range(5)] == [None] * 5 and len(seen) == 9


@pytest.mark.parametrize("count, finer_status", [(20, 200), (20, 503), (59, 200), (60, 200)])
def test_young_hourly_history_uses_the_same_budget_for_15m(use_pool, count, finer_status) -> None:
    rows = _binance_rows(range(count + 1))
    finer_rows = _binance_rows(range(801))
    seen = use_pool(
        lambda page: httpx.Response(
            200 if page == 1 else finer_status,
            json=rows if page == 1 else finer_rows,
        )
    )

    result = start_long_candles(BTC, "1H", provider="binance", settings=SETTINGS).result()

    assert result is not None
    assert len(result.candles) == count
    assert seen[0][2] == {"symbol": "BTCUSDT", "interval": "1h", "limit": "801"}
    if count < 60:
        assert seen[1][2] == {"symbol": "BTCUSDT", "interval": "15m", "limit": "801"}
    assert len(seen) == (2 if count < 60 else 1)
    assert len(result.finer.get("15m", ())) == (800 if count < 60 and finer_status == 200 else 0)


def test_worker_uses_the_pool_without_retries_stats_or_single_flight(use_pool, monkeypatch) -> None:
    seen = use_pool(lambda _: httpx.Response(503))

    def unexpected(*args):
        pytest.fail("Long candles entered single-flight")

    monkeypatch.setattr(http_client._SINGLE_FLIGHT, "run", unexpected)
    stats = new_provider_stats()
    stats_token = CURRENT_PROVIDER_STATS.set(stats)
    coalescing_token = http_client.PROVIDER_COALESCING.set(True)
    try:
        result = start_long_candles(BTC, "4H", provider="binance", settings=SETTINGS).result()
        assert CURRENT_PROVIDER_STATS.get() is stats
        assert http_client.PROVIDER_COALESCING.get() is True
    finally:
        http_client.PROVIDER_COALESCING.reset(coalescing_token)
        CURRENT_PROVIDER_STATS.reset(stats_token)

    assert result is None
    assert len(seen) == 1
    assert stats == new_provider_stats()


@pytest.mark.parametrize(("provider", "timeframe"), [("other", "15m"), ("binance", "1D")])
def test_unsupported_requests_never_use_a_worker(use_pool, provider, timeframe) -> None:
    seen = use_pool(lambda _: httpx.Response(503))
    assert start_long_candles(BTC, timeframe, provider=provider, settings=SETTINGS).result() is None
    assert seen == []


@pytest.mark.parametrize("timeframe", ["15m", "1H"])
def test_nobody_waits_past_the_deadline_but_a_late_answer_counts(use_pool, timeframe) -> None:
    entered = threading.Event()

    def slow(count):
        if timeframe == "15m" or count == 2:
            entered.set()
            time.sleep(0.55)
        return httpx.Response(200, json=_binance_rows(range(21)))

    use_pool(slow)
    limit = 0.15
    started = time.monotonic()
    pending = start_long_candles(
        BTC, timeframe, provider="binance", settings=SETTINGS, limit_seconds=limit
    )
    assert entered.wait(0.5)
    time.sleep(limit + 0.03)
    reading = time.monotonic()
    result = pending.result()

    assert time.monotonic() - reading < 0.1
    assert time.monotonic() - started < limit + 0.2
    assert not pending._done.is_set()
    if timeframe == "1H":
        assert result is not None and len(result.candles) == 20 and result.finer == {}
    else:
        assert result is None
    # An analysis that is still at work then takes what has come meanwhile, without a wait.
    assert pending._done.wait(1.0)
    late = pending.result()
    assert late is not None and len(late.candles) == 20
    assert len(late.finer.get("15m", ())) == (20 if timeframe == "1H" else 0)


def test_no_page_is_sent_after_the_deadline(use_pool) -> None:
    def slow(count):
        time.sleep(0.2)
        return _okx_page(_okx_rows(range(900 - 300 * count, 600 - 300 * count, -1)))

    seen = use_pool(slow)
    pending = start_long_candles(BTC, "4H", provider="okx", settings=SETTINGS, limit_seconds=0.1)
    assert pending._done.wait(1.0)
    assert pending.result() is None and len(seen) == 1


def test_surplus_requests_get_no_worker_and_a_finished_slot_is_reused(use_pool) -> None:
    release = threading.Event()

    def block(_):
        release.wait(2.0)
        return httpx.Response(200, json=_binance_rows(range(6)))

    seen = use_pool(block)

    def start():
        return start_long_candles(BTC, "4H", provider="binance", settings=SETTINGS)

    workers = [start() for _ in range(15)]
    try:
        surplus = start()
        assert surplus._done.is_set()
        assert surplus.result() is None
    finally:
        release.set()
        assert all(job._done.wait(1.0) for job in workers)

    assert len(seen) == 15
    assert all(job.result() is not None for job in workers)
    assert start().result() is not None
    assert len(seen) == 16


def _until_now(timeframe: str, count: int) -> list[list]:
    """Binance's rows whose newest is the candle that is still open."""
    step = {"15m": 900, "1H": 3600, "4H": 14_400}[timeframe]
    newest = int(time.time()) // step * step
    opens = [(newest - i * step) * 1000 for i in range(count - 1, -1, -1)]
    return [[o, "10", "11", "9", "10", "0", o + step * 1000 - 1] for o in opens]


class _Clock:
    """The kept answers' clock, moved by hand."""

    ahead = timedelta()

    @classmethod
    def now(cls, zone):
        return datetime.now(zone) + cls.ahead


def test_a_whole_answer_is_kept_until_the_next_close(use_pool, monkeypatch) -> None:
    seen = use_pool(lambda _: httpx.Response(200, json=_until_now("4H", 100)))
    monkeypatch.setattr(_Clock, "ahead", timedelta())
    monkeypatch.setattr(long_candles, "datetime", _Clock)

    def ask(symbol=BTC, timeframe="4H"):
        return start_long_candles(symbol, timeframe, provider="binance", settings=SETTINGS)

    first = ask().result()
    again = ask()
    assert again._done.is_set() and again.result() == first and len(seen) == 1
    # Another coin and another timeframe have answers of their own.
    ask(normalize_symbol("ETH")).result()
    assert len(seen) == 2
    ask(timeframe="1H").result()
    assert len(seen) == 3
    # From the next close on a newer candle exists.
    monkeypatch.setattr(_Clock, "ahead", _after_the_next_close(first) - datetime.now(UTC))
    ask().result()
    assert len(seen) == 4


def _after_the_next_close(answer) -> datetime:
    return answer.candles[-1].close_time_utc + timedelta(hours=4, seconds=1)


def test_an_answer_cut_short_is_not_kept(use_pool) -> None:
    def answers(count):
        # The hourly part comes, the finer one of a young coin does not.
        return httpx.Response(200, json=_until_now("1H", 21)) if count % 2 else httpx.Response(500)

    seen = use_pool(answers)
    for wanted in (2, 4):
        pending = start_long_candles(BTC, "1H", provider="binance", settings=SETTINGS)
        assert pending._done.wait(1.0)
        assert len(pending.result().candles) == 20 and len(seen) == wanted


def test_an_answer_without_the_newest_close_is_not_kept(use_pool) -> None:
    # Rows of 2023: the pair stopped trading, or the exchange answers late.
    seen = use_pool(lambda _: httpx.Response(200, json=_binance_rows(range(21))))
    for wanted in (1, 2):
        pending = start_long_candles(BTC, "15m", provider="binance", settings=SETTINGS)
        assert len(pending.result().candles) == 20 and len(seen) == wanted


def test_a_coin_without_a_closed_candle_yet_can_be_asked_for_again(use_pool) -> None:
    seen = use_pool(lambda _: httpx.Response(200, json=_until_now("4H", 1)))
    for wanted in (1, 2):
        pending = start_long_candles(BTC, "4H", provider="binance", settings=SETTINGS)
        assert pending.result().candles == () and len(seen) == wanted


def test_a_kept_answer_leaves_okx_room_for_the_next_coin(use_pool) -> None:
    rows = [[str(r[0]), *r[1:5], "0", "0", "0", "1"] for r in _until_now("4H", 100)[:-1]]
    seen = use_pool(lambda _: _okx_page(rows[::-1]))

    def ask(name):
        return start_long_candles(
            normalize_symbol(name), "4H", provider="okx", settings=SETTINGS
        ).result()

    assert all(ask(name) for name in ("BTC", "ETH", "SOL"))
    assert ask("XRP") is None and len(seen) == 3
    long_candles._OKX_STARTS.clear()
    assert all(ask(name) for name in ("BTC", "ETH", "SOL", "XRP")) and len(seen) == 4


def test_only_the_newest_answers_are_kept(use_pool, monkeypatch) -> None:
    monkeypatch.setattr(long_candles, "_KEPT_ANSWERS", 2)
    seen = use_pool(lambda _: httpx.Response(200, json=_until_now("4H", 30)))

    def ask(name):
        job = start_long_candles(
            normalize_symbol(name), "4H", provider="binance", settings=SETTINGS
        )
        assert job._done.wait(1.0)

    for name in ("BTC", "ETH", "BTC", "SOL", "BTC"):
        ask(name)
    assert len(seen) == 3
    ask("ETH")
    assert len(seen) == 4


def test_process_exits_without_joining_an_in_flight_request() -> None:
    program = """
import sys
import threading
sys.path.insert(0, 'src')
from crypto_probability_engine.adapters.long_candles import PublicHttpClient, start_long_candles
from crypto_probability_engine.config.settings import Settings
from crypto_probability_engine.normalizers.symbols import normalize_symbol
entered = threading.Event()
def block(self, **kwargs):
    entered.set()
    threading.Event().wait(30)
PublicHttpClient.get_json = block
start_long_candles(normalize_symbol('BTC'), '4H', provider='binance', settings=Settings())
assert entered.wait(1)
"""
    subprocess.run([sys.executable, "-c", program], check=True, timeout=5)
