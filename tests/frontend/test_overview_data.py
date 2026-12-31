"""The overview's data: up to five coins, each in its six timeframes, coin after coin.

What draws it is the board (test_board.py). These tests call the functions of the real app.js on the
real page (page_stand_in.py), over payloads the real backend built.
"""

from __future__ import annotations

import copy
import re
from types import SimpleNamespace
from typing import Any

import fullscreen_goldens as goldens
import pytest
import test_accepted_state_rendering as harness
from app_source import app_code
from page_stand_in import run_page

import crypto_probability_engine.api.analysis_service as service
from crypto_probability_engine.detail import decision_view
from tests.api.test_lean_reference_wiring import _analyze, _setup

FRAMES = ["15m", "1H", "4H", "1D", "1W", "1M"]
NO_TRADE = "NO_TRADE: app không báo mua hay bán"
CLEAR = {"liquidity": "none", "tail": "none", "cost": "none"}
UNMEASURED = dict.fromkeys(CLEAR, "unmeasured")


@pytest.fixture(scope="module")
def payloads() -> dict[str, dict]:
    with pytest.MonkeyPatch.context() as patch:
        _setup(patch)

        def analyzed(number: int, symbol: str) -> dict:
            patch.setattr(service, "uuid4", lambda: SimpleNamespace(hex=f"{number:032x}"))
            return _analyze("4H", symbol=symbol)

        found = {"loss": analyzed(1, "STRK"), "pegged": analyzed(2, "PAXG")}
    analysis = goldens._analysis
    return {
        **found,
        "evidence": analysis(),
        "tail": analysis(tail=True),
        "wide": analysis(book="wide"),
        "unusable": analysis(book="unusable"),
        "missing": analysis(book="missing"),
        "kill": analysis(kill=True),
        "claim": harness._analysis("1H", claim=True),
        "permission": harness._analysis("1W", permission=True),
    }


# ---- one tile


def test_a_tile_holds_what_the_backend_sent_and_nothing_else(payloads: dict) -> None:
    tiles = run_page("return Object.fromEntries(Object.entries(all).map(([name, one]) =>"
                     " [name, tileOf(one)]));", all=payloads)
    lamps = {
        "loss": CLEAR,
        "pegged": CLEAR,
        "evidence": CLEAR,
        "tail": {**CLEAR, "tail": "warning"},
        # A spread that was measured and is too wide: two findings.
        "wide": {**CLEAR, "liquidity": "warning", "cost": "warning"},
        # An order book that is missing or cannot be used is no finding: it was not measured.
        "unusable": {**CLEAR, "liquidity": "unmeasured", "cost": "unmeasured"},
        "missing": {**CLEAR, "liquidity": "unmeasured", "cost": "unmeasured"},
        "kill": CLEAR,
        "claim": CLEAR,
        "permission": CLEAR,
    }
    for name, payload in payloads.items():
        view, screen = payload["decision_view"], payload.get("first_screen") or {}
        data = screen.get("data")
        risk = payload.get("risk_line")
        expected_risk = None
        if risk:
            keys = ("figure", "validation_line") if risk["status"] == "AVAILABLE" else ("line",)
            expected_risk = {key: risk["display"][key] for key in keys}
        assert tiles[name] == {
            "run_id": payload["run_id"],
            "state": view["state"],
            "headline": view["headline"],
            "data": data and {key: data[key] for key in ("word", "tone", "text")},
            "no_trade": (screen.get("no_trade") or {}).get("headline"),
            "reference_close_utc": view["time"]["reference_close_utc"],
            "horizon_end_utc": view["time"]["horizon_end_utc"],
            "risk_line": expected_risk,
            "blocks": ((payload.get("board_display") or {}).get("falls") or {}).get("blocks"),
            "age": (payload.get("board_display") or {}).get("age"),
            "chances": payload.get("chances"),
            "lamps": lamps[name],
            "skill_not_demonstrated": name != "permission",
            "system": ["KILL_SWITCH"] if name == "kill" else [],
        }, name
        reasons = [block["block"] for block in view["gates"]["blocks"]]
        assert tiles[name]["skill_not_demonstrated"] is ("SKILL_NOT_DEMONSTRATED" in reasons), name
    assert tiles["loss"]["risk_line"]["figure"].endswith("%")
    assert tiles["loss"]["risk_line"]["validation_line"] == (
        "Not validated by UCPE (UCPE chưa kiểm chứng)."
    )
    assert list(tiles["pegged"]["risk_line"]) == ["line"]
    assert tiles["evidence"]["no_trade"] == NO_TRADE and tiles["evidence"]["risk_line"] is None
    # These have no first screen, or none with a NO_TRADE of its own: null, not a made-up text.
    assert tiles["claim"]["data"] is None and tiles["kill"]["no_trade"] is None
    # Every state the backend can send is known here.
    states = set(decision_view.STATE_COPY)
    source = app_code().split("const TILE_STATES = [")[1].split("];")[0]
    assert set(re.findall(r'"([A-Z_]+)"', source)) == states


def _changed(payload: dict, change: Any) -> dict:
    changed = copy.deepcopy(payload)
    change(changed)
    return changed


def _blocks(payload: dict) -> list[dict]:
    return payload["decision_view"]["gates"]["blocks"]


def _input_block(name: str) -> dict:
    return {"block": name, "kind": "SYSTEM_OR_DATA", "headline": "x", "detail": "x"}


