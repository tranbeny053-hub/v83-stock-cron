"""From a Radar message, or the page's address, to the list of chosen coins.

Both only fill the list: a person presses the button, and only then is anything sent. The whole of
app.js runs on the real index.html (page_stand_in.py).
"""

from __future__ import annotations

import re
import unicodedata

import pytest
from page_stand_in import INDEX, run_page

RADAR = """RADAR 29/12, 07:05 (giờ Việt Nam)
1. STRK/USDT (khối lượng tăng mạnh)
2. home/usdt (…)
3. AVAX-USDT: đang được chú ý
Nguồn: danh sách tự động. Không phải lời khuyên."""
# A message with its stocks and gold listed apart, as Radar writes it (shortened).
APART = """📡 RADAR: coin đáng chú ý, chỉ để theo dõi (chưa có UCPE)
1. HOME/USDT (từng có trong danh sách, nay có thay đổi)
📊 Cổ phiếu và vàng trên Binance (bảng riêng)
1. SNDKB/USDT: giá 24h +0.4%
2. MSTRB/USDT: giá 24h -2.1%
3. CRCLB/USDT: giá 24h -2.8%
Vàng, PAXG/USDT: giá 24h -0.4%"""
STOCKS = ["SNDKB", "MSTRB", "CRCLB", "PAXG"]


def _notes(*more: str) -> str:
    return "\n".join(
        [
            "Lưu ý",
            "- Chỉ để theo dõi. KHÔNG phải tín hiệu mua hay bán.",
            *more,
            "- Chưa có phân tích UCPE, chưa có điểm vào, cắt lỗ hay mục tiêu.",
            "- Cách xếp hạng còn đơn giản (trọng số chia đều), chưa được kiểm chứng.",
            "- Giờ ghi nhận là giờ sự kiện của sàn, không phải giờ khớp lệnh.",
            "- Tin RADAR tiếp theo sớm nhất vào 8 giờ sáng mai, và chỉ khi danh sách thay đổi.",
        ]
    )


# Radar's messages, whole. The first is the one of 29 December.
_HEAD = """📡 RADAR: coin đáng chú ý, chỉ để theo dõi (chưa có UCPE)

Dữ liệu sàn Binance, 08:01 giờ VN ngày 29/12

1. HOME/USDT (từng có trong danh sách, nay có thay đổi)
   Đứng 3/29 coin lọt bộ lọc
   Giá 24h: +50.7%
"""
_WHY = (
    "   Nổi bật: biến động giá 24h cao hơn 96% số coin; biên độ dao động 24h cao hơn 96%; "
    "độ lệch khỏi giá trung bình 24h cao hơn 96%\n\n"
)
_ONLY_WITH = (
    "Bảng này chỉ đi kèm tin coin, không có tin riêng khi cổ phiếu hay vàng thay đổi.\n"
)
_TABLE = (
    "\n".join(APART.split("\n")[2:])
    + "\nXếp trong 6 token cổ phiếu lọt bộ lọc, cùng cách với coin. Không tính quỹ đòn bẩy. "
    "(stock-gold-list-v1)\n" + _ONLY_WITH + "\n"
)
FIRST = _HEAD + _WHY + _TABLE + _notes()
# The form of 19 January: two more lines for a coin, one more note.
SECOND = (
    _HEAD
    + "   Giá 1h (07:00-08:00): -1.2%\n   Chênh giá mua/bán: 0.08%\n"
    + _WHY
    + _TABLE
    + _notes("- Giá vừa tăng hay giảm mạnh không cho biết giá sẽ đi hướng nào tiếp theo.")
)
# And with the app's address under it, naming the same coins once more.
THIRD = SECOND + (
    "\n\n\nMở các mã này trong UCPE:\n"
    "https://beny053-ultimate-crypto-probability-engine.hf.space/#coins=HOME"
)


_MOVE = "biến động giá 24h cao hơn"
_RANGE = "biên độ dao động 24h cao hơn"
_AWAY = "độ lệch khỏi giá trung bình 24h cao hơn"


def _coin(name: str, rank: str, day: str, why: str) -> str:
    return f"{name}   Đứng {rank}/27 coin lọt bộ lọc   Giá 24h: {day}   Nổi bật: {why}"


