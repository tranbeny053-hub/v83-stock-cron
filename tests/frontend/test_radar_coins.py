"""From a Radar message, or the page's address, to the batch's coin list.

Both only fill the list: a person presses the button, and only then is anything sent. The whole of
app.js runs on the real index.html (page_stand_in.py).
"""

from __future__ import annotations

import re

import pytest
from page_stand_in import INDEX, run_page

RADAR = """RADAR 29/12, 07:05 (giờ Việt Nam)
1. STRK/USDT (khối lượng tăng mạnh)
2. home/usdt (…)
3. AVAX-USDT: đang được chú ý
Nguồn: danh sách tự động. Không phải lời khuyên."""
SEVEN = " ".join(f"{name}/USDT" for name in ("A1", "B2", "C3", "D4", "E5", "F6", "G7"))
MARKUP = "<img src=x onerror=alert(1)>"


def test_the_coins_of_a_message_are_read_and_nothing_else() -> None:
    cases = {
        RADAR: ["STRK", "HOME", "AVAX"],
        # Lower and mixed case, repeats, and more than five: all of them, once each, in order.
        "strk/usdt Strk/Usdt STRK-USDT": ["STRK"],
        SEVEN: ["A1", "B2", "C3", "D4", "E5", "F6", "G7"],
        "1000SATS/USDT, 1INCH/USDT": ["1000SATS", "1INCH"],
        # Whatever stands around a pair in a message.
        "1.STRK/USDT 2)HOME/USDT (AVAX/USDT) #SOL/USDT $XRP/USDT **ADA/USDT**": [
            "STRK", "HOME", "AVAX", "SOL", "XRP", "ADA",
        ],
        "-STRK/USDT\n--HOME/USDT\n• AVAX/USDT": ["STRK", "HOME", "AVAX"],
        "BTC/USDT,ETH/USDT;SOL/USDT/XRP/USDT": ["BTC", "ETH", "SOL", "XRP"],
        "BTC/USDT:USDT và ETH-USDT-SWAP": ["BTC", "ETH"],
        "Đồng STRK/USDT đang tăng, còn HOME/USDT thì giảm.": ["STRK", "HOME"],
        # Never a piece of a longer word.
        "đồngSTRK/USDT": [],
        "ĐSTRK/USDT": [],
        "e\u0301STRK/USDT": [],
        "XX_STRK/USDT": [],
        "FOO-STRK/USDT": [],
        "STRK/USDTX STRK/USDT2 STRK/USDT_ STRK/USDTđ": [],
        "ABCDEFGHIJKLM/USDT": [],
        "ABCDEFGHIJKL/USDT": ["ABCDEFGHIJKL"],
        "XSTRK/USDT": ["XSTRK"],
        # A bare word is not a coin, and no other quote is one.
        "STRK HOME USDT BTC/USD BTC/USDC STRK / USDT STRKUSDT /USDT": [],
        # Letters that only become A-Z when upper-cased are not A-Z.
        "\u00df\u00df/USDT \u017f/USDT \u212a/USDT": [],
        MARKUP + '"STRK/USDT"': ["STRK"],
        "": [],
        "   \n": [],
    }
    found = run_page(
        "return [...texts.map(coinsFromRadarText), coinsFromRadarText(null)];", texts=[*cases]
    )
    assert dict(zip(cases, found, strict=False)) == cases
    assert found[-1] == []


