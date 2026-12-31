"""Opening the history must not stop the saves, and must find the owner's own runs.

Audit finding F1 (2026-12-29): with 2,349 stored runs the repository's own list read puts 500 run
ids into one address. Supabase refuses an address of about 16 KB with 520, and the circuit that
guards the saves opened for 60 seconds. That read also stops at the newest 500 runs of every origin,
so the owner's analyses vanished behind the automatic ones (OV-BE-1).

The REST stand-in below refuses long addresses the same way and answers a list of ids in no order;
everything else is production's code.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterator, Sequence
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from fastapi.testclient import TestClient

from crypto_probability_engine.api import app as app_module
from crypto_probability_engine.api.app import RUN_LIST_LIMIT, create_app
from crypto_probability_engine.api.auth import dev_limiter, hash_code, session_limiter
from crypto_probability_engine.config.settings import Settings
from crypto_probability_engine.persistence.history_reads import (
    BATCH_IDS,
    HistoryUnavailable,
    recent_runs_for_origin,
    run_ids_with_detail,
)
from crypto_probability_engine.persistence.repository import (
    InMemoryPersistenceRepository,
    SupabaseRestRepository,
)
from crypto_probability_engine.persistence.run_store import InMemoryRunStore

BASE = "https://project.example.invalid"
USER = "USER_REQUESTED"
SMOKE = "CONTROLLED_SMOKE"
STORED_RUNS = 2349
# Supabase's documented limit is about 16 KB for the address and the headers together.
REFUSED_ABOVE_BYTES = 16_000
LONGEST_ALLOWED_BYTES = 6_000


def run_id(index: int) -> str:
    return f"run_{index:032x}"


def created_at(index: int) -> str:
    """Run 0 is the newest; two runs are 0.35 seconds apart. PostgreSQL drops trailing zeros."""

    text = (datetime(2026, 12, 29, tzinfo=UTC) - index * timedelta(seconds=0.35)).isoformat()
    moment, _, fraction = text.removesuffix("+00:00").partition(".")
    return moment + (f".{fraction.rstrip('0')}" if fraction else "") + "+00:00"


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
                "created_at": created_at(index),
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
        origin = params.get("prediction_origin", "").removeprefix("eq.")
        if "run_id" not in params:
            # The newest rows of the table: of one origin, or (the replaced method) of every one.
            assert params["order"] == "created_at.desc"
            rows = self.runs if table == "analysis_runs" else [
                {"run_id": run["run_id"]} for run in self.runs
                if origin in self.origins[run["run_id"]]
            ]
            return httpx.Response(200, json=rows[: int(params["limit"])])
        asked = asked_ids(request)
        if table == "analysis_runs":
            # Named by id, the rows come back in no useful order.
            return httpx.Response(
                200, json=[row for row in reversed(self.runs) if row["run_id"] in set(asked)]
            )
        if table == "analysis_run_details":
            return httpx.Response(200, json=[{"run_id": found} for found in asked])
        assert table == "predictions"
        return httpx.Response(
            200, json=[{"run_id": found} for found in asked if origin in self.origins[found]]
        )

    def tables(self) -> list[str]:
        return [
            f"{request.method} {request.url.path.removeprefix('/rest/v1/')}"
            for request in self.requests
        ]


def store_origins(store: Store) -> list[set[str]]:
    return [store.origins[run["run_id"]] for run in store.runs]


def asked_ids(request: httpx.Request) -> list[str]:
    return re.findall(r'"([^"]*)"', request.url.params["run_id"])


def rest(store: Store) -> SupabaseRestRepository:
    return SupabaseRestRepository(
        BASE, "test-key", client=httpx.Client(transport=httpx.MockTransport(store))
    )


def signed_in() -> TestClient:
    session_limiter.reset()
    dev_limiter.reset()
    settings = Settings(
        access_code_hash=hash_code("operator-test-code"),
        session_signing_key="test-signing-key",
        session_cookie_secure=False,
        data_mode="fixture",
    )
    opened = TestClient(create_app(settings))
    assert opened.post("/v1/auth/login", json={"code": "operator-test-code"}).status_code == 200
    return opened


@pytest.fixture
def client() -> Iterator[TestClient]:
    with signed_in() as opened:
        yield opened


# ---------------------------------------------------------------------------- the route


def test_the_history_opens_with_2349_stored_runs_and_the_next_save_goes_out(client) -> None:
    store = Store([(USER,)] * STORED_RUNS)
    repository = client.app.state.persistence_repository = rest(store)

    listed = client.get("/v1/runs").json()

    assert listed["source"] == "durable"
    assert RUN_LIST_LIMIT == 300
    assert [row["run_id"] for row in listed["runs"]] == [run_id(index) for index in range(300)]
    assert all(row["detail_available"] for row in listed["runs"])
    assert store.longest <= LONGEST_ALLOWED_BYTES
    # One names the runs, three read them, and three ask which of them have a detail.
    assert store.tables() == [
        "GET predictions", *["GET analysis_runs"] * 3, *["GET analysis_run_details"] * 3,
    ]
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


@pytest.mark.parametrize("origins", [[], [(SMOKE,)] * 700], ids=["nothing", "only_automatic"])
def test_a_store_without_the_owners_runs_is_a_durable_empty_history(client, origins) -> None:
    store = Store(origins)
    client.app.state.persistence_repository = rest(store)

    assert client.get("/v1/runs").json() == {"source": "durable", "runs": []}
    assert store.tables() == ["GET predictions"], "no ids, so no second question"


def test_the_owners_runs_are_found_behind_any_number_of_automatic_ones(client) -> None:
    """2,000 automatic runs are newer than all of the owner's: the replaced read, which looked at
    the newest 500 runs of every origin, showed an empty history."""

    store = Store([(SMOKE,)] * 2000 + [(USER,), (SMOKE,), (SMOKE,)] * 40)
    client.app.state.persistence_repository = rest(store)

    listed = client.get("/v1/runs").json()

    assert listed["source"] == "durable"
    assert [row["run_id"] for row in listed["runs"]] == [
        run_id(2000 + 3 * index) for index in range(40)
    ]
    assert store.tables() == ["GET predictions", "GET analysis_runs", "GET analysis_run_details"]
    replaced = rest(Store(store_origins(store), refused_above=10**6))
    assert replaced.recent_runs_for_origin(100, prediction_origin=USER) == []


def test_the_run_store_keeps_its_own_limit(client) -> None:
    """recent_run_limit (100) still bounds what this process holds, not what the history lists."""

    assert client.app.state.run_store.limit == 100
    store = Store([(USER,)] * 150)
    client.app.state.persistence_repository = rest(store)
    assert len(client.get("/v1/runs").json()["runs"]) == 150


# ---------------------------------------------------------------------------- the read


def test_the_reading_stops_as_soon_as_enough_runs_are_found() -> None:
    store = Store([(USER,)] * STORED_RUNS)
    rows = recent_runs_for_origin(rest(store), 100, prediction_origin=USER)
    assert len(rows) == 100
    assert store.tables() == ["GET predictions", "GET analysis_runs"]


@pytest.mark.parametrize("missing", [0, 1, 100])
def test_the_requests_are_bounded_and_a_run_that_is_not_stored_is_replaced(missing: int) -> None:
    """A prediction can name a run that is not stored. One batch more than the limit needs is
    named for that, so a full list takes four requests and never more than five."""

    store = Store([(USER,)] * STORED_RUNS)
    gone = {run_id(3 * index) for index in range(missing)}
    kept = [run for run in store.runs if run["run_id"] not in gone]
    named = list(store.runs)

    def answer(request: httpx.Request, _count: int) -> httpx.Response | None:
        if request.url.path.endswith("/predictions"):
            return httpx.Response(200, json=[
                {"run_id": run["run_id"]} for run in named[: int(request.url.params["limit"])]
            ])
        store.runs = kept
        return None

    store.answer = answer
    rows = recent_runs_for_origin(rest(store), 300, prediction_origin=USER)
    assert [row["run_id"] for row in rows] == [run["run_id"] for run in kept[:300]]
    assert len(store.requests) == (4 if missing == 0 else 5)
    asked = [asked_ids(request) for request in store.requests[1:]]
    assert {len(ids) for ids in asked} == {BATCH_IDS}
    assert [found for ids in asked for found in ids] == [
        run_id(index) for index in range(BATCH_IDS * len(asked))
    ], "newest first, and no run twice"


@pytest.mark.parametrize("stored", [1, 99, 100, 101, 250, 340])
@pytest.mark.parametrize("limit", [1, 7, 100])
def test_the_answer_is_the_repositorys_own_for_the_same_rows(stored: int, limit: int) -> None:
    """Rows, order, limit and the origin rule, against the method it replaces, wherever that one
    can see the owner's runs at all."""

    origins = [
        (USER, SMOKE) if index % 7 == 0 else (USER,) if index % 3 == 0 else (SMOKE,)
        if index % 3 == 1 else ()
        for index in range(stored)
    ]
    # The replaced method asks for every candidate at once, so its stand-in takes any address.
    new, old = Store(origins), Store(origins, refused_above=10**6)
    rows = recent_runs_for_origin(rest(new), limit, prediction_origin=USER)
    assert rows == rest(old).recent_runs_for_origin(limit, prediction_origin=USER)
    assert [row["run_id"] for row in rows] == [
        run_id(index) for index in range(stored) if USER in origins[index]
    ][:limit]