_CHANGED = "từng có trong danh sách, nay có thay đổi"
# The message of 27 December as it came out of a paste: line breaks lost, the table's heading in the
# middle of a line, and a table that is empty.
FOURTH = "\n".join(
    [
        "📡 RADAR: coin đáng chú ý, chỉ để theo dõi (chưa có UCPE)",
        "Dữ liệu sàn Binance, 08:01 giờ VN ngày 27/12\n",
        _coin(f"1. SUI/USDT ({_CHANGED})", "2", "-4.2%",
              f"{_MOVE} 70% số coin; {_AWAY} 62%; {_RANGE} 55%"),
        _coin("2. TAO/USDT (mới vào danh sách)", "3", "+5.3%",
              f"{_MOVE} 77% số coin; {_RANGE} 70%; {_AWAY} 70%"),
        _coin(f"3. AT/USDT ({_CHANGED})", "6", "-14.0%",
              f"{_MOVE} 88% số coin; {_RANGE} 81%; {_AWAY} 77%")
        + "📊 Cổ phiếu và vàng trên Binance (bảng riêng)\n",
        "Cổ phiếu: lần này không có token nào lọt bộ lọc.",
        "Vàng: lần này không có token nào lọt bộ lọc.",
        "Không tính quỹ đòn bẩy. (stock-gold-list-v1)",
        _ONLY_WITH + _notes().replace("Lưu ý\n", "Lưu ý\n\n").replace("\n- ", "\n* "),
    ]
)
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


def test_the_stocks_and_gold_of_a_message_are_told_from_its_coins() -> None:
    nfd = unicodedata.normalize("NFD", APART)
    assert nfd != APART
    heading = "📊 Cổ phiếu và vàng trên Binance"
    cases = {
        "the message": (APART, ["HOME"], STOCKS),
        "its letters written in parts": (nfd, ["HOME"], STOCKS),
        "in capitals": (APART.upper(), ["HOME"], STOCKS),
        "lines of Windows, blank ones between": (
            APART.replace("\n", "\r\n\r\n"),
            ["HOME"],
            STOCKS,
        ),
        # The section ends at the next heading: a line with a pictograph of its own.
        "a heading after it": (f"{APART}\n🔥 Coin tăng mạnh\n1. STRK/USDT",
                               ["HOME", "STRK"], STOCKS),
        "a heading that names a pair": (f"{heading}\n1. A1/USDT\n🔥 STRK/USDT\n2. B2/USDT",
                                        ["STRK", "B2"], ["A1"]),
        # 🔸 and ⚠ are signs of that kind too: a stock whose line begins with one is a coin.
        "a line with a sign of its own": (f"{heading}\n1. A1/USDT\n🔸 B2/USDT\n⚠ C3/USDT",
                                          ["B2", "C3"], ["A1"]),
        # A line that names no pair does not end it: what stands there by mistake is offered, and
        # never chosen.
        "a heading without a sign": (f"{heading}\n1. A1/USDT\nCOIN MỚI\n1. STRK/USDT",
                                     [], ["A1", "STRK"]),
        "a note at the end": (f"{APART}\nKhông phải lời khuyên.\nXem thêm SOL/USDT",
                              ["HOME"], [*STOCKS, "SOL"]),
        "the heads of columns": (
            f"BTC/USDT\n{heading}\nMã | Thay đổi\n--- | ---\nSNDKB/USDT | +1%\n"
            "Vàng\nPAXG/USDT | 0%\nLưu ý\nSOL/USDT",
            ["BTC", "SOL"],
            ["SNDKB", "PAXG"],
        ),
        # The app's address and the line over it end it as the notes do.
        "the address after it": (f"{heading}\nA1/USDT\nhttps://app.example/#coins=B2\nC3/USDT",
                                 ["C3"], ["A1"]),
        "the words over the address": (f"{heading}\nA1/USDT\nMở các mã này trong UCPE:\nC3/USDT",
                                       ["C3"], ["A1"]),
        "the section twice": (f"{heading}\nA1/USDT\n🔥 Coin\nB2/USDT\n{heading}\nC3/USDT",
                              ["B2"], ["A1", "C3"]),
        "a name in both is a coin": (f"1. PAXG/USDT\n{heading}\nPAXG/USDT\nA1/USDT\nA1/USDT",
                                     ["PAXG"], ["A1"]),
        "a coin after the section, too": (f"{heading}\nPAXG/USDT\n🔥 Coin\nPAXG/USDT",
                                          ["PAXG"], []),
        # Line breaks lost on the way: what stands before the heading's words is a coin.
        "all in one line": (" ".join(APART.split("\n")), ["HOME"], STOCKS),
        "only stocks and gold": (f"{heading}\n1. SNDKB/USDT\nVàng, PAXG/USDT", [],
                                 ["SNDKB", "PAXG"]),
        "no such section": (RADAR, ["STRK", "HOME", "AVAX"], []),
        "a word of it alone": ("Cổ phiếu tăng\n1. STRK/USDT\nVàng, PAXG/USDT",
                               ["STRK", "PAXG"], []),
        "empty": ("", [], []),
    }
    found = run_page(
        "return texts.map(radarNames);", texts=[text for text, _, _ in cases.values()]
    )
    for (name, (_, coins, others)), got in zip(cases.items(), found, strict=True):
        assert got == {"coins": coins, "others": others}, name


