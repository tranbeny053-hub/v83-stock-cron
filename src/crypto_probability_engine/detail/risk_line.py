"""Display-only 24-hour loss estimate for a closed 4H snapshot."""

from __future__ import annotations

from datetime import UTC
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
_MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
_TITLE = "24-hour loss line (estimate)"
_COMMON = {
    "schema": "risk-line.v1",
    "timeframe": "4H",
    "horizon_hours": 24,
    "quantile_p": 0.05,
    "validated": False,
}
_UNAVAILABLE_LINES = {
    "EPISTEMIC_NOT_ALLOW": "No number: there is not enough reliable data for this coin right now.",
    "NOT_LIVE_DATA": "No number: this analysis does not use live prices.",
    "VENUE_NOT_BINANCE": (
        "No number: this line works only with Binance prices, and Binance did not supply them "
        "this time."
    ),
    "PEGGED_COIN": (
        "No number: this coin follows, or appears to follow, another price. Its calm past would "
        "hide the real risk."
    ),
    "IMPLAUSIBLE_SCALE": "No number: the recent price moves do not give a usable estimate.",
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
    when = f"{anchor.day} {_MONTHS[anchor.month - 1]} {anchor:%H:%M}"
    return {
        **_COMMON,
        "status": "AVAILABLE",
        "reason": None,
        "anchor_close_utc": anchor.isoformat().replace("+00:00", "Z"),
        "loss_frac": loss_frac,
        "loss_pct_1dp": loss_pct_1dp,
        "display": {
            "title": _TITLE,
            "line": (
                f"From the last closed 4H price ({when} UTC), an estimated 1 day in 20 ends "
                f"more than {loss_pct_1dp}% lower 24 hours later."
            ),
            "caveat_line": (
                "The price can fall below this during the day and recover. On the worst days "
                "the loss can be several times larger. Less reliable for recently listed coins. "
                "Fees not included."
            ),
            "honesty_line": (
                "Not a forecast of the direction. Not a maximum loss. Not validated by UCPE."
            ),
        },
    }
