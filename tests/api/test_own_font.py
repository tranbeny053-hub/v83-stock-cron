"""The page's own letters: /assets/ucpe-arcade.woff (OV-LOOK-1, 2026-12-29).

The font is drawn by scripts/make_font.py and kept as text, because Hugging Face refuses a push that
holds a binary file. It is read here as a browser reads it, with the standard library only.
"""

from __future__ import annotations

import base64
import importlib.util
import re
import struct
import unicodedata
import zlib
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from crypto_probability_engine.api.app import create_app
from crypto_probability_engine.api.request_guard import CONTENT_SECURITY_POLICY
from crypto_probability_engine.config.settings import Settings

ROOT = Path(__file__).resolve().parents[2]
KEPT = ROOT / "frontend" / "assets" / "ucpe-arcade.woff.b64"
ROUTE = "/assets/ucpe-arcade.woff"
CONSONANTS = "BCDĐGHKLMNPQRSTVX" + "FJWZ"  # the last four stand in the names of coins
VOWELS = "AĂÂEÊIOÔƠUƯY"
TONES = ("", "\u0301", "\u0300", "\u0309", "\u0303", "\u0323")
LETTERS = [
    *CONSONANTS, *(unicodedata.normalize("NFC", vowel + tone) for vowel in VOWELS for tone in TONES)
]
SIGNS = "0123456789%,()_·"
# The twelve pictures of our own: lamps, tabs and buttons.
DRAWN_SIGNS = range(0xE001, 0xE00D)
# Unicode's own blocks for the letters -> the bit that a font sets to say that it covers the block.
LETTER_BLOCKS = {
    (0x0020, 0x007E): 0, (0x00A0, 0x00FF): 1, (0x0100, 0x017F): 2, (0x0180, 0x024F): 3,
    (0x1E00, 0x1EFF): 29,
}


def tables_of(woff: bytes) -> dict[str, bytes]:
    """The tables of a WOFF 1.0 file, unpacked, each as long as the file says it is."""

    signature, _flavor, length, count = struct.unpack(">4sLLH", woff[:14])
    assert signature == b"wOFF" and length == len(woff)
    tables = {}
    for at in range(44, 44 + 20 * count, 20):
        tag, offset, packed, size, _sum = struct.unpack(">4sLLLL", woff[at : at + 20])
        data = woff[offset : offset + packed]
        tables[tag.decode()] = zlib.decompress(data) if packed < size else data
        assert len(tables[tag.decode()]) == size
    return tables


def glyph_numbers(cmap: bytes) -> dict[int, int]:
    """Character code -> glyph number, from the format 4 table that browsers use."""

    (at,) = struct.unpack(">L", cmap[8:12])
    kind, _length, _language, doubled = struct.unpack(">HHHH", cmap[at : at + 8])
    assert kind == 4
    count = doubled // 2
    columns = [
        struct.unpack(f">{count}H", cmap[start : start + doubled])
        for start in (at + 14, at + 16 + doubled, at + 16 + 2 * doubled, at + 16 + 3 * doubled)
    ]
    found = {}
    for end, start, delta, offset in zip(*columns, strict=True):
        assert offset == 0
        found.update({code: (code + delta) & 0xFFFF for code in range(start, end + 1)})
    del found[0xFFFF]
    return found


@pytest.fixture(scope="module")
def drawings() -> dict[int, bytes]:
    """Character code -> its outline."""

    tables = tables_of(base64.b64decode(KEPT.read_text("ascii")))
    ends = struct.unpack(f">{len(tables['loca']) // 4}L", tables["loca"])
    assert ends[-1] == len(tables["glyf"])
    return {
        code: tables["glyf"][ends[number] : ends[number + 1]]
        for code, number in glyph_numbers(tables["cmap"]).items()
    }


# ---------------------------------------------------------------------------- the route


@pytest.mark.parametrize("encoding", ["gzip, deflate, br", "identity"])
@pytest.mark.parametrize("query", ["", "?v=a-later-font"])
def test_the_font_is_served_as_a_font_and_never_compressed_again(encoding, query) -> None:
    client = TestClient(create_app(Settings(data_mode="fixture")))
    served = client.get(ROUTE + query, headers={"Accept-Encoding": encoding})
    assert served.status_code == 200
    assert served.content[:4] == b"wOFF"
    assert served.content == base64.b64decode(KEPT.read_text("ascii"))
    assert served.headers["content-type"] == "font/woff"
    assert served.headers["content-length"] == str(len(served.content))
    # WOFF is compressed inside: the bytes do not depend on what a browser unpacks. The only Vary
    # allowed is the one CORS adds by itself (Starlette 1.7, the locked one, on every answer).
    assert "content-encoding" not in served.headers
    assert served.headers.get_list("vary") in ([], ["Origin"])
    icon = client.get("/assets/icon-180.png")
    assert icon.content[:4] == b"\x89PNG" and icon.headers["content-type"] == "image/png"
    assert served.headers["cache-control"] == icon.headers["cache-control"] == (
        "public, max-age=86400"
    )


