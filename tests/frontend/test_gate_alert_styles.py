"""Alert styles of the gate result (owner rulings X1 and X2, the release-prep lane).

Colour is a signal too. The style of every pill and line that restates the gate result is ONE CSS
class, picked by app.js from the kinds the backend's gate view names (`decision_view.gates.kinds`;
`saved_run_view.gates.kinds` for a reopened run):

- gate-alert-risk     a risk gate with a measured finding (red);
- gate-alert-safety   a system or data gate and no risk gate (a dashed bar, the colour of what is
                      missing);
- gate-alert-neutral  everything else: the evidence gate alone, a liquidity gate whose stored
                      measurement a reopened run cannot read, no gate, no view. Never red or amber.

The board carries none of the three: it is red where a risk gate reports a finding, and nowhere
else (its bolt and its corner).

The goldens are text, so the class is pinned here: for every scenario of the whole-screen generator
and every surface, by rendering the real app.js and reading the classes off the elements. The
stylesheet's rules for the three classes are pinned too.
"""

from __future__ import annotations

import copy
import json
import os
import re
import subprocess

import fullscreen_goldens as goldens
import pytest

from crypto_probability_engine.detail import saved_run_view
from crypto_probability_engine.utils.sanitize import sanitize_for_export
from scripts.ux_comprehension import card
from tests.fixtures.market_data import FIXED_NOW

harness = goldens.harness
ROOT = harness.ROOT
NEUTRAL, RISK, SAFETY = "gate-alert-neutral", "gate-alert-risk", "gate-alert-safety"
# The class of every scenario, from the kinds its gate view names: risk wins over safety/data,
# which wins over the evidence gate.
EXPECTED = {
    "evidence_only": NEUTRAL,
    "risk_and_evidence": RISK,
    "wide_spread_and_evidence": RISK,
    "unusable_order_book_and_evidence": SAFETY,
    "missing_order_book_and_evidence_SYNTHETIC": SAFETY,
    "kill_switch_and_evidence_SYNTHETIC": SAFETY,
    "storage_OK": NEUTRAL,
    "storage_STATELESS": NEUTRAL,
    "storage_UNAVAILABLE": NEUTRAL,
    "risk_only_SYNTHETIC": RISK,
    "missing_order_book_only_SYNTHETIC": SAFETY,
    "system_only_SYNTHETIC": SAFETY,
    "first_check_blocks_SYNTHETIC": NEUTRAL,
    "accepted_claim_SYNTHETIC": NEUTRAL,
    "permission_SYNTHETIC": NEUTRAL,
}

# Every element that carries an alert class, on every surface: its alert class(es), its other
# classes (what it is) and the start of its text.
_COLLECT = """
(async () => {
  const collect = (node, out = []) => {
    for (const child of node.children || []) {
      if (!(child instanceof FakeElement)) continue;
      const classes = String(child.className || "").split(/\\s+/).filter(Boolean);
      const alert = classes.filter((name) => name.startsWith("gate-alert-"));
      const role = classes.filter((name) => !name.startsWith("gate-alert-")).join(" ");
      if (alert.length || role.includes("decision-badge") || role.includes("actionability-row ")) {
        out.push({ alert, role, text: child.textContent.slice(0, 48) });
      }
      collect(child, out);
    }
    return out;
  };
  const panel = async (payload, detail) => {
    calibrationDiagnosticsCache = null;
    calibrationDiagnosticsCachedAt = 0;
    showDetail(payload, detail);
    for (let tick = 0; tick < 5; tick += 1) await new Promise((done) => setTimeout(done, 0));
    return collect(detailPanel);
  };
  // What is red on the board: the bolt of a cell, its corner, the words of the coin's own line.
  const all = (node) => (node.children || []).filter((one) => one instanceof FakeElement)
    .flatMap((one) => [one, ...all(one)]);
  const reds = (band) => all(band).map((node) => String(node.className || ""))
    .filter((name) => /\\b(bolt|thin|alarm)\\b/.test(name)).sort();
  const out = {};
  for (const [name, payload] of Object.entries(cases)) {
    const band = showOnTheBoard(payload).band;
    out[name] = {
      board: collect(band),
      reds: reds(band),
      detail: await panel(payload, details[name]),
    };
  }
  for (const [name, item] of Object.entries(reopened)) {
    out[name] = { ...(out[name] || {}), history: await panel(item.row, item.detail) };
    out[name].marks = detailPanel.querySelectorAll(".mark").map((mark) => mark.className);
  }
  process.stdout.write(JSON.stringify(out), () => process.exit(0));
})();
"""


