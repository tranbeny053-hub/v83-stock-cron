"""Owner's encrypted quarterly backup and offline rehearsal on macOS."""

from __future__ import annotations

import argparse
import fcntl
import getpass
import hashlib
import json
import os
import re
import secrets
import shlex
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
import warnings
from collections.abc import Callable, Iterator, Mapping
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import psycopg
from psycopg import sql

from scripts.restore_proof import scratch

BIN_DIRS = (
    Path("/opt/homebrew/opt/postgresql@17/bin"),
    Path("/usr/local/opt/postgresql@17/bin"),
)
MARKER = "public.prediction_feature_snapshots"
LATTICE = "ucpe_lattice"
FILES = ("ucpe.dump", "roles.sql")
FORMAT = "ucpe-backup.v1"
DETACH_WAITS = (1, 2, 4, 8, 0)  # seconds; macOS may still be reading a new volume
FAILED = "Không tạo được bản sao lưu."
VERDICT = "PHỤC HỒI THỬ: "
URI = re.compile(
    r"postgresql://(postgres\.[a-z0-9]+)@"
    r"([a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.pooler\.supabase\.com):5432/postgres"
)
SETTINGS = (
    "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY",
    "SET LOCAL statement_timeout = 0",
    "SET LOCAL idle_in_transaction_session_timeout = 0",  # idle while pg_dump runs
    "SET LOCAL TimeZone = 'UTC'",
    "SET LOCAL DateStyle = 'ISO'",
    "SET LOCAL IntervalStyle = 'postgres'",
    "SET LOCAL bytea_output = 'hex'",
    "SET LOCAL extra_float_digits = 3",
    "SET LOCAL search_path = pg_catalog",
    "SET LOCAL row_security = off",
)
TABLES = """
    SELECT n.nspname, c.relname
    FROM pg_class AS c JOIN pg_namespace AS n ON n.oid = c.relnamespace
    WHERE c.relkind = 'r' AND n.nspname = ANY(%s)
    ORDER BY 1, 2
"""
# The pilot's schema belongs to a role of its own (migration 0019), so the login may have no
# right to read it. NULL: no such schema, or an empty one. Rights in public are never waived.
LATTICE_READABLE = """
    SELECT bool_and(has_schema_privilege(n.oid, 'USAGE') AND has_table_privilege(c.oid, 'SELECT'))
    FROM pg_class AS c JOIN pg_namespace AS n ON n.oid = c.relnamespace
    WHERE c.relkind IN ('r', 'S') AND n.nspname = %s
"""
CREATE_ROLE = re.compile(r'CREATE ROLE ("[^"]+"|[a-z_][a-z0-9_$]*);')
CHECKSUM = sql.SQL("""
    SELECT count(*),
           coalesce(sum(('x' || substr(h, 1, 16))::bit(64)::bigint::numeric), 0),
           coalesce(sum(('x' || substr(h, 17, 16))::bit(64)::bigint::numeric), 0)
    FROM (SELECT md5(t::text) AS h FROM ONLY {} AS t) AS hashes
""")
Output = Callable[[str], None]
Runner = Callable[..., subprocess.CompletedProcess[bytes]]


class Refusal(Exception):
    """Only fixed, owner-safe messages may cross the CLI boundary."""


def parse_uri(value: str) -> dict[str, str]:
    match = URI.fullmatch(value)
    if not match:
        authority = value.partition("://")[2].rpartition("@")[0]
        if ":" in authority or "password" in value.lower():
            raise Refusal("Đường dẫn có mật khẩu. Hãy bỏ mật khẩu rồi thử lại.")
        raise Refusal("Cần đường dẫn Session pooler của Supabase, cổng 5432, không có mật khẩu.")
    return {"user": match[1], "host": match[2], "port": "5432", "dbname": "postgres"}


def check_key(key: str, repeat: str) -> None:
    if len(key) < 12 or not key.isascii() or not key.isprintable():
        raise Refusal("Mật khẩu sao lưu cần ít nhất 12 ký tự ASCII in được.")
    if key != repeat:
        raise Refusal("Hai lần nhập mật khẩu sao lưu không giống nhau.")


