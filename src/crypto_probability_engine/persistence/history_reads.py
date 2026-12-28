"""The history list's own read: the newest runs of one origin (audit finding F1, 2026-12-29).

SupabaseRestRepository.recent_runs_for_origin asks for the predictions of up to 500 runs in ONE
address (45 bytes a run, about 22 KB). Supabase refuses an address of about 16 KB, and the
repository counts a refused read like a failed save: its circuit opens and every save is refused
for 60 seconds. That file is pinned, so the reading rule lives here:

- the ids go out in batches of at most BATCH_IDS, newest first, and the reading stops as soon as
  enough runs are found;
- a read that fails is HistoryUnavailable. It never opens or closes the circuit, which guards the
  saves, and it is never answered from process memory: the caller decides what to show instead.

The answer is the repository's own for the same stored rows: its candidates, order and limit, and
only runs proven to have a prediction of the origin.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from crypto_probability_engine.persistence.prediction_origin import validate_prediction_origin
from crypto_probability_engine.persistence.repository import (
    PersistenceRepository,
    SupabaseRestRepository,
    _quote_postgrest_filter_value,
)

# 100 run ids make a request line of about 4.7 KB, well under the 16 KB that Supabase refuses.
BATCH_IDS = 100
_CANDIDATE_COLUMNS = (
    "run_id,symbol,normalized_symbol,analysis_mode,primary_timeframe,"
    "disposition,total_score,data_source,is_live_data,analysis_hash,"
    "as_of_utc,created_at"
)


class HistoryUnavailable(RuntimeError):
    """The durable history could not be read. It says nothing about whether a save would work."""


def recent_runs_for_origin(
    repository: PersistenceRepository, limit: int, *, prediction_origin: str
) -> list[dict]:
    """The newest ``limit`` durable runs with a prediction of this origin, or HistoryUnavailable."""

    if isinstance(repository, SupabaseRestRepository):
        return _rest_recent_runs(
            repository, limit, prediction_origin=validate_prediction_origin(prediction_origin)
        )
    rows = repository.recent_runs_for_origin(limit, prediction_origin=prediction_origin)
    if repository.persistence_status() != "OK":
        raise HistoryUnavailable("durable persistence is unavailable")
    return rows


def _rest_recent_runs(
    repository: SupabaseRestRepository, limit: int, *, prediction_origin: str
) -> list[dict]:
    # Bounded, as the repository's own method: older matches outside the window are omitted.
    candidate_limit = min(max(limit * 5, limit), 500)
    candidates = [
        row
        for row in _read(
            repository,
            "analysis_runs",
            {
                "select": _CANDIDATE_COLUMNS,
                "order": "created_at.desc",
                "limit": str(candidate_limit),
            },
        )
        if isinstance(row, Mapping) and row.get("run_id") is not None
    ]
    found: list[dict] = []
    for start in range(0, len(candidates), BATCH_IDS):
        batch = candidates[start : start + BATCH_IDS]
        ids = ",".join(_quote_postgrest_filter_value(str(row["run_id"])) for row in batch)
        predictions = _read(
            repository,
            "predictions",
            {
                "select": "run_id",
                "prediction_origin": f"eq.{prediction_origin}",
                "run_id": f"in.({ids})",
            },
        )
        proven = {
            str(row["run_id"])
            for row in predictions
            if isinstance(row, Mapping) and row.get("run_id") is not None
        }
        found.extend(dict(row) for row in batch if str(row["run_id"]) in proven)
        if len(found) >= limit:
            break
    return found[:limit]


def _read(
    repository: SupabaseRestRepository, table: str, params: Mapping[str, str]
) -> list[Any]:
    """One GET with the repository's own headers and timeout, outside its circuit breaker."""

    try:
        rows = repository._request("GET", table, params=params)  # noqa: SLF001
    except Exception as exc:
        raise HistoryUnavailable("the durable history could not be read") from exc
    if not isinstance(rows, list):
        raise HistoryUnavailable("the durable history answered in an unreadable form")
    return rows
