"""Encrypted owner backups, with fake volumes, fake processes and fake PostgreSQL."""

from __future__ import annotations

import hashlib
import json
import os
import shlex
import signal
import stat
import subprocess
import sys
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest

from scripts import quarterly_backup as backup

BIN = Path("/fake/pg")
HOST = "aws-0-test.pooler.supabase.com"
USER = "postgres.abc123"
URI = f"postgresql://{USER}@{HOST}:5432/postgres"
DB_KEY = "db-needle$@/end"
IMAGE_KEY = "image-needle! "
ROW = "private-value-needle"
LEAK = " ".join((HOST, USER, DB_KEY, IMAGE_KEY, ROW))
PARAMS = {"host": HOST, "user": USER, "port": "5432", "dbname": "postgres", "password": DB_KEY}
SNAP = "00000003-0000000B-1"
# Only plain CREATE ROLE lines reach the scratch cluster, and never its own superuser's.
ROLES = """
CREATE ROLE anon;
ALTER ROLE anon WITH NOSUPERUSER;
CREATE ROLE supabase_admin;
CREATE ROLE "odd-role";
CREATE ROLE evil; DROP DATABASE postgres;
GRANT anon TO "odd-role";
"""
PRIMARY = ("public", "prediction_feature_snapshots")
OTHER = ("ucpe_lattice", 'quoted" table')
VERSION = ["pg_dump", "pg_dumpall", "pg_restore"]


class Stub:
    """A mount holds files only until detach. Retain its contents in memory between calls."""

    def __init__(self, root):
        self.folder = root / "new" / "backups"
        self.image = self.folder / f"UCPE-sao-luu-{date.today()}.sparseimage"
        self.images = {}
        self.mounted = {}
        self.calls = []
        self.events = []
        self.queries = []
        self.connections = []
        self.messages = []
        self.fail = None
        self.interrupt = False
        self.rows = {PRIMARY: (3, -7, 12), OTHER: (0, 0, 0)}
        self.marker = True
        self.readable = True
        self.waits = []
        self.version = "17.6"
        self.open = False
        self.info = SimpleNamespace(server_version=170006)
        self.socket = Path("/private/socket")
        self.superuser = "supabase_admin"

    def event(self, step):
        self.events.append(step)
        if step == self.fail:
            if self.interrupt:
                raise KeyboardInterrupt(LEAK)
            raise RuntimeError(LEAK)

    def runner(self, args, *, input, env, capture_output, check):
        assert capture_output and not check
        self.calls.append((args, input, env))
        tool = Path(args[0]).name
        stdout = LEAK.encode()
        if args[1] == "--version":
            step = tool + "-version"
            stdout = f"{tool} (PostgreSQL) {self.version} (brew)\n{LEAK}".encode()
        elif tool == "hdiutil":
            path = Path(args[-1])
            if args[1] == "create":
                step = "create"
                path.write_bytes(b"encrypted")
                self.images[path] = {}
            elif args[1] == "attach":
                step = "attach-ro" if "-readonly" in args else "attach"
                mount = Path(args[args.index("-mountpoint") + 1])
                assert stat.S_IMODE(mount.parent.stat().st_mode) == 0o700
                self.mounted[mount] = path
                for name, content in self.images[path].items():
                    (mount / name).write_bytes(content)
            else:
                target = self.mounted[path]
                step = "detach" if target == self.image else "detach-temp"
                if self.fail != step:
                    for item in path.iterdir():
                        self.images[target][item.name] = item.read_bytes()
                        item.unlink()
                    del self.mounted[path]
        elif tool in ("pg_dump", "pg_dumpall"):
            assert self.open
            step = tool
            text = tool + ROW + (ROLES if tool == "pg_dumpall" else "")
            Path(args[-1].removeprefix("--file=")).write_bytes(text.encode())
        else:
            step = "list" if "--list" in args else "restore"
        if self.fail == step and not self.interrupt:
            self.events.append(step)
            err = f"{LEAK}\n{tool}: error: connection to server {LEAK}\n"
            err += f"{tool}: error: No space left {LEAK}"
            return subprocess.CompletedProcess(args, 1, stdout, err.encode())
        self.event(step)
        return subprocess.CompletedProcess(args, 0, stdout, b"")

    @contextmanager
    def connect(self, **params):
        self.connections.append(params)
        self.event("connect")
        self.open = True
        self.queries.append([])
        try:
            yield self
        finally:
            self.open = False
            self.event("close")

    def execute(self, query, params=None):
        text = query if isinstance(query, str) else query.as_string()
        self.queries[-1].append(text)
        if text in backup.SETTINGS:
            self.event("settings")
            return None
        if "to_regclass" in text:
            assert params == ("public.prediction_feature_snapshots",) and "relkind = 'r'" in text
            result = (1,) if self.marker else None
        elif "pg_export_snapshot" in text:
            self.event("snapshot")
            result = (SNAP,)
        elif "to_regnamespace" in text:
            result = ("ucpe_lattice" if OTHER in self.rows else None,)
        elif text == backup.LATTICE_READABLE:
            assert params == ("ucpe_lattice",)
            result = (self.readable if OTHER in self.rows else None,)
        elif text == backup.TABLES:
            self.event("catalog")
            return SimpleNamespace(
                fetchall=lambda: [row for row in self.rows if row[0] in params[0]]
            )
        else:
            self.event("aggregate")
            result = next(
                value
                for (schema, name), value in self.rows.items()
                if backup.sql.Identifier(schema, name).as_string() in text
            )
        return SimpleNamespace(fetchone=lambda: result)

    clean_pg_environment = staticmethod(backup.scratch.clean_pg_environment)

    def start(self, bin_dir, work, name):
        assert (bin_dir, name) == (BIN, "scratch")
        assert self.mounted[work] != self.image
        self.event("start")
        return self

    def psql(self, *, command, database="postgres"):
        self.event(
            {
                ("postgres", 'CREATE ROLE anon;\nCREATE ROLE "odd-role";'): "roles",
                ("postgres", 'CREATE DATABASE "ucpe_restore"'): "new-db",
                ("ucpe_restore", "DROP SCHEMA public"): "drop-public",
            }[database, command]
        )

    def stop(self, cluster):
        assert cluster is self
        self.event("stop")

    def make(self):
        return backup.make_backup(
            self.folder,
            PARAMS,
            IMAGE_KEY,
            BIN,
            runner=self.runner,
            output=self.messages.append,
            connect=self.connect,
        )

    def rehearse(self, connection=None):
        return backup.rehearse_backup(
            self.image,
            IMAGE_KEY,
            BIN,
            runner=self.runner,
            output=self.messages.append,
            connect=self.connect,
            clusters=self,
            connection=connection,
        )

    def check_private(self):
        visible = repr(self.messages) + repr([args for args, _, _ in self.calls])
        for files in self.images.values():
            visible += files.get("manifest.json", b"").decode()
        for value in LEAK.split():
            assert value not in visible


