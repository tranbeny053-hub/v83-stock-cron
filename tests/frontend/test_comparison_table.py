"""The comparison table above the cards of a batch: several coins, one row each.

The analyses are the real backend's; the page is the real index.html with the real app.js
(page_stand_in.py), and every batch goes through the page's own form. The table words nothing of
its own about a coin: each cell is what the coin's payload says and its card shows.
"""

from __future__ import annotations

import copy
from types import SimpleNamespace
from typing import Any

import fullscreen_goldens as goldens
import pytest
import test_accepted_state_rendering as harness
from page_stand_in import APP, INDEX, run_page

import crypto_probability_engine.api.analysis_service as service
from tests.api.test_lean_reference_wiring import _analyze, _setup

HEADS = [
    "Coin",
    "Dữ liệu",
    "Mức lỗ 24 giờ (ước tính, chưa kiểm chứng)",
    "Kết quả kiểm tra",
    "Lưu kết quả",
    "Chi tiết",
]
ORDER_NOTE = "Xếp theo thứ tự bạn nhập, không phải xếp hạng. Bảng này không nói nên mua coin nào."
LOSS_NOTE = (
    "Mức lỗ: ước tính cứ 20 ngày thì khoảng 1 ngày, giá sau 24 giờ giảm hơn mức này; không phải "
    "mức lỗ tối đa."
)
LAST_NOTE = (
    "Không có cảnh báo không có nghĩa là an toàn. Not validated by UCPE (UCPE chưa kiểm chứng)."
)
NOT_KEPT = "Không lưu: chưa cài nơi lưu trữ"
LINE = "validation_line"
REFUSED = {"error": {"code": "INVALID_SYMBOL", "message": "Invalid or unsupported symbol."}}


@pytest.fixture(scope="module")
def payloads() -> dict[str, dict]:
    with pytest.MonkeyPatch.context() as patch:
        _setup(patch)

        def analyzed(number: int, symbol: str, timeframe: str = "4H") -> dict:
            patch.setattr(service, "uuid4", lambda: SimpleNamespace(hex=f"{number:032x}"))
            return _analyze(timeframe, symbol=symbol)

        found = {
            "strk": analyzed(1, "STRK"),
            "home": analyzed(2, "HOME"),
            "paxg": analyzed(3, "PAXG"),
            "btc": analyzed(4, "BTC"),
            "hour": analyzed(5, "XRP", "1H"),
        }
    # An active risk gate, and a gate result with no NO_TRADE of its own (the kill switch: ABORT).
    found["risk"] = goldens._analysis(tail=True)
    found["abort"] = goldens._analysis(kill=True)
    found["unreadable"] = harness._without(copy.deepcopy(found["home"]), "first_screen")
    return found


def _ok(payload: dict, entered: str) -> dict:
    return {"symbol": entered, "status": "OK", "run_id": payload["run_id"]}


def _batch(*items: tuple[str, dict | None]) -> dict:
    """The answer of POST /v1/analyze_batch, its results in another order than its items."""

    answer: dict[str, list] = {"results": [], "errors": [], "items": []}
    for index, (entered, payload) in enumerate(items):
        if payload is None:
            error = {"index": index, "symbol": entered, "detail": REFUSED}
            answer["errors"].append(error)
            answer["items"].append({**error, "status": "ERROR"})
        else:
            answer["results"].insert(0, payload)
            answer["items"].append({"index": index, **_ok(payload, entered)})
    return answer


