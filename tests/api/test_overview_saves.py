"""One press, thirty analyses: every one of them is saved (OV-BE-1, 2026-12-29).

The page asks for five coins, one after another, with all six timeframes at once. The answers come
faster than two workers can save them. With eight places in the save queue the rest was refused,
and each refusal called the healthy store unavailable, so the saves that waited failed as well.

The store is production's REST writer over a stand-in; the market is the shared fixture snapshot.
"""

from __future__ import annotations

import threading
import time
from collections import Counter
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest
from fastapi.testclient import TestClient

from crypto_probability_engine.api import analysis_service, save_receipt
from crypto_probability_engine.api.save_receipt import FAILED, PENDING, SAVED, SaveReceipts
from tests.api.test_analysis_endpoints import login, make_client
from tests.api.test_cadence_runtime_primitives import _selection
from tests.api.test_save_receipt import HeldExecutor, Store, rest, state

# None of these coins has a reference cell, so nothing asks an exchange for its history.
COINS = ("STRK", "HOME", "AVAX", "PAXG", "LINK")
TIMEFRAMES = ("15m", "1H", "4H", "1D", "1W", "1M")
# No test waits this long unless a save hangs; then it fails instead of hanging the suite.
HANG_GUARD_SECONDS = 20.0


class SlowStore(Store):
    """Holds every write until all the answers are out: the slowest store there can be."""

    def __init__(self) -> None:
        super().__init__()
        self.answers_are_out = threading.Event()
        self.lock = threading.Lock()
        self.writing = self.most_at_once = 0

    def __call__(self, request: httpx.Request) -> httpx.Response:
        if request.method != "POST":
            return super().__call__(request)
        with self.lock:
            self.writing += 1
            self.most_at_once = max(self.most_at_once, self.writing)
        try:
            self.answers_are_out.wait(HANG_GUARD_SECONDS)
            time.sleep(0.001)
            with self.lock:
                return super().__call__(request)
        finally:
            with self.lock:
                self.writing -= 1


@pytest.fixture
def events(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    names: list[str] = []
    monkeypatch.setattr(analysis_service, "emit", lambda event, **_fields: names.append(event))
    return names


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


def test_one_press_of_thirty_analyses_is_saved_whole(client, events) -> None:
    store = SlowStore()
    repository = client.app.state.persistence_repository = rest(store)
    run_ids: list[str] = []
    try:
        with ThreadPoolExecutor(len(TIMEFRAMES)) as page:
            for coin in COINS:
                tiles = page.map(lambda timeframe, coin=coin: analyse(client, coin, timeframe),
                                 TIMEFRAMES)
                run_ids += [tile["run_id"] for tile in tiles]
        assert Counter(state(client, run_id) for run_id in run_ids) == {PENDING: 30}
    finally:
        store.answers_are_out.set()

    deadline = time.monotonic() + HANG_GUARD_SECONDS
    while PENDING in (states := [state(client, run_id) for run_id in run_ids]):
        assert time.monotonic() < deadline, "a save hangs"
        time.sleep(0.01)

    assert Counter(states) == {SAVED: 30}
    assert len(set(run_ids)) == 30 and set(store.kept) == set(run_ids)
    assert "persistence_admission_refused" not in events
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
    assert events.count("persistence_admission_refused") == 1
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
