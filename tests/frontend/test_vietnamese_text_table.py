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

from crypto_probability_engine.detail import decision_synthesis
from crypto_probability_engine.detail.decision_brief import REFERENCE_BANNER, reference_display

LINE = "honesty_line"

ROOT = Path(__file__).resolve().parents[2]
APP = whole_app()
TABLE = text_table()
GOLDENS = sorted((ROOT / "tests/frontend/goldens/fullscreen").glob("*.txt"))
CONTINUATION = "  | "
VIETNAMESE = re.compile(r"[à-ỹđĂăƠơƯưĐÀ-Ỹ]")
# A field name or a code: raw data, shown only in the technical part.
RAW = re.compile(
    r"[a-z0-9_ ]+|[A-Z0-9_]+(?:, [A-Z0-9_]+)*|run_<RUN_ID>|[A-Z0-9]+/USDT(?: · \w+)?"
    # The page's own Vietnamese, in words that carry no mark of their own.
    r"|Khung \w+|[\d.]+ USDT"
)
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


CONFLICT = (
    "DATA_CONFLICT: Provider price conflict.; disagreement_bps=31.5; using binance public live "
    "data because cross-provider confirmation is optional."
)
SAMPLES = [
    "BTC/USDT · 15m setup / ~90m horizon",
    "In band: 61 of 163 matured six-bar outcomes over the last 28 days ended inside today's "
    "decision band.",
    "On 240 resolved outcomes, the observed directional accuracy did not clear the required "
    "evidence threshold — it was not strong enough to rule out chance. The accuracy observed on "
    "these outcomes was 48.3%. The true directional accuracy is unknown: this is not a finding "
    "that it is at or below 50%.",
    "Too many attempts. Try again in 60 seconds.",
    "1 recent analysis. History is not durable right now.",
    "UP 3 / DOWN 4 / IN BAND 5",
    "17.41% (band ±0.20%)",
    "-1.20%",
    "FIXTURE_DEMO · Not live data",
    "CROSS_PROVIDER",
    "BTC/USDT · cross-checked venues",
    "2 items",
    "2026-12-29 07:05:00 (UTC+07)",
    "Too many login attempts. Wait a moment, then try again.",
    # What a check that could not be passed, a store that is down and a failed request say.
    "Decision view: DEGRADED: Live data, degraded. The venues disagree beyond tolerance; one venue "
    "served this data.",
    "UNAVAILABLE: Data unavailable. No venue produced valid data for an assessment.",
    "UNAVAILABLE: Data unavailable. The inputs are not sufficient for an assessment.",
    "DEMO: Demo data: not a live market view.",
    "Single-provider live data; cross-provider confirmation unavailable., Single-provider live "
    "data; cross-provider confirmation unavailable.",
    CONFLICT,
    "The model has not been evaluated on this timeframe because fewer than 200 resolved outcomes "
    "are available. Reported resolved outcomes: unavailable.",
    "On an unavailable number of resolved outcomes, the observed directional accuracy did not "
    "clear the required evidence threshold — it was not strong enough to rule out chance. The "
    "true directional accuracy is unknown: this is not a finding that it is at or below 50%.",
    "Evidence gate: predictive performance has not been validated for this reference. No risk "
    "gate is active.",
    "The liquidity gate is active: this saved record does not hold a readable liquidity "
    "measurement. The evidence gate is active too: directional skill is not established for this "
    "model and timeframe.",
    "ELEVATED_RISK_AVOID (not forced by a risk gate)",
    "Unavailable for this run (WARMING_UP); the percentages shown are the heuristic's.",
    "Storage, last checked: No storage configured — analyses are kept only until the server "
    "restarts",
    "Storage, last checked: Storage unavailable when requested — this analysis may not be kept in "
    "Recent Analysis history",
    "Storage, last checked: Storage status unknown",
    "No recent analyses yet. History is not durable right now.",
    "No recent analyses match the selected filters. History is not durable right now.",
    "Recent analyses could not be loaded: Request failed",
    "Watchlist persistence: WRITE FAILED. The watchlist change could not be saved. Try again "
    "shortly.",
    "Watchlist persistence: UNAVAILABLE. Browser fallback is active.",
    "Watchlist persistence: STATELESS. Browser fallback is active.",
]


def test_texts_with_a_value_keep_it() -> None:
    for english, shown in zip(SAMPLES, _translate(SAMPLES), strict=True):
        assert shown is not None, english
        expected = _digits(english.replace("(UTC+07)", ""))
        assert _digits(shown) == expected, (english, shown)