_SHOW = r"""
  const RECEIPT = "/v1/analyze/receipt/";
  let receipt = () => ({ status: 404, body: {} });
  const run = async (answer) => {
    requests.length = 0;
    serve = (path) => path === "/v1/analyze_batch" ? { status: 200, body: answer }
      : path.startsWith(RECEIPT) ? receipt(path.slice(RECEIPT.length)) : undefined;
    await type("#radarText", "AA/USDT BB/USDT");
    await fire($("#batchForm"), "submit");
  };
  const target = $("#batchResult");
  const table = () => {
    const block = target.querySelector(".compare");
    if (!block) return null;
    const cells = (row) => row.childNodes.filter((one) => one instanceof FakeElement);
    return {
      first: target.children[0] === block,
      caption: block.querySelector("caption").textContent,
      heads: block.querySelectorAll("thead th").map((one) =>
        [one.attributes.scope, one.textContent.trim()]),
      rows: block.querySelectorAll("tbody tr").map((row) => cells(row).map((cell) =>
        visibleTexts(cell))),
      tags: block.querySelectorAll("tbody tr").map((row) => cells(row).map((one) => one.tagName)),
      labels: block.querySelectorAll("tbody tr").map((row) => cells(row).map((cell) =>
        cell.getAttribute("data-label"))),
      classes: block.querySelectorAll("tbody tr").map((row) => [row.className,
        ...cells(row).map((cell) => cell.className)]),
      spans: block.querySelectorAll("[colspan]").map((one) => one.getAttribute("colspan")),
      kept: block.querySelectorAll("[data-keep-text]").map((one) => one.textContent),
      note: block.querySelector(".compare-note").textContent.replace(/\s+/g, " ").trim(),
      all: [...classNames(block)].sort(),
    };
  };
  const cards = () => target.querySelectorAll(".timeframe-card");
"""


def _draw(answer: dict, scenario: str = "return table();", **options: Any) -> Any:
    return run_page(_SHOW + "await run(answer);" + scenario, answer=answer, **options)


def _check(payload: dict) -> list[str]:
    """The reasons are never shown without the backend's sentence that says what they are."""

    trade = payload["first_screen"]["no_trade"]
    return [trade["headline"], *trade["reason_lines"], trade["framing"]]


def _data(payload: dict) -> list[str]:
    data = payload["first_screen"]["data"]
    return [data["word"], data["text"]]


def test_one_row_for_each_coin_in_the_order_they_were_entered(payloads: dict) -> None:
    """The results come in another order than the items: the rows follow the items, whatever a
    coin's figure is, and an item that failed keeps its place."""

    strk, paxg, home = payloads["strk"], payloads["paxg"], payloads["home"]
    shown = _draw(_batch(("paxg", paxg), ("$NOPE", None), ("strk", strk), ("HOME", home)))
    assert shown["first"] is True, "above the cards"
    assert shown["caption"] == "4 coin bạn vừa xem"
    assert shown["heads"] == [["col", head] for head in HEADS]
    display = strk["risk_line"]["display"]
    figure, validation = display["figure"], display["validation_line"]
    assert strk["risk_line"]["status"] == "AVAILABLE" and figure.endswith("%")
    assert validation == "Not validated by UCPE (UCPE chưa kiểm chứng)."
    assert paxg["risk_line"]["status"] == "UNAVAILABLE"
    rows = {
        name: [[f"{name}/USDT"], _data(payload), loss, _check(payload), [NOT_KEPT], ["Chi tiết"]]
        for name, payload, loss in (
            ("PAXG", paxg, [paxg["risk_line"]["display"]["line"]]),
            ("STRK", strk, [figure, validation]),
            ("HOME", home, [home["risk_line"]["display"][key] for key in ("figure", LINE)]),
        )
    }
    refused = [["$NOPE"], ["Item 2 ($NOPE): Invalid or unsupported symbol. (Code: INVALID_SYMBOL)"]]
    assert shown["rows"] == [rows["PAXG"], refused, rows["STRK"], rows["HOME"]]
    assert shown["kept"] == ["PAXG/USDT", "$NOPE", "STRK/USDT", "HOME/USDT"]
    assert shown["labels"] == [HEADS, HEADS[:2], HEADS, HEADS]
    assert shown["spans"] == ["5"]
    assert [row[0] for row in shown["tags"]] == ["TH"] * 4
    assert shown["note"] == f"{ORDER_NOTE} {LOSS_NOTE} {LAST_NOTE}"
    plain = [
        *("compare-row", "compare-coin", "compare-data", "compare-loss", "compare-check"),
        *("compare-saved", "compare-open"),
    ]
    refused_classes = ["compare-row compare-row-error", "compare-coin", ""]
    # The same classes on every row, whatever its figure is: no colour can follow from one.
    assert shown["classes"] == [plain, refused_classes, plain, plain]
    for name in shown["all"]:
        assert not name.startswith(("tone-", "heat-", "gate-alert")), name


