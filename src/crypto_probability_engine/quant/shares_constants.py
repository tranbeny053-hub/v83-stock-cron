"""Constants calculated by this project from Binance public market data.

Licence CC BY-NC-SA 4.0, for non-commercial use. Last day of data: 2026-06-30.
"""

import hashlib
import json
from functools import cache
from pathlib import Path
from threading import Lock

SHARES_CONSTANTS_SHA256 = "520880a4775df8dcbfc0191d2b81bb38bb75e957868ef74de6a1cbd74b7a2095"
_DEFAULT_PATH = Path(__file__).with_name("shares_constants.json")
_DEFAULT_LOCK = Lock()


def _read_constants(path: str | Path) -> dict | None:
    try:
        raw = Path(path).read_bytes()
        if hashlib.sha256(raw).hexdigest() == SHARES_CONSTANTS_SHA256:
            contents = json.loads(raw)
            if isinstance(contents, dict):
                return contents
    except (OSError, ValueError, TypeError, RecursionError):
        return None
    return None


@cache
def _default_constants() -> dict | None:
    return _read_constants(_DEFAULT_PATH)


def load_shares_constants(path: str | Path | None = None) -> dict | None:
    """Return the pinned constants, caching the default file's result."""
    if path is not None:
        return _read_constants(path)
    with _DEFAULT_LOCK:
        return _default_constants()
