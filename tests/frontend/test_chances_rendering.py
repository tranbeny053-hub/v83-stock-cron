"""The three shares of a price (up, about still, down): the bar beside a coin, the part of a detail.

The blocks are the real builder's (detail/chances.py) over the fixtures' candles; the last of these
closed five minutes before the page's clock. What the page may do with a block is little: show it,
call it borrowed where the block does, and let it grow old by the block's own times. It makes no
sentence, no figure and no width.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

import fullscreen_goldens as goldens
import pytest
from app_source import app_code
from page_stand_in import INDEX, run_page
from test_board import _AGES, _BOARD, NO_FIGURE, _changed, _dated, _hour

from crypto_probability_engine.adapters.long_candles import LongCandles
from crypto_probability_engine.api.schemas import Chances
from crypto_probability_engine.detail.chances import build_snapshot_chances
from crypto_probability_engine.quant.shares_constants import load_shares_constants
from tests.api.test_lean_reference_wiring import _analyze, _setup
from tests.fixtures.market_data import make_snapshot

CONSTANTS = load_shares_constants()
INTRO = (
    "Một ngày có thể mất hơn mức này, nhiều ngày có thể mất hơn nữa. Đây không phải điểm cắt lỗ. "
    "Vạch đỏ là độ mạnh, không phải số lần."
)
NO_SIDE = "Lên và xuống bằng nhau vì app chưa biết hướng."
LEGEND = (
    "Thanh chia ba phần là khả năng: sau 24 giờ giá cao hơn, gần như bằng, hay thấp hơn lúc đầu. "
    "Nó không nói giá đổi bao nhiêu. Lên và xuống bằng nhau vì app chưa biết hướng nào dễ xảy ra "
    "hơn."
)
LEGEND_LOSS = "Mức có thể mất là ước tính ở khung 4 giờ cho 24 giờ, tính từ lúc cây nến 4 giờ gần"
TOO_YOUNG = [
    "Kết quả kiểm tra",
    "Data cannot support an assessment",
    "Sàn chưa có đủ nến ở khung giờ này để phân tích.",
    "Đây là thiếu dữ liệu, không phải nhận định về thị trường.",
]


def _block(base: str = "AVAX", frame: str = "4H", count: int = 210, **options: Any) -> dict:
    snapshot = make_snapshot(provider="binance", timeframe=frame, count=count)
    long = LongCandles("binance", frame, snapshot.candles, {}) if frame in "15m 1H 4H" else None
    built = build_snapshot_chances(
        snapshot=snapshot,
        long_candles=long,
        constants=CONSTANTS,
        base_asset=base,
        no_judgement=options.pop("no_judgement", False),
        **options,
    )
    return Chances.model_validate(built).model_dump(mode="json")


@pytest.fixture(scope="module")
def payloads() -> dict[str, dict]:
    with pytest.MonkeyPatch.context() as patch:
        _setup(patch)
        found = {name: _analyze("4H", symbol=coin) for name, coin in
                 {"loss": "STRK", "pegged": "PAXG"}.items()}
    dated = _dated(found["loss"])
    age = dated["board_display"]["age"]
    shares = _block()
    ends = [age["over_from_utc"], shares["age"]["over_from_utc"], shares["board"]["over_from_utc"]]
    assert len(set(ends)) == 1, "one end of the 24 hours, for the loss figure and the shares"
    return {
        "plain": goldens._analysis(),
        "dated": dated,
        "shares": _with(dated, shares),
        "coin": _with(found["pegged"], _block("USDC")),
        "bare": found["pegged"],
    }


def _with(payload: dict, block: dict) -> dict:
    return _changed(payload, lambda p: p.update(chances=block))


# As _BOARD, and a plan may name { refused: [code, block or null, too few candles] }.
_SHARES = (
    _BOARD
    + _AGES
    + r"""
  const plainMade = made;
  const madeOf = (name, one) => {
    if (!name?.refused) return plainMade(name, one);
    const [code, block, few] = name.refused;
    const why = "No live public provider produced valid data.";
    const answer = few ? short() : refusal(503, code, why);
    answer.body.detail.error.code = code;
    if (block) answer.body.detail.chances = block;
    return answer;
  };
  const from = (plan) => (one) => madeOf(plan[one.symbol]?.[one.timeframe] ?? "plain", one);
  const end = async (plan) => {
    for (let coin = 0; coin < 5; coin += 1) await reply(from(plan));
    await advance(1000);
  };
  const run = async (coins, plan) => { await press(coins); await end(plan); };
  const bar = (coin) => {
    const place = band(coin).querySelector(".odds");
    const cut = place.querySelector(".cut");
    return place.hidden || !cut ? [place.children.length, Boolean(place.hidden)] : {
      texts: place.children.map(line), lent: place.classList.contains("lent"),
      amber: place.querySelectorAll(".borrowed").map((one) => one.textContent),
      widths: cut.children.map((one) => Number(one.style.flexGrow)),
      role: cut.getAttribute("role"), alt: cut.getAttribute("aria-label") };
  };
  const legend = () => [shownText("#intro"), visibleTexts($("#legend"))];
  const part3 = () => details()[0].querySelector(".chances");
  const three = () => {
    const one = part3();
    if (!one) return null;
    return { texts: visibleTexts(one), html: one.children.map((node) => node.tagName),
      amber: one.querySelectorAll(".borrowed").map((node) => node.textContent),
      pale: one.querySelectorAll(".aside").map((node) => node.textContent),
      lent: one.classList.contains("lent"), gone: one.classList.contains("gone"),
      folded: one.querySelectorAll("details").length };
  };
