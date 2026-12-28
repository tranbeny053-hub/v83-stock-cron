"""Hugging Face refuses a push that holds a binary file. This reads the tree of one commit; a file
added and removed within one push has to be looked for in its commits."""

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_no_tracked_file_is_binary() -> None:
    listed = subprocess.run(
        ["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True
    ).stdout
    names = [name for name in listed.decode().split("\0") if name]
    assert len(names) > 500
    # Git's own rule for "binary": a zero byte near the start.
    binary = [
        name
        for name in names
        if (path := ROOT / name).is_file() and b"\0" in path.read_bytes()[:8000]
    ]
    assert binary == [], "keep a picture as SVG, or as base64 text (see /assets/icon-180.png)"