def test_what_is_missing_or_unknown_gives_a_neutral_tile_never_a_clear_one(payloads: dict) -> None:
    clear, tail = payloads["evidence"], payloads["tail"]
    cases = {
        "an unknown state": (
            _changed(clear, lambda p: p["decision_view"].update(state="SOMETHING_NEW")),
            UNMEASURED,
        ),
        # What was reported stays reported.
        "an unknown state with a warning": (
            _changed(tail, lambda p: p["decision_view"].update(state="SOMETHING_NEW")),
            {**UNMEASURED, "tail": "warning"},
        ),
        "no view": (_changed(clear, lambda p: p.pop("decision_view")), UNMEASURED),
        "another view": (
            _changed(clear, lambda p: p["decision_view"].update(schema_version="v9")),
            UNMEASURED,
        ),
        "no gates": (_changed(clear, lambda p: p["decision_view"].pop("gates")), UNMEASURED),
        "gates without a list": (
            _changed(clear, lambda p: p["decision_view"]["gates"].update(blocks=None)),
            UNMEASURED,
        ),
        "no tail measure": (
            _changed(clear, lambda p: p.pop("tail_risk_state")),
            {**CLEAR, "tail": "unmeasured"},
        ),
        "a tail measure that failed": (
            _changed(clear, lambda p: p["tail_risk_state"].update(status="DEGRADED")),
            {**CLEAR, "tail": "unmeasured"},
        ),
        "no cost measure": (
            _changed(clear, lambda p: p["execution_realism"].pop("status")),
            {**CLEAR, "cost": "unmeasured"},
        ),
        "a liquidity gate a record cannot explain": (
            _changed(
                payloads["wide"],
                lambda p: [
                    block.update(kind="NOT_READABLE")
                    for block in _blocks(p)
                    if block["block"] == "LIQUIDITY_NOT_VIABLE"
                ],
            ),
            {**CLEAR, "liquidity": "unmeasured", "cost": "warning"},
        ),
        # Inputs that were not enough, or a source that was failing: no warning says nothing then.
        "inputs that were not enough": (
            _changed(clear, lambda p: _blocks(p).append(_input_block("EPISTEMIC_VOID"))),
            UNMEASURED,
        ),
        "a failing source beside a warning": (
            _changed(tail, lambda p: _blocks(p).append(_input_block("PROVIDER_DEGRADED"))),
            {**UNMEASURED, "tail": "warning"},
        ),
        "a system gate that is not about the inputs": (
            _changed(clear, lambda p: _blocks(p).append(_input_block("SHELTER_MODE_BLOCK"))),
            CLEAR,
        ),
        "a risk gate of a kind not known here": (
            _changed(tail, lambda p: [block.update(kind="NEW") for block in _blocks(p)]),
            {**CLEAR, "tail": "unmeasured"},
        ),
    }
    shapeless = [None, {}, [], "text", 7, {"decision_view": None}, {"first_screen": None},
                 {"decision_view": {"schema_version": "decision_view.v2", "gates": {
                     "schema_version": "gate_view.v1", "blocks": [None, 4, {}]}}},
                 {"first_screen": {"data": {"word": 3}, "no_trade": []}, "risk_line": []}]
    result = run_page(
        "return [known.map(tileOf), shapeless.map(tileOf)];",
        known=[payload for payload, _ in cases.values()],
        shapeless=shapeless,
    )
    for (name, (_, lamps)), tile in zip(cases.items(), result[0], strict=True):
        assert tile["lamps"] == lamps, name
        assert tile["no_trade"] == NO_TRADE, f"{name}: never dropped"
        if name.startswith(("an unknown", "no view", "another")):
            assert tile["state"] is None, name
        # The backend's own word stays with a state not known here; a view not known has none.
        view = cases[name][0].get("decision_view", {})
        known = view.get("schema_version") == "decision_view.v2"
        assert tile["headline"] == (view["headline"] if known else None), name
        # A reason that was not sent in a form known here is not claimed.
        assert tile["skill_not_demonstrated"] is not name.startswith(("no view", "another", "no g",
                                                                      "gates")), name
    empty = {
        **dict.fromkeys(("run_id", "state", "headline", "data", "no_trade")),
        **dict.fromkeys(("reference_close_utc", "horizon_end_utc", "risk_line", "blocks", "age")),
        "chances": None,
        "lamps": UNMEASURED,
        **{"skill_not_demonstrated": False, "system": []},
    }
    assert result[1] == [empty] * len(shapeless)


def test_a_loss_figure_is_never_told_without_its_validation_line(payloads: dict) -> None:
    loss = payloads["loss"]
    bare = _changed(loss, lambda p: p["risk_line"]["display"].pop("validation_line"))
    blank = _changed(loss, lambda p: p["risk_line"]["display"].update(validation_line=" "))
    missing = _changed(loss, lambda p: p.update(risk_line=None))
    tiles = run_page("return all.map((one) => tileOf(one).risk_line);", all=[bare, blank, missing])
    assert tiles == [None] * 3


def test_a_lamp_is_never_named_as_if_a_coin_were_safe() -> None:
    code = app_code()
    start = code.index("const TILE_STATES = [")
    block = code[start : code.index("// ---- The page's own words", start)]
    words = set(re.findall(r'"([a-z]+)"', block))
    assert {"warning", "unmeasured", "none"} <= words
    assert not words & {"good", "green", "safe", "clear", "fine"}
    # "ok" is one of the backend's own three tones of the data line, and nothing else here.
    assert block.count('"ok"') == 1 and '["ok", "warn", "bad"].includes(data.tone)' in block
    assert "It never means that a coin is safe" in " ".join(block.replace("//", "").split())


# ---- a run

# Every request waits until it is answered by hand; `told` is what the overview tells its drawing.
_RUN = r"""
  const RECEIPT = "/v1/analyze/receipt/";
  let waiting = [];
  let receipts = () => ({ status: 404, body: {} });
  serve = (path, options) => {
    if (path.startsWith(RECEIPT)) return receipts(decodeURIComponent(path.slice(RECEIPT.length)));
    if (path !== "/v1/analyze") return { status: 200, body: {} };
    const { symbol, timeframe } = JSON.parse(options.body);
    return new Promise((done) => waiting.push({ symbol, timeframe, done }));
  };
  const answer = ({ symbol, timeframe }, storage = "OK") => {
    const body = structuredClone(sample);
    body.run_id = `run_${symbol}_${timeframe}`;
    body.debug.persistence_status = storage;
    return { status: 200, body };
  };
  const refusal = (status, code, message) => ({ status, body: { detail: { error: { code,
    message } } } });
  // Answers what waits: by default every analysis is made.
  const reply = async (how = answer) => {
    for (const one of waiting.splice(0)) one.done(how(one));
    await settle();
  };
  const told = [];
  const onTile = (coin, timeframe, result) => told.push([coin, timeframe, result]);
  const asked = () => requests.filter((one) => one.path === "/v1/analyze").map((one) =>
    `${one.body.symbol} ${one.body.timeframe} ${one.body.analysis_mode}`);
  const receiptPaths = () => requests.filter((one) => one.path.startsWith(RECEIPT))
    .map((one) => one.path.slice(RECEIPT.length));
  const receiptsAsked = () => receiptPaths().length;
  const start = async (coins) => {
    const run = { result: null };
    void runOverview(coins, "METRICS_ONLY", onTile).then((result) => { run.result = result; });
    await settle();
    return run;
  };
  const shut = () => Boolean($("#start").disabled);
  // A clock moved by hand: no test waits.
  let timers = [];
  let timerIds = 0;
  globalThis.setTimeout = (callback, delay) => {
    timers.push({ id: ++timerIds, at: pageNow + delay, callback });
    return timerIds;
  };
  globalThis.clearTimeout = (id) => { timers = timers.filter((one) => one.id !== id); };
  const advance = async (ms) => {
    const end = pageNow + ms;
    for (;;) {
      const [next] = timers.filter((one) => one.at <= end).sort((x, y) => x.at - y.at);
      if (!next) break;
      timers = timers.filter((one) => one !== next);
      pageNow = next.at;
      next.callback();
      await settle();
    }
    pageNow = end;
  };
  // What is told of tiles, and the counts of saves last told for each coin.
  const tiles = () => told.filter(([, , result]) => !result.saves && !result.waiting &&
    !result.started);
  const counts = () => Object.fromEntries(told.filter(([, , result]) => result.saves)
    .map(([coin, , result]) => [coin, result.saves]));
  const waits = () => told.filter(([, , result]) => result.waiting)
    .map(([coin, frame, result]) => [coin, frame, result.waiting]);
  const receipt = (state) => (id) => ({ status: 200, body: {
    schema_version: "save_receipt.v1", run_id: id, state } });
  await type("#radarText", "AA/USDT");
  const signIn = async () => { await fire($("#loginForm"), "submit"); };
  await signIn();
  requests.length = 0;
"""


