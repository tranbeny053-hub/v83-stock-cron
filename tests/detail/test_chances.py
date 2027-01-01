"""PCT-1 display wording and the adapter from a market snapshot."""

from __future__ import annotations

import json
from copy import deepcopy
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator
from pydantic import ValidationError

from crypto_probability_engine.adapters.long_candles import LongCandles
from crypto_probability_engine.adapters.types import MarketTicker
from crypto_probability_engine.api.schemas import Chances
from crypto_probability_engine.detail import chances
from crypto_probability_engine.detail.risk_line import REFUSED_BASES
from crypto_probability_engine.execution_realism.realism import compute_execution_realism
from crypto_probability_engine.features.liquidity_depth import compute_liquidity_depth
from crypto_probability_engine.normalizers.bar_time import horizon_end
from crypto_probability_engine.quant.shares_constants import (
    SHARES_CONSTANTS_SHA256,
    load_shares_constants,
)
from crypto_probability_engine.quant.shares_estimator import SharesInput, estimate_shares
from tests.fixtures.market_data import make_candles, make_order_book, make_snapshot

CONSTANTS = load_shares_constants()
assert CONSTANTS is not None
ANCHORS = {
    "15m": datetime(2026, 12, 29, 2, tzinfo=UTC),
    "1H": datetime(2026, 12, 29, 2, tzinfo=UTC),
    "4H": datetime(2026, 12, 29, tzinfo=UTC),
    "1D": datetime(2026, 12, 29, tzinfo=UTC),
    "1W": datetime(2026, 12, 28, tzinfo=UTC),
    "1M": datetime(2026, 12, 1, tzinfo=UTC),
}
DAY_MS = 86_400_000
CHANCES_SCHEMA = Draft202012Validator(
    json.loads(
        (Path(__file__).resolve().parents[2] / "schemas/response.schema.json").read_text()
    )["properties"]["chances"]
)


BEFORE_THE_MOVE = (
    "Ba số dưới đây tính từ trước khi giá đổi như vậy; từ giờ giá đi hướng nào thì app không biết."
)


def made_up_input(timeframe="4H", *, count=210, start="13.48", price="13.52044", pegged=False):
    anchor = ANCHORS[timeframe]
    rows = []
    for i in range(count, 0, -1):
        opened = horizon_end(anchor, timeframe, -i)
        close = Decimal(start) * (1 + Decimal((i - 1) % 11) / 1000)
        rows.append((int(opened.timestamp() * 1000), close, close, close, close, 100))
    return SharesInput(
        timeframe=timeframe,
        request_time_ms=int(anchor.timestamp() * 1000) + 60_000,
        request_price=price,
        band="0.0021",
        venue="BINANCE",
        pegged=pegged,
        short_request=False,
        rows=rows,
        finer={},
    )


def build(request=None, *, base="MOI", no_spread=False, no_judgement=False, stale=False):
    return chances.build_chances(
        request=request or made_up_input(),
        constants=CONSTANTS,
        base_asset=base,
        no_spread=no_spread,
        no_judgement=no_judgement,
        stale=stale,
        broken=True,  # names a hole only where the estimator found one
    )