"""
)


def _run(scenario: str, payloads: dict, **options: Any) -> Any:
    sample = options.pop("sample", payloads["plain"])
    return run_page(_SHARES + scenario, sample=sample, all=payloads, **options)


def _bar(block: dict) -> dict:
    """What stands beside a coin: the block's own words, and nothing more."""

    board = block["board"]
    caution = board["caution"]
    return {
        "texts": [board["title"].strip() if not caution else board["title"] + caution, "",
                  *board["labels"]],
        "lent": caution is not None,
        "amber": [caution] if caution else [],
        "widths": board["widths"],
        "role": "img",
        "alt": ", ".join(board["labels"]),
    }


def _old_bar(block: dict, hour: str) -> dict:
    """The same once it is old. No loss figure stands over it to say so: it says so itself."""

    new, since = _bar(block), f"Số cũ từ {hour}."
    texts = [f"{new['texts'][0]}. {since}", *new["texts"][1:]]
    return {**new, "texts": texts, "lent": True, "amber": [*new["amber"], since]}


def _part(block: dict, *, over: bool = False) -> dict:
    """The part of a detail: every sentence of the block, once, in the order of the owner's text."""

    source = block["source"]
    first = source["before_tiles"]
    tiles = [text for tile in block["tiles"] for text in (*_two(tile["label"]), tile["figure"])]
    texts = [
        block["title_over"] if over else block["title"],
        block["span_line_over"] if over else block["span_line"],
        block["join_line"],
        *block["notices"],
        source["line"] if first else None,
        *tiles,
        "Phân tích lại" if over else None,
        *(block["half_line"], block["still_line"]),
        None if first else source["line"],
        block["closing_line"],
    ]
    amber = [
        *([block["span_line_over"]] if over else []),
        *block["notices"],
        *([source["line"]] if first else []),
    ]
    return {
        "texts": [text for text in texts if text],
        "amber": amber,
        "pale": [block["closing_line"]],
        "lent": over or first,
        "gone": over,
        "folded": 0,
    }


def _two(label: str) -> tuple[str, str]:
    """A tile's label on its two lines."""

    first, second, *rest = label.split(" ")
    return f"{first} {second}", " ".join(rest)


def _said(drawn: dict | None) -> dict | None:
    return drawn and {key: value for key, value in drawn.items() if key != "html"}


# ---- beside a coin


