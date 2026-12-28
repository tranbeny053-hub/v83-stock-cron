"""DecisionView: one authoritative, backend-built view of an analysis (governing plan §14.1-§14.3;
owner rulings DP-A and DP-F, 2026-10-05; held local until the UOR qualification episode closed).

It recomputes no probability and changes no other field of the analysis. It reads the analysis's
own values and says what they may mean, in the plan's precedence:
1. invalid or unavailable data;
2. valid data and no accepted forecast claim;
3. an accepted forecast-quality claim;
4. directional permission, only when that is separately accepted.
Missing evidence is never rendered as a negative market signal: without an accepted claim the view
says so, and no disposition is presented as a market call.

No forecast-quality claim and no directional permission is accepted today (Phase 4 INFEASIBLE; the
H2 hold), so states 3 and 4 are reachable only through the explicit registries below, which are
empty and change only by a governed acceptance. An acceptance names the probability type, the
methodology version and the timeframe, so it never outlives the model it was made for; and a
directional permission yields to any hard block (hard gates outrank everything shown).

DP-F, the honest DEGRADED: when the configured primary venue failed, so that another venue served
the data, the view's data state is DEGRADED, not OK. It failed when it was tried and refused for any
reason but the symbol, or when even its symbol listing could not be read (then it is never tried,
and the selection names that failure among its warnings). A primary that does not list the symbol
has not failed. The analysis's own data_quality and provider_state are untouched, so
radar_evidence.v1 and the AUTOMATED_RADAR path keep every value.

The view is built for every recorded analysis (a user's, the cadence's, a controlled smoke's) and
never for the isolated automation analysis or an OOS arm, which carry no decision_view key at all.

Its times are the target contract's (tc-v1, docs/TARGET_CONTRACT_V1.md): the reference is the last
closed candle, the horizon is close-anchored, and "In band" means the terminal close ends within
+/- the decision band (the round-trip cost) of the reference close.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any

from crypto_probability_engine.config.defaults import DEFAULT_PHASE1A, TIMEFRAME_SECONDS
from crypto_probability_engine.detail.decision_brief import (
    PROBABILITY_EXPLANATION,
    PROBABILITY_TYPE,
    REFERENCE_PROBABILITY_EXPLANATION,
    REFERENCE_PROBABILITY_TYPE,
)
from crypto_probability_engine.detail.frontend_display import evidence_gate_reason
from crypto_probability_engine.detail.gate_kinds import build_gate_view
from crypto_probability_engine.normalizers.bar_time import horizon_end

# v2: the view carries the one gate authority (`gates`, detail/gate_kinds.py) and, beside what its
# range means, what its percentages are (`range.explanation`). A required field makes a new
# version: a reader that knows only v1 does not know the gates are in the view.
SCHEMA_VERSION = "decision_view.v2"
# Governed acceptance registries, keyed "<probability_type>:<methodology_version>:<timeframe>".
# Empty: nothing is accepted. An entry alone does not make the screen agree with it: the UI defers
# its evidence-level copy to this view, but the backend's own data and copy must be made to agree
# with the acceptance in the same change: the live calibration state (a fixed baseline today); the
# brief, synthesis and scenario-plan copy; the calibration endpoint's item warning
# (api/calibration_endpoint.py _ITEM_WARNING); and runs reopened from history, which carry no view.
ACCEPTED_FORECAST_CLAIMS: frozenset[str] = frozenset()
ACCEPTED_DIRECTIONAL_PERMISSIONS: frozenset[str] = frozenset()
# Mandatory acceptance blockers (owner ruling RULING-RESIDUALS=A, 2026-10-07: DEFERRED, not
# accepted). Neither registry may hold an entry while any blocker remains, so no forecast-quality
# claim or directional permission can become reachable; tests/detail/test_decision_view.py
# enforces it. A blocker leaves this tuple only in the change that resolves it, under the owner's
# authorization. BACKEND_COPY (composition review, 2026-10-10) makes the registries' note above a
# blocker of its own: it was stated there and in STATE.md, and nothing enforced it.
ACCEPTANCE_BLOCKERS: tuple[str, ...] = (
    "BANNER: frontend/index.html's static banner says no timeframe's percentages are validated "
    "forecasts (the uncalibrated heuristic, or the descriptive reference on the named cells); its "
    "wording under an accepted claim is the owner's decision.",
    "RELIABILITY_LABEL: src/crypto_probability_engine/detail/decision_synthesis.py builds the "
    "#11 Calibration reliability actionability item and frontend/app.js renders it in "
    "renderActionabilityRow (the row 'Why reliability is insufficient' that an earlier text named "
    "is retired); under an accepted claim, that item must report measured reliability "
    "consistently with the decision view.",
    "RENDER_TEST: tests/frontend/test_accepted_state_rendering.py does not pin today's whole "
    "render, compare permission renders, or catch advisory wording on permission surfaces.",
    "BACKEND_COPY: src/crypto_probability_engine/api/calibration_endpoint.py's item warning, the "
    "live calibration state and the brief, synthesis and scenario-plan copy still describe an "
    "unaccepted early diagnostic or a descriptive reference, and a run reopened from history "
    "carries no view; the backend's "
    "own data and copy must agree with an acceptance in the same change.",
)

STATE_COPY = {
    "INVALID_OR_UNAVAILABLE_DATA": (
        "Data cannot support an assessment",
        "The market data for this analysis are unavailable or insufficient, so nothing here is an "
        "assessment of the market.",
    ),
    "NO_ACCEPTED_CLAIM": (
        "No accepted forecast",
        "No forecast-quality claim has been accepted for this model and timeframe. The "
        "percentages are uncalibrated reference context: not a forecast, not a market signal, and "
        "not a reason to act or to avoid acting.",
    ),
    "ACCEPTED_FORECAST_CLAIM": (
        "Accepted forecast-quality claim",
        "The percentages carry an accepted forecast-quality claim for this model and timeframe. "
        "They carry no directional permission.",
    ),
    "DIRECTIONAL_PERMISSION": (
        "Accepted forecast with directional permission",
        "The percentages carry an accepted forecast-quality claim and a separately accepted "
        "directional permission for this model and timeframe.",
    ),
}
# Under a real risk gate the view does not call the outcome "no reason to act or to avoid acting"
# (owner ruling D3, 2026-10-10): the gate framing says what the risk gate found.
NO_ACCEPTED_CLAIM_UNDER_A_RISK_GATE = (
    "No forecast-quality claim has been accepted for this model and timeframe. The percentages "
    "are uncalibrated reference context: not a forecast and not a market signal."
)
DATA_COPY = {
    "OK": "Live data.",
    "DEMO": "Demo data: not a live market view.",
    "DEGRADED": "Live data, degraded.",
    "UNAVAILABLE": "Data unavailable.",
}
RANGE_MEANING = (
    "In band: the close at the horizon ends within +/- the decision band of the reference close. "
    "Up: above it. Down: below it."
)
NOT_ASSESSED = (
    "Not assessed: the data cannot support an assessment, so no range or probability is shown."
)
COST_LABEL = (
    "Estimated round-trip cost (2 x taker fee + slippage) as a fraction of the notional traded; "
    "it is also the decision band around the reference close."
)
# When the execution model could estimate no slippage (no order book, or one the liquidity measure
# refuses), its round-trip cost is the two taker fees alone, and so is the decision band that cost
# sets. The view says so beside the cost (the re-review's minor 2). PROVISIONAL wording.
COST_FEES_ONLY = (
    "This cost is fees only, and so is the decision band it sets: slippage could not be "
    "estimated from the order book."
)
REASON_COPY = {
    "PRIMARY_VENUE_ABSENT": "The configured primary venue failed; another venue served this data.",
    "CROSS_PROVIDER_CONFLICT": "The venues disagree beyond tolerance; one venue served this data.",
    "PROVIDER_UNAVAILABLE": "No venue produced valid data for an assessment.",
    "EVIDENCE_VOID": "The inputs are not sufficient for an assessment.",
}


def build_decision_view(
    *,
    timeframe: str,
    methodology_version: str,
    snapshot: Any,
    data_quality: Mapping[str, Any],
    provider_state: Mapping[str, Any],
    quant_result: Mapping[str, Any],
    decision_brief: Mapping[str, Any],
    skill_evidence: Mapping[str, Any] | None,
    primary_venue: str | None,
    methodology: str = "HEURISTIC",
) -> dict[str, Any]:
    """The view of one analysis: a pure function of values the analysis already has."""

    gate = quant_result.get("gate_result") or {}
    hard_blocks = [str(block) for block in gate.get("hard_blocks") or []]
    data = _data_state(data_quality, provider_state, hard_blocks, primary_venue)
    is_reference = methodology == "DESCRIPTIVE_REFERENCE"
    claim_key = f"{decision_brief.get('probability_type')}:{methodology_version}:{timeframe}"
    if data["state"] == "UNAVAILABLE":
        state = "INVALID_OR_UNAVAILABLE_DATA"
    elif claim_key not in ACCEPTED_FORECAST_CLAIMS:
        state = "NO_ACCEPTED_CLAIM"
    elif claim_key in ACCEPTED_DIRECTIONAL_PERMISSIONS and not hard_blocks:
        state = "DIRECTIONAL_PERMISSION"
    else:
        state = "ACCEPTED_FORECAST_CLAIM"
    headline, detail = STATE_COPY[state]
    # The one gate authority (owner ruling AD1=A): every surface takes its gate framing from here.
    # The liquidity state says whether the liquidity gate measured anything (owner ruling G2).
    # The evidence gate's own entry carries the backend's reason for the verdict at hand, as the
    # older key reasons did (the exact-final review's minor m4): a sentence about the model.
    gates = build_gate_view(
        gate,
        liquidity=quant_result.get("liquidity_state"),
        state=state,
        evidence_detail=evidence_gate_reason(
            gate, skill_evidence, descriptive_reference=is_reference
        )[1],
        descriptive_reference=is_reference,
    )
    if state == "NO_ACCEPTED_CLAIM" and gates["risk_gate_active"]:
        detail = NO_ACCEPTED_CLAIM_UNDER_A_RISK_GATE
    horizon = (quant_result.get("probability_state") or {}).get("horizons", {}).get("H_primary", {})
    execution = quant_result.get("execution_realism") or {}
    hold = gate.get("directional_evidence_hold")
    evidence = skill_evidence if isinstance(skill_evidence, Mapping) else {}
    # Precedence 1: data that cannot support an assessment shows no range or probability at all.
    assessed = state != "INVALID_OR_UNAVAILABLE_DATA"
    # What the percentages are (the horizon in bars, a terminal outcome, not expected return): the
    # backend's own sentence, which only the older Probability section showed. It describes the
    # uncalibrated heuristic, so an accepted state, whose own sentence says what the percentages
    # carry, has none.
    heuristic = decision_brief.get("probability_type") == PROBABILITY_TYPE
    reference = decision_brief.get("probability_type") == REFERENCE_PROBABILITY_TYPE
    explained = state == "NO_ACCEPTED_CLAIM" and (heuristic or reference)
    return {
        "schema_version": SCHEMA_VERSION,
        "state": state,
        "headline": headline,
        "detail": detail,
        "accepted_claim": state in {"ACCEPTED_FORECAST_CLAIM", "DIRECTIONAL_PERMISSION"},
        "directional_permission": state == "DIRECTIONAL_PERMISSION",
        "data": data,
        "time": _time(snapshot, timeframe),
        "range": {
            "assessed": assessed,
            "decision_band_frac": _fraction(execution.get("round_trip_cost_frac")),
            "in_band_frac": _fraction(horizon.get("p_timeout_frac")) if assessed else None,
            "up_frac": _fraction(horizon.get("p_up_frac")) if assessed else None,
            "down_frac": _fraction(horizon.get("p_down_frac")) if assessed else None,
            "evidence_level": decision_brief.get("probability_type"),
            "meaning": RANGE_MEANING if assessed else NOT_ASSESSED,
            "explanation": (
                REFERENCE_PROBABILITY_EXPLANATION
                if explained and reference
                else PROBABILITY_EXPLANATION
                if explained
                else None
            ),
        },
        "cost": {
            "round_trip_cost_frac": _fraction(execution.get("round_trip_cost_frac")),
            "taker_fee_frac": _fraction(execution.get("taker_fee_frac")),
            "slippage_frac": _fraction(execution.get("slippage_frac")),
            "label": COST_LABEL,
            "caveat": cost_caveat(execution),
        },
        "evidence": {
            "model_readiness": decision_brief.get("model_readiness"),
            "calibration_status": None
            if is_reference
            else decision_brief.get("calibration_status"),
            "reliability_status": None
            if is_reference
            else decision_brief.get("reliability_status"),
            "skill_verdict": None
            if is_reference or _hold_active(hold)
            else evidence.get("verdict"),
            "resolved_outcomes": None if is_reference or _hold_active(hold) else evidence.get("n"),
            **({"skill_note": "NO_SCORED_COHORT_BY_DESIGN"} if is_reference else {}),
            "directional_evidence_hold": _hold_active(hold),
            "profitability_claim": False,
            "limitations": _limitations(state, _hold_active(hold), is_reference),
        },
        "gates": gates,
    }


def cost_caveat(execution: Any) -> str | None:
    """The sentence that a round-trip cost is fees only, when the execution state itself says so,
    else None. Read from that state's own facts and from nothing else: it reports that it could
    estimate no slippage (its status is DEGRADED), it counts none (its slippage is 0), and its
    cost is exactly its two taker fees. A state that does not hold all of that supports no such
    sentence: a live view and a saved run's view say nothing they cannot know."""

    if not isinstance(execution, Mapping) or execution.get("status") != "DEGRADED":
        return None
    cost = _fraction(execution.get("round_trip_cost_frac"))
    fee = _fraction(execution.get("taker_fee_frac"))
    slippage = _fraction(execution.get("slippage_frac"))
    if cost is None or fee is None or slippage != 0.0:
        return None
    return COST_FEES_ONLY if math.isclose(cost, 2.0 * fee, rel_tol=1e-9, abs_tol=1e-12) else None


