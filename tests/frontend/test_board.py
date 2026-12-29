"""The board: up to five coins, each in its six timeframes, and one analysis opened in its place.

The whole of app.js runs on the real index.html (page_stand_in.py) over analyses the real backend
built. Every test presses what a person presses; the clock is moved by hand (test_overview_data.py).

What the older screens' tests guarded lives on here: the coins in the order they were entered, no
figure without its label, every sentence the backend's own, a name never translated, a failure that
says why, nothing shown under another run's name, one press one run.
"""

from __future__ import annotations

import copy
import re
from datetime import datetime, timedelta
from types import SimpleNamespace
from typing import Any

import fullscreen_goldens as goldens
import pytest
import test_accepted_state_rendering as harness
from app_source import app_code
from page_stand_in import INDEX, run_page
from test_overview_data import _RUN, FRAMES

import crypto_probability_engine.api.analysis_service as service
from tests.api.test_lean_reference_wiring import _analyze, _setup

NAMES = ["15 phút", "1 giờ", "4 giờ", "1 ngày", "1 tuần", "1 tháng"]
HEAD = "Chỉ đo rủi ro"
REASON = "app không báo mua hay bán, vì chưa có bằng chứng app đoán đúng hướng giá."
NO_TRADE = "NO_TRADE: app không báo mua hay bán"
NOTE = "Khoảng 20 ngày có 1 ngày như vậy. App chưa kiểm chứng."
TAP = "Bấm khung giờ để xem kỹ"
DATA = "Thanh khoản, chi phí, dữ liệu"


@pytest.fixture(scope="module")
def payloads() -> dict[str, dict]:
    with pytest.MonkeyPatch.context() as patch:
        _setup(patch)

        def analyzed(number: int, symbol: str) -> dict:
            patch.setattr(service, "uuid4", lambda: SimpleNamespace(hex=f"{number:032x}"))
            return _analyze("4H", symbol=symbol)

        found = {
            "loss": analyzed(1, "STRK"),
            "pegged": analyzed(2, "PAXG"),
            "reference": analyzed(3, "BTC"),
        }
    analysis = goldens._analysis
    return {
        **found,
        "plain": analysis(),
        "tail": analysis(tail=True),
        "wide": analysis(book="wide"),
        "unusable": analysis(book="unusable"),
        "kill": analysis(kill=True),
        "claim": harness._analysis("1H", claim=True),
    }


# `all` holds the analyses by name; `plan` says what each cell is answered with: coin -> timeframe
# -> a name of `all`, "failed", "short" (too few candles), "refused"; what is not named is "plain".
_BOARD = (
    _RUN
    + r"""
  const short = () => {
    const made = refusal(503, "PROVIDER_DEGRADED", "No live public provider produced valid data.");
    made.body.detail.error.provider_state_snapshot = { data_quality: { provider_failures: {
      binance: "INSUFFICIENT_DATA: Insufficient candle history." } } };
    return made;
  };
  const made = (name, one) => {
    if (name === "failed") return refusal(500, "INTERNAL_ERROR", "Unexpected backend failure.");
    if (name === "short") return short();
    if (name === "refused") return refusal(400, "INVALID_SYMBOL", "Unsupported spot USDT symbol.");
    const body = structuredClone(typeof name === "string" ? all[name] : name);
    body.run_id = `run_${one.symbol}_${one.timeframe}`;
    return { status: 200, body };
  };
  const by = (plan) => (one) => made(plan[one.symbol]?.[one.timeframe] ?? plan[one.symbol]?.all ??
    "plain", one);
  receipts = receipt("SAVED");
  // The coins put into the list by hand, and the one button.
  const choose = async (coins) => {
    for (const cross of $("#tokens").querySelectorAll("button")) await fire(cross, "click");
    $("#coinInput").value = coins;
    await fire($("#coinForm"), "submit");
  };
  const press = async (coins) => {
    await choose(coins);
    void fire($("#start"), "click");
    await settle();
  };
  const finish = async (plan = {}) => {
    for (let coin = 0; coin < 5; coin += 1) await reply(by(plan));
    await advance(1000);
  };
  const analyse = async (coins, plan = {}) => { await press(coins); await finish(plan); };
  const cell = (coin, frame) => $(`#cell-${coin}-${frame}`);
  // What is read in one line; two texts that stand side by side are one.
  const line = (node) => node.textContent.replace(/\s+/g, " ").trim();
  const band = (coin) => cell(coin, "4H").closest(".band");
  const own = (coin) => line(band(coin).querySelector(".odd"));
  const cellText = (coin, frame) => visibleTexts(cell(coin, frame)).slice(1).join(" ")
    .replaceAll("\n", " ");
  const strip = () => [shownText("#strip"), line($("#stripSaid"))];
  const state = () => visibleTexts($("#boardSaid").parent).filter((text) => !hidden("#tapSaid") ||
    text !== $("#tapSaid").textContent).join(" ");
  const details = () => $("#bands").querySelectorAll(".detail");
"""
)


def _board(scenario: str, payloads: dict, **options: Any) -> Any:
    sample = options.pop("sample", payloads["plain"])
    return run_page(_BOARD + scenario, sample=sample, all=payloads, **options)


# ---- one cell


STATES = {
    # What a cell says under its timeframe, what the coin's own line says, and the label's result.
    "plain": ("chưa thấy", "", NO_TRADE),
    "tail": ("", "", NO_TRADE),
    "wide": ("chưa thấy", "Thanh khoản không đạt ở khung 1 giờ", NO_TRADE),
    "unusable": ("chưa thấy", "Chưa đo được thanh khoản ở khung 1 giờ", NO_TRADE),
    "kill": (
        "dừng khẩn cấp",
        "Dừng khẩn cấp ở khung 1 giờ",
        "Chưa có dự báo nào được công nhận; dừng khẩn cấp",
    ),
    "claim": ("xem chi tiết", "", "Chất lượng dự báo đã được công nhận"),
    "short": ("thiếu dữ liệu", "", "thiếu dữ liệu"),
    "failed": ("lỗi, thử lại", "", "chưa phân tích được, chạm để"),
}


def test_every_state_of_a_cell_has_its_words(payloads: dict) -> None:
    result = _board(
        """
  const out = {};
  for (const name of names) {
    await advance(20000);
    await analyse("AA", { AA: { "1H": name } });
    const one = cell("AA", "1H");
    out[name] = { said: cellText("AA", "1H"), line: own("AA"),
      label: one.getAttribute("aria-label"),
      bolt: one.querySelectorAll(".bolt").length, frame: visibleTexts(one)[0],
      classes: one.className, shut: one.getAttribute("aria-disabled"),
      role: one.getAttribute("role") };
  }
  return out;
""",
        payloads,
        names=[*STATES],
    )
    for name, (said, own, label) in STATES.items():
        cell = result[name]
        assert cell["said"] == said, name
        assert cell["line"] == own, name
        assert cell["label"].startswith(f"AA, 1 giờ: {label}"), name
        assert cell["frame"] == "1 giờ", "every cell carries its own timeframe"
        # Red where the backend warns, and nowhere else: a bolt for the move, a corner for the book.
        assert cell["bolt"] == (1 if name == "tail" else 0), name
        assert cell["classes"].split() == (["cell", "thin"] if name == "wide" else ["cell"]), name
        assert (cell["shut"], cell["role"]) == (None, "tab"), name
        # Never an empty cell, and never a word that sounds good.
        assert cell["said"] or cell["bolt"], name
        for good in ("an toàn", "tốt", "ổn", "OK"):
            text = cell["label"].replace("không có nghĩa là an toàn", "")
            assert good not in f"{cell['said']} {text}", (name, good)
    lamps = {
        "plain": "không có cảnh báo biến động cực mạnh, nhưng không có nghĩa là an toàn; không có "
        "cảnh báo thanh khoản; không có cảnh báo chi phí mua bán",
        "tail": "có cảnh báo biến động cực mạnh; không có cảnh báo thanh khoản; không có cảnh báo "
        "chi phí mua bán",
        "wide": "không có cảnh báo biến động cực mạnh, nhưng không có nghĩa là an toàn; có cảnh "
        "báo thanh khoản; có cảnh báo chi phí mua bán",
        "unusable": "không có cảnh báo biến động cực mạnh, nhưng không có nghĩa là an toàn; chưa "
        "đo được thanh khoản; chưa tính được chi phí mua bán",
    }
    for name, words in lamps.items():
        assert result[name]["label"] == f"AA, 1 giờ: {NO_TRADE}; {words}", name


def _changed(payload: dict, change: Any) -> dict:
    changed = copy.deepcopy(payload)
    change(changed)
    return changed


