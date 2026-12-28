"""The Vietnamese text table of the page (frontend/app.js, VI-TABLE-BEGIN to VI-TABLE-END).

app.js and the backend word every sentence in English, and the other tests pin those. The page
shows each one through this table. These tests read the table on every screen the goldens pin and on
every message the API can answer with (test_vietnamese_texts.py has how a text is looked up and
where on the page):
- it is one block of constants that can be swapped whole;
- a sentence a person can meet has a Vietnamese text;
- it carries the same figures as the English one;
- it never sounds safer, surer or more like advice than the English one, and it speaks of risk only
  where the English does;
- an entry whose English text no longer exists is refused, so the table cannot rot.
"""

from __future__ import annotations

import ast
import json
import re
import subprocess
from pathlib import Path

import pytest
from app_source import app_code, text_table, whole_app

ROOT = Path(__file__).resolve().parents[2]
APP = whole_app()
TABLE = text_table()
GOLDENS = sorted((ROOT / "tests/frontend/goldens/fullscreen").glob("*.txt"))
CONTINUATION = "  | "
VIETNAMESE = re.compile(r"[à-ỹđĂăƠơƯưĐÀ-Ỹ]")
# A field name or a code: raw data, shown only in the technical part.
RAW = re.compile(r"[a-z0-9_ ]+|[A-Z0-9_]+(?:, [A-Z0-9_]+)*|run_<RUN_ID>|[A-Z0-9]+/USDT(?: · \w+)?")
# Texts of a test's own scenario, not of the app.
SYNTHETIC = {"A sentence of the first check."}


def _function(name: str) -> str:
    start = APP.index(f"function {name}(")
    depth = 0
    for index in range(APP.index("{", start), len(APP)):
        depth += {"{": 1, "}": -1}.get(APP[index], 0)
        if depth == 0:
            return APP[start : index + 1]
    raise AssertionError(name)


def _node(body: str, data: object) -> object:
    # On stdin: Linux refuses an argument of 128 KiB (conftest.py).
    script = f"{TABLE}\n{_function('vietnameseText')}\nconst DATA = {json.dumps(data)};\n{body}"
    done = subprocess.run(["node", "-"], input=script, capture_output=True, text=True, check=True)
    return json.loads(done.stdout)


def _translate(texts: list[str]) -> list[str | None]:
    return _node("console.log(JSON.stringify(DATA.map(vietnameseText)));", texts)


def _golden_lines() -> list[str]:
    lines: dict[str, None] = {}
    for path in GOLDENS:
        for line in path.read_text(encoding="utf-8").split("\n"):
            if line.strip() and not line.startswith(CONTINUATION) and line[0] not in "{}[]":
                lines[line] = None
    return list(lines)


def _is_english(line: str) -> bool:
    if VIETNAMESE.search(line) or RAW.fullmatch(line) or line in SYNTHETIC:
        return False
    return re.search(r"[A-Za-z]{2}", line.replace("UTC", "")) is not None


def test_the_table_is_one_block_of_constants() -> None:
    """Swapping the block swaps the words and nothing else: no statement but its constants, and
    nothing in it reaches the page, the network or the browser."""

    code = re.sub(r"^\s*//.*$", "", TABLE, flags=re.MULTILINE)
    starts = [line for line in code.split("\n") if re.match(r"[^\s})\]]", line)]
    names = [re.match(r"const (\w+) =(?: |$)", line) for line in starts]
    assert all(names), starts
    assert {"VI_TEXTS", "VI_PATTERNS"} <= {name.group(1) for name in names}
    unquoted = re.sub(r'"(?:[^"\\]|\\.)*"', '""', code)
    reach = r"\b(function|fetch|document|window|globalThis|localStorage|innerHTML|eval|import)\b"
    assert not re.search(reach, unquoted)
    for name in ("VI_TEXTS", "VI_PATTERNS"):
        assert APP.count(f"const {name} = ") == 1 and f"const {name} = " not in app_code()


