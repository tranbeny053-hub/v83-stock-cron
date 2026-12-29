"""Audit finding F2 (2026-12-29): the forecast is sent before the small notes of its analysis.

An analysis stores a time-frame note, provider notes and, with news, about 30 news rows. They used
to go first, and the first one that failed opened the circuit, so the forecast was never sent. Now
the core goes first (the run, the detail and every forecast bundle) and the notes follow, in their
old order. Production's REST writer runs unchanged against an httpx.MockTransport.

Since the review OV-R1 the REST writer sends its notes beside its circuit, so a failed note costs
nothing but itself (test_note_writes.py). Every other repository type keeps its own methods, and
OtherWriter stands for one: it has the REST writer's methods without being one.
"""

from __future__ import annotations

import json
from typing import Any

import httpx
import pytest

from crypto_probability_engine.api import analysis_service, save_receipt
from crypto_probability_engine.api.analysis_service import (
    RECEIPT_COMMIT_UNKNOWN,
    RECEIPT_NOT_SAVED,
    RECEIPT_SAVED,
    PersistenceWork,
    _best_effort_persist,
    _persist_work_confirmed,
)
from crypto_probability_engine.persistence.note_writes import NOTE_TABLES
from crypto_probability_engine.persistence.repository import (
    OOSArmIdentityConflict,
    SupabaseRestRepository,
)

BASE = "https://project.example.invalid"
FORECAST = "rpc/save_forecast_bundle"
BUNDLE = "rpc/save_prediction_bundle"
OOS_ID = "oosb-" + "1" * 32 + ":4H:CANDIDATE"
SAVED_ANSWER = {
    "run": "INSERTED", "run_detail": "INSERTED", "prediction": "INSERTED",
    "feature_snapshot": "INSERTED", "derivatives_snapshot": None, "refused": False,
}
BUNDLE_ANSWER = {
    "prediction": "INSERTED", "feature_snapshot": "INSERTED", "derivatives_snapshot": None,
    "refused": False,
}
INSERTED = [{"prediction_id": "p", "snapshot_hash": "a" * 64}]
RUN = {"run_id": "run_r", "symbol": "BTC", "analysis_hash": "h" * 64}
DETAIL = {"run_id": "run_r", "analysis_hash": "h" * 64, "detail_payload": {"run_id": "run_r"}}


class Endpoint:
    """A PostgREST stand-in. ``faults`` maps a table to its answers, used in order, then 201."""

    def __init__(self, **faults: Any) -> None:
        self.faults = {name: list(answers) for name, answers in faults.items()}
        self.calls: list[tuple[str, Any]] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        table = request.url.path.removeprefix("/rest/v1/")
        self.calls.append((table, json.loads(request.content) if request.content else None))
        queued = self.faults.get(table.removeprefix("rpc/"))
        if queued:
            chosen = queued.pop(0)
            if isinstance(chosen, Exception):
                raise chosen
            if chosen is not None:
                return chosen
        if table == FORECAST:
            return httpx.Response(200, json=SAVED_ANSWER)
        if table == BUNDLE:
            return httpx.Response(200, json=BUNDLE_ANSWER)
        return httpx.Response(201, json=INSERTED if "snapshots" in table else None)

    def tables(self) -> list[str]:
        return [table for table, _body in self.calls]


class OtherWriter:
    """Another repository type with the same methods: its notes go through its own circuit."""

    def __init__(self, inner: SupabaseRestRepository) -> None:
        self._inner = inner

    def __getattr__(self, name: str):
        return getattr(self._inner, name)


class B9Writer(OtherWriter):
    """The REST writer without save_forecast_bundle: run and detail are written beside the bundle"""

    def __getattr__(self, name: str):
        if name == "save_forecast_bundle":
            raise AttributeError(name)
        return super().__getattr__(name)


def rest(endpoint: Endpoint, kind: type = SupabaseRestRepository, **options: Any):
    return kind(BASE, "test-key", client=httpx.Client(transport=httpx.MockTransport(endpoint)),
                **options)


def prediction(prediction_id: str = "run_r:4H") -> dict:
    origin = "SCHEDULED_SHADOW_EVIDENCE" if prediction_id.startswith("oosb-") else "USER_REQUESTED"
    return {"prediction_id": prediction_id, "run_id": "run_r", "prediction_origin": origin}


