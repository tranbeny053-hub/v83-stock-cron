"""The backend's first screen (first_screen.py) and loss line on the board and in a detail.

test_board.py holds what is shown of a readable one, in which order. Here: the older formula's
figures never leave the technical part, a first screen that cannot be read costs a person nothing
they must know, the loss figure is never shown without its label, and no text of the backend becomes
markup.
"""

from __future__ import annotations

import copy
from collections.abc import Callable
from typing import Any

import fullscreen_goldens as goldens
import pytest
import test_accepted_state_rendering as harness
from page_stand_in import run_page
from test_board import _BOARD

from crypto_probability_engine.detail.decision_brief import PROBABILITY_TYPE
from tests.api.test_lean_reference_wiring import _analyze, _setup

MARKUP = "<em>literal</em> & <img src=x onerror=alert(1)>"
CHANCES = ["In band (inside the decision band)", "Up (above the band)", "Down (below the band)"]
OLD_FORMULA = "Công thức cũ: chỉ dùng cho các cổng an toàn và phần chấm điểm"
NO_FIGURE = "Lần phân tích này không có số cho 24 giờ tới."


def _drawn(samples: list[tuple[str, dict]]) -> list[dict[str, Any]]:
    """Each analysis on a board of its own: the coin's band with what a screen reader is told, the
    open parts of its detail, and its closed parts once they are opened."""

    return run_page(
        _BOARD
        + r"""
  const drawn = [];
  const labels = (node) => node.querySelectorAll("[aria-label]")
    .map((one) => one.getAttribute("aria-label"));
  for (const [frame, payload] of samples) {
    await advance(200000);
    await analyse("BTC", { BTC: { all: "failed", [frame]: payload } });
    const own = band("BTC");
    const one = { board: [...visibleTexts(own), ...labels(own), ...strip()] };
    await fire(cell("BTC", frame), "click");
    const detail = details()[0];
    one.open = visibleTexts(detail.querySelector(".parts"));
    one.closed = detail.querySelectorAll("details").every((fold) => !fold.open);
    openFolds(detail);
    one.folds = detail.querySelectorAll(".fold").map((fold) => visibleTexts(fold));
    drawn.push(one);
  }
  return drawn;
""",
        sample=samples[0][1],
        all={"plain": samples[0][1]},
        samples=samples,
    )


@pytest.fixture(scope="module")
def loss() -> dict:
    with pytest.MonkeyPatch.context() as patch:
        _setup(patch)
        return _analyze("4H", symbol="STRK")


def _changed(payload: dict, change: Callable[[dict], Any]) -> dict:
    changed = copy.deepcopy(payload)
    change(changed)
    return changed


def test_the_older_formula_stays_in_the_technical_part(loss: dict) -> None:
    """Its chances did no better than a coin toss: not on the board, not in what is open, not even
    as a label for a screen reader; and neither do its lean and its score. In the technical part
    they stand under one heading, with the name of the stored method and the backend's verdict."""

    samples = [("4H", loss), ("1H", goldens._analysis(tail=True)), ("4H", harness._analysis("4H"))]
    for (_, payload), drawn in zip(samples, _drawn(samples), strict=True):
        view, old = payload["decision_view"]["range"], payload["first_screen"]["old_chances"]
        raw = [f"{view[name]:.2%}" for name in ("up_frac", "down_frac", "in_band_frac")]
        assert drawn["closed"] is True
        shown = " | ".join([*drawn["board"], *drawn["open"]])
        lean = ("Nghiêng về", "_LEAN", "Score", "Điểm", "Kết quả này tính tới", OLD_FORMULA)
        for words in (*CHANCES, *raw, *(f" {value} |" for _, value in old["rows"]), *lean):
            assert words not in shown, words
        texts = drawn["folds"][0]
        assert texts.count(OLD_FORMULA) == 1
        part = texts[texts.index(OLD_FORMULA) : texts.index("Actionability stack")]
        assert payload["decision_brief"]["probability_type"] == PROBABILITY_TYPE
        assert PROBABILITY_TYPE in part[:3], "the stored method's own name"
        assert texts.count(payload["frontend_display"]["model_readiness_label"]) == 1
        horizon = payload["probability_state"]["horizons"]["H_primary"]
        for label, value in (
            *zip(CHANCES[1:], raw, strict=False),
            ("Directional edge", f"{payload['score_stack']['directional_edge']:.2%}"),
            ("Directional balance", f"{horizon['p_up_user_norm_frac']:.2%}"),
            ("Score", str(payload["frontend_display"]["total_score"])),
        ):
            assert texts.count(label) == 1 and part[part.index(label) + 1] == value, label
        verdict = [old["headline"], *old["lines"], old["source_line"], old["disclaimer"]]
        at = part.index(old["headline"])
        assert part[at : at + len(verdict)] == verdict