def test_every_figure_and_sentence_of_a_row_is_on_the_coins_own_card(payloads: dict) -> None:
    answer = _batch(("STRK", payloads["strk"]), ("PAXG", payloads["paxg"]))
    result = _draw(answer, "return [table().rows, cards().map((one) => visibleTexts(one))];")
    for row, card in zip(*result, strict=True):
        for text in (text for cell in row[1:] for text in cell):
            assert text in card, text


def test_the_backends_sentence_stands_directly_under_every_figure(payloads: dict) -> None:
    """Its own words, whatever they are, under each figure; none where there is no figure."""

    strk, paxg = copy.deepcopy(payloads["strk"]), payloads["paxg"]
    strk["risk_line"]["display"][LINE] = "<b>marker</b> validation"
    result = _draw(
        _batch(("STRK", strk), ("PAXG", paxg), ("HOME", payloads["home"])),
        """
  return target.querySelectorAll(".compare-loss").map((cell) => cell.children.map((one) =>
    one instanceof FakeElement ? [one.tagName, one.className, one.textContent] : one.textContent));
""",
    )
    figures = [one["risk_line"]["display"]["figure"] for one in (strk, payloads["home"])]
    under = ["P", "muted not-validated"]
    assert result == [
        [["STRONG", "loss-figure", figures[0]], [*under, "<b>marker</b> validation"]],
        [paxg["risk_line"]["display"]["line"]],
        [
            ["STRONG", "loss-figure", figures[1]],
            [*under, payloads["home"]["risk_line"]["display"][LINE]],
        ],
    ]


def test_a_frame_without_a_loss_line_says_where_it_is_and_explains_no_figure(
    payloads: dict,
) -> None:
    hour, risk = payloads["hour"], payloads["risk"]
    assert "risk_line" not in hour and "risk_line" not in risk
    shown = _draw(_batch(("XRP", hour), ("BTC", risk)))
    assert [row[2] for row in shown["rows"]] == [["Chỉ có ở khung 4 giờ (4H)."]] * 2
    assert shown["note"] == f"{ORDER_NOTE} {LAST_NOTE}"
    assert shown["rows"][1][3] == _check(risk)
    # On the frame that does carry it, an analysis without one is not sent to another frame.
    bare = harness._without(payloads["strk"], "risk_line")
    shown = _draw(_batch(("STRK", bare), ("PAXG", payloads["paxg"])))
    assert shown["rows"][0][2] == ["–"]
    assert "Mức lỗ" not in shown["note"], "a sentence without a figure is no figure"


def test_a_gate_result_without_no_trade_is_the_gate_views_own_words(payloads: dict) -> None:
    abort = payloads["abort"]
    assert abort["first_screen"]["no_trade"] is None
    gates = abort["decision_view"]["gates"]
    shown = _draw(_batch(("BTC", abort), ("STRK", payloads["strk"])))
    assert shown["rows"][0][3] == [gates["summary"], gates["framing"]]


def test_a_payload_without_a_readable_first_screen_points_to_its_detail(payloads: dict) -> None:
    changed = copy.deepcopy(payloads["strk"])
    changed["first_screen"]["schema"] = "first-screen.v9"
    for payload in (payloads["unreadable"], changed):
        shown = _draw(_batch(("X", payload), ("PAXG", payloads["paxg"])))
        assert shown["rows"][0] == [
            *([payload["normalized_symbol"]], ["Xem Chi tiết."], ["–"], ["–"], ["–"]),
            ["Chi tiết"],
        ]
        assert "Mức lỗ" not in shown["note"], "no figure is shown, so none is explained"