@pytest.fixture
def stub(tmp_path, monkeypatch):
    fake = Stub(tmp_path)
    monkeypatch.setattr(Path, "is_mount", lambda path: path in fake.mounted)
    monkeypatch.setattr(backup.shutil, "disk_usage", lambda _: SimpleNamespace(free=2**32))
    original = backup.tempfile.mkdtemp

    def private_dir(suffix=None, prefix=None, dir=None):
        return original(suffix=suffix, prefix=prefix, dir=tmp_path)

    monkeypatch.setattr(backup.tempfile, "mkdtemp", private_dir)
    monkeypatch.setattr(backup.time, "sleep", fake.waits.append)
    yield fake
    fake.check_private()


@pytest.fixture
def made(stub):
    assert stub.make() == 0
    stub.calls.clear()
    stub.messages.clear()
    stub.events.clear()
    return stub


def create_args(path):
    return [
        "hdiutil",
        "create",
        "-size",
        "4g",
        "-type",
        "SPARSE",
        "-encryption",
        "AES-256",
        "-stdinpass",
        "-fs",
        "APFS",
        "-volname",
        "UCPE-SAO-LUU",
        str(path),
    ]


def attach_args(mount, image, *, readonly=False):
    args = ["hdiutil", "attach", "-stdinpass", "-nobrowse", "-mountpoint", mount]
    return args + (["-readonly"] if readonly else []) + [str(image)]


def versions():
    return [[str(BIN / tool), "--version"] for tool in VERSION]