def _child_error(tool: str, stderr: bytes) -> Refusal:
    # Even the first error can contain a COPY value, credentials, or SQL. Retain only
    # the tool/error prefix and translate known categories from that one line.
    prefix = f"{tool}: error:"
    line = next(
        (s for s in stderr.decode(errors="replace").splitlines() if s.startswith(prefix)), ""
    )
    if not line:
        return Refusal(f"Không chạy được {tool}.")
    reason = "Không thực hiện được bước này."
    if "password authentication failed" in line:
        reason = "Sai thông tin đăng nhập."
    elif "could not connect" in line or "connection to server" in line:
        reason = "Không kết nối được cơ sở dữ liệu."
    elif "No space left" in line:
        reason = "Ổ đĩa đã hết chỗ."
    elif "extension " in line or "schema " in line:
        reason = "Hãy nhờ Claude kiểm tra phần mở rộng hoặc lược đồ còn thiếu."
    return Refusal(f"{prefix} {reason}")


def _run(runner: Runner, args: list[str], data: bytes = b"", **env: str) -> bytes:
    result = runner(
        args,
        input=data,
        capture_output=True,
        check=False,
        env={"PATH": "/usr/bin:/bin", "LC_ALL": "C", **env},
    )
    if result.returncode:
        if args[:2] == ["hdiutil", "attach"]:
            raise Refusal("Không mở được ổ đĩa. Hãy kiểm tra tệp và mật khẩu sao lưu.")
        raise _child_error(Path(args[0]).name, result.stderr)
    return result.stdout


@dataclass(frozen=True)
class Tools:
    bin: Path
    versions: dict[str, str]


def _tools(pg_bin: Path | None, runner: Runner) -> Tools:
    for folder in (pg_bin,) if pg_bin else BIN_DIRS:
        versions = {}
        for tool in ("pg_dump", "pg_dumpall", "pg_restore"):
            try:
                version = _run(runner, [str(folder / tool), "--version"])
            except (OSError, Refusal):
                break
            match = re.search(rb"\(PostgreSQL\) (17\.(\d+))(?:\s|$)", version)
            if not match or int(match[2]) < 6:
                break
            versions[tool] = match[1].decode()
        else:
            return Tools(folder, versions)
    raise Refusal("Cần bộ công cụ PostgreSQL 17, từ 17.6 trở lên.")


def _space(folder: Path) -> None:
    if shutil.disk_usage(folder).free < 2 * 1024**3:
        raise Refusal("Cần ít nhất 2 GB trống trên ổ đĩa.")


def _destination(folder: Path) -> Path:
    folder = folder.expanduser().resolve()
    for parent in (folder, *folder.parents):
        if os.path.lexists(parent / ".git") or (
            (parent / "HEAD").is_file() and (parent / "objects").is_dir()
        ):
            raise Refusal("Hãy chọn thư mục ngoài kho Git.")
    base = next(p for p in (folder, *folder.parents) if p.exists())
    if not base.is_dir() or (folder.exists() and stat.S_IMODE(folder.stat().st_mode) != 0o700):
        raise Refusal("Hãy chọn thư mục mới hoặc thư mục riêng chỉ bạn truy cập được (700).")
    _space(base)
    return folder


def _create(image: Path, key: bytes, runner: Runner) -> None:
    args = [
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
        str(image),
    ]
    _run(runner, args, key)


@contextmanager
def _mounted(
    image: Path, key: bytes, runner: Runner, output: Output, *, readonly: bool
) -> Iterator[Path]:
    # The volume root can mask the mountpoint's permissions. Keep its parent private.
    private = Path(tempfile.mkdtemp(prefix="ucpe-", dir="/tmp"))
    mount = private / "volume"
    args = ["hdiutil", "attach", "-stdinpass", "-nobrowse", "-mountpoint", str(mount)]
    if readonly:
        args.append("-readonly")
    attached = False
    try:
        mount.mkdir(mode=0o700)
        _run(runner, [*args, str(image)], key)
        attached = True
        # Never write a dump or start a cluster on a bare temporary directory.
        if not mount.is_mount():
            raise Refusal("Chưa mở được ổ đĩa mã hóa.")
        yield mount
    finally:
        # Ctrl-C may arrive after the OS has mounted the volume but before attach returns.
        if attached or mount.is_mount():
            detach = ["hdiutil", "detach", str(mount)]
            try:
                for wait in DETACH_WAITS:
                    try:
                        _run(runner, detach)
                        break
                    except Refusal:
                        if not wait:
                            raise
                        time.sleep(wait)
            except (Exception, KeyboardInterrupt):
                output("Ổ đĩa có thể vẫn đang mở. Chạy lệnh sau trong Terminal:")
                output(shlex.join(detach))
                raise
        # hdiutil may already have removed the mountpoint. Never recurse into it.
        if mount.exists():
            mount.rmdir()
        private.rmdir()