def test_the_four_messages_of_radar_with_and_without_their_line_breaks() -> None:
    expected = [
        *[{"coins": ["HOME"], "others": STOCKS}] * 3,
        {"coins": ["SUI", "TAO", "AT"], "others": []},
    ]
    messages = [FIRST, SECOND, THIRD, FOURTH]
    spaced = [message.replace("\n", " ") for message in messages]
    joined = [message.replace("\n", "") for message in messages]
    lines = [message.replace("\n", "\r\n") for message in messages]
    parts = [unicodedata.normalize("NFD", message) for message in messages]
    all_of_them = [*messages, *spaced, *joined, *lines, *parts]
    assert run_page("return texts.map(radarNames);", texts=all_of_them) == expected * 5


def test_the_table_of_stocks_and_gold_in_its_other_forms() -> None:
    top = "📡 RADAR: coin đáng chú ý\n⚠️ Dữ liệu trễ 20 phút.\n1. HOME/USDT (đồng hạng)\n"
    heading = "📊 Cổ phiếu và vàng trên Binance (bảng riêng)\n"
    none = "lần này không có token nào lọt bộ lọc."
    tied = "Cổ phiếu: hơn 3 mã cùng đứng đầu, nên không nêu mã nào.\n"
    gold = "Vàng, PAXG/USDT: giá 24h -0.4%\n"
    end = "Lưu ý\n- Chỉ để theo dõi."
    cases = {
        # The part that is empty is said, and the gold follows: it is no coin.
        "no stock": (f"{top}{heading}Cổ phiếu: {none}\n{gold}{end}", ["HOME"], ["PAXG"]),
        "stocks tied": (f"{top}{heading}{tied}{gold}{end}", ["HOME"], ["PAXG"]),
        "stocks of one rank, no gold": (
            f"{top}{heading}1. A1/USDT: giá 24h +0.4% (đồng hạng)\n"
            f"2. B2/USDT: giá 24h +0.4% (đồng hạng)\nVàng: {none}\n{end}",
            ["HOME"],
            ["A1", "B2"],
        ),
        "nothing in it": (
            f"{top}{heading}Cổ phiếu: {none}\nVàng: {none}\n{end}", ["HOME"], []
        ),
        "no table made": (
            f"{top}{heading}Lần này không lập được bảng. (stock-gold-list-v1)\n{end}",
            ["HOME"],
            [],
        ),
        # The notes end it, and what they name is a coin; the same coin again is counted once.
        "a coin in the notes": (
            f"{top}{heading}1. A1/USDT\nLưu ý SOL/USDT, HOME/USDT\nXRP/USDT\n"
            "https://app.example/#coins=HOME,SOL",
            ["HOME", "SOL", "XRP"],
            ["A1"],
        ),
        # The table's own words mean that only inside it.
        "the words without a table": (f"Cổ phiếu: {none}\n{gold}", ["PAXG"], []),
        "the words after it": (f"{heading}A1/USDT\n{end}\nVàng: {none}\n{gold}", ["PAXG"],
                               ["A1"]),
    }
    texts = [text for text, _, _ in cases.values()]
    found = run_page(
        "return [texts.map(radarNames), texts.map((one) =>"
        " radarNames(one.replaceAll('\\n', ' ')))];",
        texts=texts,
    )
    for (name, (_, coins, others)), got, spaced in zip(cases.items(), *found, strict=True):
        assert got == {"coins": coins, "others": others}, name
        assert spaced == got, f"{name}, in one line"