def test_make(stub, monkeypatch):
    monkeypatch.setenv("PGHOSTADDR", "unwanted")
    assert stub.make() == 0
    assert os.environ["PGHOSTADDR"] == "unwanted"
    assert stat.S_IMODE(stub.folder.stat().st_mode) == 0o700
    assert stub.connections == [{**PARAMS, "sslmode": "require"}]
    args = [call[0] for call in stub.calls]
    mount, read = args[4][5], args[8][5]
    assert args == [
        *versions(),
        create_args(stub.image),
        attach_args(mount, stub.image),
        [
            str(BIN / "pg_dump"),
            "--format=custom",
            f"--snapshot={SNAP}",
            "--schema=public",
            "--schema=ucpe_lattice",
            f"--file={mount}/ucpe.dump",
        ],
        [
            str(BIN / "pg_dumpall"),
            "--roles-only",
            "--no-role-passwords",
            f"--file={mount}/roles.sql",
        ],
        ["hdiutil", "detach", mount],
        attach_args(read, stub.image, readonly=True),
        [str(BIN / "pg_restore"), "--list", f"{read}/ucpe.dump"],
        ["hdiutil", "detach", read],
    ]
    for index, (_, data, env) in enumerate(stub.calls):
        assert data == (IMAGE_KEY.encode() if index in (3, 4, 8) else b"")
        pg = {key: value for key, value in env.items() if key.startswith("PG")}
        expected = {
            "PGUSER": USER,
            "PGHOST": HOST,
            "PGDATABASE": "postgres",
            "PGPORT": "5432",
            "PGPASSWORD": DB_KEY,
            "PGSSLMODE": "require",
        }
        assert pg == (expected if index in (5, 6) else {})
    files = stub.images[stub.image]
    manifest = json.loads(files["manifest.json"])
    assert manifest["schema"] == "ucpe-backup.v1"
    assert manifest["tools"] == dict.fromkeys(VERSION, "17.6")
    assert manifest["server_version"] == 170006
    assert manifest["created_utc"].endswith("+00:00")
    assert manifest["sha256"] == {
        name: hashlib.sha256(files[name]).hexdigest() for name in ("ucpe.dump", "roles.sql")
    }
    assert manifest["tables"] == [
        {"name": backup.MARKER, "rows": 3, "check": hashlib.sha256(b"3:-7:12").hexdigest()[:16]},
        {"name": ".".join(OTHER), "rows": 0, "check": hashlib.sha256(b"0:0:0").hexdigest()[:16]},
    ]
    visible = "\n".join(stub.messages)
    assert all(
        token in visible
        for token in (
            backup.MARKER,
            str(stub.image),
            "9 byte",
            hashlib.sha256(b"encrypted").hexdigest(),
            "Google Drive",
        )
    )
    assert not stub.mounted


def test_closed_terminal_cleans_up_like_ctrl_c(monkeypatch):
    seen = {}
    monkeypatch.setattr(signal, "signal", seen.__setitem__)
    backup._close_like_interrupt()
    assert seen == dict.fromkeys((signal.SIGHUP, signal.SIGTERM), signal.default_int_handler)
    with pytest.raises(KeyboardInterrupt):
        seen[signal.SIGHUP](signal.SIGHUP, None)
    source = Path(backup.__file__).read_text(encoding="utf-8")
    assert source.endswith("    _close_like_interrupt()\n    raise SystemExit(main())\n")


def test_optional_schema(stub):
    del stub.rows[OTHER]
    assert stub.make() == 0
    assert "--schema=ucpe_lattice" not in stub.calls[5][0]
    assert not any("KHÔNG có trong bản sao" in line for line in stub.messages)


def test_unreadable_schema_is_left_out_and_said(stub):
    stub.readable = False
    assert stub.make() == 0
    assert "--schema=public" in stub.calls[5][0]
    assert "--schema=ucpe_lattice" not in stub.calls[5][0]
    manifest = json.loads(stub.images[stub.image]["manifest.json"])
    assert manifest["left_out"] == ["ucpe_lattice"]
    assert [table["name"] for table in manifest["tables"]] == [backup.MARKER]
    assert sum("KHÔNG có trong bản sao: ucpe_lattice" in line for line in stub.messages) == 1
    stub.messages.clear()
    del stub.rows[OTHER]  # what a restore of this backup really holds
    assert stub.rehearse() == 0
    assert stub.messages[-2].startswith("KHÔNG có trong bản sao: ucpe_lattice")
    assert stub.messages[-1] == "PHỤC HỒI THỬ: ĐẠT"


def test_a_busy_volume_is_detached_again(stub):
    run, busy = stub.runner, [1, 1]

    def runner(args, **kwargs):
        if args[:2] == ["hdiutil", "detach"] and busy:
            busy.pop()
            return subprocess.CompletedProcess(args, 16, b"", b"hdiutil: couldn't unmount")
        return run(args, **kwargs)

    stub.runner = runner
    assert stub.make() == 0
    assert stub.waits == [1, 2] and not stub.mounted