def test_what_the_page_does_not_know_is_led_to_the_detail_and_never_judged(payloads: dict) -> None:
    """NO_TRADE stands there only when the backend sent one; an unknown state or block gets a
    neutral word, the backend's own headline in the label, and never a word that judges."""

    def new_state(payload: dict) -> None:
        payload["first_screen"]["no_trade"] = None
        payload["decision_view"].update(state="NEW", headline="A new headline")

    def new_block(payload: dict) -> None:
        payload["first_screen"]["no_trade"] = None
        payload["decision_view"]["gates"]["blocks"][0].update(block="NEW", kind="SYSTEM_OR_DATA")

    def two_blocks(payload: dict) -> None:
        payload["first_screen"]["no_trade"] = None
        payload["decision_view"]["gates"]["blocks"][:0] = [
            {"block": name, "kind": "SYSTEM_OR_DATA", "headline": "x", "detail": "x"}
            for name in ("PROVIDER_DEGRADED", "EPISTEMIC_VOID")
        ]

    def unmeasured(payload: dict) -> None:
        payload["tail_risk_state"]["status"] = "DEGRADED"

    def shelter(payload: dict) -> None:
        two_blocks(payload)
        del payload["decision_view"]["gates"]["blocks"][1]
        payload["decision_view"]["gates"]["blocks"][0]["block"] = "SHELTER_MODE_BLOCK"

    changes = {
        "15m": new_state,
        "1H": new_block,
        "4H": two_blocks,
        "1D": unmeasured,
        "1W": shelter,
    }
    plan = {frame: _changed(payloads["plain"], change) for frame, change in changes.items()}
    result = _board(
        """
  await analyse("AA", { AA: plan });
  return [singleTimeframes.map((frame) => cellText("AA", frame)),
    own("AA"), strip(), cell("AA", "15m").getAttribute("aria-label"),
    cell("AA", "4H").getAttribute("aria-label")];
""",
        payloads,
        plan=plan,
    )
    cells, line, strip, unknown, two = result
    assert cells == [
        *("xem chi tiết", "xem chi tiết", "sàn trục trặc", "chưa đo được", "chế độ bảo vệ"),
        "chưa thấy",
    ]
    assert unknown.startswith("AA, 15 phút: A new headline; chưa đo được biến động")
    assert "sàn trục trặc; thiếu dữ liệu; chưa đo được biến động" in two, "both, in their order"
    # Two at once: the first in the cell, the other in the coin's own line.
    assert line == (
        "Thiếu dữ liệu ở khung 4 giờ · Sàn trục trặc ở khung 4 giờ · Chế độ bảo vệ ở khung 1 tuần"
        " · Xem chi tiết ở khung 1 giờ"
    )
    assert strip == [
        HEAD,
        f"NO_TRADE ở 2 trong 6 khung giờ: {REASON} 1 khung giờ có sàn trục trặc. 1 khung giờ ở chế "
        "độ bảo vệ. 2 khung giờ cần xem chi tiết.",
    ]


# ---- the coin's band


def test_the_coins_stand_in_the_order_they_were_entered(payloads: dict) -> None:
    """Whatever their figures are, and with one look for all of them: no colour, size or class
    tells one coin from another."""

    low = _changed(payloads["loss"], lambda p: p["risk_line"]["display"].update(figure="0,4%"))
    high = _changed(payloads["loss"], lambda p: p["risk_line"]["display"].update(figure="97,0%"))
    result = _board(
        """
  await analyse("ZZ BLOCK AA", { ZZ: { "4H": high }, BLOCK: { "4H": low }, AA: { "4H": high } });
  const bands = $("#bands").querySelectorAll(".band");
  const shape = (node) => [node.tagName, node.className, node.getAttribute("style"),
    ...node.children.filter((one) => one instanceof FakeElement).map(shape)];
  return { names: bands.map((one) => one.querySelector(".name").textContent),
    loss: bands.map((one) => line(one.querySelector(".loss"))),
    shapes: new Set(bands.map((one) => JSON.stringify(shape(one)))).size,
    kept: bands.map((one) => one.querySelector(".name").getAttribute("data-keep-text")) };
""",
        payloads,
        low=low,
        high=high,
        observed=True,
    )
    assert result["names"] == ["ZZ", "BLOCK", "AA"]
    said = "24 giờ tới có thể mất hơn {}"
    assert result["loss"] == [said.format(figure) for figure in ("97,0%", "0,4%", "97,0%")]
    assert result["shapes"] == 1
    assert result["kept"] == [""] * 3, "a name is never translated: BLOCK stays BLOCK"


def test_no_figure_stands_without_its_label_and_a_missing_one_is_said(payloads: dict) -> None:
    unproven = _changed(
        payloads["loss"], lambda p: p["risk_line"]["display"].pop("validation_line")
    )
    result = _board(
        """
  const see = (coin) => [".loss", ".note"].map((part) => line(band(coin).querySelector(part)));
  await press("AA BB CC DD EE FF");
  const out = [see("AA")];
  await finish({ AA: { "4H": "loss" }, BB: { "4H": "pegged" }, CC: { "4H": unproven },
    DD: { "4H": "failed" }, EE: { "4H": "short" } });
  const coins = ["AA", "BB", "CC", "DD", "EE"];
  return [...out, ...coins.map(see), coins.map((coin) => band(coin).classList.contains("bare"))];
""",
        payloads,
        unproven=unproven,
    )
    display = payloads["loss"]["risk_line"]["display"]
    lead = "24 giờ tới có thể mất hơn"
    none = "24 giờ tới"
    # A sentence in the label's place is laid out to be read as one.
    assert result.pop() == [False, True, True, True, True]
    assert result == [
        [f"{lead} …", NOTE],
        [f"{lead} {display['figure']}", NOTE],
        # The backend's own sentence, and then no label: there is no figure it could belong to.
        [none, payloads["pegged"]["risk_line"]["display"]["line"]],
        [none, "Lần phân tích này không có con số đó."],
        [none, "Chưa có số: khung 4 giờ chưa phân tích được."],
        [none, "Chưa có số: khung 4 giờ thiếu dữ liệu."],
    ]
    assert display["validation_line"].startswith("Not validated by UCPE (")


def test_a_coin_no_exchange_knows_is_one_sentence_and_can_be_taken_away(payloads: dict) -> None:
    result = _board(
        """
  await analyse("NOPE AA", { NOPE: { all: "refused" } });
  const bands = () => $("#bands").querySelectorAll(".band");
  const out = [line(bands()[0]), strip(), bands().length, state()];
  await fire(bands()[0].querySelector(".drop"), "click");
  out.push(bands().length, chips(), focused === $("#change"));
  // It was the only one: the page is as before a press.
  await advance(20000);
  await analyse("NOPE", { NOPE: { all: "refused" } });
  out.push(strip()[0], Boolean($("#why").hidden));
  await fire(bands()[0].querySelector(".drop"), "click");
  return [...out, hidden("#board"), hidden("#slot"), focused === $("#radarText")];
""",
        payloads,
        observed=True,
    )
    known = "Không có coin này trong danh sách giao dịch với USDT của Binance và OKX."
    assert result[0] == f"NOPEBỏ coin này{known}"
    assert result[1] == [HEAD, f"NO_TRADE: {REASON}"], "it counts nowhere"
    assert result[2] == 2 and result[3].endswith(TAP) and "lưu" not in result[3]
    assert result[4:7] == [1, ["AA"], True]
    assert result[7:9] == ["Không có kết quả nào", True]
    assert result[9:] == [True, False, True]


# ---- what holds for the whole board


def _all(name: str) -> dict:
    return {"all": name}


VERDICTS = {
    # The common sentence stands alone only while it is counted to hold for all that were judged.
    "all": ({}, HEAD, f"NO_TRADE: {REASON}", True),
    "all with enough data": (
        {"AA": {"1W": "short", "1M": "short"}},
        HEAD,
        f"NO_TRADE: {REASON}",
        True,
    ),
    "one failure": (
        {"AA": {"1W": "short"}, "BB": {"1H": "failed"}},
        HEAD,
        f"NO_TRADE: {REASON} 1 khung giờ chưa phân tích được.",
        True,
    ),
    "one system block": (
        {"AA": {"1H": "kill", "1W": "short"}},
        HEAD,
        f"NO_TRADE ở 10 trong 12 khung giờ: {REASON} 1 khung giờ thiếu dữ liệu. 1 khung giờ đang "
        "dừng khẩn cấp.",
        True,
    ),
    "another reason in one": (
        {"AA": {"1H": "unproven"}},
        HEAD,
        f"NO_TRADE ở cả 12 khung giờ; 11 khung giờ trong đó: {REASON}",
        True,
    ),
    "an accepted claim": (
        {"AA": {"1H": "claim"}},
        HEAD,
        f"NO_TRADE ở 11 trong 12 khung giờ: {REASON} 1 khung giờ cần xem chi tiết.",
        True,
    ),
    "no data": (
        {"AA": _all("short"), "BB": _all("short")},
        "Không có kết quả nào",
        "Cả 12 khung giờ thiếu dữ liệu.",
        False,
    ),
    "all failed": (
        {"AA": _all("failed"), "BB": _all("failed")},
        "Không có kết quả nào",
        "Cả 12 khung giờ chưa phân tích được.",
        False,
    ),
    "claims alone": (
        {"AA": _all("claim"), "BB": _all("claim")},
        "Kết quả chung",
        "Cả 12 khung giờ cần xem chi tiết.",
        False,
    ),
}


