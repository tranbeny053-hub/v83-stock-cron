"""One press, thirty analyses: every one of them is saved (OV-BE-1, 2026-12-29).

The page asks for five coins, one after another, with all six timeframes at once. The answers come
faster than two workers can save them. With eight places in the save queue the rest was refused,
and each refusal called the healthy store unavailable, so the saves that waited failed as well.
The review OV-R1 found two more ways to lose the waiting saves: one note that the store refused
once, and a stop of the app right after the press.

The store is production's REST writer over a stand-in; the market is the shared fixture snapshot.
"""

from __future__ import annotations

import asyncio
import json
import threading
import time
from collections import Counter
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest
from fastapi.testclient import TestClient

from crypto_probability_engine.api import analysis_service, save_receipt
from crypto_probability_engine.api import app as app_module
from crypto_probability_engine.api.analysis_service import SAVE_FINISH_SECONDS, finish_waiting_saves
from crypto_probability_engine.api.save_receipt import FAILED, PENDING, SAVED, SaveReceipts
from crypto_probability_engine.persistence.repository import SupabaseRestRepository
from crypto_probability_engine.telemetry.events import EVENTS_SINK
from tests.api.test_analysis_endpoints import login, make_client
from tests.api.test_cadence_runtime_primitives import _selection
from tests.api.test_save_receipt import FORECAST, HeldExecutor, Store, rest, state
from tests.persistence.test_forecast_before_notes import B9Writer, OtherWriter
from tests.persistence.test_forecast_before_notes import work as work_with

# None of these coins has a reference cell, so nothing asks an exchange for its history.
COINS = ("STRK", "HOME", "AVAX", "PAXG", "LINK")
TIMEFRAMES = ("15m", "1H", "4H", "1D", "1W", "1M")
# No test waits this long unless a save hangs; then it fails instead of hanging the suite.
HANG_GUARD_SECONDS = 20.0


class SlowStore(Store):
    """Holds every write until all the answers are out: the slowest store there can be. ``faults``
    maps a path to what its first writes get instead of the store's answer (None: that one).
    ``silence`` is what every read gets: a store that is gone does not answer a question either."""

    def __init__(self, *, seconds: float = 0.001, silence: object = None, **faults: list) -> None:
        super().__init__()
        self.seconds = seconds
        self.silence = silence
        self.faults = faults
        self.forecasts: list[str] = []  # every forecast that was sent, whatever came of it
        self.questions = 0  # the strict re-read of an unknown save asks for the hash as well
        self.answers_are_out = threading.Event()
        self.lock = threading.Lock()
        self.writing = self.most_at_once = 0

    def __call__(self, request: httpx.Request) -> httpx.Response:
        if request.method != "POST":
            self.questions += dict(request.url.params) == {"select": "run_id", "limit": "1"}
            if self.silence is None:
                return super().__call__(request)
            self.calls.append((request.method, request.url.path.removeprefix("/rest/v1/")))
            if isinstance(self.silence, Exception):
                raise self.silence
            return self.silence
        if request.url.path.endswith("/save_forecast_bundle"):
            self.forecasts.append(json.loads(request.content)["p_run"]["run_id"])
        with self.lock:
            self.writing += 1
            self.most_at_once = max(self.most_at_once, self.writing)
        try:
            self.answers_are_out.wait(HANG_GUARD_SECONDS)
            time.sleep(self.seconds)
            with self.lock:
                queued = self.faults.get(request.url.path.rsplit("/", 1)[-1])
                answer = (queued.pop(0) if queued else None) or super().__call__(request)
            if isinstance(answer, Exception):
                raise answer
            return answer
        finally:
            with self.lock:
                self.writing -= 1


class Events(list):
    """The save events, each a name and its fields."""

    def named(self, name: str) -> list[dict]:
        return [fields for event, fields in self if event == name]