def test_the_bar_is_the_blocks_own_words_and_widths(payloads: dict) -> None:
    """One bar in three parts as wide as the backend says, over its three labels. The figures of
    other coins are said to be so, in amber, and grey."""

    borrowed, dollar = _block("MOI", count=5), _block("USDC", count=5)
    assert borrowed["board"]["caution"] == "mượn từ coin khác"
    dollar["board"]["caution"] = "có thể sai nhiều: giá đang thấp hơn hẳn 1 đô"
    thin = _changed(payloads["shares"]["chances"], lambda b: b["board"].update(
        widths=[0.03, 99.94, 0.03], labels=["lên 0,03%", "đứng yên 99,94%", "xuống 0,03%"]))
    blocks = {"AA": payloads["shares"]["chances"], "BB": borrowed, "CC": dollar, "DD": thin}
    result = _run(
        """
  await press("AA BB CC DD EE");
  const coins = ["AA", "BB", "CC", "DD", "EE"];
  const running = coins.map(bar);
  await end(plan);
  const order = band("AA").children.map((one) => one.className.split(" ")[0]);
  return { running, order, drawn: coins.map(bar) };
""",
        payloads,
        plan={coin: {"4H": _with(payloads["dated"], block)} for coin, block in blocks.items()},
    )
    assert result["running"] == [[0, True]] * 5, "nothing of a coin that is being analysed"
    *drawn, without = result["drawn"]
    assert drawn == [_bar(block) for block in blocks.values()]
    assert without == [0, True], "no block, no bar, and no empty row"
    # Read after the loss figure and what stands under it, before the cells.
    order = result["order"]
    at = order.index("odds")
    assert order[at - 2 : at + 2] == ["loss", "note", "odds", "past"]


UNREADABLE: dict[str, Callable[[dict], Any]] = {
    "another version": lambda b: b.update(schema="chances.v2"),
    "a blank title": lambda b: b.update(title=" "),
    "no source": lambda b: b.update(source=None),
    "two tiles": lambda b: b["tiles"].pop(),
    "a figure that is a number": lambda b: b["tiles"][0].update(figure=47),
    "notices that are no list": lambda b: b.update(notices="x"),
    "a notice that is no text": lambda b: b.update(notices=[4]),
    "no closing line": lambda b: b.update(closing_line=None),
}
NO_BAR: dict[str, Callable[[dict], Any]] = {
    "no board": lambda b: b.update(board=None),
    "two widths": lambda b: b["board"]["widths"].pop(),
    "a width that is a text": lambda b: b["board"].update(widths=["47", 6, 47]),
    "a width under nothing": lambda b: b["board"].update(widths=[-1, 6, 47]),
    "a blank label": lambda b: b["board"].update(labels=["lên 47%", "", "xuống 47%"]),
    "no time": lambda b: b["board"].update(over_from_utc="soon"),
}


def test_a_block_that_cannot_be_read_is_no_bar_and_no_part(payloads: dict) -> None:
    """Never half of one: a figure without its sentence would be read as something else."""

    whole = payloads["shares"]["chances"]
    result = _run(
        """
  const out = [];
  for (const block of blocks) {
    await advance(200000);
    await run("AA", { AA: { "4H": { ...all.dated, chances: block } } });
    await fire(cell("AA", "4H"), "click");
    out.push([bar("AA"), legend()[0], three()]);
  }
  return out;
""",
        payloads,
        blocks=[_changed(whole, change) for change in (*UNREADABLE.values(), *NO_BAR.values())],
    )
    for name, (bar, intro, part) in zip([*UNREADABLE, *NO_BAR], result, strict=True):
        assert (bar, intro) == ([0, True], INTRO), name
        assert _said(part) == (None if name in UNREADABLE else _part(whole)), name


def test_what_is_said_of_the_bar_stands_only_while_there_is_one(payloads: dict) -> None:
    result = _run(
        """
  const out = [legend()];
  await press("AA BB");
  out.push(legend());
  await end({ AA: { "4H": "shares" } });
  out.push(legend());
  await advance(200000);
  await run("AA", { AA: { "4H": "dated" } });
  return [...out, legend()];
""",
        payloads,
    )
    for intro, texts in (result[0], result[1], result[3]):
        assert intro == INTRO and LEGEND not in texts
    intro, texts = result[2]
    assert intro == f"{INTRO} {NO_SIDE}" and texts.count(LEGEND) == 1
    loss = [at for at, text in enumerate(texts) if text.startswith(LEGEND_LOSS)]
    assert loss == [texts.index(LEGEND) + 1]
    # The other paragraphs are those of a board without a bar.
    assert [text for text in texts if text != LEGEND] == result[3][1]