def test_the_verdict_is_counted_from_the_answers(payloads: dict) -> None:
    unproven = _changed(
        payloads["tail"],
        lambda p: p["decision_view"]["gates"]["blocks"].pop(),
    )
    result = _board(
        """
  const out = [];
  for (const plan of plans) {
    await advance(20000);
    await analyse("AA BB", plan);
    out.push([...strip(), !$("#why").hidden]);
  }
  return out;
""",
        {**payloads, "unproven": unproven},
        plans=[plan for plan, *_ in VERDICTS.values()],
    )
    for (name, (_, head, said, why)), got in zip(VERDICTS.items(), result, strict=True):
        assert got == [head, said, why], name


def test_nothing_is_judged_before_the_run_is_over(payloads: dict) -> None:
    result = _board(
        """
  const see = () => [...strip(), !$("#why").hidden, state(), !$("#bar").hidden,
    $("#bar").children.length, $("#bar").querySelectorAll(".full").length];
  await press("AA BB");
  const out = [see()];
  await reply(by({ AA: { "1H": "failed" } }));
  out.push(see(), cellText("AA", "1H"), cell("AA", "1H").getAttribute("aria-disabled"),
    cellText("BB", "1H"), cell("BB", "1H").getAttribute("aria-label"));
  // A cell that has its answer can be read while the others are still on their way.
  await fire(cell("AA", "4H"), "click");
  out.push(details().length);
  await finish();
  out.push(see().slice(0, 1), $("#bar").hidden, details().length);
  return out;
""",
        payloads,
    )
    running = "Đang phân tích 2 coin, mỗi coin sáu khung giờ"
    first = ["Đang phân tích", "0 trong 12 khung giờ đã xong.", False, running, True, 12, 0]
    assert result[0] == first
    assert result[1] == [first[0], "6 trong 12 khung giờ đã xong.", False, running, True, 12, 6]
    assert result[2:4] == ["lỗi", "true"], "no word of trying again before the end"
    assert result[4:6] == ["…", "BB, 1 giờ: đang phân tích"]
    assert result[6] == 1
    assert result[7:] == [[HEAD], True, 1], "and it stays open when the run ends"


# Every mix: the states of the saves, then what the line of state says of them, and in which look:
# "poor" (amber) only where something that should have been saved was not.
SAVES = {
    # Nothing is said while every analysis is saved.
    "all saved": ({}, []),
    # They are saved, and asked for, one after the other.
    "still saving": (
        {"1W": "PENDING", "1M": "PENDING"},
        [["đã lưu 4/6", ""], ["đang lưu 2 khung giờ", ""]],
    ),
    "not confirmed": (
        {"1H": "FAILED", "4H": "ODD"},
        [
            ["đã lưu 4/6", "poor"],
            ["2 khung giờ chưa xác nhận lưu xong, có thể mất khỏi Lịch sử", "poor"],
        ],
    ),
    "no storage": (
        dict.fromkeys(FRAMES, "NOT_RETAINED"),
        [["6 khung giờ không lưu, vì chưa cài nơi lưu trữ", "poor"]],
    ),
    "none settled": (dict.fromkeys(FRAMES, "PENDING"), [["đang lưu 6 khung giờ", ""]]),
}
_SAVED = """
  const said = () => $("#savesSaid").querySelectorAll("span").map((one) =>
    [one.textContent, one.className]);
"""


def test_the_saves_are_said_in_plain_words_for_every_mix(payloads: dict) -> None:
    result = _board(
        _SAVED
        + """
  const out = [];
  for (const states of mixes) {
    await advance(200000);
    receipts = (id) => receipt(states[id.split("_")[2]] ?? "SAVED")(id);
    await analyse("AA");
    await advance(10000);
    out.push(said());
  }
  await advance(200000);
  await analyse("AA", { AA: { all: "failed" } });
  out.push(said(), $("#savesSaid").textContent);
  return out;
""",
        payloads,
        mixes=[mix for mix, _ in SAVES.values()],
    )
    for (name, (_, words)), got in zip(SAVES.items(), result, strict=False):
        assert got == words, name
    assert result[-2:] == [[], ""], "nothing to save, nothing said"


def test_what_is_only_held_by_design_is_said_with_its_coin_and_is_no_alarm(payloads: dict) -> None:
    """A served reference is never written to the store: nothing that should be saved is missing."""

    result = _board(
        _SAVED
        + """
  const reference = { "1H": "reference", "4H": "reference" };
  await analyse("AA BB", { BB: { ...reference, "1M": "short" } });
  const out = [said(), $("#savesSaid").textContent];
  // Two coins of that kind; and one save of the others that is not confirmed.
  await advance(200000);
  receipts = (id) => receipt(id === "run_AA_1D" ? "FAILED" : "SAVED")(id);
  await analyse("AA BB CC", { BB: reference, CC: { "15m": "reference" } });
  await advance(20000);
  out.push(said());
  // Nothing else on the board: no count at all.
  await advance(200000);
  receipts = receipt("SAVED");
  await analyse("BB", { BB: { all: "reference" } });
  out.push(said());
  return out;
""",
        payloads,
    )
    assert result[:2] == [
        [["2 khung giờ của BB chỉ giữ tạm", ""]],
        " · 2 khung giờ của BB chỉ giữ tạm",
    ]
    assert result[2] == [
        ["đã lưu 14/15", "poor"],
        ["1 khung giờ chưa xác nhận lưu xong, có thể mất khỏi Lịch sử", "poor"],
        ["2 khung giờ của BB, 1 khung giờ của CC chỉ giữ tạm", ""],
    ]
    assert result[3] == [["6 khung giờ của BB chỉ giữ tạm", ""]]


def test_the_storage_badge_shows_what_the_latest_answer_said(payloads: dict) -> None:
    """Every analysis says what storage was as it began. The badge is storage's status when it was
    last asked: the latest answer's, not the first one's, and an analysis that failed says none."""

    result = _board(
        """
  const badge = () => $("#persistenceStatusBadge").dataset.persistenceStatus;
  await press("AA");
  const out = [];
  const said = ["OK", "OK", "UNAVAILABLE", null, "OK", "UNAVAILABLE"];
  for (const status of said) {
    const one = waiting.shift();
    const answer = made(status ? "plain" : "failed", one);
    if (status) answer.body.debug.persistence_status = status;
    one.done(answer);
    await settle();
    out.push(badge());
  }
  return out;
""",
        payloads,
    )
    assert result == ["OK", "OK", "UNAVAILABLE", "UNAVAILABLE", "OK", "UNAVAILABLE"]


def test_the_state_line_says_when_and_whether_news_was_read(payloads: dict) -> None:
    result = _board(
        """
  $("#news").value = "NEWS_ADDON";
  await press("AA");
  const out = [state()];
  await finish();
  out.push(state(), asked()[0]);
  await advance(20000);
  $("#news").value = "METRICS_ONLY";
  // Again means the same: the coins and the news of the board, not what the slot says now.
  await choose("BB");
  await fire($("#again"), "click");
  out.push(asked().slice(6));
  return out;
""",
        payloads,
        clock="2026-12-29T02:06:00Z",
    )
    assert result[0] == "Đang phân tích 1 coin, mỗi coin sáu khung giờ, có đọc tin tức"
    assert result[1] == f"Kết quả lúc 09:06, 29/12, có đọc tin tức {TAP}"
    assert result[2] == "AA 15m NEWS_ADDON"
    assert result[3] == [f"AA {frame} NEWS_ADDON" for frame in FRAMES]


def test_why_an_analysis_failed_is_said_once_in_its_coins_own_band(payloads: dict) -> None:
    """Under the coin's cells, one line for each reason with the timeframes it holds for; nothing of
    it above the coins. A failure that is made good takes its line away."""

    result = _board(
        """
  await press("BLOCK AA");
  const why = (coin) => band(coin).querySelector(".fails").querySelectorAll("p").map(line);
  const out = [];
  // While a coin's other analyses still run, nothing under its cells moves.
  waiting.splice(1, 1)[0].done(made("failed", {}));
  await settle();
  out.push(cellText("BLOCK", "1H"), why("BLOCK").length);
  for (let coin = 0; coin < 2; coin += 1) {
    await reply((one) => one.symbol === "AA" && one.timeframe === "1D" ? null
      : one.symbol === "AA" || one.timeframe === "1H" || one.timeframe === "4H"
        ? made("failed", one) : made("plain", one));
    out.push(why("BLOCK").length, why("AA").length);
  }
  await advance(20000);
  out.push(why("BLOCK"), why("AA"), own("AA"), strip()[1]);
  const above = $("#board").children.slice(0, $("#board").children.indexOf($("#bands")));
  out.push(above.some((part) => line(part).includes("Mã lỗi")));
  void fire(cell("AA", "1D"), "click");
  await settle();
  await reply(by({}));
  out.push(why("AA"));
  return out;
""",
        payloads,
        observed=True,
    )
    why = "App gặp lỗi bất ngờ. Hãy thử lại; nếu vẫn lỗi thì báo Claude. (Mã lỗi: INTERNAL_ERROR)"
    network = "Khung 1 ngày: Không kết nối được với app. Hãy kiểm tra mạng rồi thử lại."
    assert result[:2] == ["lỗi", 0]
    result = result[2:]
    assert result[:4] == [1, 0, 1, 2], "as soon as a coin's six answers are there"
    assert result[4] == [f"Khung 1 giờ, 4 giờ: {why}"]
    many = f"Khung 15 phút, 1 giờ, 4 giờ, 1 tuần, 1 tháng: {why}"
    assert result[5] == [many, network]
    assert result[6] == "" and result[7].endswith("8 khung giờ chưa phân tích được.")
    assert result[8] is False
    assert result[9] == [many]


