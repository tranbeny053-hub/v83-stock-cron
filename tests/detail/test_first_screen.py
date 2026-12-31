"""Owner copy, gate precedence and display rounding on the current human analysis."""

import itertools
from datetime import UTC, datetime

import pytest

from crypto_probability_engine.detail.decision_view import PROBABILITY_TYPE
from crypto_probability_engine.detail.first_screen import build_first_screen

EVIDENCE = ("SKILL_NOT_DEMONSTRATED", "EVIDENCE")
SKILL = "Lý do: chưa có bằng chứng app đoán đúng hướng giá ở khung này."
ALONE = "Không có cảnh báo rủi ro nào đang bật, nhưng điều đó không có nghĩa là an toàn."
CHECK = "Đây là kết quả của bước kiểm tra, không phải nhận định về thị trường."
MARKET = (
    "Đây là nhận định về thị trường hoặc chi phí mua bán, chỉ để phân tích, "
    "không phải lệnh hay lời khuyên."
)


def screen(
    *blocks,
    state="NO_ACCEPTED_CLAIM",
    data_state="OK",
    reason=None,
    venue="binance",
    provider="binance",
    sources=("binance", "okx"),
    action="NO_TRADE",
    method=PROBABILITY_TYPE,
    assessed=True,
    fractions=(0.333, 0.333, 0.334),
    **facts,
):
    view = {
        "state": state,
        "data": {"state": data_state, "reason": reason, "venue": venue},
        "gates": {
            "blocked": bool(blocks),
            "risk_gate_active": any(kind == "RISK" for _, kind in blocks),
            "blocks": [
                {"kind": kind, "block": code, "detail": "Original English detail."}
                for code, kind in blocks
            ],
        },
        "range": {
            "assessed": assessed,
            "up_frac": fractions[0],
            "down_frac": fractions[1],
            "in_band_frac": fractions[2],
            "decision_band_frac": 0.002,
        },
    }
    return build_first_screen(
        decision_view=view,
        snapshot_provider=provider,
        providers={name: {"status": "OK"} for name in sources},
        action=action,
        probability_type=method,
        **facts,
    )


LAST_CLOSED = datetime(2027, 1, 5, 7, tzinfo=UTC)


def check(aligned="2027-01-05T06:00:00Z", left="binance", right="okx"):
    return {
        "status": "OK", "left_provider": left, "right_provider": right,
        "aligned_close_time_utc": aligned,
    }


@pytest.mark.parametrize(
    "checks,last_closed,older",
    [
        ([check()], LAST_CLOSED, True),
        ([check(left="okx", right="binance")], LAST_CLOSED, True),
        ([check("2027-01-05T06:59:59.999999Z")], LAST_CLOSED, True),
        ([check("2027-01-05T07:00:00Z")], LAST_CLOSED, False),
        ([check("2027-01-05T08:00:00Z")], LAST_CLOSED, False),
        ([check(right="other")], LAST_CLOSED, False),
        ([], LAST_CLOSED, False),
        ([check()], None, False),
    ],
)
def test_the_sentence_says_when_only_an_older_candle_was_compared(checks, last_closed, older):
    result = screen(
        venue="cross_provider", cross_provider_checks=checks, last_closed_utc=last_closed
    )
    assert result["data"] == {
        "label": "Dữ liệu:",
        "word": "TỐT.",
        "tone": "ok",
        "text": (
            "Giá Binance. OKX chưa có cây nến mới nhất, "
            "nên app mới đối chiếu được cây nến trước đó."
            if older
            else "Giá Binance, đã đối chiếu OKX."
        ),
    }


@pytest.mark.parametrize(
    "data_state,reason,venue,text",
    [
        ("OK", None, "binance", "Chỉ có giá Binance."),
        (
            "DEGRADED",
            "CROSS_PROVIDER_CONFLICT",
            "binance",
            "Hai sàn báo giá lệch nhau quá mức cho phép; app dùng giá của Binance.",
        ),
    ],
)
def test_an_older_comparison_changes_no_other_sentence(data_state, reason, venue, text):
    result = screen(
        data_state=data_state,
        reason=reason,
        venue=venue,
        cross_provider_checks=[check()],
        last_closed_utc=LAST_CLOSED,
    )
    assert result["data"]["text"] == text


