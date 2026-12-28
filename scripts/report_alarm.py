"""Post only validated status codes to the project's Healthchecks slugs."""

import argparse
import json
import logging
import os
import re
import signal
from pathlib import Path

import httpx

SLUGS = {
    "ucpe-ket-qua",
    "ucpe-kiem-tra",
    "ucpe-kich-co",
    "ucpe-khoa-ghi",
    "ucpe-cham-diem",
}
NOTE = re.compile(r"[A-Z0-9_ =,.%-]{0,200}")
Report = tuple[str, str, str]


def from_check(data: dict) -> list[Report]:
    result, size = data["result"], data["size"]
    drill = data.get("drill")
    reports = []
    if result in ("OK", "DEFECT"):
        # A long or odd list of codes must never stop the alarm itself.
        note = ",".join(data["codes"]).upper()[:180]
        if not note or not NOTE.fullmatch(note):
            note = result
        reports.append(("ucpe-ket-qua", "ok" if result == "OK" else "fail", note))
        if not drill:
            reports.append(("ucpe-kiem-tra", "ok", result))
    elif result != "OUTAGE":
        raise ValueError
    if size is not None:
        state = {"OK": "ok", "NEAR_LIMIT": "fail"}[size]
        reports.append(("ucpe-kich-co", state, size))
    if drill:
        return [(slug, state, "DRILL " + note) for slug, state, note in reports]
    token = data["token"]
    state = {"OK": "ok", "RENEW": "fail", "DATE_MISSING": "fail"}[token]
    reports.append(("ucpe-khoa-ghi", state, token))
    return reports


def parse_reports(argv) -> list[Report]:
    parser = argparse.ArgumentParser(allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--from", dest="source", type=Path)
    mode.add_argument("--slug")
    parser.add_argument("--state")
    parser.add_argument("--note")
    args = parser.parse_args(argv)
    if args.source:
        if args.state is not None or args.note is not None:
            raise ValueError
        reports = from_check(json.loads(args.source.read_text(encoding="utf-8")))
    else:
        reports = [(args.slug, args.state, args.note or "")]
    for slug, state, note in reports:
        if slug not in SLUGS or state not in ("ok", "fail") or not NOTE.fullmatch(note):
            raise ValueError
    return reports


def deliver(client, key, slug, state, note) -> bool:
    suffix = "/fail" if state == "fail" else ""
    url = f"https://hc-ping.com/{key}/{slug}{suffix}"
    for _ in range(3):
        try:
            response = client.post(url, content=note.encode("ascii"))
            status = response.status_code
            if response.is_success:
                break
        except Exception as exc:
            status = type(exc).__name__
    print(f"ALARM slug={slug} state={state} http={status}")
    return isinstance(status, int) and 200 <= status < 300


def main(argv=None, *, transport=None) -> int:
    try:
        reports = parse_reports(argv)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        print("ALARM=INVALID_INPUT")
        return 2
    key = os.environ.get("HC_PING_KEY")
    if not key:
        print("ALARM=NOT_CONFIGURED")
        return 0
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", key):
        print("ALARM=INVALID_CONFIGURATION")
        return 1

    # HTTPX's INFO log includes the entire URL. Keep it out of runner logs even on retries.
    previous = logging.root.manager.disable
    logging.disable()
    try:
        with httpx.Client(timeout=10, transport=transport, trust_env=False) as client:
            delivered = [deliver(client, key, *report) for report in reports]
        return 0 if all(delivered) else 1
    except Exception as exc:
        print(f"ALARM={type(exc).__name__}")
        return 1
    finally:
        logging.disable(previous)


if __name__ == "__main__":
    # A slow trickle outlasts an HTTP timeout. The scoring job must not wait for a report.
    signal.signal(signal.SIGALRM, lambda *_: os._exit(1))
    signal.alarm(120)
    raise SystemExit(main())
