"""The board's display field in the answer of the owner's own spot analyses, and nowhere else.

The rules of its sentences are in tests/detail/test_board_display.py. Here: where it stands, that
nothing else moves with it, that nothing of it is stored, and that a failure costs only itself.
"""

from __future__ import annotations

import json
from copy import deepcopy

import pytest
from jsonschema import Draft202012Validator
from pydantic import ValidationError

from crypto_probability_engine.api import analysis_service as service
from crypto_probability_engine.api import save_receipt
from crypto_probability_engine.api.schemas import BoardDisplay
from tests.api.test_lean_reference_wiring import _analyze, _response_validator, _setup
from tests.api.test_risk_line_wiring import (
    RecordingStore,
    client_with,
    frozen_market,  # noqa: F401 - the shared frozen market, run id, clock and save queue
    rest,
)
from tests.detail.test_board_display import candles_with

pytestmark = pytest.mark.usefixtures("frozen_market")
TIMEFRAMES = ("15m", "1H", "4H", "1D", "1W", "1M")


def frozen_with(monkeypatch, timeframe: str, falls, **options) -> None:
    """The shared frozen market, on candles whose falls are known."""

    _setup(monkeypatch, timeframe=timeframe)
    select = service.select_market_data
    candles = candles_with(timeframe, falls, **options)

    def chosen(symbol, asked, *, settings):
        selection = select(symbol, asked, settings=settings)
        object.__setattr__(selection.snapshot, "candles", candles)
        return selection

    monkeypatch.setattr(service, "select_market_data", chosen)


@pytest.mark.parametrize("timeframe", TIMEFRAMES)
@pytest.mark.parametrize("fall", [0.004, 0.6])
def test_every_timeframe_carries_it_and_agrees_with_its_gate(monkeypatch, timeframe, fall) -> None:
    frozen_with(monkeypatch, timeframe, (fall, fall))
    payload = _analyze(timeframe, symbol="XRP")
    _response_validator().validate(payload)
    board = payload["board_display"]
    assert board["schema"] == "board-display.v1"
    gated = "TAIL_RISK_BREACH" in payload["gate_result"]["hard_blocks"]
    assert gated == (fall == 0.6) == (board["falls"]["blocks"] > 0)
    assert board["falls"]["fall"] == ("60,0%" if gated else "0,4%")
    # The example stands beside an available loss line, which only 4H has.
    line = payload.get("risk_line")
    assert (line is not None) == (timeframe == "4H")
    assert (board["example"] is not None) == bool(line and line["status"] == "AVAILABLE")
    assert (board["loss_note"] is None) == (board["example"] is None)
    assert (board["age"] is not None) == (timeframe == "4H")
    if board["example"]:
        # Exactly the percentage that the line beside it shows, not the unrounded one.
        assert board["example"]["loss_over_vnd"] == round(10 * float(line["loss_pct_1dp"])) * 1000
        # And its 24 hours: they count from the close that the line names.
        assert board["age"]["from_utc"] == line["anchor_close_utc"]
        assert "giữ lâu có thể mất nhiều hơn hẳn số này" in board["loss_note"]


@pytest.mark.parametrize(
    ("symbol", "venue", "reason"),
    [("PAXG", "binance", "PEGGED_COIN"), ("SOL", "okx", "VENUE_NOT_BINANCE"),
     ("SOL", "binance", None)],
)
def test_a_4h_result_has_its_times_with_a_loss_figure_and_without_one(
    monkeypatch, symbol, venue, reason
) -> None:
    """Otherwise a board of such coins, or one made while Binance is down, never says it is old."""

    snapshot = _setup(monkeypatch, provider=venue)
    payload = _analyze(symbol=symbol)
    _response_validator().validate(payload)
    line, board = payload["risk_line"], payload["board_display"]
    assert line["reason"] == reason
    assert (board["example"] is None) == (board["loss_note"] is None) == (reason is not None)
    last_close = snapshot.candles[-1].close_time_utc.isoformat().replace("+00:00", "Z")
    assert board["age"]["from_utc"] == last_close
    assert line["anchor_close_utc"] == (None if reason else last_close)


def test_a_reference_answer_carries_it_too(monkeypatch) -> None:
    payload = _analyze(symbol="BTC")
    assert payload["reference_state"]["status"] == "SERVED"
    assert payload["board_display"]["falls"]["averaged"] == 2