def test_rehearse(made, monkeypatch):
    monkeypatch.setenv("PGHOST", "unwanted")
    assert made.rehearse() == 0
    assert os.environ["PGHOST"] == "unwanted"
    assert made.messages[-1] == "PHỤC HỒI THỬ: ĐẠT"
    assert len(made.messages) == 3 and all("khớp" in line for line in made.messages[:-1])
    assert made.events[-5:] == ["aggregate", "close", "stop", "detach-temp", "detach"]
    assert made.connections[-1] == {
        "host": str(made.socket),
        "user": made.superuser,
        "dbname": "ucpe_restore",
        "sslmode": "require",
    }
    args = [call[0] for call in made.calls]
    read, temporary, work = args[3][5], Path(args[4][-1]), args[5][5]
    assert args == [
        *versions(),
        attach_args(read, made.image, readonly=True),
        create_args(temporary),
        attach_args(work, temporary),
        [
            str(BIN / "pg_restore"),
            "--exit-on-error",
            "--no-owner",
            "--no-privileges",
            "-h",
            str(made.socket),
            "-U",
            made.superuser,
            "-d",
            "ucpe_restore",
            f"{read}/ucpe.dump",
        ],
        ["hdiutil", "detach", work],
        ["hdiutil", "detach", read],
    ]
    random_key = made.calls[4][1]
    assert len(random_key) >= 32 and b"\n" not in random_key and random_key != IMAGE_KEY.encode()
    assert random_key.decode() not in repr(args) + repr(made.messages)
    assert [call[1] for call in made.calls] == [
        b"",
        b"",
        b"",
        IMAGE_KEY.encode(),
        random_key,
        random_key,
        b"",
        b"",
        b"",
    ]
    assert all("PGPASSWORD" not in env for _, _, env in made.calls)
    assert not temporary.parent.exists() and made.image.exists()
    queries, restored = made.queries
    assert (
        restored[: len(backup.SETTINGS)] == queries[: len(backup.SETTINGS)] == list(backup.SETTINGS)
    )
    assert "SET LOCAL idle_in_transaction_session_timeout = 0" in queries
    sums = [q for q in queries if "md5" in q]
    assert sums == [q for q in restored if "md5" in q]
    assert len(sums) == 2 and '"ucpe_lattice"."quoted"" table"' in sums[1]
    assert "md5(t::text)" in sums[0] and sums[0].count("::bit(64)::bigint::numeric") == 2
    assert "count(*)" in sums[0] and sums[0].count("sum(") == 2
    assert "relkind = 'r'" in backup.TABLES and made.events.count("catalog") == 1


@pytest.mark.parametrize("change", ["count", "sum", "missing", "extra"])
def test_differences(made, change):
    if change == "count":
        made.rows[PRIMARY] = (4, -7, 12)
    elif change == "sum":
        made.rows[PRIMARY] = (3, -7, 13)
    elif change == "missing":
        del made.rows[PRIMARY]
    else:
        made.rows["public", "extra"] = (0, 0, 0)
    assert made.rehearse() == 1
    assert made.messages[-1] == "PHỤC HỒI THỬ: KHÔNG ĐẠT"
    assert sum("KHÔNG KHỚP" in line for line in made.messages) == 1
    assert len(made.messages) == (4 if change == "extra" else 3)


@pytest.mark.parametrize("file", ["roles.sql", "ucpe.dump"])
def test_corruption_stops_before_scratch(made, file):
    made.images[made.image][file] += b"x"
    assert made.rehearse() == 1
    assert made.events[3:] == ["attach-ro", "detach"]
    assert "không khớp" in made.messages[0]


@pytest.mark.parametrize("params", [{"host": HOST}, {"dbname": URI}, {"dbname": "host=remote"}])
def test_rehearsal_cannot_redirect_to_another_server(made, params):
    assert made.rehearse(params) == 1
    assert "start" not in made.events and not made.mounted