@pytest.mark.parametrize(
    "timeframe,frame,horizon,first,last,old,over",
    [
        (
            "15m",
            "15 phút",
            "1 giờ 30 phút",
            "09:00 ngày 29/12",
            "10:30 ngày 29/12",
            "2026-12-29T02:18:00Z",
            "2026-12-29T03:30:00Z",
        ),
        (
            "1H",
            "1 giờ",
            "6 giờ",
            "09:00 ngày 29/12",
            "15:00 ngày 29/12",
            "2026-12-29T03:03:00Z",
            "2026-12-29T08:00:00Z",
        ),
        (
            "4H",
            "4 giờ",
            "24 giờ",
            "07:00 ngày 29/12",
            "07:00 ngày 30/12",
            "2026-12-29T04:03:00Z",
            "2026-12-30T00:00:00Z",
        ),
        (
            "1D",
            "1 ngày",
            "6 ngày",
            "07:00 ngày 29/12",
            "07:00 ngày 4/1",
            "2026-12-30T00:03:00Z",
            "2027-01-04T00:00:00Z",
        ),
        (
            "1W",
            "1 tuần",
            "6 tuần",
            "07:00 ngày 28/12",
            "07:00 ngày 8/2",
            "2027-01-04T00:03:00Z",
            "2027-02-08T00:00:00Z",
        ),
        (
            "1M",
            "1 tháng",
            "6 tháng",
            "07:00 ngày 1/12",
            "07:00 ngày 1/6",
            "2027-01-01T00:03:00Z",
            "2027-06-01T00:00:00Z",
        ),
    ],
)
def test_periods_and_common_sentences(timeframe, frame, horizon, first, last, old, over):
    request = made_up_input(timeframe)
    result = estimate_shares(request, CONSTANTS)
    block = build(request)
    asked = first.replace(":00 ", ":01 ")
    assert block["schema"] == "chances.v1"
    assert block["timeframe"] == timeframe
    assert block["title"] == f"Khả năng giá sau {horizon}"
    assert block["title_over"] == f"Khả năng giá sau {horizon}: đã qua"
    assert block["span_line"] == (
        f"Ở khung {frame}, app nhìn xa {horizon}: từ {first} đến {last}. "
        f"Lên hay xuống là so với giá lúc bắt đầu, 13,48 đô. Đến lúc phân tích, {asked}, giá đã "
        "tăng 0,3%. Ba số dưới đây tính từ trước khi giá đổi như vậy; từ giờ giá đi hướng nào thì "
        "app không biết."
    )
    assert block["span_line_over"] == (
        f"Đã qua, không dùng nữa. Ba số này nói về khoảng từ {first} (giá 13,48 đô) đến {last}. "
        "Phân tích lại để có số mới."
    )
    assert block["age"] == {
        "from_utc": ANCHORS[timeframe].isoformat().replace("+00:00", "Z"),
        "old_from_utc": old,
        "over_from_utc": over,
    }
    still = f"Tính là gần như đứng yên nếu lúc {last} giá nằm giữa 13,45 và 13,51."
    if timeframe in {"15m", "1H", "4H"}:
        still += f" Trong {horizon} đó giá vẫn có thể đi rất xa rồi quay về."
    else:
        still += " Khoảng đó rất hẹp, nên nhìn càng xa thì số đứng yên càng nhỏ."
    assert block["still_line"] == still
    assert block["half_line"] == (
        "App ước tính khả năng giá gần như đứng yên rồi chia đều phần còn lại cho lên và xuống. "
        "Hai số bằng nhau vì app chưa biết hướng nào dễ xảy ra hơn."
    )
    assert block["closing_line"] == (
        "Phần đứng yên ước tính từ giá cũ, chưa biết có đúng với giá sắp tới không. "
        "Không phải lời khuyên mua bán."
    )
    assert block["tiles"] == [
        {"key": "up", "label": "Khả năng lên", "figure": result.shown_up.replace(".", ",")},
        {
            "key": "still",
            "label": "Khả năng đứng yên",
            "figure": result.shown_still.replace(".", ","),
        },
        {"key": "down", "label": "Khả năng xuống", "figure": result.shown_down.replace(".", ",")},
    ]
    assert block["raw"] == {
        "shares": {"up": result.p_up, "still": result.p_still, "down": result.p_down},
        "flags": list(result.flags),
        "K_used": result.K_used,
        "T": result.T,
        "D": result.D,
        "way": result.way,
        "rung": result.rung,
        "size_from": result.size_from,
        "band": result.band,
        "provider": "binance",
        "constants_sha256": SHARES_CONSTANTS_SHA256,
    }
    if timeframe == "4H":
        up, middle, down = (tile["figure"] for tile in block["tiles"])
        assert block["board"] == {
            "title": "Khả năng sau 24 giờ (cộng lại là 100%)",
            "caution": None,
            "widths": [100 * result.p_up, 100 * result.p_still, 100 * result.p_down],
            "labels": [f"lên {up}", f"đứng yên {middle}", f"xuống {down}"],
            "over_from_utc": over,
        }
        assert block["board"]["widths"][1] != float(middle[:-1].replace(",", "."))
    else:
        assert block["board"] is None
    assert block["notices"] == []
    assert block["join_line"] is None
    Chances.model_validate(block)
    assert len(json.dumps(block, ensure_ascii=False, separators=(",", ":")).encode()) < 3000