def test_the_policy_lets_the_page_load_it_from_here_only() -> None:
    client = TestClient(create_app(Settings(data_mode="fixture")))
    assert "font-src 'self';" in CONTENT_SECURITY_POLICY
    assert client.get(ROUTE).headers["content-security-policy"] == CONTENT_SECURITY_POLICY


# ---------------------------------------------------------------------------- the letters


@pytest.mark.parametrize("wanted", ["letters", "signs", "drawn"])
def test_the_font_draws_every_letter_and_sign_that_the_page_needs(drawings, wanted: str) -> None:
    codes = {
        "letters": [ord(letter) for letter in LETTERS],
        "signs": [ord(sign) for sign in SIGNS],
        "drawn": list(DRAWN_SIGNS),
    }[wanted]
    assert [chr(code) for code in codes if not drawings.get(code)] == []


def test_every_mark_changes_its_letter_and_small_letters_look_like_capitals(drawings) -> None:
    """A mark left out would show another word: 93 letters, 93 different drawings."""

    assert len(LETTERS) == len(set(LETTERS)) == 21 + 12 * 6
    assert len({drawings[ord(letter)] for letter in LETTERS}) == len(LETTERS)
    for letter in LETTERS:
        assert drawings[ord(letter.lower())] == drawings[ord(letter)], letter


def test_the_font_says_for_which_letters_it_is() -> None:
    """The OS/2 table's four numbers of range bits: exactly the blocks that the letters are in."""

    os2 = tables_of(base64.b64decode(KEPT.read_text("ascii")))["OS/2"]
    ranges = struct.unpack(">4L", os2[42:58])
    said = {32 * number + bit for number in range(4) for bit in range(32)
            if ranges[number] >> bit & 1}
    letters = {ord(char) for letter in LETTERS for char in letter + letter.lower()}
    blocks = {bit for (first, last), bit in LETTER_BLOCKS.items()
              if any(first <= code <= last for code in letters)}
    assert all(any(first <= code <= last for first, last in LETTER_BLOCKS) for code in letters)
    assert said == blocks == {0, 1, 2, 3, 29}


def private_signs(text: str) -> set[int]:
    """Private-use signs of a page's text: as they are, or written as HTML, CSS or script."""

    written = re.findall(r"(?:&#[xX]|\\u\{?|\\)([eEfF][0-9a-fA-F]{3})\b", text)
    codes = {ord(char) for char in text} | {int(code, 16) for code in written}
    return {code for code in codes if 0xE000 <= code <= 0xF8FF}


def test_every_private_sign_the_page_uses_is_in_the_font(drawings) -> None:
    """No other font has these signs: one that is missing shows as an empty box."""

    sample = "\ue001 <i>&#xE002;</i> content: \"\\E003\"; '\\ue005' '\\u{E006}' &#x2715; \\e123"
    assert private_signs(sample) == {0xE001, 0xE002, 0xE003, 0xE005, 0xE006, 0xE123}
    page = [(ROOT / "frontend" / name).read_text("utf-8")
            for name in ("index.html", "app.js", "styles.css")]
    used = set().union(*map(private_signs, page))
    assert {hex(code) for code in used if not drawings.get(code)} == set()


# ---------------------------------------------------------------------------- the generator


def test_the_generator_makes_the_kept_font(tmp_path: Path) -> None:
    """Compared unpacked: the drawing is the same everywhere, but another build of zlib may pack it
    into other bytes. Change the font in scripts/make_font.py and run it, never the text file."""

    spec = importlib.util.spec_from_file_location("make_font", ROOT / "scripts" / "make_font.py")
    make_font = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(make_font)
    assert make_font.ASSET == KEPT
    made = tmp_path / "made.b64"
    make_font.main([str(made)])
    assert tables_of(base64.b64decode(made.read_text("ascii"))) == tables_of(
        base64.b64decode(KEPT.read_text("ascii"))
    )