@pytest.fixture(scope="module")
def sample() -> dict:
    return goldens._analysis(storage="OK")


def _run(scenario: str, sample: dict, **data: Any) -> Any:
    return run_page(_RUN + scenario, sample=sample, **data)


def _names(coin: str) -> list[str]:
    return [f"{coin} {frame} METRICS_ONLY" for frame in FRAMES]


def test_coin_after_coin_six_timeframes_at_once_in_the_order_given(sample: dict) -> None:
    result = _run(
        """
  const out = { before: shut() };
  const run = await start(["ZZ", "AA", "ZZ"]);
  out.first = [asked(), tiles().length, shut()];
  // The answers come in another order; the next coin waits for the last of them.
  const last = waiting.shift();
  await reply();
  out.waits = [asked().length, tiles().map(([coin, frame]) => [coin, frame])];
  last.done(answer(last));
  await settle();
  out.second = asked().slice(6);
  await reply();
  out.over = [run.result, shut(), asked().length];
  out.told = tiles().map(([coin, frame, result]) => [coin, frame, Object.keys(result),
    result.tile.run_id]);
  out.kept = [overviewPayload("AA", "1W").run_id, overviewPayload("ZZ", "15m").run_id,
    overviewPayload("AA", "2H"), overviewPayload("BB", "1H")];
  out.asItCame = overviewPayload("AA", "4H");
  return out;
""",
        sample,
    )
    assert result["before"] is False
    assert result["first"] == [_names("ZZ"), 0, True]
    assert result["waits"] == [6, [["ZZ", frame] for frame in FRAMES[1:]]]
    assert result["second"] == _names("AA"), "no coin twice, and none ranked"
    assert result["over"] == ["DONE", False, 12]
    order = [("ZZ", frame) for frame in [*FRAMES[1:], "15m"]] + [("AA", one) for one in FRAMES]
    assert result["told"] == [[coin, one, ["tile"], f"run_{coin}_{one}"] for coin, one in order]
    assert result["kept"] == ["run_AA_1W", "run_ZZ_15m", None, None]
    sent = copy.deepcopy(sample)
    sent["run_id"] = "run_AA_4H"
    assert result["asItCame"] == sent, "the whole answer, as the backend sent it"


def test_at_most_five_coins_are_asked_for(sample: dict) -> None:
    result = _run(
        """
  const run = await start(["A", "B", "C", "D", "E", "F", "G"]);
  for (let coin = 0; coin < 7; coin += 1) await reply();
  const none = await start([]);
  return [run.result, new Set(asked().map((one) => one[0])).size, asked().length, none.result];
""",
        sample,
    )
    assert result == ["DONE", 5, 30, "DONE"]


def test_one_press_one_run(sample: dict) -> None:
    result = _run(
        """
  const out = [];
  const run = await start(["AA"]);
  out.push((await start(["BB"])).result);
  await fire($("#start"), "click");
  out.push(requests.filter((one) => one.method === "POST").length);
  await reply();
  out.push(run.result);
  // And while the page's own button runs one, no other starts.
  void fire($("#start"), "click");
  await settle();
  out.push((await start(["CC"])).result, asked().filter((one) => one.startsWith("CC")).length);
  return out;
""",
        sample,
    )
    assert result == ["BUSY", 6, "DONE", "BUSY", 0]


def test_a_failed_tile_stops_no_other_one(sample: dict) -> None:
    result = _run(
        """
  const broken = {
    "1H": refusal(503, "PROVIDER_DEGRADED", "No live public provider produced valid data."),
    "4H": { status: 500, body: {} },
    "1D": null,
    "1W": { status: 200, body: "no analysis" },
    "1M": refusal(400, "INVALID_SYMBOL", "Unsupported spot USDT symbol."),
  };
  const run = await start(["AA", "BB"]);
  await reply((one) => one.timeframe in broken ? broken[one.timeframe] : answer(one));
  await reply();
  return [run.result, tiles().map(([coin, frame, result]) => [coin, frame,
    result.failed ?? "tile"]), [...overviewPayloads.get("AA").keys()], counts().AA];
""",
        sample,
    )
    unreached = "Unable to reach the service. Check your connection and try again."
    failed = {
        "1H": ["No live public provider produced valid data.", "PROVIDER_DEGRADED"],
        "4H": ["Request failed", None],
        "1D": [unreached, None],
        "1W": ["Analysis failed.", None],
        "1M": ["Unsupported spot USDT symbol.", "INVALID_SYMBOL"],
    }
    assert result[0] == "DONE"
    told = {
        (coin, frame): what if what == "tile" else [what["message"], what["code"]]
        for coin, frame, what in result[1]
    }
    assert len(told) == len(result[1]) == 12
    assert told == {
        ("AA", "15m"): "tile",
        **{("AA", frame): what for frame, what in failed.items()},
        **{("BB", frame): "tile" for frame in FRAMES},
    }
    assert result[2] == ["15m"], "only an answer is kept"
    assert result[3] == _counts(unknown=1), "an analysis that was not made has no save"


def test_a_coin_no_exchange_knows_is_one_state_of_the_coin(sample: dict) -> None:
    result = _run(
        """
  const run = await start(["NOPE", "AA"]);
  await reply(() => refusal(400, "INVALID_SYMBOL", "Unsupported spot USDT symbol."));
  await reply();
  return [run.result, tiles().map(([coin, frame, result]) => [coin, frame,
    result.refused ?? Object.keys(result)[0]]), Object.keys(counts())];
""",
        sample,
    )
    refused = {
        "message": "Unsupported spot USDT symbol.",
        "code": "INVALID_SYMBOL",
        "missing": False,
        "chances": None,
    }
    assert result == [
        "DONE",
        [["NOPE", None, refused], *[["AA", frame, "tile"] for frame in FRAMES]],
        ["AA"],
    ]


def test_a_tile_that_cannot_be_drawn_stops_no_other_one(sample: dict) -> None:
    result = _run(
        """
  const seen = [];
  const errors = [];
  console.error = (error) => errors.push(error.message);
  const run = runOverview(["AA", "BB"], "NEWS_ADDON", (coin, frame, result) => {
    if (result.tile) seen.push(`${coin} ${frame}`);
    throw new Error("no canvas");
  });
  await settle();
  await reply();
  await reply();
  return [await run, seen.length, new Set(errors).size, shut(), asked()[0], receiptsAsked()];
""",
        sample,
    )
    assert result == ["DONE", 12, 1, False, "AA 15m NEWS_ADDON", 12]