def test_the_bar_leaves_with_the_loss_figure_and_by_itself_without_one(payloads: dict) -> None:
    """The same clock and the same check: at the end of the 24 hours the figure and the bar go
    together. A dollar token has no figure, and its bar goes at the time of its own block."""

    late = _changed(payloads["coin"], lambda p: p["chances"]["board"].update(
        over_from_utc="2026-06-07T15:30:00Z"))
    result = _run(
        """
  await run("AA CC", { AA: { "4H": "shares" }, CC: { "4H": late } });
  const look = () => [figureOf("AA")[0], bar("AA"), figureOf("CC")[0], bar("CC"), legend()[0],
    legend()[1].some((text) => text.startsWith("Thanh chia ba")),
    ["AA", "CC"].map((coin) => cellText(coin, "4H"))];
  const out = [look()];
  for (const at of [dated.board_display.age.old_from_utc, dated.board_display.age.over_from_utc,
    late.chances.board.over_from_utc]) {
    await advance(Date.parse(at) - Date.now() - 1);
    const before = look();
    await advance(1);
    out.push([before, look()]);
  }
  return [out, timers.length, asked().length];
""",
        payloads,
        dated=payloads["dated"],
        late=late,
    )
    (fresh, old, over, own), timers, asked = result
    figure = payloads["dated"]["risk_line"]["display"]["figure"]
    own_bar, coins = _bar(payloads["shares"]["chances"]), _bar(late["chances"])
    with_bar = [f"{INTRO} {NO_SIDE}", True]
    rest = fresh[-1]
    assert fresh == [f"24 giờ tới có thể mất hơn {figure}", own_bar, NO_FIGURE, coins, *with_bar,
                     rest]
    assert old[0] == fresh
    # Only old: the figure says from when it is, and the bar stays beside it, as grey as it is.
    hour = _hour(payloads["dated"]["board_display"]["age"]["from_utc"])
    grey, coins = {**own_bar, "lent": True}, _old_bar(late["chances"], hour)
    stale = [f"Số cũ từ {hour}: có thể mất hơn {figure}", grey, NO_FIGURE, coins, *with_bar, rest]
    assert old[1] == over[0] == stale
    assert over[1] == own[0] == ["", [0, True], NO_FIGURE, coins, *with_bar, rest]
    assert own[1] == ["", [0, True], NO_FIGURE, [0, True], INTRO, False, rest]
    assert (timers, asked) == (0, 12), "no poll, and nothing is analysed by itself"


# ---- in a detail


def test_every_timeframe_opens_on_the_blocks_sentences_in_their_order(payloads: dict) -> None:
    """After the result of the check and before the loss: open, whole, and nothing of the page's."""

    joined = _changed(_block("BTC"), lambda b: b.update(join_line="Một câu nối."))
    blocks = {
        "15m": _block(frame="15m"),
        "1H": _block("USDC", "1H", count=5, no_judgement=True),
        "4H": joined,
        "1D": _block(frame="1D"),
        "1W": _block("SHIB", "1W"),
        "1M": _block(frame="1M", count=30),
    }
    assert blocks["15m"]["still_line"] and blocks["1M"]["age"] is None
    assert blocks["1H"]["source"]["before_tiles"] and blocks["1H"]["notices"] and joined["notices"]
    result = _run(
        """
  await run("AA", { AA: plan });
  const out = {};
  for (const frame of singleTimeframes) {
    await fire(cell("AA", frame), "click");
    const parts = details()[0].querySelector(".parts").children.map((one) => visibleTexts(one)[0]);
    out[frame] = [three(), parts];
  }
  return out;
""",
        payloads,
        plan={frame: _with(payloads["dated"], block) for frame, block in blocks.items()},
    )
    for frame, block in blocks.items():
        drawn, parts = result[frame]
        assert _said(drawn) == _part(block), frame
        assert parts[:2] == ["Kết quả kiểm tra", block["title"]] and len(parts) == 4, frame
        assert drawn["html"].count("DL") == 1 and "UL" not in drawn["html"], frame
    # Without a closed candle nothing speaks of a time, and nothing stands in the lines' place.
    assert len(_part(blocks["1M"])["texts"]) == 14


def test_without_a_block_there_is_no_part_and_no_word_about_it(payloads: dict) -> None:
    result = _run(
        """
  await run("AA", { AA: { "4H": "dated" } });
  await fire(cell("AA", "4H"), "click");
  return [three(), visibleTexts(details()[0]), visibleTexts(band("AA"))];
""",
        payloads,
    )
    assert result[0] is None
    assert not any("Khả năng" in text for text in [*result[1], *result[2]])


