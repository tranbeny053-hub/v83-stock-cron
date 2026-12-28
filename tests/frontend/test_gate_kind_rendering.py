"""Owner ruling CLASS-B-4=A (2026-10-10), on the screens a user reads.

The real app.js renders real analyses the backend built (the harness of
test_accepted_state_rendering.py): today's ordinary one, where only the evidence gate is active;
one with a real risk gate (a tail-risk breach); and one with the kill switch. On every surface:
- the evidence gate is never shown as elevated risk (plan §14.1: missing evidence must never render
  as a negative market signal), and a real risk gate is shown as one;
- the two cannot be confused on either card;
- both cards carry the view's own sentence under its headline;
- every gate token is what it was.
"""

from __future__ import annotations

import copy
import json
import re
import subprocess
from typing import Any

import pytest
import test_accepted_state_rendering as harness

from crypto_probability_engine.detail import decision_view
from crypto_probability_engine.detail.decision_view import STATE_COPY
from crypto_probability_engine.quant import pipeline

SURFACES = ("matrix", "overview", "detail")
EVIDENCE_SENTENCE = (
    "Evidence gate: directional skill is not established for this model and timeframe. No risk "
    "gate is active."
)
RISK_SENTENCE = (
    "A risk gate is active: Extreme-move risk is too high. The evidence gate is active too: "
    "directional skill is not established for this model and timeframe."
)
KILL_SENTENCE = (
    "A system or data gate is active: Safety shutdown is active. The evidence gate is active "
    "too: directional skill is not established for this model and timeframe."
)
ELEVATED_RISK_WORDS = re.compile(r"elevated[- ]risk", re.IGNORECASE)
NOT_A_RISK_FINDING = "not forced by a risk gate"


def _with_a_tail_risk_breach() -> dict:
    real = pipeline.compute_tail_cvar

    def breached(candles: Any, *, timeframe: str) -> dict:
        state = real(candles, timeframe=timeframe)
        return {**state, "cvar_loss": float(state["cvar_breach_threshold"]) * 2}

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(pipeline, "compute_tail_cvar", breached)
        return harness._analysis("1H")


def _with_the_kill_switch() -> dict:
    flags = {**pipeline.global_risk_state(), "kill_switch": True}
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(pipeline, "global_risk_state", lambda: dict(flags))
        return harness._analysis("1H")


def _not_assessed(payload: dict) -> dict:
    """SYNTHETIC: the view's invalid-data state, which no analysis reaches today (invalid data
    ends in an error). Only the view differs from the ordinary analysis."""

    synthetic = copy.deepcopy(payload)
    view = synthetic["decision_view"]
    headline, sentence = STATE_COPY["INVALID_OR_UNAVAILABLE_DATA"]
    view.update(state="INVALID_OR_UNAVAILABLE_DATA", headline=headline, detail=sentence)
    view["range"].update(
        assessed=False,
        in_band_frac=None,
        up_frac=None,
        down_frac=None,
        meaning=decision_view.NOT_ASSESSED,
    )
    return synthetic


@pytest.fixture(scope="module")
def cases() -> dict[str, dict]:
    # Exercise the English gate renderer for responses predating first-screen.v1.
    evidence = harness._without(harness._analysis("1H"), "first_screen")
    return {
        "evidence": evidence,
        "risk": harness._without(_with_a_tail_risk_breach(), "first_screen"),
        "kill": harness._without(_with_the_kill_switch(), "first_screen"),
        "not_assessed": _not_assessed(evidence),
    }


@pytest.fixture(scope="module")
def rendered(cases: dict[str, dict]) -> dict[str, dict[str, list[str]]]:
    assert harness.NODE is not None, "node is required to run the real app.js"
    script = "\n".join(
        [
            harness._DOM_STAND_IN,
            (harness.ROOT / "frontend" / "app.js").read_text(encoding="utf-8"),
            f"const cases = {json.dumps(cases, default=str)};",
            f"const diagnostics = {json.dumps(harness._diagnostics())};",
            harness._RENDER,
        ]
    )
    done = subprocess.run(  # noqa: S603 - node on a script built here
        [harness.NODE, "-"],
        input=script,
        capture_output=True,
        encoding="utf-8",
        check=True,
        timeout=60,
    )
    return json.loads(done.stdout)["texts"]


def test_the_analyses_are_the_gates_they_claim_and_every_token_is_unchanged(
    cases: dict[str, dict],
) -> None:
    expected = {
        "evidence": ("NO_TRADE", ["SKILL_NOT_DEMONSTRATED"], False),
        "risk": ("NO_TRADE", ["TAIL_RISK_BREACH", "SKILL_NOT_DEMONSTRATED"], True),
        "kill": ("ABORT", ["KILL_SWITCH", "SKILL_NOT_DEMONSTRATED"], False),
    }
    for name, (action, blocks, risk_guard) in expected.items():
        payload = cases[name]
        gate = payload["gate_result"]
        assert gate["action"] == action, name
        assert gate["hard_blocks"] == blocks, name
        assert gate["risk_guard_applied"] is risk_guard, name
        assert gate["skill_guard_applied"] is True, name
        assert gate["forced_score_disposition"] == "ELEVATED_RISK_AVOID", name
        assert payload["score_stack"]["disposition"] == "ELEVATED_RISK_AVOID", name
        assert payload["decision_synthesis"]["decision_synthesis"]["label"] == "NO_TRADE", name
        assert payload["frontend_display"]["disposition"] == action, name
        assert payload["decision_view"]["state"] == "NO_ACCEPTED_CLAIM", name
    assert decision_view.ACCEPTED_FORECAST_CLAIMS == frozenset()
    assert decision_view.ACCEPTED_DIRECTIONAL_PERMISSIONS == frozenset()
    assert len(decision_view.ACCEPTANCE_BLOCKERS) == 4