@pytest.mark.parametrize("how", ["sign-out", "expired", "left"])
def test_an_overview_that_is_over_asks_for_no_analysis_and_tells_nothing(
    sample: dict, how: str
) -> None:
    """The walk over its saves goes on when it is merely left: the backend goes on saving, and the
    next overview needs the number. With the session it stops at once."""

    result = _run(
        """
  receipts = receipt("PENDING");
  const run = await start(["AA", "BB"]);
  // One tile has come, and its save is still under way.
  const first = waiting.shift();
  first.done(answer(first));
  await settle();
  const out = { before: [tiles().length, counts().AA.pending, receiptsAsked()] };
  const said = told.length;
  if (how === "sign-out") await fire($("#logoutButton"), "click");
  if (how === "left") leaveOverview();
  if (how === "expired") {
    waiting.shift().done({ status: 401, body: {} });
    await settle();
  }
  out.free = shut();
  await reply();
  await advance(2000);
  out.after = [told.length - said, asked().length, run.result, receiptsAsked()];
  receipts = receipt("SAVED");
  await advance(200000);
  out.end = [told.length - said, asked().length, receiptsAsked(), overviewSaves.pending()];
  out.kept = [overviewPayloads.size, overviewPayload("AA", "1M")];
  out.signedOut = hidden("#workspace");
  return out;
""",
        sample,
        how=how,
    )
    assert result["before"] == [1, 1, 1]
    assert result["free"] is False
    left = how == "left"
    assert result["after"] == [0, 6, "LEFT", 3 if left else 1], "no BB, and nothing is told"
    assert result["end"] == [0, 6, 9 if left else 1, 0]
    assert result["signedOut"] is not left
    # A session's answers go with it; what a person merely left stays until the next overview.
    assert result["kept"] == [1 if left else 0, None]


def test_a_new_overview_after_one_that_was_left_hears_nothing_of_it(sample: dict) -> None:
    result = _run(
        """
  const old = await start(["AA", "BB"]);
  const late = waiting.splice(0);
  leaveOverview();
  const next = await start(["CC"]);
  for (const one of late) one.done(answer(one));
  await settle();
  const out = [old.result, told.filter(([coin]) => coin !== null).length, shut(),
    [...overviewPayloads.keys()]];
  await reply();
  out.push(next.result, tiles().map(([coin]) => coin), Object.keys(counts()), shut(),
    asked().length);
  return out;
""",
        sample,
    )
    assert result == [
        *("LEFT", 0, True, ["CC"]),
        *("DONE", ["CC"] * 6, ["CC"], False, 12),
    ]


# ---- the walk over the saves


def _counts(**states: int) -> dict[str, int]:
    names = ("saved", "session", "pending", "failed", "unknown", "not_retained")
    return {**dict.fromkeys(names, 0), **states}


def test_one_walk_asks_for_one_save_at_a_time_in_the_order_of_the_answers(sample: dict) -> None:
    result = _run(
        """
  const saved = new Set();
  let open = 0;
  let most = 0;
  receipts = async (id) => {
    open += 1;
    most = Math.max(most, open);
    await new Promise((done) => setImmediate(done));
    open -= 1;
    return receipt(saved.has(id) ? "SAVED" : "PENDING")(id);
  };
  await start(["AA"]);
  const out = [];
  // It starts with the first answer.
  const one = waiting.splice(3, 1)[0];
  one.done(answer(one));
  await settle();
  out.push(receiptPaths());
  await reply();
  out.push(receiptsAsked(), counts().AA);
  await advance(999);
  out.push(receiptsAsked());
  await advance(1);
  out.push(receiptsAsked());
  // The first is saved: it is never asked for again, and the next one is asked for at once.
  saved.add("run_AA_1D");
  saved.add("run_AA_15m");
  await advance(1000);
  out.push(receiptPaths().slice(2), counts().AA);
  for (const frame of singleTimeframes) saved.add(`run_AA_${frame}`);
  await advance(60000);
  out.push(receiptPaths().slice(5), counts().AA, most, overviewSaves.pending());
  return out;
""",
        sample,
    )
    assert result[0] == ["run_AA_1D"], "the first answer, whatever its timeframe"
    assert result[1:5] == [1, _counts(pending=6), 1, 2], "the same one again after a second"
    assert result[5] == ["run_AA_1D", "run_AA_15m", "run_AA_1H"]
    assert result[6] == _counts(saved=2, pending=4)
    assert result[7] == [f"run_AA_{frame}" for frame in ("1H", "4H", "1W", "1M")]
    assert result[8:] == [_counts(saved=6), 1, 0]


def test_the_counts_are_told_for_each_coin_whenever_they_change(sample: dict) -> None:
    """Every state is the backend's own; a save it does not know, or a receipt that makes no sense,
    is unknown at once, and the walk goes on to the next."""

    result = _run(
        """
  const states = { "15m": "SAVED", "1H": "FAILED", "4H": "NOT_RETAINED", "1D": "ARCHIVED" };
  receipts = (id) => {
    const [, coin, frame] = id.split("_");
    if (coin === "BB") return receipt("SAVED")(id);
    if (frame === "1W") return { status: 404, body: {} };
    if (frame === "1M") return { status: 200, body: {} };
    return receipt(states[frame])(id);
  };
  const run = await start(["AA", "BB"]);
  await reply();
  const first = told.filter(([, , result]) => result.saves).map(([, , result]) => result.saves);
  await reply();
  return [run.result, first.at(-1), counts(), receiptPaths(), told.every(([coin, frame, result]) =>
    !result.saves || frame === null), first.every((one, at) => !at ||
    JSON.stringify(one) !== JSON.stringify(first[at - 1]))];
""",
        sample,
    )
    mixed = _counts(saved=1, failed=1, not_retained=1, unknown=3)
    assert result[0] == "DONE"
    assert result[1] == mixed and result[2] == {"AA": mixed, "BB": _counts(saved=6)}
    order = [f"run_{coin}_{frame}" for coin in ("AA", "BB") for frame in FRAMES]
    assert result[3] == order, "each asked for once, in the order of the answers"
    assert result[4:] == [True, True]


@pytest.mark.parametrize("failure", ["null", "{status: 500, body: {}}", "{status: 502, body: null}",
                                     "{status: 503, body: {}}", "{status: 429, body: {}}"])
def test_no_answer_to_a_receipt_says_nothing_of_the_save(sample: dict, failure: str) -> None:
    """A phone's network that flaps, or a server in trouble: the saves stay open, and thirty more
    are not sent beside them. Once there is an answer again, it counts."""

    result = _run(
        f"""
  receipts = () => ({failure});
"""
        + """
  await start(["AA", "BB"]);
  await reply();
  await reply();
  const next = await start(["CC"]);
  await advance(30000);
  const out = [counts(), next.result, waits().at(-1), asked().length, receiptsAsked()];
  receipts = receipt("SAVED");
  await advance(1000);
  // All twelve are saved: only the six new analyses count.
  out.push(overviewSaves.pending(), asked().slice(12));
  return out;
""",
        sample,
    )
    assert result[0] == {coin: _counts(pending=6) for coin in ("AA", "BB")}
    assert result[1:4] == [None, [None, None, 12], 12]
    assert result[4] == 31, "one request a second, whatever is open"
    assert result[5:] == [6, _names("CC")]