def test_every_entry_and_every_pattern_is_well_formed() -> None:
    """A pattern matches a whole text and keeps no state between two texts; an entry has words."""

    found = _node(
        """
console.log(JSON.stringify({
  unanchored: VI_PATTERNS.filter(([one]) =>
    !one.source.startsWith("^") || !one.source.endsWith("$") || /[gy]/.test(one.flags),
  ).map(([one]) => String(one)),
  blank: Object.entries(VI_TEXTS).filter(([key, words]) =>
    typeof words !== "string" || words !== words.trim() || !words || key !== key.trim() || !key),
}));
""",
        None,
    )
    assert found == {"unanchored": [], "blank": []}


@pytest.fixture(scope="module")
def pairs() -> dict[str, str | None]:
    lines = [line for line in _golden_lines() if _is_english(line)]
    assert len(lines) > 150
    return dict(zip(lines, _translate(lines), strict=True))


def test_every_english_text_of_every_golden_screen_is_shown_in_vietnamese(pairs) -> None:
    # A date and time of the UTC rows is no sentence.
    missing = [
        line for line, shown in pairs.items()
        if shown is None and not re.fullmatch(r"\d{4}-\d{2}-\d{2}T[\d:]+Z|\d+[mHDWM]", line)
    ]
    assert missing == []


def _digits(text: str) -> list[str]:
    """The figures of a text. A percentage's decimal point is a comma in Vietnamese: the same
    figure, and any other change of a digit is not."""

    shown = re.sub(r"(\d),(\d+%)", r"\1.\2", text)
    return sorted(re.findall(r"\d+(?:\.\d+)?", shown))


def test_a_translated_text_carries_the_same_figures(pairs) -> None:
    allowed = {
        # "UI-D1.1" and "v2" are names, and "2 x taker fee" keeps its 2.
        "Numeric entry quality is disabled in UI-D1.1.": [],
        "Market Data v2 / Provider Observability": [],
    }
    for english, shown in pairs.items():
        if shown is None:
            continue
        expected = allowed.get(english, _digits(english.replace("(UTC+07)", "")))
        # The frame is written twice, as its code and in words: "khung 4H (4 giờ)".
        if re.fullmatch(r"\d+[mHDWM] setup", english):
            expected = sorted(expected * 2)
        assert _digits(shown) == expected, (english, shown)


SAMPLES = [
    "BTC/USDT · 15m setup / ~90m horizon",
    "In band: 61 of 163 matured six-bar outcomes over the last 28 days ended inside today's "
    "decision band.",
    "On 240 resolved outcomes, the observed directional accuracy did not clear the required "
    "evidence threshold — it was not strong enough to rule out chance. The accuracy observed on "
    "these outcomes was 48.3%. The true directional accuracy is unknown: this is not a finding "
    "that it is at or below 50%.",
    "Item 2 ($NOPE): Invalid or unsupported symbol. (Code: INVALID_SYMBOL)",
    "Too many attempts. Try again in 60 seconds.",
    "Refresh status (12s)",
    "1 recent analysis. History is not durable right now.",
    "UP 3 / DOWN 4 / IN BAND 5",
    "17.41% (band ±0.20%)",
    "CROSS_PROVIDER · Live data",
]


def test_texts_with_a_value_keep_it() -> None:
    for english, shown in zip(SAMPLES, _translate(SAMPLES), strict=True):
        assert shown is not None, english
        assert _digits(shown) == _digits(english.replace("$NOPE", "")), (english, shown)


def _strings(tree: ast.AST) -> list[str]:
    """Every string of a module but its docstrings, which nobody is shown."""

    nodes = list(ast.walk(tree))
    notes = {id(node.value) for node in nodes if isinstance(node, ast.Expr)}
    return [
        node.value
        for node in nodes
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in notes
    ]