@pytest.mark.parametrize(
    "start,value,wanted",
    [
        ("0.00001234", "0.00001234", "0,00001234"),
        ("0.00001234", "0.000012314086", "0,00001231"),
        ("0.01234", "0.01234", "0,01234"),
        ("0.9999", "1.002", "1,0020"),
        ("1", "0.9979", "0,9979"),
        ("9.999", "10.0200", "10,0200"),
        ("10", "9.979", "9,98"),
        ("13.48", "13.48", "13,48"),
        ("104000", "104000", "104.000,00"),
    ],
)
def test_price_words(start, value, wanted):
    assert chances.format_price(Decimal(value), start_price=Decimal(start)) == wanted


@pytest.mark.parametrize(
    "price,line",
    [
        ("13.43956", f"đã giảm 0,3%. {BEFORE_THE_MOVE}"),
        ("13.48672652", "gần như chưa đổi."),
        ("13.48674", f"đã tăng 0,1%. {BEFORE_THE_MOVE}"),
        (None, None),
    ],
)
def test_move_words(price, line):
    span = build(made_up_input(price=price))["span_line"]
    asked = (ANCHORS["4H"] + timedelta(hours=7, minutes=1)).strftime("%H:%M")
    day = ANCHORS["4H"] + timedelta(hours=7)
    wanted = f" Đến lúc phân tích, {asked} ngày {day.day}/{day.month}, giá {line}" if line else ""
    assert span.endswith(f"13,48 đô.{wanted}")


@pytest.mark.parametrize(
    "milliseconds,words",
    [
        (30.49 / 24 * DAY_MS, "30 giờ"),
        (112.5 * DAY_MS, "113 ngày"),
        (729 * DAY_MS, "729 ngày"),
        (730 * DAY_MS, "2 năm"),
        (1461 * DAY_MS, "4 năm"),
    ],
)
def test_count_span(milliseconds, words):
    assert chances._count_span(int(milliseconds)) == words