def test_the_evidence_gate_is_never_shown_as_elevated_risk(cases: dict, rendered: dict) -> None:
    """On no surface, and nowhere is the forced token shown at all: the older sections that
    printed it are retired. The backend's own sentences still carry it in the payload, with the
    note that no risk gate forced it."""

    for surface in SURFACES:
        for text in rendered["evidence"][surface]:
            if ELEVATED_RISK_WORDS.search(text):
                raise AssertionError(f"{surface}: {text}")
            assert "ELEVATED_RISK_AVOID" not in text, f"{surface}: {text}"
    payload = cases["evidence"]
    plan = payload["decision_synthesis"]["trade_plan_skeleton"]
    assert plan["disabled_reason"] == EVIDENCE_SENTENCE
    assert payload["decision_brief"]["state_summary"].endswith(
        "backend disposition is ELEVATED_RISK_AVOID (not forced by a risk gate)."
    )


def test_a_real_risk_gate_is_shown_as_one(cases: dict, rendered: dict) -> None:
    payload = cases["risk"]
    plan = payload["decision_synthesis"]["trade_plan_skeleton"]
    assert plan["disabled_reason"] == "The elevated-risk disposition disables scenario planning."
    assert payload["decision_brief"]["state_summary"].endswith(
        "backend disposition is ELEVATED_RISK_AVOID."
    )
    for surface in SURFACES:
        texts = rendered["risk"][surface]
        assert RISK_SENTENCE in texts, surface
        assert not any(NOT_A_RISK_FINDING in text for text in texts), surface
        assert not any("No risk gate is active" in text for text in texts), surface
        # The retired sections' own sentence about the plan is on no screen either.
        assert plan["disabled_reason"] not in texts, surface


@pytest.mark.parametrize(
    ("name", "sentence"),
    [("evidence", EVIDENCE_SENTENCE), ("risk", RISK_SENTENCE), ("kill", KILL_SENTENCE)],
)
def test_each_card_says_which_kind_of_gate_blocks_with_its_framing_directly_under_it(
    cases: dict, rendered: dict, name: str, sentence: str
) -> None:
    """Review finding D1: the gate summary sat in the timeframe card's banner, away from its
    framing. It now sits in the view, on both cards as in the detail panel, and the framing is
    the line under it. The banner names the check that blocks."""

    framing = cases[name]["decision_view"]["gates"]["framing"]
    assert cases[name]["decision_view"]["gates"]["summary"] == sentence
    for surface in SURFACES:
        texts = rendered[name][surface]
        assert texts[texts.index(sentence) + 1] == framing, (name, surface)
        assert texts.count(framing) == 1, (name, surface)
    for surface in ("matrix", "overview"):
        assert rendered[name][surface].count(sentence) == 1, (name, surface)
    assert rendered[name]["matrix"][:2] == ["BLOCK", "Hard gates"]


def test_missing_evidence_and_a_real_block_cannot_be_confused_on_either_card(
    rendered: dict,
) -> None:
    for surface in ("matrix", "overview"):
        cards = {name: tuple(rendered[name][surface]) for name in ("evidence", "risk", "kill")}
        assert len(set(cards.values())) == 3, surface
        assert EVIDENCE_SENTENCE in cards["evidence"], surface
        assert RISK_SENTENCE in cards["risk"] and KILL_SENTENCE in cards["kill"], surface
        assert not any("No risk gate is active" in text for text in cards["risk"]), surface


@pytest.mark.parametrize("surface", ["matrix", "overview"])
def test_both_cards_carry_the_views_sentence_under_its_headline(
    rendered: dict, surface: str
) -> None:
    headline, sentence = STATE_COPY["NO_ACCEPTED_CLAIM"]
    assert "not a reason to act or to avoid acting" in sentence
    under_risk = decision_view.NO_ACCEPTED_CLAIM_UNDER_A_RISK_GATE
    assert "act or to avoid acting" not in under_risk
    for name in ("evidence", "risk", "kill"):
        expected = under_risk if name == "risk" else sentence
        texts = rendered[name][surface]
        assert texts[texts.index(headline) + 1] == expected, (name, surface)
        assert texts.count(expected) == 1, (name, surface)


def test_no_directional_reading_is_shown_where_the_view_assesses_nothing(rendered: dict) -> None:
    heat = "Signal heat (not risk)"
    for surface in ("matrix", "overview"):
        assert heat in rendered["evidence"][surface], surface
        assert heat not in rendered["not_assessed"][surface], surface
    interpretation = harness._between(
        rendered["evidence"]["detail"], "Probability interpretation", "Timeframe role"
    )
    assert (
        "UP_LEAN" in interpretation
        or "DOWN_LEAN" in interpretation
        or ("BALANCED" in interpretation)
    )
    withheld = harness._between(
        rendered["not_assessed"]["detail"], "Probability interpretation", "Timeframe role"
    )
    for reading in ("UP_LEAN", "DOWN_LEAN", "BALANCED"):
        assert reading not in withheld, reading
    assert not any("heuristic probability" in text for text in withheld)