def test_a_part_whose_time_is_over_says_so_and_can_be_asked_for_again(payloads: dict) -> None:
    """The board and the detail apart: 15 minutes is over after an hour and a half, with the detail
    open and the bar still beside the coin. The figures stay, small; the button is the board's."""

    quarter, day = _block(frame="15m"), payloads["shares"]["chances"]
    result = _run(
        """
  await run("AA", { AA: { "15m": { ...all.dated, chances: quarter }, "4H": "shares" } });
  await advance(20000);
  await fire(cell("AA", "15m"), "click");
  const out = [three()];
  await advance(Date.parse(quarter.age.over_from_utc) - Date.now() - 1);
  out.push(three());
  await advance(1);
  out.push(three(), bar("AA"));
  // Opened after its time it says so at once; the other one is not over yet.
  await fire(cell("AA", "4H"), "click");
  out.push(three());
  await advance(Date.parse(all.shares.chances.age.over_from_utc) - Date.now());
  out.push(three(), bar("AA"));
  await fire(cell("AA", "15m"), "click");
  out.push(three());
  const sent = asked().length;
  const button = part3().querySelector("button");
  void fire(button, "click");
  await settle();
  out.push(asked().slice(sent).length, details().length);
  await end({ AA: { "4H": "shares" } });
  await fire(cell("AA", "4H"), "click");
  const next = part3().querySelector("button");
  out.push([next.textContent, Boolean(next.disabled)]);
  await advance(20000);
  out.push([next.textContent, Boolean(next.disabled)]);
  return out;
""",
        payloads,
        quarter=quarter,
    )
    fresh, before, over, bar, four, gone, no_bar, again, *pressed = result
    assert _said(fresh) == _said(before) == _part(quarter)
    assert _said(over) == _said(again) == _part(quarter, over=True)
    assert bar == _bar(day) and _said(four) == _part(day)
    assert _said(gone) == _part(day, over=True) and no_bar == [0, True]
    assert pressed[:2] == [6, 0], "the whole board, and the old detail goes with it"
    waits, ready = pressed[2:]
    assert re.fullmatch(r"Phân tích lại \(chờ \d+ giây\)", waits[0]) and waits[1] is True
    assert ready == ["Phân tích lại", False]


def test_a_page_that_slept_shows_the_part_as_over_when_it_is_seen_again(payloads: dict) -> None:
    day = payloads["shares"]["chances"]
    result = _run(
        """
  await run("AA", { AA: { "4H": "shares" } });
  await fire(cell("AA", "4H"), "click");
  pageNow = Date.parse(all.shares.chances.age.over_from_utc);
  const out = [three().gone];
  await back("focus");
  return [...out, three(), bar("AA")];
""",
        payloads,
        dated=payloads["dated"],
    )
    assert result[0] is False
    assert _said(result[1]) == _part(day, over=True) and result[2] == [0, True]


def test_a_wait_longer_than_a_browser_can_count_is_cut_into_pieces(payloads: dict) -> None:
    """A timer of more than 2^31-1 ms runs at once in a browser: the shares of six months would be
    looked at in a loop."""

    month = _changed(_block(), lambda b: b.update(
        board=None, age={**b["age"], "over_from_utc": "2026-12-01T00:00:00Z"}))
    result = _run(
        """
  await run("AA", { AA: { "1M": { ...all.plain, chances: month } } });
  await advance(200000);
  await fire(cell("AA", "1M"), "click");
  const opened = pageNow;
  const out = [timers.map((one) => one.at - opened)];
  await advance(2 ** 31 - 1);
  out.push(timers.length, timers[0].at - pageNow, three().gone);
  await advance(Date.parse(month.age.over_from_utc) - Date.now() - 1);
  out.push(three().gone);
  await advance(1);
  return [...out, three().gone, timers.length];
""",
        payloads,
        month=month,
    )
    longest = 2**31 - 1
    assert result == [[longest], 1, longest, False, False, True, 0]


# ---- an analysis that the backend refused