@pytest.fixture
def events(monkeypatch: pytest.MonkeyPatch) -> Events:
    seen = Events()
    monkeypatch.setattr(analysis_service, "emit",
                        lambda event, **fields: seen.append((event, fields)))
    return seen


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    """Signed in, live market data, a fresh receipt record and a fresh queue of the real size."""

    monkeypatch.setattr(save_receipt, "SAVE_RECEIPTS", SaveReceipts())
    monkeypatch.setattr(analysis_service, "select_market_data", _selection())
    places = analysis_service._MAX_IN_FLIGHT_PERSISTENCE_JOBS  # noqa: SLF001
    monkeypatch.setattr(
        analysis_service, "_PERSISTENCE_ADMISSION", threading.BoundedSemaphore(places)
    )
    opened = make_client()
    login(opened)
    yield opened


def analyse(client: TestClient, coin: str, timeframe: str) -> dict:
    response = client.post(
        "/v1/analyze",
        json={"symbol": coin, "timeframe": timeframe, "analysis_mode": "METRICS_ONLY"},
    )
    assert response.status_code == 200, response.text
    return response.json()


def one_press(client: TestClient) -> list[str]:
    """Five coins, one after another, six timeframes at once: the run ids, every save waiting."""

    run_ids: list[str] = []
    with ThreadPoolExecutor(len(TIMEFRAMES)) as page:
        for coin in COINS:
            tiles = page.map(lambda timeframe, coin=coin: analyse(client, coin, timeframe),
                             TIMEFRAMES)
            run_ids += [tile["run_id"] for tile in tiles]
    assert len(set(run_ids)) == 30
    assert Counter(state(client, run_id) for run_id in run_ids) == {PENDING: 30}
    return run_ids


def settled(client: TestClient, run_ids: list[str]) -> Counter:
    deadline = time.monotonic() + HANG_GUARD_SECONDS
    while PENDING in (states := [state(client, run_id) for run_id in run_ids]):
        assert time.monotonic() < deadline, "a save hangs"
        time.sleep(0.01)
    return Counter(states)


def test_one_press_of_thirty_analyses_is_saved_whole(client, events) -> None:
    store = SlowStore()
    repository = client.app.state.persistence_repository = rest(store)
    try:
        run_ids = one_press(client)
    finally:
        store.answers_are_out.set()

    assert settled(client, run_ids) == {SAVED: 30}
    assert set(store.kept) == set(run_ids)
    assert events.named("persistence_admission_refused") == []
    # A worker may still be busy with a save that an earlier test left behind.
    assert 1 <= store.most_at_once <= 2, "two workers save; the rest waits"
    assert repository.circuit_state() == "CLOSED"


def test_a_save_refused_by_a_full_queue_costs_only_itself(client, events, monkeypatch) -> None:
    """Two places, four analyses. The third is refused; the two that wait are saved all the same,
    and so is the one asked for afterwards."""

    waiting = HeldExecutor()
    monkeypatch.setattr(analysis_service, "_PERSISTENCE_EXECUTOR", waiting)
    monkeypatch.setattr(analysis_service, "_PERSISTENCE_ADMISSION", threading.BoundedSemaphore(2))
    store = Store()
    repository = client.app.state.persistence_repository = rest(store)

    first, second, refused = (
        analyse(client, "AVAX", timeframe)["run_id"] for timeframe in ("15m", "1H", "4H")
    )

    assert [state(client, run_id) for run_id in (first, second, refused)] == [
        PENDING, PENDING, FAILED
    ], "only the refused analysis says that its save is not confirmed"
    assert len(events.named("persistence_admission_refused")) == 1
    assert repository.circuit_state() == "CLOSED"
    assert client.get("/v1/watchlist").json()["persistence_status"] == "OK"

    waiting.run()
    assert [state(client, run_id) for run_id in (first, second, refused)] == [
        SAVED, SAVED, FAILED
    ]
    later = analyse(client, "AVAX", "1D")
    assert later["debug"]["persistence_status"] == "OK"
    waiting.run()
    assert state(client, later["run_id"]) == SAVED
    assert set(store.kept) == {first, second, later["run_id"]}, "the refused one was never sent"


