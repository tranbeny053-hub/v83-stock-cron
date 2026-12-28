"""Run the alarm workflow shells with stub commands, including the cleared environment."""

import json
import re
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

from tests.workflows._workflow_steps import install_stub, read_jobs, run_step, stub_calls

WORKFLOWS = Path(__file__).resolve().parents[2] / ".github/workflows"
SOURCE = (WORKFLOWS / "daily-check.yml").read_text()
RESOLVER = (WORKFLOWS / "resolve-outcomes.yml").read_text()
JOB = read_jobs(SOURCE)["check"]
CHECK, REPORT = JOB.steps[-2:]
EXPIRY = "UCPE_WRITER_TOKEN_EXPIRES_UTC"
PING = "${{ secrets.HC_PING_KEY }}"


def test_schedule_and_permissions():
    assert SOURCE.startswith("name: Daily App Check\n")
    assert re.findall(r"^\s*- cron: (.+)$", SOURCE, re.M) == ['"23 1,7,13,19 * * *"']
    assert re.findall(r"^permissions:\n((?: +.+\n)+)", SOURCE, re.M) == ["  contents: read\n"]
    assert "concurrency:\n  group: daily-check\n  cancel-in-progress: false" in SOURCE
    assert JOB.fields["timeout-minutes"] == "15"
    assert "type: choice\n        default: none" in SOURCE
    assert re.findall(r"^          - (\w+)$", SOURCE, re.M) == [
        "none",
        "provider",
        "token",
        "scoring",
    ]
    assert "silence" not in SOURCE and "ucpe-dien-tap" not in SOURCE
    assert "SUPABASE" not in SOURCE.upper()
    assert SOURCE.count("secrets.") == 1
    assert SOURCE.count("HC_PING_KEY") == 2
    assert REPORT.env == {"HC_PING_KEY": PING}
    assert CHECK.env == {EXPIRY: "${{ vars.UCPE_WRITER_TOKEN_EXPIRES_UTC }}"}
    assert JOB.env == {"DRILL": "${{ inputs.drill || 'none' }}"}
    assert all("${{" not in (step.run or "") for step in JOB.steps)


def test_release_checkout_and_action_pins():
    main, python, release, checkout, install = JOB.steps[:-2]
    assert main.uses == checkout.uses
    assert main.with_ == {"ref": "main", "persist-credentials": "false"}
    assert checkout.with_ == {
        "ref": "${{ steps.release.outputs.sha }}",
        "path": "released",
        "persist-credentials": "false",
    }
    assert python.with_["python-version"] == "3.11"
    assert release.fields["id"] == "release"
    for step in (main, python):
        assert re.fullmatch(r"actions/(?:checkout|setup-python)@[0-9a-f]{40}", step.uses)
        assert f"uses: {step.uses}" in RESOLVER
    assert install.run == "python -m pip install -r released/requirements.txt"


@pytest.mark.parametrize("sha", ["a" * 40, "x" * 40, "1" * 39, "a" * 40 + "\nother=bad"])
def test_release_sha_is_validated_before_output(tmp_path, sha):
    baseline = tmp_path / "ops" / "hf_runtime_baseline.json"
    baseline.parent.mkdir()
    baseline.write_text(json.dumps({"hf_main_sha": sha}))
    output = tmp_path / "output"
    (tmp_path / "python").symlink_to(sys.executable)
    result = run_step(
        JOB.steps[2], env={"GITHUB_OUTPUT": str(output)}, workdir=tmp_path, bin_dir=tmp_path
    )
    assert (result.returncode == 0) == (sha == "a" * 40)
    assert output.read_text() == (f"sha={sha}\n" if not result.returncode else "")


@pytest.mark.parametrize("library", [None, "/test path/lib:/other"])
@pytest.mark.parametrize("mode", ["none", "provider", "token", "scoring", "$(exit 1)"])
def test_dispatch_and_isolated_check(tmp_path, library, mode):
    stub = tmp_path / "python"
    stub.write_text(
        "#!/bin/bash\n"
        'printf "%s\\n" "$@"\n'
        'if [[ "$1" = scripts/app_check.py ]]; then\n'
        '  [[ -z "${GITHUB_TOKEN+x}${DRILL+x}${RUNNER_TEMP+x}" ]] || exit 5\n'
        '  echo "${LD_LIBRARY_PATH-unset}"\n'
        '  echo "$UCPE_WRITER_TOKEN_EXPIRES_UTC"\n'
        "fi\n"
    )
    stub.chmod(0o700)
    env = {
        "DRILL": mode,
        "RUNNER_TEMP": str(tmp_path),
        "GITHUB_TOKEN": "dummy",
        EXPIRY: "2026-01-01T00:00Z",
    }
    if library:
        env["LD_LIBRARY_PATH"] = library
    check, report = [
        run_step(step, env=env, workdir=tmp_path, bin_dir=tmp_path) for step in (CHECK, REPORT)
    ]
    if mode.startswith("$"):
        assert check.returncode == report.returncode == 2
        assert not check.stdout and not report.stdout
        return
    assert check.returncode == report.returncode == 0, check.stderr + report.stderr
    path = str(tmp_path / "app-check.json")
    if mode in ("token", "scoring"):
        assert not check.stdout
        slug = "ucpe-khoa-ghi" if mode == "token" else "ucpe-cham-diem"
        args = ["--slug", slug, "--state", "fail", "--note", "DRILL"]
    else:
        assert check.stdout.splitlines() == [
            "scripts/app_check.py",
            "--baseline",
            "ops/hf_runtime_baseline.json",
            "--released-tree",
            "released",
            "--known",
            "ops/known_listing_digests.json",
            "--out",
            path,
            *(["--drill", "provider"] if mode == "provider" else []),
            library or "unset",
            env[EXPIRY],
        ]
        args = ["--from", path]
    assert report.stdout.splitlines() == ["scripts/report_alarm.py", *args]


@pytest.mark.parametrize("delivered", [True, False])
@pytest.mark.parametrize(
    ("status", "state"), [("success", "ok"), ("failure", "fail"), ("cancelled", "fail")]
)
def test_resolver_only_appends_one_best_effort_step(tmp_path, status, state, delivered):
    original, marker, addition = RESOLVER.partition("\n      - name: Report scoring alarm\n")
    # The last step, and the only one that sees the key.
    assert marker and "\n      - " not in addition
    assert "HC_PING_KEY" not in original and RESOLVER.count("HC_PING_KEY") == 2
    header, shell = addition.split("        run: |\n")
    assert textwrap.dedent(header) == (
        f"if: always()\nenv:\n  HC_PING_KEY: {PING}\n  JOB_STATUS: ${{{{ job.status }}}}\n"
    )
    assert all(line.startswith("          ") for line in shell.splitlines())
    log = tmp_path / "log"
    install_stub(tmp_path, "python", log)
    result = subprocess.run(
        ["/bin/bash", "-e", "-c", textwrap.dedent(shell)],
        cwd=tmp_path,
        env={
            "PATH": str(tmp_path),
            "JOB_STATUS": status,
            "STUB_EXIT": "0" if delivered else "1",
        },
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0
    assert ("ALARM=NOT_DELIVERED" in result.stdout) is not delivered
    assert [call["argv"] for call in stub_calls(log)] == [
        ["scripts/report_alarm.py", "--slug", "ucpe-cham-diem", "--state", state]
    ]
