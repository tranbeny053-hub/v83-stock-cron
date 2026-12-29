"""The decoration behind the page (frontend/app.js, DECOR-BEGIN to DECOR-END).

It falls the same way whatever an analysis says: nothing that shows an analysis, a receipt, an
error or a figure may call it, and it reads nothing of the app. The Node stand-ins have no canvas,
so there it is idle and the page works without it.
"""

from __future__ import annotations

import re

import fullscreen_goldens as goldens
import pytest
from app_source import app_code
from page_stand_in import INDEX, run_page

CODE = app_code()
BEGIN, END = "// DECOR-BEGIN\n", "// DECOR-END\n"
BLOCK = CODE.split(BEGIN)[1].split(END)[0]
REST = CODE.replace(BEGIN + BLOCK + END, "")
KEY = "ucpe_money_rain"

# Every call it may ever get, and the one place that makes it.
CALLS = {
    'decor.setMode("work");': ["enterWorkspace"],
    'decor.setMode("login");': ["resetToLoggedOut"],
    "decor.setOn(on);": ["setMoneyRain"],
    "decor.burst(name.left + name.width / 2, name.top + name.height / 2);": ["#brand"],
}


def _place(at: int) -> str:
    """The function, or the element whose listener, holds a position of the code: the last one
    that opens at the start of a line before it."""

    opened = list(
        re.finditer(
            r'^(?:async )?function (\w+)\(|^document\.querySelector\("(#\w+)"\)\.addEventListener',
            REST[:at],
            flags=re.MULTILINE,
        )
    )
    return next(filter(None, opened[-1].groups()))


def test_nothing_that_shows_a_result_may_call_the_decoration() -> None:
    lines = re.sub(r"^\s*//.*$", "", REST, flags=re.MULTILINE)
    found: dict[str, list[str]] = {}
    for match in re.finditer(r"^\s*(.*\bdecor\..*)$", REST, flags=re.MULTILINE):
        if not match.group(1).startswith("//"):
            found.setdefault(match.group(1), []).append(_place(match.start(1)))
    assert {call: sorted(places) for call, places in found.items()} == {
        call: sorted(places) for call, places in CALLS.items()
    }
    # And it is reached by no other name: started once, and never handed on.
    others = [line.strip() for line in lines.splitlines() if re.search(r"\bdecor\b(?!\.)", line)]
    assert others == [
        "let decor = { setMode() {}, setOn() {}, burst() {} };",
        'decor = createDecor(document.querySelector("#decor"), {',
    ]
    assert REST.count("createDecor(") == 1 and "decor-front" not in REST
    # setMoneyRain: the page's start and the switch, nothing else.
    callers = [_place(m.start()) for m in re.finditer(r"^\s*setMoneyRain\(", REST, re.MULTILINE)]
    assert len(callers) == 2 and "#rainSwitch" in callers


def test_the_block_reads_nothing_of_the_app() -> None:
    assert CODE.count(BEGIN) == CODE.count(END) == 1
    assert BLOCK.index("function createDecor(canvas, place = {}) {") < 900
    code = re.sub(r"//.*$", "", BLOCK, flags=re.MULTILINE)
    for name in (
        *("fetch", "api(", "sessionApi", "payload", "localStorage", "sessionStorage", "cookie"),
        *("querySelector", "getElementById", "textContent", "innerHTML", "innerText", "dataset"),
        *("chosenCoins", "overviewPayloads", "decision_view", "risk_line", "first_screen"),
        *("location", "XMLHttpRequest", "WebSocket", "sendBeacon", "import", "eval", "new Image"),
    ):
        assert name not in code, name
    # Of the page it uses the canvases it is given, the two blocks of the sign-in it keeps clear of,
    # the window's size and clock, whether the letters have come, and a layer it adds.
    assert set(re.findall(r"\bdocument\.(\w+)", code)) <= {
        *("createElement", "body", "hidden", "addEventListener", "fonts"),
    }
    assert set(re.findall(r"\bplace\.(\w+)", code)) <= {"glass", "sign", "door"}
    assert re.findall(r'createElement\("(\w+)"\)', code).count("canvas") == code.count(
        "createElement("
    )
    # Motion can be refused, and a hidden tab gets one picture and no more. Once a person is in the
    # app it rests as well: only the coins they throw themselves still fall.
    assert "prefers-reduced-motion: reduce" in code
    assert "if (document.hidden) { paint(); return; }" in code
    assert 'if (calm.matches || (mode !== "login" && !thrown.length)) {' in code