def test_the_coins_of_an_address_are_whole_names_and_at_most_five() -> None:
    cases = {
        "?coins=STRK,HOME": ["STRK", "HOME"],
        "?coins=strk+home%20avax,,+sol": ["STRK", "HOME", "AVAX", "SOL"],
        "?coins=STRK/USDT,home%2Fusdt": ["STRK", "HOME"],
        "?coins=BTC,btc,BTC/USDT": ["BTC"],
        # The pair's name is the coin's, before repeats go and before the five are counted.
        "?coins=BTC,BTCUSDT,btc-usdt,BTC/USDT,ethusdt,A,B,C,D": ["BTC", "ETH", "A", "B", "C"],
        "?coins=ABCDEFGHIJKLUSDT,1000SATSUSDT": ["ABCDEFGHIJKL", "1000SATS"],
        # USDT alone stays what it is; what is left of a pair must be a coin's name.
        "?coins=USDT": ["USDT"],
        "?coins=usdtusdt": ["USDT"],
        "?coins=BTC//USDT,-USDT,BTC_USDT,USDT/BTC,BTCUSDTX": ["BTCUSDTX"],
        "?coins=A,B,C,D,E,F,G": ["A", "B", "C", "D", "E"],
        "?x=1&coins=STRK&y=2": ["STRK"],
        "?coins=STRK&coins=HOME": ["STRK"],
        # Anything that is not a whole coin name is left out, whatever stands beside it.
        "?coins=%3Cimg%20src=x%20onerror=alert(1)%3E,BTC": ["BTC"],
        "?coins=%22BTC%22,'ETH',SOL": ["SOL"],
        "?coins=BTC/USDC,$SOL,ABCDEFGHIJKLM,Đ,%C3%9F,%E0%A4%A": [],
        "?coins=/USDT": [],
        "?coins=": [],
        "?coin=STRK": [],
        "": [],
    }
    found = run_page(
        "return [...searches.map(coinsFromAddress), coinsFromAddress(undefined)];",
        searches=[*cases],
    )
    assert dict(zip(cases, found, strict=False)) == cases
    assert found[-1] == []


def test_the_part_after_the_hash_is_read_the_same_way_and_wins() -> None:
    five = ["A", "B", "C", "D", "E"]
    cases = {
        ("", "#coins=STRK,HOME"): ["STRK", "HOME"],
        ("", "coins=strk+home%20avax"): ["STRK", "HOME", "AVAX"],
        ("", "#coins=STRK%2FUSDT%2Chome/usdt"): ["STRK", "HOME"],
        ("", "#coins=A,B,C,D,E,F,G"): five,
        ("", "#x=1&coins=STRK"): ["STRK"],
        ("?coins=BTC,ETH", "#coins=STRK"): ["STRK"],
        # Nothing readable after #: what the address says before it stands.
        ("?coins=BTC", "#coins="): ["BTC"],
        ("?coins=BTC", "#gate"): ["BTC"],
        # A broken encoding is ignored, without an error; so is all that is no coin name.
        ("", "#coins=%E0%A4%A"): [],
        ("", "#coins=%,%zz,STRK"): ["STRK"],
        ("", "#coins=%3Cimg%20src=x%20onerror=alert(1)%3E,$SOL,Đ,ABCDEFGHIJKLM"): [],
        ("", "#coins=BTC,BTCUSDT"): ["BTC"],
        ("", "#coin=STRK"): [],
        ("", "#"): [],
    }
    found = run_page(
        "return pairs.map(([search, hash]) => coinsFromAddress(search, hash));", pairs=[*cases]
    )
    assert dict(zip(cases, found, strict=True)) == cases


_STATE = """
  const state = () => ({
    chips: chips(),
    field: $("#batchSymbols").value,
    button: shownText("#batchSubmit"),
    disabled: Boolean($("#batchSubmit").disabled),
    status: shownText("#radarStatus"),
    note: shownText("#coinNote"),
    addClosed: [Boolean($("#coinInput").disabled), Boolean($("#coinAddButton").disabled)],
    sent: analyses().length,
  });
"""


