"""Run the live risk line and its containing detail panel in the full app DOM harness."""

import json
import subprocess

import pytest
import test_accepted_state_rendering as harness

from crypto_probability_engine.detail import risk_line
from tests.fixtures.market_data import make_snapshot

APP = (harness.ROOT / "frontend" / "app.js").read_text(encoding="utf-8")
DISPLAY = {
    "title": "  marker title  ",
    "line": "  <em>marker loss</em> & more  ",
    "caveat_line": "marker caveat",
    "honesty_line": "marker honesty",
    "validation_line": "marker validation",
}

_SCRIPT = """
const sample = {schema: "risk-line.v1", status: "AVAILABLE", display: markerDisplay};
const shortDisplay = {title: markerDisplay.title, line: markerDisplay.line};
function drawRisk(value) {
  const block = renderRiskLine(value);
  return block && block.children.map(child => [child.tagName, child.textContent, child.className]);
}
function riskPanel(extra) {
  const payload = {decision_synthesis: {model_quality_summary: {}}, ...extra};
  renderStructuredDetail(payload, payload.detail_view);
  return detailPanel.children.filter(child => child.tagName === "SECTION")
    .map(child => child.children[0].textContent);
}
const invalid = [
  undefined, null, "string", [], {...sample, schema: "risk-line.v2"},
  {...sample, display: {...shortDisplay, title: "  "}},
  {...sample, display: {...shortDisplay, line: "  "}},
  {schema: sample.schema},
];
const changed = {loss_frac: 0.99, loss_pct_1dp: "99.0", status: "UNAVAILABLE", reason: "marker"};
console.log(JSON.stringify({
  available: drawRisk(sample),
  unavailable: drawRisk({...sample, status: "UNAVAILABLE", display: shortDisplay}),
  skipped: drawRisk({...sample, display: {...shortDisplay, caveat_line: " ", honesty_line: 4}}),
  invalid: invalid.map(drawRisk),
  variants: Object.entries(changed).map(([key, value]) => drawRisk({...sample, [key]: value})),
  live: riskPanel({risk_line: sample}),
  absent: riskPanel({}),
  nested: riskPanel({detail_view: {risk_line: sample}}),
}));
"""


@pytest.fixture(scope="module")
def rendered():
    assert harness.NODE
    script = "\n".join(
        [harness._DOM_STAND_IN, APP, f"const markerDisplay = {json.dumps(DISPLAY)};", _SCRIPT]
    )
    result = subprocess.run(  # noqa: S603 - local app and DOM harness
        [harness.NODE, "-"], input=script, text=True, capture_output=True, timeout=30, check=False
    )
    assert result.returncode == 0, result.stderr[-2000:]
    return json.loads(result.stdout)


def test_available_preserves_literal_markup_spacing_and_classes(rendered):
    assert rendered["available"] == [
        ["H3", DISPLAY["title"], ""],
        ["P", DISPLAY["line"], ""],
        ["P", DISPLAY["caveat_line"], "muted"],
        ["P", DISPLAY["honesty_line"], "muted"],
        ["P", DISPLAY["validation_line"], "muted not-validated"],
    ]


def test_unavailable_and_invalid_optional_lines(rendered):
    assert (
        rendered["unavailable"]
        == rendered["skipped"]
        == [
            ["H3", DISPLAY["title"], ""],
            ["P", DISPLAY["line"], ""],
        ]
    )


def test_invalid_blocks_return_null(rendered):
    assert rendered["invalid"] == [None] * 8


def test_non_display_fields_have_no_effect(rendered):
    assert rendered["variants"] == [rendered["available"]] * 4


def test_only_top_level_block_follows_checks(rendered):
    baseline = rendered["absent"]
    index = baseline.index("Decision") + 1
    assert baseline[index] == "Model Quality"
    assert DISPLAY["title"] not in baseline
    assert rendered["nested"] == baseline
    assert rendered["live"] == [*baseline[:index], DISPLAY["title"], *baseline[index:]]


def test_backend_copy_stays_out_of_app():
    available = risk_line.build_risk_line(
        snapshot=make_snapshot(provider="binance", count=1000),
        base_asset="BTC",
        epistemic_action="ALLOW",
        is_live_data=True,
    )
    assert available["status"] == "AVAILABLE"
    blocks = [available]
    blocks.extend(risk_line.unavailable_risk_line(key) for key in risk_line._UNAVAILABLE_LINES)
    for block in blocks:
        for text in block["display"].values():
            assert text not in APP
