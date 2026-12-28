"""Audit finding F1 (2026-12-29): opening the history must not stop the saves.

With 2,349 stored runs the repository's own list read puts 500 run ids into one address. Supabase
refuses an address of about 16 KB with 520, and the circuit that guards the saves opened for 60
seconds. The REST stand-in below refuses the same way; everything else is production's code.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterator, Sequence

import httpx
import pytest
from fastapi.testclient import TestClient

from crypto_probability_engine.api.app import create_app
from crypto_probability_engine.api.auth import dev_limiter, hash_code, session_limiter
from crypto_probability_engine.config.settings import Settings
from crypto_probability_engine.persistence.history_reads import (
    BATCH_IDS,
    HistoryUnavailable,
    recent_runs_for_origin,
)
from crypto_probability_engine.persistence.repository import (
    InMemoryPersistenceRepository,
    SupabaseRestRepository,
)

BASE = "https://project.example.invalid"
USER = "USER_REQUESTED"
SMOKE = "CONTROLLED_SMOKE"
STORED_RUNS = 2349
# Supabase's documented limit is about 16 KB for the address and the headers together.
REFUSED_ABOVE_BYTES = 16_000
LONGEST_ALLOWED_BYTES = 6_000


def run_id(index: int) -> str:
    return f"run_{index:032x}"


class Store:
    """A PostgREST stand-in: newest-first runs, each with the origins of its predictions."""

    def __init__(
        self,
        origins: Sequence[Sequence[str]],
        *,
        answer: Callable[[httpx.Request, int], httpx.Response | None] | None = None,
        refused_above: int = REFUSED_ABOVE_BYTES,
    ) -> None:
        self.runs = [
            {
                "run_id": run_id(index),
                "symbol": "ETH",
                "normalized_symbol": "ETH/USDT",
                "analysis_mode": "METRICS_ONLY",
                "primary_timeframe": "4H",
                "analysis_hash": f"hash-{index}",
                "as_of_utc": "2026-12-29T00:00:00Z",
            }
            for index in range(len(origins))
        ]
        self.origins = {run_id(index): set(found) for index, found in enumerate(origins)}
        self.answer = answer
        self.refused_above = refused_above
        self.requests: list[httpx.Request] = []
        self.longest = 0

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        line = len(f"{request.method} ") + len(request.url.raw_path) + len(" HTTP/1.1\r\n")
        self.longest = max(self.longest, line)
        if line > self.refused_above:
            return httpx.Response(520)
        if self.answer is not None:
            chosen = self.answer(request, len(self.requests))
            if chosen is not None:
                return chosen
        if request.method != "GET":
            return httpx.Response(201)
        params = request.url.params
        table = request.url.path.removeprefix("/rest/v1/")
        if table == "analysis_runs":
            assert params["order"] == "created_at.desc"
            return httpx.Response(200, json=self.runs[: int(params["limit"])])
        asked = re.findall(r'"([^"]*)"', params["run_id"])
        if table == "analysis_run_details":
            return httpx.Response(200, json=[{"run_id": found} for found in asked])
        assert table == "predictions"
        origin = params["prediction_origin"].removeprefix("eq.")
        return httpx.Response(
            200, json=[{"run_id": found} for found in asked if origin in self.origins[found]]
        )

    def tables(self) -> list[str]:
        return [
            f"{request.method} {request.url.path.removeprefix('/rest/v1/')}"
            for request in self.requests
        ]


def rest(store: Store) -> SupabaseRestRepository:
    return SupabaseRestRepository(
        BASE, "test-key", client=httpx.Client(transport=httpx.MockTransport(store))
    )


@pytest.fixture
def client() -> Iterator[TestClient]:
    session_limiter.reset()
    dev_limiter.reset()
    settings = Settings(
        access_code_hash=hash_code("operator-test-code"),
        session_signing_key="test-signing-key",
        session_cookie_secure=False,
        data_mode="fixture",
    )
    with TestClient(create_app(settings)) as opened:
        assert opened.post("/v1/auth/login", json={"code": "operator-test-code"}).status_code == 200
        yield opened


# ---------------------------------------------------------------------------- the route


def test_the_history_opens_with_2349_stored_runs_and_the_next_save_goes_out(client) -> None:
    store = Store([(USER,)] * STORED_RUNS)
    repository = client.app.state.persistence_repository = rest(store)

    listed = client.get("/v1/runs").json()

    assert listed["source"] == "durable"
    assert [row["run_id"] for row in listed["runs"]] == [run_id(index) for index in range(100)]
    assert all(row["detail_available"] for row in listed["runs"])
    assert store.longest <= LONGEST_ALLOWED_BYTES
    assert repository.circuit_state() == "CLOSED"
    sent = len(store.requests)
    assert repository.save_timeframe_result({"run_id": "run_next"}) == "OK"
    assert store.tables()[sent:] == ["POST analysis_timeframe_results"]


@pytest.mark.parametrize("refused_table", ["analysis_runs", "predictions"])
@pytest.mark.parametrize("failure", ["520", "timeout", "not_json"])
def test_a_failed_read_lists_this_process_and_the_next_save_still_goes_out(
    client, refused_table, failure
) -> None:
    def refuse(request: httpx.Request, _count: int) -> httpx.Response | None:
        if request.method != "GET" or not request.url.path.endswith(f"/{refused_table}"):
            return None
        if failure == "timeout":
            raise httpx.ReadTimeout("no answer")
        return httpx.Response(520) if failure == "520" else httpx.Response(200, text="<html>")

    analysed = client.post("/v1/analyze", json={"symbol": "BTC"}).json()
    store = Store([(USER,)] * 150, answer=refuse)
    repository = client.app.state.persistence_repository = rest(store)

    listed = client.get("/v1/runs").json()

    assert listed["source"] == "in_process"
    assert [row["run_id"] for row in listed["runs"]] == [analysed["run_id"]]
    assert repository.circuit_state() == "CLOSED"
    assert repository.persistence_status() == "OK"
    assert repository.save_timeframe_result({"run_id": "run_next"}) == "OK"
    assert store.tables()[-1] == "POST analysis_timeframe_results"


def test_the_history_neither_closes_nor_needs_the_circuit_of_the_saves(client) -> None:
    """A failed save opened the circuit. The history is still read from the database, and the
    circuit stays exactly as the save left it."""

    store = Store([(USER,)] * 3)
    repository = client.app.state.persistence_repository = rest(store)
    repository.mark_unavailable()

    listed = client.get("/v1/runs").json()

    assert listed["source"] == "durable" and len(listed["runs"]) == 3
    assert repository.circuit_state() == "OPEN"
    assert repository.save_timeframe_result({"run_id": "run_next"}) == "UNAVAILABLE"


def test_an_empty_store_is_a_durable_empty_history(client) -> None:
    store = Store([])
    client.app.state.persistence_repository = rest(store)

    assert client.get("/v1/runs").json() == {"source": "durable", "runs": []}
    assert store.tables() == ["GET analysis_runs"], "no ids, so no second question"


# ---------------------------------------------------------------------------- the read


def test_the_reading_stops_as_soon_as_enough_runs_are_found() -> None:
    store = Store([(USER,)] * STORED_RUNS)
    rows = recent_runs_for_origin(rest(store), 100, prediction_origin=USER)
    assert len(rows) == 100
    assert store.tables() == ["GET analysis_runs", "GET predictions"]


def test_the_next_batch_is_read_only_while_runs_are_missing() -> None:
    # 60 of the first 100 candidates match, and 40 more are found inside the second batch.
    origins = [(USER,) if index % 5 < 3 else (SMOKE,) for index in range(500)]
    store = Store(origins)
    rows = recent_runs_for_origin(rest(store), 100, prediction_origin=USER)
    expected = [run_id(index) for index in range(500) if index % 5 < 3][:100]
    assert [row["run_id"] for row in rows] == expected
    assert store.tables().count("GET predictions") == 2
    asked = [
        re.findall(r'"([^"]*)"', request.url.params["run_id"])
        for request in store.requests[1:]
    ]
    assert [len(ids) for ids in asked] == [BATCH_IDS, BATCH_IDS]
    assert asked[0] + asked[1] == [run_id(index) for index in range(200)], "newest first"


@pytest.mark.parametrize("stored", [1, 99, 100, 101, 250, 340, 700])
@pytest.mark.parametrize("limit", [1, 7, 100])
def test_the_answer_is_the_repositorys_own_for_the_same_rows(stored: int, limit: int) -> None:
    """Order, limit, candidate window and the origin rule, against the method it replaces."""

    origins = [
        (USER, SMOKE) if index % 7 == 0 else (USER,) if index % 3 == 0 else (SMOKE,)
        if index % 3 == 1 else ()
        for index in range(stored)
    ]
    # The replaced method asks for every candidate at once, so its stand-in takes any address.
    new, old = Store(origins), Store(origins, refused_above=10**6)
    rows = recent_runs_for_origin(rest(new), limit, prediction_origin=USER)
    assert rows == rest(old).recent_runs_for_origin(limit, prediction_origin=USER)
    assert new.requests[0].url == old.requests[0].url, "the same candidates are asked for"
    window = min(max(limit * 5, limit), 500)
    assert [row["run_id"] for row in rows] == [
        run_id(index) for index in range(min(stored, window)) if USER in origins[index]
    ][:limit]


@pytest.mark.parametrize(
    "body",
    [{"message": "not a list"}, None, "text", 7],
    ids=["object", "null", "string", "number"],
)
@pytest.mark.parametrize("batch", [1, 2])
def test_a_batch_that_answers_a_malformed_body_is_a_failed_read(body: object, batch: int) -> None:
    def malformed(_request: httpx.Request, count: int) -> httpx.Response | None:
        return httpx.Response(200, json=body) if count == 1 + batch else None

    store = Store([(SMOKE,)] * 100 + [(USER,)] * 100, answer=malformed)
    repository = rest(store)
    with pytest.raises(HistoryUnavailable):
        recent_runs_for_origin(repository, 100, prediction_origin=USER)
    assert repository.circuit_state() == "CLOSED"


def test_a_failed_read_never_answers_from_the_repositorys_memory() -> None:
    store = Store([], answer=lambda _request, _count: httpx.Response(503))
    repository = rest(store)
    repository._fallback.save_run({"run_id": "run_memory"})  # noqa: SLF001
    repository._fallback.save_prediction(  # noqa: SLF001
        {"prediction_id": "run_memory:4H", "run_id": "run_memory", "prediction_origin": USER}
    )
    with pytest.raises(HistoryUnavailable):
        recent_runs_for_origin(repository, 100, prediction_origin=USER)


def test_an_unusual_run_id_is_quoted_inside_the_list() -> None:
    ids = ["ordinary", "comma,value", 'quote"value']
    sent: list[str] = []

    def answer(request: httpx.Request, _count: int) -> httpx.Response:
        if request.url.path.endswith("/analysis_runs"):
            return httpx.Response(200, json=[{"run_id": found} for found in ids])
        sent.append(request.url.params["run_id"])
        return httpx.Response(200, json=[{"run_id": "comma,value"}])

    rows = recent_runs_for_origin(rest(Store([], answer=answer)), 3, prediction_origin=USER)
    assert sent == ['in.("ordinary","comma,value","quote\\"value")']
    assert rows == [{"run_id": "comma,value"}]


# ---------------------------------------------------------------------------- other writers


def test_another_repository_keeps_its_own_method_and_status_check() -> None:
    class Direct:
        def __init__(self, status: str) -> None:
            self.status = status
            self.asked: list[tuple[int, str]] = []

        def recent_runs_for_origin(self, limit: int, *, prediction_origin: str) -> list[dict]:
            self.asked.append((limit, prediction_origin))
            return [{"run_id": "run_direct"}]

        def persistence_status(self) -> str:
            return self.status

    working = Direct("OK")
    assert recent_runs_for_origin(working, 5, prediction_origin=USER) == [{"run_id": "run_direct"}]
    assert working.asked == [(5, USER)]
    with pytest.raises(HistoryUnavailable):
        recent_runs_for_origin(Direct("UNAVAILABLE"), 5, prediction_origin=USER)
    with pytest.raises(HistoryUnavailable):
        recent_runs_for_origin(InMemoryPersistenceRepository(), 5, prediction_origin=USER)


def test_an_unknown_origin_is_refused_before_any_request() -> None:
    store = Store([(USER,)])
    with pytest.raises(ValueError):
        recent_runs_for_origin(rest(store), 5, prediction_origin="ANYTHING")
    assert store.requests == []