def test_a_run_named_twice_is_asked_for_and_listed_once() -> None:
    def answer(request: httpx.Request, _count: int) -> httpx.Response | None:
        if request.url.path.endswith("/predictions"):
            return httpx.Response(200, json=[{"run_id": run_id(n)} for n in (0, 0, 1, 0)])
        return None

    store = Store([(USER,)] * 2, answer=answer)
    rows = recent_runs_for_origin(rest(store), 100, prediction_origin=USER)
    assert [row["run_id"] for row in rows] == [run_id(0), run_id(1)]
    assert asked_ids(store.requests[1]) == [run_id(0), run_id(1)]


@pytest.mark.parametrize(
    "body",
    [{"message": "not a list"}, None, "text", 7],
    ids=["object", "null", "string", "number"],
)
@pytest.mark.parametrize("which", [1, 2, 3], ids=["the_names", "batch_one", "batch_two"])
def test_a_read_that_answers_a_malformed_body_is_a_failed_read(body: object, which: int) -> None:
    def malformed(_request: httpx.Request, count: int) -> httpx.Response | None:
        return httpx.Response(200, json=body) if count == which else None

    store = Store([(USER,)] * 200, answer=malformed)
    repository = rest(store)
    with pytest.raises(HistoryUnavailable):
        recent_runs_for_origin(repository, 200, prediction_origin=USER)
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
        if request.url.path.endswith("/predictions"):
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


