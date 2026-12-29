"""The REST writer's notes beside its circuit (review OV-R1; persistence/note_writes.py).

One note that a healthy store refused once used to close the door on every analysis that waited.
"""

from __future__ import annotations

import json
from typing import Any

import httpx
import pytest

from crypto_probability_engine.api.analysis_service import (
    _best_effort_persist,
    _persist_work_confirmed,
)
from crypto_probability_engine.persistence.note_writes import MAX_FAILED_NOTES, send_notes
from crypto_probability_engine.persistence.repository import SupabaseRestRepository
from crypto_probability_engine.telemetry.events import EVENTS_SINK
from tests.persistence.test_forecast_before_notes import (
    FORECAST,
    NOTES,
    Endpoint,
    OtherWriter,
    receipt,
    rest,
    work,
)

TABLES = {
    "save_timeframe_result": "analysis_timeframe_results",
    "save_provider_observation": "provider_observations",
    "save_news_item": "news_items",
    "save_news_cluster": "news_clusters",
    "save_news_evidence_link": "news_evidence_links",
}
ROWS: dict[str, dict[str, Any]] = {
    "save_timeframe_result": {"run_id": "run_r", "timeframe": "4H", "total_score": 41.5},
    "save_provider_observation": {"run_id": "run_r", "provider": "okx", "warning_count": 2},
    "save_news_item": {"item_id": "i1", "title": "Tiêu đề, có dấu", "url": "https://n.invalid/1"},
    "save_news_cluster": {"cluster_id": "c1", "representative_title": "x", "item_count": 3},
    "save_news_evidence_link": {"run_id": "run_r", "cluster_id": "c1", "item_id": "i1"},
}
FIVE = list(ROWS.items())
IN_ORDER = [TABLES[method] for method in ROWS]


def send(repository, notes=FIVE, stopping=lambda: False) -> list[str]:
    return send_notes(repository, notes, stopping)


@pytest.mark.parametrize("method", list(ROWS))
def test_a_note_is_the_request_that_the_repositorys_own_method_sends(method: str) -> None:
    """Address, parameters, headers and body, to the byte: that file is pinned, this one is not."""

    sent: list[tuple] = []

    def answer(request: httpx.Request) -> httpx.Response:
        headers = sorted(request.headers.multi_items())
        sent.append((request.method, str(request.url), headers, request.content))
        return httpx.Response(201)

    repository = rest(answer)
    assert send(repository, [(method, ROWS[method])]) == ["OK"]
    assert getattr(repository, method)(ROWS[method]) == "OK"
    assert len(sent) == 2 and sent[0] == sent[1]
    assert json.loads(sent[0][3]) == ROWS[method]
    assert f"/{TABLES[method]}" in sent[0][1]


@pytest.mark.parametrize(
    "failure",
    [httpx.Response(503), httpx.Response(400), httpx.ReadTimeout("3 s"), httpx.ConnectError("no")],
    ids=["503", "400", "timeout", "unreachable"],
)
@pytest.mark.parametrize("table", IN_ORDER)
def test_a_note_that_fails_costs_nothing_but_itself(table: str, failure: object) -> None:
    endpoint = Endpoint(**{table: [failure]})
    repository = rest(endpoint)
    statuses = send(repository)
    assert endpoint.tables() == IN_ORDER, "the notes after it are still sent"
    assert statuses == ["UNAVAILABLE" if name == table else "OK" for name in IN_ORDER]
    assert repository.circuit_state() == "CLOSED" and repository.persistence_status() == "OK"


@pytest.mark.parametrize("first", range(4))
def test_after_the_second_failed_note_the_rest_is_not_sent(first: int) -> None:
    down = httpx.Response(503)
    endpoint = Endpoint(**{table: [down] for table in IN_ORDER[first : first + 2]})
    statuses = send(rest(endpoint))
    assert MAX_FAILED_NOTES == 2
    assert endpoint.tables() == IN_ORDER[: first + 2]
    assert statuses == ["OK"] * first + ["UNAVAILABLE"] * 2


def test_each_analysis_has_its_own_two_failures() -> None:
    """Three analyses, each with one failed note: every other note of all three is sent."""

    endpoint = Endpoint(provider_observations=[httpx.Response(503), None] * 3)
    repository = rest(endpoint)
    for _ in range(3):
        confirmation = _persist_work_confirmed(work(), repository)
        assert receipt(confirmation) == ("SAVED", None)
    assert endpoint.tables() == [FORECAST, *NOTES] * 3