@pytest.mark.parametrize(
    "timeframe,changes,still,judgement,stale,before,source,join",
    [
        (
            "4H",
            {"K_used": 224, "T": 13},
            "6%",
            True,
            False,
            False,
            "Riêng coin này: app xem lại 224 quãng 24 giờ gối nhau trong khoảng 113 ngày qua; "
            "13 quãng gần như đứng yên. Số 6% ở trên lấy từ đó, rồi cân thêm với các coin khác.",
            None,
        ),
        (
            "4H",
            {"K_used": 224, "T": 13, "missing": 1, "flags": ("PEGGED",)},
            "6%",
            False,
            False,
            False,
            "Riêng coin này: app xem lại 224 quãng 24 giờ gối nhau trong khoảng 113 ngày qua; "
            "13 quãng gần như đứng yên. Số 6% ở trên lấy từ đó, "
            "rồi cân thêm với các đồng đô la khác.",
            "Phần kiểm tra ở trên dừng lại vì thiếu một đoạn giá. "
            "Ba số dưới đây vẫn tính từ chính coin này.",
        ),
        (
            "1D",
            {"K_used": 66, "T": 0},
            "0.8%",
            True,
            False,
            False,
            "Riêng coin này: app xem lại 66 quãng 6 ngày gối nhau trong khoảng 113 ngày qua; "
            "không quãng nào gần như đứng yên. Chưa thấy không có nghĩa là không thể. "
            "Số 0,8% ở trên tính từ chính coin này.",
            None,
        ),
        (
            "1W",
            {"K_used": 66, "T": 1},
            "1.6%",
            False,
            True,
            False,
            "Riêng coin này: app xem lại 66 quãng 6 tuần gối nhau trong khoảng 113 ngày qua; "
            "1 quãng gần như đứng yên. Số 1,6% ở trên tính từ chính coin này.",
            "Phần kiểm tra ở trên dừng lại vì giá đã cũ.",
        ),
        (
            "15m",
            {"size_from": "OWN"},
            "21%",
            True,
            False,
            True,
            "App chưa đếm được riêng coin này. Ba số dưới đây lấy mức biến động của chính nó, "
            "rồi ghép với số liệu của các coin khác.",
            None,
        ),
        (
            "1H",
            {"size_from": "FINER:15m", "flags": ("SHORT_REQUEST", "PEGGED")},
            "12%",
            True,
            False,
            True,
            "Lần này app không lấy đủ giá cũ của coin này. Ba số dưới đây lấy mức biến "
            "động của chính nó, rồi ghép với số liệu của các coin khác.",
            None,
        ),
        (
            "4H",
            {"size_from": "NONE"},
            "6%",
            True,
            False,
            True,
            "App chưa đếm được riêng coin này. Ba số dưới đây mượn từ các coin khác, "
            "chưa phải của riêng nó.",
            None,
        ),
        (
            "4H",
            {"flags": ("SHORT_REQUEST",)},
            "6%",
            True,
            False,
            True,
            "Lần này app không lấy đủ giá cũ của coin này. Ba số dưới đây mượn từ các coin khác, "
            "chưa phải của riêng nó.",
            None,
        ),
        (
            "4H",
            {"flags": ("SHORT_REQUEST", "PEGGED")},
            "6%",
            False,
            False,
            True,
            "Phần kiểm tra ở trên cần đủ dữ liệu của chính coin này, nên chưa đánh giá được. "
            "Ba số dưới đây mượn từ các đồng đô la khác, chưa phải của riêng nó.",
            None,
        ),
        (
            "1M",
            {},
            "0.8%",
            True,
            False,
            False,
            "Số đứng yên này tính chung từ mọi coin, không phải của riêng coin này.",
            None,
        ),
        (
            "1M",
            {"missing": 1},
            "0.8%",
            False,
            False,
            False,
            "Số đứng yên này tính chung từ mọi coin, không phải của riêng coin này.",
            "Phần kiểm tra ở trên cần đủ dữ liệu của chính coin này, nên chưa đánh giá được.",
        ),
        (
            "1M",
            {},
            "0.8%",
            False,
            True,
            False,
            "Số đứng yên này tính chung từ mọi coin, không phải của riêng coin này.",
            "Phần kiểm tra ở trên dừng lại vì giá đã cũ.",
        ),
        (
            "4H",
            {"flags": ("SHORT_REQUEST",)},
            "6%",
            False,
            True,
            True,
            "Phần kiểm tra ở trên dừng lại vì giá đã cũ. "
            "Ba số dưới đây mượn từ các coin khác, chưa phải của riêng nó.",
            None,
        ),
        (
            "1M",
            {"flags": ("PEGGED",)},
            "99%",
            True,
            False,
            False,
            "Số đứng yên này tính chung từ các đồng đô la, không phải của riêng coin này.",
            None,
        ),
    ],
)
def test_every_source_sentence(
    monkeypatch, timeframe, changes, still, judgement, stale, before, source, join
):
    request = made_up_input(timeframe, count=3)
    result = estimate_shares(request, CONSTANTS)
    result = replace(result, shown_still=still, own_from_ms=0, own_to_ms=113 * DAY_MS, **changes)
    monkeypatch.setattr(chances, "estimate_shares", lambda *_args: result)
    block = build(request, no_judgement=not judgement, stale=stale)
    assert block["source"] == {"line": source, "before_tiles": before}
    assert block["join_line"] == join