def test_an_empty_table_is_normal_and_nothing_is_said_of_it() -> None:
    result = run_page(
        _OFFERS
        + """
  await paste(message);
  const out = [see()];
  await paste(message.replaceAll("\\n", " "));
  return [...out, see()];
""",
        message=FOURTH,
    )
    assert result == [
        {
            "chips": ["SUI", "TAO", "AT"],
            "shown": False,
            "offered": [],
            "shut": False,
            "status": "App tìm thấy 3 coin (nhiều nhất 5).",
            "sent": 0,
        }
    ] * 2


def test_a_message_without_that_section_gives_what_it_always_gave() -> None:
    texts = [RADAR, SEVEN, MARKUP + '"STRK/USDT"', "-STRK/USDT\n--HOME/USDT\n• AVAX/USDT", "x"]
    found = run_page(
        "return texts.map((one) => [radarNames(one).coins, coinsFromRadarText(one)]);", texts=texts
    )
    assert all(now == before for now, before in found)


_OFFERS = """
  const offers = () => $("#others").hidden ? [] : $("#othersTokens").querySelectorAll("button");
  const see = () => ({
    chips: chips(),
    shown: !$("#others").hidden,
    offered: offers().map((one) => one.textContent),
    shut: offers().some((one) => one.disabled),
    status: shownText("#radarSaid"),
    sent: analyses().length,
  });
"""


def test_stocks_and_gold_are_offered_under_the_list_and_never_chosen_by_themselves() -> None:
    result = run_page(
        _OFFERS
        + """
  const out = {};
  await paste(message);
  out.pasted = see();
  out.labels = offers().map((one) => [one.type, one.className, one.getAttribute("aria-label"),
    one.closest("[data-keep-text]") !== null]);
  await fire(offers()[1], "click");
  out.pressed = see();
  out.focused = focused?.textContent;
  // Taken out of the list again, it is offered again.
  await fire($("#tokens").querySelectorAll("button")[1], "click");
  out.removed = see();
  await type("#radarText", "không có mã nào");
  out.gone = see();
  await paste(onlyOthers);
  out.onlyOthers = see();
  await type("#radarText", "");
  out.empty = see();
  return out;
""",
        message=APART,
        onlyOthers=APART.split("\n", 2)[2],
    )
    pasted = {
        "chips": ["HOME"],
        "shown": True,
        "offered": [f"+ {name}" for name in STOCKS],
        "shut": False,
        "status": "App tìm thấy 1 coin (nhiều nhất 5).",
        "sent": 0,
    }
    assert result["pasted"] == pasted
    assert result["labels"] == [["button", "", f"Thêm {name}", True] for name in STOCKS]
    others = ["+ SNDKB", "+ CRCLB", "+ PAXG"]
    assert result["pressed"] == {**pasted, "chips": ["HOME", "MSTRB"], "offered": others}
    assert result["focused"] == "+ CRCLB", "a keyboard goes on from the next one"
    assert result["removed"] == pasted
    nothing = {"shown": False, "offered": []}
    assert result["gone"] == {
        **pasted,
        **nothing,
        "status": "Không thấy coin nào trong tin này. App tìm chữ dạng STRK/USDT.",
    }
    # A message of stocks and gold alone puts nothing into the list, and says so.
    assert result["onlyOthers"] == {
        **pasted,
        "status": "Tin này không có coin, chỉ có cổ phiếu hoặc vàng.",
    }
    assert result["empty"] == {**pasted, **nothing, "status": ""}


