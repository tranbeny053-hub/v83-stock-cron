"""The REST writer's small notes, sent beside its circuit breaker (review OV-R1, 2026-12-29).

A note is a row that no saved analysis depends on: the time-frame result, a provider observation, a
news article, group or link. The repository's own methods send it through the circuit that guards
the saves, so one note that a healthy store refused once closed the door for 60 seconds, and the
analyses waiting to be saved were lost. That file is pinned, so the notes are sent from here:

- the same requests as the repository's own methods: table, body, parameters and headers;
- a note that fails is UNAVAILABLE. It never raises, and never opens or closes the circuit;
- a circuit that is not closed sends none: the store has just failed an analysis itself;
- an app that is stopping sends none either: its time goes to the analyses that still wait;
- after MAX_FAILED_NOTES the rest of the analysis's notes are not sent, so a store that has stopped
  answering holds a worker for two timeouts and not for one per note.

The repository's methods also hand each note to its process-memory copy. That copy keeps no note and
nothing reads one there, so nothing is handed to it here.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from typing import Any

from crypto_probability_engine.persistence.repository import SupabaseRestRepository

MAX_FAILED_NOTES = 2
_MERGE = "resolution=merge-duplicates,return=minimal"
# The repository's own method -> its table, the columns that make a row the same row, and Prefer.
_NOTES: dict[str, tuple[str, str | None, str]] = {
    "save_timeframe_result": ("analysis_timeframe_results", None, "return=minimal"),
    "save_provider_observation": ("provider_observations", None, "return=minimal"),
    "save_news_item": ("news_items", "item_id", _MERGE),
    "save_news_cluster": ("news_clusters", "cluster_id", _MERGE),
    "save_news_evidence_link": ("news_evidence_links", "run_id,cluster_id,item_id", _MERGE),
}
NOTE_TABLES = {method: table for method, (table, _same_row, _prefer) in _NOTES.items()}


def send_notes(
    repository: SupabaseRestRepository,
    notes: Iterable[tuple[str, Mapping[str, Any]]],
    stopping: Callable[[], bool],
) -> list[str]:
    """Send note after note, each named by the repository's own method for it: a status for each."""

    statuses: list[str] = []
    for method, row in notes:
        if stopping() or repository.circuit_state() != "CLOSED":
            # What is left is not stored, so the save as a whole must not read OK.
            statuses.append("UNAVAILABLE")
            break
        statuses.append(_send(repository, method, row))
        if statuses.count("UNAVAILABLE") >= MAX_FAILED_NOTES:
            break
    return statuses


def _send(repository: SupabaseRestRepository, method: str, row: Mapping[str, Any]) -> str:
    table, same_row, prefer = _NOTES[method]
    try:
        repository._request(  # noqa: SLF001
            "POST",
            table,
            json=row,
            params={"on_conflict": same_row} if same_row else None,
            prefer=prefer,
        )
    except Exception:
        return "UNAVAILABLE"
    return "OK"
