"""The save receipt on screen (owner ruling D4; plan §14.2 item 4).

Whether an analysis was saved is known only after its response. So the backend is asked for that
analysis's receipt, and the state it gives is shown: in the open analysis's row "Lưu kết quả", and,
when something is not saved, in the board's line of state (test_board.py). The frozen contract:

    GET /v1/analyze/receipt/{run_id} -> 200 {"schema_version": "save_receipt.v1", "run_id": ...,
        "state": "SAVED" | "PENDING" | "FAILED" | "NOT_RETAINED", "checked_at_utc": ...}
    404 when the run is unknown; the same session as every other endpoint.

Who is asked when, how often and until when is the overview's one walk (test_overview_data.py). The
analyses are real: the backend builds them; the receipts are fake. Proven here:
- each state's text, in the open analysis's own row, and no other line of the detail moves;
- a failed request, a 404, an unknown state, another schema version or another run's receipt never
  reads "saved";
- opening an analysis, or a stored run, asks for no receipt;
- the row "Storage when requested" keeps what storage said then, under a label that says so;
- the request-time status forecasts nothing a receipt can refute;
- a receipt, in any state, leaves the header badge untouched;
- the texts are set as text, never as markup.
The wording is PROVISIONAL, pending the owner's approval.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import fullscreen_goldens as goldens
import pytest
from app_source import app_code
from page_stand_in import run_page
from test_overview_data import _RUN

ROOT = Path(__file__).resolve().parents[2]
TEXT = {
    "SAVED": "Saved to Recent Analysis history",
    "PENDING": "Saving… not yet confirmed",
    # The backend's FAILED is every save it holds no acknowledgement of, one that may have
    # committed among them: the sentence says "not confirmed", never that nothing was saved.
    "FAILED": (
        "Save not confirmed: this analysis may be missing from Recent Analysis history after a "
        "restart"
    ),
    "NOT_RETAINED": "Not retained: no storage is configured",
}
SAVE_ROW = "Lưu kết quả"
# What the row says where the sentence is long: the sentence then stands under the list.
SHORT = {"FAILED": "Chưa xác nhận"}
WHEN_REQUESTED = "Storage when requested"
BADGE_PREFIX = "Storage, last checked: "
# The request-time status sentences. They state what storage said when it was asked and never
# forecast a save: the receipt can say "Saved…" after an UNAVAILABLE status.
AVAILABLE = "Storage available"
NO_STORAGE = "No storage configured — analyses are kept only until the server restarts"
UNAVAILABLE = (
    "Storage unavailable when requested — this analysis may not be kept in Recent Analysis history"
)
EXPIRED = "Your session expired. Please sign in again."

# A backend that answers what each scenario scripts, and timers a scenario can read and fire.
# Placed before app.js, so everything app.js asks for or schedules is seen.
_FAKES = r"""
const RECEIPT = "/v1/analyze/receipt/";
const WHEN_REQUESTED = "Storage when requested";
const requests = [];
const noBackend = () => { throw new Error("no backend behind the DOM stand-in"); };
let backend = noBackend;
globalThis.fetch = async (path, options = {}) => {
  requests.push({ path: String(path), method: options.method || "GET" });
  const reply = await backend(String(path), options);
  return {
    ok: reply.status >= 200 && reply.status < 300,
    status: reply.status,
    json: async () => {
      if (reply.body === undefined) throw new SyntaxError("not JSON");
      return structuredClone(reply.body);
    },
  };
};
const realSetTimeout = setTimeout;
const timers = [];
let timerIds = 0;
globalThis.setTimeout = (callback, delay) => {
  timerIds += 1;
  timers.push({ id: timerIds, callback, delay, cleared: false, fired: false });
  return timerIds;
};
globalThis.clearTimeout = (id) => {
  const timer = timers.find((item) => item.id === id);
  if (timer) timer.cleared = true;
};
// The stand-in matches an attribute selector by its name alone and knows no parentElement. A
// Single run finds the card it replaces by its data value, in its parent, as a browser does.
const matchesByName = FakeElement.prototype.matches;
FakeElement.prototype.matches = function (selector) {
  const data = /^\[data-([a-z-]+)="([^"]*)"\]$/.exec(selector);
  if (!data) return matchesByName.call(this, selector);
  const key = data[1].replace(/-([a-z])/g, (_, letter) => letter.toUpperCase());
  return this.dataset[key] === data[2];
};
Object.defineProperty(FakeElement.prototype, "parentElement", {
  get() { return this.parent; },
});
// The stand-in reads innerHTML as text, so a cell set as markup would show the same words. This
// record tells the two apart: every element whose content was set as markup.
const writtenAsMarkup = new Set();
const setAsMarkup = Object.getOwnPropertyDescriptor(FakeElement.prototype, "innerHTML").set;
Object.defineProperty(FakeElement.prototype, "innerHTML", {
  configurable: true,
  set(value) {
    writtenAsMarkup.add(this);
    setAsMarkup.call(this, value);
  },
});
"""

# Placed after app.js: a record of every write to the header badge (its text, its status, its
# classes). It is kept on the element itself, so a write that leaves the same words is seen too.
_BADGE_RECORD = r"""
const badgeWrites = [];
{
  const text = Object.getOwnPropertyDescriptor(FakeElement.prototype, "textContent");
  Object.defineProperty(persistenceStatusBadge, "textContent", {
    get() { return text.get.call(this); },
    set(value) {
      badgeWrites.push("text");
      text.set.call(this, value);
    },
  });
  let classes = persistenceStatusBadge.className;
  Object.defineProperty(persistenceStatusBadge, "className", {
    get: () => classes,
    set(value) {
      badgeWrites.push("classes");
      classes = value;
    },
  });
  persistenceStatusBadge.dataset = new Proxy(persistenceStatusBadge.dataset, {
    set(target, key, value) {
      badgeWrites.push("status");
      target[key] = value;
      return true;
    },
  });
}
const badgeState = () => ({
  text: persistenceStatusBadge.textContent,
  status: persistenceStatusBadge.dataset.persistenceStatus,
  classes: persistenceStatusBadge.className,
});
"""


# One coin's six analyses, of which the 1-hour one is opened with every part open. `ask(reply)`
# runs them with this answer to every receipt request and gives back what a person then sees.
_OPENED = (
    _RUN
    + _BADGE_RECORD
    + r"""
  const row = (texts, label) => texts[texts.indexOf(label) + 1];
  const analyse = async (body) => {
    for (const cross of $("#tokens").querySelectorAll("button")) await fire(cross, "click");
    await type("#radarText", "AA/USDT");
    void fire($("#start"), "click");
    await settle();
    await reply((one) => {
      const made = structuredClone(body);
      made.run_id = `run_${one.symbol}_${one.timeframe}`;
      return { status: 200, body: made };
    });
  };
  const opened = () => $("#bands").querySelector(".detail");
  const ask = async (body, answer, wait = 1000) => {
    receipts = answer;
    await advance(200000);
    await analyse(body);
    const before = badgeState();
    badgeWrites.length = 0;
    await advance(wait);
    await fire($("#cell-AA-1H"), "click");
    openFolds(opened());
    await settle();
    const cells = opened().querySelectorAll("[data-save-receipt]");
    const texts = visibleTexts(opened(), ["raw-json", "calibration-timeframe-card"]);
    const note = opened().querySelector("[data-save-note]");
    return {
      texts, saved: row(texts, saveRow), note: visibleTexts(note), shut: Boolean(note.hidden),
      requested: row(texts, whenRequested),
      rows: cells.length, nodes: cells.flatMap((one) => one.childNodes.map((node) =>
        node.constructor.name)),
      badge: { before, after: badgeState(), writes: [...badgeWrites] },
    };
  };