@pytest.mark.parametrize(
    "state,reason,venue,provider,word,tone,text",
    [
        ("OK", None, "cross_provider", "binance", "TỐT.", "ok", "Giá Binance, đã đối chiếu OKX."),
        ("OK", None, "cross_provider", "okx", "TỐT.", "ok", "Giá OKX, đã đối chiếu Binance."),
        ("OK", None, "binance", "binance", "TỐT.", "ok", "Chỉ có giá Binance."),
        ("OK", None, "other", "other", "TỐT.", "ok", "Chỉ có giá other."),
        (
            "DEGRADED",
            "PRIMARY_VENUE_ABSENT",
            "okx",
            "okx",
            "YẾU.",
            "warn",
            "Sàn chính không dùng được; giá lấy từ OKX.",
        ),
        (
            "DEGRADED",
            "CROSS_PROVIDER_CONFLICT",
            "binance",
            "binance",
            "YẾU.",
            "warn",
            "Hai sàn báo giá lệch nhau quá mức cho phép; app dùng giá của Binance.",
        ),
        (
            "UNAVAILABLE",
            "PROVIDER_UNAVAILABLE",
            None,
            None,
            "KHÔNG CÓ.",
            "bad",
            "Không sàn nào trả dữ liệu dùng được.",
        ),
        ("UNAVAILABLE", "EVIDENCE_VOID", None, None, "KHÔNG ĐỦ", "bad", "để đánh giá."),
        ("DEMO", None, None, None, "BẢN THỬ,", "warn", "không phải giá thật."),
    ],
)
def test_data(state, reason, venue, provider, word, tone, text):
    result = screen(
        state="INVALID_OR_UNAVAILABLE_DATA" if state == "UNAVAILABLE" else "NO_ACCEPTED_CLAIM",
        data_state=state,
        reason=reason,
        venue=venue,
        provider=provider,
    )
    assert result["schema"] == "first-screen.v1"
    assert result["data"] == {"label": "Dữ liệu:", "word": word, "tone": tone, "text": text}


@pytest.mark.parametrize(
    "kwargs",
    [
        {"state": "ACCEPTED_FORECAST_CLAIM"},
        {"state": "DIRECTIONAL_PERMISSION"},
        {"venue": None},
        {"provider": None},
        {"provider": " "},
        {"provider": "cross_provider"},
        {"venue": "cross_provider", "sources": ("binance",)},
        {"venue": "cross_provider", "sources": ("binance", "okx", "other")},
    ],
)
def test_no_screen_for_acceptance_or_unnamed_venue(kwargs):
    assert screen(**kwargs) is None


@pytest.mark.parametrize(
    "block,sentence",
    [
        (("TAIL_RISK_BREACH", "RISK"), "nguy cơ giá biến động cực mạnh vượt mức cho phép."),
        (("EXECUTION_COST_TOO_HIGH", "RISK"), "chi phí mua bán ước tính vượt mức cho phép."),
        (("LIQUIDITY_NOT_VIABLE", "RISK"), "thanh khoản hiện tại không đạt mức yêu cầu."),
        (
            ("LIQUIDITY_NOT_VIABLE", "SYSTEM_OR_DATA"),
            "không đo được thanh khoản vì dữ liệu sổ lệnh thiếu hoặc không dùng được. "
            "Đây là thiếu dữ liệu, không phải nhận định về thị trường.",
        ),
        (("PROVIDER_DEGRADED", "SYSTEM_OR_DATA"), "một nguồn dữ liệu cần thiết đang trục trặc."),
        (("EPISTEMIC_VOID", "SYSTEM_OR_DATA"), "dữ liệu đầu vào chưa đủ để đánh giá."),
        (("KILL_SWITCH", "SYSTEM_OR_DATA"), "công tắc dừng khẩn cấp đang bật."),
        (("SHELTER_MODE_BLOCK", "SYSTEM_OR_DATA"), "hệ thống đang ở chế độ bảo vệ."),
        (("UNKNOWN", "SYSTEM_OR_DATA"), "Original English detail."),
    ],
)
def test_gate_and_evidence_qualifier(block, sentence):
    reason = "Lý do: " + sentence
    assert screen(block)["no_trade"] == {
        "headline": "NO_TRADE: app không báo mua hay bán",
        "reason_lines": [reason],
        "framing": MARKET if block[1] == "RISK" else CHECK,
    }
    # The approved table: the owner's sentence whenever no risk gate is active, and never with one.
    both = [SKILL, reason] if block[1] == "RISK" else [reason, f"{SKILL} {ALONE}"]
    assert screen(EVIDENCE, block)["no_trade"]["reason_lines"] == both