def test_no_trade_stands_once_on_the_board_and_not_beside_a_coin(payloads: dict) -> None:
    """The owner's ruling of 2026-12-29, point 1: in the part that stays in sight, with its reason,
    and in every detail; in no cell and in no coin's line. A screen reader hears it at each cell."""

    result = _board(
        """
  await analyse("AA", { AA: { "1H": "tail", "1D": "wide", "1W": "short", "1M": "failed" } });
  const bands = visibleTexts($("#bands"));
  await fire(cell("AA", "4H"), "click");
  return [singleTimeframes.map((frame) => cellText("AA", frame)), own("AA"),
    bands.filter((text) => text.includes("NO_TRADE")), line($("#pin")).match(/NO_TRADE/g).length,
    $("#stripSaid").closest(".pin") !== null, details()[0].querySelector(".stamp").textContent,
    cell("AA", "4H").getAttribute("aria-label")];
""",
        payloads,
    )
    assert result[:2] == [
        ["chưa thấy", "", "chưa thấy", "chưa thấy", "thiếu dữ liệu", "lỗi, thử lại"],
        "Thanh khoản không đạt ở khung 1 ngày",
    ]
    assert result[2:5] == [[], 1, True]
    assert "NO_TRADE" in result[5] and "NO_TRADE" in result[6]


# ---- how far beyond the level: the red blocks, the sentence about the falls, the example in money


def _display(payload: dict, blocks: Any, falls: Any = None, example: Any = None) -> dict:
    """The backend's display field for the board (detail/board_display.py), as app.js reads it."""

    def add(changed: dict) -> None:
        changed["board_display"] = {
            "schema": "board-display.v1",
            "falls": {"blocks": blocks, "line": falls},
            "example": {"line": example},
        }

    return _changed(payload, add)


def test_a_cell_shows_the_backends_number_of_blocks_and_only_where_its_gate_warns(
    payloads: dict,
) -> None:
    """The number is the backend's, never worked out here; whether there is a block at all is
    decided by the gate's warning alone. An answer without a number it can show has the bolt."""

    tail, plain = payloads["tail"], payloads["plain"]
    other = _changed(_display(tail, 3), lambda p: p["board_display"].update(schema="v2"))
    kill = goldens._analysis(tail=True, kill=True)
    cases = {
        # name: the payload, blocks drawn, bolts drawn
        **{f"{count}": (_display(tail, count), count, 0) for count in range(1, 6)},
        "no warning": (_display(plain, 3), 0, 0),
        "a warning without a block": (_display(tail, 0), 0, 1),
        "no field": (tail, 0, 1),
        "another version": (other, 0, 1),
        **{f"no number: {bad!r}": (_display(tail, bad), 0, 1) for bad in (6, -1, 2.5, "3", None)},
        "no falls": (_changed(_display(tail, 1), lambda p: p["board_display"].update(falls=None)),
                     0, 1),
        "with the emergency stop": (_display(kill, 2), 2, 0),
    }
    result = _board(
        """
  const out = [];
  for (const payload of cases) {
    await advance(200000);
    await analyse("AA", { AA: { "1H": payload } });
    const one = cell("AA", "1H");
    const drawn = one.querySelector(".blocks");
    out.push([drawn ? drawn.children.length : 0, one.querySelectorAll(".bolt").length,
      drawn ? drawn.getAttribute("aria-hidden") : "true", one.getAttribute("aria-label")]);
  }
  return out;
""",
        payloads,
        cases=[payload for payload, *_ in cases.values()],
    )
    for (name, (_, blocks, bolts)), got in zip(cases.items(), result, strict=True):
        assert got[:3] == [blocks, bolts, "true"], name
        said = f"có cảnh báo biến động cực mạnh, {blocks} vạch, nhiều nhất là 5;"
        assert (said in got[3]) is (blocks > 0), name
        assert ("vạch" in got[3]) is (blocks > 0), name


def test_without_the_backends_word_on_the_falls_a_cell_never_says_that_there_were_none(
    payloads: dict,
) -> None:
    """The field is missing, or has no falls: the cell leads to the detail, which has every word."""

    plain = payloads["plain"]
    assert plain["board_display"]["falls"]["blocks"] == 0
    cases = {
        "chưa thấy": plain,
        "xem chi tiết": _changed(plain, lambda p: p.pop("board_display")),
        " xem chi tiết": _changed(plain, lambda p: p["board_display"].update(falls=None)),
        "thiếu dữ liệu": "short",
    }
    result = _board(
        """
  await analyse("AA", { AA: plan });
  return singleTimeframes.slice(0, 4).map((frame) => cellText("AA", frame));
""",
        payloads,
        plan=dict(zip(FRAMES, cases.values(), strict=False)),
    )
    assert result == [name.strip() for name in cases]


def test_the_legend_explains_a_bolt_while_there_is_one(payloads: dict) -> None:
    """What is said of the blocks is true with or without them; the bolt has a sentence of its own,
    for an answer that came without the backend's number, and only then."""

    bare = {
        name: _changed(payloads[name], lambda p: p.pop("board_display"))
        for name in ("plain", "tail")
    }
    blocks, bolt = _display(payloads["tail"], 2), bare["tail"]
    plans = [
        {"AA": {"1H": blocks}},
        {"AA": {"1H": blocks, "4H": bolt}},
        {"AA": {"all": bare["plain"], "1H": bolt}},
        {},
    ]
    result = _board(
        """
  const see = () => [shownText("#intro"), $("#legend").querySelectorAll("p").map(line),
    $("#legend").querySelectorAll(".key").length, $("#legend").querySelectorAll(".bolt").length];
  const out = [see()];
  for (const plan of plans) {
    await advance(200000);
    await analyse("AA", plan);
    out.push(see());
  }
  return [out, BOARD_WORDS];
""",
        payloads,
        plans=plans,
    )
    shown, words = result
    ends = [words["legendLoss"], words["legendOrder"]]
    without = [words["intro"], [words["legendBlocks"], *ends], 1, 0]
    beside = f"\ue002{words['legendBolt']}"
    with_one = [words["intro"], [words["legendBlocks"], beside, *ends], 1, 1]
    assert shown == [without, without, with_one, with_one, without]
    assert words["intro"] == (
        "Nhiều vạch đỏ là vượt ngưỡng xa hơn, không phải nhiều lần hơn. Số nhỏ, ít vạch vẫn chưa "
        "chắc an toàn."
    )
    # The full label, in both languages, once under the board.
    assert " ".join(shown[0][1]).count("Not validated by UCPE (UCPE chưa kiểm chứng).") == 1


def test_how_often_such_a_day_comes_is_the_backends_quantile(payloads: dict) -> None:
    """The page says it in days: were the backend's quantile to change, the sentence is wrong."""

    quantile = payloads["loss"]["risk_line"]["quantile_p"]
    assert quantile == 0.05 and payloads["loss"]["risk_line"]["horizon_hours"] == 24
    days = 1 / quantile
    assert days == round(days)
    said = run_page("return [BOARD_WORDS.lossOften, ...BOARD_WORDS.loss];")
    assert said == [
        f"Khoảng {days:.0f} ngày có 1 ngày như vậy.",
        *("24 giờ tới có thể mất ", "hơn "),
    ]


FALLS = (
    "Trong khoảng 8 ngày qua, hai nến 1 giờ giảm mạnh nhất giảm trung bình 7,8%, tính theo giá "
    "đóng nến. App coi vượt 2,5% là quá mạnh, nên ô này có 3 vạch đỏ. Đây không phải xác suất lỗ."
)
EXAMPLE = (
    "Ví dụ: với 1.000.000\u00a0₫, có thể mất hơn 160.000\u00a0₫. Đây chỉ là ví dụ, không phải số "
    "tiền nên mua."
)


def test_the_sentence_about_the_falls_stands_under_the_reasons_and_the_example_at_the_figure(
    payloads: dict,
) -> None:
    """It is what a red cell is pressed for. Both sentences are the backend's, whole; the example
    is only where the loss figure is, and never without it."""

    loss = _display(payloads["loss"], 0, FALLS, EXAMPLE)
    found = _opened(loss)["parts"]
    trade, risk = loss["first_screen"]["no_trade"], loss["risk_line"]["display"]
    assert found["Kết quả kiểm tra"] == [
        *(trade["headline"], *trade["reason_lines"], FALLS, trade["framing"]),
    ]
    assert found[risk["title"]] == [
        *(f"Hơn {risk['figure']}", risk["line"], EXAMPLE),
        *(risk["caveat_line"], risk["honesty_line"], risk["validation_line"]),
    ]
    # Without a NO_TRADE: under the gates, over the summary and its framing.
    kill = _opened(_display(payloads["kill"], 0, FALLS, EXAMPLE))["parts"]["Kết quả kiểm tra"]
    gates = payloads["kill"]["decision_view"]["gates"]
    assert kill[-3:] == [FALLS, gates["summary"], gates["framing"]]
    # No figure, no example of it; and a sentence that is none is not shown.
    pegged = _opened(_display(payloads["pegged"], 0, " ", EXAMPLE))
    assert EXAMPLE not in pegged["open"] and FALLS not in pegged["open"]
    unlabelled = _changed(loss, lambda p: p["risk_line"]["display"].pop("validation_line"))
    assert EXAMPLE not in _opened(unlabelled)["open"]
    # In the other five timeframes: their own falls, and neither the figure nor its example.
    result = _board(
        """
  await analyse("AA", { AA: { "4H": loss, "1H": tail } });
  await fire(cell("AA", "1H"), "click");
  return visibleTexts(details()[0].querySelector(".parts"));
""",
        payloads,
        loss=loss,
        tail=_display(payloads["tail"], 3, FALLS),
    )
    assert FALLS in result and EXAMPLE not in result and risk["figure"] not in result