"""
)


def _requested_with(storage: str) -> dict:
    """One real 1H analysis whose storage status at request time is the one given."""

    return goldens._analysis(storage=storage)


def _opened(scenario: str, **data: Any) -> Any:
    stored = {name: _requested_with(name) for name in ("OK", "UNAVAILABLE", "STATELESS")}
    for payload in stored.values():
        assert "save_receipt" not in payload, "the response carries no receipt (owner ruling D4)"
    names = {"saveRow": SAVE_ROW, "whenRequested": WHEN_REQUESTED, "sample": stored["OK"]}
    return run_page(_OPENED + scenario, stored=stored, **names, **data)


def test_each_state_is_shown_in_its_row_and_no_other_line_moves() -> None:
    result = _opened(
        """
  const out = {};
  for (const state of states) out[state] = await ask(stored.OK, receipt(state));
  return out;
""",
        states=[*TEXT],
    )
    first = result["SAVED"]["texts"]
    at = first.index(SAVE_ROW) + 1
    for state, text in TEXT.items():
        shown = result[state]
        assert shown["texts"][at] == shown["saved"] == SHORT.get(state, text), state
        under = [text] if state in SHORT else []
        assert shown["note"] == under and shown["shut"] is (state not in SHORT), state
        assert shown["texts"][:at] == first[:at], state
        assert shown["texts"][at + 1 :] == [*under, *first[at + 1 :]], state
        assert shown["rows"] == 1 and shown["texts"].count(text) == 1, state
        assert shown["requested"] == AVAILABLE, state
        # Set as text: one text node, and nothing else in its cell.
        assert shown["nodes"] == ["FakeText"], state
    assert len(set(TEXT.values())) == 4


UNREADABLE = {
    "unknownRun": '{ status: 404, body: { detail: { error: { code: "RUN_NOT_FOUND" } } } }',
    "listBody": 'ok([good(id)])',
    "textBody": 'ok("SAVED")',
    "otherSchemaVersion": 'ok({ ...good(id), schema_version: "save_receipt.v2" })',
    "noSchemaVersion": "ok({ ...good(id), schema_version: undefined })",
    "unknownState": 'ok({ ...good(id), state: "ARCHIVED" })',
    "lowerCaseState": 'ok({ ...good(id), state: "saved" })',
    "stateOfEveryObject": 'ok({ ...good(id), state: "constructor" })',
    "anotherStateOfEveryObject": 'ok({ ...good(id), state: "toString" })',
    "noState": "ok({ ...good(id), state: undefined })",
    "listState": 'ok({ ...good(id), state: ["SAVED"] })',
    "anotherRunsReceipt": 'ok({ ...good(id), run_id: "run_another" })',
    "noRunId": "ok({ ...good(id), run_id: undefined })",
}


def test_an_answer_the_page_cannot_read_is_never_a_save() -> None:
    replies = ",\n".join(f"    {name}: (id) => ({reply})" for name, reply in UNREADABLE.items())
    result = _opened(
        f"""
  const ok = (body) => ({{ status: 200, body }});
  const good = (id) => ({{ schema_version: "save_receipt.v1", run_id: id, state: "SAVED",
    checked_at_utc: "2026-10-10T12:00:00Z" }});
  const replies = {{
    readable: (id) => ok(good(id)),
{replies}
  }};
  const out = {{}};
  for (const [name, answer] of Object.entries(replies)) {{
    const shown = await ask(stored.OK, answer);
    out[name] = [shown.saved, ...shown.note, $("#savesSaid").textContent];
  }}
  return out;