def test_a_refused_analysis_gives_its_reason_first_and_then_its_shares(payloads: dict) -> None:
    """The reason is today's, unchanged; the shares are those that came with the refusal, beside the
    coin too. They leave with their time, and the coin never had a loss figure."""

    block = _block("MOI", count=5, no_judgement=True)
    result = _run(
        """
  await run("AA", { AA: { "4H": { refused: ["PROVIDER_DEGRADED", block, true] },
    "1D": { refused: ["PROVIDER_DEGRADED", null, true] } } });
  const out = { cell: cellText("AA", "4H"), bar: bar("AA"), figure: figureOf("AA") };
  for (const frame of ["4H", "1D"]) {
    await fire(cell("AA", frame), "click");
    const parts = details()[0].querySelector(".parts").children;
    out[frame] = [visibleTexts(parts[0]), three(), parts.length, visibleTexts(parts.at(-1))];
  }
  await fire(cell("AA", "4H"), "click");
  await advance(Date.parse(block.age.old_from_utc) - Date.now());
  out.old = [aged(), bar("AA")];
  await advance(Date.parse(block.age.over_from_utc) - Date.now());
  out.over = [bar("AA"), three(), figureOf("AA"), aged()];
  return out;
""",
        payloads,
        block=block,
        dated=payloads["dated"],
    )
    assert result["cell"] == "thiếu dữ liệu" and result["bar"] == _bar(block)
    assert result["figure"] == [NO_FIGURE, "Chưa có số: khung 4 giờ thiếu dữ liệu."]
    reason, drawn, count, loss = result["4H"]
    assert (reason, _said(drawn), count) == (TOO_YOUNG, _part(block), 3)
    assert loss[1:] == ["Chưa có số: khung 4 giờ thiếu dữ liệu."]
    # No block: the reason, and no word about it.
    assert result["1D"][:3] == [TOO_YOUNG, None, 2]
    aged, bar = result["old"]
    assert aged.startswith("Các số này tính từ 19:00 ngày 6/6, nay đã cũ.")
    assert bar == _old_bar(block, "19:00")
    bar, drawn, figure, aged = result["over"]
    assert bar == [0, True] and _said(drawn) == _part(block, over=True)
    assert figure == result["figure"] and aged == "", "nothing old is left on the board"


def test_a_failure_with_shares_opens_and_is_asked_for_again_in_its_detail(payloads: dict) -> None:
    """Without a block a press on the cell asks again, as before. With one the press opens the
    shares, and the button to ask again stands beside the reason."""

    block = _block("FET", no_judgement=True)
    result = _run(
        """
  await run("AA", { AA: { "1H": { refused: ["DATA_STALE", block] },
    "1D": { refused: ["DATA_STALE", null] } } });
  const look = (frame) => [cellText("AA", frame), cell("AA", frame).getAttribute("aria-label"),
    cell("AA", frame).getAttribute("aria-disabled")];
  const out = [look("1H"), look("1D")];
  const sent = asked().length;
  await fire(cell("AA", "1H"), "click");
  const parts = details()[0].querySelector(".parts").children;
  out.push(asked().length - sent, visibleTexts(parts[0]), three(), parts.length);
  const again = details()[0].querySelector(".retry");
  void fire(again, "click");
  await settle();
  out.push(asked().slice(sent), details().length);
  await reply(from({}));
  await advance(1000);
  out.push(look("1H")[0]);
  void fire(cell("AA", "1D"), "click");
  await settle();
  out.push(asked().slice(sent).length, details().length);
  return out;
""",
        payloads,
        block=block,
    )
    assert result[0] == ["xem chi tiết", "AA, 1 giờ: chưa phân tích được, xem chi tiết", None]
    assert result[1] == ["lỗi, thử lại", "AA, 1 ngày: chưa phân tích được, chạm để thử lại", None]
    asked, reason, drawn, count = result[2:6]
    message = "No live public provider produced valid data."
    assert asked == 0 and count == 3
    assert reason == ["Kết quả kiểm tra", message, "(Mã lỗi: DATA_STALE)", "Thử lại"]
    assert _said(drawn) == _part(block)
    assert result[6:9] == [["AA 1H METRICS_ONLY"], 0, "chưa tới mức đỏ"]
    assert result[9:] == [2, 0]


def test_new_shares_of_a_failure_have_their_own_time_in_the_line_of_state(payloads: dict) -> None:
    """A second refusal with shares brings new numbers, so it moves the time of the results. One
    without shares brings nothing new."""

    block = _block("FET", no_judgement=True)
    result = _run(
        """
  await run("AA", { AA: { "1H": { refused: ["DATA_STALE", block] },
    "1D": { refused: ["DATA_STALE", null] } } });
  const times = () => $("#boardSaid").parent.textContent
    .match(/Kết quả lúc [0-9:]+( đến [0-9:]+)?/)[0];
  const out = [times()];
  await advance(64 * 60000);
  void fire(cell("AA", "1D"), "click");
  await settle();
  await reply(from({ AA: { "1D": { refused: ["DATA_STALE", null] } } }));
  await advance(1000);
  out.push(times());
  await fire(cell("AA", "1H"), "click");
  void fire(details()[0].querySelector(".retry"), "click");
  await settle();
  await reply(from({ AA: { "1H": { refused: ["DATA_STALE", block] } } }));
  await advance(1000);
  out.push(times());
  return out;
""",
        payloads,
        block=block,
    )
    first, unmoved, moved = result
    assert unmoved == first and " đến " not in first
    assert moved.startswith(f"{first} đến ")