def test_the_queue_holds_one_overview_and_one_more_coin() -> None:
    places = analysis_service._MAX_IN_FLIGHT_PERSISTENCE_JOBS  # noqa: SLF001
    assert places == (len(COINS) + 1) * len(TIMEFRAMES)


# ------------------------------------------------------------------------ one failed note (OV-R1)


@pytest.mark.parametrize(("table", "other"), [
    ("analysis_timeframe_results", "provider_observations"),
    ("provider_observations", "analysis_timeframe_results"),
])
def test_one_refused_note_costs_none_of_the_thirty_saves(client, events, table, other) -> None:
    store = SlowStore(**{table: [httpx.Response(503)]})
    repository = client.app.state.persistence_repository = rest(store)
    try:
        run_ids = one_press(client)
    finally:
        store.answers_are_out.set()

    assert settled(client, run_ids) == {SAVED: 30}
    assert set(store.kept) == set(run_ids)
    assert repository.circuit_state() == "CLOSED"
    assert (store.sent("POST", table), store.sent("POST", other)) == (29, 30), "one note is missing"
    # What shows it: that one save reads UNAVAILABLE as a whole, beside its own receipt SAVED, and
    # its event names the note's table.
    ends = Counter(
        (event["receipt"], event["overall"], event["background_status"], event["missing_note"])
        for event in events.named("persistence_receipt")
    )
    assert ends == {
        ("SAVED", "OK", "OK", None): 29, ("SAVED", "UNAVAILABLE", "UNAVAILABLE", table): 1,
    }


@pytest.mark.parametrize("gone", [httpx.Response(503), httpx.ReadTimeout("3 s")],
                         ids=["answers_503", "hangs"])
def test_a_dead_store_holds_no_worker(client, events, gone) -> None:
    """The first forecasts fail and open the circuit. The store is asked whether it still works,
    does not answer, and nothing else is sent, no note among it."""

    store = SlowStore(silence=gone, save_forecast_bundle=[gone] * 30)
    repository = client.app.state.persistence_repository = rest(store)
    try:
        run_ids = one_press(client)
    finally:
        store.answers_are_out.set()

    assert settled(client, run_ids) == {FAILED: 30}
    assert repository.circuit_state() == "OPEN"
    assert 1 <= len(store.forecasts) <= 2, "one timeout for each worker, not one for each analysis"
    asked = events.named("persistence_store_asked")
    assert [event["store_answered"] for event in asked] == [False] * len(asked)
    assert 1 <= len(asked) <= len(store.forecasts), "one question for one failure at most"
    assert store.questions == len(asked)
    assert store.calls == [("GET", "analysis_runs")] * len(asked), "and no note was sent"


# ------------------------------------------------------------------------ one question (point 11)


@pytest.mark.parametrize("refusal", [httpx.Response(400), httpx.Response(503),
                                     httpx.ReadTimeout("3 s")], ids=["400", "503", "timeout"])
def test_one_refused_forecast_costs_one_analysis(client, events, refusal) -> None:
    """The store is well and refuses one forecast. It used to cost up to 27 of the 30."""

    store = SlowStore(save_forecast_bundle=[None] * 3 + [refusal])
    repository = client.app.state.persistence_repository = rest(store)
    try:
        run_ids = one_press(client)
    finally:
        store.answers_are_out.set()

    assert settled(client, run_ids) == {SAVED: 29, FAILED: 1}
    assert repository.circuit_state() == "CLOSED"
    assert sorted(store.forecasts) == sorted(run_ids), "every analysis was sent, and none twice"
    failed = [run_id for run_id in run_ids if state(client, run_id) == FAILED]
    assert set(store.kept) == set(run_ids) - set(failed)
    # Without a question only if the other worker's next answer closed the circuit first.
    asked = events.named("persistence_store_asked")
    assert [event["store_answered"] for event in asked] in ([], [True])
    assert store.questions == len(asked)


