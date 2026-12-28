import json
import logging
import os
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest

from scripts import report_alarm as report

KEY = "stub-private-value"
ROOT = f"https://hc-ping.com/{KEY}/"
ARGS = ["--slug", "ucpe-cham-diem", "--state", "fail", "--note", "DRILL"]


@pytest.fixture
def send(monkeypatch, capsys, caplog, tmp_path):
    caplog.set_level(logging.INFO)
    monkeypatch.setattr(os, "environ", {"HC_PING_KEY": KEY})

    def run(args=ARGS, *, data=None, statuses=(200,)):
        if data is not None:
            source = tmp_path / "result.json"
            source.write_text(json.dumps(data))
            args = ["--from", str(source)]
        calls = []

        def handle(request):
            assert request.method == "POST"
            assert set(request.extensions["timeout"].values()) == {10}
            assert str(request.url).startswith(ROOT)
            calls.append((str(request.url).removeprefix(ROOT), request.content.decode()))
            status = statuses[min(len(calls), len(statuses)) - 1]
            if status is None:
                raise httpx.ReadTimeout(str(request.url))
            return httpx.Response(status, text=str(request.url))

        code = report.main(args, transport=httpx.MockTransport(handle))
        out, err = capsys.readouterr()
        assert KEY not in out + err + caplog.text
        assert "hc-ping.com" not in out + err + caplog.text
        assert not err
        return code, calls, out

    return run


def test_missing_key(send):
    os.environ.clear()
    assert send() == (0, [], "ALARM=NOT_CONFIGURED\n")


@pytest.mark.parametrize("statuses", [(None, None, 200), (500, 502, 503), (None,)])
def test_delivery_retries_and_redacts(send, statuses):
    code, calls, out = send(statuses=statuses)
    assert calls == [("ucpe-cham-diem/fail", "DRILL")] * 3
    assert code == (0 if statuses[-1] == 200 else 1)
    assert out == f"ALARM slug=ucpe-cham-diem state=fail http={statuses[-1] or 'ReadTimeout'}\n"


@pytest.mark.parametrize("bad", ["ucpe-dien-tap", "unknown", "../ucpe-kiem-tra"])
def test_no_unknown_or_temporary_slug(send, bad):
    assert send(["--slug", bad, "--state", "ok"])[:2] == (2, [])


@pytest.mark.parametrize("note", ["A" * 201, "line", "OK\n", "A/B", "X:2", "🛑"])
def test_reject_unsafe_note(send, note):
    assert send([*ARGS[:-1], note])[:2] == (2, [])


@pytest.mark.parametrize(
    ("result", "size", "token", "expected"),
    [
        (
            "OK",
            "OK",
            "OK",
            [
                ("ucpe-ket-qua", "OK"),
                ("ucpe-kiem-tra", "OK"),
                ("ucpe-kich-co", "OK"),
                ("ucpe-khoa-ghi", "OK"),
            ],
        ),
        (
            "DEFECT",
            "NEAR_LIMIT",
            "RENEW",
            [
                ("ucpe-ket-qua/fail", "AVAX_ERROR_VALUEERROR,OTHER"),
                ("ucpe-kiem-tra", "DEFECT"),
                ("ucpe-kich-co/fail", "NEAR_LIMIT"),
                ("ucpe-khoa-ghi/fail", "RENEW"),
            ],
        ),
        ("OUTAGE", None, "DATE_MISSING", [("ucpe-khoa-ghi/fail", "DATE_MISSING")]),
        ("OUTAGE", "OK", "OK", [("ucpe-kich-co", "OK"), ("ucpe-khoa-ghi", "OK")]),
    ],
)
@pytest.mark.parametrize("drill", [None, "provider"])
def test_result_mapping(send, result, size, token, expected, drill):
    codes = ["AVAX_ERROR_ValueError", "OTHER"] if result == "DEFECT" else []
    data = dict(result=result, codes=codes, size=size, token=token, drill=drill)
    if drill:
        expected = [
            (path, "DRILL " + note)
            for path, note in expected
            if path.split("/")[0] in ("ucpe-ket-qua", "ucpe-kich-co")
        ]
    code, calls, out = send(data=data)
    assert code == 0 and calls == expected
    assert len(out.splitlines()) == len(expected)


@pytest.mark.parametrize(
    ("codes", "note"),
    [
        (["AVAX_NO_LINE_" + "X" * 48] * 5, ("AVAX_NO_LINE_" + "X" * 48 + ",") * 3),
        (["AVAX_ERROR_Lỗi"], "DEFECT"),
        (["A/B"], "DEFECT"),
    ],
)
def test_a_long_or_odd_code_never_stops_the_wrong_result_alarm(send, codes, note):
    data = dict(result="DEFECT", codes=codes, size=None, token="OK")
    code, calls, _ = send(data=data)
    assert code == 0
    assert calls[0] == ("ucpe-ket-qua/fail", note[:180])


def test_batch_reports_independent_failures(send):
    data = dict(result="OK", size=None, codes=[], token="RENEW")
    code, calls, _ = send(data=data, statuses=(500, 500, 500, 200))
    assert code == 1
    assert calls == [("ucpe-ket-qua", "OK")] * 3 + [
        ("ucpe-kiem-tra", "OK"),
        ("ucpe-khoa-ghi/fail", "RENEW"),
    ]


def test_a_trickling_server_cannot_hold_the_scoring_job():
    stand_in = """
import httpx, runpy, signal, sys, time
def shorter(seconds):
    print(seconds, flush=True)
    signal.setitimer(signal.ITIMER_REAL, 0.2)
signal.alarm = shorter
httpx.Client.post = lambda *_, **__: time.sleep(20)
runpy.run_path(sys.argv.pop(1), run_name="__main__")
"""
    started = time.monotonic()
    result = subprocess.run(  # noqa: S603 - the script itself, with a stand-in for the network
        [sys.executable, "-c", stand_in, str(Path(report.__file__)), *ARGS],
        env={"HC_PING_KEY": KEY},
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    assert result.returncode == 1 and result.stdout == "120\n"
    assert KEY not in result.stderr and time.monotonic() - started < 10