def test_owner_sentence_and_no_trade():
    assert screen(EVIDENCE)["no_trade"]["reason_lines"] == [f"{SKILL} {ALONE}"]
    assert screen(EVIDENCE)["no_trade"]["framing"] == CHECK
    assert screen(EVIDENCE, action="WAIT")["no_trade"] is None
    assert screen()["no_trade"] is None


def test_risk_reasons_last_directly_above_their_framing_and_order_kept_within_each_kind():
    result = screen(
        EVIDENCE,
        ("KILL_SWITCH", "SYSTEM_OR_DATA"),
        ("EXECUTION_COST_TOO_HIGH", "RISK"),
        ("PROVIDER_DEGRADED", "SYSTEM_OR_DATA"),
        ("TAIL_RISK_BREACH", "RISK"),
    )["no_trade"]
    assert result["reason_lines"] == [
        "Lý do: công tắc dừng khẩn cấp đang bật.",
        "Lý do: một nguồn dữ liệu cần thiết đang trục trặc.",
        SKILL,
        "Lý do: chi phí mua bán ước tính vượt mức cho phép.",
        "Lý do: nguy cơ giá biến động cực mạnh vượt mức cho phép.",
    ]
    assert result["framing"] == MARKET


def test_every_combination_keeps_each_framing_and_the_owner_sentence_with_its_own_reason():
    risks = [("TAIL_RISK_BREACH", "RISK"), ("EXECUTION_COST_TOO_HIGH", "RISK")]
    others = [(code, "SYSTEM_OR_DATA") for code in ("KILL_SWITCH", "EPISTEMIC_VOID")]
    for book in (None, "RISK", "SYSTEM_OR_DATA"):
        liquidity = [("LIQUIDITY_NOT_VIABLE", book)] if book else []
        pool = [*risks, *others, *liquidity, EVIDENCE]
        for size in range(1, len(pool) + 1):
            for blocks in itertools.permutations(pool, size):
                lines = screen(*blocks)["no_trade"]["reason_lines"]
                market = [
                    screen(block)["no_trade"]["reason_lines"][0]
                    for block in blocks
                    if block[1] == "RISK"
                ]
                assert lines[len(lines) - len(market) :] == market, "directly above the framing"
                assert any(ALONE in line for line in lines) is (EVIDENCE in blocks and not market)


@pytest.mark.parametrize(
    "fractions,expected",
    [
        ((0.333, 0.333, 0.334), [33, 33, 34]),
        ((0.145, 0.555, 0.30), [15, 55, 30]),
        ((0.1, 0.455, 0.445), [10, 46, 44]),
        ((0.336, 0.336, 0.328), [34, 33, 33]),
        ((0, 1, 0), [0, 100, 0]),
    ],
)
def test_whole_percent_largest_remainder(fractions, expected):
    rows = screen(fractions=fractions)["old_chances"]["rows"]
    assert [label for label, _ in rows] == [
        "Lên",
        "Xuống",
        "Gần như đứng yên (trong khoảng ±0,20%)",
    ]
    assert [value for _, value in rows] == [f"{n}%" for n in expected]
    assert sum(int(value[:-1]) for _, value in rows) == 100


def test_only_assessed_heuristic_gets_measurements():
    assert screen(assessed=False)["old_chances"] is None
    assert screen(method="DESCRIPTIVE_REFERENCE_6BAR_INSIDE_BAND_FREQUENCY")["old_chances"] is None
    assert screen(method="another method")["old_chances"] is None