def test_the_list_starts_empty_and_a_paste_fills_it_and_sends_nothing() -> None:
    result = run_page(
        _STATE
        + """
  const out = { start: state() };
  await type("#radarText", radar);
  out.pasted = state();
  await type("#radarText", "không có coin nào ở đây");
  out.withoutCoins = state();
  await type("#radarText", seven);
  out.seven = state();
  await type("#radarText", "  ");
  out.emptied = state();
  await type("#radarText", "SOL/USDT");
  out.replaced = state();
  out.requests = requests.filter((one) => one.method !== "GET").length;
  return out;
""",
        radar=RADAR,
        seven=SEVEN,
    )
    open_field = {"addClosed": [False, False], "sent": 0}
    assert result["start"] == {
        **{"chips": [], "field": "", "button": "Phân tích", "disabled": True},
        **{"status": "", "note": "", **open_field},
    }
    pasted = {
        **{"chips": ["STRK", "HOME", "AVAX"], "field": "STRK\nHOME\nAVAX"},
        **{"button": "Phân tích 3 coin", "disabled": False, "note": "", **open_field},
    }
    assert result["pasted"] == {**pasted, "status": "App tìm thấy 3 coin (nhiều nhất 5)."}
    # A text without coins leaves the list as it is.
    assert result["withoutCoins"] == {
        **pasted,
        "status": "Không thấy coin nào trong tin này. App tìm chữ dạng STRK/USDT.",
    }
    full = {
        **{"chips": ["A1", "B2", "C3", "D4", "E5"], "field": "A1\nB2\nC3\nD4\nE5"},
        **{"button": "Phân tích 5 coin", "disabled": False, "note": "Đã đủ 5 coin."},
        **{"addClosed": [True, True], "sent": 0},
    }
    assert result["seven"] == {**full, "status": "Tin có 7 coin. App chỉ lấy 5 coin đầu."}
    assert result["emptied"] == {**full, "status": ""}
    assert result["replaced"]["chips"] == ["SOL"] and result["replaced"]["note"] == ""
    assert result["replaced"]["addClosed"] == [False, False]
    assert result["requests"] == 0, "a paste sends nothing at all"


def test_coins_are_added_and_taken_away_by_hand_and_enter_sends_nothing() -> None:
    result = run_page(
        _STATE
        + """
  // Enter in the field and the button beside it are the same submit of the add form.
  const add = async (text) => {
    $("#coinInput").value = text;
    const event = await fire($("#coinForm"), "submit");
    return { ...state(), left: $("#coinInput").value, stopped: event.defaultPrevented };
  };
  const buttons = () => $("#coinChips").querySelectorAll(".coin-remove");
  const out = {};
  out.one = await add("strk");
  out.again = await add(" STRK/USDT ");
  out.wrong = await add("đồng $$");
  out.empty = await add("  ");
  out.pair = await add("STRKUSDT strk-usdt");
  out.two = await add("home, avax");
  out.labels = buttons().map((one) => [one.type, one.getAttribute("aria-label"),
    one.textContent]);
  await fire(buttons()[1], "click");
  out.removed = state();
  out.focused = focused?.getAttribute("aria-label");
  out.over = await add("A B C D E");
  for (let left = 5; left; left -= 1) await fire(buttons()[left - 1], "click");
  out.none = state();
  out.focusedList = focused === $("#coinChips");
  return out;
"""
    )
    assert result["one"]["chips"] == ["STRK"] and result["one"]["left"] == ""
    assert result["one"]["button"] == "Phân tích 1 coin"
    assert result["again"]["chips"] == ["STRK"]
    # A name that cannot be a coin is said, stays in the field to be mended, and changes nothing.
    assert result["wrong"]["chips"] == ["STRK"] and result["wrong"]["left"] == "đồng $$"
    assert result["wrong"]["note"] == "Tên coin chỉ gồm chữ không dấu và số, ví dụ STRK."
    assert result["empty"]["chips"] == result["pair"]["chips"] == ["STRK"]
    assert result["two"]["chips"] == ["STRK", "HOME", "AVAX"] and result["two"]["note"] == ""
    assert result["labels"] == [["button", f"Bỏ {name}", "×"] for name in ("STRK", "HOME", "AVAX")]
    assert result["removed"]["chips"] == ["STRK", "AVAX"]
    assert result["removed"]["field"] == "STRK\nAVAX"
    assert result["focused"] == "Bỏ AVAX", "a keyboard goes on from the next coin"
    assert result["over"]["chips"] == ["STRK", "AVAX", "A", "B", "C"]
    assert result["over"]["note"] == "Đã đủ 5 coin." and result["over"]["addClosed"] == [True, True]
    assert result["none"]["chips"] == [] and result["none"]["disabled"] is True
    assert result["none"]["button"] == "Phân tích" and result["none"]["note"] == ""
    assert result["focusedList"] is True
    for name in ("one", "again", "wrong", "empty", "two", "over"):
        assert result[name]["stopped"] is True, "the add form itself is never sent"
        assert result[name]["sent"] == 0, name


