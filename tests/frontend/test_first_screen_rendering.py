"""Exercise both cards and live Detail with real human responses in the full app DOM."""

import json
import subprocess

import pytest
import test_accepted_state_rendering as harness

from tests.api.test_lean_reference_wiring import _analyze, _setup

SUMMARY = "Thông tin khác (giờ, chi phí, bằng chứng)"
SAVE = "Lưu kết quả:"
TECHNICAL_FOLD = "Thông tin khác (kỹ thuật)"
MARKUP = "<em>literal</em> & <img src=x onerror=alert(1)>"
CHANCES = ["In band (inside the decision band)", "Up (above the band)", "Down (below the band)"]

# Extend the stand-in only for these renders. Bubble the original target up to the card.
_SCRIPT = r"""
FakeElement.prototype.addEventListener = function (type, fn) {
  if (type === "click") (this.clicks ??= []).push(fn);
};
FakeElement.prototype.closest = function (selector) {
  for (let node = this; node; node = node.parent) if (node.matches(selector)) return node;
  return null;
};
function click(target) {
  for (let node = target; node; node = node.parent) {
    for (const fn of node.clicks || []) fn({target});
  }
}
let opens = 0;
openDetail = () => { opens += 1; };
Object.defineProperty(FakeElement.prototype, "innerHTML", {
  set() { throw Error("markup write during render"); },
});
function draw(payload) {
  const cards = [horizonCard(payload), overviewCard(payload)].map((card) => {
    const more = card.querySelector("details");
    const block = card.querySelector(".first-screen");
    const counts = [];
    if (block && more) {
      opens = 0;
      for (const target of [
        more, more.querySelector("summary"), more.querySelector("dd"),
        card.querySelector(".detail-button"), block.querySelector("strong"),
      ]) {
        click(target);
        counts.push(opens);
      }
    }
    const cell = storageValueCell(card);
    return {
      texts: visibleTexts(card), text: card.textContent, classes: card.className,
      tags: card.children.map(n => n.tagName), lang: block?.lang, counts,
      more: more && visibleTexts(more), open: !!more?.open || more?.getAttribute("open") != null,
      tone: block?.querySelector("strong").className,
      receipt: cell?.getAttribute("data-save-receipt"),
    };
  });
  renderStructuredDetail(payload, payload.detail_view);
  return {
    cards, detail: visibleTexts(detailPanel),
    receipt: storageValueCell(detailPanel)?.getAttribute("data-save-receipt"),
  };
}
const results = {};
for (const [name, payload] of Object.entries(samples)) results[name] = draw(payload);
const base = samples.heuristic;
const mutate = (change) => {
  const payload = structuredClone(base);
  change(payload.first_screen, payload);
  return draw(payload);
};
results.invalid = [
  s => s.schema = "first-screen.v2",
  s => s.data = null,
  s => s.data.word = " ",
  s => s.data.tone = "unknown",
  s => s.no_trade.reason_lines = [],
  s => s.no_trade.reason_lines = [4],
  s => s.no_trade.framing = {},
  s => s.old_chances.rows[1] = ["one"],
  s => s.old_chances.rows[2][1] = null,
  s => s.old_chances.lines = ["short"],
  s => s.old_chances.source_line = "",
  (s, p) => p.risk_line.display.figure = 42,
  (s, p) => delete p.risk_line.display.figure,
].map(mutate);
results.notValidatedMissing = [
  (s, p) => delete p.risk_line.display.validation_line,
  (s, p) => p.risk_line.display.validation_line = " ",
].map(mutate);
results.literal = mutate((s, p) => {
  s.data.text = s.no_trade.reason_lines[0] = s.old_chances.rows[0][0] = marker;
  p.risk_line.display.line = s.old_chances.disclaimer = marker;
});
results.unknown = mutate((s, p) => p.debug.persistence_status = "unknown");
(async () => {
  const p = samples.reference;
  const nodes = [horizonCard(p), overviewCard(p)];
  let requests = 0;
  sessionApi = async () => {
    requests++;
    return {schema_version: "save_receipt.v1", run_id: p.run_id, state: "SAVED"};
  };
  for (const node of nodes) watchSaveReceipt(node, p.run_id, p, node);
  renderStructuredDetail(p, p.detail_view);
  await new Promise(resolve => setImmediate(resolve));
  results.savedReference = [...nodes, detailPanel].map(n => storageValueCell(n).textContent);
  results.receiptRequests = requests;
  process.stdout.write(JSON.stringify(results));
})();
"""


