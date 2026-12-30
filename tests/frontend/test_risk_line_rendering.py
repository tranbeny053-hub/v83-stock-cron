"""The 24-hour loss line (risk_line.py) as the page draws it, under Node on the DOM stand-in."""

import json
import subprocess

import pytest
import test_accepted_state_rendering as harness

from crypto_probability_engine.detail import risk_line
from tests.fixtures.market_data import make_snapshot

APP = (harness.ROOT / "frontend" / "app.js").read_text(encoding="utf-8")
DISPLAY = {
    "title": "marker title",
    "figure": "12,3%",
    "line": "  <em>marker loss</em> & more  ",
    "caveat_line": "marker caveat",
    "honesty_line": "marker honesty",
    "validation_line": "marker validation",
}
# The page's own, under the backend's sentence, wherever that one belongs to a figure.
RADAR_LINE = (
    "Nếu là coin Radar vừa nêu, ngày như vậy có thể đến thường xuyên hơn (đếm trên giá cũ)."
)
NONE = [["H4", "24 giờ tới", ""], ["P", "Lần phân tích này không có số cho 24 giờ tới.", ""]]

_SCRIPT = """
const sample = {schema: "risk-line.v1", status: "AVAILABLE", display: markerDisplay};
const only = (...keys) => Object.fromEntries(keys.map((key) => [key, markerDisplay[key]]));
function drawRisk(risk) {
  const payload = {risk_line: risk};
  board = {bands: new Map([["AA", {cells: new Map([["4H", {tile: tileOf(payload)}]])}]])};
  return lossPart("AA", "4H", payload).children
    .map((child) => [child.tagName, child.textContent, child.className]);
}
const {figure, ...withoutFigure} = markerDisplay;
const {validation_line, ...withoutLabel} = markerDisplay;
const none = [
  undefined, null, "string", [], {schema: sample.schema}, {...sample, display: null},
  {...sample, display: withoutFigure}, {...sample, display: withoutLabel},
  {...sample, status: "SOMETHING_NEW"}, {...sample, status: "UNAVAILABLE", display: only("title")},
];
const changed = {loss_frac: 0.99, loss_pct_1dp: "99.0", reason: "marker"};
console.log(JSON.stringify({
  available: drawRisk(sample),
  unavailable: drawRisk({...sample, status: "UNAVAILABLE", display: only("title", "line")}),
  quiet: drawRisk({...sample, display: {...markerDisplay, caveat_line: " ", honesty_line: 4}}),
  none: none.map(drawRisk),
  variants: Object.entries(changed).map(([key, value]) => drawRisk({...sample, [key]: value})),
  nested: drawRisk({detail_view: {risk_line: sample}}),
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


def test_the_whole_line_is_shown_as_it_was_sent(rendered):
    assert rendered["available"] == [
        ["H4", DISPLAY["title"], ""],
        ["B", f"Hơn {DISPLAY['figure']}", "figure"],
        ["P", DISPLAY["line"], ""],
        ["P", RADAR_LINE, ""],
        ["P", DISPLAY["caveat_line"], "aside"],
        ["P", DISPLAY["honesty_line"], "aside"],
        ["P", DISPLAY["validation_line"], "seal"],
    ]


def test_no_figure_is_the_backends_sentence_and_a_blank_line_is_none(rendered):
    assert rendered["unavailable"] == [
        ["H4", DISPLAY["title"], ""],
        ["P", DISPLAY["line"], ""],
    ]
    assert rendered["quiet"] == [*rendered["available"][:4], rendered["available"][-1]]


def test_a_line_that_cannot_be_read_shows_no_figure(rendered):
    assert rendered["none"] == [NONE] * 10
    assert rendered["nested"] == NONE, "only the analysis's own field counts"


def test_the_measured_fractions_are_never_worked_with(rendered):
    assert rendered["variants"] == [rendered["available"]] * 3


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
    # One sentence stands on the page itself as well: the label of every figure, whole, under the
    # board, because beside a coin there is only its first half.
    label = available["display"]["validation_line"]
    code = "\n".join(line for line in APP.splitlines() if not line.lstrip().startswith("//"))
    assert code.count(label) == 1 and "legend" in code[: code.index(label)][-600:]
    for block in blocks:
        for text in block["display"].values():
            assert text == label or text not in code, text