# A recorder in the decoration's place: app.js's function is replaced before app.js starts.
_RECORD = """
const told = [];
createDecor = (canvas, place) => {
  told.push(["start", canvas.tagName, canvas.attributes.id,
    ...Object.entries(place).map(([name, node]) => `${name}: ${node.attributes.id}`)]);
  return {
    setMode: (mode) => told.push(["mode", mode]),
    setOn: (on) => told.push(["on", on]),
    burst: (x, y) => told.push(["burst", x, y]),
  };
};
FakeElement.prototype.getBoundingClientRect = function () {
  return { left: 10, top: 20, width: 44, height: 44 };
};
"""


def test_it_follows_the_sign_in_and_the_taps_and_no_analysis() -> None:
    result = run_page(
        """
  const out = { start: told.splice(0) };
  let answer = () => ({ status: 200, body: payload });
  serve = (path) => path === "/v1/analyze" ? answer() : { status: 200, body: {} };
  await fire($("#loginForm"), "submit");
  out.signedIn = told.splice(0);
  await type("#radarText", "A/USDT B/USDT");
  await fire($("#start"), "click");
  await fire($("#cell-A-1H"), "click");
  refreshReadyAt = 0;
  answer = () => ({ status: 500, body: {} });
  await fire($("#start"), "click");
  await fire($("#cell-A-1H"), "click");
  for (const tab of $("nav").querySelectorAll("button")) await fire(tab, "click");
  out.used = told.splice(0);
  await fire($("#brand"), "click");
  out.tapped = told.splice(0);
  await fire($("#logoutButton"), "click");
  out.signedOut = told.splice(0);
  return out;
""",
        before=_RECORD,
        payload=goldens._analysis(tail=True),
    )
    places = ["sign: sign", "door: loginForm", "glass: glass"]
    assert result["start"] == [["start", "CANVAS", "decor", *places], ["on", True]]
    assert result["signedIn"] == [["mode", "work"]]
    assert result["used"] == [], "no result, error, part of the page or detail reaches it"
    assert result["tapped"] == [["burst", 32, 42]], "from the middle of the name"
    assert result["signedOut"] == [["mode", "login"]]


_SWITCH = """
  const pressed = () => $("#rainSwitch").getAttribute("aria-pressed");
  const out = [[pressed(), told.splice(0).at(-1)]];
  for (let press = 0; press < 2; press += 1) {
    await fire($("#rainSwitch"), "click");
    out.push([pressed(), told.splice(0).at(-1), kept()]);
  }
  return out;
"""


@pytest.mark.parametrize(("stored", "first"), [(None, True), ("on", True), ("off", False)])
def test_the_switch_is_remembered(stored: str | None, first: bool) -> None:
    before = _RECORD + f"const kept = () => localStorage.getItem('{KEY}');"
    if stored:
        before += f"localStorage.setItem('{KEY}', '{stored}');"
    shown = run_page(_SWITCH, before=before)

    def state(on: bool) -> list:
        return [str(on).lower(), ["on", on]]

    word = {True: "on", False: "off"}
    assert shown == [
        state(first),
        [*state(not first), word[not first]],
        [*state(first), word[first]],
    ]


def test_a_browser_that_keeps_nothing_still_has_the_switch() -> None:
    before = (
        _RECORD
        + """
const kept = () => null;
for (const name of ["getItem", "setItem"]) {
  localStorage[name] = (key) => { if (key === "ucpe_money_rain") throw new Error("refused"); };
}
"""
    )
    shown = run_page(_SWITCH, before=before)
    assert [one[0] for one in shown] == ["true", "false", "true"]


def test_without_a_canvas_and_where_drawing_fails_the_page_still_works() -> None:
    scenario = """
  serve = () => ({ status: 200, body: {} });
  await fire($("#loginForm"), "submit");
  await fire($("#brand"), "click");
  await fire($("#rainSwitch"), "click");
  await type("#radarText", "STRK/USDT");
  return [hidden("#workspace"), chips(), $("#rainSwitch").getAttribute("aria-pressed")];
"""
    rect = "FakeElement.prototype.getBoundingClientRect = () => ({ left: 0, top: 0 });"
    working = [False, ["STRK"], "false"]
    # As every stand-in is: no canvas to draw on, so the idle object answers.
    assert run_page(scenario, before=rect) == working
    # An older browser that cannot draw one of the pictures: the picture is missing, no more.
    failing = rect + "createDecor = () => { throw new TypeError('roundRect'); };"
    assert run_page(scenario, before=failing) == working


def test_the_canvas_is_the_first_thing_behind_the_page_and_no_one_reads_it_out() -> None:
    html = INDEX.read_text(encoding="utf-8")
    body = html.split("<body>\n")[1]
    assert body.startswith('    <canvas id="decor" aria-hidden="true"></canvas>\n')
    # And one more, in the header: a strip of the same scene that never moves.
    assert html.count("<canvas") == 2
    assert '<canvas class="glass" id="glass" aria-hidden="true"></canvas>' in html