def work(*rows: dict, news: int = 0, detail: dict | None = DETAIL, **extra: Any) -> PersistenceWork:
    rows = rows or (prediction(),)
    values: dict[str, Any] = {
        "run_summary": RUN,
        "timeframe_result": {"run_id": "run_r", "timeframe": "4H"},
        "provider_observations": ({"provider": "binance"}, {"provider": "okx"}),
        "news_items": tuple({"item_id": f"i{n}"} for n in range(news)),
        "news_clusters": tuple({"cluster_id": f"c{n}"} for n in range(news)),
        "news_evidence_links": tuple(
            {"item_id": f"i{n}", "cluster_id": f"c{n}"} for n in range(news)
        ),
        "prediction_rows": rows,
        "feature_snapshot_rows": tuple(
            {"prediction_id": row["prediction_id"], "snapshot_payload": {"k": 1},
             "snapshot_hash": "a" * 64}
            for row in rows
        ),
        "run_detail_row": detail,
    }
    return PersistenceWork(**{**values, **extra})


def receipt(confirmation) -> tuple[str | None, str | None]:
    return confirmation.receipt, confirmation.receipt_reason


NOTES = ["analysis_timeframe_results", "provider_observations", "provider_observations"]


# ------------------------------------------------------------------------ the forecast goes first


def test_503_on_the_first_provider_note_does_not_cost_the_forecast() -> None:
    endpoint = Endpoint(provider_observations=[httpx.Response(503)])
    repository = rest(endpoint)
    confirmation = _persist_work_confirmed(work(), repository)
    assert endpoint.tables() == [FORECAST, *NOTES], "the forecast first, and the other notes too"
    assert receipt(confirmation) == (RECEIPT_SAVED, None)
    assert confirmation.prediction == "OK" and confirmation.feature_snapshot == "INSERTED"
    # The analysis is stored; the save as a whole still reports the missing note, as before.
    assert confirmation.overall == confirmation.background_status == "UNAVAILABLE"
    assert confirmation.missing_note == "provider_observations"
    assert repository.circuit_state() == "CLOSED" and repository.persistence_status() == "OK"


def test_another_writer_keeps_its_own_methods_and_its_own_circuit() -> None:
    endpoint = Endpoint(provider_observations=[httpx.Response(503)])
    repository = rest(endpoint)
    confirmation = _persist_work_confirmed(work(), OtherWriter(repository))
    assert endpoint.tables() == [FORECAST, "analysis_timeframe_results", "provider_observations"]
    assert receipt(confirmation) == (RECEIPT_SAVED, None)
    assert confirmation.overall == "UNAVAILABLE" and repository.circuit_state() == "OPEN"


def test_the_first_note_that_times_out_does_not_cost_the_forecast() -> None:
    endpoint = Endpoint(analysis_timeframe_results=[httpx.ReadTimeout("3 s")])
    confirmation = _persist_work_confirmed(work(), rest(endpoint))
    assert endpoint.tables() == [FORECAST, *NOTES]
    assert receipt(confirmation) == (RECEIPT_SAVED, None)


@pytest.mark.parametrize("failing", range(33))
def test_a_news_run_sends_its_forecast_before_its_33_notes(failing: int) -> None:
    """10 articles, 10 groups, 10 links, 2 providers, 1 time frame; any one of them may fail."""

    order = [*NOTES, *["news_items"] * 10, *["news_clusters"] * 10, *["news_evidence_links"] * 10]
    table = order[failing]
    earlier = order[:failing].count(table)
    endpoint = Endpoint(**{table: [None] * earlier + [httpx.Response(503)]})
    repository = rest(endpoint)
    confirmation = _persist_work_confirmed(work(news=10), repository)
    assert endpoint.tables() == [FORECAST, *order]
    assert confirmation.missing_note == table
    assert receipt(confirmation) == (RECEIPT_SAVED, None)
    assert confirmation.overall == "UNAVAILABLE" and repository.circuit_state() == "CLOSED"


def test_a_note_that_is_not_kept_still_counts_when_the_store_answers_again() -> None:
    class Refusing(SupabaseRestRepository):
        def save_provider_observation(self, row):
            return "UNAVAILABLE"

    endpoint = Endpoint()
    repository = OtherWriter(rest(endpoint, Refusing))
    confirmation = _persist_work_confirmed(work(), repository)
    assert repository.persistence_status() == "OK"
    assert receipt(confirmation) == (RECEIPT_SAVED, None)
    assert confirmation.overall == confirmation.background_status == "UNAVAILABLE"


def test_every_note_is_sent_once_in_its_old_order() -> None:
    endpoint = Endpoint()
    confirmation = _persist_work_confirmed(work(news=10), rest(endpoint))
    assert endpoint.tables() == [
        FORECAST, *NOTES, *["news_items"] * 10, *["news_clusters"] * 10,
        *["news_evidence_links"] * 10,
    ]
    bodies = [body for _table, body in endpoint.calls[1:]]
    sent = work(news=10)
    assert bodies == [
        sent.timeframe_result, *sent.provider_observations, *sent.news_items, *sent.news_clusters,
        *sent.news_evidence_links,
    ]
    assert receipt(confirmation) == (RECEIPT_SAVED, None)
    assert confirmation.overall == confirmation.background_status == "OK"
    assert confirmation.missing_note is None