def test_a_conflict_says_why_one_exchange_was_enough() -> None:
    assert _translate([CONFLICT, "DATA_CONFLICT: Provider price conflict."]) == [
        "Các sàn báo giá lệch nhau quá mức cho phép (độ lệch 31.5 bps). App dùng giá của binance, "
        "vì việc đối chiếu giữa các sàn là tùy chọn.",
        "Các sàn báo giá lệch nhau quá mức cho phép.",
    ]


def test_every_role_of_a_timeframe_is_said_in_vietnamese() -> None:
    """A pattern puts the backend's word for the role into its sentence: a role without an entry
    would stand there in English ("Vai trò của khung 1W: regime context")."""

    sentences = [decision_synthesis._timeframe_role(name)["plain_english"] for name in
                 (*decision_synthesis._TIMEFRAME_ROLES, "3D")]
    assert len(sentences) == 7
    for english, shown in zip(sentences, _translate(sentences), strict=True):
        said = shown.split(";")[0]
        assert said.startswith("Vai trò của khung ") and VIETNAMESE.search(said), english
        role = english.split(" is interpreted as ")[1].split(";")[0]
        assert role not in shown, english


def test_every_pattern_is_tried_on_a_text(pairs) -> None:
    """A pattern without a text here has words that no test reads: it needs a sample."""

    unused = _node(
        """
const first = (text) => VI_PATTERNS.find(([one]) => one.test(text));
const used = new Set(DATA.filter((text) => !Object.hasOwn(VI_TEXTS, text)).map(first));
console.log(JSON.stringify(VI_PATTERNS.filter((one) => !used.has(one)).map(([one]) => `${one}`)));
""",
        [*pairs, *SAMPLES, *_api_messages()],
    )
    assert unused == []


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


# ---- what the owner reads, word for word

EVIDENCE = "directional skill is not established for this model and timeframe."
VI_EVIDENCE = (
    "Kiểm tra bằng chứng: chưa xác lập được khả năng đoán hướng giá cho công thức và khung giờ này."
)
_CLAIM = "No forecast-quality claim has been accepted for this model and timeframe. "
_VI_CLAIM = (
    "Chưa có bằng chứng nào về chất lượng dự báo được công nhận cho công thức và khung giờ này. "
    "Các phần trăm chỉ là số tham khảo chưa hiệu chuẩn: "
)
NOT_READ = "No recent analyses yet. History is not durable right now."
WORD_FOR_WORD = {
    # The gates' summary, without a risk gate and with one.
    f"Evidence gate: {EVIDENCE} No risk gate is active.": (
        f"{VI_EVIDENCE} Không có cảnh báo rủi ro nào đang bật, nhưng điều đó không có nghĩa là "
        "an toàn."
    ),
    "A risk gate is active: Extreme-move risk is too high. The evidence gate is active too: "
    f"{EVIDENCE}": (
        f"Cảnh báo rủi ro đang bật: Nguy cơ giá biến động cực mạnh quá cao. {VI_EVIDENCE}"
    ),
    # What a gate outcome is not.
    "The gates' disposition, not a market call: a gate outcome is not a forecast to act on.": (
        "Đây là kết quả của bước kiểm tra, không phải nhận định về thị trường: nó không phải dự "
        "báo để làm theo."
    ),
    # The served reference: its banner and its honesty line.
    REFERENCE_BANNER: (
        "Số tham khảo theo tần suất quá khứ · Chỉ mô tả, chưa được kiểm chứng (not validated)."
    ),
    reference_display({"status": "SERVED"}, {})[LINE]: (
        "Không phải dự báo đã được kiểm chứng và không phải khoảng dự đoán. Không được ghi lại "
        "để chấm điểm."
    ),
    # What the percentages are while no claim is accepted, with and without a risk gate.
    f"{_CLAIM}The percentages are uncalibrated reference context: not a forecast, not a market "
    "signal, and not a reason to act or to avoid acting.": (
        f"{_VI_CLAIM}không phải dự báo, không phải tín hiệu thị trường, và không phải lý do để "
        "làm hay không làm gì."
    ),
    f"{_CLAIM}The percentages are uncalibrated reference context: not a forecast and not a "
    "market signal.": f"{_VI_CLAIM}không phải dự báo và không phải tín hiệu thị trường.",
    "No profitability claim.": "Không khẳng định là có lãi.",
    # The save receipts that say an analysis may not be kept.
    "Save not confirmed: this analysis may be missing from Recent Analysis history after a "
    "restart": (
        "CHƯA XÁC NHẬN ĐÃ LƯU: lần phân tích này có thể mất khỏi Lịch sử sau khi app khởi động lại"
    ),
    "Not retained: no storage is configured": "Không lưu: chưa cài nơi lưu trữ",
    # A history that could not be read is not an empty one.
    NOT_READ: "Chưa đọc được lịch sử đã lưu. Hãy thử lại sau ít phút.",
}