def test_no_answer_is_given_up_with_the_others_after_ninety_seconds(sample: dict) -> None:
    result = _run(
        """
  receipts = () => null;
  await start(["AA"]);
  await reply();
  await advance(89999);
  const out = [counts().AA];
  await advance(1);
  out.push(counts().AA, overviewSaves.pending());
  const before = receiptsAsked();
  await advance(60000);
  return [...out, receiptsAsked() - before];
""",
        sample,
    )
    assert result == [_counts(pending=6), _counts(unknown=6), 0, 0]


def test_one_receipt_without_an_answer_does_not_hide_the_others(sample: dict) -> None:
    result = _run(
        """
  receipts = (id) => id === "run_AA_15m" ? { status: 500, body: {} } : receipt("SAVED")(id);
  await start(["AA"]);
  await reply();
  await advance(1000);
  return [counts().AA, receiptPaths().slice(0, 6)];
""",
        sample,
    )
    assert result[0] == _counts(saved=5, pending=1)
    assert result[1] == [f"run_AA_{frame}" for frame in FRAMES]


_SIGN_OUT = """
  // The sign-out waits for `out(status)`; everything else is answered as ever.
  let out = null;
  const usual = serve;
  let outs = 0;
  serve = (path, options) => {
    if (path !== "/v1/auth/logout") return usual(path, options);
    outs += 1;
    return new Promise((done) => { out = (status) => done(status ? { status, body: {} } : null); });
  };
"""


@pytest.mark.parametrize("answer", [200, 401])
def test_from_the_press_on_the_sign_out_nothing_more_is_analysed(
    sample: dict, answer: int
) -> None:
    result = _run(
        _SIGN_OUT
        + """
  const run = await start(["AA", "BB"]);
  void fire($("#logoutButton"), "click");
  await settle();
  // The coin in flight is answered before the sign-out is.
  await reply();
  await advance(5000);
  const seen = [asked().length, hidden("#workspace")];
  // A second press asks for no second sign-out.
  void fire($("#logoutButton"), "click");
  await settle();
  out(status);
  await settle();
  await advance(1000);
  return [...seen, outs, asked().length, run.result, hidden("#workspace"), waiting.length,
    analysisActive, signingOut];
""",
        sample,
        status=answer,
    )
    assert result == [6, False, 1, 6, "LEFT", True, 0, False, None]


@pytest.mark.parametrize("answer", [500, 0])
def test_a_sign_out_that_failed_lets_the_run_go_on_where_it_stood(
    sample: dict, answer: int
) -> None:
    result = _run(
        _SIGN_OUT
        + """
  receipts = receipt("SAVED");
  const run = await start(["AA", "BB"]);
  void fire($("#logoutButton"), "click");
  await settle();
  await reply();
  const seen = [asked().length];
  out(status);
  await settle();
  seen.push(asked().slice(6));
  await reply();
  await advance(1000);
  return [...seen, run.result, tiles().length, counts(), shut(), $("#sessionStatus").textContent];
""",
        sample,
        status=answer,
    )
    assert result[:4] == [6, _names("BB"), "DONE", 12], "every cell has its answer"
    assert result[4] == {coin: _counts(saved=6) for coin in ("AA", "BB")}
    assert result[5:] == [False, "Log out failed — you are still signed in."]


def test_what_is_open_ninety_seconds_after_the_last_answer_is_unknown(sample: dict) -> None:
    result = _run(
        """
  receipts = receipt("PENDING");
  await start(["AA", "BB"]);
  await reply();
  await advance(60000);
  await reply();
  const out = [counts()];
  await advance(89999);
  out.push(counts(), overviewSaves.pending());
  await advance(1);
  out.push(counts(), overviewSaves.pending());
  const before = receiptsAsked();
  await advance(600000);
  out.push(receiptsAsked() - before);
  return out;
""",
        sample,
    )
    waiting = {coin: _counts(pending=6) for coin in ("AA", "BB")}
    assert result[0] == result[1] == waiting and result[2] == 12
    assert result[3] == {coin: _counts(unknown=6) for coin in ("AA", "BB")}
    assert result[4:] == [0, 0], "and the walk is over"


def test_a_receipt_that_never_answers_holds_nothing_up_for_good(sample: dict) -> None:
    result = _run(
        """
  receipts = () => new Promise(() => {});
  await start(["AA"]);
  await reply();
  await advance(90000);
  const out = [counts().AA, receiptsAsked()];
  receipts = receipt("SAVED");
  await start(["BB"]);
  await reply();
  out.push(counts().BB, receiptsAsked());
  return out;
""",
        sample,
    )
    assert result == [_counts(unknown=6), 1, _counts(saved=6), 7]


@pytest.mark.parametrize(
    ("each", "all_done", "most"),
    # Two workers, `each` second a save: measured, all thirty were done after 16 s, 31 s and, with
    # news, 33 s. The answers take 7 s.
    [(1.05, 16, 47), (2.05, 31, 62), (2.2, 33, 64)],
)
def test_how_many_receipts_a_whole_overview_asks_for(
    sample: dict, each: float, all_done: int, most: int
) -> None:
    """Thirty, and one more for each second in which nothing new was saved. A card's own way of
    asking would have made up to 120, and stopped before the end."""

    result = _run(
        """
  const done = new Map();
  const workers = [0, 0];
  receipts = (id) => receipt(done.get(id) <= pageNow ? "SAVED" : "PENDING")(id);
  const run = await start(["A", "B", "C", "D", "E"]);
  const began = pageNow;
  for (let coin = 0; coin < 5; coin += 1) {
    await advance(1400);
    await reply((one) => {
      const worker = workers[0] <= workers[1] ? 0 : 1;
      workers[worker] = Math.max(workers[worker], pageNow) + each * 1000;
      done.set(`run_${one.symbol}_${one.timeframe}`, workers[worker]);
      return answer(one);
    });
  }
  const ended = (Math.max(...workers) - began) / 1000;
  await advance(120000);
  return [run.result, Math.round(ended), Object.values(counts()), receiptsAsked()];
""",
        sample,
        each=each,
    )
    assert result[:3] == ["DONE", pytest.approx(all_done, abs=1.5), [_counts(saved=6)] * 5]
    assert 30 <= result[3] <= most, result[3]


# ---- a second press