def test_every_forecast_bundle_goes_before_the_notes() -> None:
    endpoint = Endpoint()
    _persist_work_confirmed(work(prediction("run_r:4H"), prediction("run_r:1H")), rest(endpoint))
    assert endpoint.tables() == [FORECAST, FORECAST, *NOTES]


# ------------------------------------------------------------------------ the other write paths


def test_beside_a_bundle_the_run_and_the_detail_still_go_first() -> None:
    endpoint = Endpoint()
    confirmation = _persist_work_confirmed(work(), B9Writer(rest(endpoint)))
    assert endpoint.tables() == ["analysis_runs", "analysis_run_details", BUNDLE, *NOTES]
    assert receipt(confirmation) == (RECEIPT_SAVED, None)


def test_a_reference_answer_without_a_forecast_stores_its_detail_before_the_notes() -> None:
    endpoint = Endpoint(analysis_timeframe_results=[httpx.Response(503)])
    served = work(prediction_rows=(), feature_snapshot_rows=(), reference_served=True)
    confirmation = _persist_work_confirmed(served, rest(endpoint))
    assert endpoint.tables() == ["analysis_runs", "analysis_run_details", *NOTES]
    assert receipt(confirmation) == (RECEIPT_SAVED, None)


def test_an_oos_row_keeps_its_own_write_and_goes_before_the_notes() -> None:
    endpoint = Endpoint()
    confirmation = _persist_work_confirmed(work(prediction(OOS_ID), detail=None), rest(endpoint))
    assert endpoint.tables() == [
        "analysis_runs", "predictions", "prediction_feature_snapshots", *NOTES
    ]
    assert receipt(confirmation) == (RECEIPT_SAVED, None)
    assert confirmation.overall == "OK"


def test_a_failed_snapshot_beside_a_saved_forecast_stays_partial() -> None:
    """It opens the circuit, so no note can follow. That adds nothing to what already failed: the
    collectors read PARTIAL here, and they still do."""

    endpoint = Endpoint(prediction_feature_snapshots=[httpx.Response(503)])
    confirmation = _persist_work_confirmed(work(prediction(OOS_ID), detail=None), rest(endpoint))
    assert endpoint.tables() == ["analysis_runs", "predictions", "prediction_feature_snapshots"]
    assert confirmation.public_result() == {
        "prediction": "OK", "feature_snapshot": "UNAVAILABLE", "derivatives_snapshot": None,
        "overall": "PARTIAL",
    }


def test_an_occupied_oos_identity_still_raises_and_still_leaves_its_notes() -> None:
    """The notes of a refused arm were stored before the refusal; they still are, and nothing a
    note does can hide the refusal."""

    endpoint = Endpoint(predictions=[httpx.Response(409)])
    with pytest.raises(OOSArmIdentityConflict):
        _persist_work_confirmed(work(prediction(OOS_ID), detail=None), rest(endpoint))
    assert endpoint.tables()[:2] == ["analysis_runs", "predictions"]

    class Occupied(SupabaseRestRepository):
        def save_prediction(self, row):
            raise OOSArmIdentityConflict("occupied")

    class OccupiedAndBroken(Occupied):
        def save_timeframe_result(self, row):
            raise RuntimeError("the note could not be built")

    endpoint = Endpoint()
    with pytest.raises(OOSArmIdentityConflict):
        _persist_work_confirmed(work(prediction(OOS_ID), detail=None), rest(endpoint, Occupied))
    assert endpoint.tables() == ["analysis_runs", *NOTES]
    with pytest.raises(OOSArmIdentityConflict):
        _persist_work_confirmed(
            work(prediction(OOS_ID), detail=None), OtherWriter(rest(Endpoint(), OccupiedAndBroken))
        )


# ------------------------------------------------------------------------ exceptions


NOTE_WRITERS = ("save_timeframe_result", "save_provider_observation", "save_news_item",
                "save_news_cluster", "save_news_evidence_link")


def raising(*methods: str) -> type:
    def fail(self, *args, **kwargs):
        raise RuntimeError("could not be built")

    return type("Raising", (SupabaseRestRepository,), dict.fromkeys(methods, fail))