def _data_state(
    data_quality: Mapping[str, Any],
    provider_state: Mapping[str, Any],
    hard_blocks: list[str],
    primary_venue: str | None,
) -> dict[str, Any]:
    is_live = data_quality.get("is_live_data") is True
    active = provider_state.get("active_provider")
    providers = provider_state.get("providers") or {}
    primary = providers.get(primary_venue) if primary_venue else None
    warnings = [str(item) for item in data_quality.get("warnings") or []]
    # Tried and failed; a primary that does not list the symbol has not failed.
    primary_failed = (
        isinstance(primary, Mapping)
        and primary.get("status") == "QUARANTINED"
        and not str(primary.get("quarantine_reason") or "").startswith("INVALID_SYMBOL")
    ) or (
        # Never tried, because even its symbol listing failed: the selection's own
        # "<venue>:<code>: ..." warning (adapters/symbol_universe.py) names it.
        primary_venue is not None
        and primary is None
        and any(item.startswith(f"{primary_venue}:") for item in warnings)
    )
    cross_provider = data_quality.get("cross_provider_state") or provider_state.get(
        "cross_provider_state"
    )
    reason: str | None = None
    if "PROVIDER_DEGRADED" in hard_blocks or provider_state.get("status") not in {"OK", "DEGRADED"}:
        state, reason = "UNAVAILABLE", "PROVIDER_UNAVAILABLE"
    elif "EPISTEMIC_VOID" in hard_blocks:
        state, reason = "UNAVAILABLE", "EVIDENCE_VOID"
    elif not is_live:
        state = "DEMO"
    elif cross_provider == "DATA_CONFLICT":
        state, reason = "DEGRADED", "CROSS_PROVIDER_CONFLICT"
    elif primary_failed and active not in {None, primary_venue, "cross_provider"}:
        state, reason = "DEGRADED", "PRIMARY_VENUE_ABSENT"
    else:
        state = "OK"
    return {
        "state": state,
        "reason": reason,
        "summary": " ".join([DATA_COPY[state], *([REASON_COPY[reason]] if reason else [])]),
        "venue": active,
        "primary_venue": primary_venue,
        "data_source": data_quality.get("data_source"),
        "is_live_data": is_live,
        "latest_candle_age_seconds": data_quality.get("latest_candle_age_seconds"),
    }