def test_no_stock_takes_a_sixth_place() -> None:
    result = run_page(
        _OFFERS
        + """
  await paste(message);
  const out = [see()];
  await fire($("#tokens").querySelectorAll("button")[0], "click");
  await fire(offers()[0], "click");
  out.push(see(), focused === $("#tokens"));
  await fire(offers()[0], "click");
  out.push(see());
  return out;
""",
        message=f"{SEVEN}\n📊 Cổ phiếu và vàng\nX1/USDT\nX2/USDT",
    )
    first, second, on_the_list, third = result
    assert first["chips"] == ["A1", "B2", "C3", "D4", "E5"] and first["shut"] is True
    assert first["status"] == (
        "Tin có 7 coin. App chỉ lấy 5 coin đầu."
    )
    assert second["chips"] == ["B2", "C3", "D4", "E5", "X1"]
    assert (second["offered"], second["shut"], on_the_list) == (["+ X2"], True, True)
    assert third == second, "a press without room adds nothing"


def test_the_followed_coins_are_offered_too_and_a_press_only_adds_one() -> None:
    result = run_page(
        """
  const list = ["AVAX/USDT", "BLOCK/USDT", "STRK/USDT"];
  serve = (path) => ({ status: 200, body: path === "/v1/watchlist"
    ? { symbols: list, persistence_status: "OK" } : {} });
  await type("#radarText", "STRK/USDT");
  await fire($("#loginForm"), "submit");
  const offers = () => $("#usualTokens").querySelectorAll("button");
  const see = () => [!$("#usual").hidden, offers().map((one) => one.textContent), chips()];
  const out = [see()];
  await fire(offers()[0], "click");
  out.push(see());
  await fire(offers()[0], "click");
  out.push(see(), analyses().length);
  // The next person who signs in does not see this list before their own.
  serve = () => ({ status: 200, body: {} });
  await fire($("#logoutButton"), "click");
  await fire($("#tokens").querySelectorAll("button")[0], "click");
  return [...out, see()[0]];
"""
    )
    assert result == [
        [True, ["+ AVAX", "+ BLOCK"], ["STRK"]],
        [True, ["+ BLOCK"], ["STRK", "AVAX"]],
        [False, [], ["STRK", "AVAX", "BLOCK"]],
        *(0, False),
    ]