def test_nothing_is_asked_for_again_while_an_analysis_runs(payloads: dict) -> None:
    """The shares of a refused analysis can be read all the while. The button in its detail and the
    cells that ask by themselves wait for the end of the run, and are free again after it."""

    result = _run(
        """
  const no = { refused: ["DATA_STALE", block] };
  const bare = { refused: ["DATA_STALE", null] };
  const plan = { AA: { "1H": no, "4H": no, "1D": bare, "1W": bare } };
  // Of the detail that is open: whether its button is locked. Of two cells: whether they are.
  const locks = () => [details()[0].querySelector(".retry").disabled,
    ...["1H", "1W"].map((frame) => cell("AA", frame).getAttribute("aria-disabled"))];
  const tried = async () => {
    const sent = asked().length;
    void askCellAgain("AA", "1W");
    void askCellAgain("AA", "1H");
    await settle();
    return asked().length - sent;
  };
  await press("AA");
  // Four of six are answered: the run goes on.
  for (const one of waiting.splice(0, 4)) one.done(from(plan)(one));
  await settle();
  await fire(cell("AA", "1H"), "click");
  const out = [[locks(), await tried()]];
  await reply(from(plan));
  await advance(1000);
  // The same detail, open all the while.
  out.push(locks());
  void fire(cell("AA", "1D"), "click");
  await settle();
  out.push([locks(), await tried()]);
  await fire(cell("AA", "4H"), "click");
  out.push(locks());
  await reply(from({}));
  await advance(1000);
  return [...out, locks(), asked().length];
""",
        payloads,
        block=_block("FET", no_judgement=True),
    )
    # The button, the cell with shares (it only opens) and the cell that would ask.
    running, free = [True, None, "true"], [False, None, None]
    first, between, again, other, after, asked = result
    assert first == again == [running, 0] and other == running
    assert between == after == free
    assert asked == 7, "one press after the run asked for one analysis"


def test_the_line_of_state_dates_the_bars_where_no_coin_has_a_loss_figure(payloads: dict) -> None:
    """Dollar tokens and refused coins alone: their 24 hours have a start as well."""

    block = _block("FET", no_judgement=True)
    result = _run(
        """
  const said = () => (hidden("#fromSaid") ? null : shownText("#fromSaid"));
  await run("CC DD", { CC: { "4H": "coin" }, DD: { "4H": { refused: ["DATA_STALE", block] } } });
  const out = [said()];
  await advance(Date.parse(block.age.over_from_utc) - Date.now() + 1);
  out.push(said());
  return out;
""",
        payloads,
        block=block,
    )
    hour = _hour(block["age"]["from_utc"])
    assert result == [f"24 giờ tính từ {hour}", None], "with the bars it goes"


# ---- whose words and figures these are


def test_no_percentage_of_the_shares_is_the_pages_own(payloads: dict) -> None:
    """Were a figure put together here, it could say something else than the one it was made of."""

    source = app_code()
    names = ("sharesOf", "drawShares", "chancesPart", "shareTile", "drawChancesPart", "chancesOf")
    for name in names:
        (body,) = re.findall(rf"^function {name}\(.*?^}}", source, re.M | re.S)
        for own in ("%", "toFixed", "Math.", "Intl", "formatFraction", "percentOf", ".raw"):
            assert own not in body, (name, own)
    assert "chances.raw" not in source and ".shares.up" not in source
    # On the page too: with figures that no sum gives, they stand as they were sent.
    odd = _changed(payloads["shares"]["chances"], lambda b: (
        b["board"].update(labels=["lên 1,1%", "đứng yên 2,2%", "xuống 3,3%"]),
        [tile.update(figure=f"{at},{at}%") for at, tile in enumerate(b["tiles"], 4)],
    ))
    result = _run(
        """
  await run("AA", { AA: { "4H": { ...all.dated, chances: odd } } });
  await fire(cell("AA", "4H"), "click");
  return [bar("AA"), three()];
""",
        payloads,
        odd=odd,
    )
    assert result[0] == _bar(odd) and _said(result[1]) == _part(odd)


