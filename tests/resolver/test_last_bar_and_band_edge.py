"""Audit findings F4 and F7 (2026-12-29): two rare faults of the scoring job.

F4: Binance's last row is always dropped as the bar still forming. A coin that stops trading exactly
where a forecast ends has no later row, so its last bar was dropped although it was closed, and the
forecast was never scored. F7: a final price exactly on the edge of the band was called UP or DOWN
by a rounding error of binary floats; the contract gives the edge to TIMEOUT.
"""

from __future__ import annotations

import random
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from crypto_probability_engine.adapters.mappers import parse_binance_candles
from crypto_probability_engine.adapters.types import MarketCandle
from crypto_probability_engine.config.defaults import TIMEFRAME_SECONDS
from crypto_probability_engine.config.settings import Settings
from crypto_probability_engine.resolution.status_store import InMemoryStatusStore
from scripts import resolve_outcomes
from tests.resolver._route_c_rows import Ledger, iso, v0_row

REFERENCE = datetime(2026, 12, 7, tzinfo=UTC)  # a Monday, so every timeframe's bars start here
SETTINGS = Settings()
MARGIN = timedelta(hours=72)


def forecast(timeframe: str = "4H", *, venue: str = "BINANCE_PUBLIC", **changes) -> dict:
    end = REFERENCE + 6 * timedelta(seconds=TIMEFRAME_SECONDS[timeframe])
    return v0_row(
        "one", source=venue, normalized_symbol="SOL/USDT", timeframe=timeframe,
        reference_close_utc=iso(REFERENCE), horizon_end_utc=iso(end), **changes,
    )


def end_of(row: dict) -> datetime:
    return datetime.fromisoformat(row["horizon_end_utc"])


def binance_rows(row: dict, count: int) -> list[list]:
    """The first ``count`` bars from the reference close on; the sixth ends the forecast."""

    seconds = TIMEFRAME_SECONDS[row["timeframe"]]
    start = int(REFERENCE.timestamp())
    return [
        [(start + bar * seconds) * 1000, "100", "102", "99", "101", "1000",
         (start + (bar + 1) * seconds) * 1000 - 1]
        for bar in range(count)
    ]


def okx_rows(row: dict, *, confirmed: str) -> dict:
    rows = [[str(one[0]), *one[1:6], "0", "0", "1"] for one in reversed(binance_rows(row, 6))]
    rows[0][8] = confirmed
    return {"code": "0", "data": rows}


@pytest.fixture
def exchange(monkeypatch):
    """The exchange's answer, set by each test; the scoring job's own fetch and readers run."""

    class Client:
        payload: object = None

        @classmethod
        def from_settings(cls, _settings):
            return cls()

        def get_json(self, **_request):
            return Client.payload

    monkeypatch.setattr(resolve_outcomes, "PublicHttpClient", Client)
    return Client


def scored(row: dict, *, now: datetime) -> dict | None:
    return resolve_outcomes.build_outcome_row(
        row, now_utc=now, settings=SETTINGS, fetch_candles=resolve_outcomes.fetch_public_candles
    )


# ------------------------------------------------------------------------ F4: the last bar


@pytest.mark.parametrize("timeframe", ["15m", "1H", "4H", "1D", "1W"])
def test_a_coin_that_stopped_where_the_forecast_ends_is_scored(exchange, timeframe) -> None:
    """The chair's case: six rows and none after them, three and eight days later."""

    row = forecast(timeframe)
    exchange.payload = binance_rows(row, 7)  # the coin traded on: the usual answer
    usual = scored(row, now=end_of(row) + timedelta(minutes=17))
    exchange.payload = binance_rows(row, 6)
    for later in (MARGIN, timedelta(days=8)):
        now = end_of(row) + later
        assert scored(row, now=now) == {**usual, "resolved_at_utc": iso(now)}
    assert usual["candles_observed"] == 6 and usual["outcome_reference_price"] == 101.0