def styled(
    cases: dict[str, dict], reopened: dict[str, dict], details: dict[str, dict] | None = None
) -> dict[str, dict[str, list[dict]]]:
    """Scenario -> surface -> the styled elements of that screen, as the real app.js draws it.
    `details` is the detail each live case's panel is given (the route's own, unless given)."""

    script = "\n".join(
        [
            goldens.frozen_clock(FIXED_NOW),
            harness._DOM_STAND_IN,
            (ROOT / "frontend" / "app.js").read_text(encoding="utf-8"),
            f"const cases = {goldens._js(cases)};",
            f"const details = {goldens._js(details or goldens.live_details(cases))};",
            f"const reopened = {goldens._js(reopened)};",
            _COLLECT,
        ]
    )
    done = subprocess.run(  # noqa: S603 - node on a script built here, read on stdin
        [harness.NODE, "-"],
        input=script,
        capture_output=True,
        encoding="utf-8",
        env={**os.environ, "TZ": "UTC"},
        timeout=120,
        check=True,
    )
    return json.loads(done.stdout)


@pytest.fixture(scope="module", params=["legacy", "current"])
def cases(request) -> dict[str, dict]:
    payloads = goldens.build_cases()
    if request.param == "legacy":
        return {name: harness._without(p, "first_screen") for name, p in payloads.items()}
    return payloads


@pytest.fixture(scope="module")
def reopened(cases: dict[str, dict]) -> dict[str, dict]:
    return goldens.build_reopened(cases)


@pytest.fixture(scope="module")
def drawn(cases: dict[str, dict], reopened: dict[str, dict]) -> dict[str, dict[str, list[dict]]]:
    return styled(cases, reopened)


def _class_from_kinds(kinds: list[str]) -> str:
    if "RISK" in kinds:
        return RISK
    return SAFETY if "SYSTEM_OR_DATA" in kinds else NEUTRAL


def test_every_scenario_of_the_generator_has_its_class_here(cases: dict, reopened: dict) -> None:
    assert set(EXPECTED) == set(goldens.SCENARIOS) == set(cases)
    for name, payload in cases.items():
        kinds = payload["decision_view"]["gates"]["kinds"]
        assert EXPECTED[name] == _class_from_kinds(kinds), (name, kinds)
        if name in reopened:
            saved = reopened[name]["detail"]["saved_run_view"]["gates"]["kinds"]
            assert _class_from_kinds(saved) == EXPECTED[name], (name, saved)
    # Each of the three classes is the class of a scenario that can occur today.
    today = {EXPECTED[name] for name in EXPECTED if not name.endswith("_SYNTHETIC")}
    assert today == {NEUTRAL, RISK, SAFETY}


