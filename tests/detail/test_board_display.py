"""The board's sentences and red blocks (detail/board_display.py; owner, 2026-12-29, points 3, 5).

The candles are built with falls of a known size, and the tail measure and the gate are the
engine's own, so each expected figure below can be worked out by hand: two equal falls of 7.8% are
7.8% on average, and the level of 1H is 1 - exp(-0.05 x sqrt(1/4)) = 2.47%.
"""

from __future__ import annotations

import random
import re
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from math import exp

import pytest

from crypto_probability_engine.adapters.types import MarketCandle
from crypto_probability_engine.config.defaults import (
    TIMEFRAME_SECONDS,
    tail_cvar_breach_threshold_for,
)
from crypto_probability_engine.detail.board_display import (
    EXAMPLE_AMOUNT_VND,
    LOSS_NOTE,
    TAIL_BLOCK,
    build_board_display,
)
from crypto_probability_engine.gates.composite import apply_composite_gates
from crypto_probability_engine.quant.tail_cvar import compute_tail_cvar

LAST_CLOSE = datetime(2026, 12, 1, tzinfo=UTC)
# What one analysis holds: 205 candles are asked for (29 on 1M) and the forming one is dropped.
HELD = {"1M": 28}
CLOSING = " Đây không phải xác suất lỗ."


def candles_with(timeframe: str, falls, *, count: int | None = None, step: float = 0.0005):
    """Candles that rise by ``step`` each, but for ``falls`` (0.078 is a fall of 7.8%)."""

    count = count or HELD.get(timeframe, 204)
    closes = [LAST_CLOSE]
    for _ in range(count - 1):
        closes.append(
            (closes[-1] - timedelta(days=1)).replace(day=1) if timeframe == "1M"
            else closes[-1] - timedelta(seconds=TIMEFRAME_SECONDS[timeframe])
        )
    closes.reverse()
    at = {3 * (number + 1): fall for number, fall in enumerate(falls)}
    price, made = 100.0, []
    for number, close in enumerate(closes):
        price *= 1 - at[number] if number in at else 1 + step
        made.append(MarketCandle(close, close, price, price, price, price, 1.0))
    return tuple(made)


def shown(timeframe: str, candles, *, loss_pct_1dp=None, action="ALLOW", live=True) -> dict:
    """As the service does it: the engine measures and gates, then the display is built."""

    tail = compute_tail_cvar(candles, timeframe=timeframe)
    gate = apply_composite_gates(
        epistemic_state={"action": action}, provider_state={"status": "OK"}, score_state={},
        tail_risk_state=tail,
    )
    return build_board_display(
        candles=candles, timeframe=timeframe, tail_risk_state=tail,
        hard_blocks=gate["hard_blocks"], epistemic_action=action, is_live_data=live,
        loss_pct_1dp=loss_pct_1dp,
    )


def falls_of(timeframe: str, falls, **options) -> dict:
    return shown(timeframe, candles_with(timeframe, falls, **options))["falls"]


# ------------------------------------------------------------------------ the owner's sentences


def test_the_owners_sentence_word_for_word() -> None:
    assert falls_of("1H", (0.078, 0.078)) == {
        "blocks": 3, "averaged": 2, "span": "8 ngày", "fall": "7,8%", "level": "2,5%",
        "line": (
            "Trong khoảng 8 ngày qua, hai nến 1 giờ giảm mạnh nhất giảm trung bình 7,8%, tính theo "
            "giá đóng nến. App coi vượt 2,5% là quá mạnh, nên ô này có 3 vạch đỏ. Đây không phải "
            "xác suất lỗ."
        ),
    }


def test_the_owners_example_word_for_word() -> None:
    board = shown("4H", candles_with("4H", (0.05, 0.05)), loss_pct_1dp="16.0")
    assert board["example"] == {
        "amount_vnd": 1_000_000, "loss_over_vnd": 160_000,
        "line": (
            "Ví dụ: với 1.000.000\u00a0₫, có thể mất hơn 160.000\u00a0₫. Đây chỉ là ví dụ, không "
            "phải số tiền nên mua."
        ),
    }