def test_the_details_are_asked_for_in_batches_and_joined() -> None:
    """300 ids in one address would make 13 KB."""

    ids = [run_id(index) for index in range(250)]
    store = Store([(USER,)] * 250)
    found = run_ids_with_detail(rest(store), ids, prediction_origin=USER)
    assert found == set(ids)
    assert store.longest <= LONGEST_ALLOWED_BYTES
    assert store.tables() == ["GET analysis_run_details"] * 3
    assert [len(asked_ids(request)) for request in store.requests] == [100, 100, 50]
    nothing = Store([])
    assert run_ids_with_detail(rest(nothing), [], prediction_origin=USER) == set()
    assert nothing.requests == []


@pytest.mark.parametrize("failure", ["503", "timeout", "malformed"])
def test_a_batch_of_details_that_fails_costs_only_its_own_runs(failure: str) -> None:
    def second_fails(_request: httpx.Request, count: int) -> httpx.Response | None:
        if count != 2:
            return None
        if failure == "timeout":
            raise httpx.ReadTimeout("3 s")
        return httpx.Response(503) if failure == "503" else httpx.Response(200, json={})

    ids = [run_id(index) for index in range(250)]
    store = Store([(USER,)] * 250, answer=second_fails)
    repository = rest(store)
    found = run_ids_with_detail(repository, ids, prediction_origin=USER)
    assert found == set(ids[:100] + ids[200:])
    assert repository.circuit_state() == "CLOSED"