@pytest.mark.parametrize("name", list(EXPECTED))
def test_the_alert_class_of_every_surface_is_the_backends_kind(
    cases: dict, drawn: dict, name: str
) -> None:
    """Owner ruling X2, pinned per scenario and surface. Every element that restates the gate
    result carries exactly one alert class, and it is the scenario's: the gate summary and its
    framing, and in the technical part every check of the stack that blocks, with its pill.
    Nothing else is restyled: a check that passes, warns or informs keeps its own style."""

    expected = EXPECTED[name]
    surfaces = dict(drawn[name])
    reds, marks = surfaces.pop("reds"), surfaces.pop("marks", None)
    assert bool(reds) is (expected == RISK), f"{name}: red on the board only for a finding"
    assert set(surfaces) == {"board", "detail"} | (
        {"history"} if name in goldens.HISTORY else set()
    )
    assert surfaces.pop("board") == [], "the board says it in words, a bolt and a corner"
    for surface, elements in surfaces.items():
        carrying = [element for element in elements if element["alert"]]
        assert carrying, (name, surface)
        for element in carrying:
            assert element["alert"] == [expected], (name, surface, element)
        roles = [element["role"] for element in carrying]
        if surface == "history":
            # The summary, in the technical part. What a record opens on carries no bar: each gate
            # has the sign of its kind, red for a finding and for nothing else.
            assert roles == ["decision-gates"], name
            assert marks and ("mark on" in marks) is (expected == RISK), (name, marks)
            continue
        # The summary and its framing are one group: both, once, with the same class.
        assert roles.count("decision-gates") == 1, (name, surface)
        assert roles.count("decision-gate-framing") == 1, (name, surface)
        at = roles.index("decision-gates")
        assert roles[at + 1] == "decision-gate-framing", "directly under it"
    # The detail's stack: every check that blocks, and only those.
    rows = [e for e in surfaces["detail"] if e["role"].startswith("actionability-row ")]
    assert len(rows) == 11, f"{name}: the stack's eleven checks"
    for row in rows:
        blocks = row["role"] == "actionability-row actionability-block"
        assert row["alert"] == ([expected] if blocks else []), (name, row)
    badges = [e for e in surfaces["detail"] if e["role"].startswith("decision-badge ")]
    for badge in badges:
        blocks = badge["role"] == "decision-badge decision-badge-block"
        assert badge["alert"] == ([expected] if blocks else []), (name, badge)
        assert (badge["text"] == "BLOCK") is blocks, badge
    assert any(row["alert"] for row in rows) is (name != "permission_SYNTHETIC"), name


def test_a_screen_with_nothing_to_read_is_neutral_and_never_the_risk_style(
    cases: dict, reopened: dict
) -> None:
    """An analysis without a view, a reopened run whose gate result cannot be read, and a
    reopened run whose liquidity gate has no readable measurement get the neutral style. A view
    of an unknown version is not read either. None of them is ever drawn in the risk style."""

    base = cases["risk_and_evidence"]
    no_view = {key: value for key, value in base.items() if key != "decision_view"}
    other_version = copy.deepcopy(base)
    other_version["decision_view"]["gates"]["schema_version"] = "gate_view.v2"

    def stored(scenario: str, change) -> dict:
        detail = sanitize_for_export(copy.deepcopy(cases[scenario]["detail_view"]))
        change(detail)
        return {
            "row": reopened[scenario]["row"],
            "detail": saved_run_view.attach_saved_run_view(detail),
        }

    def liquidity_gate_without_its_state(detail: dict) -> None:
        detail["invalidation_detail"]["hard_blocks"] = [
            "LIQUIDITY_NOT_VIABLE",
            "SKILL_NOT_DEMONSTRATED",
        ]
        detail["liquidity_execution_detail"].pop("liquidity_state")

    damaged = {
        "gate_empty": stored("risk_and_evidence", lambda d: d.update(invalidation_detail={})),
        "liquidity_not_readable": stored("evidence_only", liquidity_gate_without_its_state),
    }
    # (The two live payloads' panels are given no detail: with one, a payload without a view
    # would be drawn as a reopened run, from its saved view. No such screen is served.)
    live = {"no_view": no_view, "other_version": other_version}
    drawn = styled(live, damaged, details={name: {"run_id": "x"} for name in live})
    for name in ("no_view", "other_version"):
        for surface in ("board", "detail"):
            elements = drawn[name][surface]
            alerts = {tuple(element["alert"]) for element in elements if element["alert"]}
            assert alerts <= {(NEUTRAL,)}, (name, surface, alerts)
        blocking = [
            e for e in drawn[name]["detail"] if e["role"] == "actionability-row actionability-block"
        ]
        assert blocking and all(e["alert"] == [NEUTRAL] for e in blocking), name
    # A gate result that cannot be read has no summary to style: the backend's note stands in its
    # place, and it alone carries a class, the neutral one (the release-prep review's minor M-4:
    # it was drawn amber). Drawn with the amber warning class, or the risk one, it fails here.
    note = [e for e in drawn["gate_empty"]["history"] if e["alert"]]
    assert note == [
        {
            "alert": [NEUTRAL],
            "role": "decision-gate-note",
            "text": saved_run_view.GATES_NOT_READABLE[:48],
        }
    ]
    unreadable = damaged["liquidity_not_readable"]["detail"]["saved_run_view"]["gates"]
    assert unreadable["kinds"] == ["EVIDENCE", "NOT_READABLE"]
    alerts = [e["alert"] for e in drawn["liquidity_not_readable"]["history"] if e["alert"]]
    assert alerts == [[NEUTRAL]], "the summary, neutral"
    assert drawn["liquidity_not_readable"]["marks"] == ["mark miss", "mark"], "no finding"
    assert drawn["gate_empty"]["marks"] == []