def test_an_overview_waits_until_no_more_than_six_saves_are_open(sample: dict) -> None:
    result = _run(
        """
  let saved = 0;
  // One more is saved with every second.
  receipts = (id) => receipt(receiptOrder.indexOf(id) < saved ? "SAVED" : "PENDING")(id);
  const receiptOrder = ["AA", "BB"].flatMap((coin) => singleTimeframes.map((frame) =>
    `run_${coin}_${frame}`));
  await start(["AA", "BB"]);
  await reply();
  await reply();
  const out = { open: overviewSaves.pending() };
  told.length = 0;
  const count = asked().length;
  const run = await start(["CC"]);
  out.waiting = [waits(), shut(), asked().length - count, run.result];
  out.busy = (await start(["DD"])).result;
  for (let second = 0; second < 5; second += 1) { saved += 1; await advance(1000); }
  out.seven = [waits().at(-1), asked().length - count];
  saved += 1;
  await advance(1000);
  out.started = [overviewSaves.pending() - 6, asked().slice(count)];
  // While it waited, the overview before was told of its saves; from here on it is told nothing.
  out.before = [counts(), told.filter(([coin]) => coin !== null).length];
  const toldBefore = told.length;
  await reply();
  out.done = [run.result, shut(), waits().length];
  // One walk for all: what the overview before left open is asked for first.
  saved = 12;
  const from = receiptsAsked();
  receipts = receipt("SAVED");
  await advance(1000);
  out.rest = receiptPaths().slice(from);
  out.after = [...new Set(told.slice(toldBefore).map(([coin]) => coin))];
  return out;
""",
        sample,
    )
    assert result["open"] == 12
    assert result["waiting"] == [[[None, None, 12]], True, 0, None]
    assert result["busy"] == "BUSY"
    assert result["seven"] == [[None, None, 7], 0]
    # Six are open: it starts, and the six it analyses now are to be saved as well.
    assert result["started"] == [6, _names("CC")]
    assert result["before"] == [{"AA": _counts(saved=6)}, 6]
    assert result["done"] == ["DONE", False, 6], "12 to 7, each told once"
    assert result["after"] == ["CC"]
    rest = [f"run_BB_{frame}" for frame in FRAMES] + [f"run_CC_{frame}" for frame in FRAMES]
    assert result["rest"] == rest


@pytest.mark.parametrize("how", ["left", "sign-out"])
def test_leaving_ends_the_wait_at_once(sample: dict, how: str) -> None:
    result = _run(
        """
  receipts = receipt("PENDING");
  await start(["AA", "BB"]);
  await reply();
  await reply();
  const run = await start(["CC"]);
  const out = [run.result, shut()];
  if (how === "left") leaveOverview();
  else await fire($("#logoutButton"), "click");
  await settle();
  out.push(run.result, shut(), asked().length, overviewPayloads.size);
  if (how === "sign-out") return out;
  // Pressed again in the same moment, it waits anew, and hears when the saves are done.
  const again = await start(["DD"]);
  leaveOverview();
  const last = await start(["EE"]);
  out.push(again.result);
  receipts = receipt("SAVED");
  await advance(1000);
  out.push(last.result, asked().at(-1));
  return out;
""",
        sample,
        how=how,
    )
    # What was left stays readable until the next one really starts; a session's answers do not.
    kept = 2 if how == "left" else 0
    assert result[:6] == [None, True, "LEFT", False, 12, kept]
    assert result[6:] == (["LEFT", None, "EE 1M METRICS_ONLY"] if how == "left" else [])


def test_a_press_that_is_given_up_leaves_the_overview_before_as_it_was(sample: dict) -> None:
    result = _run(
        _FAILED
        + """
  receipts = receipt("PENDING");
  const see = () => [[...overviewPayloads].map(([coin, answers]) => [coin, [...answers.keys()]]),
    counts(), overviewSaves.pending()];
  await start(["AA", "BB"]);
  await reply(partly);
  await reply();
  const out = { before: see() };
  let sent = asked().length;
  const run = await start(["CC"]);
  // While it waits: nothing else starts, and nothing of the overview before is asked for again.
  out.waiting = [run.result, shut(), see(), (await start(["DD"])).result,
    (await again("AA", "1H")).result, asked().length - sent];
  cancelOverviewWait();
  out.free = shut();
  await settle();
  out.givenUp = [run.result, see(), asked().length - sent];
  // It hears of its saves, and what failed in it can be asked for again.
  receipts = receipt("SAVED");
  await advance(1000);
  out.saves = counts();
  const press = await again("AA", "1H");
  await reply();
  out.again = [press.result, asked().slice(sent), counts().AA, overviewPayload("AA", "1H").run_id];
  // The next press starts as ever.
  sent = asked().length;
  const next = await start(["EE"]);
  await reply();
  out.next = [next.result, asked().length - sent, [...overviewPayloads.keys()]];
  return out;
""",
        sample,
    )
    free, busy = False, True
    kept = [["AA", ["15m", "4H", "1D", "1W"]], ["BB", FRAMES]]
    before = [kept, {"AA": _counts(pending=4), "BB": _counts(pending=6)}, 10]
    assert result["before"] == before
    assert result["waiting"] == [None, busy, before, "BUSY", "BUSY", 0]
    assert result["free"] == free, "at once"
    assert result["givenUp"] == ["LEFT", before, 0]
    assert result["saves"] == {"AA": _counts(saved=4), "BB": _counts(saved=6)}
    one_more = [["AA 1H METRICS_ONLY"], _counts(saved=5), "run_AA_1H"]
    assert result["again"] == ["DONE", *one_more]
    assert result["next"] == ["DONE", 6, ["EE"]]


def test_a_press_after_one_that_was_given_up_waits_anew(sample: dict) -> None:
    result = _run(
        """
  receipts = receipt("PENDING");
  await start(["AA", "BB"]);
  await reply();
  await reply();
  const first = await start(["CC"]);
  cancelOverviewWait();
  const second = await start(["DD"]);
  const out = [first.result, second.result, shut(), asked().length];
  receipts = receipt("SAVED");
  await advance(1000);
  out.push(asked().slice(12));
  await reply();
  return [...out, second.result, shut()];
""",
        sample,
    )
    assert result == ["LEFT", None, True, 12, _names("DD"), "DONE", False]


def test_giving_up_a_wait_stops_nothing_that_has_started(sample: dict) -> None:
    result = _run(
        _FAILED
        + """
  const out = [];
  cancelOverviewWait();
  out.push(shut());
  const run = await start(["AA", "BB"]);
  cancelOverviewWait();
  out.push(shut());
  await reply(partly);
  await reply();
  out.push(run.result, tiles().length);
  const press = await again("AA", "1H");
  cancelOverviewWait();
  out.push(shut());
  await reply();
  out.push(press.result, shut());
  void fire($("#start"), "click");
  await settle();
  cancelOverviewWait();
  return [...out, shut()];
""",
        sample,
    )
    free, busy = False, True
    assert result == [free, busy, "DONE", 12, busy, "DONE", free, busy]