def test_the_add_field_and_the_paste_box_stand_outside_the_batch_form() -> None:
    """Enter submits the form a field belongs to: the add field belongs to a form of its own, so
    it cannot send the batch on any keyboard. The paste box has no name, so no form sends it."""

    found = run_page(
        """
  return ["#coinInput", "#coinAddButton", "#radarText", "#batchSymbols", "#batchSubmit"].map(
    (one) => [$(one).closest("form")?.attributes.id ?? null, $(one).attributes.name ?? null]);
"""
    )
    assert found == [
        ["coinForm", None],
        ["coinForm", None],
        [None, None],
        ["batchForm", "symbols"],
        ["batchForm", None],
    ]
    html = INDEX.read_text(encoding="utf-8")
    assert re.search(r'<label for="radarText">Dán tin RADAR vào đây</label>', html)
    assert "App chỉ điền giúp bạn. Bấm nút thì app mới phân tích." in html
    assert "BTC&#10;ETH" not in html, "no coin is chosen for the user"


def test_the_button_sends_the_list_as_it_stands_with_the_four_hour_frame() -> None:
    result = run_page(
        """
  serve = () => ({ status: 200, body: { results: [], errors: [], items: [] } });
  await type("#radarText", radar);
  const before = analyses().length;
  await fire($("#batchForm"), "submit");
  return { before, sent: analyses() };
""",
        radar=RADAR,
    )
    assert result["before"] == 0
    assert result["sent"] == [
        {
            "path": "/v1/analyze_batch",
            "method": "POST",
            "body": {
                "requests": [
                    {"symbol": name, "analysis_mode": "METRICS_ONLY", "timeframe": "4H"}
                    for name in ("STRK", "HOME", "AVAX")
                ]
            },
        }
    ]


_SIGN_IN = """
  const signedIn = (path) => path === "/v1/system_status"
    ? { status: 200, body: { system: { persistence_status: "OK" } } }
    : { status: 200, body: {} };
  const see = () => ({ chips: chips(), tab: $("nav").querySelectorAll("[aria-current]")
    .map((one) => one.dataset.tab), workspace: !hidden("#workspace"), panel: !hidden("#batchPanel"),
    sent: analyses().length });
"""


def test_the_address_fills_the_list_over_the_sign_in_and_sends_nothing() -> None:
    result = run_page(
        _SIGN_IN
        + """
  const out = { locked: see() };
  // A refused code first, then the right one.
  await fire($("#loginForm"), "submit");
  out.refused = see();
  serve = signedIn;
  await fire($("#loginForm"), "submit");
  out.signedIn = see();
  // The session ends while the page is open: the coins wait for the next sign-in.
  serve = () => ({ status: 401, body: { detail: {} } });
  await fire($("nav").querySelectorAll(".tab")[3], "click");
  out.expired = { ...see(), message: loginStatus.textContent };
  serve = signedIn;
  await fire($("#loginForm"), "submit");
  out.again = see();
  return out;
""",
        address="?coins=strk,HOME/USDT",
    )
    coins = {"chips": ["STRK", "HOME"], "tab": ["batch"], "panel": True, "sent": 0}
    assert result["locked"] == result["refused"] == {**coins, "workspace": False}
    assert result["signedIn"] == {**coins, "workspace": True}
    message = result["expired"].pop("message")
    assert message == "Your session expired. Please sign in again."
    assert result["expired"] == {**coins, "workspace": False}
    assert result["again"] == {**coins, "workspace": True}