# ---- a detail, opened in its place


# A browser's observer, moved by hand: `seen(top, inside)` is what it says of the coin's cells.
_SIGHT = """
const watchers = [];
globalThis.IntersectionObserver = class {
  constructor(tell, how) { Object.assign(this, { tell, how, on: null }); watchers.push(this); }
  observe(node) { this.on = node; }
  disconnect() { this.on = null; }
};
globalThis.getComputedStyle = () => ({ top: "65px" });
const watching = () => watchers.filter((one) => one.on);
const seen = (top, inside) => watching().forEach((one) =>
  one.tell([{ isIntersecting: inside, boundingClientRect: { top } }]));
"""


def test_the_six_buttons_come_only_when_the_coins_own_cells_are_out_of_sight(
    payloads: dict,
) -> None:
    result = _board(
        """
  $("#pin").offsetHeight = 100;
  await analyse("AA BB");
  const out = [hidden("#cols"), watching().length];
  await fire(cell("AA", "4H"), "click");
  out.push(hidden("#cols"), watching().map((one) => [one.on === cell("AA", "4H").parent,
    one.how.rootMargin]));
  const at = (top, inside) => { seen(top, inside); return !hidden("#cols"); };
  // In sight; gone up behind the part that stays; in sight again; below the window.
  out.push([at(300, true), at(-40, false), at(120, true), at(900, false), at(-40, false)]);
  // Pressed there, the detail changes, and the keyboard stays on the button.
  const six = () => $("#six").querySelectorAll("button");
  let how = null;
  FakeElement.prototype.focus = function (given) { focused = this; how = given; };
  await fire(six()[0], "click");
  out.push(details()[0].querySelector("h3").textContent, focused === six()[0], how);
  // (A button that is out of sight at that moment could not take the focus.)
  out.push(!hidden("#cols"));
  out.push(watching().length, details().length);
  // Closed, and there is nothing to change any more.
  at(-40, false);
  await fire(details()[0].querySelector("header button"), "click");
  return [...out, hidden("#cols"), watching().length, six().length];
""",
        payloads,
        before=_SIGHT,
    )
    assert result[:4] == [True, 0, True, [[True, "-165px 0px 0px"]]]
    assert result[4] == [False, True, False, False, True]
    assert result[5:8] == ["AA · 15 phút", True, {"preventScroll": True}]
    assert result[8] is True and result[9:] == [1, 1, True, 0, 0]


def test_a_detail_opens_in_its_band_from_what_the_page_holds(payloads: dict) -> None:
    result = _board(
        """
  await analyse("AA BB", { AA: { "4H": "loss" } });
  const sent = requests.length;
  const see = () => details().map((one) => [one.closest(".band") === band("AA") ? "AA" : "BB",
    one.querySelector("h3").textContent, one.getAttribute("aria-labelledby"), one.className]);
  const selected = () => $("#bands").querySelectorAll('[aria-selected="true"]')
    .map((one) => one.id);
  const six = () => $("#six").querySelectorAll("button").map((one) => one.textContent);
  const out = [see(), six()];
  await fire(cell("AA", "4H"), "click");
  out.push(see(), selected(), six(), shownText("#colsSaid"));
  // One at a time: another coin's takes its place.
  await fire(cell("BB", "1H"), "click");
  out.push(see(), selected());
  // From the row that stays in sight, without going back.
  await fire($("#six").querySelectorAll("button")[4], "click");
  out.push(see(), focused.getAttribute("aria-current"));
  // The same cell closes it, and so does its button, which gives the keyboard back to the cell.
  await fire(cell("BB", "1W"), "click");
  out.push(see(), selected());
  await fire(cell("AA", "1D"), "click");
  await fire(details()[0].querySelector("header button"), "click");
  out.push(see(), focused === cell("AA", "1D"), requests.length - sent);
  return out;
""",
        payloads,
    )
    assert result[:2] == [[], []]
    assert result[2:4] == [[["AA", "AA · 4 giờ", "cell-AA-4H", "detail at2"]], ["cell-AA-4H"]]
    assert result[4] == NAMES and result[5] == "AA: xem khung giờ khác"
    assert result[6:8] == [[["BB", "BB · 1 giờ", "cell-BB-1H", "detail at1"]], ["cell-BB-1H"]]
    assert result[8:10] == [[["BB", "BB · 1 tuần", "cell-BB-1W", "detail at4"]], "true"]
    assert result[10:12] == [[], []] and result[12:14] == [[], True]
    assert result[14] == 0, "every payload is on the page already: nothing was asked for"


def _opened(payload: dict, scenario: str = "", **options: Any) -> dict:
    """The open parts of the detail of one analysis on 4H, each by its title; its closed ones."""

    return run_page(
        _BOARD
        + scenario
        + """
  await analyse("BTC", { BTC: { "4H": payload } });
  await fire(cell("BTC", "4H"), "click");
  const one = details()[0];
  const parts = one.querySelector(".parts").children;
  const shown = Object.fromEntries(parts.map((part) => [visibleTexts(part)[0],
    visibleTexts(part).slice(1)]));
  return { head: visibleTexts(one.querySelector("header")), parts: shown,
    marks: one.querySelectorAll(".mark").map((mark) => [mark.textContent, mark.className]),
    folds: one.querySelectorAll("summary").map((fold) => fold.textContent),
    open: visibleTexts(one.querySelector(".parts")) };
""",
        sample=payload,
        all={"plain": payload},
        payload=payload,
        **options,
    )


def test_the_open_parts_are_the_backends_own_sentences_in_its_order(payloads: dict) -> None:
    payload = payloads["loss"]
    found = _opened(payload)
    screen, risk = payload["first_screen"], payload["risk_line"]["display"]
    trade = screen["no_trade"]
    assert found["head"][0] == "BTC · 4 giờ" and found["head"][-1] == "Đóng"
    assert re.fullmatch(
        r"Khung 4H, nến đóng lúc \d\d:\d\d ngày \d+/\d+(/\d+)? \(giờ Việt Nam\)", found["head"][1]
    )
    assert list(found["parts"]) == ["Kết quả kiểm tra", risk["title"], DATA]
    assert found["parts"]["Kết quả kiểm tra"] == [
        *(trade["headline"], *trade["reason_lines"], payload["board_display"]["falls"]["line"]),
        trade["framing"],
    ]
    assert found["parts"][risk["title"]] == [
        *(f"Hơn {risk['figure']}", risk["line"], payload["board_display"]["example"]["line"]),
        *(risk["caveat_line"], risk["honesty_line"], risk["validation_line"]),
    ]
    data = found["parts"][DATA]
    assert data[::2][:5] == [
        *("Chênh giá mua/bán", "Tiền chờ ở 5 mức giá tốt nhất, bên ít hơn"),
        *("Tổng chi phí mua rồi bán", "Kết quả này tính tới", "Lưu kết quả"),
    ]
    assert data[9] == "Saved to Recent Analysis history"
    assert data[10:] == [
        f"Dữ liệu khung này: {screen['data']['word']}",
        screen["data"]["text"],
    ]
    # The older chances and the technical part are there, and closed.
    assert found["folds"] == [
        "Con số lên/xuống cũ: không tốt hơn tung đồng xu",
        "Thông tin khác (kỹ thuật)",
    ]
    assert not any("%" in text and "Lên" in text for text in found["open"])


def test_the_measured_figures_are_the_backends(payloads: dict) -> None:
    def measured(payload: dict) -> None:
        payload["liquidity_state"].update(status="OK", spread_frac=0.0001, top_depth_quote=38400.4)
        payload["decision_view"]["cost"].update(round_trip_cost_frac=0.00256, caveat="A caveat.")
        payload["decision_view"]["time"]["horizon_end_utc"] = "2031-01-04T00:00:00Z"

    rows = _opened(_changed(payloads["loss"], measured))["parts"][DATA]
    assert rows[1:8:2] == ["0,01%", "38.400 USDT", "0,26%", "07:00 ngày 4/1/2031"]
    assert "A caveat." in rows
    # What was not measured is said, and never reads as a zero.
    rows = _opened(payloads["unusable"])["parts"][DATA]
    assert payloads["unusable"]["liquidity_state"]["top_depth_quote"] == 0.0
    assert rows[1:4:2] == ["chưa đo được", "chưa đo được"]