def test_the_sentences_that_guard_the_reader_are_word_for_word() -> None:
    """The other tests pin these sentences in English; the owner reads them in Vietnamese. A
    change of one is a change of what is promised, and is made here as well, on purpose."""

    shown = dict(zip(WORD_FOR_WORD, _translate([*WORD_FOR_WORD]), strict=True))
    assert shown == WORD_FOR_WORD
    # The English is still what the code and the backend say.
    code = re.sub(r'"\s*\+\s*"', "", app_code())
    screens = _golden_lines()
    for part in ("No recent analyses yet.${sourceNote}", '" History is not durable right now."'):
        assert part in code, part
    for english in WORD_FOR_WORD.keys() - {NOT_READ}:
        served = english in (REFERENCE_BANNER, reference_display({"status": "SERVED"}, {})[LINE])
        assert english in screens or f'"{english}"' in code or served, english


def test_a_measurement_that_was_taken_never_reads_as_a_good_result(pairs) -> None:
    """The backend's OK of the tail risk and of the liquidity says that they were measured."""

    measured = ["Tail-risk status is OK.", "Liquidity is OK; execution realism is OK."]
    assert _translate(measured) == [
        "Phép đo biến động cực mạnh: đã đo được.",
        "Phép đo thanh khoản: đã đo được; phép tính khớp lệnh: đã đo được.",
    ]
    assert set(measured) <= set(pairs), "both are on the golden screens"
    for text in [*_translate(measured), *_translate(["OK"])]:
        assert not re.search(r"tốt|an toàn|ổn", text, re.IGNORECASE), text


# ---- a "not" is never lost

ENGLISH_NOT = re.compile(
    r"\b(?:not|no|never|cannot|can't|without|none|nothing|neither|nor"
    r"|un(?:available|supported|able|usable|readable|reachable|known|calibrated|expected|specified))"
    r"\b",
    re.IGNORECASE,
)
VIETNAMESE_NOT = re.compile(r"\b(?:không|chưa|đừng)\b", re.IGNORECASE)
# A Vietnamese text holds as many of them as the English one, but for these: English text -> (how
# many the Vietnamese holds, why). First those whose English denies with one of the words above,
# then those whose English denies with another word, or asks.
OTHER_COUNT = {
    "No forecast-quality claim has been accepted for this model and timeframe. The percentages "
    "are uncalibrated reference context: not a forecast, not a market signal, and not a reason "
    "to act or to avoid acting.": (6, '"to act or to avoid acting" is "làm hay không làm gì"'),
    "The market data for this analysis are unavailable or insufficient, so nothing here is an "
    "assessment of the market.": (3, '"insufficient" is "không đủ"'),
    "This saved record does not hold a readable liquidity measurement, so it cannot say whether "
    "liquidity was measured or what the gate found.": (3, '"whether" is "đã … chưa"'),
    "Storage status unknown": (2, '"whether it works" is "có hoạt động không"'),
    "No live public provider produced valid data.": (2, "what a newly listed coin may lack"),
    f"Evidence gate: {EVIDENCE} No risk gate is active.": (
        3,
        "the reader is told that no warning does not mean safe",
    ),
    "Directional skill is not established for this model and timeframe. Its verdict and counts are "
    "not kept in saved history.": (1, "the owner's sentence (2026-12-29); the rows say the rest"),
    "Required evidence is unavailable": (0, '"thiếu" says that it is missing'),
    "Response was not valid JSON.": (0, '"sai định dạng" says that the answer was wrong'),
    "Unexpected backend failure.": (0, '"bất ngờ" is "unexpected"; nothing is denied'),
    "unspecified context": (0, "a name of a role; nothing is denied"),
    "Provider status is OK; cross-provider state is UNAVAILABLE.": (0, "the raw code is shown"),
    "Evidence gate: predictive performance has not been validated for this reference. No risk "
    "gate is active.": (3, "the reader is told that no warning does not mean safe"),
    "UNAVAILABLE: Data unavailable. No venue produced valid data for an assessment.": (
        2,
        "the code before the sentence is not repeated",
    ),
    "UNAVAILABLE: Data unavailable. The inputs are not sufficient for an assessment.": (
        2,
        "the code before the sentence is not repeated",
    ),
    "No recent analyses yet. History is not durable right now.": (
        1,
        "one sentence: the stored history could not be read, which is not an empty history",
    ),
    "Single-provider live data; cross-provider confirmation unavailable., Single-provider live "
    "data; cross-provider confirmation unavailable.": (1, "one warning, said once"),
    "Recent analyses could not be loaded: Request failed": (2, '"failed" is "không thành công"'),
    "Watchlist persistence: WRITE FAILED. The watchlist change could not be saved. Try again "
    "shortly.": (2, '"WRITE FAILED" is "chưa lưu được"'),
    **dict.fromkeys(
        ("Log out failed — you are still signed in.", "Analysis failed.",
         "Request failed", "Batch item failed.",
         "The configured primary venue failed; another venue served this data."),
        (1, '"failed"'),
    ),
    **dict.fromkeys(
        ("News analysis disabled for this run.", "METRICS_ONLY",
         "Numeric entry quality is disabled in UI-D1.1.", "0.0 advisory display only"),
        (1, '"disabled" and "only": it is not done, it has no influence'),
    ),
    **dict.fromkeys(
        ("The heuristic probability leans upward, but it is context rather than an action.",
         "The heuristic probability leans downward, but it is context rather than an action.",
         "Reliability is measured in the supplied payload; probability remains non-executable."),
        (1, '"rather than an action", "non-executable"'),
    ),
    **dict.fromkeys(
        ("Insufficient sample", "INSUFFICIENT_SAMPLE", "INSUFFICIENT_EVIDENCE",
         "NO_DEMONSTRATED_SKILL", "Why correctness alone is incomplete",
         "Reliability status is INSUFFICIENT_SAMPLE.",
         "SKILL_DEMONSTRATED · 400 resolved outcomes · INSUFFICIENT_SAMPLE"),
        (1, '"insufficient", "incomplete": not enough yet'),
    ),
    "INSUFFICIENT_EVIDENCE · 0 resolved outcomes · INSUFFICIENT_SAMPLE": (2, "both, as above"),
    **dict.fromkeys(
        ("Invalid access code.", "Invalid Dev Mode code.", "Locked", "n/a",
         "CRYPTO_PERP requires explicit derivatives enablement.", "Hard gates are clear."),
        (1, '"invalid", "locked", "n/a", "requires", "clear": said as what is not'),
    ),
    **dict.fromkeys(
        ("Provider coherence", "Multi-timeframe alignment"), (1, 'a question: "có … không"')
    ),
    "All modes": (1, '"with and without the news"'),
    "Watchlist persistence: STATELESS. Browser fallback is active.": (
        1,
        '"STATELESS": no storage is configured',
    ),
}