@pytest.mark.parametrize("base", "BTC ETH SOL BNB XRP ADA DOGE WBTC WBETH BETH BNSOL".split())
def test_untried_notice(base):
    assert build(base=base)["notices"] == ["Cách tính này chưa được kiểm tra trên coin này."]


@pytest.mark.parametrize("price,flag", [("1", "PEGGED"), ("1.15", "DEPEG")])
def test_dollar_notice_and_still_caveat_after_depeg(price, flag):
    block = build(made_up_input("1W", pegged=True, start=price, price=price), base="USDC")
    assert flag in block["raw"]["flags"]
    assert block["notices"] == [
        "Coin này được thiết kế để giữ giá gần 1 đô. Nó vẫn có thể mất neo và giảm mạnh."
    ]
    assert block["still_line"].endswith("Trong 6 tuần đó giá vẫn có thể đi rất xa rồi quay về.")


@pytest.mark.parametrize(
    "start,price,when",
    [
        ("0.9899", "0.9899", "now"),
        ("1", "0.66", "now"),
        ("0.9899", None, "now"),
        ("0.9899", "0.99", "back"),
        ("0.9899", 0.0, "now"),
        ("1", 0.0, None),
        ("0.99", "0.99", None),
        ("0.99", None, None),
    ],
)
def test_a_dollar_token_off_its_dollar_says_that_the_numbers_may_be_far_off(start, price, when):
    block = build(made_up_input(pegged=True, start=start, price=price), base="USDC")
    [notice] = block["notices"]
    caution = block["board"]["caution"]
    Chances.model_validate(block)
    assert CHANCES_SCHEMA.is_valid(block)
    assert caution == {
        None: None,
        "now": "có thể sai nhiều: giá đang thấp hơn hẳn 1 đô",
        "back": "có thể sai nhiều: giá vừa rớt xa khỏi 1 đô rồi về lại",
    }[when]
    assert (block["board"]["title"] == "Khả năng sau 24 giờ, ") == (when is not None)
    # Not in which direction: on 4 hours the still share is too high, on 15 minutes it is not.
    far_off = "nên ba số dưới đây có thể sai nhiều. Nó có thể"
    assert notice == {
        None: "Coin này được thiết kế để giữ giá gần 1 đô. Nó vẫn có thể mất neo và giảm mạnh.",
        "now": "Coin này được thiết kế để giữ giá gần 1 đô, nhưng giá của nó đang thấp hơn hẳn mức "
        f"đó. Cách tính này dành cho lúc nó còn giữ được giá, {far_off} còn giảm mạnh.",
        "back": "Coin này được thiết kế để giữ giá gần 1 đô. Lúc bắt đầu tính, giá của nó thấp hơn "
        "hẳn mức đó; đến lúc phân tích đã về gần 1 đô. Cách tính này dành cho lúc nó giữ được giá, "
        f"{far_off} lại giảm mạnh.",
    }[when]
    # Another coin at the same price is no dollar token.
    assert build(made_up_input(start=start, price=price))["notices"] == []


def test_a_dollar_token_without_a_start_is_judged_by_the_price_now():
    request = made_up_input(count=0, pegged=True, price="0.66")
    block = build(request, base="USDC")
    assert "đang thấp hơn hẳn mức đó" in block["notices"][0]
    # Borrowed as well: on the board the graver word stands, the detail names the lender.
    assert block["board"]["caution"] == "có thể sai nhiều: giá đang thấp hơn hẳn 1 đô"
    assert "mượn từ các đồng đô la khác" in block["source"]["line"]
    assert block["source"]["before_tiles"] is True
    assert Chances.model_validate(block) and CHANCES_SCHEMA.is_valid(block)


@pytest.mark.parametrize(
    "pegged,wanted", [(False, "mượn từ coin khác"), (True, "mượn từ đồng đô la khác")]
)
def test_borrowed_board_title(pegged, wanted):
    block = build(made_up_input(count=3, start="1", price="1", pegged=pegged))
    assert block["board"]["title"] == "Khả năng sau 24 giờ, "
    assert block["board"]["caution"] == wanted
    assert block["source"]["before_tiles"] is True
    assert sum(block["board"]["widths"]) == pytest.approx(100)