def test_a_wait_is_never_longer_than_the_walk(sample: dict) -> None:
    result = _run(
        """
  receipts = receipt("PENDING");
  await start(["AA", "BB"]);
  await reply();
  await reply();
  await start(["CC"]);
  await advance(89999);
  const out = [asked().length];
  await advance(1);
  out.push(asked().length, waits());
  return out;
""",
        sample,
    )
    assert result == [12, 18, [[None, None, 12]]]


def test_what_a_left_overview_still_analyses_counts_until_it_is_known(sample: dict) -> None:
    result = _run(
        """
  receipts = receipt("PENDING");
  await start(["AA", "BB"]);
  await reply();
  const out = [overviewSaves.pending()];
  leaveOverview();
  const said = told.length;
  // BB is being analysed for no one, and will be saved all the same: twelve, so the next waits.
  const run = await start(["CC"]);
  out.push(waits(), asked().length);
  // One of the six fails: it has no save.
  waiting.shift().done({ status: 500, body: {} });
  await settle();
  out.push(waits().at(-1));
  // Another is answered, and its save is open now: the number is the same, and is not told again.
  const one = waiting.shift();
  one.done(answer(one));
  await settle();
  out.push(waits().length);
  receipts = receipt("SAVED");
  await reply();
  await advance(1000);
  out.push(asked().slice(12), Object.keys(counts()), told.slice(said).every(([coin]) =>
    coin === null));
  return out;
""",
        sample,
    )
    assert result[:5] == [12, [[None, None, 12]], 12, [None, None, 11], 2]
    assert result[5:] == [_names("CC"), ["AA"], True]


# ---- one analysis that failed, asked for again


# AA is analysed; its 1H and 1M fail. `again` asks for one of them once more.
_FAILED = """
  receipts = receipt("SAVED");
  const lost = refusal(503, "PROVIDER_DEGRADED", "No live public provider produced valid data.");
  const partly = (one) => ["1H", "1M"].includes(one.timeframe) ? lost : answer(one);
  const again = async (coin, timeframe) => {
    const press = { result: null };
    void askOverviewAgain(coin, timeframe).then((result) => { press.result = result; });
    await settle();
    return press;
  };
  const failing = async () => { const run = await start(["AA"]); await reply(partly); return run; };
"""


def test_one_failed_analysis_is_asked_for_again_alone(sample: dict) -> None:
    result = _run(
        _FAILED
        + """
  const run = runOverview(["AA"], "NEWS_ADDON", onTile);
  await settle();
  await reply(partly);
  const out = { first: [await run, counts().AA, overviewPayload("AA", "1H")] };
  const [said, sent, walked] = [told.length, asked().length, receiptsAsked()];
  const press = await again("AA", "1H");
  out.asked = [asked().slice(sent), told.length - said, shut(), press.result];
  await reply();
  out.done = [press.result, shut(), told.slice(said, said + 1).map(([coin, frame, one]) =>
    [coin, frame, one.tile.run_id]), overviewPayload("AA", "1H").run_id];
  out.saves = [counts().AA, receiptPaths().slice(walked), asked().length - sent];
  // It has its answer now: it is not asked for a third time.
  out.third = [(await again("AA", "1H")).result, asked().length - sent];
  return out;
""",
        sample,
    )
    assert result["first"] == ["DONE", _counts(saved=4), None]
    assert result["asked"] == [["AA 1H NEWS_ADDON"], 0, True, None], "that one, no other"
    assert result["done"] == ["DONE", False, [["AA", "1H", "run_AA_1H"]], "run_AA_1H"]
    assert result["saves"] == [_counts(saved=5), ["run_AA_1H"], 1], "one more save of the same run"
    assert result["third"] == ["NOTHING", 1]


def _failed(message: str, code: str | None) -> dict:
    return {"message": message, "code": code, "missing": False, "chances": None}


def test_an_analysis_that_fails_again_can_be_asked_for_once_more(sample: dict) -> None:
    result = _run(
        _FAILED
        + """
  await failing();
  told.length = 0;
  const out = [];
  const nowhere = refusal(400, "INVALID_SYMBOL", "Unsupported spot USDT symbol.");
  for (const how of [lost, null, nowhere]) {
    const press = await again("AA", "1M");
    await reply(() => how);
    out.push([press.result, told.splice(0), shut()]);
  }
  const press = await again("AA", "1M");
  await reply();
  return [out, press.result, tiles().length, counts().AA];
""",
        sample,
    )
    told = [
        ("No live public provider produced valid data.", "PROVIDER_DEGRADED"),
        ("Unable to reach the service. Check your connection and try again.", None),
        ("Unsupported spot USDT symbol.", "INVALID_SYMBOL"),
    ]
    free = False
    # Nothing but that tile is told of: there is no save, and the coin is not refused by one answer.
    assert result[0] == [
        ["DONE", [["AA", "1M", {"failed": _failed(message, code)}]], free]
        for message, code in told
    ]
    assert result[1:] == ["DONE", 1, _counts(saved=5)]


def test_nothing_is_asked_for_again_while_another_analysis_runs(sample: dict) -> None:
    result = _run(
        _FAILED
        + """
  const out = [];
  const note = async (name) => {
    const count = asked().length;
    out.push([name, (await again("AA", "1H")).result, asked().length - count]);
  };
  const run = await start(["AA", "BB"]);
  await reply(partly);
  await note("the overview itself");
  await reply();
  out.push(run.result);
  void fire($("#start"), "click");
  await settle();
  await note("another press");
  await reply(partly);
  const other = await again("AA", "1M");
  await note("another one asked for again");
  // And while one is asked for again, nothing else starts.
  out.push((await start(["CC"])).result);
  const sent = asked().length;
  await fire($("#start"), "click");
  out.push(asked().length - sent);
  await reply();
  out.push(other.result);
  return out;
""",
        sample,
    )
    assert result == [
        ["the overview itself", "BUSY", 0],
        "DONE",
        ["another press", "BUSY", 0],
        ["another one asked for again", "BUSY", 0],
        *("BUSY", 0, "DONE"),
    ]


def test_only_what_failed_in_this_overview_is_asked_for_again(sample: dict) -> None:
    result = _run(
        _FAILED
        + """
  const run = await start(["AA", "NOPE"]);
  await reply(partly);
  await reply(() => refusal(400, "INVALID_SYMBOL", "Unsupported spot USDT symbol."));
  const [said, sent] = [told.length, asked().length];
  const out = [run.result];
  for (const [coin, frame] of [["AA", "15m"], ["AA", "2H"], ["NOPE", "1H"], ["BB", "1H"]]) {
    out.push((await again(coin, frame)).result);
  }
  return [...out, told.length - said, asked().length - sent, shut()];
""",
        sample,
    )
    assert result == ["DONE", *["NOTHING"] * 4, 0, 0, False]


