"""Only what says something about the store may call the store unavailable (OV-BE-2b, 2026-12-29).

The mark opens the circuit for 60 seconds, and every analysis that waits is refused. A full queue
and a failed note have lost it (OV-BE-1, OV-BE-2). Here is the rest of the rule: each caller of
analysis_service._mark_repository_unavailable that is left, and each that is gone.
"""

from __future__ import annotations

import httpx
import pytest

from crypto_probability_engine.api import analysis_service, save_receipt
from crypto_probability_engine.api.analysis_service import (
    _best_effort_persist,
    _persist_work_confirmed,
    current_persistence_status,
    persist_analysis_now,
)
from tests.persistence.test_forecast_before_notes import (
    FORECAST,
    NOTES,
    OOS_ID,
    RUN,
    SAVED_ANSWER,
    B9Writer,
    Endpoint,
    prediction,
    raising,
    receipt,
    rest,
    work,
)

NO_FEATURE = httpx.Response(200, json={**SAVED_ANSWER, "feature_snapshot": None})
CONFLICT = httpx.Response(200, json={
    "run": "IDENTICAL_DUPLICATE", "run_detail": "IDENTICAL_DUPLICATE",
    "prediction": "IDENTICAL_DUPLICATE", "feature_snapshot": "CONFLICT",
    "derivatives_snapshot": None, "refused": True,
})
SNAPSHOT_CASES = {
    "the feature snapshot could not be built": (
        NO_FEATURE, {"feature_snapshot_rows": (), "feature_snapshot_build_failed": True},
        ("NOT_SAVED", "INCOMPLETE_BUNDLE"), None),
    "the derivatives snapshot could not be built": (
        None, {"derivatives_snapshot_build_failed": True},
        ("NOT_SAVED", "INCOMPLETE_BUNDLE"), "INSERTED"),
    "the feature snapshot conflicts": (CONFLICT, {}, ("NOT_SAVED", "CONFLICT"), "CONFLICT"),
}


# ------------------------------------------------------------------------ what no longer marks it


@pytest.mark.parametrize("case", list(SNAPSHOT_CASES))
def test_a_missing_snapshot_is_told_by_its_analysis_and_not_by_the_store(
    monkeypatch, case: str
) -> None:
    answer, missing, expected, feature = SNAPSHOT_CASES[case]
    events: list[dict] = []
    monkeypatch.setattr(analysis_service, "emit", lambda _name, **fields: events.append(fields))
    receipts = save_receipt.SaveReceipts()
    monkeypatch.setattr(save_receipt, "SAVE_RECEIPTS", receipts)
    receipts.open("run_r", save_receipt.PENDING)
    endpoint = Endpoint(save_forecast_bundle=[answer])
    repository = rest(endpoint)

    assert _best_effort_persist(work(**missing), repository) == "UNAVAILABLE"

    assert repository.circuit_state() == "CLOSED" and repository.persistence_status() == "OK"
    # Every sign of this analysis is what it was: the event, the status, the receipt.
    (event,) = events
    assert (event["receipt"], event["receipt_reason"]) == expected
    assert (event["overall"], event["background_status"]) == ("PARTIAL", "UNAVAILABLE")
    assert event["feature_snapshot"] == feature and event["prediction"] == "OK"
    assert event["missing_note"] is None
    assert receipts.get("run_r") == save_receipt.FAILED
    assert endpoint.tables() == [FORECAST, *NOTES]
    # And the analysis that waited behind it is saved.
    assert receipt(_persist_work_confirmed(work(), repository)) == ("SAVED", None)


@pytest.mark.parametrize("path", ["beside_the_bundle", "oos_row"])
def test_the_same_on_the_other_write_paths(path: str) -> None:
    repository = rest(Endpoint())
    if path == "beside_the_bundle":
        row, writer = prediction(), B9Writer(repository)
    else:
        row, writer = prediction(OOS_ID), repository
    confirmation = _persist_work_confirmed(
        work(row, detail=None, derivatives_snapshot_build_failed=True), writer
    )
    assert (confirmation.overall, receipt(confirmation)) == (
        "PARTIAL", ("NOT_SAVED", "INCOMPLETE_BUNDLE"))
    assert repository.circuit_state() == "CLOSED"


def test_an_analysis_that_cannot_be_prepared_does_not_mark_it(monkeypatch) -> None:
    def broken(*_args, **_kwargs):
        raise KeyError("a field of this analysis")

    monkeypatch.setattr(analysis_service, "_persistence_work", broken)
    repository = rest(Endpoint())
    assert persist_analysis_now(dict(RUN), repository)["overall"] == "UNAVAILABLE"
    assert repository.circuit_state() == "CLOSED"


# ------------------------------------------------------------------------ what still marks it


@pytest.mark.parametrize(
    "answer",
    [httpx.Response(503), httpx.ReadTimeout("3 s"), httpx.Response(200, json={"bad": 1})],
    ids=["503", "timeout", "unreadable"],
)
def test_a_failed_forecast_still_marks_it(answer: object) -> None:
    repository = rest(Endpoint(save_forecast_bundle=[answer]))
    _persist_work_confirmed(work(), repository)
    assert repository.circuit_state() == "OPEN"


def test_an_exception_out_of_a_store_call_still_marks_it() -> None:
    """The writer turns its store's failures into UNAVAILABLE. This answer escapes it: a list
    where a word belongs. Whatever escapes may be the store's doing."""

    unreadable = httpx.Response(200, json={**SAVED_ANSWER, "run": ["INSERTED"]})
    for repository in (
        rest(Endpoint(save_forecast_bundle=[unreadable])),
        rest(Endpoint(), raising("save_forecast_bundle")),
    ):
        confirmation = _persist_work_confirmed(work(), repository)
        assert receipt(confirmation) == ("COMMIT_UNKNOWN", "UNCONFIRMED_EXCEPTION")
        assert repository.circuit_state() == "OPEN"


def test_a_status_that_cannot_be_read_still_marks_it() -> None:
    repository = rest(Endpoint(), raising("persistence_status"))
    assert current_persistence_status(repository) == "UNAVAILABLE"
    assert repository.circuit_state() == "OPEN"

    repository = rest(Endpoint(), raising("persistence_status"))
    confirmation = _persist_work_confirmed(work(), repository)
    assert confirmation.background_status == "UNAVAILABLE"
    assert receipt(confirmation) == ("SAVED", None)
    assert repository.circuit_state() == "OPEN"