@pytest.mark.parametrize(
    ("timeframe", "fall", "said"),
    [
        ("15m", 0.008, ("2 ngày", "hai nến 15 phút", "0,8%", "1,2%")),
        ("1H", 0.019, ("8 ngày", "hai nến 1 giờ", "1,9%", "2,5%")),
        ("4H", 0.041, ("34 ngày", "hai nến 4 giờ", "4,1%", "4,9%")),
        ("1D", 0.077, ("200 ngày", "hai nến 1 ngày", "7,7%", "11,5%")),
        ("1W", 0.201, ("4 năm", "hai nến 1 tuần", "20,1%", "27,7%")),
    ],
)
def test_without_a_warning_there_is_no_red_block(timeframe: str, fall: float, said) -> None:
    span, name, figure, level = said
    answer = falls_of(timeframe, (fall, fall))
    assert (answer["blocks"], answer["span"], answer["fall"], answer["level"]) == (
        0, span, figure, level)
    assert answer["line"] == (
        f"Trong khoảng {span} qua, {name} giảm mạnh nhất giảm trung bình {figure}, tính theo giá "
        f"đóng nến. App coi vượt {level} là quá mạnh, nên ô này chưa có vạch đỏ.{CLOSING}"
    )


@pytest.mark.parametrize(
    ("fall", "blocks", "end"),
    [(0.363, 0, "chưa có vạch đỏ"), (0.55, 1, "có 1 vạch đỏ"), (0.98, 2, "có 2 vạch đỏ")],
)
def test_one_month_has_a_sentence_of_its_own(fall: float, blocks: int, end: str) -> None:
    """Its measure is one single fall, from the end of a month to the end of the next."""

    answer = falls_of("1M", (fall, 0.2))
    figure = f"{100 * fall:.1f}%".replace(".", ",")
    assert (answer["blocks"], answer["averaged"]) == (blocks, 1)
    assert answer["line"] == (
        f"Trong khoảng 27 tháng qua, tháng giảm mạnh nhất giảm {figure}, tính từ cuối tháng này "
        f"đến cuối tháng sau. App coi vượt 48,9% là quá mạnh, nên ô này {end}.{CLOSING}"
    )


# ------------------------------------------------------------------------ how many red blocks


@pytest.mark.parametrize(
    ("timeframe", "fall", "blocks"),
    [
        # The pairs of the approved drawing (v4/demo.js), and the ends of the scale.
        ("15m", 0.031, 2), ("1H", 0.078, 3), ("4H", 0.103, 2), ("1D", 0.136, 1),
        ("4H", 0.060, 1), ("1D", 0.129, 1), ("1W", 0.285, 1), ("15m", 0.016, 1),
        ("1H", 0.052, 2), ("4H", 0.085, 1), ("1D", 0.173, 1), ("1W", 0.304, 1), ("4H", 0.058, 1),
        ("1H", 0.074, 2), ("1H", 0.075, 3), ("1H", 0.124, 4), ("1H", 0.125, 5), ("1H", 0.40, 5),
        ("1W", 0.60, 2),
    ],
)
def test_the_blocks_count_how_often_the_level_fits_into_the_fall(
    timeframe: str, fall: float, blocks: int
) -> None:
    answer = falls_of(timeframe, (fall, fall))
    assert answer["blocks"] == blocks and f"có {blocks} vạch đỏ." in answer["line"]


def test_the_gate_alone_decides_whether_there_are_blocks() -> None:
    """The same candles, and a gate result that does not fit them: nothing is said."""

    candles = candles_with("1H", (0.078, 0.078))
    tail = compute_tail_cvar(candles, timeframe="1H")
    facts = {"candles": candles, "timeframe": "1H", "epistemic_action": "ALLOW",
             "is_live_data": True, "loss_pct_1dp": None}
    build = build_board_display
    assert build(tail_risk_state=tail, hard_blocks=[TAIL_BLOCK], **facts)["falls"]["blocks"] == 3
    assert build(tail_risk_state=tail, hard_blocks=["KILL_SWITCH"], **facts)["falls"] is None
    calm = {**tail, "cvar_loss": 0.001}
    assert build(tail_risk_state=calm, hard_blocks=[], **facts)["falls"] is None, "other candles"
    other = candles_with("1H", (0.01, 0.01))
    small = compute_tail_cvar(other, timeframe="1H")
    assert build(tail_risk_state=small, hard_blocks=[TAIL_BLOCK],
                 **{**facts, "candles": other})["falls"] is None