@pytest.mark.parametrize("timeframe,price", [("4H", None), ("1M", "2"), ("1W", "2")])
def test_without_a_start_price(timeframe, price):
    request = made_up_input(timeframe, count=0, price=price)
    block = build(request, no_spread=price is None, no_judgement=True)
    frame, horizon = {
        "4H": ("4 giờ", "24 giờ"),
        "1M": ("1 tháng", "6 tháng"),
        "1W": ("1 tuần", "6 tuần"),
    }[timeframe]
    assert block["span_line"] == f"Ở khung {frame}, app nhìn xa {horizon}."
    assert all(
        block[field] is None for field in ("span_line_over", "title_over", "still_line", "age")
    )
    assert ("GENERAL" in block["raw"]["flags"]) == (price is None)
    assert ("NO_SPREAD" in block["raw"]["flags"]) == (price is None)
    assert block["raw"]["band"] == 0.0021
    if timeframe == "4H":
        assert block["board"]["over_from_utc"] == "2026-12-30T00:00:00Z"


def test_over_at_request_still_has_three_numbers_and_past_copy():
    request = made_up_input()
    block = build(replace(request, request_time_ms=request.request_time_ms + 2 * DAY_MS))
    assert "STALE" in block["raw"]["flags"]
    assert block["title_over"] == "Khả năng giá sau 24 giờ: đã qua"
    first, last = "07:00 ngày 29/12", "07:00 ngày 30/12"
    assert block["span_line_over"] == (
        f"Đã qua, không dùng nữa. Ba số này nói về khoảng từ {first} (giá 13,48 đô) đến {last}, "
        "vì app không lấy được giá nào mới hơn. Có thể coin này đã ngừng giao dịch ở nơi app lấy "
        "giá. Phân tích lại ngay cũng chưa chắc có số mới."
    )
    assert block["age"]["over_from_utc"] == block["board"]["over_from_utc"]
    assert len(block["tiles"]) == 3


@pytest.mark.parametrize("days,year", [(180, ""), (181, "/2026")])
def test_a_start_long_ago_carries_its_year(days, year):
    request = made_up_input()
    now = request.request_time_ms - 60_000 + days * DAY_MS
    block = build(replace(request, request_time_ms=now))
    assert f"từ 07:00 ngày 29/12{year} đến 07:00 ngày 30/12{year}." in block["span_line"]
    assert f"nếu lúc 07:00 ngày 30/12{year} giá" in block["still_line"]
    assert f"từ 07:00 ngày 29/12{year} (giá" in block["span_line_over"]


def test_named_dollar_tokens_only_differ_from_risk_line_as_specified():
    names = {pair.removesuffix("USDT") for pair in CONSTANTS["pegged"]}
    assert len(names) == 23
    assert names - REFUSED_BASES == {"PAX", "USDSB", "USDSOLD", "UST"}
    assert REFUSED_BASES - names == {
        "PAXG",
        "XAUT",
        "EUR",
        "EURI",
        "AEUR",
        "GBP",
        "AUD",
        "TRY",
        "BRL",
        "KGST",
        "BNSOL",
        "WBTC",
        "WBETH",
        "BETH",
        "BBTC",
        "BTCB",
        "CBBTC",
        "TBTC",
        "STETH",
        "WSTETH",
        "CBETH",
        "RETH",
    }


