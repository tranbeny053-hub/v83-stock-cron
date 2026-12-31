"""What the overview's board says about one analysis: the red blocks and the falls behind them;
beside the loss line, an example in money and one more sentence; and when a 4H result gets old.

The words are the owner's ruling on the board of 2026-12-29 (points 3 and 5) and points 5 and 17 to
19 of the list of sentences of that day (CAU_MOI_UCPE_20261229.md, sha256 c69f726e...). The figures
in them are filled in here.

Display only. It is built after the hash and the forecast row, from what the analysis already holds:
the closes that the tail measure read, that measure, its level and the gate's own decision. It is
never stored and never scored, and it changes no gate. The gate decides whether a cell has red
blocks at all; the two percentages of the sentence decide how many.

The engine measures falls as logarithms. Here both figures are falls of the price, 1 - exp(-x), so
the average is the one that the gate compares: slightly more than the plain average of two very
different falls.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from datetime import datetime, timedelta
from decimal import Decimal
from math import expm1, isclose, log
from typing import Any

from crypto_probability_engine.config.defaults import DEFAULT_PHASE1A
from crypto_probability_engine.normalizers.bar_time import bar_close

SCHEMA = "board-display.v1"
TAIL_BLOCK = "TAIL_RISK_BREACH"
MOST_BLOCKS = 5
# The same amount for every coin. It is an example, never a suggestion of a size.
EXAMPLE_AMOUNT_VND = 1_000_000
# A 4H result is old once the next 4-hour candle has closed and a new analysis can count from it. An
# answer remembered from before a close is not used after it (adapters/provider_selection.py), so
# these minutes are for the exchange's new candle, and for a phone whose clock runs ahead.
OLD_AFTER_THE_NEXT_CLOSE = timedelta(minutes=3)
OVER_AFTER = timedelta(hours=24)
LOSS_NOTE = (
    "Số này chỉ nói về một ngày. Những ngày giảm mạnh có thể đến liền nhau, nên giữ lâu có thể mất "
    "nhiều hơn hẳn số này."
)
_NAMES = {
    "15m": "nến 15 phút",
    "1H": "nến 1 giờ",
    "4H": "nến 4 giờ",
    "1D": "nến 1 ngày",
    "1W": "nến 1 tuần",
    "1M": "tháng",
}
_COUNTS = {1: "một", 2: "hai", 3: "ba", 4: "bốn"}
_CLOSING = " Đây không phải xác suất lỗ."
_NOTHING_FELL = " Giá có thể đã đứng yên. Điều này không cho biết giá sẽ tăng."


def build_board_display(
    *,
    candles: Sequence[Any],
    timeframe: str,
    tail_risk_state: Mapping[str, Any],
    hard_blocks: Collection[str],
    epistemic_action: str | None,
    is_live_data: bool | None,
    loss_pct_1dp: str | None,
) -> dict:
    """``loss_pct_1dp`` is the loss line's percentage as it is shown, or None when it has none."""

    enough = epistemic_action == "ALLOW" and is_live_data is True
    return {
        "schema": SCHEMA,
        "falls": _falls(candles, timeframe, tail_risk_state, TAIL_BLOCK in hard_blocks)
        if enough
        else None,
        "example": _example(loss_pct_1dp),
        "loss_note": None if loss_pct_1dp is None else LOSS_NOTE,
        # With a loss figure or without one: a board of coins that have none gets old as well.
        "age": _age(candles[-1].close_time_utc) if enough and timeframe == "4H" else None,
    }