@pytest.fixture(scope="module")
def rendered():
    with pytest.MonkeyPatch.context() as patch:
        _setup(patch)
        heuristic = _analyze(symbol="XRP")
        reference = _analyze(symbol="BTC")
    samples = {
        "heuristic": heuristic,
        "reference": reference,
        "unavailable": harness._analysis("4H"),
        "no_loss": harness._analysis("1H"),
        "legacy": harness._without(heuristic, "first_screen"),
    }
    assert harness.NODE
    script = "\n".join(
        [
            harness._DOM_STAND_IN,
            (harness.ROOT / "frontend" / "app.js").read_text(encoding="utf-8"),
            f"const samples = {json.dumps(samples)};",
            f"const marker = {json.dumps(MARKUP)};",
            _SCRIPT,
        ]
    )
    run = subprocess.run(  # noqa: S603 - local application and DOM harness on stdin
        [harness.NODE, "-"], input=script, capture_output=True, text=True, timeout=30, check=False
    )
    assert run.returncode == 0, run.stderr[-2000:]
    return samples, json.loads(run.stdout)


def _opening(payload):
    screen = payload["first_screen"]
    data = screen["data"]
    expected = [data["label"], data["word"], data["text"]]
    if loss := payload.get("risk_line"):
        display = loss["display"]
        expected.extend(
            display[k]
            for k in ("title", "figure", "line", "caveat_line", "honesty_line", "validation_line")
            if k in display
        )
    trade = screen["no_trade"]
    return [*expected, trade["headline"], *trade["reason_lines"], trade["framing"]]


@pytest.mark.parametrize("name", ["heuristic", "reference", "unavailable", "no_loss"])
def test_first_card_order_closed_context_and_click_targets(rendered, name):
    samples, results = rendered
    payload = samples[name]
    view = payload["decision_view"]
    for card in results[name]["cards"]:
        assert card["tags"] == ["HEADER", "DIV"]
        assert card["lang"] == card["receipt"] == "vi"
        assert card["tone"] == "tone-" + payload["first_screen"]["data"]["tone"]
        assert card["counts"] == [0, 0, 0, 1, 2]
        assert not card["open"]
        assert "first-card" in card["classes"] and "heat-" not in card["classes"]
        texts = card["texts"]
        assert "BLOCK" not in texts and "Storage" not in texts
        heading = texts[: texts.index("Chi tiết")]
        assert payload["normalized_symbol"] in " ".join(heading)
        assert payload["timeframes"]["primary"] in " ".join(heading)
        opening = _opening(payload)
        if name == "reference":
            opening.append(payload["decision_brief"]["uncalibrated_banner"])
            opening.extend([CHANCES[0], "0.00% (band ±0.41%)", CHANCES[1], "50.00%"])
            opening.extend([CHANCES[2], "50.00%"])
        opening.extend([SAVE, "Không lưu: chưa cài nơi lưu trữ"])
        assert texts[len(heading) + 1 :] == [*opening, *card["more"]]
        more = card["more"]
        assert more[:2] == [SUMMARY, "Asset · venue"]
        assert SAVE not in more and not set(CHANCES).intersection(more)
        assert ("Signal heat (not risk)" in more) == (name != "reference")
        assert more.index("Reference close (UTC)") < more.index("Round-trip cost")
        assert more.index("Evidence") < more.index(view["headline"])
        assert more[-3] == view["headline"]
        assert more[-2].startswith("LIVE DATA") and more[-1] == "News disabled in METRICS_ONLY."