def test_another_repository_is_asked_through_its_own_lookup() -> None:
    asked: list[tuple[int, str]] = []

    class Direct:
        def run_ids_with_detail(self, run_ids, *, prediction_origin: str) -> set[str]:
            asked.append((len(run_ids), prediction_origin))
            return set(run_ids[:1])

    ids = [run_id(index) for index in range(150)]
    found = run_ids_with_detail(Direct(), ids, prediction_origin=USER)
    assert found == {ids[0], ids[100]} and asked == [(100, USER), (50, USER)]


def test_only_the_run_id_is_ever_read_from_the_predictions(client) -> None:
    """The stored probabilities have their own rule: reading them is an evaluation. The history
    needs the runs' names and nothing else, so no other column may ever be asked for here."""

    store = Store([(USER,), (SMOKE,)] * 700)
    repository = client.app.state.persistence_repository = rest(store)
    assert len(client.get("/v1/runs").json()["runs"]) == 300
    recent_runs_for_origin(repository, 7, prediction_origin=USER)
    run_ids_with_detail(repository, [run_id(0)], prediction_origin=USER)

    reads = [request.url.params for request in store.requests
             if request.url.path.endswith("/predictions")]
    assert len(reads) == 2
    for params in reads:
        assert params["select"] == "run_id"
        # Nothing is filtered or sorted by another column either.
        assert set(params) == {"select", "prediction_origin", "order", "limit"}
        assert params["order"] == "created_at.desc"


# ---------------------------------------------------------------------------- whose details


class Forgetful:
    """The run store at the one bad moment: a run it has just listed is gone when asked again."""

    def __init__(self, store: InMemoryRunStore) -> None:
        self.store, self.asked = store, set()

    def __getattr__(self, name: str):
        return getattr(self.store, name)

    def get(self, wanted: str) -> dict | None:
        if wanted in self.asked:
            return None
        self.asked.add(wanted)
        return self.store.get(wanted)


@pytest.mark.parametrize("way", ["durable", "in_process"])
def test_details_are_asked_only_for_runs_that_the_list_has_proven(monkeypatch, way: str) -> None:
    """The route has rows from the durable list and rows from this process. Only the first are
    proven to have a prediction of the owner's, which the detail route requires. So a run of this
    process is never asked for, even when the process has just let it go."""

    held = {
        "symbol": "BTC", "normalized_symbol": "BTC/USDT", "analysis_mode": "METRICS_ONLY",
        "as_of_utc": "2026-12-29T01:00:00Z", "analysis_hash": "h", "timeframes": {"primary": "4H"},
        "run_id": "run_reference", "reference_state": {"status": "SERVED"},
    }
    kept: list[Forgetful] = []

    def forgetful(limit: int) -> Forgetful:
        kept.append(Forgetful(InMemoryRunStore(limit=limit)))
        return kept[-1]

    monkeypatch.setattr(app_module, "InMemoryRunStore", forgetful)
    opened = signed_in()
    kept[-1].put("run_reference", held, prediction_origin=USER)
    refused = (lambda request, _count: None) if way == "durable" else (
        lambda request, _count: httpx.Response(520)
        if request.url.path.endswith("/predictions") else None)
    store = Store([(USER,)] * 3, answer=refused)
    opened.app.state.persistence_repository = rest(store)
    if way == "in_process":
        kept[-1].asked.add("run_reference")  # this way asks once, for the detail only

    listed = opened.get("/v1/runs").json()

    assert listed["source"] == way
    rows = {row["run_id"]: row["detail_available"] for row in listed["runs"]}
    asked = [found for request in store.requests
             if request.url.path.endswith("/analysis_run_details") for found in asked_ids(request)]
    assert rows.pop("run_reference") is False
    if way == "durable":
        assert rows == {run_id(index): True for index in range(3)}
        assert sorted(asked) == [run_id(index) for index in range(3)]
    else:
        assert rows == {} and asked == []


def test_an_unknown_origin_is_refused_before_any_request() -> None:
    store = Store([(USER,)])
    with pytest.raises(ValueError):
        recent_runs_for_origin(rest(store), 5, prediction_origin="ANYTHING")
    assert store.requests == []