def test_one_refused_watchlist_request_costs_no_analysis(client, monkeypatch) -> None:
    waiting = HeldExecutor()
    monkeypatch.setattr(analysis_service, "_PERSISTENCE_EXECUTOR", waiting)
    store = SlowStore()
    store.answers_are_out.set()
    repository = client.app.state.persistence_repository = rest(store)
    run_ids = one_press(client)
    store.silence = httpx.Response(503)
    assert client.get("/v1/watchlist").json()["persistence_status"] == "UNAVAILABLE"
    assert repository.circuit_state() == "OPEN"
    store.silence = None

    waiting.run()

    assert settled(client, run_ids) == {SAVED: 30}
    assert sorted(store.forecasts) == sorted(run_ids)
    assert store.questions == 1, "one question for one failure"
    assert client.get("/v1/watchlist").json()["persistence_status"] == "OK"


def test_five_refused_forecasts_cost_five_analyses_and_five_questions(
    client, events, monkeypatch
) -> None:
    waiting = HeldExecutor()
    monkeypatch.setattr(analysis_service, "_PERSISTENCE_EXECUTOR", waiting)
    refused = httpx.Response(400)
    store = SlowStore(save_forecast_bundle=[None, refused, refused, None, refused] * 2)
    store.faults["save_forecast_bundle"].pop()  # the last one: five in all
    store.answers_are_out.set()
    client.app.state.persistence_repository = rest(store)
    run_ids = one_press(client)

    waiting.run()

    assert settled(client, run_ids) == {SAVED: 25, FAILED: 5}
    assert sorted(store.forecasts) == sorted(run_ids), "every analysis was sent, and none twice"
    asked = events.named("persistence_store_asked")
    assert [event["store_answered"] for event in asked] == [True] * 5
    assert store.questions == 5


def test_no_analysis_is_ever_sent_twice_by_two_workers(client, events) -> None:
    """The same with both workers at once, where a failure can come in beside a question."""

    refused = httpx.Response(503)
    store = SlowStore(save_forecast_bundle=[None, refused, None, None, refused] * 4)
    client.app.state.persistence_repository = rest(store)
    try:
        run_ids = one_press(client)
    finally:
        store.answers_are_out.set()

    ends = settled(client, run_ids)
    assert ends[SAVED] + ends[FAILED] == 30 and ends[SAVED] >= 18
    assert len(store.forecasts) == len(set(store.forecasts))
    assert set(store.forecasts) <= set(run_ids) and set(store.kept) <= set(store.forecasts)
    assert len(events.named("persistence_store_asked")) <= 8, "never more questions than failures"


# ------------------------------------------------------------------------ one missing snapshot


def test_one_snapshot_that_cannot_be_built_costs_only_its_own_analysis(
    client, events, monkeypatch
) -> None:
    """The third analysis of the press. Its forecast is stored without the snapshot, and it says so
    as before; the 27 that wait behind it used to be refused by a store called unavailable."""

    build = analysis_service.build_feature_snapshot
    monkeypatch.setattr(
        analysis_service, "build_feature_snapshot",
        lambda row, block: None
        if (row["symbol"], row["timeframe"]) == ("STRK", "4H") else build(row, block),
    )
    store = SlowStore()
    repository = client.app.state.persistence_repository = rest(store)
    try:
        run_ids = one_press(client)
    finally:
        store.answers_are_out.set()

    assert settled(client, run_ids) == {SAVED: 29, FAILED: 1}
    assert set(store.kept) == set(run_ids), "all thirty forecasts are stored"
    assert repository.circuit_state() == "CLOSED"
    assert client.get("/v1/watchlist").json()["persistence_status"] == "OK"
    ends = Counter(
        (event["receipt"], event["receipt_reason"], event["overall"], event["background_status"])
        for event in events.named("persistence_receipt")
    )
    assert ends == {
        ("SAVED", None, "OK", "OK"): 29,
        ("NOT_SAVED", "INCOMPLETE_BUNDLE", "PARTIAL", "UNAVAILABLE"): 1,
    }


