"""One question to the store after a failure (persistence/store_question.py; owner, 2026-12-29)."""

from __future__ import annotations

import gc
import threading
from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest

from crypto_probability_engine.api import analysis_service
from crypto_probability_engine.persistence import store_question
from crypto_probability_engine.persistence.repository import (
    InMemoryPersistenceRepository,
    SupabaseRestRepository,
)
from crypto_probability_engine.persistence.store_question import ask_after_a_failure
from crypto_probability_engine.telemetry.events import EVENTS_SINK
from tests.persistence.test_forecast_before_notes import FORECAST, NOTES, OtherWriter, work


class Reads:
    """A store that answers its reads in turn; what is left over is an empty list."""

    def __init__(self, *answers: object, during=lambda: None) -> None:
        self.answers, self.during = list(answers), during
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        self.during()
        answer = self.answers.pop(0) if self.answers else httpx.Response(200, json=[])
        if isinstance(answer, Exception):
            raise answer
        return answer


class Clock:
    now = 0.0

    def __call__(self) -> float:
        return self.now


def failed(store: Reads, clock: Clock | None = None) -> SupabaseRestRepository:
    repository = SupabaseRestRepository(
        "https://project.example.invalid", "test-key", clock=clock or Clock(),
        client=httpx.Client(transport=httpx.MockTransport(store)),
    )
    repository.mark_unavailable()
    return repository


SILENCE = {
    "503": httpx.Response(503), "refused": httpx.Response(401), "hangs": httpx.ReadTimeout("3 s"),
    "unreachable": httpx.ConnectError("no"), "not_json": httpx.Response(200, text="<html>"),
    "not_rows": httpx.Response(200, json={"message": "x"}), "empty": httpx.Response(204),
}


def test_an_answer_closes_the_circuit_after_one_small_read() -> None:
    store = Reads(httpx.Response(200, json=[{"run_id": "run_1"}]))
    repository = failed(store)
    assert ask_after_a_failure(repository) is True
    assert repository.circuit_state() == "CLOSED" and repository.persistence_status() == "OK"
    (request,) = store.requests
    assert (request.method, request.url.path) == ("GET", "/rest/v1/analysis_runs")
    assert dict(request.url.params) == {"select": "run_id", "limit": "1"}
    assert ask_after_a_failure(repository) is None and len(store.requests) == 1


@pytest.mark.parametrize("silence", list(SILENCE))
def test_without_an_answer_nothing_changes_and_it_is_not_asked_again(silence: str) -> None:
    clock = Clock()
    store = Reads(SILENCE[silence])
    repository = failed(store, clock)
    before = repository._circuit_open_until  # noqa: SLF001
    clock.now = 5.0  # the question does not begin the minute again
    assert ask_after_a_failure(repository) is False
    for second in (5.0, 10.0, 59.9):
        clock.now = second
        assert ask_after_a_failure(repository) is None
        assert repository.circuit_state() == "OPEN"
    assert repository._circuit_open_until == before  # noqa: SLF001
    assert len(store.requests) == 1
    # After its own minute the circuit lets the next save try, as it always did.
    clock.now = 60.0
    assert repository.circuit_state() == "HALF_OPEN"
    assert ask_after_a_failure(repository) is None and len(store.requests) == 1


def test_after_its_minute_the_circuit_lets_a_save_try_and_nothing_is_asked() -> None:
    clock = Clock()
    store = Reads()
    repository = failed(store, clock)
    clock.now = 60.0
    assert repository.circuit_state() == "HALF_OPEN"
    assert ask_after_a_failure(repository) is None and store.requests == []


def test_the_next_failure_is_asked_about_once_more() -> None:
    clock = Clock()
    store = Reads(SILENCE["503"], httpx.Response(200, json=[]), SILENCE["503"])
    repository = failed(store, clock)
    assert ask_after_a_failure(repository) is False
    for expected in (True, False):
        clock.now += 1.0
        repository.mark_unavailable()
        assert ask_after_a_failure(repository) is expected
        assert ask_after_a_failure(repository) is None
    assert len(store.requests) == 3


def test_a_failure_that_comes_in_during_the_question_is_answered_with_it() -> None:
    clock = Clock()
    store = Reads(SILENCE["hangs"])
    repository = failed(store, clock)

    def another_analysis_fails() -> None:
        clock.now += 1.0
        repository.mark_unavailable()

    store.during = another_analysis_fails
    assert ask_after_a_failure(repository) is False
    assert ask_after_a_failure(repository) is None and len(store.requests) == 1
    assert repository.circuit_state() == "OPEN"


def test_two_workers_ask_one_question() -> None:
    asked, go_on = threading.Event(), threading.Event()

    def slowly() -> None:
        asked.set()
        assert go_on.wait(5.0)

    store = Reads(during=slowly)
    repository = failed(store)
    with ThreadPoolExecutor(2) as workers:
        first = workers.submit(ask_after_a_failure, repository)
        assert asked.wait(5.0)
        second = workers.submit(ask_after_a_failure, repository)
        assert not second.done(), "it waits for the first one's answer"
        go_on.set()
        assert (first.result(5.0), second.result(5.0)) == (True, None)
    assert len(store.requests) == 1


def test_only_the_rest_writer_with_an_open_circuit_is_asked() -> None:
    store = Reads()
    well = failed(store)
    well._mark_ok()  # noqa: SLF001
    other = failed(store)
    for repository in (None, InMemoryPersistenceRepository(), OtherWriter(other), well):
        assert ask_after_a_failure(repository) is None
    assert store.requests == [] and other.circuit_state() == "OPEN"


def test_each_store_has_its_own_question_and_none_is_kept_alive() -> None:
    repositories = [failed(Reads(SILENCE["503"])) for _ in range(3)]
    assert [ask_after_a_failure(repository) for repository in repositories] == [False] * 3
    known = len(store_question._ASKED_ABOUT)  # noqa: SLF001
    del repositories
    gc.collect()
    assert len(store_question._ASKED_ABOUT) <= known - 3  # noqa: SLF001


@pytest.mark.parametrize("answers", [True, False])
def test_the_question_and_its_answer_are_in_the_real_log(answers: bool) -> None:
    store = Reads(*([] if answers else [SILENCE["503"]]))
    repository = failed(store)
    EVENTS_SINK.events.clear()
    admission = threading.BoundedSemaphore(1)
    admission.acquire()

    analysis_service._run_persistence_work_with_permit(  # noqa: SLF001
        work(), repository, admission)

    assert admission.acquire(blocking=False), "the place came back"
    (asked,) = [dict(seen) for seen in EVENTS_SINK.events
                if seen["event"] == "persistence_store_asked"]
    assert asked.pop("duration_ms") >= 0
    assert asked == {"event": "persistence_store_asked", "run_id": "run_r",
                     "repository": "SupabaseRestRepository", "store_answered": answers}
    tables = [request.url.path.removeprefix("/rest/v1/") for request in store.requests]
    assert tables[0] == "analysis_runs"
    # An empty list is no answer that the forecast function gives, so this one save stays unknown.
    assert tables[1:] == ([FORECAST] if answers else [])
    assert NOTES[0] not in tables
