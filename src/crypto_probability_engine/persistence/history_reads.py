"""The history list's own reads: the newest runs of one origin (audit finding F1, 2026-12-29).

SupabaseRestRepository.recent_runs_for_origin asks for the predictions of up to 500 runs in ONE
address (45 bytes a run, about 22 KB). Supabase refuses an address of about 16 KB, and the
repository counts a refused read like a failed save: its circuit opens and every save is refused
for 60 seconds. It also looks only at the newest 500 runs of EVERY origin, so the owner's older
analyses disappeared behind the automatic ones. That file is pinned, so the reading rule lives here:

- the predictions of the origin are asked first: they name its newest runs, however many runs of
  other origins lie between. The runs themselves are then read by id;
- the ids go out in batches of at most BATCH_IDS, and the reading stops when enough runs are found;
- a read that fails is HistoryUnavailable. It never opens or closes the circuit, which guards the
  saves, and it is never answered from process memory: the caller decides what to show instead.

The order (newest run first) and the visibility rule (only a stored run with a prediction of the
origin) are the repository's own.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from crypto_probability_engine.persistence.prediction_origin import validate_prediction_origin
from crypto_probability_engine.persistence.repository import (
    PersistenceRepository,
    SupabaseRestRepository,
    _quote_postgrest_filter_value,
)

# 100 run ids make a request line of about 4.7 KB, well under the 16 KB that Supabase refuses.
BATCH_IDS = 100
_RUN_COLUMNS = (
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


def run_ids_with_detail(
    repository: PersistenceRepository, run_ids: Sequence[str], *, prediction_origin: str
) -> set[str]:
    """The repository's own lookup, asked in batches: it puts all the ids into one address."""

    found: set[str] = set()
    for start in range(0, len(run_ids), BATCH_IDS):
        found |= repository.run_ids_with_detail(
            run_ids[start : start + BATCH_IDS], prediction_origin=prediction_origin
        )
    return found


def _rest_recent_runs(
    repository: SupabaseRestRepository, limit: int, *, prediction_origin: str
) -> list[dict]:
    """At most 1 + (limit / BATCH_IDS + 1) requests, whatever the store holds: five for 300 runs.

    One names the runs, one reads each batch of them. The one batch more than the limit needs is
    read only when a named run is not stored, or is named twice. A normal full list takes four.
    """

    named = _read(
        repository,
        "predictions",
        {
            "select": "run_id",
            "prediction_origin": f"eq.{prediction_origin}",
            "order": "created_at.desc",
            "limit": str(limit + BATCH_IDS),
        },
    )
    run_ids = list(
        dict.fromkeys(
            str(row["run_id"])
            for row in named
            if isinstance(row, Mapping) and row.get("run_id") is not None
        )
    )
    found: list[dict] = []
    for start in range(0, len(run_ids), BATCH_IDS):
        ids = ",".join(
            _quote_postgrest_filter_value(run_id) for run_id in run_ids[start : start + BATCH_IDS]
        )
        rows = _read(
            repository, "analysis_runs", {"select": _RUN_COLUMNS, "run_id": f"in.({ids})"}
        )
        found.extend(dict(row) for row in rows if isinstance(row, Mapping))
        if len(found) >= limit:
            break
    # A batch comes back in no order. The database writes every created_at in one UTC form, so its
    # text sorts as its time does.
    found.sort(key=lambda row: str(row.get("created_at") or ""), reverse=True)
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