def test_a_run_is_shown_under_its_own_id_only(payloads: dict) -> None:
    """An item whose run is not among the results: the coin as entered, and nothing of another."""

    answer = _batch(("STRK", payloads["strk"]), ("PAXG", payloads["paxg"]))
    answer["items"][0]["run_id"] = "run_of_another"
    shown = _draw(answer)
    assert shown["rows"][0] == [["STRK"], *[["–"]] * 5]
    assert shown["rows"][1][0] == ["PAXG/USDT"] and shown["caption"] == "2 coin bạn vừa xem"
    del answer["items"][0]["run_id"]
    without = copy.deepcopy(payloads["strk"])
    del without["run_id"]
    answer["results"].append(without)
    assert _draw(answer)["rows"][0] == [["STRK"], *[["–"]] * 5]


def test_one_item_or_an_answer_without_items_has_no_table(payloads: dict) -> None:
    strk, paxg = payloads["strk"], payloads["paxg"]
    count = "return [table(), cards().length, target.children.length];"
    assert _draw(_batch(("STRK", strk)), count) == [None, 1, 1]
    assert _draw(_batch(("$NOPE", None)), count) == [None, 0, 1]
    old = {**_batch(("STRK", strk), ("PAXG", paxg)), "items": None}
    assert _draw(old, count) == [None, 2, 2]
    # Two items are enough, and an item that failed is one.
    assert _draw(_batch(("STRK", strk), ("$NOPE", None)))["caption"] == "2 coin bạn vừa xem"


def test_a_new_batch_and_a_failure_take_the_table_away(payloads: dict) -> None:
    result = _draw(
        _batch(("STRK", payloads["strk"]), ("PAXG", payloads["paxg"])),
        """
  const counts = [target.querySelectorAll(".compare").length];
  await run(answer);
  counts.push(target.querySelectorAll(".compare").length);
  serve = () => ({ status: 500, body: {} });
  await fire($("#batchForm"), "submit");
  counts.push(target.querySelectorAll(".compare").length);
  return counts;
""",
    )
    assert result == [1, 1, 0]


def test_each_analysis_asks_for_one_receipt_and_shows_it_in_both_places(payloads: dict) -> None:
    strk, paxg = payloads["strk"], payloads["paxg"]
    result = _draw(
        _batch(("STRK", strk), ("PAXG", paxg)),
        """
  const saved = () => ({
    rows: target.querySelectorAll(".compare-saved").map((one) => one.textContent),
    cards: cards().map((one) => storageValueCell(one).textContent),
    asked: requests.filter((one) => one.path.startsWith(RECEIPT)).map((one) =>
      one.path.slice(RECEIPT.length)),
  });
  const out = { unanswered: saved() };
  const states = { [answer.items[0].run_id]: ["SAVED"],
    [answer.items[1].run_id]: ["PENDING", "FAILED"] };
  receipt = (id) => ({ status: 200, body: { schema_version: "save_receipt.v1", run_id: id,
    state: states[id].length > 1 ? states[id].shift() : states[id][0] } });
  const later = [];
  globalThis.setTimeout = (callback, delay) => { later.push([callback, delay]); return 1; };
  await run(answer);
  out.answered = saved();
  const waiting = later.filter(([callback]) => callback !== updateRefreshButton);
  out.delays = waiting.map(([, delay]) => delay);
  waiting[0][0]();
  await settle();
  out.tried = saved();
  return out;
""",
    )
    ids = [strk["run_id"], paxg["run_id"]]
    assert result["unanswered"] == {"rows": [NOT_KEPT] * 2, "cards": [NOT_KEPT] * 2, "asked": ids}
    first = ["Đã lưu", "Đang lưu, chưa xác nhận"]
    assert result["answered"] == {"rows": first, "cards": first, "asked": ids}
    assert result["delays"] == [1000]
    failed = "CHƯA XÁC NHẬN ĐÃ LƯU. Kết quả này có thể mất khỏi lịch sử sau khi app khởi động lại."
    last = ["Đã lưu", failed]
    # The further try is the pending analysis's own: one more request, both places again.
    assert result["tried"] == {"rows": last, "cards": last, "asked": [*ids, ids[1]]}