def _falls(
    candles: Sequence[Any], timeframe: str, tail: Mapping[str, Any], breach: bool
) -> dict | None:
    """The falls that the tail measure averaged. None where they cannot be told from its result."""

    steps = [
        (before, after)
        for before, after in zip(candles, candles[1:], strict=False)
        if before.close > 0 and after.close > 0
    ]
    if not steps:
        return None
    # The measure's own rule (quant/tail_cvar.py): the worst hundredth of the steps, at least one.
    losses = sorted((-log(after.close / before.close) for before, after in steps), reverse=True)
    averaged = max(1, int(len(losses) * (1.0 - DEFAULT_PHASE1A.tail_confidence_frac)))
    worst = losses[:averaged]
    measured, level = max(sum(worst) / averaged, 0.0), tail["cvar_breach_threshold"]
    if not isclose(measured, tail["cvar_loss"], rel_tol=1e-9, abs_tol=1e-12):
        return None  # Not the candles that the gate judged: say nothing rather than something else.
    if breach != (tail["cvar_loss"] > level):
        return None

    fall_tenths, level_tenths = _tenths(measured), _tenths(level)
    blocks = min(MOST_BLOCKS, max(1, fall_tenths // level_tenths)) if breach else 0
    span = _span(steps[0][0].close_time_utc, steps[-1][1].close_time_utc, timeframe)
    fall = _percent(fall_tenths) if measured > 0 else None
    what, closing = _what_fell(_NAMES[timeframe], timeframe == "1M", worst, fall)
    if fall is None:
        verdict = ", nên ô này chưa có vạch đỏ."
    else:
        verdict = f". App coi vượt {_percent(level_tenths)} là quá mạnh"
        if breach and fall_tenths == level_tenths:
            # Both read the same once rounded, and the gate compares them before that.
            verdict += "; trước khi làm tròn, mức giảm này vượt một chút"
        verdict += f", nên ô này {f'có {blocks} vạch đỏ' if blocks else 'chưa có vạch đỏ'}."
    return {
        "blocks": blocks,
        "averaged": averaged,
        "span": span,
        "fall": fall,
        "level": _percent(level_tenths),
        "line": f"Trong khoảng {span} qua, {what}{verdict}{closing}",
    }


def _what_fell(
    name: str, monthly: bool, worst: Sequence[float], fall: str | None
) -> tuple[str, str]:
    """What the weakest candles did, up to the app's verdict, and the sentence after the verdict.
    "Not a probability of loss" stands wherever there is a percentage to mistake for one."""

    one = name.split()[0]  # "nến", or "tháng"
    counted = (
        "tính từ cuối tháng này đến cuối tháng sau" if monthly else "tính theo giá đóng nến"
    )
    how_many = len(worst)
    fell = sum(loss > 0 for loss in worst)
    if not fell:
        return f"không có {name} nào đóng thấp hơn {one} trước đó", _NOTHING_FELL
    if fell == how_many:
        several = f"{_count(how_many)} {name}" if how_many > 1 else name
        how = "giảm trung bình" if how_many > 1 else "giảm"
        return f"{several} giảm mạnh nhất {how} {fall}, {counted}", _CLOSING
    # The weakest candles did not all fall, so none may be called one of the strongest falls.
    some = (
        f"{counted}: trong {_count(how_many)} {name} yếu nhất, chỉ {_count(fell)} {one} giảm. "
        f"Tính cả {_count(how_many)}"
    )
    if fall is None:
        return f"{some} thì trung bình không giảm", ""
    return f"{some}, mức giảm trung bình là {fall}", _CLOSING


def _count(number: int) -> str:
    return _COUNTS.get(number, str(number))


def _tenths(logarithmic: float) -> int:
    """A logarithmic fall as a fall of the price, in tenths of a percent as they are shown."""

    return int(f"{-100 * expm1(-logarithmic):.1f}".replace(".", ""))


def _percent(tenths: int) -> str:
    if tenths < 1:
        return "chưa tới 0,1%"
    if tenths >= 1000:
        return "hơn 99,9%"  # A price never falls by all of itself, however it rounds.
    return f"{tenths // 10},{tenths % 10}%"


def _span(first: datetime, last: datetime, timeframe: str) -> str:
    """How far back the closes reach, rounded as one says it."""

    if timeframe == "1M":
        months = 12 * (last.year - first.year) + last.month - first.month
        return f"{months} tháng" if months < 36 else f"{_nearest(months / 12)} năm"
    days = (last - first).total_seconds() / 86_400
    if days >= 730:
        return f"{_nearest(days / 365.25)} năm"
    return f"{_nearest(days) if days < 100 else 10 * _nearest(days / 10)} ngày"


def _nearest(value: float) -> int:
    return int(value + 0.5)


def _example(loss_pct_1dp: str | None) -> dict | None:
    """The loss line's percentage on a fixed amount: exactly the percentage that stands beside it,
    so that 13,4% is 134.000 ₫. Its "hơn" is as true as the line's own, which is rounded alike."""

    if loss_pct_1dp is None:
        return None
    loss = int(Decimal(loss_pct_1dp) * EXAMPLE_AMOUNT_VND / 100)
    return {
        "amount_vnd": EXAMPLE_AMOUNT_VND,
        "loss_over_vnd": loss,
        "line": (
            f"Ví dụ: với {_dong(EXAMPLE_AMOUNT_VND)}, có thể mất hơn {_dong(loss)}. "
            "Đây chỉ là ví dụ, không phải số tiền nên mua."
        ),
    }


def _dong(amount: int) -> str:
    return f"{amount:,}".replace(",", ".") + "\u00a0₫"


def _age(last_close: datetime) -> dict:
    """The last closed 4H candle that the analysis used, which is also where the loss line's 24
    hours start; when the result gets old; and when those hours are over. The page compares these
    with its clock and works nothing out."""

    return {
        "from_utc": _z(last_close),
        "old_from_utc": _z(bar_close(last_close, "4H") + OLD_AFTER_THE_NEXT_CLOSE),
        "over_from_utc": _z(last_close + OVER_AFTER),
    }


def _z(moment: datetime) -> str:
    return moment.isoformat().replace("+00:00", "Z")