def test_the_class_is_read_from_the_kinds_and_risk_wins_over_safety_over_evidence() -> None:
    """Owner ruling X2: "more than one kind: risk wins over safety/data, which wins over
    evidence". The function itself, cut out of app.js and asked about every combination; a gate
    view of a version this script does not know, or one that is no gate view, is neutral."""

    source = (ROOT / "frontend" / "app.js").read_text(encoding="utf-8")
    code = "\n".join(
        card._extract(source, name) for name in ("GATE_ALERT_CLASSES", "gateView", "gateAlertClass")
    )
    asked = {
        "evidence": ["EVIDENCE"],
        "none": [],
        "not_readable": ["EVIDENCE", "NOT_READABLE"],
        "risk": ["RISK"],
        "risk_and_evidence": ["EVIDENCE", "RISK"],
        "safety": ["SYSTEM_OR_DATA"],
        "safety_and_evidence": ["EVIDENCE", "SYSTEM_OR_DATA"],
        "risk_and_safety": ["RISK", "SYSTEM_OR_DATA"],
        "all_three": ["EVIDENCE", "RISK", "SYSTEM_OR_DATA"],
        "risk_and_not_readable": ["NOT_READABLE", "RISK"],
        "an_unknown_kind": ["SOMETHING_NEW"],
    }
    views = {
        name: {"schema_version": "gate_view.v1", "kinds": kinds} for name, kinds in asked.items()
    }
    views["another_version"] = {"schema_version": "gate_view.v2", "kinds": ["RISK"]}
    views["no_version"] = {"kinds": ["RISK"]}
    views["kinds_not_a_list"] = {"schema_version": "gate_view.v1", "kinds": "RISK"}
    views["nothing"] = None
    script = (
        f"{code}\nconst views = {json.dumps(views)};\n"
        "const out = Object.fromEntries(Object.entries(views).map(([n, v]) => "
        "[n, gateAlertClass(v)]));\nprocess.stdout.write(JSON.stringify(out));"
    )
    done = subprocess.run(  # noqa: S603 - node on a script built here, read on stdin
        [harness.NODE, "-"],
        input=script,
        capture_output=True,
        encoding="utf-8",
        timeout=60,
        check=True,
    )
    assert json.loads(done.stdout) == {
        "evidence": NEUTRAL,
        "none": NEUTRAL,
        "not_readable": NEUTRAL,
        "risk": RISK,
        "risk_and_evidence": RISK,
        "safety": SAFETY,
        "safety_and_evidence": SAFETY,
        "risk_and_safety": RISK,
        "all_three": RISK,
        "risk_and_not_readable": RISK,
        "an_unknown_kind": NEUTRAL,
        "another_version": NEUTRAL,
        "no_version": NEUTRAL,
        "kinds_not_a_list": NEUTRAL,
        "nothing": NEUTRAL,
    }