@pytest.mark.parametrize("name", ["plain", "tail", "wide", "unusable"])
def test_each_reason_has_the_sign_of_its_own_gate(payloads: dict, name: str) -> None:
    """The backend lists the reasons of a NO_TRADE by kind, and the page finds each one's gate by
    the same order. Were the two orders to part, a sign would stand beside another reason."""

    by_words = {
        "thanh khoản hiện tại": ("\ue001", "mark on"),
        "biến động cực mạnh": ("\ue002", "mark on"),
        "chi phí mua bán ước tính": ("\ue003", "mark on"),
        "bằng chứng app đoán": ("\ue004", "mark"),
        "không đo được thanh khoản": ("?", "mark miss"),
    }
    found = _opened(payloads[name])
    lines = payloads[name]["first_screen"]["no_trade"]["reason_lines"]
    expected = [next(sign for words, sign in by_words.items() if words in line) for line in lines]
    assert [tuple(mark) for mark in found["marks"]] == expected


def test_without_a_no_trade_the_detail_says_the_views_own_words_and_every_gate(
    payloads: dict,
) -> None:
    payload = payloads["kill"]
    view = payload["decision_view"]
    assert payload["first_screen"]["no_trade"] is None
    gates = view["gates"]
    assert _opened(payload)["parts"]["Kết quả kiểm tra"] == [
        view["headline"],
        view["detail"],
        *(f"{block['headline']}: {block['detail']}" for block in gates["blocks"]),
        payload["board_display"]["falls"]["line"],
        gates["summary"],
        gates["framing"],
    ]
    # A first screen that cannot be read hides neither the NO_TRADE nor the backend's reasons.
    broken = _changed(payloads["plain"], lambda p: p["first_screen"]["no_trade"].pop("framing"))
    said = _opened(broken)["parts"]["Kết quả kiểm tra"]
    view = broken["decision_view"]
    assert said[:3] == [NO_TRADE, view["headline"], view["detail"]]
    assert said[-2:] == [view["gates"]["summary"], view["gates"]["framing"]]


def test_a_served_reference_keeps_its_own_display_in_sight(payloads: dict) -> None:
    payload = payloads["reference"]
    display = payload["reference_state"]["display"]
    found = _opened(payload)
    assert list(found["parts"])[-1] == display["title"] == "Descriptive reference"
    said = found["parts"][display["title"]]
    apart = ("title", "history_line", "retention_line")
    lines = [value for key, value in display.items() if key not in apart]
    assert said[: len(lines)] == lines
    # How long the app holds it is said once, beside its save.
    assert display["retention_line"] not in found["open"]
    assert "In band (inside the decision band)" in said
    assert said[-1] == payload["decision_brief"]["uncalibrated_banner"]
    # It is held for this session of the app: a short word in the list, the backend's sentence under
    # it, where it squeezes no label.
    data = found["parts"][DATA]
    at = data.index("Lưu kết quả")
    assert data[at + 1 : at + 3] == ["Chỉ giữ tạm", display["history_line"]]


def test_nothing_is_said_twice_in_what_is_open(payloads: dict) -> None:
    """On the board, and in a detail; and the technical part does not repeat the result, the
    reference or the save that stand above it."""

    result = _board(
        """
  await analyse("AA BB CC DD", { AA: { "4H": "loss", "1H": "wide" }, BB: { "4H": "pegged" },
    CC: { "4H": "reference", "1H": "failed", "1W": "short" }, DD: { "4H": "kill" } });
  const twice = (texts) => {
    const seen = new Map();
    for (const text of texts) for (const one of text.split(/(?<=[.!?])\\s+/)) {
      if (one.length > 30) seen.set(one, (seen.get(one) ?? 0) + 1);
    }
    return [...seen].filter(([, count]) => count > 1).map(([text]) => text);
  };
  const out = { board: twice(visibleTexts($("#board"))) };
  for (const coin of ["AA", "BB", "CC", "DD"]) {
    await fire(cell(coin, "4H"), "click");
    const one = details()[0];
    out[coin] = twice(visibleTexts(one));
    // Sentences: the label of a row may stand over the same row in both.
    const above = new Set(visibleTexts(one.querySelector(".parts")).filter((text) =>
      text.length > 40));
    openFolds(one);
    const view = one.querySelector(".fold .detail-section");
    out[`${coin} view`] = visibleTexts(view).filter((text) => above.has(text));
  }
  return out;
""",
        payloads,
    )
    # Once in each coin's band: over its own cells, and under its own figure.
    assert result.pop("board") == [
        "Khoảng 20 ngày có 1 ngày như vậy.",
        "Cú giảm quá mạnh trước đây, chỉ trong:",
    ]
    assert result == {
        key: [] for coin in ("AA", "BB", "CC", "DD") for key in (coin, f"{coin} view")
    }


def test_the_technical_part_asks_for_its_figures_only_when_it_is_opened(payloads: dict) -> None:
    result = _board(
        """
  await analyse("AA");
  await fire(cell("AA", "4H"), "click");
  const sent = requests.length;
  const fold = details()[0].querySelectorAll("details").at(-1);
  const out = [fold.children.length, requests.slice(sent).length];
  openFolds(details()[0]);
  await settle();
  out.push(requests.slice(sent).map((one) => one.path), visibleTexts(fold, [])
    .some((text) => text.includes('"run_id": "run_AA_4H"')));
  // Closed and opened again, it is not built a second time.
  const built = fold.children.length;
  openFolds(details()[0]);
  return [...out, fold.children.length === built,
    fold.querySelectorAll(".download-json-button").length];
""",
        payloads,
    )
    assert result[:2] == [1, 0], "its title alone"
    assert len(result[2]) == 1 and result[2][0].startswith("/v1/calibration")
    assert result[3:] == [True, True, 1], "the whole answer, and its download"


def test_the_loss_figure_is_on_four_hours_only_and_the_others_lead_there(payloads: dict) -> None:
    result = _board(
        """
  await analyse("AA BB CC", { AA: { "4H": "loss" }, BB: { "4H": "pegged" },
    CC: { "4H": "failed" } });
  const loss = () => visibleTexts(details()[0].querySelector(".parts").children[1]);
  const out = [];
  for (const coin of ["AA", "BB", "CC"]) {
    await fire(cell(coin, "1H"), "click");
    out.push(loss());
  }
  await fire(cell("AA", "1D"), "click");
  await fire(details()[0].querySelectorAll("button").find((one) =>
    one.textContent === "Xem khung 4 giờ"), "click");
  return [...out, details()[0].querySelector("h3").textContent, focused === cell("AA", "4H")];
""",
        payloads,
    )
    pegged = payloads["pegged"]["risk_line"]["display"]
    only = "Số % ở hàng trên được tính ở khung 4 giờ."
    assert result[0] == ["24 giờ tới", only, "Xem khung 4 giờ"], "the figure is not repeated"
    assert result[1] == [pegged["title"], pegged["line"]]
    assert result[2] == ["24 giờ tới", "Chưa có số: khung 4 giờ chưa phân tích được."]
    assert result[3:] == ["AA · 4 giờ", True]


OVER = "Số này đã hết hạn lúc {}. Phân tích lại để xem số mới."


def _moment(utc: str) -> str:
    """The instant in the page's words, worked out here (Vietnam is seven hours ahead of UTC)."""

    local = datetime.fromisoformat(utc) + timedelta(hours=7)
    return f"{local:%H:%M} ngày {local.day}/{local.month}"


def test_an_estimate_that_has_run_out_is_shown_nowhere(payloads: dict) -> None:
    """A board left open over night: the figure was of the 24 hours that are over. The backend says
    when (decision_view.time.horizon_end_utc of the 4-hour analysis)."""

    end = payloads["loss"]["decision_view"]["time"]["horizon_end_utc"]
    figure = payloads["loss"]["risk_line"]["display"]["figure"]
    result = _board(
        """
  const left = () => Date.parse(end) - Date.now();
  await analyse("AA BB CC", { AA: { "4H": "loss" }, BB: { "4H": "pegged" } });
  await advance(200000);
  await fire(cell("AA", "4H"), "click");
  const see = () => [...[".loss", ".note"].map((part) => line(band("AA").querySelector(part))),
    visibleTexts(details()[0].querySelector(".loss-part"))];
  const others = () => ["BB", "CC"].map((coin) => line(band(coin).querySelector(".note")));
  const out = { others: others(), state: state(), strip: strip(), cell: cellText("AA", "4H"),
    timers: timers.map((one) => one.at - Date.parse(end)) };
  await advance(left() - 1);
  out.before = see();
  await advance(1);
  out.after = see();
  out.page = visibleTexts($("#board")).some((text) => text.includes(figure));
  out.kept = [others(), state(), strip(), cellText("AA", "4H")];
  out.none = timers.length;
  await fire(cell("AA", "1H"), "click");
  out.elsewhere = see()[2];
  // Analysed again, the new figure stands there.
  const later = structuredClone(all.loss);
  later.decision_view.time.horizon_end_utc = new Date(Date.now() + 3600000).toISOString();
  await analyse("AA", { AA: { "4H": later } });
  out.again = band("AA").querySelector(".loss b").textContent;
  return out;
""",
        payloads,
        end=end,
        figure=figure,
    )
    over = OVER.format(_moment(end))
    assert result["before"][0].endswith(figure) and f"Hơn {figure}" in result["before"][2]
    title = "24 giờ tới"
    assert result["after"] == ["", over, [title, over]], "no figure, and no coming 24 hours"
    assert result["page"] is False
    assert result["kept"] == [result[key] for key in ("others", "state", "strip", "cell")]
    assert result["timers"] == [0], "one timer, for the moment of the next end: no poll"
    assert result["none"] == 0
    assert result["elsewhere"] == [title, over]
    assert result["again"] == figure