def _time(snapshot: Any, timeframe: str) -> dict[str, Any]:
    """The target contract's times (tc-v1): the last closed candle, and the close-anchored end."""

    horizon_bars = int(DEFAULT_PHASE1A.h_primary_bars)
    candles = tuple(getattr(snapshot, "candles", ()) or ())
    reference_close = _utc(getattr(candles[-1], "close_time_utc", None)) if candles else None
    horizon_end_utc = (
        horizon_end(reference_close, timeframe, horizon_bars)
        if isinstance(reference_close, datetime) and timeframe in TIMEFRAME_SECONDS
        else None
    )
    return {
        "as_of_utc": _iso(getattr(snapshot, "as_of_utc", None)),
        "reference_close_utc": _iso(reference_close),
        "horizon_end_utc": _iso(horizon_end_utc),
        "timeframe": timeframe,
        "horizon_bars": horizon_bars,
        "close_anchored": True,
    }


def _limitations(state: str, hold: bool, is_reference: bool = False) -> list[str]:
    # Accepted evidence shows its accepted state (owner ruling 2026-10-06); an accepted
    # directional permission stays explicitly non-advisory. Today's states read as before.
    accepted = state in {"ACCEPTED_FORECAST_CLAIM", "DIRECTIONAL_PERMISSION"}
    limitations = [
        "Accepted forecast-quality claim for this model and timeframe."
        if accepted
        else (
            "Historical-frequency reference — descriptive estimate, not validated."
            if is_reference
            else "Uncalibrated heuristic: its accuracy has not been established on "
            "resolved outcomes."
        ),
        "No profitability claim.",
    ]
    if not accepted:
        limitations.insert(0, "No forecast-quality claim is accepted for this model and timeframe.")
    if state == "DIRECTIONAL_PERMISSION":
        limitations.append(
            "The directional permission is not financial advice: it never tells you to trade."
        )
    if hold:
        limitations.append("Directional evidence is under review (the directional hold is active).")
    return limitations


def _hold_active(hold: Any) -> bool:
    """As the blocking-reason copy reads the hold (detail/frontend_display.py), so the view and the
    card never disagree on whether it applies."""

    return isinstance(hold, Mapping) and bool(hold.get("active"))


def _fraction(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return float(value)


def _utc(value: Any) -> datetime | None:
    """As the prediction row reads a time (api/analysis_service.py's _coerce_utc_datetime)."""

    if not isinstance(value, datetime):
        return None
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def _iso(value: Any) -> str | None:
    utc = _utc(value)
    return None if utc is None else utc.isoformat().replace("+00:00", "Z")