"""
    )
    assert result.pop("readable") == [TEXT["SAVED"], ""]
    lost = " · 6 khung giờ chưa xác nhận lưu xong, có thể không còn trong Lịch sử"
    assert result == dict.fromkeys(UNREADABLE, [SHORT["FAILED"], TEXT["FAILED"], lost])


def test_no_answer_reads_as_a_save_on_its_way_and_then_as_not_confirmed() -> None:
    result = _opened(
        """
  const out = [];
  const nothing = [null, { status: 503, body: {} }, { status: 200, body: null }];
  for (const answer of nothing.map((one) => () => one)) {
    const early = await ask(stored.OK, answer);
    await advance(90000);
    const cell = opened().querySelector("[data-save-receipt]");
    out.push([early.saved, cell.textContent, $("#savesSaid").textContent]);
  }
  return out;
"""
    )
    lost = " · 6 khung giờ chưa xác nhận lưu xong, có thể không còn trong Lịch sử"
    assert result == [[TEXT["PENDING"], SHORT["FAILED"], lost]] * 3


def test_the_state_shown_is_the_backends_whatever_storage_said_when_requested() -> None:
    """An outage's cooldown: storage is UNAVAILABLE when the analysis is requested, and its save
    then succeeds. The row says "Saved…" while the badge and the technical part still give the
    request-time status. That status names its moment and states a possibility, so no line on
    screen says the analysis is not, or will not be, kept (owner ruling "relabel")."""

    result = _opened(
        """
  return { outage: await ask(stored.UNAVAILABLE, receipt("SAVED")),
    none: await ask(stored.OK, receipt("NOT_RETAINED")),
    stateless: await ask(stored.STATELESS, receipt("NOT_RETAINED")) };