@pytest.mark.parametrize(
    "soon", [timedelta(microseconds=1), timedelta(minutes=17), MARGIN - timedelta(microseconds=1)]
)
def test_a_last_bar_that_closed_a_moment_ago_waits(exchange, soon) -> None:
    """An outcome is written once and for ever. While the exchange could still be behind, the bar
    is dropped as before and the forecast is tried again."""

    row = forecast()
    exchange.payload = binance_rows(row, 6)
    assert scored(row, now=end_of(row) + soon) is None


def test_with_a_later_row_nothing_waits_and_that_row_is_never_read(exchange) -> None:
    row = forecast()
    exchange.payload = [*binance_rows(row, 6), ["not", "a", "bar"]]
    for later in (timedelta(minutes=1), timedelta(days=8)):
        assert scored(row, now=end_of(row) + later)["candles_observed"] == 6
    exchange.payload = [*binance_rows(row, 7), [None]]
    assert scored(row, now=end_of(row) + timedelta(days=8))["candles_observed"] == 6


@pytest.mark.parametrize("count", [0, 1, 5])
def test_a_coin_that_stopped_earlier_has_no_final_price(exchange, count) -> None:
    """Only the bar that ends exactly with the forecast counts: no nearest bar takes its place."""

    row = forecast()
    exchange.payload = binance_rows(row, count)
    assert scored(row, now=end_of(row) + timedelta(days=8)) is None


@pytest.mark.parametrize("last", [None, [], ["x"], [None, "1"], {}, "row"])
def test_a_last_row_without_a_time_is_dropped_as_before(exchange, last) -> None:
    row = forecast()
    exchange.payload = [*binance_rows(row, 5), last]
    assert scored(row, now=end_of(row) + timedelta(days=8)) is None


def test_the_apps_own_reader_still_drops_the_last_row() -> None:
    rows = binance_rows(forecast(), 6)
    closes = [candle.close_time_utc for candle in parse_binance_candles(rows, timeframe="4H")]
    assert len(closes) == 5 and closes[-1] == REFERENCE + timedelta(hours=20)


def test_okx_says_itself_whether_a_bar_is_closed(exchange) -> None:
    """Its reader drops only a bar that OKX marks as not confirmed, wherever it stands: no change
    was needed, and a bar that OKX never confirms stays unread."""

    row = forecast(venue="OKX_PUBLIC")
    exchange.payload = okx_rows(row, confirmed="1")
    assert scored(row, now=end_of(row) + timedelta(minutes=1))["candles_observed"] == 6
    exchange.payload = okx_rows(row, confirmed="0")
    assert scored(row, now=end_of(row) + timedelta(days=8)) is None


# ------------------------------------------------------------------------ what the job reports


def hourly(row: dict, store, ledger, *, days: int):
    """The job as it runs: 17 minutes past every hour, with its retry rules."""

    for hour in range(24 * days):
        now = end_of(row) + timedelta(hours=hour, minutes=17)
        yield now, resolve_outcomes.resolve_due_predictions(
            ledger, settings=SETTINGS, now_utc=now, limit=50, status_store=store
        )


def test_the_job_scores_it_on_the_fourth_day_and_is_green_all_the_time(exchange) -> None:
    row = forecast()
    exchange.payload = binance_rows(row, 6)
    outcomes: dict = {}
    store, ledger = InMemoryStatusStore([row], outcomes=outcomes), Ledger(outcomes)
    tried, scored_at = 0, []
    for now, stats in hourly(row, store, ledger, days=9):
        tried += stats["due"]
        assert (stats["failed"], stats["status_error"], stats["status_quarantined"]) == (0, 0, 0)
        assert stats["skipped"] == stats["skip_terminal_bar_missing"]
        if stats["resolved"]:
            scored_at.append(now)
            assert stats["status_resolved"] == 1
    assert scored_at == [end_of(row) + timedelta(hours=79, minutes=17)] and tried == 8
    assert len(ledger.saved) == 1 and outcomes["one"]["realized_label"] == "UP"
    status = store.statuses["one"]
    assert (status["resolution_status"], status["attempt_count"]) == ("RESOLVED", 8)
    assert status["last_reason"] == "skip_terminal_bar_missing"