def _api_messages() -> list[str]:
    messages: set[str] = set()
    for name in ("app", "auth", "analysis_service", "request_guard"):
        path = ROOT / f"src/crypto_probability_engine/api/{name}.py"
        for call in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not isinstance(call, ast.Call):
                continue
            if getattr(call.func, "id", getattr(call.func, "attr", "")) in {
                "api_error", "error_payload", "_refuse",
            }:
                messages.update(
                    a.value for a in call.args
                    if isinstance(a, ast.Constant) and isinstance(a.value, str) and " " in a.value
                )
    selection = ROOT / "src/crypto_probability_engine/adapters/provider_selection.py"
    messages.update({
        text for text in _strings(ast.parse(selection.read_text(encoding="utf-8")))
        if re.fullmatch(r"[A-Z][\w-]+ .+\.", text) and "\n" not in text
        and "provider" in text and "live providers." not in text
    })
    return sorted(messages)


def test_every_message_the_api_answers_with_has_a_vietnamese_text() -> None:
    messages = _api_messages()
    assert len(messages) > 25
    shown = dict(zip(messages, _translate(messages), strict=True))
    assert [text for text, value in shown.items() if value is None] == []


# What a Vietnamese text may never say. The English never says it either.
FORBIDDEN = re.compile(
    r"nên (?:mua|bán|vào|chờ|đợi|tránh)|hãy (?:mua|bán|vào lệnh|chờ giá|tránh)|cơ hội|chắc chắn"
    r"|khuyên bạn|có lãi cao|sẽ (?:tăng|giảm|lên|xuống)",
    re.IGNORECASE,
)


def test_no_vietnamese_text_advises_promises_or_reassures() -> None:
    values = _node("console.log(JSON.stringify(Object.values(VI_TEXTS)));", None)
    assert len(values) > 300
    for text in [*values, *(v for v in _translate(SAMPLES) if v)]:
        assert not FORBIDDEN.search(text), text
        if "an toàn" in text:
            assert "không có nghĩa là an toàn" in text, text
        if "bảo đảm" in text:
            assert "không phải bảo đảm" in text, text
        if "có lãi" in text or "mức lời" in text:
            denied = re.search(r"không (?:phải|khẳng định|chứng minh)", text, re.IGNORECASE)
            assert denied, text


def test_risk_is_named_only_where_the_english_names_it(pairs) -> None:
    risk = re.compile(r"rủi ro|nguy cơ", re.IGNORECASE)
    for english, shown in pairs.items():
        if shown and risk.search(shown):
            assert re.search(r"risk", english, re.IGNORECASE), (english, shown)


def test_a_shown_text_is_never_translated_again(pairs) -> None:
    """The page settles in one step: no Vietnamese text is an English one of the table."""

    entries = _node("console.log(JSON.stringify(Object.values(VI_TEXTS)));", None)
    others = _translate([*SAMPLES, *_api_messages()])
    shown = [text for text in [*pairs.values(), *others, *entries] if text]
    again = _translate(shown)
    assert [(a, b) for a, b in zip(shown, again, strict=True) if b is not None and a != b] == []


def test_every_entry_belongs_to_a_text_that_still_exists() -> None:
    keys = _node("console.log(JSON.stringify(Object.keys(VI_TEXTS)));", None)
    # A sentence the code writes over two lines, and one put together from parts, as the goldens
    # show it ("Gate action (internal gate token, not a market call)").
    code = re.sub(r'"\s*\+\s*"', "", app_code())
    screens = "\n".join(_golden_lines())
    backend: set[str] = set()
    for path in (ROOT / "src/crypto_probability_engine").rglob("*.py"):
        if re.search(r"/(detail|api|adapters|validation)/", path.as_posix()):
            backend.update(_strings(ast.parse(path.read_text(encoding="utf-8"))))
    # Words the backend or the page builds from a code or another word.
    built = {
        "tactical timing", "tactical swing bridge", "setup quality", "swing context",
        "macro backdrop", "unspecified context", "BALANCED",
    }
    dead = [
        key for key in keys
        if key not in built
        and key not in code
        and key not in screens
        and not any(key in text for text in backend)
    ]
    assert dead == []
