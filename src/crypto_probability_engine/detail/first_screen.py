"""Vietnamese presentation for a current analysis without an accepted claim.

The heuristic measurements come from Futures-Rule-Test, review/REVIEW_4.md of 2026-12-25,
U1 and U3 (628,271 / 167,072 / 28,585 calls), a check outside this repository.
"""

from collections.abc import Sequence
from datetime import datetime
from decimal import Decimal

from crypto_probability_engine.detail.decision_view import PROBABILITY_TYPE

# The head of a result in the owner's words of 2026-12-29. Readers took the one before it, "KHÔNG
# GIAO DỊCH (NO_TRADE)", for a halt of trading. A record read back has it too (saved_run_view.py).
NO_TRADE_HEADLINE = "NO_TRADE: app không báo mua hay bán"
_VENUES = {"binance": "Binance", "okx": "OKX"}
_REASONS = {
    "TAIL_RISK_BREACH": "nguy cơ giá biến động cực mạnh vượt mức cho phép.",
    "EXECUTION_COST_TOO_HIGH": "chi phí mua bán ước tính vượt mức cho phép.",
    "PROVIDER_DEGRADED": "một nguồn dữ liệu cần thiết đang trục trặc.",
    "EPISTEMIC_VOID": "dữ liệu đầu vào chưa đủ để đánh giá.",
    "KILL_SWITCH": "công tắc dừng khẩn cấp đang bật.",
    "SHELTER_MODE_BLOCK": "hệ thống đang ở chế độ bảo vệ.",
    "SKILL_NOT_DEMONSTRATED": "chưa có bằng chứng app đoán đúng hướng giá ở khung này.",
}
# The framing speaks of the risk reasons only, so they stand last, directly above it (finding D1).
_KIND_ORDER = {"SYSTEM_OR_DATA": 0, "EVIDENCE": 1, "RISK": 2}


def _venue(provider: str | None) -> str | None:
    if not provider or not provider.strip() or provider == "cross_provider":
        return None
    return _VENUES.get(provider, provider)


def _compared_an_older_candle(
    checks: Sequence[dict], provider: str, other: str, last_closed_utc: datetime | None
) -> bool:
    """True when the newest candle that both exchanges have is older than the newest one shown."""
    if last_closed_utc is None:
        return False
    return any(
        {check.get("left_provider"), check.get("right_provider")} == {provider, other}
        and datetime.fromisoformat(check["aligned_close_time_utc"]) < last_closed_utc
        for check in checks
    )


def _data(
    data: dict,
    provider: str | None,
    providers: dict,
    checks: Sequence[dict],
    last_closed_utc: datetime | None,
) -> dict | None:
    state, reason = data["state"], data["reason"]
    if state == "DEMO":
        word, tone, text = "BẢN THỬ,", "warn", "không phải giá thật."
    elif state == "UNAVAILABLE" and reason == "PROVIDER_UNAVAILABLE":
        word, tone, text = "KHÔNG CÓ.", "bad", "Không sàn nào trả dữ liệu dùng được."
    elif state == "UNAVAILABLE" and reason == "EVIDENCE_VOID":
        word, tone, text = "KHÔNG ĐỦ", "bad", "để đánh giá."
    else:
        price = _venue(provider)
        if not price or not data["venue"]:
            return None
        if state == "OK":
            word, tone = "TỐT.", "ok"
            if data["venue"] == "cross_provider":
                others = [
                    name
                    for name, record in providers.items()
                    if name != provider and record.get("status") == "OK"
                ]
                if len(others) != 1 or not _venue(others[0]):
                    return None
                other = _venue(others[0])
                text = f"Giá {price}, đã đối chiếu {other}."
                if _compared_an_older_candle(checks, provider, others[0], last_closed_utc):
                    # PROVISIONAL wording (audit finding F6): the owner approves it.
                    text = (
                        f"Giá {price}. {other} chưa có cây nến mới nhất, "
                        "nên app mới đối chiếu được cây nến trước đó."
                    )
            else:
                text = f"Chỉ có giá {price}."
        elif state == "DEGRADED" and reason == "PRIMARY_VENUE_ABSENT":
            word, tone = "YẾU.", "warn"
            text = f"Sàn chính không dùng được; giá lấy từ {price}."
        elif state == "DEGRADED" and reason == "CROSS_PROVIDER_CONFLICT":
            word, tone = "YẾU.", "warn"
            text = f"Hai sàn báo giá lệch nhau quá mức cho phép; app dùng giá của {price}."
        else:
            return None
    return {"label": "Dữ liệu:", "word": word, "tone": tone, "text": text}