@pytest.mark.parametrize("hours", [26, 50, 70])
def test_data_that_stand_still_for_days_write_no_outcome(exchange, hours) -> None:
    """Six forecasts end while Binance's data stand still in the middle of their last bar. rq-v1's
    outage guard then keeps all six due every hour, so only the margin keeps half a bar from being
    written for ever."""

    rows = [{**forecast(), "prediction_id": f"p{number}"} for number in range(6)]
    half, whole = binance_rows(rows[0], 6), binance_rows(rows[0], 7)
    half[-1][4] = "99.5"  # where the price stood when the data stopped; the bar closed at 101
    outcomes: dict = {}
    store, ledger = InMemoryStatusStore(rows, outcomes=outcomes), Ledger(outcomes)
    for hour in range(hours + 1):
        exchange.payload = half if hour < hours else whole
        assert outcomes == {}
        stats = resolve_outcomes.resolve_due_predictions(
            ledger, settings=SETTINGS, now_utc=end_of(rows[0]) + timedelta(hours=hour, minutes=17),
            limit=50, status_store=store,
        )
        assert (stats["due"], stats["failed"]) == (6, 0)
    assert {row["outcome_reference_price"] for row in outcomes.values()} == {101.0}
    assert len(outcomes) == 6 and {row["realized_label"] for row in outcomes.values()} == {"UP"}


def test_a_stored_outcome_and_a_forecast_set_aside_are_never_scored_again(exchange) -> None:
    row = forecast()
    exchange.payload = binance_rows(row, 6)
    late = end_of(row) + timedelta(days=30)
    stored = {"prediction_id": "one", "realized_label": "DOWN", "resolver_version": "older"}
    store = InMemoryStatusStore([row], outcomes={"one": stored})
    ledger = Ledger(store.outcomes)
    stats = resolve_outcomes.resolve_due_predictions(
        ledger, settings=SETTINGS, now_utc=late, status_store=store
    )
    assert stats["scanned"] == 0 and store.outcomes == {"one": stored}
    ledger.save_prediction_outcome({**stored, "realized_label": "UP"})  # not even when asked to
    assert store.outcomes == {"one": stored}

    set_aside = {"resolution_status": "QUARANTINED", "next_eligible_utc": None}
    store = InMemoryStatusStore([row], outcomes={}, statuses={"one": set_aside})
    stats = resolve_outcomes.resolve_due_predictions(
        Ledger(store.outcomes), settings=SETTINGS, now_utc=late, status_store=store
    )
    assert stats["scanned"] == 0 and store.outcomes == {}


# ------------------------------------------------------------------------ F7: the edge


def label(reference, close: str, band) -> str:
    """The whole path: the exchange's text through the job's reader, the stored numbers as given."""

    row = forecast(reference_price=reference, decision_band_frac=band)
    final = REFERENCE + timedelta(hours=24)

    def fetch(_window, _settings):
        price = float(close)
        return (MarketCandle(final - timedelta(hours=4), final, price, price, price, price, 1.0),)

    outcome = resolve_outcomes.build_outcome_row(
        row, now_utc=final + timedelta(hours=1), settings=SETTINGS, fetch_candles=fetch
    )
    return outcome["realized_label"]


def exactly(reference: str, close: str, band: str) -> str:
    """The contract in decimals: UP if r > band, DOWN if r < -band, otherwise TIMEOUT."""

    move, edge = Decimal(close) - Decimal(reference), Decimal(band) * Decimal(reference)
    return "UP" if move > edge else "DOWN" if move < -edge else "TIMEOUT"


def in_floats(reference: str, close: str, band: str) -> str:
    """As it was scored before."""

    move = (float(close) - float(reference)) / float(reference)
    return "UP" if move > float(band) else "DOWN" if move < -float(band) else "TIMEOUT"


