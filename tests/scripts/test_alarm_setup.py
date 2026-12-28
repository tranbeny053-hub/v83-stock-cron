"""One-time owner setup, entirely against a fake project."""

import json
import logging

import httpx
import pytest

from scripts import alarm_setup as setup

API = "https://healthchecks.io/api/v3"
PING = "https://hc-ping.com/11111111-2222-3333-4444-555555555555"
UPDATE = API + "/checks/22222222-3333-4444-5555-666666666666"
PRIVATE = "private-placeholder"
RECIPIENT = "recipient@example.invalid"
FAILURE = "Diễn tập chưa đạt. Hãy báo Claude."


@pytest.fixture
def project(monkeypatch, capsys, caplog):
    caplog.set_level(logging.INFO)
    monkeypatch.setattr(setup.sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr(setup.getpass, "getpass", lambda prompt: PRIVATE)
    calls = []
    sleeps = []
    monkeypatch.setattr(setup.time, "sleep", sleeps.append)
    monkeypatch.setattr(setup.time, "monotonic", lambda: sum(sleeps))

    def run(*, channels=2, deny=None, ping=PING, update=UPDATE, fault=None):
        def handle(request):
            url = str(request.url)
            calls.append((request.method, url))
            if url == PING:
                assert "X-Api-Key" not in request.headers
                if fault == "ping":
                    raise httpx.ReadError(url)
                return httpx.Response(200)
            assert request.headers["X-Api-Key"] == PRIVATE
            if deny:
                return httpx.Response(deny, text=PRIVATE)
            if url == API + "/channels/":
                return httpx.Response(200, json={"channels": [{"name": RECIPIENT}] * channels})
            if url == API + "/checks/":
                check = json.loads(request.content)
                calls[-1] += (check,)
                return httpx.Response(
                    200 if len(calls) == 2 else 201,
                    json={"ping_url": ping, "update_url": update, "body": PRIVATE},
                )
            assert url == UPDATE
            if request.method == "DELETE":
                return httpx.Response(503 if fault == "delete" else 204)
            if fault == "poll":
                raise httpx.ConnectError(url)
            if fault == "interrupt":
                raise KeyboardInterrupt
            down = len(sleeps) >= 2 and fault != "timeout"
            return httpx.Response(200, json={"status": "down" if down else "up"})

        code = setup.main([], transport=httpx.MockTransport(handle))
        out, err = capsys.readouterr()
        for private in (PRIVATE, RECIPIENT, "https://", PING, UPDATE):
            assert private not in out + err + caplog.text
        return code, out, calls, sleeps

    return run


def test_setup_and_disposable_drill(project):
    code, out, calls, sleeps = project()
    assert code == 0
    assert "Số nơi nhận cảnh báo: 2" in out
    assert calls[0] == ("GET", API + "/channels/")
    assert len(setup.CHECKS) == 5
    for i, (slug, name, timeout, grace, desc) in enumerate((*setup.CHECKS, setup.DRILL), 1):
        assert calls[i] == (
            "POST",
            API + "/checks/",
            dict(
                name=name,
                slug=slug,
                tags="ucpe",
                desc=desc,
                timeout=timeout,
                grace=grace,
                channels="*",
                unique=["slug"],
            ),
        )
        assert name + (" đã cập nhật" if i == 1 else " đã tạo") in out
    assert [(c[2]["slug"], c[2]["timeout"], c[2]["grace"]) for c in calls[1:7]] == [
        ("ucpe-ket-qua", 31536000, 3600),
        ("ucpe-kich-co", 31536000, 3600),
        ("ucpe-kiem-tra", 86400, 86400),
        ("ucpe-cham-diem", 86400, 43200),
        ("ucpe-khoa-ghi", 31536000, 3600),
        ("ucpe-dien-tap", 60, 60),
    ]
    assert calls[7:] == [("GET", PING), ("GET", UPDATE), ("GET", UPDATE), ("DELETE", UPDATE)]
    assert sleeps == [15, 15, 60]
    assert 'một email tên "UCPE: DIỄN TẬP, không phải lỗi thật".' in out
    assert "Diễn tập xong. Nếu trong hộp thư có email đó (xem cả mục Spam)" in out


@pytest.mark.parametrize("fault", ["interrupt", "poll", "ping", "timeout", "delete"])
def test_cleanup_even_if_drill_fails(project, fault):
    code, out, calls, sleeps = project(fault=fault)
    assert code == 1 and FAILURE in out and "Diễn tập xong" not in out
    assert calls[-1] == ("DELETE", UPDATE)
    assert calls.count(("GET", PING)) == 1
    if fault == "timeout":
        assert sleeps == [15] * 24


@pytest.mark.parametrize("ping", [PING + "/../other", "http://hc-ping.com/x", PING + "?leak"])
def test_invalid_ping_still_deletes(project, ping):
    code, out, calls, _ = project(ping=ping)
    assert code == 1 and FAILURE in out
    assert calls[7:] == [("DELETE", UPDATE)]


@pytest.mark.parametrize(
    "update",
    [
        UPDATE + "?x",
        UPDATE + "/..",
        API + "/checks/bad",
        UPDATE.replace(".io/", ".io.example.invalid/"),
    ],
)
def test_untrusted_update_url_is_never_contacted(project, update):
    code, out, calls, _ = project(update=update)
    assert code == 1 and FAILURE in out
    assert len(calls) == 7


@pytest.mark.parametrize(
    ("deny", "message"),
    [
        (
            None,
            "Chưa có nơi nhận cảnh báo. Mở trang Integrations của healthchecks.io, "
            "thêm email của bạn rồi chạy lại.",
        ),
        (401, "Khóa không đúng."),
        (403, "khóa không có quyền ghi"),
        (500, "Không thể thiết lập"),
    ],
)
def test_preflight_stops_before_first_write(project, deny, message):
    code, out, calls, _ = project(channels=0, deny=deny)
    assert code == 1 and message in out
    assert calls == [("GET", API + "/channels/")]


@pytest.mark.parametrize(("tty", "args"), [(False, []), (True, ["--key", PRIVATE])])
def test_key_only_through_terminal(monkeypatch, capsys, tty, args):
    monkeypatch.setattr(setup.sys.stdin, "isatty", lambda: tty)
    monkeypatch.setattr(setup.getpass, "getpass", lambda _: pytest.fail("unexpected prompt"))
    assert setup.main(args, transport=httpx.MockTransport(lambda _: pytest.fail())) == 2
    assert PRIVATE not in capsys.readouterr().out