@pytest.mark.parametrize("how", ["visibilitychange", "pageshow"])
def test_a_page_that_slept_is_looked_at_when_it_is_seen_again(payloads: dict, how: str) -> None:
    """A phone stops a sleeping page's timers: what ran out meanwhile goes when the page is back."""

    result = _board(
        """
  await analyse("AA BB", { AA: { "4H": "loss" }, BB: { "4H": "loss" } });
  const notes = () => ["AA", "BB"].map((coin) => line(band(coin).querySelector(".note")));
  const tell = (kind) => (kind === "pageshow" ? windowListeners : documentListeners)
    .filter(([type]) => type === kind).forEach(([, listener]) => listener({ type: kind }));
  // Two days pass, and no timer is run.
  pageNow += 2 * 86400000;
  const out = [notes()];
  document.hidden = true;
  tell("visibilitychange");
  out.push(notes());
  document.hidden = false;
  tell(how);
  return [...out, notes()];
""",
        payloads,
        how=how,
    )
    over = OVER.format(_moment(payloads["loss"]["decision_view"]["time"]["horizon_end_utc"]))
    assert result == [[NOTE] * 2, [NOTE] * 2, [over] * 2]


def test_nothing_is_watched_once_the_board_is_gone(payloads: dict) -> None:
    result = _board(
        """
  await analyse("AA", { AA: { "4H": "loss" } });
  await advance(200000);
  const out = [timers.length];
  await fire($("#logoutButton"), "click");
  return [...out, timers.length, lossTimer];
""",
        payloads,
    )
    assert result == [1, 0, None]


def test_a_detail_opened_early_learns_of_the_loss_figure_when_it_comes(payloads: dict) -> None:
    result = _board(
        """
  await press("AA");
  const late = waiting.splice(2, 1)[0];
  await reply(by({}));
  await fire(cell("AA", "1H"), "click");
  const loss = () => visibleTexts(details()[0].querySelector(".loss-part"));
  const out = [loss()];
  late.done(made("loss", late));
  await settle();
  return [...out, loss(), details()[0].querySelector(".parts").children.length];
""",
        payloads,
    )
    assert result[0] == ["24 giờ tới", "Chưa có số: khung 4 giờ đang phân tích."]
    assert result[1][1] == "Số % ở hàng trên được tính ở khung 4 giờ." and result[2] == 3


def test_missing_data_have_a_detail_that_says_why(payloads: dict) -> None:
    result = _board(
        """
  await analyse("AA", { AA: { "1W": "short", "4H": "loss" } });
  await fire(cell("AA", "1W"), "click");
  return [visibleTexts(details()[0]), $("#six").querySelectorAll("button").map((one) =>
    Boolean(one.disabled)), asked().length];
""",
        payloads,
        observed=True,
    )
    assert result[0][:7] == [
        *("AA · 1 tuần", "Khung 1W", "Đóng", "Kết quả kiểm tra"),
        "Dữ liệu không đủ để đánh giá",
        "Sàn chưa có đủ nến ở khung giờ này để phân tích.",
        "Đây là thiếu dữ liệu, không phải nhận định về thị trường.",
    ]
    assert result[1] == [False] * 6 and result[2] == 6, "and nothing is asked for again"


def test_the_save_of_the_open_analysis_changes_where_it_is_shown(payloads: dict) -> None:
    result = _board(
        """
  receipts = receipt("PENDING");
  await analyse("AA");
  await fire(cell("AA", "4H"), "click");
  const saved = () => [details()[0].querySelector("[data-save-receipt]").textContent,
    ...visibleTexts(details()[0].querySelector("[data-save-note]"))];
  const out = [saved()];
  receipts = (id) => receipt(id === "run_AA_4H" ? "FAILED" : "SAVED")(id);
  await advance(10000);
  out.push(saved(), $("#savesSaid").textContent);
  await fire(cell("AA", "1H"), "click");
  return [...out, saved()];
""",
        payloads,
    )
    assert result == [
        ["Saving… not yet confirmed"],
        [
            "Chưa xác nhận",
            "Save not confirmed: this analysis may be missing from Recent Analysis history after a "
            "restart",
        ],
        " · đã lưu 5/6 · 1 khung giờ chưa xác nhận lưu xong, có thể mất khỏi Lịch sử",
        ["Saved to Recent Analysis history"],
    ]


def test_a_served_reference_is_held_only_once_the_backend_says_so(payloads: dict) -> None:
    """Its save is asked for like any other: until it is answered, or when it is not confirmed, the
    row says that, and never that the analysis is held."""

    result = _board(
        """
  const out = [];
  for (const state of ["PENDING", "FAILED", "SAVED"]) {
    await advance(200000);
    receipts = receipt(state);
    await analyse("AA", { AA: { "4H": "reference" } });
    await fire(cell("AA", "4H"), "click");
    const detail = details()[0];
    out.push([detail.querySelector("[data-save-receipt]").textContent,
      detail.querySelector("[data-save-note]").textContent]);
  }
  return out;
""",
        payloads,
    )
    line = payloads["reference"]["reference_state"]["display"]["history_line"]
    assert result == [
        ["Saving… not yet confirmed", ""],
        [
            "Chưa xác nhận",
            "Save not confirmed: this analysis may be missing from Recent Analysis history after a "
            "restart",
        ],
        ["Chỉ giữ tạm", line],
    ]


def test_the_arrow_keys_go_through_a_coins_cells(payloads: dict) -> None:
    result = _board(
        """
  await analyse("AA BB");
  const out = [];
  cell("AA", "15m").focus();
  for (const key of ["ArrowRight", "ArrowRight", "ArrowLeft", "ArrowLeft", "ArrowLeft", "a"]) {
    const event = await fire(focused, "keydown", { key });
    out.push([focused.id, event.defaultPrevented]);
  }
  const row = cell("AA", "15m").parent;
  return [out, row.getAttribute("role"), row.getAttribute("aria-label"), details().length];
""",
        payloads,
    )
    moved = [[f"cell-AA-{frame}", True] for frame in ("1H", "4H", "1H", "15m", "1M")]
    assert result == [[*moved, ["cell-AA-1M", False]], "tablist", "AA: chọn khung giờ", 0]


# ---- presses


def test_a_failed_cell_is_asked_for_again_alone(payloads: dict) -> None:
    result = _board(
        """
  await press("AA BB");
  await reply(by({ AA: { "1H": "failed", "1D": "failed" } }));
  const out = [];
  // Before the run is over a press on it asks for nothing.
  const during = asked().length;
  await fire(cell("AA", "1H"), "click");
  out.push(asked().length - during, details().length);
  await finish();
  const see = () => ["1H", "1D"].map((frame) => [cellText("AA", frame),
    cell("AA", frame).getAttribute("aria-disabled")]);
  out.push(see());
  cell("AA", "1H").focus();
  const sent = asked().length;
  void fire(cell("AA", "1H"), "click");
  await settle();
  out.push(see(), asked().slice(sent), Boolean($("#start").disabled), strip()[1]);
  await fire(cell("AA", "1D"), "click");
  out.push(asked().length - sent);
  await reply(by({}));
  await advance(1000);
  out.push(see(), strip()[1], $("#savesSaid").textContent, focused === cell("AA", "1H"));
  // It fails again: it can be asked for once more.
  void fire(cell("AA", "1D"), "click");
  await settle();
  await reply(by({ AA: { "1D": "failed" } }));
  out.push(see()[1]);
  return out;
""",
        payloads,
    )
    again = ["lỗi, thử lại", None]
    assert result[:3] == [0, 0, [again, again]]
    assert result[3] == [["…", "true"], ["lỗi", "true"]], "one at a time"
    assert result[4:6] == [["AA 1H METRICS_ONLY"], True]
    assert result[6] == (
        f"NO_TRADE: {REASON} 1 khung giờ chưa phân tích được. 1 khung giờ đang phân tích."
    )
    assert result[7] == 1, "and no second one beside it"
    assert result[8] == [["chưa thấy", None], again]
    assert result[9] == f"NO_TRADE: {REASON} 1 khung giờ chưa phân tích được."
    assert result[10:12] == ["", True], "its save is one more, and the focus stays"
    assert result[12] == again


