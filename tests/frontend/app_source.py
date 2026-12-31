"""frontend/app.js as text, with and without its Vietnamese text table.

The table (VI-TABLE-BEGIN to VI-TABLE-END) holds every English sentence of the page and of the
backend as a key. So a test that asks whether the code words a sentence, or how many times, reads
the code without the table: with it, "not in app.js" would refuse a translation, and "in app.js"
would be true of a sentence the code has lost. A test that looks for something nobody may write
anywhere (a secret, an unsafe promise) reads the whole file.
"""

from __future__ import annotations

from pathlib import Path

APP_JS = Path(__file__).resolve().parents[2] / "frontend" / "app.js"
TABLE_BEGIN = "// VI-TABLE-BEGIN\n"
TABLE_END = "// VI-TABLE-END\n"


def whole_app() -> str:
    return APP_JS.read_text(encoding="utf-8")


def text_table() -> str:
    """The table alone, without its two marks."""

    source = whole_app()
    assert source.count(TABLE_BEGIN) == source.count(TABLE_END) == 1
    return source.split(TABLE_BEGIN)[1].split(TABLE_END)[0]


def app_code() -> str:
    """app.js without the table: the code and the sentences it words itself."""

    return whole_app().replace(TABLE_BEGIN + text_table() + TABLE_END, "")