@pytest.mark.parametrize("stored_as", [float, Decimal])
@pytest.mark.parametrize(
    ("reference", "close", "band"),
    [
        ("2", "2.0041", "0.00205"), ("2", "2.0041", "0.00205000000000005"),
        ("2", "1.9959", "0.00205"), ("100", "100.25", "0.0025"), ("0.5", "0.50125", "0.0025"),
        ("3", "3.0075", "0.0025"), ("7", "7.0175", "0.0025"),
    ],
)
def test_a_price_exactly_on_the_edge_is_no_clear_move(reference, close, band, stored_as) -> None:
    """The chair's cases, with the stored numbers as the web interface and as PostgreSQL give them;
    and one step of the price on either side of the edge."""

    assert exactly(reference, close, band) == "TIMEOUT"
    assert label(stored_as(reference), close, stored_as(band)) == "TIMEOUT"
    step = Decimal("0.00000001")
    side = 1 if Decimal(close) > Decimal(reference) else -1
    outside, inside = str(Decimal(close) + side * step), str(Decimal(close) - side * step)
    assert label(stored_as(reference), outside, stored_as(band)) == ("UP" if side > 0 else "DOWN")
    assert label(stored_as(reference), inside, stored_as(band)) == "TIMEOUT"


def test_around_the_edges_the_label_is_the_one_of_exact_decimals() -> None:
    """Any price, tick and short band: on the edge, one tick beside it, and half a tick beside the
    band. The old arithmetic was wrong on hundreds of these; the new one never is."""

    drawn = random.Random(20261229)
    met, wrong_before = set(), 0
    for _ in range(3000):
        digits = drawn.choice((2, 4, 6, 8))
        tick = Decimal(1).scaleb(-digits)
        band = Decimal(drawn.choice((200, 205, 210, 225, 250, 300, 400))).scaleb(-5)
        # A reference whose edge falls on a tick: a multiple of 100,000 ticks over the band's.
        reference = tick * drawn.randint(1, 400) * drawn.choice((2000, 20000, 200000))
        side = drawn.choice((1, -1))
        edge = reference + side * band * reference
        close = edge + drawn.choice((-1, 0, 0, 1)) * tick
        texts = (f"{reference:f}", f"{close:f}", f"{band:f}")
        expected = exactly(*texts)
        got = label(float(texts[0]), texts[1], float(texts[2]))
        assert got == expected == label(Decimal(texts[0]), texts[1], Decimal(texts[2])), texts
        met.add((expected, close == edge))
        wrong_before += in_floats(*texts) != expected
    assert met == {("UP", False), ("DOWN", False), ("TIMEOUT", False), ("TIMEOUT", True)}
    assert wrong_before > 100, "the cases really meet the fault"


def test_a_band_with_long_digits_is_taken_as_it_is_stored() -> None:
    """The writer's band is a computed float. Its stored digits are the band, not the round number
    that they are near to."""

    assert label(2.0, "2.0041", 0.0020499999999999997) == "UP"
    assert label(2.0, "2.0041", 0.0020500000000000002) == "TIMEOUT"
    assert label(2.0, "1.9959", 0.0020499999999999997) == "DOWN"


def test_a_price_text_survives_its_float() -> None:
    """Why the candle's float is enough: up to 15 significant digits (8 decimals up to ten million)
    the shortest decimal of the float is the text itself."""

    drawn = random.Random(7)
    for _ in range(5000):
        text = Decimal(drawn.randint(1, 10**15 - 1)).scaleb(-drawn.randint(0, 12))
        assert Decimal(repr(float(f"{text:f}"))) == text


@pytest.mark.parametrize("band", [float("nan"), float("inf")])
def test_a_band_that_is_no_number_scores_as_before(band) -> None:
    assert label(100.0, "150", band) == in_floats("100", "150", str(band)) == "TIMEOUT"


def test_the_other_columns_of_the_outcome_keep_their_floats() -> None:
    row = forecast(reference_price=2.0, decision_band_frac=0.00205)
    final = MarketCandle(
        REFERENCE + timedelta(hours=20), REFERENCE + timedelta(hours=24),
        2.0, 2.0041, 1.99, 2.0041, 1.0,
    )
    outcome = resolve_outcomes.build_outcome_row(
        row, now_utc=REFERENCE + timedelta(days=2), settings=SETTINGS,
        fetch_candles=lambda _window, _settings: (final,),
    )
    assert outcome["realized_label"] == "TIMEOUT"
    assert outcome["terminal_return_frac"] == (2.0041 - 2.0) / 2.0 == 0.0020500000000001073
    assert outcome["decision_band_frac"] == 0.00205
    assert outcome["max_favorable_frac"] == (2.0041 - 2.0) / 2.0