def test_heuristic_figures_are_absent_even_inside_closed_details(rendered):
    samples, results = rendered
    for name in ("heuristic", "no_loss", "unavailable"):
        payload = samples[name]
        assessment = payload["decision_view"]["range"]
        raw = [f"{assessment[k]:.2%}" for k in ("up_frac", "down_frac", "in_band_frac")]
        old = payload["first_screen"]["old_chances"]
        for card in results[name]["cards"]:
            for token in [*CHANCES, *raw, old["title"], *(value for _, value in old["rows"])]:
                assert token not in card["text"]


@pytest.mark.parametrize("name", ["heuristic", "reference", "unavailable", "no_loss"])
def test_live_detail_prefix_once_then_the_fold_with_the_english_view(rendered, name):
    samples, results = rendered
    payload = samples[name]
    detail = results[name]["detail"]
    expected = [f"{payload['normalized_symbol']} · {payload['timeframes']['primary']}"]
    expected.extend(_opening(payload))
    reference = []
    if name == "reference":
        # A served reference says what its percentages are outside the fold too, once each place.
        display = payload["reference_state"]["display"]
        reference = [value for key, value in display.items() if key != "history_line"]
        assert reference[0] == "Descriptive reference" and len(reference) == 7
        expected.extend(reference)
    if old := payload["first_screen"]["old_chances"]:
        expected.append(old["title"])
        expected.extend(item for row in old["rows"] for item in row)
        expected.extend([old["headline"], *old["lines"], old["source_line"], old["disclaimer"]])
    else:
        assert "Con số cũ, chỉ để tham khảo" not in detail
    fold = detail.index(TECHNICAL_FOLD)
    assert detail[:fold] == expected
    assert detail[fold + 1] == "Decision view" and detail.count(TECHNICAL_FOLD) == 1
    if reference:
        inside = detail[fold:]
        at = inside.index(reference[0])
        assert inside[at : at + len(reference)] == reference, "the view's own section is unchanged"
    if "risk_line" in payload:
        assert detail.count(payload["risk_line"]["display"]["title"]) == 1
    assert results[name]["receipt"] == "en"
    assert "Storage" in detail and SAVE not in detail


def test_malformed_payloads_fall_back_to_the_complete_legacy_render(rendered):
    _, results = rendered
    legacy = results["legacy"]
    for card in legacy["cards"]:
        assert card["receipt"] == "en"
        assert "Storage" in card["texts"] and set(CHANCES) <= set(card["texts"])
        assert "first-card" not in card["classes"]
    assert legacy["detail"][0] == "Decision view"
    assert "Mức lỗ 24 giờ (ước tính)" in legacy["detail"]
    for invalid in results["invalid"]:
        assert invalid == legacy


def test_the_large_loss_figure_never_stands_without_not_validated(rendered):
    samples, results = rendered
    line = samples["heuristic"]["risk_line"]["display"]["validation_line"]
    legacy = results["legacy"]
    assert line == "Not validated by UCPE (UCPE chưa kiểm chứng)." and line in legacy["detail"]
    for result in results["notValidatedMissing"]:
        assert result["cards"] == legacy["cards"]
        assert result["detail"] == [text for text in legacy["detail"] if text != line]


def test_backend_markup_remains_literal_and_unknown_storage_keeps_english(rendered):
    _, results = rendered
    for card in results["literal"]["cards"]:
        assert card["texts"].count(MARKUP) == 3
    assert results["literal"]["detail"].count(MARKUP) == 5
    for card in results["unknown"]["cards"]:
        assert harness._value(card["texts"], SAVE) == "Storage status unknown"


def test_saved_reference_uses_its_history_line_on_both_cards_and_in_detail(rendered):
    samples, results = rendered
    line = samples["reference"]["reference_state"]["display"]["history_line"]
    assert results["savedReference"] == [line] * 3
    assert results["receiptRequests"] == 3