def _digest(path: Path) -> str:
    if path.is_symlink() or not path.is_file():
        raise Refusal("Thiếu tệp trong bản sao lưu.")
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _digests(mount: Path) -> dict[str, str]:
    return {name: _digest(mount / name) for name in FILES}


def _verify(mount: Path) -> dict:
    manifest = json.loads((mount / "manifest.json").read_text(encoding="utf-8"))
    if manifest["schema"] != FORMAT or manifest["sha256"] != _digests(mount):
        raise Refusal("Bản sao lưu bị hỏng hoặc sai phiên bản. Mã kiểm tra không khớp.")
    seen = set()
    for table in manifest["tables"]:
        name = table["name"]
        if (
            name in seen
            or not name.startswith(("public.", "ucpe_lattice."))
            or not name.isprintable()
            or type(table["rows"]) is not int
            or table["rows"] < 0
            or not re.fullmatch("[0-9a-f]{16}", table["check"])
        ):
            raise Refusal("Danh sách bảng không hợp lệ.")
        seen.add(name)
    if MARKER not in seen:
        raise Refusal("Đây không phải bản sao lưu UCPE.")
    return manifest


def _tables(conn, *, exporting: bool) -> tuple[str | None, list[str], list[dict]]:
    for setting in SETTINGS:
        conn.execute(setting)
    schemas = ["public", LATTICE]
    if exporting:
        marker = conn.execute(
            "SELECT 1 FROM pg_class WHERE oid = to_regclass(%s) AND relkind = 'r'", (MARKER,)
        )
        if marker.fetchone() is None:
            raise Refusal("Không tìm thấy bảng của UCPE. Hãy kiểm tra lại dự án.")
        snapshot = conn.execute("SELECT pg_export_snapshot()").fetchone()[0]
        if not conn.execute(LATTICE_READABLE, (LATTICE,)).fetchone()[0]:
            schemas = ["public"]
    else:
        snapshot = None
    tables = []
    for schema, table in conn.execute(TABLES, (schemas,)).fetchall():
        name = f"{schema}.{table}"
        if not name.isprintable():
            raise Refusal("Tên bảng có ký tự không in được.")
        query = CHECKSUM.format(sql.Identifier(schema, table))
        count, first, second = conn.execute(query).fetchone()
        check = hashlib.sha256(f"{count}:{first}:{second}".encode()).hexdigest()[:16]
        tables.append({"name": name, "rows": count, "check": check})
    return snapshot, schemas, tables


