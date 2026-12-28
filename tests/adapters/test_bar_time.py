"""UTC calendar boundaries and fixed-duration bar arithmetic."""

from datetime import UTC, datetime, timedelta

import pytest

from crypto_probability_engine.config.defaults import TIMEFRAME_SECONDS
from crypto_probability_engine.normalizers.bar_time import bar_close, horizon_end


@pytest.mark.parametrize(
    ("year", "month", "days"),
    [(2027, 2, 28), (2028, 2, 29), (2026, 4, 30), (2026, 7, 31), (2026, 12, 31)],
)
def test_monthly_close_uses_actual_month_length(year: int, month: int, days: int) -> None:
    start = datetime(year, month, 1, tzinfo=UTC)
    assert bar_close(start, "1M") == start + timedelta(days=days)


def test_monthly_closes_meet_the_next_open_for_three_years() -> None:
    opens = [
        datetime(year, month, 1, tzinfo=UTC)
        for year in range(2026, 2029)
        for month in range(1, 13)
    ]
    opens.append(datetime(2029, 1, 1, tzinfo=UTC))
    for start, following in zip(opens[:-1], opens[1:], strict=True):
        assert bar_close(start, "1M") == following


def test_off_grid_monthly_open_still_closes_at_midnight_on_the_first() -> None:
    start = datetime(2026, 11, 30, 16, 0, 0, 123, tzinfo=UTC)
    assert bar_close(start, "1M") == datetime(2026, 12, 1, tzinfo=UTC)


@pytest.mark.parametrize("timeframe", ["15m", "1H", "4H", "1D", "1W"])
def test_fixed_bars_use_seconds(timeframe: str) -> None:
    start = datetime(2026, 12, 31, 23, 59, 30, 123, tzinfo=UTC)
    seconds = TIMEFRAME_SECONDS[timeframe]
    assert bar_close(start, timeframe) == start + timedelta(seconds=seconds)
    assert horizon_end(start, timeframe, 6) == start + timedelta(seconds=6 * seconds)


def test_monthly_horizon_crosses_year_end() -> None:
    start = datetime(2026, 12, 1, tzinfo=UTC)
    assert horizon_end(start, "1M", 6) == datetime(2027, 6, 1, tzinfo=UTC)


@pytest.mark.parametrize(("year", "day"), [(2026, 28), (2027, 29)])
def test_monthly_horizon_clips_day_and_keeps_time(year: int, day: int) -> None:
    start = datetime(year, 8, 31, 16, 17, 18, 123, tzinfo=UTC)
    assert horizon_end(start, "1M", 6) == start.replace(year=year + 1, month=2, day=day)


def test_unknown_timeframe_raises_key_error() -> None:
    start = datetime(2026, 12, 1, tzinfo=UTC)
    with pytest.raises(KeyError, match="2H"):
        bar_close(start, "2H")
    with pytest.raises(KeyError, match="2H"):
        horizon_end(start, "2H", 6)
