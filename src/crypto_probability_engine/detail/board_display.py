"""What the overview's board says about one analysis: the red blocks, the falls behind them, and the
loss line as an example in money.

The owner approved these sentences on 2026-12-29 (points 3 and 5 of the board's ruling); the figures
in them are filled in here. PROVISIONAL are only the sentences for cases the ruling did not show:
no fall at all, one that needs its rounding explained, and falls below 0.1% or above 99.9%.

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
from datetime import datetime
from decimal import Decimal
from math import expm1, isclose, log
from typing import Any

from crypto_probability_engine.config.defaults import DEFAULT_PHASE1A

SCHEMA = "board-display.v1"
TAIL_BLOCK = "TAIL_RISK_BREACH"
MOST_BLOCKS = 5
# The same amount for every coin. It is an example, never a suggestion of a size.
EXAMPLE_AMOUNT_VND = 1_000_000
_NAMES = {
    "15m": "nến 15 phút",
    "1H": "nến 1 giờ",
    "4H": "nến 4 giờ",
    "1D": "nến 1 ngày",
    "1W": "nến 1 tuần",
    "1M": "tháng",
}
_COUNTS = {1: "", 2: "hai ", 3: "ba ", 4: "bốn "}
_CLOSING = "Đây không phải xác suất lỗ."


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
    what = _what_fell(_NAMES[timeframe], timeframe == "1M", worst, fall)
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
        "line": f"Trong khoảng {span} qua, {what}{verdict} {_CLOSING}",
    }


def _what_fell(name: str, monthly: bool, worst: Sequence[float], fall: str | None) -> str:
    several = f"{_COUNTS.get(len(worst), f'{len(worst)} ')}{name}"
    if worst[0] <= 0:
        return f"không có {name} nào đóng thấp hơn {name.split()[0]} trước đó"
    if fall is None:
        return f"{several} yếu nhất tính trung bình thì không giảm"
    # The weakest candles did not all fall: "giảm mạnh nhất" would be said of one that rose.
    which = "giảm mạnh nhất" if worst[-1] > 0 else "yếu nhất"
    how = "giảm trung bình" if len(worst) > 1 else "giảm"
    counted = (
        "tính từ cuối tháng này đến cuối tháng sau" if monthly else "tính theo giá đóng nến"
    )
    return f"{several} {which} {how} {fall}, {counted}"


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
