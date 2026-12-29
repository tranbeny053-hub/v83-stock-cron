"""Display-only 24-hour loss estimate for a closed 4H snapshot."""

from __future__ import annotations

from datetime import UTC, timedelta, timezone
from math import isfinite

from crypto_probability_engine.quant.probability_distributional import (
    _SCALE_FLOOR,
    FROZEN_B3_PARAMETERS,
    compute_distributional_probabilities,
)

REFUSED_BASES = frozenset(
    "USDC FDUSD TUSD USDP DAI BUSD USD1 USDE PYUSD RLUSD XUSD BFUSD USDS USDD EUR EURI AEUR "
    "GBP AUD TRY BRL KGST PAXG XAUT BNSOL SUSD GUSD USDG U RWUSD WBTC WBETH BETH BBTC BTCB "
    "CBBTC TBTC STETH WSTETH CBETH RETH".split()
)
ORDINARY_B_COINS = frozenset({"ARB", "BB", "BNB", "CKB", "DGB", "SHIB", "TRB", "YB"})
_VIETNAM = timezone(timedelta(hours=7))
# The owner's words of 2026-12-29: "Mức lỗ 24 giờ (ước tính)" was read as a loss of the past.
_TITLE = "24 giờ tới có thể mất bao nhiêu?"
_COMMON = {
    "schema": "risk-line.v1",
    "timeframe": "4H",
    "horizon_hours": 24,
    "quantile_p": 0.05,
    "validated": False,
}
_UNAVAILABLE_LINES = {
    "EPISTEMIC_NOT_ALLOW": "Không có số: lúc này chưa đủ dữ liệu tin cậy cho coin này.",
    "NOT_LIVE_DATA": "Không có số: lần phân tích này không dùng giá thật.",
    "VENUE_NOT_BINANCE": (
        "Không có số: mức này chỉ tính được từ giá Binance, và lần này Binance không cung cấp giá."
    ),
    "PEGGED_COIN": (
        "Không có số: coin này bám, hoặc có vẻ bám, theo giá của một thứ khác. "
        "Quá khứ êm ả của nó sẽ che mất rủi ro thật."
    ),
    "IMPLAUSIBLE_SCALE": "Không có số: biến động giá gần đây không cho ra ước tính dùng được.",
}


def unavailable_risk_line(reason: str) -> dict:
    return {
        **_COMMON,
        "status": "UNAVAILABLE",
        "reason": reason,
        "anchor_close_utc": None,
        "loss_frac": None,
        "loss_pct_1dp": None,
        "display": {"title": _TITLE, "line": _UNAVAILABLE_LINES[reason]},
    }


def build_risk_line(
    *, snapshot, base_asset: str, epistemic_action: str | None, is_live_data: bool
) -> dict:
    if epistemic_action != "ALLOW":
        return unavailable_risk_line("EPISTEMIC_NOT_ALLOW")
    if is_live_data is not True:
        return unavailable_risk_line("NOT_LIVE_DATA")
    if snapshot.provider != "binance":
        return unavailable_risk_line("VENUE_NOT_BINANCE")

    base = base_asset.upper()
    if base in REFUSED_BASES or (base.endswith("B") and base not in ORDINARY_B_COINS):
        return unavailable_risk_line("PEGGED_COIN")

    try:
        closes = [candle.close for candle in snapshot.candles]
        if not closes or any(not isfinite(close) or close <= 0 for close in closes):
            return unavailable_risk_line("IMPLAUSIBLE_SCALE")
        if max(closes) / min(closes) < 1.02:
            return unavailable_risk_line("PEGGED_COIN")

        table = FROZEN_B3_PARAMETERS["4H"]["table"]
        z, _ = table[5]
        sigma_h = compute_distributional_probabilities(
            snapshot.candles, timeframe="4H", band_frac=0.0
        ).sigma_h
        if not isfinite(sigma_h) or sigma_h <= _SCALE_FLOOR:
            return unavailable_risk_line("IMPLAUSIBLE_SCALE")
        loss_frac = -z * sigma_h
        if not isfinite(loss_frac) or not 0 < loss_frac < 1:
            return unavailable_risk_line("IMPLAUSIBLE_SCALE")
        loss_pct_1dp = f"{100 * loss_frac:.1f}"
        if loss_pct_1dp == "0.0" or float(loss_pct_1dp) >= 100:
            return unavailable_risk_line("IMPLAUSIBLE_SCALE")
    except (ValueError, OverflowError):
        return unavailable_risk_line("IMPLAUSIBLE_SCALE")

    anchor = snapshot.candles[-1].close_time_utc.astimezone(UTC)
    local = anchor.astimezone(_VIETNAM)
    when = f"{local:%H:%M} ngày {local.day}/{local.month}"
    figure = loss_pct_1dp.replace(".", ",") + "%"
    return {
        **_COMMON,
        "status": "AVAILABLE",
        "reason": None,
        "anchor_close_utc": anchor.isoformat().replace("+00:00", "Z"),
        "loss_frac": loss_frac,
        "loss_pct_1dp": loss_pct_1dp,
        "display": {
            "title": _TITLE,
            "figure": figure,
            "line": (
                f"Ước tính cứ 20 ngày thì khoảng 1 ngày, giá sau 24 giờ giảm hơn {figure} "
                f"so với giá đóng nến 4H gần nhất ({when}, giờ Việt Nam)."
            ),
            "caveat_line": (
                "Vào ngày xấu nhất, mức lỗ có thể lớn gấp nhiều lần. Trong ngày, giá có thể "
                "xuống dưới mức này rồi lên lại. Kém tin cậy hơn với coin mới niêm yết. "
                "Chưa gồm phí."
            ),
            "honesty_line": (
                "Không phải mức lỗ tối đa. Không phải điểm cắt lỗ. Không phải bảo đảm. "
                "Không cho biết giá sẽ lên hay xuống."
            ),
            "validation_line": "Not validated by UCPE (UCPE chưa kiểm chứng).",
        },
    }