# ------------------------------------------------------------------------ a stop after the press


NOTE_TABLES = ("analysis_timeframe_results", "provider_observations")


@pytest.fixture
def app_with(monkeypatch: pytest.MonkeyPatch, client: TestClient) -> Callable[..., TestClient]:
    """An app whose own store closes with it, as production's does. (``client`` for its set-up.)"""

    def build(store: SlowStore) -> TestClient:
        repository = SupabaseRestRepository("https://project.example.invalid", "test-key")
        repository._client.close()  # noqa: SLF001
        repository._client = httpx.Client(transport=httpx.MockTransport(store))  # noqa: SLF001
        monkeypatch.setattr(
            app_module, "build_persistence_repository", lambda _settings: repository
        )
        return make_client()

    return build


def answer_once_the_stop_has_begun(app_client: TestClient, store: SlowStore) -> None:
    """The store starts to answer when the app is waiting (or after a second, if it never does)."""

    repository = app_client.app.state.persistence_repository

    def watch() -> None:
        deadline = time.monotonic() + 1.0
        while time.monotonic() < deadline:
            if id(repository) in analysis_service._STOPPING_REPOSITORIES:  # noqa: SLF001
                break
            time.sleep(0.001)
        store.answers_are_out.set()

    threading.Thread(target=watch, daemon=True).start()


def receipts_of(run_ids: list[str]) -> Counter:
    return Counter(save_receipt.SAVE_RECEIPTS.get(run_id) for run_id in run_ids)


def test_a_stop_right_after_the_press_loses_none_of_the_thirty(app_with, events) -> None:
    store = SlowStore()
    app_client = app_with(store)
    with app_client:
        login(app_client)
        run_ids = one_press(app_client)
        answer_once_the_stop_has_begun(app_client, store)

    repository = app_client.app.state.persistence_repository
    assert repository._client.is_closed  # noqa: SLF001
    assert receipts_of(run_ids) == {SAVED: 30} and set(store.kept) == set(run_ids)
    assert repository.circuit_state() == "CLOSED"
    # The price, and what says it: the event of the stop, and each save's own end.
    (stopped,) = events.named("persistence_shutdown")
    assert (stopped["saves_waited_for"], stopped["saves_left"]) == (30, 0)
    assert stopped["saves_without_notes"] == 30
    assert [store.sent("POST", table) for table in NOTE_TABLES] == [0, 0]
    ends = [(event["receipt"], event["overall"]) for event in events.named("persistence_receipt")]
    assert ends == [("SAVED", "UNAVAILABLE")] * 30


def test_three_apps_in_one_process_all_save_and_give_every_place_back(app_with, events) -> None:
    places = analysis_service._PERSISTENCE_ADMISSION  # noqa: SLF001
    for start in range(1, 4):
        store = SlowStore()
        app_client = app_with(store)
        with app_client:
            login(app_client)
            run_ids = [analyse(app_client, "AVAX", timeframe)["run_id"] for timeframe in TIMEFRAMES]
            answer_once_the_stop_has_begun(app_client, store)
        assert receipts_of(run_ids) == {SAVED: 6} and set(store.kept) == set(run_ids)
        assert [stop["saves_left"] for stop in events.named("persistence_shutdown")] == [0] * start
        assert places._value == 36, "every place is free again"  # noqa: SLF001
        assert analysis_service._STOPPING_REPOSITORIES == {}  # noqa: SLF001
    assert events.named("persistence_admission_refused") == []