@pytest.mark.parametrize("interrupt", [False, True])
@pytest.mark.parametrize(
    ("step", "cleanup"),
    [
        ("pg_dump-version", []),
        ("create", []),
        ("attach", ["detach"]),
        ("connect", ["detach"]),
        ("settings", ["close", "detach"]),
        ("snapshot", ["close", "detach"]),
        ("catalog", ["close", "detach"]),
        ("aggregate", ["close", "detach"]),
        ("pg_dump", ["close", "detach"]),
        ("pg_dumpall", ["close", "detach"]),
        ("close", ["detach"]),
        ("detach", []),
        ("attach-ro", ["detach"]),
        ("list", ["detach"]),
    ],
)
def test_make_rollback(stub, step, cleanup, interrupt):
    stub.fail, stub.interrupt = step, interrupt
    assert stub.make() == 1
    if step == "detach" and not interrupt:
        cleanup = ["detach"] * 4  # tried five times in all
    assert stub.events[stub.events.index(step) + 1 :] == cleanup
    assert not stub.folder.parent.exists()
    assert stub.messages[-1] == "Không tạo được bản sao lưu."
    if step == "detach":
        assert shlex.join(["hdiutil", "detach", str(next(iter(stub.mounted)))]) in stub.messages
    else:
        assert not stub.mounted
    if step == "pg_dump" and not interrupt:
        assert stub.messages[0] == "pg_dump: error: Không kết nối được cơ sở dữ liệu."


@pytest.mark.parametrize("interrupt", [False, True])
@pytest.mark.parametrize(
    "step",
    [
        "attach-ro",
        "create",
        "attach",
        "start",
        "roles",
        "new-db",
        "drop-public",
        "restore",
        "connect",
        "aggregate",
        "stop",
        "detach-temp",
        "detach",
    ],
)
def test_rehearsal_rollback(made, step, interrupt):
    made.fail, made.interrupt = step, interrupt
    assert made.rehearse() == 1
    assert made.messages[-1] == "PHỤC HỒI THỬ: KHÔNG ĐẠT"
    cleanup = [step] * 4 if step.startswith("detach") and not interrupt else []
    if step == "aggregate":
        cleanup.append("close")
    if step in ("roles", "new-db", "drop-public", "restore", "connect", "aggregate"):
        cleanup.append("stop")
    if step not in ("attach-ro", "create", "detach-temp", "detach"):
        cleanup.append("detach-temp")
    if step != "detach":
        cleanup.append("detach")
    assert made.events[made.events.index(step) + 1 :] == cleanup
    assert made.image.read_bytes() == b"encrypted"
    assert all(not p.exists() for p in made.images if p != made.image)


def test_no_overwrite(made):
    original = made.image.read_bytes()
    assert made.make() == 1
    assert made.image.read_bytes() == original
    assert [call[0] for call in made.calls] == versions()


def test_no_unlink_dangling_link(stub):
    stub.folder.mkdir(mode=0o700, parents=True)
    stub.image.symlink_to(stub.folder / "absent")
    assert stub.make() == 1
    assert stub.image.is_symlink()


def test_refuse_other_database(stub):
    stub.marker = False
    assert stub.make() == 1
    assert "UCPE" in stub.messages[0]
    assert "snapshot" not in stub.events and "pg_dump" not in stub.events
    assert stub.events[-2:] == ["close", "detach"]


def test_refuse_bare_mount(stub, monkeypatch):
    monkeypatch.setattr(Path, "is_mount", lambda _: False)
    assert stub.make() == 1
    assert not stub.connections and not stub.mounted


@pytest.mark.parametrize("version", ["16.10", "17.5", "18.0", "17.6beta", LEAK])
def test_version_refused(stub, version):
    stub.version = version
    assert stub.make() == 1
    assert not stub.images


@pytest.mark.parametrize("reason", ["git-file", "git-dir", "space", "public"])
def test_bad_destination(stub, monkeypatch, reason):
    if reason == "space":
        monkeypatch.setattr(backup.shutil, "disk_usage", lambda _: SimpleNamespace(free=2**31 - 1))
    elif reason == "public":
        stub.folder.mkdir(parents=True)
        stub.folder.chmod(0o755)
    else:
        marker = stub.folder.parent.parent / ".git"
        marker.touch() if reason == "git-file" else marker.mkdir()
    assert stub.make() == 1
    assert not stub.images


@pytest.mark.parametrize(
    "bad",
    [
        URI.replace("postgresql", "postgres"),
        URI.replace("5432", "6543"),
        URI.replace("@", f":{DB_KEY}@"),
        URI.replace("@", ":hidden@"),
        URI + "?sslmode=require",
        URI + "#x",
        URI + "\n",
        URI.replace("postgres.", "user."),
        URI.replace(HOST, "local"),
        URI.replace(HOST, HOST + ".example"),
        URI.replace(HOST, "-test.pooler.supabase.com"),
        URI.replace("/postgres", "/other"),
    ],
    ids=[str(i) for i in range(12)],
)
def test_uri(bad):
    with pytest.raises(backup.Refusal) as caught:
        backup.parse_uri(bad)
    assert DB_KEY not in str(caught.value)
    assert "hidden" not in str(caught.value)
    assert "mật khẩu" in str(caught.value)