MALFORMED: dict[str, Callable[[dict], Any]] = {
    "another version": lambda s: s.update(schema="first-screen.v2"),
    "no data": lambda s: s.update(data=None),
    "a blank word": lambda s: s["data"].update(word=" "),
    "an unknown tone": lambda s: s["data"].update(tone="unknown"),
    "no reason": lambda s: s["no_trade"].update(reason_lines=[]),
    "a reason that is a number": lambda s: s["no_trade"].update(reason_lines=[4]),
    "a framing that is no text": lambda s: s["no_trade"].update(framing={}),
    "half a row": lambda s: s["old_chances"]["rows"].__setitem__(1, ["one"]),
    "a row without its value": lambda s: s["old_chances"]["rows"][2].__setitem__(1, None),
    "one line of two": lambda s: s["old_chances"].update(lines=["short"]),
    "no source": lambda s: s["old_chances"].update(source_line=""),
}


def test_a_first_screen_that_cannot_be_read_hides_nothing_a_person_must_know(loss: dict) -> None:
    """The view's own words, every gate and its framing take its place; the loss line stays; and the
    backend's NO_TRADE is said all the same: in its own head or, without one, as the gates' word
    under its label."""

    without = _changed(loss, lambda p: p.pop("first_screen"))
    changed = [
        _changed(loss, lambda payload, change=change: change(payload["first_screen"]))
        for change in MALFORMED.values()
    ]
    legacy, *drawn = _drawn([("4H", one) for one in (without, *changed)])
    view = loss["decision_view"]
    said = [view["headline"], view["detail"]]
    assert legacy["open"][:3] == ["Kết quả kiểm tra", *said]
    row = ["Gate disposition (not a market call)", "NO_TRADE"]
    assert legacy["open"][3:5] == row and legacy["open"].count("NO_TRADE") == 1
    rest = legacy["open"][1:3] + legacy["open"][5:]
    trade = loss["first_screen"]["no_trade"]["headline"]
    for name, one in zip(MALFORMED, drawn, strict=True):
        assert one["open"] == ["Kết quả kiểm tra", trade, *rest], name
        assert any(trade in text for text in one["board"]), name
        assert one["folds"] == legacy["folds"], name
    assert not any("tung đồng xu" in text for text in legacy["folds"][0])
    display = loss["risk_line"]["display"]
    assert f"Hơn {display['figure']}" in legacy["open"]
    for key in ("title", "line", "caveat_line", "honesty_line", "validation_line"):
        assert display[key] in legacy["open"], key


@pytest.mark.parametrize("value", [None, " ", 42])
def test_the_loss_figure_is_shown_nowhere_without_its_label(loss: dict, value: Any) -> None:
    display = loss["risk_line"]["display"]
    assert display["validation_line"] == "Not validated by UCPE (UCPE chưa kiểm chứng)."
    changed = _changed(loss, lambda p: p["risk_line"]["display"].update(validation_line=value))
    whole, drawn = _drawn([("4H", loss), ("4H", changed)])
    assert display["figure"] in whole["board"] and f"Hơn {display['figure']}" in whole["open"]
    for texts in (drawn["board"], drawn["open"]):
        assert not any(display["figure"] in text for text in texts)
        assert NO_FIGURE in texts


def test_the_backends_markup_stays_text(loss: dict) -> None:
    def marked(payload: dict) -> None:
        screen, display = payload["first_screen"], payload["risk_line"]["display"]
        screen["data"]["text"] = screen["no_trade"]["reason_lines"][0] = MARKUP
        screen["no_trade"]["headline"] = display["figure"] = display["line"] = MARKUP
        screen["old_chances"]["lines"][0] = screen["old_chances"]["disclaimer"] = MARKUP

    (drawn,) = _drawn([("4H", _changed(loss, marked))])
    assert drawn["board"].count(MARKUP) == 1
    assert any(MARKUP in text for text in drawn["board"] if text.startswith("BTC, 4 giờ: "))
    assert sum(MARKUP in text for text in drawn["open"]) == 5
    assert drawn["folds"][0].count(MARKUP) == 2