@pytest.mark.parametrize("timeframe,limit", [("4H", 800), ("1D", 204), ("1W", 204), ("1M", 28)])
def test_snapshot_candle_limits_and_band(monkeypatch, timeframe, limit):
    snapshot = make_snapshot(provider="binance", count=850, timeframe="4H")
    snapshot = replace(snapshot, timeframe=timeframe)
    next_close = snapshot.as_of_utc + timedelta(hours=4)
    newer = make_candles(count=1, as_of_utc=next_close)[0]
    extended = LongCandles("binance", timeframe, (*snapshot.candles, newer), {})
    captured = {}
    monkeypatch.setattr(chances, "build_chances", lambda **kwargs: captured.update(kwargs))
    # The ordinary provider snapshot is at most 204 bars. Give the long request more history.
    snapshot = replace(
        snapshot, candles=snapshot.candles[-204:] if timeframe == "4H" else snapshot.candles
    )
    chances.build_snapshot_chances(
        snapshot=snapshot,
        long_candles=extended,
        constants=CONSTANTS,
        base_asset="XRP",
        no_judgement=False,
    )
    request = captured["request"]
    book = snapshot.order_book
    assert (
        request.band
        == compute_execution_realism(compute_liquidity_depth(book))["round_trip_cost_frac"]
    )
    assert request.request_price == (book.bids[0].price + book.asks[0].price) / 2
    assert request.request_time_ms == int(snapshot.as_of_utc.timestamp() * 1000)
    assert len(request.rows) == limit and request.rows[-1][4] == snapshot.candles[-1].close
    assert not request.short_request


@pytest.mark.parametrize("variant", ["none", "short", "foreign", "wrong_timeframe", "same"])
def test_snapshot_fallback_and_ticker_precedence(monkeypatch, variant):
    snapshot = make_snapshot(provider="okx", count=210, timeframe="1H")
    ticker = MarketTicker("okx", 1.0002, None, None, None, None, snapshot.as_of_utc)
    snapshot = replace(snapshot, ticker=ticker, order_book=None)
    candles = snapshot.candles
    extended = {
        "none": None,
        "short": LongCandles("okx", "1H", candles[1:], {}),
        "foreign": LongCandles("binance", "1H", candles, {}),
        "wrong_timeframe": LongCandles("okx", "15m", candles, {}),
        "same": LongCandles("okx", "1H", candles, {"15m": candles[-2:]}),
    }[variant]
    captured = {}
    monkeypatch.setattr(chances, "build_chances", lambda **kwargs: captured.update(kwargs))
    chances.build_snapshot_chances(
        snapshot=snapshot,
        long_candles=extended,
        constants=CONSTANTS,
        base_asset="USDC",
        no_judgement=False,
        round_trip_cost_frac=0.009,
    )
    request = captured["request"]
    assert request.short_request == (variant != "same")
    assert len(request.rows) == 210
    assert request.venue == "OKX" and request.pegged
    assert request.request_price == ticker.last_price
    assert request.band == 0.002 and captured["no_spread"]
    assert len(request.finer.get("15m", ())) == (2 if variant == "same" else 0)


def _built(snapshot, long, **options):
    return chances.build_snapshot_chances(
        snapshot=snapshot,
        long_candles=long,
        constants=CONSTANTS,
        base_asset="XRP",
        **{"no_judgement": True, **options},
    )


def test_a_hole_is_named_only_when_the_check_above_met_it():
    whole = make_snapshot(provider="binance", count=850, timeframe="4H")
    long_with_hole = whole.candles[:300] + whole.candles[301:]
    usual = replace(whole, candles=whole.candles[-204:])
    old = _built(usual, LongCandles("binance", "4H", long_with_hole, {}))
    assert "GAPS" in old["raw"]["flags"] and old["join_line"] is None

    met = replace(whole, candles=whole.candles[-204:-20] + whole.candles[-19:])
    long = LongCandles("binance", "4H", whole.candles[:-20] + whole.candles[-19:], {})
    new = _built(met, long)
    assert new["join_line"].startswith("Phần kiểm tra ở trên dừng lại vì thiếu một đoạn giá.")
    assert _built(met, long, stale=True)["join_line"] == (
        "Phần kiểm tra ở trên dừng lại vì giá đã cũ."
    )