"""
    )
    outage = result["outage"]
    assert (outage["saved"], outage["requested"]) == (TEXT["SAVED"], UNAVAILABLE)
    assert (result["none"]["saved"], result["none"]["requested"]) == (
        TEXT["NOT_RETAINED"],
        AVAILABLE,
    )
    assert result["stateless"]["requested"] == NO_STORAGE
    badge = outage["badge"]["after"]
    assert badge["status"] == "UNAVAILABLE" and badge["text"] == BADGE_PREFIX + UNAVAILABLE
    on_screen = [*outage["texts"], badge["text"]]
    about_history = {line for line in on_screen if "Recent Analysis history" in line}
    assert about_history == {TEXT["SAVED"], UNAVAILABLE, BADGE_PREFIX + UNAVAILABLE}
    for line in on_screen:
        for refuted in ("will not", "not being", "not retained", "not appear"):
            assert refuted not in line.lower(), line
    # None of the three request-time sentences says that an analysis was, or was not, saved.
    for sentence in (AVAILABLE, NO_STORAGE, UNAVAILABLE):
        for forecast in ("will not", "not being", "not retained", "not appear", "saved"):
            assert forecast not in sentence.lower(), sentence
    assert "may not be kept" in UNAVAILABLE and "when requested" in UNAVAILABLE
    assert app_code().count(f'"{WHEN_REQUESTED}"') == 1, "one row says when it speaks"


@pytest.mark.parametrize("storage", ["OK", "UNAVAILABLE", "STATELESS"])
def test_a_receipt_in_any_state_leaves_the_header_badge_untouched(storage: str) -> None:
    """The badge is storage's status when it was last asked; a receipt is one analysis's: not its
    text, not its status, not its classes."""

    result = _opened(
        """
  const out = {};
  for (const state of states) out[state] = (await ask(stored[then], receipt(state))).badge;
  out.none = (await ask(stored[then], () => null)).badge;
  badgeWrites.length = 0;
  updatePersistenceStatus("OK");
  return { out, recordSees: [...badgeWrites] };
""",
        states=[*TEXT],
        then=storage,
    )
    assert {"text", "status", "classes"} <= set(result["recordSees"]), "the record sees a write"
    said = {"OK": AVAILABLE, "UNAVAILABLE": UNAVAILABLE, "STATELESS": NO_STORAGE}[storage]
    assert len(result["out"]) == 5
    for state, badge in result["out"].items():
        assert badge["before"]["text"] == BADGE_PREFIX + said, state
        assert badge["writes"] == [] and badge["after"] == badge["before"], state


def test_opening_an_analysis_or_a_stored_run_asks_for_no_receipt() -> None:
    result = _opened(
        """
  await ask(stored.OK, receipt("SAVED"));
  const out = [receiptsAsked()];
  await fire($("#cell-AA-4H"), "click");
  openFolds(opened());
  await settle();
  const usual = serve;
  serve = (path, options) => path === "/v1/runs" ? { status: 200, body: { runs: [record.row] } }
    : path.startsWith("/v1/analyze/detail/") ? { status: 200, body: record.detail }
      : usual(path, options);
  await fire($("nav").querySelectorAll("button")[2], "click");
  await fire($("#recentList").querySelector("button"), "click");
  const detail = $("#recentList").querySelector(".detail");
  openFolds(detail);
  await settle();
  const texts = visibleTexts(detail);
  return [...out, receiptsAsked(), texts.includes(saveRow), row(texts, whenRequested)];
