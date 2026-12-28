"""UTC candle boundaries and close-anchored horizons."""

from calendar import monthrange
from datetime import UTC, datetime, timedelta

from crypto_probability_engine.config.defaults import TIMEFRAME_SECONDS


def bar_close(open_time: datetime, timeframe: str) -> datetime:
    """Return the exclusive close of a bar opened at the given UTC instant."""
    if timeframe == "1M":
        years, month = divmod(open_time.month, 12)
        return datetime(open_time.year + years, month + 1, 1, tzinfo=UTC)
    return open_time + timedelta(seconds=TIMEFRAME_SECONDS[timeframe])


def horizon_end(reference_close: datetime, timeframe: str, bars: int) -> datetime:
    """Advance a UTC close by bars, clipping the day only in the destination month."""
    if timeframe == "1M":
        years, month_index = divmod(reference_close.month - 1 + bars, 12)
        year = reference_close.year + years
        month = month_index + 1
        day = min(reference_close.day, monthrange(year, month)[1])
        return reference_close.replace(year=year, month=month, day=day)
    return reference_close + timedelta(seconds=bars * TIMEFRAME_SECONDS[timeframe])