@pytest.mark.parametrize(
    "key", ["", "a" * 11, IMAGE_KEY + "\n", IMAGE_KEY + "á", IMAGE_KEY + "\x7f"]
)
def test_bad_key(key):
    with pytest.raises(backup.Refusal):
        backup.check_key(key, key)


def test_credentials():
    assert backup.parse_uri(URI) == {k: v for k, v in PARAMS.items() if k != "password"}
    backup.check_key("a" * 12, "a" * 12)
    with pytest.raises(backup.Refusal) as caught:
        backup.check_key(IMAGE_KEY, IMAGE_KEY + "x")
    assert IMAGE_KEY not in str(caught.value)
    err = backup._child_error("pg_restore", f"pg_restore: error: {LEAK}".encode())
    assert all(token not in repr(err) for token in LEAK.split())


@pytest.mark.parametrize(
    "platform,terminal", [("linux", True), ("darwin", False), ("darwin", True)]
)
def test_cli(stub, monkeypatch, platform, terminal):
    monkeypatch.setattr(sys, "platform", platform)
    monkeypatch.setattr(sys, "stdin", SimpleNamespace(isatty=lambda: terminal))
    monkeypatch.setattr(sys.stdout, "isatty", lambda: terminal)
    answers = iter([URI, DB_KEY, IMAGE_KEY, IMAGE_KEY])
    monkeypatch.setattr(backup.getpass, "getpass", lambda _: next(answers))
    seen = []
    monkeypatch.setattr(backup, "make_backup", lambda *a, **kw: seen.append(a) or 0)
    args = ["make", "--dir", str(stub.folder), "--pg-bin", str(BIN)]
    result = backup.main(args, runner=stub.runner, output=stub.messages.append)
    if platform == "darwin" and terminal:
        assert result == 0 and seen[0][:3] == (stub.folder, PARAMS, IMAGE_KEY)
        assert "không ai" in stub.messages[1]
    else:
        assert result == 1 and not seen and not stub.calls


@pytest.mark.parametrize("interrupt", [False, True])
@pytest.mark.parametrize("stage", ["save", "verify", "hash"])
def test_file_failure(stub, stage, interrupt, monkeypatch):
    def broken(*args, **kwargs):
        stub.event("file-error")

    stub.fail, stub.interrupt = "file-error", interrupt
    if stage == "save":
        monkeypatch.setattr(Path, "write_text", broken)
    elif stage == "verify":
        monkeypatch.setattr(backup, "_verify", broken)
    else:
        digest = backup._digest
        monkeypatch.setattr(backup, "_digest", lambda p: broken() if p == stub.image else digest(p))
    assert stub.make() == 1
    assert stub.events[stub.events.index("file-error") + 1 :] == (
        [] if stage == "hash" else ["detach"]
    )
    assert not stub.mounted and not stub.folder.parent.exists()


def test_scratch_socket_and_later_release(stub):
    stub.version = "17.12"
    local = {"host": str(stub.socket), "user": stub.superuser, "dbname": "local"}
    assert (
        backup.make_backup(
            stub.folder,
            local,
            IMAGE_KEY,
            BIN,
            runner=stub.runner,
            output=stub.messages.append,
            connect=stub.connect,
        )
        == 0
    )
    assert stub.connections[0]["host"] == str(stub.socket)
    assert stub.calls[5][2]["PGHOST"] == str(stub.socket)


def test_rehearse_cli(made, monkeypatch):
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr(sys, "stdin", SimpleNamespace(isatty=lambda: True))
    monkeypatch.setattr(sys.stdout, "isatty", lambda: True)
    inputs = iter([IMAGE_KEY])
    monkeypatch.setattr(backup.getpass, "getpass", lambda _: next(inputs))
    seen = []
    monkeypatch.setattr(backup, "rehearse_backup", lambda *a, **kw: seen.append(a) or 0)
    args = ["rehearse", str(made.image), "--pg-bin", str(BIN)]
    assert backup.main(args, runner=made.runner, output=made.messages.append) == 0
    assert seen[0][:2] == (made.image, IMAGE_KEY)