def test_a_close_between_the_two_requests_loses_no_candle():
    whole = make_snapshot(provider="binance", count=850, timeframe="4H")
    usual = replace(whole, candles=whole.candles[-204:])
    same = _built(usual, LongCandles("binance", "4H", whole.candles, {}))
    before_the_close = _built(usual, LongCandles("binance", "4H", whole.candles[:-1], {}))
    assert before_the_close == same
    assert "SHORT_REQUEST" not in same["raw"]["flags"]


def test_a_candle_that_the_exchange_changed_since_counts_as_the_analysis_has_it():
    whole = make_snapshot(provider="binance", count=850, timeframe="4H")
    usual = replace(whole, candles=whole.candles[-204:])
    last = whole.candles[-1]
    before = replace(last, close=last.close * 1.01, high=last.high * 1.02)
    kept = LongCandles("binance", "4H", (*whole.candles[:-1], before), {})
    assert _built(usual, kept) == _built(usual, LongCandles("binance", "4H", whole.candles, {}))


@pytest.mark.parametrize("bid,ask", [(121.0, 120.9), (120.0, 120.0), (1.0, 120.0), (0.0, 120.0)])
def test_a_book_without_a_usable_spread_counts_as_no_book(bid, ask):
    whole = make_snapshot(provider="binance", count=210, timeframe="4H")
    odd = replace(whole, order_book=make_order_book(bid=bid, ask=ask))
    block = _built(odd, LongCandles("binance", "4H", whole.candles, {}))
    assert block["raw"]["band"] == 0.002 and "NO_SPREAD" in block["raw"]["flags"]
    assert "Đến lúc phân tích" not in block["span_line"]


def test_a_ticker_of_zero_gives_way_to_the_middle_of_the_book():
    whole = make_snapshot(provider="binance", count=210, timeframe="4H")
    zero = MarketTicker("binance", 0.0, None, None, None, None, whole.as_of_utc)
    assert _built(replace(whole, ticker=zero), None) == _built(whole, None)


@pytest.mark.parametrize("timeframe", ["15m", "1H", "4H"])
def test_a_dollar_token_borrows_from_dollar_tokens_only_where_the_number_does(timeframe):
    young = made_up_input(timeframe, count=50, start="1", price="1", pegged=True)
    own = made_up_input(timeframe, count=800, start="1", price="1")
    for request in (young, replace(own, pegged=True)):
        with_list = build(request, base="USDC")
        without = build(replace(request, pegged=False), base="USDC")
        same_number = with_list["raw"]["shares"] == without["raw"]["shares"]
        assert ("đồng đô la khác" in with_list["source"]["line"]) != same_number
        assert same_number == (timeframe != "4H")


@pytest.mark.parametrize("band,narrow", [("0.0021", True), ("0.01", True), ("0.052", False)])
def test_a_wide_band_is_not_called_narrow(band, narrow):
    line = build(replace(made_up_input("1D"), band=band))["still_line"]
    assert ("Khoảng đó rất hẹp" in line) == narrow
    assert ("Trong 6 ngày đó giá vẫn có thể đi rất xa rồi quay về." in line) != narrow


def test_models_reject_extra_fields_and_inconsistent_layout():
    validator = CHANCES_SCHEMA
    good = build()
    assert validator.is_valid(good)
    with pytest.raises(ValidationError):
        Chances.model_validate({**good, "board": {**good["board"], "widths": [10, 10, 10]}})
    for branch, key, value in (
        ((), "extra", "no"),
        (("board",), "caution", "mượn từ coin khác"),
        (("board",), "caution", "có thể sai"),
        (("board",), "over_from_utc", None),
        (("source",), "before_tiles", "false"),
        (("source",), "before_tiles", True),
        (("tiles", 0), "key", "down"),
        (("tiles", 0), "extra", "no"),
        (("age",), "extra", "no"),
        (("raw", "shares"), "extra", "no"),
        ((), "timeframe", "1H"),
    ):
        bad = deepcopy(good)
        target = bad
        for part in branch:
            target = target[part]
        target[key] = value
        with pytest.raises(ValidationError):
            Chances.model_validate(bad)
        assert not validator.is_valid(bad), (branch, key)