def _export(mount: Path, connection: Mapping, tools: Tools, runner: Runner, connect) -> dict:
    env = {
        "PGHOST": connection["host"],
        "PGPORT": str(connection.get("port", 5432)),
        "PGUSER": connection["user"],
        "PGDATABASE": connection["dbname"],
        "PGPASSWORD": connection.get("password", ""),
        "PGSSLMODE": "require",
    }
    with connect(**{**connection, "sslmode": "require"}) as conn:
        snapshot, schemas, tables = _tables(conn, exporting=True)
        exists = conn.execute("SELECT to_regnamespace(%s)", (LATTICE,)).fetchone()[0] is not None
        _run(
            runner,
            [
                str(tools.bin / "pg_dump"),
                "--format=custom",
                f"--snapshot={snapshot}",
                *(f"--schema={schema}" for schema in schemas),
                f"--file={mount / 'ucpe.dump'}",
            ],
            **env,
        )
        _run(
            runner,
            [
                str(tools.bin / "pg_dumpall"),
                "--roles-only",
                "--no-role-passwords",
                f"--file={mount / 'roles.sql'}",
            ],
            **env,
        )
        server = conn.info.server_version
    manifest = {
        "schema": FORMAT,
        "created_utc": datetime.now(UTC).isoformat(),
        "tools": tools.versions,
        "server_version": server,
        "tables": tables,
        "left_out": [LATTICE] if exists and LATTICE not in schemas else [],
        "sha256": _digests(mount),
    }
    (mount / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def _line(table: dict) -> str:
    return f"{table['name']}  {table['rows']}  {table['check']}"


def _left_out(manifest: dict, output: Output) -> None:
    for schema in manifest["left_out"]:
        output(f"KHÔNG có trong bản sao: {schema} (không có quyền đọc, hoặc đang trống).")


def make_backup(
    directory: Path,
    connection: Mapping[str, str],
    image_password: str,
    pg_bin: Path | Tools | None = None,
    *,
    runner: Runner = subprocess.run,
    output: Output = print,
    connect=psycopg.connect,
) -> int:
    """The CLI validates the pooler. Scratch callers can pass a socket in host."""
    try:
        check_key(image_password, image_password)
        key = image_password.encode("ascii")
        tools = pg_bin if isinstance(pg_bin, Tools) else _tools(pg_bin, runner)
        directory = _destination(directory)
        image = directory / f"UCPE-sao-luu-{datetime.now().date()}.sparseimage"
        with ExitStack() as resources, ExitStack() as rollback, scratch.clean_pg_environment():
            for folder in (*reversed(directory.parents), directory):
                if not folder.exists():
                    folder.mkdir(mode=0o700)
                    rollback.callback(folder.rmdir)
            # Two concurrent runs must not both claim the same image for rollback.
            fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
            resources.callback(os.close, fd)
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            if os.path.lexists(image):
                raise Refusal("Tệp hôm nay đã có. Không ghi đè.")
            rollback.callback(image.unlink, missing_ok=True)
            _create(image, key, runner)
            with _mounted(image, key, runner, output, readonly=False) as mount:
                manifest = _export(mount, connection, tools, runner, connect)
            with _mounted(image, key, runner, output, readonly=True) as mount:
                if _verify(mount) != manifest:
                    raise Refusal("Thông tin bản sao lưu đã thay đổi.")
                _run(runner, [str(tools.bin / "pg_restore"), "--list", str(mount / "ucpe.dump")])
            digest = _digest(image)
            for table in manifest["tables"]:
                output(_line(table))
            _left_out(manifest, output)
            output(f"Tệp: {image}")
            output(f"Dung lượng: {image.stat().st_size} byte")
            output(f"SHA256: {digest}")
            output("Hãy sao chép tệp này lên Google Drive.")
            rollback.pop_all()
        return 0
    except (Exception, KeyboardInterrupt) as exc:
        if isinstance(exc, Refusal):
            output(str(exc))
        output(FAILED)
        return 1


def _restore(
    source: Path,
    work: Path,
    tools: Tools,
    runner: Runner,
    connect,
    clusters,
    connection: Mapping[str, str],
) -> list[dict]:
    # libpq also accepts a connection string as -d. Only allow a plain database name.
    database = connection.get("dbname", "ucpe_restore")
    if set(connection) - {"dbname", "user"} or not re.fullmatch("[a-z_][a-z0-9_]{0,62}", database):
        raise Refusal("Chỉ được phục hồi thử vào cơ sở dữ liệu tạm trên máy.")
    cluster = clusters.start(tools.bin, work, "scratch")
    try:
        user = connection.get("user", cluster.superuser)
        # Row policies name roles. The backup's own list is enough: no repository is needed.
        roles = [
            line
            for line in (source / "roles.sql").read_text(encoding="utf-8").splitlines()
            if (match := CREATE_ROLE.fullmatch(line)) and match[1].strip('"') != cluster.superuser
        ]
        cluster.psql(command="\n".join(roles))
        cluster.psql(command=f'CREATE DATABASE "{database}"')
        # pg_dump --schema=public writes CREATE SCHEMA public; a new database already has one.
        cluster.psql(database=database, command="DROP SCHEMA public")
        _run(
            runner,
            [
                str(tools.bin / "pg_restore"),
                "--exit-on-error",
                "--no-owner",
                "--no-privileges",
                "-h",
                str(cluster.socket),
                "-U",
                user,
                "-d",
                database,
                str(source / "ucpe.dump"),
            ],
        )
        with connect(
            host=str(cluster.socket),
            user=user,
            dbname=database,
            sslmode="require",
        ) as conn:
            return _tables(conn, exporting=False)[2]
    finally:
        clusters.stop(cluster)


def _compare(expected: list[dict], restored: list[dict], output: Output) -> bool:
    before = {item["name"]: item for item in expected}
    after = {item["name"]: item for item in restored}
    for name in sorted(before.keys() | after.keys()):
        match = before.get(name) == after.get(name)
        table = after.get(name) or before[name]
        output(f"{_line(table)}  {'khớp' if match else 'KHÔNG KHỚP'}")
    return before == after


def rehearse_backup(
    image: Path,
    image_password: str,
    pg_bin: Path | Tools | None = None,
    *,
    runner: Runner = subprocess.run,
    output: Output = print,
    connect=psycopg.connect,
    clusters=scratch,
    connection: Mapping[str, str] | None = None,
) -> int:
    """Accept a scratch dbname and user. The new cluster always supplies the private socket."""
    passed = False
    try:
        image = image.expanduser().resolve(strict=True)
        if not image.is_file() or image.suffix != ".sparseimage":
            raise Refusal("Hãy chọn tệp sao lưu có đuôi .sparseimage.")
        tools = pg_bin if isinstance(pg_bin, Tools) else _tools(pg_bin, runner)
        key = image_password.encode("ascii")
        with (
            clusters.clean_pg_environment(),
            _mounted(image, key, runner, output, readonly=True) as source,
        ):
            manifest = _verify(source)
            temporary = secrets.token_hex(32).encode("ascii")
            with tempfile.TemporaryDirectory(prefix="ucpe-", dir="/tmp") as tmp:
                folder = Path(tmp)
                _space(folder)
                target = folder / "scratch.sparseimage"
                _create(target, temporary, runner)
                with _mounted(target, temporary, runner, output, readonly=False) as work:
                    restored = _restore(
                        source, work, tools, runner, connect, clusters, connection or {}
                    )
        passed = _compare(manifest["tables"], restored, output)
        _left_out(manifest, output)
    except (Exception, KeyboardInterrupt) as exc:
        if isinstance(exc, Refusal):
            output(str(exc))
        else:
            output("Không thể hoàn tất phục hồi thử. Hãy nhờ Claude kiểm tra.")
    output(VERDICT + ("ĐẠT" if passed else "KHÔNG ĐẠT"))
    return 0 if passed else 1


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        raise Refusal("Lệnh chưa đúng. Hãy dùng lệnh trong hướng dẫn sao lưu.")


def main(argv: list[str] | None = None, *, runner: Runner = subprocess.run, output=print) -> int:
    rehearsal = False
    try:
        parser = _Parser(add_help=False, allow_abbrev=False)
        commands = parser.add_subparsers(dest="command", required=True)
        make = commands.add_parser("make", add_help=False, allow_abbrev=False)
        make.add_argument("--dir", type=Path, default=Path("~/UCPE-sao-luu"))
        rehearse = commands.add_parser("rehearse", add_help=False, allow_abbrev=False)
        rehearse.add_argument("image", type=Path)
        for command in (make, rehearse):
            command.add_argument("--pg-bin", type=Path)
        args = parser.parse_args(argv)
        rehearsal = args.command == "rehearse"
        if sys.platform != "darwin" or not sys.stdin.isatty() or not sys.stdout.isatty():
            raise Refusal("Hãy chạy lệnh trong Terminal trên máy Mac.")
        tools = _tools(args.pg_bin, runner)
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            if rehearsal:
                key = getpass.getpass("Mật khẩu sao lưu: ")
                return rehearse_backup(args.image, key, tools, runner=runner, output=output)
            folder = _destination(args.dir)
            uri = getpass.getpass("Dán đường dẫn Session pooler không có mật khẩu: ")
            connection = parse_uri(uri)
            connection["password"] = getpass.getpass("Mật khẩu cơ sở dữ liệu: ")
            if not connection["password"]:
                raise Refusal("Cần nhập mật khẩu cơ sở dữ liệu.")
            output("Hãy lưu mật khẩu sao lưu trong trình quản lý mật khẩu.")
            output("Nếu mất mật khẩu này, không ai có thể mở tệp.")
            key = getpass.getpass("Mật khẩu sao lưu (ít nhất 12 ký tự ASCII in được): ")
            check_key(key, getpass.getpass("Nhập lại mật khẩu sao lưu: "))
        return make_backup(folder, connection, key, tools, runner=runner, output=output)
    except (Exception, KeyboardInterrupt) as exc:
        if isinstance(exc, Refusal):
            output(str(exc))
        output(VERDICT + "KHÔNG ĐẠT" if rehearsal else FAILED)
        return 1


def _close_like_interrupt() -> None:
    """A closed Terminal or a kill detaches and deletes exactly as Ctrl-C does."""
    for number in (signal.SIGHUP, signal.SIGTERM):
        signal.signal(number, signal.default_int_handler)


if __name__ == "__main__":
    _close_like_interrupt()
    raise SystemExit(main())