""",
        record=goldens._reopened(_requested_with("OK")),
    )
    assert result[:2] == [6, 6], "one for each analysis of the board, and none for a look"
    assert result[2:] == [False, AVAILABLE], "a record says what storage said, and no save state"


def test_the_receipt_uses_the_sessions_own_helper() -> None:
    result = _opened(
        """
  receipts = () => ({ status: 401, body: {} });
  await analyse(stored.OK);
  await advance(1000);
  return [$("#loginStatus").textContent, hidden("#workspace"), $("#bands").children.length];
"""
    )
    assert result == [EXPIRED, True, 0]


def test_app_js_never_sets_markup() -> None:
    """Every word on the page is set as text, so nothing a backend sends can become markup."""

    for markup in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "DOMParser"):
        assert markup not in app_code(), markup


def test_the_failed_sentence_never_says_the_analysis_was_not_saved() -> None:
    """The backend's FAILED is every save it holds no acknowledgement of: a write that may have
    committed unconfirmed, and a partial save, among them (api/save_receipt.py). "Not saved" and
    "will not be" would be false of those; the sentence says what is known."""

    for false_of_an_unconfirmed_save in ("not saved", "save failed", "will not"):
        assert false_of_an_unconfirmed_save not in TEXT["FAILED"].lower()
    code = app_code()
    assert "the save failed" not in code
    # The board's own words for the same state.
    assert "chưa xác nhận lưu xong, có thể không còn trong Lịch sử" in code
    assert "không lưu được" not in code and "lưu thất bại" not in code


def test_the_wording_is_named_constants_in_one_place() -> None:
    source = app_code()
    start = source.index("const SAVE_RECEIPT_TEXT = {")
    block = source[start : source.index("};", start)]
    joined = block.replace('" +\n    "', "")
    for state, text in TEXT.items():
        assert f"  {state}:" in block, state
        assert f'"{text}"' in joined, state
        assert source.replace('" +\n    "', "").count(text) == 1, f"{state}: written once"
    assert "PROVISIONAL wording, pending the owner's approval." in " ".join(
        source[:start].rsplit("\n\n", 1)[-1].replace("//", " ").split()
    )
    assert 'const SAVE_RECEIPT_SCHEMA_VERSION = "save_receipt.v1";' in source
    # One request site, with the session's helper; no polling primitive anywhere.
    assert source.count("/v1/analyze/receipt/") == 1
    assert "sessionApi(`/v1/analyze/receipt/${encodeURIComponent(payload.run_id)}`)" in source
    assert "setInterval" not in source


def test_the_ux_cards_note_says_what_the_screen_does() -> None:
    """The owner's UX card prints the row as the save receipt leaves it
    (scripts/ux_comprehension/card.py). Its note says the screen asks the backend whether the
    analysis was saved and shows the state it gives: true of app.js, and proven above."""

    card = (ROOT / "docs" / "runbooks" / "UX_COMPREHENSION_CHECK.md").read_text(encoding="utf-8")
    note = " ".join(card[card.index("- The three storage lines.") :].split())
    assert "shows no per-analysis save" not in card
    assert "the screen asks the backend whether that analysis was saved" in note
    assert "and shows the state the backend gives" in note
    assert f'One more exists and is not on this card ("{TEXT["PENDING"]}")' in note