def test_the_text_of_a_block_never_becomes_markup(payloads: dict) -> None:
    mark = "<img src=x onerror=alert(1)>"
    block_times = ("from_utc", "old_from_utc")

    def hostile(value: Any) -> Any:
        if isinstance(value, dict):
            apart = {"schema", "key", "timeframe", "raw", "over_from_utc", *block_times}
            return {k: v if k in apart else hostile(v) for k, v in value.items()}
        if isinstance(value, list):
            return [hostile(one) for one in value]
        return f"{mark} {value}" if isinstance(value, str) else value

    block = hostile(_changed(_block("BTC", count=5), lambda b: b.update(join_line="x")))
    result = _run(
        """
  await run("AA", { AA: { "4H": { ...all.dated, chances: block } } });
  await fire(cell("AA", "4H"), "click");
  const out = [band("AA").querySelector(".odds"), part3()].map((one) =>
    [visibleTexts(one).join(" ").split(mark).length - 1, one.querySelectorAll("img").length]);
  await advance(Date.parse(block.age.over_from_utc) - Date.now());
  return [...out, [visibleTexts(part3()).join(" ").split(mark).length - 1,
    part3().querySelectorAll("img").length]];
""",
        payloads,
        block=block,
        mark=mark,
    )
    # The title, who lends and three labels; then eight sentences, and three tiles with a label and
    # a figure each, before and after the time is over.
    assert result == [[5, 0], [14, 0], [14, 0]]


# ---- where they stand


def test_the_rows_of_a_band_are_named_so_that_none_slides_into_an_empty_one() -> None:
    """When the bar goes, its row is empty: a detail without a row of its own stood above the six
    cells."""

    styles = (INDEX.parent / "styles.css").read_text(encoding="utf-8")
    narrow, wide = styles.split("@media (min-width: 1040px)", 1)
    areas = re.search(r"\.band \{[^}]*?grid-template-areas: ([^;]+);", narrow)[1]
    rows = re.findall(r'"([^"]+)"', areas)
    assert [row.split()[0] for row in rows] == ["name", "note", "odds", "past", "cells", "odd"]
    assert re.search(r"^\.fails \{ grid-row: 7;", styles, re.M)
    assert re.search(r"^\.detail \{ position: relative; grid-row: 8;", styles, re.M)
    areas = re.search(r"grid-template-areas: ([^;]+);", wide)[1]
    assert len(re.findall(r'"([^"]+)"', areas)) == 3
    assert re.search(r"^  \.fails \{ grid-row: 4;", wide, re.M)
    assert re.search(r"^  \.detail \{ grid-row: 5;", wide, re.M)
    # In Lịch sử a detail stands in no band.
    assert ".rows .detail { grid-row: auto; }" in styles
    # A very small part of the bar can still be seen, and nothing in it is red, green or moving.
    (cut,) = re.findall(r"^\.cut i \{([^}]*)\}", styles, re.M)
    assert "min-width: 3px" in cut
    shares = " ".join(re.findall(r"^\s*\.(?:odds|cut|trio|lent|gone)\b[^\n]*", styles, re.M))
    for word in ("--red", "--green", "transition", "animation"):
        assert word not in shares


def test_the_sheet_scrolls_inside_itself_with_its_button_in_reach() -> None:
    """A phone on its side is 360 px high: the button under the words was out of the window."""

    html, styles = (
        (INDEX.parent / name).read_text(encoding="utf-8") for name in ("index.html", "styles.css")
    )
    (sheet,) = re.findall(r'<dialog class="frame sheet".*?</dialog>', html, re.S)
    words, button = sheet.split("</div>")
    assert 'id="whyUse"' in words and "<button" not in words and "<button" in button
    assert "autofocus" in button, "opened on its button, not on the words that scroll"
    (rule,) = re.findall(r"^\.sheet \{([^}]*)\}", styles, re.M)
    assert "position: fixed" in rule and "max-height: calc(100% - 24px)" in rule
    (scrolls,) = re.findall(r"^\.sheet > div \{([^}]*)\}", styles, re.M)
    assert "overflow-y: auto" in scrolls and "min-height: 0" in scrolls