# ------------------------------------------------------------------------ where rounding could lie


def test_when_both_figures_read_the_same_and_the_warning_is_on_it_says_why() -> None:
    """2.475% is over the level of 2.469%, and both read 2,5%."""

    answer = falls_of("1H", (0.02475, 0.02475))
    assert (answer["fall"], answer["level"], answer["blocks"]) == ("2,5%", "2,5%", 1)
    assert answer["line"].endswith(
        "App coi vượt 2,5% là quá mạnh; trước khi làm tròn, mức giảm này vượt một chút, nên ô này "
        "có 1 vạch đỏ." + CLOSING
    )


def test_when_both_figures_read_the_same_and_the_warning_is_off_the_sentence_is_true() -> None:
    """2.46% is under the level, and 2,5% does not exceed 2,5%."""

    answer = falls_of("1H", (0.0246, 0.0246))
    assert (answer["fall"], answer["level"], answer["blocks"]) == ("2,5%", "2,5%", 0)
    assert answer["line"].endswith(
        "App coi vượt 2,5% là quá mạnh, nên ô này chưa có vạch đỏ." + CLOSING
    )


@pytest.mark.parametrize("timeframe", list(TIMEFRAME_SECONDS))
def test_no_rounding_ever_contradicts_the_gate(timeframe: str) -> None:
    """Falls packed around each level, and random ones: what a reader can check always holds."""

    drawn = random.Random(20261229)
    level = 1 - exp(-tail_cvar_breach_threshold_for(timeframe))
    ties = 0
    for number in range(400):
        near = level * (1 + drawn.uniform(-0.02, 0.02))
        fall = near if number % 2 else drawn.uniform(0.0001, 0.9)
        candles = candles_with(timeframe, (fall, fall))
        breach = compute_tail_cvar(candles, timeframe=timeframe)
        on = breach["cvar_loss"] > breach["cvar_breach_threshold"]
        answer = shown(timeframe, candles)["falls"]
        assert (answer["blocks"] > 0) == on and 0 <= answer["blocks"] <= 5
        figure, against = (
            float(re.sub("[^0-9,]", "", answer[key]).replace(",", ".")) for key in ("fall", "level")
        )
        explained = "trước khi làm tròn" in answer["line"]
        assert explained == (on and figure == against)
        ties += explained
        if on and not explained:
            assert figure > against
            assert answer["blocks"] == min(5, int(round(10 * figure) // round(10 * against)))
        elif not on:
            assert figure <= against
    assert ties or timeframe != "1H", "the case is really met"


# ------------------------------------------------------------------------ candles that hardly fall


@pytest.mark.parametrize(
    ("timeframe", "what"),
    [
        ("1H", "8 ngày qua, không có nến 1 giờ nào đóng thấp hơn nến trước đó"),
        ("1W", "4 năm qua, không có nến 1 tuần nào đóng thấp hơn nến trước đó"),
        ("1M", "27 tháng qua, không có tháng nào đóng thấp hơn tháng trước đó"),
    ],
)
@pytest.mark.parametrize("step", [0.0, 0.0005])
def test_when_nothing_fell_it_says_so(timeframe: str, what: str, step: float) -> None:
    answer = falls_of(timeframe, (), step=step)
    assert answer["fall"] is None and answer["blocks"] == 0
    assert answer["line"] == (
        f"Trong khoảng {what}, nên ô này chưa có vạch đỏ. Giá có thể đã đứng yên. Điều này không "
        "cho biết giá sẽ tăng."
    )


def test_when_nothing_fell_a_measure_of_one_candle_says_the_same() -> None:
    answer = falls_of("1H", (), count=200, step=0.0)
    assert (answer["averaged"], answer["fall"], answer["blocks"]) == (1, None, 0)
    assert "không có nến 1 giờ nào đóng thấp hơn nến trước đó" in answer["line"]


@pytest.mark.parametrize("step", [0.0, 0.0005])
def test_one_fall_among_flat_candles_is_not_called_two_falls(step: float) -> None:
    """The measure averages the two weakest candles, and only one of them fell: 6% and 0%."""

    answer = falls_of("1H", (0.06,), step=step)
    assert (answer["fall"], answer["blocks"]) == ("3,0%", 1)
    assert answer["line"] == (
        "Trong khoảng 8 ngày qua, tính theo giá đóng nến: trong hai nến 1 giờ yếu nhất, chỉ một "
        "nến giảm. Tính cả hai, mức giảm trung bình là 3,0%. App coi vượt 2,5% là quá mạnh, nên ô "
        "này có 1 vạch đỏ." + CLOSING
    )


def test_one_small_fall_among_rising_candles_is_no_fall_on_average() -> None:
    answer = falls_of("1H", (0.01,), step=0.02)
    assert (answer["fall"], answer["blocks"]) == (None, 0)
    assert answer["line"] == (
        "Trong khoảng 8 ngày qua, tính theo giá đóng nến: trong hai nến 1 giờ yếu nhất, chỉ một "
        "nến giảm. Tính cả hai thì trung bình không giảm, nên ô này chưa có vạch đỏ."
    )


def test_a_longer_history_counts_the_candles_that_fell() -> None:
    """Three candles are averaged from 301 closes on, more than an analysis holds today."""

    answer = falls_of("1H", (0.09, 0.09), count=301, step=0.0)
    assert answer["averaged"] == 3
    assert (
        ": trong ba nến 1 giờ yếu nhất, chỉ hai nến giảm. Tính cả ba, mức giảm trung bình là 6,1%."
    ) in answer["line"]


@pytest.mark.parametrize("timeframe", list(TIMEFRAME_SECONDS))
def test_what_is_said_of_the_weakest_candles_is_true_of_them(timeframe: str) -> None:
    """Any number of falls, among flat and among rising candles: the case is the one that holds, and
    "not a probability of loss" stands exactly where there is a percentage."""

    several = timeframe != "1M"  # one month alone is measured, so it cannot be "one of two"
    seen = set()
    for falls in ((), (0.05,), (0.001,), (0.05, 0.02), (0.3, 0.3, 0.3)):
        for step in (0.0, 0.0005, 0.02):
            answer = falls_of(timeframe, falls, step=step)
            line = answer["line"]
            only_one = len(falls) == 1 and several
            assert ("không có" in line) == ("Giá có thể đã đứng yên" in line) == (not falls)
            assert ("chỉ một nến giảm" in line) == only_one
            assert ("giảm mạnh nhất" in line) == (bool(falls) and not only_one)
            assert ("trung bình không giảm" in line) == (only_one and answer["fall"] is None)
            assert line.endswith(CLOSING) == ("%" in line) == (answer["fall"] is not None)
            seen.add((bool(falls), only_one, answer["fall"] is None))
    assert len(seen) == (4 if several else 2)


@pytest.mark.parametrize(
    ("fall", "said", "blocks"), [(0.0004, "chưa tới 0,1%", 0), (0.9999, "hơn 99,9%", 5)]
)
def test_a_figure_is_never_zero_or_the_whole_price(fall: float, said: str, blocks: int) -> None:
    answer = falls_of("1H", (fall, fall))
    assert (answer["fall"], answer["blocks"]) == (said, blocks)
    assert f"giảm trung bình {said}, tính theo" in answer["line"]


# ------------------------------------------------------------------------ how many, how far back


@pytest.mark.parametrize(
    ("count", "averaged", "words"),
    [(200, 1, "nến 1 giờ giảm mạnh nhất giảm 5,0%,"),
     (201, 2, "hai nến 1 giờ giảm mạnh nhất giảm trung bình 5,0%,"),
     (301, 3, "ba nến 1 giờ giảm mạnh nhất giảm trung bình 5,0%,")],
)
def test_it_says_how_many_falls_the_measure_really_averaged(count, averaged, words) -> None:
    answer = falls_of("1H", (0.05,) * 3, count=count)
    assert answer["averaged"] == averaged and words in answer["line"]


@pytest.mark.parametrize(
    ("timeframe", "count", "span"),
    [("15m", 200, "2 ngày"), ("4H", 200, "33 ngày"), ("1D", 60, "59 ngày"), ("1D", 215, "210 ngày"),
     ("1D", 731, "2 năm"), ("1W", 200, "4 năm"), ("1M", 25, "24 tháng"), ("1M", 37, "3 năm")],
)
def test_the_span_runs_from_the_first_close_to_the_last(timeframe, count, span) -> None:
    assert falls_of(timeframe, (0.01, 0.01), count=count)["span"] == span


@pytest.mark.parametrize("timeframe", ["1H", "4H"])
@pytest.mark.parametrize("missing", [{"action": "ABORT"}, {"live": False}, {"live": None}])
def test_too_little_data_or_demo_prices_say_nothing(timeframe, missing) -> None:
    assert shown(timeframe, candles_with(timeframe, (0.078, 0.078)), **missing) == {
        "schema": "board-display.v1", "falls": None, "example": None, "loss_note": None,
        "age": None,
    }


# ------------------------------------------------------------------------ the example in money


@pytest.mark.parametrize(
    ("shown_percentage", "over"),
    [("16.0", "160.000"), ("13.4", "134.000"), ("7.3", "73.000"), ("29.0", "290.000"),
     ("0.1", "1.000"), ("99.9", "999.000")],
)
def test_the_amount_is_the_percentage_that_stands_beside_it(shown_percentage, over) -> None:
    board = shown("4H", candles_with("4H", ()), loss_pct_1dp=shown_percentage)
    assert f"có thể mất hơn {over}\u00a0₫." in board["example"]["line"]
    assert board["example"]["loss_over_vnd"] == int(over.replace(".", ""))


def test_every_percentage_the_line_can_show_gives_its_own_whole_amount() -> None:
    candles = candles_with("4H", ())
    for tenths in range(1, 1000):
        example = shown("4H", candles, loss_pct_1dp=f"{tenths / 10:.1f}")["example"]
        assert example["loss_over_vnd"] == 1000 * tenths
        assert example["amount_vnd"] == EXAMPLE_AMOUNT_VND == 1_000_000


def test_without_a_percentage_there_is_no_example_and_no_note() -> None:
    board = shown("4H", candles_with("4H", ()), loss_pct_1dp=None)
    assert (board["example"], board["loss_note"]) == (None, None)


# ------------------------------------------------------------------------ beside the loss figure


def test_the_note_beside_the_figure_word_for_word() -> None:
    board = shown("4H", candles_with("4H", ()), loss_pct_1dp="16.0")
    assert board["loss_note"] == LOSS_NOTE == (
        "Số này chỉ nói về một ngày. Những ngày giảm mạnh có thể đến liền nhau, nên giữ lâu có thể "
        "mất nhiều hơn hẳn số này."
    )


# ------------------------------------------------------------------------ when a result gets old


@pytest.mark.parametrize("figure", ["16.0", None])
@pytest.mark.parametrize(
    ("start", "old", "over"),
    [
        ("2026-12-29T04:00:00Z", "2026-12-29T08:03:00Z", "2026-12-30T04:00:00Z"),
        ("2026-12-31T20:00:00Z", "2027-01-01T00:03:00Z", "2027-01-01T20:00:00Z"),
        ("2028-02-28T20:00:00Z", "2028-02-29T00:03:00Z", "2028-02-29T20:00:00Z"),
    ],
)
def test_a_4h_result_gets_old_after_the_next_close_and_its_hours_are_over_after_a_day(
    start, old, over, figure
) -> None:
    """From the last close that it used, and with a loss figure or without one."""

    later = datetime.fromisoformat(start) - LAST_CLOSE
    candles = [
        replace(one, open_time_utc=one.open_time_utc + later,
                close_time_utc=one.close_time_utc + later)
        for one in candles_with("4H", ())
    ]
    board = shown("4H", candles, loss_pct_1dp=figure)
    assert board["age"] == {"from_utc": start, "old_from_utc": old, "over_from_utc": over}


@pytest.mark.parametrize("timeframe", [one for one in TIMEFRAME_SECONDS if one != "4H"])
def test_only_a_4h_result_has_times(timeframe: str) -> None:
    assert shown(timeframe, candles_with(timeframe, ()))["age"] is None