def test_one_press_one_run_and_the_same_coins_again_after_a_while(payloads: dict) -> None:
    result = _board(
        """
  await press("AA");
  // A second press, on either button, starts nothing.
  await fire($("#start"), "click");
  await fire($("#again"), "click");
  const out = [asked().length, Boolean($("#start").disabled), Boolean($("#again").disabled)];
  await finish();
  const again = () => [shownText("#againSaid"), $("#again").getAttribute("aria-label"),
    Boolean($("#again").disabled)];
  out.push(again());
  await fire($("#again"), "click");
  out.push(asked().length);
  await advance(13999);
  out.push(again()[2]);
  await advance(1);
  out.push(again());
  void fire($("#again"), "click");
  await settle();
  return [...out, asked().length];
""",
        payloads,
    )
    waits = "Phân tích lại (chờ 14 giây)"
    assert result[:4] == [6, True, True, [waits, waits, True]]
    assert result[4:6] == [6, True]
    assert result[6:] == [["Phân tích lại", "Phân tích lại", False], 12]


def test_the_slot_makes_room_for_the_board_and_comes_back(payloads: dict) -> None:
    result = _board(
        """
  const see = () => [!hidden("#slot"), !hidden("#board"),
    $("#change").getAttribute("aria-expanded")];
  const out = [see().slice(0, 2)];
  await press("AA");
  out.push(see());
  await fire($("#change"), "click");
  out.push(see(), chips());
  await finish();
  out.push(see());
  await fire($("#change"), "click");
  return [...out, see()];
""",
        payloads,
    )
    assert result == [
        [True, False],
        [False, True, "false"],
        [True, True, "true"],
        ["AA"],
        [True, True, "true"],
        [False, True, "false"],
    ]


def test_a_press_that_waits_can_be_taken_back_and_the_old_board_stays_whole(payloads: dict) -> None:
    result = _board(
        """
  receipts = receipt("PENDING");
  await analyse("AA BB");
  await advance(20000);
  await fire($("#change"), "click");
  const see = () => [!hidden("#waiting"), !hidden("#slot"),
    $("#bands").querySelectorAll(".name").map((one) => one.childNodes[0].textContent)];
  await press("CC");
  const out = [see(), shownText("#waitingSaid"), asked().length];
  // The old board can still be read.
  await fire(cell("AA", "4H"), "click");
  out.push(details().length);
  await fire($("#cancelWait"), "click");
  out.push(see(), chips(), asked().length, Boolean($("#start").disabled), focused === $("#start"));
  return out;
""",
        payloads,
    )
    waits = "Đang chờ lưu xong lần phân tích trước, còn 12 khung giờ. Xong thì app phân tích."
    assert result[0] == [True, False, ["AA", "BB"]]
    assert result[1:4] == [waits, 12, 1]
    assert result[4:] == [[False, True, ["AA", "BB"]], ["CC"], 12, False, True]


def test_a_waiting_press_starts_by_itself_and_takes_the_old_board_away(payloads: dict) -> None:
    result = _board(
        """
  receipts = receipt("PENDING");
  await analyse("AA BB");
  await fire(cell("AA", "4H"), "click");
  await press("CC");
  const names = () => $("#bands").querySelectorAll(".name").map((one) =>
    one.childNodes[0].textContent);
  const out = [names()];
  receipts = receipt("SAVED");
  await advance(1000);
  out.push(names(), !hidden("#waiting"), details().length, strip()[0], hidden("#cols"));
  return out;
""",
        payloads,
    )
    assert result == [["AA", "BB"], ["CC"], False, 0, "Đang phân tích", True]


@pytest.mark.parametrize("how", ["sign-out", "expired"])
def test_the_session_ends_in_the_middle_and_nothing_of_it_stays(payloads: dict, how: str) -> None:
    result = _board(
        """
  await press("AA BB");
  await reply(by({}));
  await fire(cell("AA", "4H"), "click");
  if (how === "sign-out") await fire($("#logoutButton"), "click");
  else {
    waiting.shift().done({ status: 401, body: {} });
    await settle();
  }
  const see = () => [hidden("#workspace"), hidden("#board"), hidden("#slot"),
    $("#bands").children.length, details().length, overviewPayloads.size];
  const out = [see(), $("#loginStatus").textContent];
  // What was still on its way comes back to no one.
  await finish();
  out.push(see(), chips());
  await signIn();
  out.push(see().slice(0, 4), Boolean($("#start").disabled));
  await analyse("CC");
  return [...out, strip()[0]];
""",
        payloads,
        how=how,
    )
    gone = [True, True, False, 0, 0, 0]
    expired = "Your session expired. Please sign in again."
    assert result[0] == gone and result[1] == (expired if how == "expired" else "")
    assert result[2:4] == [gone, ["AA", "BB"]], "the list is the person's own, and stays"
    assert result[4:] == [[False, True, False, 0], False, HEAD]


def test_leaving_the_board_and_coming_back_changes_nothing(payloads: dict) -> None:
    result = _board(
        """
  await press("AA BB");
  await reply(by({}));
  const tab = (at) => fire($("nav").querySelectorAll("button")[at], "click");
  await tab(2);
  const out = [hidden("#tab-board"), hidden("#tab-history")];
  // It goes on while another part is shown.
  await finish();
  await tab(0);
  out.push(hidden("#tab-board"), strip(), asked().length);
  await fire(cell("BB", "1H"), "click");
  await tab(1);
  await tab(0);
  return [...out, details().length];
""",
        payloads,
    )
    assert result == [
        *(True, False, False),
        [HEAD, f"NO_TRADE: {REASON}"],
        *(12, 1),
    ]


# ---- the sheet, the words


def test_the_sheet_opens_and_closes_with_and_without_a_browsers_dialog(payloads: dict) -> None:
    result = _board(
        """
  await analyse("AA");
  const box = $("#whyBox");
  await fire($("#why"), "click");
  const out = [[box.getAttribute("open"), box.className]];
  const sent = await fire($("#whyForm"), "submit");
  out.push([box.getAttribute("open"), box.className, sent.defaultPrevented,
    focused === $("#why")]);
  // A browser that has it is asked to do it.
  const did = [];
  box.showModal = () => did.push("open");
  box.close = () => did.push("close");
  await fire($("#why"), "click");
  await fire(box, "click");
  return [...out, did, visibleTexts(box)];
""",
        payloads,
    )
    assert result[0] == ["", "frame sheet laid"]
    assert result[1] == [None, "frame sheet", True, True], "the form itself is never sent"
    assert result[2] == ["open", "close"], "a tap beside the sheet closes it"
    assert result[3][0] == "Vì sao coin nào cũng NO_TRADE?" and result[3][-1] == "Đã hiểu"
    assert "vừa giảm" not in " ".join(result[3]), "the measure looks back up to four years"


def test_the_pages_own_words_stand_in_one_block() -> None:
    """None of them is written a second time, in app.js or in the page; and none is one of those
    the readers misunderstood."""

    code = app_code()
    start = code.index("// ---- The page's own words on the board and in an open detail")
    end = code.index("\n};\n", code.index("const BOARD_WORDS = {")) + 4
    block, rest = code[start:end], code[:start] + code[end:]
    joined = re.sub(r'" \+\n\s+"', "", re.sub(r"//.*", "", block))
    words = [one for one in re.findall(r'"([^"\n]{12,})"', joined)]
    assert len(words) > 30
    for word in words:
        assert f'"{word}"' not in rest, word
        assert f">{word}<" not in INDEX.read_text(encoding="utf-8"), word
    for misread in ("Đổi coin", "vừa giảm", "gần đây", "mức cho phép", "Ngày xấu", "Càng nhiều"):
        assert misread not in joined, misread
    # Every word of the block is used: none is left from an older form.
    names = re.findall(r"^  (\w+):", block, re.MULTILINE)
    assert len(names) > 30
    states = {
        *("EPISTEMIC_VOID", "PROVIDER_DEGRADED", "KILL_SWITCH", "SHELTER_MODE_BLOCK", "failed"),
    }
    named = ["", "intro", "whyTitle", "whyReason", "whyUseTitle", "whyUse"]
    used = rest + "BOARD_WORDS.".join(named)
    for name in set(names) - states:
        assert f"BOARD_WORDS.{name}" in used, name


def test_the_sheets_title_is_true_for_what_was_judged(payloads: dict) -> None:
    result = _board(
        """
  const out = [];
  for (const plan of plans) {
    await advance(200000);
    await analyse("AA", { AA: plan });
    await fire($("#why"), "click");
    out.push(shownText("#whyTitle"));
    await fire($("#whyForm"), "submit");
  }
  return out;
""",
        payloads,
        plans=[{}, {"1W": "short", "1M": "failed"}, {"1H": "kill"}, {"1H": "claim"}],
    )
    every, some = "Vì sao coin nào cũng NO_TRADE?", "Vì sao app không báo mua hay bán?"
    assert result == [every, every, some, some]


def test_the_words_of_the_board_name_no_direction_and_no_deed() -> None:
    page = " ".join(run_page("""
  return [...["#legend", "#intro", "#whyBox"].flatMap((part) => visibleTexts($(part))),
    JSON.stringify(BOARD_WORDS)];
"""))
    wrongs = (r"nên mua(?! coin nào)", "nên bán", "sẽ tăng", "chắc chắn", "lãi", "an toàn hơn")
    for wrong in wrongs:
        assert not re.search(wrong, page, re.IGNORECASE), wrong
    assert "vẫn chưa chắc an toàn" in page
    assert "Bảng này không nói nên mua coin nào" in page
    assert "Đây không phải mức lỗ tối đa" in page and "không phải dự báo" in page