def test_the_coins_after_the_hash_wait_for_the_sign_in_too() -> None:
    result = run_page(
        _SIGN_IN
        + """
  const out = { locked: see() };
  serve = signedIn;
  await fire($("#loginForm"), "submit");
  out.signedIn = see();
  serve = () => ({ status: 401, body: { detail: {} } });
  await fire($("nav").querySelectorAll(".tab")[3], "click");
  out.expired = see();
  return out;
""",
        address="?coins=BTC",
        fragment="#coins=strk,HOME%2FUSDT",
    )
    coins = {"chips": ["STRK", "HOME"], "tab": ["batch"], "panel": True, "sent": 0}
    assert result["locked"] == result["expired"] == {**coins, "workspace": False}
    assert result["signedIn"] == {**coins, "workspace": True}


def test_a_second_link_in_the_same_tab_fills_the_list_again_and_starts_nothing() -> None:
    result = run_page(
        _SIGN_IN
        + """
  const out = [];
  await openLink("#coins=SOL");
  out.push(see());
  serve = signedIn;
  await fire($("#loginForm"), "submit");
  for (const hash of ["#coins=avax,xrp", "#coins=%E0%A4%A", "#", "#coins=<b>"]) {
    await openLink(hash);
    out.push(see());
  }
  // From another part of the app: the coins stand on this tab, so it is opened.
  await fire($("nav").querySelectorAll(".tab")[1], "click");
  await openLink("#coins=");
  out.push(see());
  await openLink("#coins=ADA");
  out.push(see());
  out.push(requests.filter((one) => one.method !== "GET").map((one) => one.path));
  return out;
""",
        fragment="#coins=STRK",
    )
    batch = {"tab": ["batch"], "workspace": True, "panel": True, "sent": 0}
    assert result[0] == {**batch, "chips": ["SOL"], "workspace": False}
    assert result[1:5] == [{**batch, "chips": ["AVAX", "XRP"]}] * 4, "a link without a coin: none"
    assert result[5] == {**batch, "chips": ["AVAX", "XRP"], "tab": ["single"], "panel": False}
    assert result[6] == {**batch, "chips": ["ADA"]}
    assert result[7] == ["/v1/auth/login"], "no analysis was asked for"


def test_back_to_the_address_before_the_link_brings_its_coins_again() -> None:
    result = run_page(
        """
  const out = [chips()];
  for (const hash of ["#coins=ETH", "", "#coins=ETH", "#gate"]) {
    await openLink(hash);
    out.push(chips());
  }
  return [out, analyses().length];
""",
        address="?coins=BTC",
    )
    assert result == [[["BTC"], ["ETH"], ["BTC"], ["ETH"], ["BTC"]], 0]


def test_a_session_that_is_still_open_shows_the_addresss_coins_at_once() -> None:
    before = "serve = () => ({ status: 200, body: {} });"
    result = run_page(_SIGN_IN + "return see();", address="?coins=AVAX", before=before)
    assert result == {
        **{"chips": ["AVAX"], "tab": ["batch"], "workspace": True, "panel": True, "sent": 0}
    }


@pytest.mark.parametrize("part", ["address", "fragment"])
@pytest.mark.parametrize("names", [MARKUP, "%22%3E%3Cscript%3E,BTC"])
def test_the_address_never_reaches_the_page_as_markup(names: str, part: str) -> None:
    before = """
const markup = [];
Object.defineProperty(FakeElement.prototype, "innerHTML", { set(value) { markup.push(value); } });
"""
    result = run_page(
        "return { markup, chips: chips(), field: $('#batchSymbols').value };",
        before=before,
        **{part: ("?" if part == "address" else "#") + "coins=" + names},
    )
    assert all("alert" not in one and "<script" not in one for one in result["markup"])
    assert result["chips"] == (["BTC"] if "BTC" in names else [])
    assert result["field"] == "".join(result["chips"])