@pytest.mark.parametrize("symbol", ["BTC", "XRP"])
def test_hash_forecast_and_every_stored_byte_are_the_same_with_and_without_it(
    monkeypatch, symbol
) -> None:
    def run() -> tuple[dict, dict, list[bytes], dict]:
        monkeypatch.setattr(save_receipt, "SAVE_RECEIPTS", save_receipt.SaveReceipts())
        store = RecordingStore()
        client = client_with(rest(store))
        answer = client.post("/v1/analyze", json={"symbol": symbol, "timeframe": "4H"})
        assert answer.status_code == 200
        payload = answer.json()
        detail = client.get(f"/v1/analyze/detail/{payload['run_id']}").json()
        return payload, detail, store.raw_bodies, client.app.state.run_store.get(payload["run_id"])

    def refuse(**_facts) -> dict:
        raise RuntimeError("the display cannot be built")

    with_it, detail, sent, _held = run()
    board = with_it.pop("board_display")
    monkeypatch.setattr(service, "build_board_display", refuse)
    without, detail_without, sent_without, held = run()

    assert "board_display" not in without and "board_display" not in held
    assert with_it == without and with_it["analysis_hash"] == without["analysis_hash"]
    assert sent == sent_without and len(sent) >= 3
    assert detail == detail_without
    assert board["falls"]["line"] and board["example"]["line"]
    stored = b"".join(sent).decode() + json.dumps(detail, ensure_ascii=False)
    for said in (
        "board_display", "board-display", "vạch đỏ", "Ví dụ: với", "old_from_utc", "giữ lâu"
    ):
        assert said not in stored and json.dumps(said)[1:-1] not in stored


def test_the_automatic_analysis_and_every_other_origin_have_none() -> None:
    for options in (
        {"isolated": True},
        {"deterministic": True},
        {"origin": "CONTROLLED_SMOKE"},
        {"origin": "SCHEDULED_SHADOW_EVIDENCE", "deterministic": True},
    ):
        payload = _analyze(symbol="XRP", **options)
        assert "board_display" not in payload, options
        assert "vạch đỏ" not in json.dumps(payload, ensure_ascii=False), options


@pytest.mark.parametrize(
    "built",
    [
        {},
        None,
        {"schema": "board-display.v2", "falls": None, "example": None, "loss_note": None,
         "age": None},
    ],
)
def test_a_block_of_another_shape_costs_only_itself(monkeypatch, built) -> None:
    expected = _analyze(symbol="XRP")
    expected.pop("board_display")
    monkeypatch.setattr(service, "build_board_display", lambda **_facts: built)
    answer = _analyze(symbol="XRP")
    assert "board_display" not in answer and answer == expected


def test_both_validators_refuse_a_malformed_field(monkeypatch) -> None:
    good = _analyze(symbol="XRP")["board_display"]
    schema = _response_validator().schema["properties"]["board_display"]
    check = Draft202012Validator(schema)
    BoardDisplay.model_validate(good)
    check.validate(good)
    for path, value in (
        (("falls", "blocks"), 6), (("falls", "blocks"), -1), (("falls", "blocks"), 1.5),
        (("falls", "averaged"), 0), (("falls", "line"), None), (("falls", "extra"), 1),
        (("falls", "fall"), 7), (("example", "loss_over_vnd"), 159_500),
        (("example", "amount_vnd"), 2_000_000), (("schema",), "board-display.v2"),
        (("extra",), 1), (("loss_note",), 7), (("age", "extra"), 1),
        (("age", "from_utc"), "2026-12-29T04:00:00"), (("age", "old_from_utc"), None),
        (("age", "over_from_utc"), "2026-12-30T04:00:00+00:00"),
        # The example and the note stand together, and never without the times.
        (("example",), None), (("loss_note",), None), (("age",), None),
    ):
        bad = deepcopy(good)
        place = bad
        for key in path[:-1]:
            place = place[key]
        place[path[-1]] = value
        assert not check.is_valid(bad), path
        with pytest.raises(ValidationError):
            BoardDisplay.model_validate(bad)
    blocks_of_nothing = deepcopy(good)
    blocks_of_nothing["falls"].update(blocks=2, fall=None)
    assert not check.is_valid(blocks_of_nothing)
    with pytest.raises(ValidationError):
        BoardDisplay.model_validate(blocks_of_nothing)
    empty = {"schema": "board-display.v1", "falls": None, "example": None, "loss_note": None,
             "age": None}
    for fine in (empty, {**empty, "age": good["age"]}):
        check.validate(fine)
        BoardDisplay.model_validate(fine)
    for missing in empty:
        partial = {key: value for key, value in empty.items() if key != missing}
        assert not check.is_valid(partial), missing
        with pytest.raises(ValidationError):
            BoardDisplay.model_validate(partial)


def test_the_times_of_the_figure_come_in_their_order(monkeypatch) -> None:
    good = _analyze(symbol="XRP")["board_display"]
    start, old, over = (good["age"][key] for key in ("from_utc", "old_from_utc", "over_from_utc"))
    for times in ((old, start, over), (start, over, old), (start, start, over), (start, old, old)):
        bad = deepcopy(good)
        bad["age"] = dict(zip(good["age"], times, strict=True))
        with pytest.raises(ValidationError):
            BoardDisplay.model_validate(bad)