@pytest.mark.parametrize("method", NOTE_WRITERS)
def test_a_note_that_raises_never_makes_a_saved_bundle_unknown(method: str) -> None:
    endpoint = Endpoint()
    repository = OtherWriter(rest(endpoint, raising(method)))
    confirmation = _persist_work_confirmed(work(news=2), repository)
    assert endpoint.tables()[0] == FORECAST
    assert confirmation.missing_note == NOTE_TABLES[method]
    assert receipt(confirmation) == (RECEIPT_SAVED, None)
    # The unexpected failure keeps its meaning for the save as a whole.
    assert confirmation.overall == confirmation.background_status == "UNAVAILABLE"
    assert repository.circuit_state() == "OPEN"


def test_a_note_that_raises_never_improves_a_receipt() -> None:
    refused = {**SAVED_ANSWER, "run": "NOT_KEPT", "run_detail": "NOT_KEPT",
               "prediction": "CONFLICT", "feature_snapshot": None, "refused": True}
    for answer, expected in (
        (httpx.Response(200, json=refused), (RECEIPT_NOT_SAVED, "CONFLICT")),
        (httpx.Response(500), (RECEIPT_COMMIT_UNKNOWN, "NO_CONFIRMATION")),
    ):
        endpoint = Endpoint(save_forecast_bundle=[answer])
        confirmation = _persist_work_confirmed(
            work(), OtherWriter(rest(endpoint, raising("save_timeframe_result")))
        )
        assert receipt(confirmation) == expected


def test_a_bundle_that_raises_is_unknown_and_its_notes_are_still_sent() -> None:
    endpoint = Endpoint()
    confirmation = _persist_work_confirmed(
        work(), rest(endpoint, raising("save_forecast_bundle"))
    )
    assert receipt(confirmation) == (RECEIPT_COMMIT_UNKNOWN, "UNCONFIRMED_EXCEPTION")
    assert confirmation.overall == "UNAVAILABLE"
    assert endpoint.tables() == NOTES


def test_a_run_write_that_raises_sends_nothing_after_it() -> None:
    endpoint = Endpoint()
    confirmation = _persist_work_confirmed(work(), B9Writer(rest(endpoint, raising("save_run"))))
    assert receipt(confirmation) == (RECEIPT_NOT_SAVED, "NOT_ATTEMPTED")
    assert endpoint.tables() == []


# ------------------------------------------------------------------------ what the owner reads


def test_the_save_line_says_saved_when_only_a_note_failed(monkeypatch) -> None:
    receipts = save_receipt.SaveReceipts()
    monkeypatch.setattr(save_receipt, "SAVE_RECEIPTS", receipts)
    receipts.open("run_r", save_receipt.PENDING)
    endpoint = Endpoint(provider_observations=[httpx.Response(503)])
    assert _best_effort_persist(work(), rest(endpoint)) == "UNAVAILABLE"
    assert receipts.get("run_r") == save_receipt.SAVED


def test_an_unknown_commit_waits_while_the_circuit_is_open(monkeypatch) -> None:
    """A SAVED receipt does not mean that the store answered last: a note of another writer, or
    another analysis, may have opened the circuit since. The strict read would not be sent at all,
    so it must not use up one of the pending commit's attempts."""

    pending = analysis_service._reconciliation.UnknownCommits()  # noqa: SLF001
    monkeypatch.setattr(analysis_service, "_UNKNOWN_COMMITS", pending)
    pending.add(analysis_service._reconciliation.UnknownCommit(  # noqa: SLF001
        "run_old", "h" * 64, ("run_old:4H",), first_seen=0.0))
    endpoint = Endpoint(provider_observations=[httpx.Response(503)])
    _best_effort_persist(work(), OtherWriter(rest(endpoint)))
    assert [commit.attempts for commit in pending.due()] == [0]


def test_after_the_minute_of_silence_the_forecast_is_the_trial_write() -> None:
    """The first write after an open circuit decides whether it closes. It is now the forecast."""

    now = [0.0]
    endpoint = Endpoint(save_forecast_bundle=[httpx.Response(503)])
    repository = rest(endpoint, clock=lambda: now[0])
    assert receipt(_persist_work_confirmed(work(), repository)) == (
        RECEIPT_COMMIT_UNKNOWN, "NO_CONFIRMATION")
    assert endpoint.tables() == [FORECAST], "a failed forecast opens the circuit: no note is sent"
    now[0] = 59.0
    sent = len(endpoint.calls)
    assert receipt(_persist_work_confirmed(work(), repository)) == (
        RECEIPT_NOT_SAVED, "CIRCUIT_OPEN")
    assert len(endpoint.calls) == sent
    now[0] = 61.0
    assert receipt(_persist_work_confirmed(work(), repository)) == (RECEIPT_SAVED, None)
    assert endpoint.tables()[sent:] == [FORECAST, *NOTES]