def test_a_served_references_saved_text_is_short_in_the_table_only(payloads: dict) -> None:
    """The backend's whole sentence stays on the card and in the detail. Every other state of the
    same analysis, and SAVED of any other analysis, reads the same in the row and on the card."""

    btc = payloads["btc"]
    assert btc["reference_state"]["status"] == "SERVED"
    result = _draw(
        _batch(("BTC", btc), ("STRK", payloads["strk"])),
        """
  const out = {};
  for (const state of ["SAVED", "PENDING", "FAILED", "NOT_RETAINED", "ARCHIVED"]) {
    receipt = (id) => ({ status: 200, body: { schema_version: "save_receipt.v1", run_id: id,
      state } });
    await run(answer);
    const asked = requests.filter((one) => one.path.startsWith(RECEIPT)).length;
    const rows = table().rows.map((row) => row[4].join());
    out[state] = [rows, cards().map((one) => storageValueCell(one).textContent), asked];
  }
  receipt = (id) => ({ status: 200, body: { schema_version: "save_receipt.v1", run_id: id,
    state: "SAVED" } });
  renderStructuredDetail(answer.results[1], answer.results[1].detail_view);
  await settle();
  out.detail = storageValueCell(detailPanel).textContent;
  return out;
""",
    )
    line = btc["reference_state"]["display"]["history_line"]
    short = "Giữ tạm trong phiên app này, có thể mất khi app khởi động lại."
    assert result.pop("detail") == line
    assert result.pop("SAVED") == [[short, "Đã lưu"], [line, "Đã lưu"], 2]
    texts = {
        "PENDING": "Đang lưu, chưa xác nhận",
        "FAILED": (
            "CHƯA XÁC NHẬN ĐÃ LƯU. Kết quả này có thể mất khỏi lịch sử sau khi app khởi động lại."
        ),
        "NOT_RETAINED": NOT_KEPT,
        # A state this screen does not know: the request-time text stays, in both places.
        "ARCHIVED": NOT_KEPT,
    }
    assert result == {state: [[text] * 2, [text] * 2, 2] for state, text in texts.items()}


def test_the_rows_button_opens_the_same_detail_as_the_card(payloads: dict) -> None:
    result = _draw(
        _batch(("STRK", payloads["strk"]), ("PAXG", payloads["paxg"])),
        """
  const open = async (button) => {
    requests.length = 0;
    await fire(button, "click");
    return [requests[0].path, visibleTexts(detailPanel)[0]];
  };
  const buttons = target.querySelectorAll(".compare-open button");
  return {
    kinds: buttons.map((one) => [one.type, one.textContent]),
    row: await open(buttons[1]),
    card: await open(cards()[1].querySelector(".detail-button")),
  };
""",
    )
    assert result["kinds"] == [["button", "Chi tiết"]] * 2
    path = f"/v1/analyze/detail/{payloads['paxg']['run_id']}"
    assert result["row"] == result["card"] == [path, "PAXG/USDT · 4H"]


def test_a_coins_name_in_the_table_is_never_translated(payloads: dict) -> None:
    result = run_page(
        _SHOW
        + """
  VI_TEXTS["DATA"] = "dịch sai";
  VI_TEXTS["–"] = "dịch được";
  await run(answer);
  return [table().rows[0].slice(0, 3), table().rows[1][0]];
""",
        answer=_batch(("DATA", None), ("DATA", payloads["unreadable"])),
        observed=True,
    )
    assert result[0][0] == ["DATA"] and result[1] == ["HOME/USDT"]


def test_the_heads_and_the_note_are_index_htmls_and_not_app_js_own() -> None:
    """The backend words the loss line (test_risk_line_rendering.py keeps its texts out of
    app.js), so the table's heads and note stand in index.html's template."""

    source, html = APP.read_text(encoding="utf-8"), INDEX.read_text(encoding="utf-8")
    assert html.count('<template id="compareTemplate">') == 1
    for text in (HEADS[2], "Not validated by UCPE", ORDER_NOTE, "cứ 20 ngày"):
        assert text not in source, text
        assert html.count(text) == 1, text
    for word in ("sort(", "innerHTML", "* 100", "toFixed", "loss_frac", "loss_pct"):
        start = source.index("const COMPARISON_CELLS")
        assert word not in source[start : source.index("function replaceTimeframeCard(")], word