@pytest.mark.parametrize("writer", ["rest", "other", "beside_the_bundle"])
def test_the_forecasts_go_before_the_notes_of_the_analyses_ahead(client, events, writer) -> None:
    """30 analyses with news, 33 notes each. With the notes the store needs about 2.5 seconds; the
    30 forecasts alone take a tenth of one."""

    store = SlowStore(seconds=0.005)
    store.answers_are_out.set()
    inner = rest(store)
    repository = {
        "rest": inner, "other": OtherWriter(inner), "beside_the_bundle": B9Writer(inner),
    }[writer]
    bundles: list[str] = []
    if writer == "beside_the_bundle":
        kept = {"prediction": "INSERTED", "feature_snapshot": "INSERTED",
                "derivatives_snapshot": None, "refused": False}
        store.faults["save_prediction_bundle"] = [httpx.Response(200, json=kept)] * 30
        bundles = store.faults["save_prediction_bundle"]
    for number in range(30):
        run = {"run_id": f"run_{number}", "analysis_hash": "h"}
        analysis = work_with(news=10, run_summary=run, run_detail_row={**run, "detail_payload": {}})
        analysis_service._submit_persistence_work(repository, analysis)  # noqa: SLF001

    asyncio.run(finish_waiting_saves(repository, 1.5))

    (stopped,) = events.named("persistence_shutdown")
    assert stopped["saves_left"] == 0 and stopped["saves_without_notes"] >= 28
    assert Counter(event["receipt"] for event in events.named("persistence_receipt")) == {
        "SAVED": 30}
    if writer == "beside_the_bundle":
        assert bundles == [] and store.sent("POST", "analysis_run_details") == 30
    else:
        assert store.sent("POST", FORECAST) == 30


def test_a_store_that_fails_during_the_stop_ends_it_early(app_with, events) -> None:
    """Five forecasts are kept, then the store stops answering. The circuit opens, the rest is
    refused without a request, and the stop does not wait for its twenty seconds."""

    gone = httpx.ReadTimeout("3 s")
    store = SlowStore(silence=gone, save_forecast_bundle=[None] * 5 + [gone] * 25)
    app_client = app_with(store)
    started = time.monotonic()
    with app_client:
        login(app_client)
        run_ids = one_press(app_client)
        answer_once_the_stop_has_begun(app_client, store)
    assert time.monotonic() - started < 10.0
    assert receipts_of(run_ids) == {SAVED: 5, FAILED: 25} and len(store.kept) == 5
    (stopped,) = events.named("persistence_shutdown")
    assert (stopped["saves_waited_for"], stopped["saves_left"]) == (30, 0)
    # Only the few that were under way asked the dead store.
    assert len(store.faults["save_forecast_bundle"]) >= 20


def test_a_forecast_refused_during_the_stop_still_costs_only_itself(app_with, events) -> None:
    """The question is asked during a stop too: the time of the stop is there for these saves."""

    store = SlowStore(save_forecast_bundle=[None] * 2 + [httpx.Response(400)])
    app_client = app_with(store)
    with app_client:
        login(app_client)
        run_ids = one_press(app_client)
        answer_once_the_stop_has_begun(app_client, store)
    assert receipts_of(run_ids) == {SAVED: 29, FAILED: 1}
    assert sorted(store.forecasts) == sorted(run_ids)
    (stopped,) = events.named("persistence_shutdown")
    assert (stopped["saves_waited_for"], stopped["saves_left"]) == (30, 0)


def test_a_refused_note_and_then_a_stop_lose_no_analysis(app_with, events) -> None:
    """Both repairs together: notes fail while the first analyses are saved, then the app stops."""

    store = SlowStore(seconds=0.004, provider_observations=[httpx.Response(503)] * 2)
    app_client = app_with(store)
    with app_client:
        login(app_client)
        run_ids = one_press(app_client)
        store.answers_are_out.set()
        deadline = time.monotonic() + HANG_GUARD_SECONDS
        while store.faults["provider_observations"]:
            assert time.monotonic() < deadline, "no note was refused"
            time.sleep(0.001)
    assert receipts_of(run_ids) == {SAVED: 30} and set(store.kept) == set(run_ids)
    assert app_client.app.state.persistence_repository.circuit_state() == "CLOSED"
    (stopped,) = events.named("persistence_shutdown")
    assert stopped["saves_left"] == 0 and 0 < stopped["saves_without_notes"] < 30