def _reason(block: dict, risk_gate_active: bool) -> str:
    code = block["block"]
    if code == "LIQUIDITY_NOT_VIABLE":
        if block["kind"] == "RISK":
            return "thanh khoản hiện tại không đạt mức yêu cầu."
        return (
            "không đo được thanh khoản vì dữ liệu sổ lệnh thiếu hoặc không dùng được. "
            "Đây là thiếu dữ liệu, không phải nhận định về thị trường."
        )
    if code == "SKILL_NOT_DEMONSTRATED" and not risk_gate_active:
        return _REASONS[code] + (
            " Không có cảnh báo rủi ro nào đang bật, nhưng điều đó không có nghĩa là an toàn."
        )
    return _REASONS[code] if code in _REASONS else block["detail"]


def _no_trade(gates: dict, action: str) -> dict | None:
    if not gates["blocked"] or action != "NO_TRADE":
        return None
    blocks = sorted(gates["blocks"], key=lambda block: _KIND_ORDER[block["kind"]])
    return {
        "headline": NO_TRADE_HEADLINE,
        "reason_lines": ["Lý do: " + _reason(block, gates["risk_gate_active"]) for block in blocks],
        "framing": (
            "Đây là nhận định về thị trường hoặc chi phí mua bán, chỉ để phân tích, "
            "không phải lệnh hay lời khuyên."
            if gates["risk_gate_active"]
            else "Đây là kết quả của bước kiểm tra, không phải nhận định về thị trường."
        ),
    }


def _old_chances(assessment: dict, probability_type: str) -> dict | None:
    if probability_type != PROBABILITY_TYPE or not assessment["assessed"]:
        return None
    # Decimal avoids breaking ties through floating-point multiplication. Sorting is stable.
    keys = ("up_frac", "down_frac", "in_band_frac")
    exact = [Decimal(str(assessment[key])) * 100 for key in keys]
    whole = [int(value) for value in exact]
    order = sorted(range(3), key=lambda i: exact[i] - whole[i], reverse=True)
    for index in order[: 100 - sum(whole)]:
        whole[index] += 1
    band = f"{100 * assessment['decision_band_frac']:.2f}".replace(".", ",")
    return {
        "title": "Con số cũ, chỉ để tham khảo",
        "rows": [
            ["Lên", f"{whole[0]}%"],
            ["Xuống", f"{whole[1]}%"],
            [f"Gần như đứng yên (trong khoảng ±{band}%)", f"{whole[2]}%"],
        ],
        "headline": "Trên dữ liệu đã đo, công thức này đoán hướng không tốt hơn tung đồng xu",
        "lines": [
            "Hướng mà công thức nghiêng về chỉ đúng 47,9% (1H), 47,2% (4H) và 49,3% (1D).",
            "Khi giá đi rõ ràng, công thức tự cho là đúng 60-64%; thực tế chỉ đúng 46-48%.",
        ],
        "source_line": (
            "Đo trên hợp đồng futures USDT của Binance, 2021-2024. Đó không phải giá spot "
            "mà app này đọc, nên chỉ là số tham khảo gần nhất đang có. Khung 15m, 1W và 1M "
            "chưa được đo."
        ),
        "disclaimer": (
            "Không phải dự báo, không phải tín hiệu thị trường, không phải lý do để mua, "
            "bán hay đứng ngoài."
        ),
    }


def build_first_screen(
    *,
    decision_view: dict,
    snapshot_provider: str | None,
    providers: dict,
    action: str,
    probability_type: str,
    cross_provider_checks: Sequence[dict] = (),
    last_closed_utc: datetime | None = None,
) -> dict | None:
    if decision_view["state"] not in {"NO_ACCEPTED_CLAIM", "INVALID_OR_UNAVAILABLE_DATA"}:
        return None
    data = _data(
        decision_view["data"],
        snapshot_provider,
        providers,
        cross_provider_checks,
        last_closed_utc,
    )
    if data is None:
        return None
    return {
        "schema": "first-screen.v1",
        "data": data,
        "no_trade": _no_trade(decision_view["gates"], action),
        "old_chances": _old_chances(decision_view["range"], probability_type),
    }