def test_a_store_that_no_longer_answers_costs_two_notes_and_not_thirty_three() -> None:
    dead = [httpx.ReadTimeout("3 s")] * 40
    endpoint = Endpoint(analysis_timeframe_results=dead, provider_observations=dead,
                        news_items=dead, news_clusters=dead, news_evidence_links=dead)
    confirmation = _persist_work_confirmed(work(news=10), rest(endpoint))
    assert endpoint.tables() == [FORECAST, *NOTES[:2]]
    assert receipt(confirmation) == ("SAVED", None)
    assert confirmation.overall == confirmation.background_status == "UNAVAILABLE"


def test_a_circuit_that_is_not_closed_sends_no_note_and_no_note_closes_it() -> None:
    now = [0.0]
    endpoint = Endpoint()
    repository = rest(endpoint, clock=lambda: now[0])
    repository.mark_unavailable()
    for moment, state in ((0.0, "OPEN"), (61.0, "HALF_OPEN")):
        now[0] = moment
        assert repository.circuit_state() == state
        assert send(repository) == ["UNAVAILABLE"]
        assert repository.circuit_state() == state
    assert endpoint.tables() == []


def test_a_circuit_that_another_analysis_opens_ends_the_notes() -> None:
    """The notes after it are missing, so the save as a whole must not read OK."""

    endpoint = Endpoint()
    repository = rest(endpoint)
    answer = endpoint.__call__

    def opened_on_the_way(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/news_items"):
            repository.mark_unavailable()
        return answer(request)

    repository._client = httpx.Client(  # noqa: SLF001
        transport=httpx.MockTransport(opened_on_the_way))
    assert send(repository) == ["OK", "OK", "OK", "UNAVAILABLE"]
    assert endpoint.tables() == IN_ORDER[:3]
    assert repository.circuit_state() == "OPEN", "the note that was kept did not close it"


@pytest.mark.parametrize("sent_before", range(5))
def test_a_stop_that_begins_between_two_notes_ends_them(sent_before: int) -> None:
    endpoint = Endpoint()
    repository = rest(endpoint)
    statuses = send(repository, stopping=lambda: len(endpoint.calls) >= sent_before)
    assert endpoint.tables() == IN_ORDER[:sent_before]
    assert statuses == ["OK"] * sent_before + ["UNAVAILABLE"], "the save must not read OK"
    assert repository.circuit_state() == "CLOSED"


@pytest.mark.parametrize("failing", [(), ("news_items",), ("news_clusters", "news_items")])
def test_the_event_names_the_first_note_that_was_not_kept(failing: tuple[str, ...]) -> None:
    """Through the real sink, which drops every field that it does not know."""

    EVENTS_SINK.events.clear()
    endpoint = Endpoint(**{table: [httpx.Response(503)] for table in failing})
    _best_effort_persist(work(news=2), rest(endpoint))
    (event,) = [seen for seen in EVENTS_SINK.events if seen["event"] == "persistence_receipt"]
    assert event["receipt"] == "SAVED"
    assert event["missing_note"] == ("news_items" if failing else None)


@pytest.mark.parametrize("writer", [lambda inner: inner, OtherWriter], ids=["rest", "other"])
def test_a_circuit_that_opens_right_after_the_forecast_leaves_no_note_and_says_so(writer) -> None:
    """Another analysis fails between this one's forecast and its first note."""

    class Overtaken(SupabaseRestRepository):
        def save_forecast_bundle(self, *args, **kwargs):
            written = super().save_forecast_bundle(*args, **kwargs)
            self.mark_unavailable()
            return written

    EVENTS_SINK.events.clear()
    endpoint = Endpoint()
    _best_effort_persist(work(news=2), writer(rest(endpoint, Overtaken)))
    assert endpoint.tables() == [FORECAST]
    (event,) = [seen for seen in EVENTS_SINK.events if seen["event"] == "persistence_receipt"]
    assert (event["receipt"], event["overall"]) == ("SAVED", "UNAVAILABLE")
    assert event["missing_note"] == "analysis_timeframe_results"