@pytest.mark.parametrize("how", ["sign-out", "left", "expired"])
def test_nothing_is_asked_for_again_once_the_overview_is_over(sample: dict, how: str) -> None:
    result = _run(
        _FAILED
        + """
  const end = async () => {
    if (how === "left") leaveOverview();
    if (how === "sign-out") await fire($("#logoutButton"), "click");
    if (how === "expired") {
      const kept = serve;
      serve = () => ({ status: 401, body: {} });
      await loadSystemStatus();
      serve = kept;
    }
    await settle();
  };
  await failing();
  // In the middle: it is told to no one, and another analysis may start at once.
  let [said, sent, walked] = [told.length, asked().length, receiptsAsked()];
  const press = await again("AA", "1H");
  await end();
  const out = { free: shut() };
  await reply();
  await advance(5000);
  out.middle = [press.result, told.length - said, asked().length - sent,
    receiptsAsked() - walked, overviewPayload("AA", "1H"), shut()];
  // Afterwards: nothing is asked for.
  out.after = [(await again("AA", "1M")).result, asked().length - sent, shut()];
  if (how !== "left") {
    await signIn();
    out.nextSession = [(await again("AA", "1M")).result, asked().length - sent];
  }
  return out;
""",
        sample,
        how=how,
    )
    free = False
    left = how == "left"
    assert result["free"] == free
    # The backend saves it all the same: the walk asks for that, unless the session has ended.
    assert result["middle"] == ["LEFT", 0, 1, 1 if left else 0, None, free]
    assert result["after"] == ["LEFT", 1, free]
    assert result.get("nextSession") == (None if left else ["LEFT", 1])


def test_a_save_asked_for_again_joins_the_walk_and_has_its_own_ninety_seconds(sample: dict) -> None:
    result = _run(
        _FAILED
        + """
  receipts = receipt("PENDING");
  await failing();
  await advance(80000);
  await again("AA", "1H");
  await advance(5000);
  await reply();
  const out = [counts().AA, overviewSaves.pending()];
  await advance(4999);
  out.push(counts().AA.unknown);
  await advance(1);
  // Ninety seconds after the run: its four are given up, the one of a moment ago is not.
  out.push(counts().AA);
  const from = receiptsAsked();
  await advance(3000);
  out.push([...new Set(receiptPaths().slice(from - 1))]);
  await advance(81999);
  out.push(counts().AA.pending);
  await advance(1);
  out.push(counts().AA, overviewSaves.pending());
  const before = receiptsAsked();
  await advance(600000);
  out.push(receiptsAsked() - before);
  return out;
""",
        sample,
    )
    assert result[:3] == [_counts(pending=5), 5, 0]
    assert result[3] == _counts(pending=1, unknown=4)
    assert result[4] == ["run_AA_1H"], "one walk, and only for what is open"
    assert result[5:] == [1, _counts(unknown=5), 0, 0]


def test_every_overview_tells_once_when_it_starts(sample: dict) -> None:
    """After a wait too: until then the overview before keeps its answers and hears of its saves."""

    result = _run(
        """
  receipts = receipt("PENDING");
  const starts = () => told.filter(([, , result]) => result.started);
  await start(["AA", "BB"]);
  const out = [starts(), told[0]];
  await reply();
  await reply();
  told.length = 0;
  await start(["CC"]);
  out.push([starts().length, overviewPayloads.size]);
  receipts = receipt("SAVED");
  await advance(1000);
  const at = told.findIndex(([, , result]) => result.started);
  out.push([starts().length, told.slice(at).filter(([coin]) => coin !== null).length,
    [...overviewPayloads.keys()]]);
  // Nothing starts for a press that is refused or given up.
  await start(["DD"]);
  out.push(starts().length);
  return out;
""",
        sample,
    )
    started = [None, None, {"started": True}]
    assert result == [[started], started, [0, 2], [1, 0, ["CC"]], 1]


def test_a_coin_with_too_few_candles_lacks_data_and_did_not_fail(sample: dict) -> None:
    """The backend answers it as an error (no exchange gave valid data) and names why, exchange by
    exchange. Only when every one of them names too few candles is it missing data."""

    result = _run(
        """
  const short = "INSUFFICIENT_DATA: Insufficient candle history.";
  const down = "PROVIDER_DEGRADED: Provider public request failed: HTTP 500.";
  const why = (failures) => {
    const answer = refusal(503, "PROVIDER_DEGRADED", "No live public provider.");
    answer.body.detail.error.provider_state_snapshot = failures &&
      { data_quality: { provider_failures: failures } };
    return answer;
  };
  const frames = {
    "15m": why({ binance: short }),
    "1H": why({ binance: short, okx: short }),
    "4H": why({ binance: short, okx: down }),
    "1D": why({ binance: down }),
    "1W": why({}),
    "1M": why(null),
  };
  await start(["AA"]);
  await reply((one) => frames[one.timeframe]);
  return tiles().map(([, frame, result]) => [frame, result.failed.missing]);
""",
        sample,
    )
    assert result == [
        *[["15m", True], ["1H", True], ["4H", False], ["1D", False], ["1W", False], ["1M", False]]
    ]


def test_a_served_references_save_lasts_as_long_as_the_session_of_the_app(sample: dict) -> None:
    result = _run(
        """
  receipts = receipt("SAVED");
  const line = "Kept in the app's current session memory.";
  await start(["AA"]);
  await reply((one) => {
    const made = answer(one);
    if (["1H", "4H"].includes(one.timeframe)) {
      made.body.reference_state = { status: "SERVED", display: { history_line: line } };
    }
    return made;
  });
  return [counts().AA, overviewSaves.pending(), overviewSaves.stateOf("run_AA_4H"),
    overviewSaves.stateOf("run_AA_1D"), overviewSaves.stateOf("run_ZZ_1D")];
""",
        sample,
    )
    assert result == [_counts(saved=4, session=2), 0, "SESSION", "SAVED", None]


def test_the_page_starts_an_analysis_in_one_place_only() -> None:
    code = re.sub(r"^\s*//.*$", "", app_code(), flags=re.MULTILINE)
    # The board's one function starts a run, and a press on a failed cell asks for that one again.
    assert code.count("runOverview(") == 2, "its definition, and startOverview"
    assert code.count("askOverviewAgain(") == 2, "its definition, and askCellAgain"
    assert code.count("cancelOverviewWait(") == 3, "its definition, the button, leaveOverview"
    # Three presses call it: the button under the coins, "Phân tích lại", a followed coin's own.
    assert code.count("startOverview(") == 4
    # One place asks the backend for an analysis; the batch route is not used by the page.
    assert code.count('"/v1/analyze"') == 1 and code.count("requestAnalysis(") == 2
    assert "analyze_batch" not in code
    # And the order of the coins is never sorted.
    start = code.index("async function runOverview(")
    assert "sort(" not in code[start : code.index("function readLocalWatchlist(", start)].replace(
        "[...blocks].sort(", ""
    ), "but for the reasons of one NO_TRADE, which stand as the backend lists them"