def _not_lost(english: str, shown: str) -> bool:
    expected = len(ENGLISH_NOT.findall(english))
    if english in OTHER_COUNT:
        expected = OTHER_COUNT[english][0]
    return len(VIETNAMESE_NOT.findall(shown)) == expected


def _every_text(pairs: dict[str, str | None]) -> dict[str, str]:
    """Every entry of the table, every golden line and every sample, with its Vietnamese."""

    entries = _node("console.log(JSON.stringify(VI_TEXTS));", None)
    samples = dict(zip(SAMPLES, _translate(SAMPLES), strict=True))
    return {**entries, **{english: shown for english, shown in pairs.items() if shown}, **samples}


def test_what_the_english_denies_the_vietnamese_denies(pairs) -> None:
    """Both ways: no denial is lost, and none is added that the English does not make."""

    texts = _every_text(pairs)
    assert sum(1 for english in texts if ENGLISH_NOT.search(english)) > 150
    lost = {english: shown for english, shown in texts.items() if not _not_lost(english, shown)}
    assert lost == {}
    assert set(OTHER_COUNT) <= set(texts), "an exception that is no longer needed goes"
    for english, (count, _) in OTHER_COUNT.items():
        assert count != len(ENGLISH_NOT.findall(english)), f"no exception: {english}"
        if count == 0:
            assert not re.search(r"risk|forecast|safe|profit|saved", english), english


def test_a_not_taken_out_of_any_sentence_is_found(pairs) -> None:
    """The check itself, tried on every sentence: each "không", "chưa" or "đừng" taken out, one at
    a time. The review found that 96 of 106 such changes went unseen."""

    tried, unseen = 0, []
    for english, shown in _every_text(pairs).items():
        for match in VIETNAMESE_NOT.finditer(shown):
            tried += 1
            without = shown[: match.start()] + shown[match.end() :]
            if _not_lost(english, without):
                unseen.append((english, without))
    assert tried > 250 and unseen == []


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
        "regime context",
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