def test_a_risk_gate_beside_a_system_gate_is_drawn_in_the_risk_style(reopened: dict) -> None:
    """The same precedence on real screens: a measured tail-risk breach beside the kill switch
    (SYNTHETIC), and beside an order book the measure refuses (reachable today)."""

    both = {
        "tail_and_kill_SYNTHETIC": goldens._analysis(tail=True, kill=True),
        "tail_and_unusable_book": goldens._analysis(tail=True, book="unusable"),
    }
    for payload in both.values():
        assert payload["decision_view"]["gates"]["kinds"] == ["EVIDENCE", "RISK", "SYSTEM_OR_DATA"]
    for name, payload in list(both.items()):
        both[name + "_legacy"] = harness._without(payload, "first_screen")
    drawn = styled(both, {})
    for name, surfaces in drawn.items():
        assert surfaces["board"] == [] and "bolt" in surfaces["reds"], name
        alerts = {tuple(one["alert"]) for one in surfaces["detail"] if one["alert"]}
        assert alerts == {(RISK,)}, (name, alerts)


def _rules(css: str) -> dict[str, str]:
    """Selector -> declarations, for the plain rules of the stylesheet (media blocks apart)."""

    rules: dict[str, str] = {}
    for selectors, body in re.findall(
        r"([^{}]+)\{([^{}]*)\}", re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    ):
        for selector in selectors.split(","):
            name = " ".join(selector.split())
            rules[name] = rules.get(name, "") + " ".join(body.split())
    return rules


def test_the_neutral_style_is_neutral_and_the_three_differ_without_colour() -> None:
    """Red is a warning the server reports, amber what is missing: the neutral style has neither.
    The three are told apart by their bar alone (thick, dashed, thin), so no reader depends on
    telling hues apart. No rule adds a word, hides a line or moves one."""

    css = (ROOT / "frontend" / "styles.css").read_text(encoding="utf-8")
    rules = _rules(css)
    assert "border-left: 6px solid var(--red);" in rules[f".{RISK}"]
    assert "border-left: 3px dashed var(--amber);" in rules[f".{SAFETY}"]
    assert "border-left: 3px solid #57406f;" in rules[f".{NEUTRAL}"]
    for selector, body in rules.items():
        if "gate-alert-" not in selector and "decision-" not in selector:
            continue
        for forbidden in ("content:", "display: none", "visibility:", "order:", "opacity"):
            assert forbidden not in body.replace("border:", ""), (selector, forbidden)
        if NEUTRAL in selector:
            assert not re.search(r"--red|--amber|--yellow|--cyan", body), selector
    root = rules[":root"]
    colours = dict(re.findall(r"--([a-z]+): (#[0-9a-f]{6});", root))
    assert len({colours[name] for name in ("red", "amber", "yellow", "cyan", "text")}) == 5
    assert "color-scheme: dark;" in root
    # Nothing in the sheet is green: a green word was read as "this coin is good".
    greens = [
        colour
        for colour in re.findall(r"#([0-9a-f]{6})\b", css)
        if int(colour[2:4], 16) > max(int(colour[:2], 16), int(colour[4:], 16)) + 40
    ]
    assert greens == []


def test_the_lines_of_the_gate_result_have_a_class_each() -> None:
    """Owner ruling X1: the view's headline, its sentence, the gate summary, the framing and the
    gate list never run together as one block of same-weight text."""

    js = (ROOT / "frontend" / "app.js").read_text(encoding="utf-8")
    rules = _rules((ROOT / "frontend" / "styles.css").read_text(encoding="utf-8"))
    assert "font-weight: 700;" in rules[".decision-headline"]
    assert "gap: 8px;" in rules[".detail-section"], "every line is a paragraph of its own"
    assert "list-style: disc;" in rules[".detail-list"]
    assert "overflow-wrap: anywhere;" in rules[".fold"], "nothing overflows"
    assert "`decision-gates ${alert}`" in js and "`decision-gate-framing ${alert}`" in js
    assert 'list.classList.add("decision-gate-list");' in js
    assert 'textBlock("p", view.headline, "decision-headline"),' in js
    assert 'textBlock("p", view.detail, "decision-detail"),' in js