def test_the_coins_of_an_address_are_whole_names() -> None:
    cases = {
        "?coins=STRK,HOME": ["STRK", "HOME"],
        "?coins=strk+home%20avax,,+sol": ["STRK", "HOME", "AVAX", "SOL"],
        "?coins=STRK/USDT,home%2Fusdt": ["STRK", "HOME"],
        "?coins=BTC,btc,BTC/USDT": ["BTC"],
        # The pair's name is the coin's, before repeats go and before the five are counted.
        "?coins=BTC,BTCUSDT,btc-usdt,BTC/USDT,ethusdt,A,B,C": ["BTC", "ETH", "A", "B", "C"],
        "?coins=ABCDEFGHIJKLUSDT,1000SATSUSDT": ["ABCDEFGHIJKL", "1000SATS"],
        # USDT alone stays what it is; what is left of a pair must be a coin's name.
        "?coins=USDT": ["USDT"],
        "?coins=usdtusdt": ["USDT"],
        "?coins=BTC//USDT,-USDT,BTC_USDT,USDT/BTC,BTCUSDTX": ["BTCUSDTX"],
        # What is over five is said beside the list, not lost here.
        "?coins=A,B,C,D,E,F,G": ["A", "B", "C", "D", "E", "F", "G"],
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
    cases = {
        ("", "#coins=STRK,HOME"): ["STRK", "HOME"],
        ("", "coins=strk+home%20avax"): ["STRK", "HOME", "AVAX"],
        ("", "#coins=STRK%2FUSDT%2Chome/usdt"): ["STRK", "HOME"],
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
    count: shownText("#coinCount"),
    button: shownText("#start"),
    disabled: Boolean($("#start").disabled),
    status: shownText("#radarSaid"),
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
        **{"chips": [], "count": "Đã chọn 0/5", "button": "Phân tích", "disabled": True},
        **{"status": "", "note": "", **open_field},
    }
    pasted = {
        **{"chips": ["STRK", "HOME", "AVAX"], "count": "Đã chọn 3/5"},
        **{"button": "Phân tích 3 coin", "disabled": False, "note": "", **open_field},
    }
    assert result["pasted"] == {**pasted, "status": "App tìm thấy 3 coin (nhiều nhất 5)."}
    # A text without coins leaves the list as it is.
    assert result["withoutCoins"] == {
        **pasted,
        "status": "Không thấy coin nào trong tin này. App tìm chữ dạng STRK/USDT.",
    }
    full = {
        **{"chips": ["A1", "B2", "C3", "D4", "E5"], "count": "Đã chọn 5/5"},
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
  const buttons = () => $("#tokens").querySelectorAll("button");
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
  out.focusedList = focused === $("#tokens");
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
    assert result["labels"] == [["button", f"Bỏ {name}", "✕"] for name in ("STRK", "HOME", "AVAX")]
    assert result["removed"]["chips"] == ["STRK", "AVAX"]
    assert result["removed"]["count"] == "Đã chọn 2/5"
    assert result["focused"] == "Bỏ AVAX", "a keyboard goes on from the next coin"
    assert result["over"]["chips"] == ["STRK", "AVAX", "A", "B", "C"]
    assert result["over"]["note"] == "Đã đủ 5 coin. Chưa lấy: D, E."
    assert result["over"]["addClosed"] == [True, True]
    assert result["none"]["chips"] == [] and result["none"]["disabled"] is True
    assert result["none"]["button"] == "Phân tích" and result["none"]["note"] == ""
    assert result["focusedList"] is True
    for name in ("one", "again", "wrong", "empty", "two", "over"):
        assert result[name]["stopped"] is True, "the add form itself is never sent"
        assert result[name]["sent"] == 0, name


def test_no_key_in_a_field_can_start_an_analysis() -> None:
    """Enter submits the form a field belongs to: the add field belongs to a form of its own, the
    paste box to none, and the button that starts an analysis is no form's."""

    found = run_page(
        """
  return ["#coinInput", "#coinAddButton", "#radarText", "#news", "#start"].map(
    (one) => [$(one).closest("form")?.attributes.id ?? null, $(one).attributes.type ?? null]);
"""
    )
    assert found == [
        ["coinForm", None],
        ["coinForm", "submit"],
        *([None, None], [None, None], [None, "button"]),
    ]
    html = INDEX.read_text(encoding="utf-8")
    assert re.search(r'<label class="hint" for="radarText">Dán tin RADAR vào đây</label>', html)
    assert 'placeholder="' not in html, "no coin is chosen for the user, or looks chosen"


def test_the_button_analyses_the_list_as_it_stands_in_all_six_timeframes() -> None:
    result = run_page(
        """
  const out = [];
  await type("#radarText", radar);
  out.push(shownText("#startHint"), analyses().length);
  $("#news").value = "NEWS_ADDON";
  await fire($("#news"), "change");
  out.push(shownText("#startHint"), analyses().length);
  // Every answer is a refusal here: what counts is what was asked for, and in which order.
  serve = () => ({ status: 500, body: {} });
  await fire($("#start"), "click");
  return [...out, analyses()];
""",
        radar=RADAR,
    )
    hint = "Bấm nút thì app mới phân tích: mỗi coin cả sáu khung giờ, {} đọc tin tức."
    assert result[:4] == [hint.format("không"), 0, hint.format("có"), 0]
    assert result[4] == [
        {
            "path": "/v1/analyze",
            "method": "POST",
            "body": {"symbol": name, "analysis_mode": "NEWS_ADDON", "timeframe": timeframe},
        }
        for name in ("STRK", "HOME", "AVAX")
        for timeframe in ("15m", "1H", "4H", "1D", "1W", "1M")
    ]


_SIGN_IN = """
  const signedIn = (path) => path === "/v1/system_status"
    ? { status: 200, body: { system: { persistence_status: "OK" } } }
    : { status: 200, body: {} };
  const see = () => ({ chips: chips(), tab: $("nav").querySelectorAll("[aria-current]")
    .map((one) => one.dataset.tab), workspace: !hidden("#workspace"),
    panel: !hidden("#tab-board") && !hidden("#slot"), sent: analyses().length });
  const tab = (at) => fire($("nav").querySelectorAll("button")[at], "click");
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
  await tab(2);
  out.expired = { ...see(), message: loginStatus.textContent };
  serve = signedIn;
  await fire($("#loginForm"), "submit");
  out.again = see();
  return out;
""",
        address="?coins=strk,HOME/USDT",
    )
    coins = {"chips": ["STRK", "HOME"], "tab": ["board"], "panel": True, "sent": 0}
    assert result["locked"] == result["refused"] == {**coins, "workspace": False}
    assert result["signedIn"] == {**coins, "workspace": True}
    message = result["expired"].pop("message")
    assert message == "Your session expired. Please sign in again."
    assert result["expired"] == {**coins, "workspace": False}
    assert result["again"] == {**coins, "workspace": True}


def test_an_address_with_more_than_five_coins_says_which_were_left_out() -> None:
    many = [f"C{at}" for at in range(16)]
    result = run_page(
        """
  const see = () => [chips(), shownText("#coinNote"), $("#coinInput").disabled];
  const out = [see()];
  await openLink("#coins=A,B,C,D,E");
  out.push(see());
  await openLink("#coins=A,B");
  out.push(see());
  await openLink(`#coins=${many.join(",")}`);
  return [...out, see()];
""",
        fragment="#coins=A,B,C,D,E,ABC,F",
        many=many,
        observed=True,
    )
    five = ["A", "B", "C", "D", "E"]
    assert result == [
        [five, "Đã đủ 5 coin. Chưa lấy: ABC, F.", True],
        [five, "Đã đủ 5 coin.", True],
        [["A", "B"], "", False],
        [many[:5], f"Đã đủ 5 coin. Chưa lấy: {', '.join(many[5:15])}…", True],
    ]


def test_the_coins_after_the_hash_wait_for_the_sign_in_too() -> None:
    result = run_page(
        _SIGN_IN
        + """
  const out = { locked: see() };
  serve = signedIn;
  await fire($("#loginForm"), "submit");
  out.signedIn = see();
  serve = () => ({ status: 401, body: { detail: {} } });
  await tab(2);
  out.expired = see();
  return out;
""",
        address="?coins=BTC",
        fragment="#coins=strk,HOME%2FUSDT",
    )
    coins = {"chips": ["STRK", "HOME"], "tab": ["board"], "panel": True, "sent": 0}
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
  await tab(1);
  await openLink("#coins=");
  out.push(see());
  await openLink("#coins=ADA");
  out.push(see());
  out.push(requests.filter((one) => one.method !== "GET").map((one) => one.path));
  return out;
""",
        fragment="#coins=STRK",
    )
    board = {"tab": ["board"], "workspace": True, "panel": True, "sent": 0}
    assert result[0] == {**board, "chips": ["SOL"], "workspace": False}
    assert result[1:5] == [{**board, "chips": ["AVAX", "XRP"]}] * 4, "a link without a coin: none"
    assert result[5] == {**board, "chips": ["AVAX", "XRP"], "tab": ["follow"], "panel": False}
    assert result[6] == {**board, "chips": ["ADA"]}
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
        **{"chips": ["AVAX"], "tab": ["board"], "workspace": True, "panel": True, "sent": 0}
    }


@pytest.mark.parametrize("part", ["address", "fragment"])
@pytest.mark.parametrize("names", [MARKUP, "%22%3E%3Cscript%3E,BTC"])
def test_the_address_never_reaches_the_page_as_markup(names: str, part: str) -> None:
    before = """
const markup = [];
Object.defineProperty(FakeElement.prototype, "innerHTML", { set(value) { markup.push(value); } });
"""
    result = run_page(
        "return { markup, chips: chips(), shown: shownText('#tokens') };",
        before=before,
        **{part: ("?" if part == "address" else "#") + "coins=" + names},
    )
    assert all("alert" not in one and "<script" not in one for one in result["markup"])
    assert result["chips"] == (["BTC"] if "BTC" in names else [])
    assert result["shown"] == "".join(f"{name}✕" for name in result["chips"])
