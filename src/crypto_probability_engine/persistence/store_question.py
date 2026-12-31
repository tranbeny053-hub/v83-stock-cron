"""One question to the store before a waiting save is refused (owner, 2026-12-29, point 11).

"Khi một lần lưu bị lỗi, app được hỏi cơ sở dữ liệu đúng một lần xem còn hoạt động không; nếu còn
thì lưu tiếp các kết quả đang chờ, không gửi kết quả nào hai lần."

One failed request opens the REST writer's circuit for 60 seconds, and every save behind it is
refused without being sent: one forecast that the database refused, or one watchlist read that timed
out, cost up to 27 of 30 analyses. So the next save asks first, with one small read beside the
circuit:

- an answer closes the circuit, and the saves that wait are sent. Each is sent for the first time;
  the one that failed stays failed;
- no answer, or an error, changes nothing: the saves are refused as before, until the circuit's own
  60 seconds are over;
- one question for one failure, however many saves wait and whichever worker meets it first. The
  next failure is asked about once more, and nothing here ever repeats a question by itself.

The rule it stands beside is S8 (api/commit_reconciliation.py): no payload is ever sent again.
"""

from __future__ import annotations

import threading
from weakref import WeakKeyDictionary

from crypto_probability_engine.persistence.repository import SupabaseRestRepository

_LOCK = threading.Lock()
# The failure each repository was last asked about, told by when its circuit was to close again.
_ASKED_ABOUT: WeakKeyDictionary[SupabaseRestRepository, float] = WeakKeyDictionary()


def ask_after_a_failure(repository: object) -> bool | None:
    """Whether the store answered; None when there was nothing to ask. Never raises."""

    if not isinstance(repository, SupabaseRestRepository) or repository.circuit_state() != "OPEN":
        return None
    # A second worker waits here for the first one's answer instead of asking as well.
    with _LOCK:
        failure = repository._circuit_open_until  # noqa: SLF001
        if repository.circuit_state() != "OPEN" or _ASKED_ABOUT.get(repository) == failure:
            return None
        try:
            rows = repository._request(  # noqa: SLF001
                "GET", "analysis_runs", params={"select": "run_id", "limit": "1"}
            )
            answered = isinstance(rows, list)
        except Exception:
            answered = False
        # A failure that came in meanwhile is older than this answer, so it is answered with it.
        _ASKED_ABOUT[repository] = repository._circuit_open_until  # noqa: SLF001
        if answered:
            repository._mark_ok()  # noqa: SLF001
        return answered