def test_the_wait_is_bounded_beside_the_event_loop_and_takes_no_new_save(client, events) -> None:
    store = SlowStore()
    repository = client.app.state.persistence_repository = rest(store)
    waiting = [analyse(client, "AVAX", timeframe)["run_id"] for timeframe in TIMEFRAMES]
    late: list[str] = []

    async def stop() -> int:
        stopping_app = asyncio.create_task(finish_waiting_saves(repository, 0.2))
        turns = 0
        while not stopping_app.done():
            await asyncio.sleep(0.01)
            turns += 1
            if not late:
                late.append((await asyncio.to_thread(analyse, client, "AVAX", "4H"))["run_id"])
        return turns

    started = time.monotonic()
    try:
        assert asyncio.run(stop()) > 3, "the event loop went on"
        assert 0.2 <= time.monotonic() - started < 5.0
        assert [state(client, run_id) for run_id in waiting] == [PENDING] * 6
        assert state(client, late[0]) == FAILED, "never sent, and it says so"
    finally:
        store.answers_are_out.set()
    (stopped,) = events.named("persistence_shutdown")
    assert (stopped["saves_waited_for"], stopped["saves_left"]) == (6, 6)
    assert settled(client, waiting) == {SAVED: 6}, "the store was not closed here"
    # The refusal ended with the stop: the next app in this process saves as usual.
    assert settled(client, [analyse(client, "AVAX", "1D")["run_id"]]) == {SAVED: 1}


def test_nothing_waiting_costs_nothing_and_another_apps_saves_are_not_waited_for(
    client, events, monkeypatch
) -> None:
    threads: list[object] = []
    monkeypatch.setattr(asyncio, "to_thread", lambda *args: threads.append(args))
    store = SlowStore()
    client.app.state.persistence_repository = rest(store)
    run_id = analyse(client, "AVAX", "4H")["run_id"]
    try:
        asyncio.run(finish_waiting_saves(rest(Store())))
        asyncio.run(finish_waiting_saves(None))
        assert threads == [] and events.named("persistence_shutdown") == []
    finally:
        store.answers_are_out.set()
    assert settled(client, [run_id]) == {SAVED: 1}
    asyncio.run(finish_waiting_saves(client.app.state.persistence_repository))
    assert threads == [] and events.named("persistence_shutdown") == []


def test_the_stop_is_in_the_real_log_with_all_its_numbers(client) -> None:
    """Through the real sink, which drops every event and every field that it does not know."""

    store = SlowStore()
    repository = client.app.state.persistence_repository = rest(store)
    run_ids = [analyse(client, "AVAX", timeframe)["run_id"] for timeframe in TIMEFRAMES]
    EVENTS_SINK.events.clear()
    try:
        asyncio.run(finish_waiting_saves(repository, 0.05))
        answer_once_the_stop_has_begun(client, store)
        asyncio.run(finish_waiting_saves(repository))
    finally:
        store.answers_are_out.set()

    assert settled(client, run_ids) == {SAVED: 6}
    logged = [dict(seen) for seen in EVENTS_SINK.events if seen["event"] == "persistence_shutdown"]
    assert all(event.pop("duration_ms") > 0 for event in logged)
    said = {"event": "persistence_shutdown", "repository": "SupabaseRestRepository",
            "saves_waited_for": 6}
    assert logged == [
        {**said, "saves_left": 6, "saves_without_notes": 0},
        {**said, "saves_left": 0, "saves_without_notes": 6},
    ]


def test_a_stopping_app_waits_twenty_seconds_at_most() -> None:
    assert SAVE_FINISH_SECONDS == 20.0
    assert finish_waiting_saves.__defaults__ == (SAVE_FINISH_SECONDS,)
